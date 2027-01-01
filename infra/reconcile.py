"""Checks that the pipeline kept every fact of one run.

It waits for nothing: run `np-ingest wait-for` first. It then

1. checks that the run is complete, using the producer's report (section 8),
2. builds the `status`, `reconciliation` and `aggregates` of an M1 result from ClickHouse
   and the manifest,
3. compares them for exact equality with an M1 result, if one is given.

It never claims `certified`. Exit codes: 0 equal (or nothing to compare), 1 different,
2 the run is not complete, 3 the stored rows contradict each other.
"""

import argparse
import datetime
import json
import sys

from clickhouse_http import ClickHouse, sql_file

EPOCH = datetime.datetime(1970, 1, 1)
MICROSECOND = datetime.timedelta(microseconds=1)
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


class RunNotComplete(Exception):
    pass


class IntegrityError(Exception):
    pass


def to_micros(text):
    """Exact integers: dividing two timedeltas with // never uses a float."""
    return (datetime.datetime.strptime(text, TIME_FORMAT) - EPOCH) // MICROSECOND


def to_text(micros):
    return (EPOCH + micros * MICROSECOND).strftime(TIME_FORMAT)


def load_attempts(db, report):
    """The run's attempts in delivery order. Fails unless the run is complete."""
    rows = db.rows(sql_file("attempts.sql"), dataset=report["dataset_id"], run=report["run_id"])
    for row in rows:
        if row["versions"] != 1:
            raise IntegrityError(f"two contents at partition {row['kafka_partition']}, offset {row['kafka_offset']}")
        if row["kafka_topic"] != report["topic"]:
            raise IntegrityError("the run was stored from another topic")

    found = {}
    for row in rows:
        partition = str(row["kafka_partition"])
        found[partition] = found.get(partition, 0) + 1
    wanted = {p: entry["records"] for p, entry in report["partitions"].items()}
    if found != wanted:
        raise RunNotComplete(f"records per partition: stored {found}, reported {wanted}")

    fields = ("delivery_index", "raw_line_sha256", "reason", "event_id", "payload_hash")
    attempts = [dict(zip(fields, row["attempt"])) for row in rows]
    attempts.sort(key=lambda a: a["delivery_index"])
    if [a["delivery_index"] for a in attempts] != list(range(report["records"])):
        raise RunNotComplete("the delivery indexes are not exactly 0 to records - 1")
    return attempts


def side(raw_line_sha256, disposition, reason, event_id):
    return {"raw_line_sha256": raw_line_sha256, "disposition": disposition,
            "reason": reason, "event_id": event_id}


def judge(attempts, conflicted):
    """Gives each attempt the outcome M1 gives it: every copy of a conflicting event is a
    CONFLICT; otherwise the first copy is VALID and later ones are DUPLICATE."""
    seen, result = set(), []
    for a in attempts:
        if a["reason"]:
            result.append(side(a["raw_line_sha256"], "INVALID", a["reason"], None))
            continue
        event = a["event_id"]
        outcome = "CONFLICT" if event in conflicted else "DUPLICATE" if event in seen else "VALID"
        seen.add(event)
        result.append(side(a["raw_line_sha256"], outcome, None, event))
    return result


