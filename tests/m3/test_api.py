"""np-api with a finished run from np-produce and np-ingest: AC5, AC6, AC17 and AC20.

It resets the topic and the tables first.
"""

import subprocess
import tempfile
import threading
import time
import unittest

import api
from pipeline import Consumer, Pipeline

SECRET_NAMES = ("NP_API_TOKEN", "CLICKHOUSE_API_PASSWORD", "POSTGRES_API_PASSWORD")
p = data = server = None


def setUpModule():
    global p, data, server
    p = Pipeline()
    p.reset()
    api.clear_devices()
    data = p.generate("m3-small", nodes=5, per_node=200)
    consumer = Consumer()
    p.wait(p.produce(data.input, data.dataset))
    consumer.terminate()   # the source is idle and nobody consumes any more
    consumer.process.stderr.close()
    server = api.Api()


def tearDownModule():
    if server.process.poll() is None:
        server.stop()
    api.clear_devices()
    p.folder.cleanup()
    api.check_leaks()


class Answers(unittest.TestCase):
    def test_ac05_a_device_moves(self):
        names = [n["node_id"] for n in server.nodes(data.dataset).body["nodes"]]
        self.assertEqual(len(names), 5)
        api.import_devices(*[(n, "region-1", "core") for n in names])
        before, windows = server.all_windows(data)
        self.assertEqual(before.status, 200)
        by_region = server.all_windows(data, region="region-1")[1]
        api.import_devices((names[0], "region-9", "edge"))
        self.assertEqual(server.all_windows(data)[1], windows)
        self.assertEqual(server.all_windows(data, region="region-1")[1], by_region)
        moved = server.all_windows(data, region="region-9")[1]
        self.assertEqual({w["observation_count"] for w in moved}, {"0"}, "no telemetry came from there")
        node = next(n for n in server.nodes(data.dataset).body["nodes"] if n["node_id"] == names[0])
        labels = [(l["region"], l["network_domain"]) for l in node["observed"]["labels"]]
        self.assertEqual(labels, [("region-1", "core")])
        self.assertEqual((node["registry"]["region"], node["registry"]["network_domain"]), ("region-9", "edge"))
        self.assertEqual(server.get(f"/v1/devices/{names[0]}").body["region"], "region-9")

    def test_ac06_idle_source(self):
        """Everything is stored, the events are a year old, and nobody claims completeness."""
        answer, windows = server.all_windows(data)
        approved = [{**w, "coverage": "unknown"} for w in data.expected["aggregates"]]
        self.assertEqual(windows, approved)
        status = answer.body["data_status"]
        self.assertEqual(status["catch_up"]["status"], "caught_up")
        self.assertEqual({q["state"] for q in status["catch_up"]["partitions"]}, {"caught_up"})
        self.assertEqual(sum(int(q["committed"]) for q in status["catch_up"]["partitions"]), 1000)
        self.assertEqual(status["catch_up"]["consumer_group"], "Empty")
        self.assertLess(status["event_freshness"]["newest_observed_at"], "2026-01-02")
        self.assertGreater(status["event_freshness"]["newest_broker_time"], "2026-12")
        self.assertLess(status["catch_up"]["sampled_from"], status["catch_up"]["sampled_to"])
        self.assertEqual(status["completeness"], {"status": "unknown", "rejected_records": "0"})

    def test_a_dataset_that_does_not_exist(self):
        for answer in (server.nodes("nothing"), server.metrics("nothing", "2026-01-01T00:00:00.000000Z",
                                                              "2026-01-01T01:00:00.000000Z", 60_000_000)):
            self.assertEqual((answer.status, answer.code), (404, "dataset_not_found"))
            self.assertEqual(answer.body["data_status"]["catch_up"]["status"], "caught_up")

    def test_ac17_access(self):
        for path in ("/readyz", "/v1/devices", "/v1/devices/a", "/v1/datasets/a/nodes", "/v1/datasets/a/metrics",
                     "/unknown", "/", "/v1/devices/"):
            for token in (None, "wrong", api.SECRETS["NP_API_TOKEN"][:-1]):
                answer = server.get(path, token=token)
                self.assertEqual((answer.status, answer.code), (401, "unauthorized"), path)
        self.assertEqual(server.get("/healthz", token=None).status, 200)
        self.assertEqual(server.get("/readyz").body, {"clickhouse": "ok", "postgresql": "ok", "kafka": "ok"})
        self.assertEqual(server.get("/unknown").code, "not_found")
        self.assertEqual(server.get("/v1/devices", method="POST", body=b"{}").code, "method_not_allowed")
        self.assertEqual(server.get("/v1/devices", body=b"{}").code, "body_not_allowed")
        self.assertEqual(server.get("/v1/devices", x="y" * 9000).code, "uri_too_long")
        answer = server.nodes("x", after="'; SELECT 1 --")
        self.assertEqual(answer.code, "invalid_parameter")
        for name in ("Access-Control-Allow-Origin", "Access-Control-Allow-Methods"):
            self.assertNotIn(name, answer.headers)


class RegistryProgram(unittest.TestCase):
    def test_ac17_failures_say_nothing_secret(self):
        """check_leaks() also reads what these runs have written."""
        with tempfile.NamedTemporaryFile("w", suffix=".json") as file:
            file.write('[{"node_id": "bad name"}]')
            file.flush()
            self.assertNotEqual(api.registry("import", "--file", file.name, ok=False).returncode, 0)
        wrong = api.registry("migrate", ok=False, password="not-the-password")
        self.assertNotEqual(wrong.returncode, 0)
        self.assertNotIn("not-the-password", wrong.stdout + wrong.stderr)
        self.assertNotEqual(api.registry("migrate", "--postgres", "127.0.0.1:1", ok=False).returncode, 0)


class StartAndStop(unittest.TestCase):
    """AC20."""

    def refused(self, *flags, **changed):
        env = {name: api.SECRETS[name] for name in SECRET_NAMES} | changed
        done = subprocess.run([api.BUILD / "np-api", *flags], capture_output=True, text=True, timeout=10,
                              env={k: v for k, v in env.items() if v is not None})
        api.logs.append(done.stdout + done.stderr)
        self.assertEqual(done.returncode, 2)
        return done.stderr

    def test_refuses_to_start(self):
        for address in ("0.0.0.0:18081", ":18081", "localhost:18081", "[::]:18081"):
            self.assertIn("loopback", self.refused("--listen", address))
        for name in SECRET_NAMES:
            for value in (None, ""):
                self.assertIn(name, self.refused("--listen", "127.0.0.1:18081", **{name: value}))

    def test_sigterm_lets_a_request_finish(self):
        """ClickHouse is frozen for a moment, so the request is surely running."""
        results = {}
        with api.Paused("clickhouse"):
            request = threading.Thread(target=lambda: results.update(answer=server.nodes(data.dataset)))
            request.start()
            time.sleep(1)
            stopping = threading.Thread(target=lambda: results.update(stop=server.stop()))
            stopping.start()
            time.sleep(1)
            self.assertEqual(results, {})
        request.join()
        stopping.join()
        answer, (code, seconds) = results["answer"], results["stop"]
        self.assertEqual((answer.status, code), (200, 0))
        self.assertLess(seconds, 10)
        api.start_all()
        globals()["server"] = api.Api()


if __name__ == "__main__":
    unittest.main(verbosity=2)
