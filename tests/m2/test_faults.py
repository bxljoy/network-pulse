"""Phase 4: outages, rebalances, shutdown and lost offsets, with 100,000 records.

Each test breaks one thing while records are flowing. Afterwards the stored result must equal
M1's np-eval exactly. Uses the real topic and tables, and resets them first.
"""

import fcntl
import json
import os
import signal
import subprocess
import threading
import time
import unittest

import fixtures
import np
from clickhouse_http import read_password
from pipeline import BUILD, Consumer, Pipeline

# Small batches make a run last long enough to break something in the middle of it.
SLOW = ("--batch-rows", "500")


class Faults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Pipeline()
        cls.p.reset()
        cls.large = cls.p.generate("m2-large", nodes=100, per_node=1000)
        cls.small = cls.p.generate("m2-small", nodes=100, per_node=2)

    @classmethod
    def tearDownClass(cls):
        cls.p.folder.cleanup()

    def setUp(self):
        # Runs last, also after a failure, so that the next test finds both servers.
        self.addCleanup(np.compose, "up", "--detach", "--wait", capture_output=True)
        self.p.empty_tables()
        np.usage_check()

    def consumer(self, *flags):
        consumer = Consumer(*flags)
        self.addCleanup(consumer.kill)
        return consumer

    def send(self, data=None):
        data = data or self.large
        return self.p.produce(data.input, data.dataset)

    def assert_complete(self, report, data=None):
        self.p.wait(report, 180)
        self.assertEqual(self.p.differences(data or self.large, report), [])

    def stop_clickhouse(self):
        np.compose("stop", "clickhouse", capture_output=True)

    def start_clickhouse(self):
        np.compose("up", "--detach", "--wait", "clickhouse", capture_output=True)

    def assert_never_left(self, consumer):
        self.assertEqual([], [line for line in consumer.lines if "PollExceeded" in line or "MAXPOLL" in line])

    # --- AC9 -----------------------------------------------------------------------------

    def test_ac09_a_second_consumer_joins_and_leaves(self):
        self.p.db.run("SYSTEM STOP MERGES observations")   # so that repeated rows stay visible
        self.addCleanup(self.p.db.run, "SYSTEM START MERGES observations")
        report = self.send()
        first = self.consumer("--batch-rows", "200")
        first.wait_until("the first has stored something", lambda: first.stored() > 2_000)

        second = self.consumer("--batch-rows", "200")
        second.wait_until("the second has stored something", lambda: second.stored() > 2_000)
        code, _ = second.terminate()
        self.assertEqual(code, 0, second.lines[-3:])

        third = self.consumer("--batch-rows", "200")
        third.wait_until("the third has stored something", third.stored)
        third.kill()   # this one leaves without a word
        behind = self.p.ingest("wait-for", "--report", str(report), "--timeout", "1", ok=False)
        self.assertEqual(behind.returncode, 4, "the run must still be going on")

        self.assert_complete(report)
        rebalances = len(first.events("revoked"))
        self.assertGreaterEqual(rebalances, 3)
        rows = self.p.count("observations")
        print(f"\nAC9: {rebalances} rebalances, 100000 records, {rows} rows stored")

    # --- AC10 ----------------------------------------------------------------------------

    def outage(self, *flags, second=False):
        """ClickHouse is away for 25 seconds. The consumer must poll at least every 10."""
        flags = ("--max-poll-interval-ms", "10000", *flags)
        consumer = self.consumer(*flags)
        consumer.wait_for_line('"assigned"')
        self.stop_clickhouse()
        stopped = time.monotonic()
        report = self.send()
        consumer.wait_until("paused", lambda: consumer.events("paused"))
        if second:
            other = self.consumer(*flags)
            other.wait_for_line('"assigned"')
            consumer.wait_until("assigned again", lambda: len(consumer.events("assigned")) == 2)
            self.assertTrue(consumer.events("assigned")[1]["paused"])
            # From the first moment, not only from the next health line on.
            received = consumer.events("assigned")[1]["received"]
        before = consumer.wait_for_health("unhealthy", lambda h: not h["healthy"] and h["paused"])
        time.sleep(max(0, 25 - (time.monotonic() - stopped)))
        after = consumer.wait_for_health("still paused", lambda h: h["paused"])
        received = received if second else before["received"]
        self.assertEqual(received, after["received"], "paused means that nothing arrives")
        self.start_clickhouse()
        self.assert_complete(report)
        self.assert_never_left(consumer)
        self.assertEqual(len(consumer.events("revoked")), 1 if second else 0, "no unplanned rebalance")
        last = consumer.wait_for_health("caught up", lambda h: h["healthy"] and h["lag"] == 0)
        if second:
            # The first gets partitions back that it lost while they were paused. They must
            # not stay paused. 200 records do not fill the queue: another pause and resume
            # would hide the mistake.
            self.assertEqual(other.terminate()[0], 0, other.lines[-3:])
            consumer.wait_until("all three again", lambda: len(consumer.events("assigned")) == 3)
            self.assert_complete(self.send(self.small), self.small)
            last = consumer.wait_for_health("caught up again", lambda h: h["lag"] == 0)
        memory = consumer.memory_mib()
        self.assertLess(memory, 256)
        print(f"\nAC10 {flags[2:]}: received {after['received']} during the outage, {last['retries']} retries, "
              f"longest overflow {last['longest_overflow']}, peak memory {memory:.0f} MiB")
        return last

    def test_ac10_outage_longer_than_the_poll_interval(self):
        self.outage()

    def test_ac10_outage_with_an_overflowing_queue_and_a_rebalance(self):
        last = self.outage("--queue-records", "300", "--batch-rows", "400", second=True)
        self.assertGreater(last["longest_overflow"], 0)

    # --- AC11 ----------------------------------------------------------------------------

    def check_exit(self, code, start, received):
        """Compares the exit code with what Kafka and ClickHouse say. Call it before a restart.

        `received` is the only number that comes from the program: Kafka does not know it. The
        "complete" flag in the log is not used. Returns how many records are committed.
        """
        end = {p: int(offset) for p, offset in self.p.committed().items()}
        stored = self.p.stored_offsets()
        for p in end:
            missing = set(range(int(start[p]), end[p])) - stored[p]
            self.assertEqual(missing, set(), f"partition {p}: committed, but not stored")
        committed = sum(end[p] - int(start[p]) for p in end)
        everything = committed >= received and all(o < end[p] for p in end for o in stored[p])
        self.assertEqual(code, 0 if everything else 4, f"{committed} of {received} committed")
        return committed

    def test_ac11_sigterm_under_load(self):
        start = self.p.committed()
        report = self.send()
        consumer = self.consumer(*SLOW)
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        code, seconds = consumer.terminate()
        self.assertLess(seconds, 10)
        received = consumer.events("stopped")[0]["received"]
        committed = self.check_exit(code, start, received)
        self.assertLess(committed, 100_000, "it must stop in the middle")
        print(f"\nAC11 under load: exit {code} after {seconds:.1f} s, "
              f"received {received}, committed {committed}")
        self.consumer()
        self.assert_complete(report)

    def test_ac11_sigterm_during_an_outage(self):
        start = self.p.committed()
        consumer = self.consumer(*SLOW)
        report = self.send()
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        self.stop_clickhouse()
        consumer.wait_for_line("insert_retry")
        code, seconds = consumer.terminate()
        self.assertEqual(code, 4)
        self.assertLess(seconds, 10)
        self.start_clickhouse()
        committed = self.check_exit(code, start, 100_000)
        print(f"\nAC11 during an outage: exit {code} after {seconds:.1f} s, committed {committed}")
        self.consumer()
        self.assert_complete(report)

    def test_ac11_sigterm_while_kafka_is_down(self):
        """Not required by AC11. Everything is stored, but the last commit cannot succeed."""
        start = self.p.committed()
        consumer = self.consumer(*SLOW)
        report = self.send()
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        np.compose("kill", "kafka", capture_output=True)
        before = len(consumer.events("stored"))
        consumer.wait_until("stored after the last commit", lambda: len(consumer.events("stored")) > before)
        code, seconds = consumer.terminate()
        self.assertEqual(code, 4, consumer.lines[-3:])
        self.assertLess(seconds, 10.5)
        np.compose("up", "--detach", "--wait", "kafka", capture_output=True)
        committed = self.check_exit(code, start, 100_000)
        print(f"\nSIGTERM while Kafka is down: exit {code} after {seconds:.1f} s, committed {committed}")
        self.consumer()
        self.assert_complete(report)

    def test_review_b1_sigterm_just_after_losing_the_partitions(self):
        """The partitions are gone, so nothing looks open. But the work is not done."""
        start = self.p.committed()
        report = self.send()
        consumer = self.consumer("--batch-rows", "200")
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        # Asleep for longer than the session timeout of 10 seconds: Kafka gives it up.
        consumer.process.send_signal(signal.SIGSTOP)
        time.sleep(13)
        consumer.process.send_signal(signal.SIGCONT)
        consumer.wait_for_line('"revoked"')
        code, seconds = consumer.terminate()
        received = consumer.events("stopped")[0]["received"]
        committed = self.check_exit(code, start, received)
        self.assertLess(committed, received, "the test must leave something undone")
        self.assertEqual(code, 4)
        self.assertLess(seconds, 10)
        print(f"\nB1: exit {code} after {seconds:.1f} s, received {received}, committed {committed}")
        self.consumer()
        self.assert_complete(report)

    def test_review_b2_sigterm_while_nobody_reads_the_log(self):
        """A log line that cannot be written blocks its thread. The process must still end."""
        start = self.p.committed()
        report = self.send()
        reader, writer = os.pipe()
        self.addCleanup(os.close, reader)
        flags = fcntl.fcntl(writer, fcntl.F_GETFL)
        fcntl.fcntl(writer, fcntl.F_SETFL, flags | os.O_NONBLOCK)
        try:
            while True:
                os.write(writer, b"x" * 512)
        except BlockingIOError:
            fcntl.fcntl(writer, fcntl.F_SETFL, flags)
        os.read(reader, 4096)   # room for the first few lines only
        process = subprocess.Popen([BUILD / "np-ingest", "run", *SLOW], stderr=writer,
                                   env={**os.environ, "CLICKHOUSE_PASSWORD": read_password()})
        os.close(writer)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)

        # Stuck: something is committed, not everything, and it does not change any more.
        deadline = time.monotonic() + 60
        before, now = None, self.p.committed()
        while now == start or now != before:
            self.assertLess(time.monotonic(), deadline, f"not stuck: {now}")
            time.sleep(5)
            before, now = now, self.p.committed()
        self.assertIsNone(process.poll())

        asked = time.monotonic()
        process.send_signal(signal.SIGTERM)
        code = process.wait(20)
        seconds = time.monotonic() - asked
        committed = self.check_exit(code, start, 100_000)
        self.assertEqual(code, 4)
        self.assertLess(committed, 100_000, "it must have been stuck in the middle")
        self.assertLess(seconds, 11)
        print(f"\nB2: exit {code} after {seconds:.1f} s, committed {committed}")
        self.consumer()
        self.assert_complete(report)

    # --- AC13 ----------------------------------------------------------------------------

    def test_ac13_deleted_records_stop_the_consumer(self):
        self.addCleanup(self.p.reset)   # the rest of this topic is of no use afterwards
        report = self.send()
        before = self.p.committed()
        ends = {p: e["next_offset"] for p, e in json.loads(report.read_text())["partitions"].items()}
        low = ends["1"] - 5
        request = json.dumps({"version": 1, "partitions": [{"topic": np.TOPIC, "partition": 1, "offset": low}]})
        np.compose("exec", "-T", "kafka", "sh", "-c", "cat > /tmp/delete.json", input=request)
        np.must(np.kafka_tool("kafka-delete-records", "--offset-json-file", "/tmp/delete.json"))

        consumer = self.consumer()
        self.assertEqual(consumer.wait_for_exit(), 4)
        print("\nAC13:", consumer.lines[-1])
        self.assertIn(f"telemetry.raw.v1 partition 1: committed offset {before['1']}, "
                      f"but Kafka has {low} to {ends['1']}", consumer.lines[-1])
        self.assertNotIn("partition 0", consumer.lines[-1])
        self.assertEqual(self.p.committed()["1"], before["1"])
        refused = self.p.ingest("init-group", ok=False)
        self.assertEqual(refused.returncode, 4)

    def test_ac13_a_group_without_offsets_does_not_start(self):
        consumer = self.consumer("--group", "never-initialized")
        self.assertEqual(consumer.wait_for_exit(), 4)
        self.assertIn("partition 2 has no committed offset", consumer.lines[-1])

    # --- AC16 ----------------------------------------------------------------------------

    def test_ac16_broker_restart_while_consuming(self):
        report = self.send()
        consumer = self.consumer(*SLOW)
        consumer.wait_until("under way", lambda: consumer.stored() > 2_000)
        np.compose("restart", "kafka", capture_output=True)
        np.compose("up", "--detach", "--wait", "kafka", capture_output=True)
        self.assertLess(consumer.stored(), 100_000, "the restart must be in the middle")
        self.assert_complete(report)
        self.assertIsNone(consumer.process.poll())

    def test_ac16_broker_restart_while_producing(self):
        consumer = self.consumer()
        consumer.wait_for_line('"assigned"')
        np.compose("stop", "kafka", capture_output=True)
        reports = []
        sender = threading.Thread(target=lambda: reports.append(self.send()))
        sender.start()
        consumer.wait_for_health("Kafka is down", lambda h: h["kafka"] == "down" and not h["healthy"])
        np.compose("up", "--detach", "--wait", "kafka", capture_output=True)
        sender.join()
        self.assertEqual(len(reports), 1, "the producer gave up")
        self.assert_complete(reports[0])

    # --- AC18 ----------------------------------------------------------------------------

    def test_ac18_lag_and_freshness(self):
        small = fixtures.one("golden-v2")
        consumer = self.consumer()
        self.p.wait(self.p.produce(small.input, small.dataset))
        idle = consumer.wait_for_health("no lag", lambda h: h["lag"] == 0)
        later = consumer.wait_for_health("still idle", lambda h: h["lag"] == 0)
        self.assertGreater(later["freshness_ms"], idle["freshness_ms"], "an idle source looks old")
        self.stop_clickhouse()
        lags = []
        for count in (1, 2):
            report = self.p.produce(small.input, small.dataset)
            at_least = count * json.loads(report.read_text())["records"]
            lags.append(consumer.wait_for_health("lag", lambda h: (h["lag"] or 0) >= at_least)["lag"])
        self.start_clickhouse()
        self.p.wait(report)
        end = consumer.wait_for_health("no lag again", lambda h: h["lag"] == 0 and h["healthy"])
        self.assertEqual(end["queue"], 0)
        print(f"\nAC18: lag 0, then {lags} during the outage, then 0. Freshness when idle: "
              f"{idle['freshness_ms']} and {later['freshness_ms']} ms")


if __name__ == "__main__":
    unittest.main(verbosity=2)
