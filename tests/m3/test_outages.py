"""Stalled partitions, lost records and stores that are down: AC7, AC8 and AC12.

It stops and pauses the containers, and resets the topic and the tables first.
"""

import json
import time
import unittest

import api
import np
from pipeline import Consumer, Pipeline

START, END, MINUTE = "2026-01-01T00:00:00.000000Z", "2026-01-01T02:00:00.000000Z", 60_000_000
DEADLINE = 10.5   # seconds, with a little room for the test itself
p = server = None


def setUpModule():
    global p, server
    p = Pipeline()
    server = api.Api()


def tearDownModule():
    api.start_all()
    server.stop()
    p.reset()
    p.folder.cleanup()
    api.clear_devices()
    api.check_leaks()


def catch_up(answer):
    body = answer.body["data_status"]["catch_up"]
    return body["status"], [q["state"] for q in body["partitions"]]


class Outages(unittest.TestCase):
    def setUp(self):
        p.reset()
        # Runs last, also after a failure.
        self.addCleanup(api.start_all)

    def metrics(self, dataset):
        return server.metrics(dataset, START, END, MINUTE)

    def count(self, answer):
        return sum(int(w["observation_count"]) for w in answer.body["windows"])

    def consume(self, *reports):
        consumer = Consumer()
        self.addCleanup(consumer.kill)
        for report in reports:
            p.wait(report)
        return consumer

    def test_ac07_one_partition_stalls(self):
        many, one = p.generate("m3-many", nodes=20, per_node=10), p.generate("m3-one", nodes=1, per_node=30)
        consumer = self.consume(p.produce(many.input, many.dataset))
        self.assertEqual(catch_up(self.metrics(many.dataset)), ("caught_up", ["caught_up"] * 3))
        self.assertEqual(self.metrics(many.dataset).body["data_status"]["catch_up"]["consumer_group"], "Stable")
        self.assertEqual(consumer.terminate()[0], 0)

        report = p.produce(one.input, one.dataset)   # one node means one partition
        partition = int(next(iter(json.loads(report.read_text())["partitions"])))
        answer = self.metrics(one.dataset)
        status, states = catch_up(answer)
        self.assertEqual((answer.status, answer.code, status), (404, "dataset_not_found", "behind"))
        self.assertEqual([i for i, s in enumerate(states) if s == "behind"], [partition])
        self.assertEqual(states.count("caught_up"), 2)
        lag = answer.body["data_status"]["catch_up"]["partitions"][partition]["lag"]
        self.assertEqual(lag, "30")
        # The stored dataset still answers, and says that something is missing.
        self.assertEqual((self.metrics(many.dataset).status, catch_up(self.metrics(many.dataset))[0]), (200, "behind"))

        self.consume(report)
        answer = self.metrics(one.dataset)
        self.assertEqual((answer.status, self.count(answer)), (200, 30))
        self.assertEqual(catch_up(answer), ("caught_up", ["caught_up"] * 3))

    def test_ac08_no_offset(self):
        np.must(np.kafka_tool("kafka-consumer-groups", "--delete", "--group", np.GROUP))
        answer = server.nodes("nothing")
        self.assertEqual((answer.status, *catch_up(answer)), (404, "unknown", ["no_offset"] * 3))
        self.assertEqual({q["committed"] for q in answer.body["data_status"]["catch_up"]["partitions"]}, {None})

    def test_ac08_gap(self):
        data = p.generate("m3-gap", nodes=20, per_node=10)
        p.produce(data.input, data.dataset)
        request = json.dumps({"version": 1, "partitions": [{"topic": np.TOPIC, "partition": 1, "offset": 2}]})
        np.compose("exec", "-T", "kafka", "sh", "-c", "cat > /tmp/delete.json", input=request)
        np.must(np.kafka_tool("kafka-delete-records", "--offset-json-file", "/tmp/delete.json"))
        self.assertEqual(catch_up(server.nodes(data.dataset)), ("gap", ["behind", "gap", "behind"]))

    def test_ac08_kafka_is_down(self):
        data = p.generate("m3-kafka", nodes=5, per_node=10)
        self.consume(p.produce(data.input, data.dataset)).terminate()
        for how in ("stop", "pause"):
            with self.subTest(how):
                np.compose(how, "kafka", capture_output=True)
                for answer in (self.metrics(data.dataset), server.nodes(data.dataset)):
                    self.assertEqual((answer.status, *catch_up(answer)), (200, "unknown", ["unavailable"] * 3))
                    self.assertIsNone(answer.body["data_status"]["catch_up"]["consumer_group"])
                    self.assertLess(answer.seconds, 3)
                ready = server.get("/readyz")
                self.assertEqual((ready.status, ready.body["kafka"]), (200, "unavailable"))
                np.compose("start" if how == "stop" else "unpause", "kafka", capture_output=True)
                api.start_all()
                self.recovers(lambda: catch_up(self.metrics(data.dataset))[0] == "caught_up")

    def recovers(self, condition, seconds=20):
        started = time.monotonic()
        while not condition():
            self.assertLess(time.monotonic() - started, seconds, "no recovery")
            time.sleep(0.2)

    def test_ac12_a_store_is_down(self):
        data = p.generate("m3-down", nodes=3, per_node=10)
        self.consume(p.produce(data.input, data.dataset)).terminate()
        names = [n["node_id"] for n in server.nodes(data.dataset).body["nodes"]]
        api.import_devices(*[(n, "r", "d") for n in names])
        asks = {"metrics": lambda: self.metrics(data.dataset), "nodes": lambda: server.nodes(data.dataset),
                "devices": lambda: server.get("/v1/devices"), "device": lambda: server.get(f"/v1/devices/{names[0]}"),
                "readyz": lambda: server.get("/readyz"), "healthz": lambda: server.get("/healthz")}
        needs = {"clickhouse": {"metrics", "nodes", "readyz"}, "postgres": {"nodes", "devices", "device", "readyz"}}
        slowest = {}
        for service, broken in needs.items():
            for how, back in (("stop", "start"), ("pause", "unpause")):
                with self.subTest(service, how=how):
                    np.compose("--profile", "m3", how, service, capture_output=True)
                    for name, ask in asks.items():
                        answer = ask()
                        self.assertEqual(answer.status, 503 if name in broken else 200, f"{name}: {answer.text[:300]}")
                        self.assertLess(answer.seconds, DEADLINE)
                        if name in broken and name != "readyz":
                            self.assertEqual(answer.code, "store_unavailable")
                            self.assertNotIn("registry", answer.body)
                        slowest[service, how] = max(slowest.get((service, how), 0), round(answer.seconds, 1))
                    np.compose("--profile", "m3", back, service, capture_output=True)
                    api.start_all()
                    # The same process works again, without a restart.
                    self.recovers(lambda: all(ask().status == 200 for ask in asks.values()))
                    self.assertTrue(all(n["registry"] for n in server.nodes(data.dataset).body["nodes"]))
        print(f"\nAC12: the slowest answer in seconds: {slowest}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
