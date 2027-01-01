"""Phase 1 storage experiment: real ClickHouse, no Kafka (AC4, storage part of AC5).

The rows come straight from the approved fixtures. Which lines are valid is taken from
the approved result, so this file tests storage and SQL, not validation.

It uses its own database, networkpulse_test, and leaves the real tables alone.
"""

import hashlib
import json
import unittest

import fixtures
import reconcile
from clickhouse_http import SQL, ClickHouse, ClickHouseError, sql_file

DATABASE = "networkpulse_test"
TOPIC = "experiment"
THROW_IF = 395  # ClickHouse: FUNCTION_THROW_IF_VALUE_IS_NON_ZERO
BROKER_TIME = "2026-01-01 00:00:00.000"


def payload_hash(r):
    latency = "null" if r["latency_us"] is None else r["latency_us"]
    text = "|".join(str(v) for v in (
        "np-payload-v1", 1, r["dataset_id"], r["node_id"], "interval-v1", r["source_seq"], r["event_id"],
        r["observed_at"], r["interval_us"], r["region"], r["network_domain"], r["bytes_delta"],
        r["packets_sent"], r["packets_lost"], latency))
    return hashlib.sha256(text.encode()).hexdigest()


def sql_time(micros):
    return reconcile.to_text(micros).replace("T", " ").rstrip("Z")


def observation(record, run, index, partition, offset, raw_sha):
    observed = reconcile.to_micros(record["observed_at"])
    same = ("dataset_id", "event_id", "node_id", "source_seq", "interval_us", "region", "network_domain",
            "bytes_delta", "packets_sent", "packets_lost", "latency_us")
    return {**{name: record[name] for name in same}, "payload_hash": payload_hash(record),
            "observed_at": sql_time(observed), "interval_start": sql_time(observed - record["interval_us"]),
            "run_id": run, "delivery_index": index, "raw_line_sha256": raw_sha, "kafka_topic": TOPIC,
            "kafka_partition": partition, "kafka_offset": offset, "broker_time": BROKER_TIME}


def split_lines(data):
    lines = data.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    return [line.removesuffix(b"\r") if i < data.count(b"\n") else line for i, line in enumerate(lines)]


