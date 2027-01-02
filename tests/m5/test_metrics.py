"""Are the numbers of np-ingest and np-api right? AC3, AC4, AC6, AC7 and AC8.

Needs no Prometheus. It resets the topic and the tables, and stops and freezes containers.
"""

import json
import re
import socket
import subprocess
import time
import unittest

import obs  # first: it makes the other folders importable
import api
import np
from pipeline import BUILD, Consumer, Pipeline
from clickhouse_http import read_password

INGEST, API = 19464, 19465   # not the usual ones, so that running programs are not disturbed
REASONS = {"DATASET_MISMATCH", "DOMAIN_RANGE", "DUPLICATE_KEY", "FIELD_SHAPE", "IDENTITY_MISMATCH",
           "INVALID_JSON", "LINE_TOO_LARGE", "SCHEMA_VERSION", "TRANSPORT_INVALID"}
ROUTES = {"GET /healthz", "GET /readyz", "GET /v1/devices", "GET /v1/devices/{node_id}",
          "GET /v1/datasets/{dataset_id}/metrics", "GET /v1/datasets/{dataset_id}/nodes", "none"}
LABELS = {"outcome": {"accepted", "rejected", "ok", "failed"}, "reason": REASONS,
          "cause": {"network", "timeout", "server"}, "result": {"ok", "failed"},
          "partition": {"0", "1", "2"}, "state": {"caught_up", "behind", "gap", "unknown"},
          "dependency": {"kafka", "clickhouse", "postgresql"}, "route": ROUTES,
          "store": {"clickhouse", "postgresql"}, "kind": {"busy", "too_large", "unavailable"}}
p = server = None
texts = []   # every scrape of this file, for the last two tests


def setUpModule():
    global p, server
    api.start_all()
    p = Pipeline()
    server = api.Api("--metrics-listen", f"127.0.0.1:{API}")


def tearDownModule():
    api.start_all()
    server.stop()
    p.reset()
    p.folder.cleanup()
    api.clear_devices()


def scrape(port):
    found = obs.scrape(port)
    texts.append(found.text)
    return found


