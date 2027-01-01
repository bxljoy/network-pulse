"""XIA-163: what does np-ingest see when ClickHouse is stopped in the middle of inserts?

Usage: xia163.py alone|suite|killed RUNS LABEL

alone: topic and tables are created again before each run.
suite: first the M2 tests AC9 and AC10, then all runs without creating anything again.
killed: before each run a consumer is killed with -9, as M2's tests do between two cases.
       Kafka keeps the dead member for up to 10 seconds, so the next consumer starts late.
       This setting was added after the first results: only run 1 of "suite" had this state.

Each run follows the steps of M2's test_ac11_sigterm_during_an_outage, but accepts every
answer and writes it down. Results: docs/reviews/m5-impl/xia163/LABEL.jsonl, one line per run.
"""

import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT / "infra"), str(ROOT / "tests" / "m2")]

import np  # noqa: E402
from pipeline import BUILD, Consumer, Pipeline  # noqa: E402

RESULTS = ROOT / "docs" / "reviews" / "m5-impl" / "xia163"
BEFORE = ["Faults.test_ac09_a_second_consumer_joins_and_leaves",
          "Faults.test_ac10_outage_longer_than_the_poll_interval",
          "Faults.test_ac10_outage_with_an_overflowing_queue_and_a_rebalance"]
INSERTS = """
    SELECT query_duration_ms AS ms, exception_code AS code FROM system.query_log
    WHERE type != 'QueryStart' AND query_kind = 'Insert' AND user = 'networkpulse'
      AND event_time_microseconds >= fromUnixTimestamp64Milli({since:Int64})
      AND event_time_microseconds < fromUnixTimestamp64Milli({until:Int64})
      AND has(tables, 'networkpulse.observations')
    ORDER BY event_time_microseconds DESC LIMIT 20"""


def answer(text):
    """The kind of error, from the client's text."""
    code = re.search(r"Code: (\d+)\.", text)
    if code:
        return f"code {code[1]}"
    if "503 Service Unavailable" in text:
        return "503, no code"
    return "network" if "network error" in text else "timeout" if "timeout" in text else text


def errors(consumer):
    """All errors from ClickHouse that this consumer met, oldest first."""
    found = [(event["error"], "retried") for event in consumer.events("insert_retry")]
    last = consumer.lines[-1] if consumer.lines else ""
    if "ClickHouse error" in last:
        found.append((last.split("not committed: ", 1)[1], "stopped the program"))
    return found


def shutdown_lines():
    """ClickHouse's log from its last stop signal until it was gone."""
    script = ("tac /var/log/clickhouse-server/clickhouse-server.log "
              "| sed '/Received termination signal/q' | tac")
    text = np.compose("exec", "-T", "clickhouse", "sh", "-c", script, capture_output=True).stdout
    lines = []
    for line in text.splitlines():
        if "Sending logical errors" in line or "Starting ClickHouse" in line:   # the next start
            break
        if "Application:" in line or "<Error>" in line:
            lines.append(line[:240])
    return lines[:40]


def one_run(p, data, number, setting):
    p.empty_tables()
    parts = lambda: p.db.rows("SELECT count() AS n FROM system.parts WHERE active AND "  # noqa: E731
                              "database = 'networkpulse'")[0]["n"]
    record = {"run": number, "parts_before": parts()}
    start = p.committed()
    began = int(time.time() * 1000)
    consumer = Consumer("--batch-rows", "500")
    try:
        report = p.produce(data.input, data.dataset)
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        record["stored_at_stop"] = consumer.stored()
        record["paused_before_stop"] = len(consumer.events("paused"))
        np.compose("stop", "clickhouse", capture_output=True)
        deadline = time.monotonic() + 60
        while not consumer.events("insert_retry") and consumer.process.poll() is None:
            if time.monotonic() > deadline:
                raise SystemExit("neither a retry nor an exit within 60 s")
            time.sleep(0.02)
        time.sleep(0.5)   # the last line of a program that ends
        stopped_itself = consumer.process.poll() is not None
        code = consumer.wait_for_exit() if stopped_itself else consumer.terminate()[0]
    finally:
        consumer.kill()
    found = errors(consumer)
    record |= {"stopped_itself": stopped_itself, "exit_code": code, "stored": consumer.stored(),
               "errors": [{"kind": answer(text), "text": text, "effect": effect} for text, effect in found]}
    until = int(time.time() * 1000)
    np.compose("up", "--detach", "--wait", "clickhouse", capture_output=True)

    committed = {q: int(offset) for q, offset in p.committed().items()}
    stored = p.stored_offsets()
    missing = sum(len(set(range(int(start[q]), committed[q])) - stored[q]) for q in committed)
    record |= {"committed": sum(committed[q] - int(start[q]) for q in committed),
               "committed_but_not_stored": missing}
    inserts = p.db.rows(INSERTS, since=began, until=until)
    record["last_inserts_ms"] = [int(row["ms"]) for row in inserts]
    record["server_codes"] = sorted({int(row["code"]) for row in inserts} - {0})
    record["shutdown_log"] = shutdown_lines()

    second = Consumer()
    try:
        p.wait(report, 180)
        record["differences"] = p.differences(data, report)
        if setting != "killed":
            record["restart_exit"] = second.terminate()[0]
    finally:
        second.kill()
    return record


def main(setting, runs, label):
    binary = hashlib.sha256((BUILD / "np-ingest").read_bytes()).hexdigest()
    if setting == "suite":
        subprocess.run([sys.executable, "-E", "-s", "-B", ROOT / "tests/m2/test_faults.py", *BEFORE], check=True)
    p = Pipeline()
    if setting != "suite":
        p.reset()
    data = p.generate("m2-large", nodes=100, per_node=1000)
    if setting == "killed":
        first = Consumer()
        first.wait_for_line('"assigned"')
        first.kill()
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / f"{label}.jsonl", "x") as out:
        for number in range(1, runs + 1):
            if setting == "alone" and number > 1:
                p.reset()
            np.usage_check()
            record = {"setting": setting, "binary": binary, **one_run(p, data, number, setting)}
            out.write(json.dumps(record) + "\n")
            out.flush()
            print(f"run {number}: {[e['kind'] for e in record['errors']]} exit {record['exit_code']} "
                  f"stored {record['stored']} insert ms {record['last_inserts_ms'][:5]} "
                  f"equal {record['differences'] == []} "
                  f"gap {record['committed_but_not_stored']}", flush=True)
            if record["differences"] or record["committed_but_not_stored"]:
                raise SystemExit("WRONG DATA. Stop and report.")
    p.folder.cleanup()


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("alone", "suite", "killed"):
        sys.exit(__doc__)
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3])