def rows_of(fixture, run="r1", first_offset=0):
    """Both tables' rows and a producer report for one fixture, over three partitions."""
    data = fixture.input.read_bytes()
    lines = split_lines(data)
    actual = [a["actual"] for a in fixture.expected["reconciliation"]["attempts"] if a["actual"]]
    assert len(lines) == len(actual), fixture.name
    observations, rejects, partitions = [], [], {}
    for index, (line, attempt) in enumerate(zip(lines, actual)):
        partition, offset = index % 3, first_offset + index // 3
        sha = hashlib.sha256(line).hexdigest()
        partitions[str(partition)] = {"records": index // 3 + 1, "next_offset": offset + 1}
        if attempt["disposition"] == "INVALID":
            rejects.append({"kafka_topic": TOPIC, "kafka_partition": partition, "kafka_offset": offset,
                            "reason": attempt["reason"], "dataset_id": fixture.dataset, "run_id": run,
                            "delivery_index": index, "raw_line_sha256": sha, "raw_size": len(line),
                            "broker_time": BROKER_TIME})
        else:
            observations.append(observation(json.loads(line), run, index, partition, offset, sha))
    report = {"run_id": run, "dataset_id": fixture.dataset, "topic": TOPIC, "records": len(lines),
              "input_sha256": hashlib.sha256(data).hexdigest(), "partitions": partitions}
    return observations, rejects, report


class StorageExperiment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ClickHouse().run(f"CREATE DATABASE IF NOT EXISTS {DATABASE}")
        cls.db = ClickHouse(database=DATABASE)
        cls.db.script(SQL / "schema.sql")
        # Merges are stopped, so every stored copy stays visible until a test merges.
        for table in ("observations", "rejects"):
            cls.db.run(f"SYSTEM STOP MERGES {DATABASE}.{table}")

    @classmethod
    def tearDownClass(cls):
        cls.db.run(f"DROP DATABASE {DATABASE}")

    def setUp(self):
        self.empty()

    def empty(self):
        for table in ("observations", "rejects"):
            self.db.run(f"TRUNCATE TABLE {table}")

    def count(self, table):
        return self.db.rows(f"SELECT count() AS n FROM {table}")[0]["n"]

    def store(self, observations, rejects):
        self.db.insert("observations", observations)
        self.db.insert("rejects", rejects)

    def assert_equals_m1(self, fixture, report):
        ours = reconcile.build(self.db, report, fixture.manifest)
        self.assertEqual(reconcile.compare(ours, fixture.expected), [])

    def merge(self):
        for table in ("observations", "rejects"):
            self.db.run(f"SYSTEM START MERGES {DATABASE}.{table}")
            self.db.run(f"OPTIMIZE TABLE {table} FINAL")
            self.db.run(f"SYSTEM STOP MERGES {DATABASE}.{table}")

    def test_every_fixture_once_twice_and_merged(self):
        equal = 0
        for fixture in fixtures.load():
            with self.subTest(fixture.name):
                self.empty()
                observations, rejects, report = rows_of(fixture)
                self.store(observations, rejects)
                self.assert_equals_m1(fixture, report)
                # The second copy arrives in another order, as after a restart.
                self.store(observations[::-1], rejects[::-1])
                self.assertEqual(self.count("observations"), 2 * len(observations))
                self.assertEqual(self.count("rejects"), 2 * len(rejects))
                self.assert_equals_m1(fixture, report)
                self.merge()
                self.assertEqual(self.count("observations"), len(observations))
                self.assertEqual(self.count("rejects"), len(rejects))
                self.assert_equals_m1(fixture, report)
                equal += 1
        print(f"\n{equal} fixtures equal M1: stored once, stored twice, and merged")

    def metrics(self, fixture):
        return reconcile.load_metrics(self.db, fixture.dataset, fixture.manifest)

    def assert_metrics_refuse(self, fixture, text):
        with self.assertRaises(ClickHouseError) as caught:
            self.metrics(fixture)
        self.assertEqual(caught.exception.code, THROW_IF)
        self.assertIn(text, str(caught.exception))

    def changed(self, row, **fields):
        """Another version of the same event, at another Kafka position."""
        return {**row, "kafka_offset": 1000, "run_id": "r2", "payload_hash": "f" * 64, **fields}

    def test_conflict_stops_the_metrics(self):
        fixture = fixtures.one("v10-worked-loss")
        observations, _, _ = rows_of(fixture)
        start = reconcile.to_micros(fixture.manifest["window_start"])
        end = reconcile.to_micros(fixture.manifest["window_end"])
        self.store(observations, [])
        self.assertEqual(self.metrics(fixture), fixture.expected["aggregates"])
        versions = {
            "same window": {},
            "before the range": {"interval_start": sql_time(start - 1)},
            "after the range": {"interval_start": sql_time(end)},
        }
        for name, fields in versions.items():
            for order in (1, -1):
                with self.subTest(name, order=order):
                    self.empty()
                    for row in [observations[0], self.changed(observations[0], **fields)][::order]:
                        self.store([row], [])
                    self.store(observations[1:], [])
                    self.assert_metrics_refuse(fixture, "dataset is conflicted")
                    self.merge()   # merging must not remove the evidence
                    self.assert_metrics_refuse(fixture, "dataset is conflicted")

    def test_observation_outside_the_range_stops_the_metrics(self):
        fixture = fixtures.one("v10-worked-loss")
        observations, _, _ = rows_of(fixture)
        before = reconcile.to_micros(fixture.manifest["window_start"]) - 1
        observations[0]["interval_start"] = sql_time(before)
        self.store(observations, [])
        self.assert_metrics_refuse(fixture, "observation out of range")

    def test_contradicting_rows_are_an_error(self):
        fixture = fixtures.one("v10-worked-loss")
        observations, _, report = rows_of(fixture)
        reject = {"kafka_topic": TOPIC, "kafka_partition": 0, "kafka_offset": 0, "reason": "INVALID_JSON",
                  "dataset_id": fixture.dataset, "run_id": "r1", "delivery_index": 0,
                  "raw_line_sha256": "0" * 64, "raw_size": 1, "broker_time": BROKER_TIME}
        self.store(observations, [reject])
        with self.assertRaises(reconcile.IntegrityError):
            reconcile.build(self.db, report, fixture.manifest)

    def test_a_run_that_is_still_loading_is_refused(self):
        fixture = fixtures.one("v10-worked-loss")
        observations, _, report = rows_of(fixture)
        self.store(observations[:-1], [])
        with self.assertRaises(reconcile.RunNotComplete):
            reconcile.build(self.db, report, fixture.manifest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