def listening(pid):
    """The addresses on which a process listens, as macOS sees them."""
    text = subprocess.run(["lsof", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-P", "-n", "-Fn"],
                          capture_output=True, text=True).stdout
    return {line[1:] for line in text.splitlines() if line.startswith("n")}


class Metrics(unittest.TestCase):
    def setUp(self):
        p.reset()
        self.addCleanup(api.start_all)

    def consumer(self, *flags):
        consumer = Consumer("--metrics-listen", f"127.0.0.1:{INGEST}", *flags)
        self.addCleanup(consumer.kill)
        consumer.wait_for_line('"started"')
        return consumer

    def mixed(self):
        """A file whose rejects are known, because each broken line is broken here."""
        good, other = p.generate("m5-mixed", nodes=10, per_node=20), p.generate("m5-other", nodes=1, per_node=1)
        lines = good.input.read_bytes().splitlines()
        first = json.loads(lines[0])
        change = lambda **fields: json.dumps({**first, **fields}, separators=(",", ":")).encode()  # noqa: E731
        broken = {
            "INVALID_JSON": [b"{", b"not json", b'{"a":1'],
            "DUPLICATE_KEY": [lines[0].replace(b"{", b'{"region":"x",', 1)],
            "SCHEMA_VERSION": [change(schema_version="9.9")],
            "FIELD_SHAPE": [change(unexpected="1"), change(region=5)],
            "DOMAIN_RANGE": [change(packets_sent=1, packets_lost=2)],
            "IDENTITY_MISMATCH": [change(event_id="0" * 64)],
            "DATASET_MISMATCH": [other.input.read_bytes().splitlines()[0]],
            "LINE_TOO_LARGE": [b"x" * 65_537],
        }
        path = p.write("mixed.jsonl", b"\n".join(lines + [x for xs in broken.values() for x in xs]) + b"\n")
        return path, good.dataset, len(lines), {reason: len(xs) for reason, xs in broken.items()}

    def test_ac03_the_counts_are_right(self):
        path, dataset, valid, broken = self.mixed()
        p.db.run("SYSTEM STOP MERGES observations")   # so that the repeated rows can be counted
        self.addCleanup(p.db.run, "SYSTEM START MERGES observations")
        consumer = self.consumer()
        before = scrape(INGEST)
        self.assertEqual(before.sum("np_ingest_records_total"), 0)
        for _ in range(2):   # the same file twice: every number doubles
            report = p.produce(path, dataset)
        # One message without the headers that a record needs.
        np.compose("exec", "-T", "-e", "KAFKA_HEAP_OPTS=-Xmx128m", "kafka", "/opt/kafka/bin/kafka-console-producer.sh",
                   "--bootstrap-server", "127.0.0.1:9092", "--topic", np.TOPIC, input="x\n", capture_output=True)
        p.wait(report)
        total = 2 * (valid + sum(broken.values())) + 1
        obs.wait_until("everything committed", lambda: scrape(API).sum("np_kafka_committed_offset") == total)

        m, a, asked = scrape(INGEST), scrape(API), time.time()
        want = {reason: 2.0 * broken.get(reason, 0) for reason in REASONS} | {"TRANSPORT_INVALID": 1.0}
        self.assertEqual(m.all("np_ingest_rejects_total"), want)
        self.assertEqual(m.all("np_ingest_records_total"), {"accepted": 2 * valid, "rejected": total - 2 * valid})
        # Against the tables ...
        rows = p.db.rows("SELECT reason, count() AS n FROM rejects GROUP BY reason")
        self.assertEqual({row["reason"]: int(row["n"]) for row in rows}, {r: n for r, n in want.items() if n})
        self.assertEqual(int(p.count("observations")), 2 * valid)
        self.assertEqual(m.get("np_ingest_stored_records_total"), total)
        # ... and against Kafka.
        ends = {q: float(end) for q, end in p.committed().items()}
        self.assertEqual(a.all("np_kafka_committed_offset"), ends)
        self.assertEqual(a.all("np_kafka_log_end_offset"), ends)
        self.assertEqual(a.all("np_kafka_lag_records"), dict.fromkeys("012", 0))
        self.assertEqual(a.all("np_kafka_catch_up_state"), {"caught_up": 1, "behind": 0, "gap": 0, "unknown": 0})
        self.assertEqual(a.all("np_dependency_up"), {"kafka": 1, "clickhouse": 1, "postgresql": 1})

        batches = len(consumer.events("stored"))
        self.assertEqual(m.get("np_ingest_insert_seconds_count", outcome="ok"), batches)
        self.assertEqual(m.get("np_ingest_insert_seconds_count", outcome="failed"), 0)
        self.assertEqual(m.sum("np_ingest_insert_retries_total"), 0)
        self.assertGreater(m.all("np_ingest_commits_total")["ok"], 0)
        self.assertEqual((m.get("np_ingest_assigned_partitions"), m.get("np_ingest_queue_capacity_records"),
                          m.get("np_ingest_queue_records"), m.get("np_ingest_paused")), (3, 20_000, 0, 0))
        self.assertLess(asked - m.get("np_ingest_loop_timestamp_seconds"), 1)
        self.assertGreater(m.get("np_ingest_cpu_seconds_total"), 0)
        peak = m.get("np_ingest_max_resident_bytes") / 2**20
        self.assertTrue(5 < peak < 256, peak)
        print(f"\nAC3: {total} records, rejects {want}, {batches} batches, peak resident memory {peak:.0f} MiB")

    def test_ac03_requests(self):
        before = scrape(API)
        for path, token, status in (("/v1/devices", None, 401), ("/v1/devices?limit=x", 1, 400), ("/v1/nothing", 1, 404),
                                    ("/v1/devices", 1, 200), ("/v1/devices", 1, 200), ("/v1/devices/none", 1, 404)):
            answer = server.get(path, **({} if token else {"token": None}))
            self.assertEqual(answer.status, status)
        after = scrape(API)
        grown = {(dict(labels)["route"], dict(labels)["code"]): after.series[name, labels] - before.series.get((name, labels), 0)
                 for name, labels in after.series if name == "np_api_requests_total"}
        devices = "GET /v1/devices"
        self.assertEqual({key: n for key, n in grown.items() if n}, {
            ("none", "401"): 1, ("none", "404"): 1, (devices, "400"): 1, (devices, "200"): 2,
            (devices + "/{node_id}", "404"): 1})
        self.assertEqual(after.get("np_api_request_seconds_count", route=devices)
                         - before.get("np_api_request_seconds_count", route=devices), 3)

    def test_ac04_dead_programs(self):
        data = p.generate("m5-dead", nodes=10, per_node=10)
        consumer = self.consumer()
        p.wait(p.produce(data.input, data.dataset))
        obs.wait_until("lag 0", lambda: scrape(API).all("np_kafka_lag_records") == dict.fromkeys("012", 0))
        consumer.kill()
        self.assertRaises(ConnectionRefusedError, scrape, INGEST)
        p.produce(data.input, data.dataset)
        behind = scrape(API)
        self.assertEqual(behind.sum("np_kafka_lag_records"), 100, "the lag grows without the consumer")
        self.assertEqual(behind.get("np_kafka_catch_up_state", state="behind"), 1)

    def test_ac04_kafka_is_down(self):
        consumer = self.consumer()
        consumer.wait_for_line('"assigned"')
        obs.wait_until("a value", lambda: scrape(API).get("np_kafka_stored_through_timestamp_seconds"))
        for how, back in (("stop", "start"), ("pause", "unpause")):
            with self.subTest(how):
                value = scrape(API).get("np_kafka_stored_through_timestamp_seconds")
                np.compose(how, "kafka", capture_output=True)
                down = scrape(API)
                self.assertEqual(down.get("np_dependency_up", dependency="kafka"), 0)
                for name in ("log_end_offset", "committed_offset", "lag_records"):
                    self.assertEqual(down.all(f"np_kafka_{name}"), {}, "unknown is absent, and not 0")
                self.assertEqual(down.get("np_kafka_catch_up_state", state="unknown"), 1)
                self.assertEqual(down.get("np_kafka_stored_through_timestamp_seconds"), value, "still true, but old")
                np.compose(back, "kafka", capture_output=True)
                api.start_all()
                obs.wait_until("known again", lambda: len(scrape(API).all("np_kafka_lag_records")) == 3)
                obs.wait_until("fresh again", lambda: (scrape(API).get("np_kafka_stored_through_timestamp_seconds")) > value)

    def test_ac04_one_partition_is_unknown(self):
        np.must(np.kafka_tool("kafka-consumer-groups", "--delete", "--group", np.GROUP))
        np.must(np.kafka_tool("kafka-consumer-groups", "--group", np.GROUP, "--topic", f"{np.TOPIC}:0,1",
                              "--reset-offsets", "--to-earliest", "--execute"))
        found = scrape(API)
        self.assertEqual(found.all("np_kafka_lag_records"), {"0": 0, "1": 0})
        self.assertEqual(found.get("np_kafka_catch_up_state", state="unknown"), 1)

    def test_ac04_the_consumer_hangs(self):
        data = p.generate("m5-hang", nodes=100, per_node=100)
        reader, writer = obs.blocked_log()
        env = {"CLICKHOUSE_PASSWORD": read_password()}
        process = subprocess.Popen([BUILD / "np-ingest", "run", "--batch-rows", "100", "--metrics-listen",
                                    f"127.0.0.1:{INGEST}"], stderr=writer, env=env)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        p.produce(data.input, data.dataset)

        def stuck():
            return time.time() - scrape(INGEST).get("np_ingest_loop_timestamp_seconds") > 6
        obs.wait_until("the loop stands still", stuck, 60, 1)
        first, _ = scrape(INGEST), time.sleep(2)
        self.assertEqual(first.get("np_ingest_loop_timestamp_seconds"),
                         scrape(INGEST).get("np_ingest_loop_timestamp_seconds"), "it answers, but nothing moves")

    def test_ac05_a_reset_ends_the_old_value(self):
        data = p.generate("m5-reset", nodes=10, per_node=10)
        first = self.consumer()
        p.wait(p.produce(data.input, data.dataset))
        name = "np_kafka_stored_through_timestamp_seconds"
        obs.wait_until("a value", lambda: scrape(API).get(name))
        self.assertEqual(first.terminate()[0], 0)
        before = scrape(API).get(name)
        self.assertIsNotNone(before)
        # The hardest case: when the next scrape comes, the new topic is already longer than the
        # old one was. Only the topic's ID shows the difference.
        longer = p.generate("m5-longer", nodes=10, per_node=50)
        p.reset()
        p.produce(longer.input, longer.dataset)
        found = scrape(API)
        self.assertIsNone(found.get(name), "the old value belongs to the old topic")
        self.assertEqual(found.sum("np_kafka_lag_records"), 500)
        self.assertIsNone(scrape(API).get(name))
        self.consumer()
        obs.wait_until("a new value", lambda: scrape(API).get(name))
        self.assertGreater(scrape(API).get(name), before)
        self.assertLess(time.time() - scrape(API).get(name), 2)

    def test_ac08_off_by_default_and_only_on_this_machine(self):
        plain = Consumer()
        self.addCleanup(plain.kill)
        plain.wait_for_line('"assigned"')
        self.assertEqual(listening(plain.process.pid), set())
        measured = self.consumer()
        self.assertEqual(listening(measured.process.pid), {f"127.0.0.1:{INGEST}"})
        self.assertEqual(listening(server.process.pid), {f"127.0.0.1:{api.PORT}", f"127.0.0.1:{API}"})
        # A taken port, or one that others could reach: it ends before it joins the group.
        for address, text in ((f"127.0.0.1:{INGEST}", "cannot listen"), ("0.0.0.0:19466", "loopback")):
            refused = Consumer("--metrics-listen", address)
            self.addCleanup(refused.kill)
            self.assertEqual(refused.wait_for_exit(), 4)
            self.assertIn(text, " ".join(refused.lines))
            self.assertNotIn("started", " ".join(refused.lines))

    def test_ac08_bad_clients(self):
        self.consumer()
        for port in (INGEST, API):
            with self.subTest(port):
                slow = socket.create_connection(("127.0.0.1", port))
                slow.sendall(b"GET /met")
                large = socket.create_connection(("127.0.0.1", port))
                try:
                    large.sendall(b"GET /" + b"x" * 100_000)
                except OSError:
                    pass   # the program has already hung up
                for request in (b"POST /metrics HTTP/1.1\r\nHost: x\r\n\r\n", b"GET /v1/devices HTTP/1.1\r\nHost: x\r\n\r\n"):
                    wrong = socket.create_connection(("127.0.0.1", port), timeout=10)
                    wrong.sendall(request)
                    self.assertRegex(wrong.recv(100), rb"^HTTP/1.1 40[45]")
                    wrong.close()
                started = time.monotonic()
                scrape(port)
                self.assertLess(time.monotonic() - started, 4)
                slow.close()
                large.close()

    def test_ac08_the_contract_port_is_unchanged(self):
        self.assertEqual(server.get("/metrics").status, 404)
        self.assertEqual(server.get("/metrics", token=None).status, 401)

    def test_ac08_a_frozen_store_costs_only_its_own_value(self):
        slowest = {}
        for service, name in (("clickhouse", "clickhouse"), ("postgres", "postgresql"), ("kafka", "kafka")):
            with self.subTest(service):
                with api.Paused(service):
                    started = time.monotonic()
                    found = scrape(API)
                    slowest[name] = round(time.monotonic() - started, 1)
                self.assertLess(slowest[name], 4)
                self.assertEqual(found.all("np_dependency_up"),
                                 {d: float(d != name) for d in ("kafka", "clickhouse", "postgresql")})
                api.start_all()
        print(f"\nAC8: a scrape with a frozen store, in seconds: {slowest}")

    def test_zz_ac06_ac07_series_labels_and_leaks(self):
        """Runs last and looks at everything that the other tests have scraped."""
        data = p.generate("m5-leaks", nodes=5, per_node=5)
        self.consumer()
        p.wait(p.produce(data.input, data.dataset))
        server.nodes(data.dataset)
        both = scrape(INGEST), scrape(API)
        count = sum(len(m.series) for m in both)
        self.assertLess(count, 400)
        for text in texts:
            for (name, labels) in obs.Metrics(text).own():
                for label, value in labels:
                    if label == "code":
                        self.assertRegex(value, r"^[2-5]\d\d$")
                    elif label != "le":
                        self.assertIn(value, LABELS[label], name)
        everything = "\n".join(texts)
        for name, secret in obs.secrets().items():
            self.assertNotIn(secret, everything, name)
        for pattern in (r"m5-", r"\brun-\d", r"node-\d", r"region-1", r"[0-9a-f]{64}"):
            self.assertIsNone(re.search(pattern, everything), pattern)
        print(f"\nAC6: {count} series ({len(both[0].series)} np-ingest, {len(both[1].series)} np-api), {len(texts)} scrapes checked")


if __name__ == "__main__":
    unittest.main(verbosity=2)
