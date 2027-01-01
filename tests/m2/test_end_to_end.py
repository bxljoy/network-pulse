"""Phase 3: file -> Kafka -> np-ingest -> ClickHouse, compared with the approved M1 results.

Uses the real topic and tables, and resets them first. Run it with `make m2-test`.
"""

import hashlib
import json
import subprocess
import time
import unittest

import fixtures
import np
import reconcile
from clickhouse_http import ClickHouseError
from pipeline import Consumer, Pipeline


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Pipeline()
        cls.p.reset()

    @classmethod
    def tearDownClass(cls):
        cls.p.folder.cleanup()

    def setUp(self):
        self.p.empty_tables()

    def consumer(self, *flags, **options):
        consumer = Consumer(*flags, **options)
        self.addCleanup(consumer.kill)
        return consumer

    def assert_equals_m1(self, fixture, report):
        self.assertEqual(self.p.differences(fixture, report), [])

    def metrics(self, fixture):
        return reconcile.load_metrics(self.p.db, fixture.dataset, fixture.manifest)

    def test_ac01_every_fixture_equals_m1(self):
        consumer = self.consumer()
        equal = {}
        for fixture in fixtures.load():
            with self.subTest(fixture.name):
                self.p.empty_tables()
                report = self.p.produce(fixture.input, fixture.dataset)
                self.p.wait(report)
                self.assert_equals_m1(fixture, report)
                status = fixture.expected["status"]
                equal[status] = equal.get(status, 0) + 1
        self.assertIsNone(consumer.process.poll())
        print(f"\nAC1: {sum(equal.values())} fixtures equal M1: {equal}")

    def test_ac03_sending_again_changes_nothing(self):
        fixture = fixtures.one("golden-v2")
        first = self.consumer()
        one = self.p.produce(fixture.input, fixture.dataset)
        self.p.wait(one)
        first.kill()
        events = self.p.db.rows(reconcile.sql_file("events.sql"), dataset=fixture.dataset)
        metrics, rows = self.metrics(fixture), self.p.count("observations")
        self.assertEqual(metrics, fixture.expected["aggregates"])

        self.consumer("--batch-rows", "3")
        two = self.p.produce(fixture.input, fixture.dataset)
        self.p.wait(two)
        self.assertEqual(self.p.db.rows(reconcile.sql_file("events.sql"), dataset=fixture.dataset), events)
        self.assertEqual(self.metrics(fixture), metrics)
        self.assertGreater(self.p.count("observations"), rows, "the second run must really be stored")
        for report in (one, two):
            self.assert_equals_m1(fixture, report)

    def test_ac05_conflict_across_runs_and_a_restart(self):
        fixture = fixtures.one("v10-worked-loss")
        lines = fixture.input.read_bytes().splitlines()
        changed = json.loads(lines[0])
        changed["bytes_delta"] += 1   # the event ID does not cover this field
        other = self.p.write("changed.jsonl", json.dumps(changed).encode() + b"\n")
        for order in ((fixture.input, other), (other, fixture.input)):
            with self.subTest(order=[path.name for path in order]):
                self.p.empty_tables()
                for path in order:
                    consumer = self.consumer()
                    self.p.wait(self.p.produce(path, fixture.dataset))
                    consumer.kill()
                with self.assertRaisesRegex(ClickHouseError, "dataset is conflicted"):
                    self.metrics(fixture)

    def mixed(self):
        """60 records on all three partitions, every third one broken. There is no approved
        result for this file, so M1's own np-eval gives the expected one."""
        golden = fixtures.one("golden-v2")
        valid = golden.input.read_bytes().splitlines()
        lines = []
        for i in range(20):
            lines += [valid[i % len(valid)], valid[(i + 1) % len(valid)],
                      b'{"node_id":"node-%d","broken' % i if i % 2 else b'{"node_id":"node-%d"}' % i]
        source = self.p.write("mixed.jsonl", b"\n".join(lines) + b"\n")
        done = subprocess.run([fixtures.ROOT / "build" / "np-eval", "--input", source,
                               "--manifest", golden.manifest_path], capture_output=True)
        expected = self.p.write("mixed.expected.json", done.stdout)
        return fixtures.Fixture("mixed", {"input": source, "manifest": golden.manifest_path,
                                          "expected": expected})

    def crash(self, point):
        """Stops the consumer at an exact point, kills it, and lets a normal one finish."""
        fixture = self.mixed()
        before = self.p.committed()
        # Everything is sent before the consumer starts, so one batch holds both kinds.
        report = self.p.produce(fixture.input, fixture.dataset)
        self.assertEqual(len(json.loads(report.read_text())["partitions"]), 3)
        for table in ("observations", "rejects"):   # so that repeated rows stay visible
            self.p.db.run(f"SYSTEM STOP MERGES {table}")
            self.addCleanup(self.p.db.run, f"SYSTEM START MERGES {table}")
        consumer = self.consumer(crash_point=point)
        consumer.wait_for_line(f"crash-point:{point}")
        stored = (self.p.count("observations"), self.p.count("rejects"))
        committed = self.p.committed()
        consumer.kill()

        self.consumer()
        self.p.wait(report)
        self.assert_equals_m1(fixture, report)
        self.assertEqual(committed, before, "nothing may be committed before both inserts")
        return stored, (self.p.count("observations"), self.p.count("rejects"))

    def test_ac06_kill_between_the_two_inserts(self):
        stored, after = self.crash("between-inserts")
        self.assertEqual((stored, after), ((40, 0), (80, 20)))

    def test_ac06_kill_between_insert_and_commit(self):
        stored, after = self.crash("before-commit")
        self.assertEqual((stored, after), ((40, 20), (80, 40)))

    def test_ac12_inserts_are_synchronous(self):
        self.consumer()
        fixture = fixtures.one("v06-x-plus-malformed")
        started = self.p.db.rows("SELECT toString(now64(6)) AS t")[0]["t"]
        self.p.wait(self.p.produce(fixture.input, fixture.dataset))
        self.p.db.run("SYSTEM FLUSH LOGS")
        rows = self.p.db.rows(
            "SELECT tables, Settings['async_insert'] AS async_insert FROM system.query_log "
            "WHERE type = 'QueryFinish' AND query_kind = 'Insert' AND has(databases, 'networkpulse') "
            "AND event_time_microseconds >= toDateTime64({t:String}, 6)", t=started)
        self.assertEqual({t for r in rows for t in r["tables"]},
                         {"networkpulse.observations", "networkpulse.rejects"})
        self.assertEqual({r["async_insert"] for r in rows}, {"0"})

    def test_ac12_a_silent_server_is_retried(self):
        fixture = fixtures.one("v10-worked-loss")
        consumer = self.consumer()
        self.p.wait(self.p.produce(fixture.input, fixture.dataset))   # the connection works
        self.p.empty_tables()
        np.compose("pause", "clickhouse", capture_output=True)
        try:
            report = self.p.produce(fixture.input, fixture.dataset)
            started = time.monotonic()
            consumer.wait_for_line("insert_retry")
            waited = time.monotonic() - started
        finally:
            np.compose("unpause", "clickhouse", capture_output=True)
        self.p.wait(report)
        self.assert_equals_m1(fixture, report)
        print(f"\nAC12: gave up waiting after {waited:.0f} s, then finished the run")

    def test_ac12_a_missing_table_stops_without_a_commit(self):
        fixture = fixtures.one("v06-x-plus-malformed")
        before = self.p.committed()
        self.p.db.run("DROP TABLE rejects SYNC")
        try:
            consumer = self.consumer()
            report = self.p.produce(fixture.input, fixture.dataset)
            self.assertEqual(consumer.wait_for_exit(), 4)
        finally:
            np.setup()
        self.assertIn("this batch was not committed", consumer.lines[-1])
        self.assertEqual(self.p.committed(), before)
        self.consumer()
        self.p.wait(report)
        self.assert_equals_m1(fixture, report)

    def test_ac14_a_run_that_is_not_stored_is_refused(self):
        fixture = fixtures.one("v10-worked-loss")
        report = self.p.produce(fixture.input, fixture.dataset)
        done = self.p.ingest("wait-for", "--report", str(report), "--timeout", "1", ok=False)
        self.assertEqual(done.returncode, 4)
        self.assertIn("not stored yet", done.stderr)
        command = ["/opt/homebrew/bin/python3.14", "-E", "-s", "-B", fixtures.ROOT / "infra" / "reconcile.py",
                   "--report", report, "--manifest", fixture.manifest_path]
        refused = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.consumer()
        self.p.wait(report)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_ac15_messages_that_np_produce_never_sends(self):
        good = "np-dataset-id:ds,np-run-id:odd,np-delivery-index:{}"
        long = "a" * 200_000
        cases = [
            # (headers, value, reason, stored dataset, stored index)
            (good.format(0), "NULL", "TRANSPORT_INVALID", "ds", 0),
            (good.format(1), "", "INVALID_JSON", "ds", 1),
            (good.format(2), "x" * 65_536, "INVALID_JSON", "ds", 2),
            (good.format(3), "x" * 65_537, "LINE_TOO_LARGE", "ds", 3),
            ("np-dataset-id:ds,np-run-id:odd", "no index", "TRANSPORT_INVALID", "ds", None),
            ("np-run-id:odd,np-delivery-index:5", "no dataset", "TRANSPORT_INVALID", "", 5),
            (good.format(6) + ",np-dataset-id:ds", "repeated dataset", "TRANSPORT_INVALID", "", 6),
            (good.format(100_000), "index too big", "TRANSPORT_INVALID", "ds", None),
            (good.format("07"), "index not canonical", "TRANSPORT_INVALID", "ds", None),
            (good.format(8).replace(":ds", f":{long}"), "very long dataset", "TRANSPORT_INVALID", "", 8),
            (good.format(9).replace(":ds", ":d s"), "illegal dataset", "TRANSPORT_INVALID", "", 9),
        ]
        text = "".join(f"{headers}\t{value}\n" for headers, value, *_ in cases)
        sent = subprocess.run(
            [*np.COMPOSE, "exec", "-T", "kafka", "/opt/kafka/bin/kafka-console-producer.sh",
             "--bootstrap-server", "127.0.0.1:9092", "--topic", np.TOPIC,
             "--reader-property", "parse.headers=true", "--reader-property", "null.marker=NULL"],
            input=text, text=True, capture_output=True)
        self.assertEqual(sent.returncode, 0, sent.stderr)
        self.consumer()
        deadline = time.monotonic() + 30
        while self.p.count("rejects") < len(cases) and time.monotonic() < deadline:
            time.sleep(0.2)
        rows = self.p.db.rows("SELECT * FROM rejects")
        self.assertEqual(len(rows), len(cases))
        self.assertEqual(self.p.count("observations"), 0)
        by_hash = {row["raw_line_sha256"]: row for row in rows}
        for _, value, reason, dataset, index in cases:
            with self.subTest(value[:30]):
                null = value == "NULL"
                row = by_hash[None if null else hashlib.sha256(value.encode()).hexdigest()]
                self.assertEqual((row["reason"], row["dataset_id"], row["run_id"], row["delivery_index"],
                                  row["raw_size"]), (reason, dataset, "odd", index, None if null else len(value)))

    def test_group_commands_refuse_while_it_matters(self):
        """R4: Kafka protects a group that is in use."""
        done = self.p.ingest("init-group", ok=False)
        self.assertEqual(done.returncode, 4)
        self.assertIn("already has committed offsets", done.stderr)

        self.consumer().wait_for_line('"assigned"')
        before = self.p.committed()
        with self.assertRaisesRegex(SystemExit, "nothing was reset"):
            np.reset()
        self.assertEqual(self.p.committed(), before)

        # A group with a member but without offsets: here only the broker can refuse.
        member = subprocess.Popen(
            [*np.COMPOSE, "exec", "-T", "kafka", "timeout", "20", "/opt/kafka/bin/kafka-console-consumer.sh",
             "--bootstrap-server", "127.0.0.1:9092", "--topic", np.TOPIC, "--group", "busy-group",
             "--command-property", "enable.auto.commit=false"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(member.wait)
        deadline = time.monotonic() + 15
        while "console-consumer" not in np.kafka_tool(
                "kafka-consumer-groups", "--describe", "--members", "--group", "busy-group")[1]:
            self.assertLess(time.monotonic(), deadline, "the other member never joined")
        done = self.p.ingest("init-group", "--group", "busy-group", ok=False)
        self.assertEqual(done.returncode, 4, done.stdout)
        print("\nR4:", done.stderr.strip())


if __name__ == "__main__":
    unittest.main(verbosity=2)