def load_metrics(db, dataset, manifest):
    start, end = to_micros(manifest["window_start"]), to_micros(manifest["window_end"])
    width = int(manifest["window_us"])
    rows = db.rows(sql_file("metrics.sql"), dataset=dataset, start_us=start, end_us=end,
                   window_us=width, windows=(end - start) // width)
    return [bucket(row, width) for row in rows]


def bucket(row, width):
    """Adds the ratio pairs and null rules. Ratios stay unreduced, and nothing is a float."""
    def ratio(numerator, denominator):
        return None if denominator == "0" else {"numerator": numerator, "denominator": denominator}

    samples = str(row["sample_count"])
    return {
        "window_start": to_text(row["window_start_us"]),
        "window_end": to_text(row["window_start_us"] + width),
        "coverage": "complete",
        "observation_count": str(row["observation_count"]),
        "bytes_sum": row["bytes_text"],
        "packets_sent_sum": row["sent_text"],
        "packets_lost_sum": row["lost_text"],
        "packet_loss": ratio(row["lost_text"], row["sent_text"]),
        "sample_count": samples,
        "latency_sum_us": row["latency_text"],
        "latency_mean_us": ratio(row["latency_text"], samples),
        "latency_p95_us": None if row["p95"] is None else str(row["p95"]),
        "latency_p99_us": None if row["p99"] is None else str(row["p99"]),
    }


def build(db, report, manifest):
    """Returns the three parts of an M1 result that M2 can know."""
    dataset = report["dataset_id"]
    if manifest["dataset_id"] != dataset:
        raise IntegrityError("the report and the manifest name different datasets")
    attempts = load_attempts(db, report)
    events = db.rows(sql_file("events.sql"), dataset=dataset)   # whole dataset, all runs

    conflicts = [{"event_id": e["event_id"], "payload_hashes": e["payload_hashes"]}
                 for e in events if len(e["payload_hashes"]) > 1]
    canonical = {e["event_id"]: e["payload_hashes"][0] for e in events if len(e["payload_hashes"]) == 1}
    planned_events = {e["event_id"]: e["payload_hash"] for e in manifest["expected_logical"]}
    start, end = to_micros(manifest["window_start"]), to_micros(manifest["window_end"])

    actual = judge(attempts, {c["event_id"] for c in conflicts})
    planned = [side(p["raw_line_sha256"], p["expected_disposition"], p["expected_reason"], p["event_id"])
               for p in sorted(manifest["expected_attempts"], key=lambda p: int(p["delivery_index"]))]
    pairs = []
    for i in range(max(len(actual), len(planned))):
        want = planned[i] if i < len(planned) else None
        got = actual[i] if i < len(actual) else None
        pairs.append({"delivery_index": str(i), "expected": want, "actual": got,
                      "matched": want is not None and want == got})

    count = lambda name: sum(a["disposition"] == name for a in actual)
    reconciliation = {
        "input_sha256_matched": report["input_sha256"] == manifest["input_sha256"],
        "attempt_counts": {"total": str(len(actual)), "valid": str(count("VALID")),
                           "duplicate": str(count("DUPLICATE")), "conflict": str(count("CONFLICT")),
                           "invalid": str(count("INVALID"))},
        "attempts": pairs,
        "missing_logical_ids": sorted(e for e in planned_events if e not in canonical),
        "unexpected_logical_ids": sorted(e for e in canonical if e not in planned_events),
        "logical_content_mismatches": sorted(
            e for e, h in canonical.items() if planned_events.get(e, h) != h),
        "out_of_range_logical_ids": [e["event_id"] for e in events if e["lo"] < start or e["hi"] >= end],
        "conflicts": conflicts,
    }
    problems = ("missing_logical_ids", "unexpected_logical_ids", "logical_content_mismatches",
                "out_of_range_logical_ids")
    if conflicts:
        status = "conflicted"
    elif (reconciliation["input_sha256_matched"] and all(p["matched"] for p in pairs)
          and not any(reconciliation[name] for name in problems)):
        status = "complete"
    else:
        status = "incomplete"
    return {"status": status, "reconciliation": reconciliation,
            "aggregates": load_metrics(db, dataset, manifest) if status == "complete" else None}


def differences(ours, approved, path="result"):
    """Lists the places where two JSON values differ."""
    if isinstance(ours, dict) and isinstance(approved, dict):
        return [d for key in sorted(ours.keys() | approved.keys())
                for d in differences(ours.get(key, "(absent)"), approved.get(key, "(absent)"), f"{path}.{key}")]
    if isinstance(ours, list) and isinstance(approved, list) and len(ours) == len(approved):
        return [d for i, pair in enumerate(zip(ours, approved)) for d in differences(*pair, f"{path}[{i}]")]
    return [] if ours == approved and type(ours) is type(approved) else [path]


def compare(ours, approved):
    return differences(ours, {key: approved[key] for key in ours})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--expected", help="an M1 result, from np-eval or an approved fixture")
    args = parser.parse_args()
    report, manifest = (json.load(open(path)) for path in (args.report, args.manifest))
    try:
        ours = build(ClickHouse(), report, manifest)
    except RunNotComplete as problem:
        print("run is not complete:", problem)
        return 2
    except IntegrityError as problem:
        print("stored rows contradict each other:", problem)
        return 3
    print(f"run {report['run_id']}: {report['records']} records, status {ours['status']}")
    if args.expected is None:
        return 0
    found = compare(ours, json.load(open(args.expected)))
    print("equals M1" if not found else "differs from M1:\n  " + "\n  ".join(found[:20]))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
