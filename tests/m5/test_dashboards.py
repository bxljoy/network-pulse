"""Prometheus and Grafana from the files in Git: AC9 (live part) and AC10."""

import json
import subprocess
import time
import unittest
import urllib.error
import urllib.request

import obs  # first: it makes the other folders importable
import api
from pipeline import Consumer, Pipeline

BOARDS = {"np-pipeline": "NetworkPulse: Pipeline", "np-api": "NetworkPulse: API, resources and SLOs"}


def grafana(path, body=None):
    request = urllib.request.Request(obs.GRAFANA + path, data=body and json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


class Dashboards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api.start_all()
        obs.compose("rm", "--stop", "--force", "grafana", capture_output=True)   # a new container each time
        obs.up()
        cls.p = Pipeline()
        cls.p.reset()
        cls.server = api.Api("--metrics-listen", "127.0.0.1:9465")
        cls.consumer = Consumer("--metrics-listen", "127.0.0.1:9464")
        cls.consumer.wait_for_line('"assigned"')

    @classmethod
    def tearDownClass(cls):
        cls.consumer.kill()
        cls.server.stop()
        cls.p.reset()
        cls.p.folder.cleanup()

    def test_p1_all_targets_are_up(self):
        """The containers reach ports that are open on the Mac's 127.0.0.1 only."""
        obs.wait_until("three targets", lambda: len(obs.query("up == 1")) == 3, 30)
        for target in obs.ask("/api/v1/targets")["data"]["activeTargets"]:
            self.assertEqual(target["lastError"], "")

    def test_p3_types_arrive(self):
        """Prometheus understands the Rust library's text format, with types and help."""
        obs.wait_until("scraped", lambda: obs.query("np_ingest_records_total"), 30)
        known = obs.ask("/api/v1/metadata")["data"]
        for name, kind in (("np_ingest_records_total", "counter"), ("np_ingest_insert_seconds", "histogram"),
                           ("np_ingest_paused", "gauge"), ("np_kafka_lag_records", "gauge")):
            self.assertEqual(known[name][0]["type"], kind)

    def test_every_query_is_accepted(self):
        queries = list(obs.dashboard_queries())
        for file, title, expression in queries:
            obs.query(expression)   # an error fails the test
        print(f"\nAC10: {len(queries)} queries accepted")

    def test_bad_states_do_not_look_good(self):
        """Every number on a tile says "unknown" without data. Two cases need their query too:
        a consumer that hangs, and the API's service levels while np-api is dead."""
        for path in (obs.OBS / "dashboards").glob("*.json"):
            for panel in json.loads(path.read_text())["panels"]:
                if panel["type"] in ("stat", "timeseries"):
                    self.assertEqual(panel["fieldConfig"]["defaults"]["noValue"], "unknown", panel["title"])
        tile = next(q for _, title, q in obs.dashboard_queries() if title == "np-ingest")
        self.assertEqual(obs.value(tile), 1)
        levels = [q for _, _, q in obs.dashboard_queries() if "np:api_" in q]
        self.assertEqual(len(levels), 6)
        for _ in range(3):
            self.server.get("/v1/devices")
            time.sleep(5)
        for query in levels:
            obs.wait_until("a value", lambda q=query: obs.value(q) is not None)
        self.server.stop()
        try:
            obs.wait_until("np-api is down", lambda: obs.value('up{job="np-api"}') == 0)
            for query in levels:
                self.assertIsNone(obs.value(query), query)
            self.assertIsNotNone(obs.value("np:api_availability:30m"), "the rule itself still has a number")
        finally:
            type(self).server = api.Api("--metrics-listen", "127.0.0.1:9465")

    def test_gaps_are_left_to_grafana(self):
        """Grafana 13.4 draws a line through every gap if a panel sets its own limit
        (insertNulls) and the data source reports an interval too. Without the setting it uses
        the step of the query. Seen in pictures of a real outage."""
        for path in (obs.OBS / "dashboards").glob("*.json"):
            self.assertNotIn("insertNulls", path.read_text())
            for panel in json.loads(path.read_text())["panels"]:
                self.assertFalse(panel.get("fieldConfig", {}).get("defaults", {}).get("custom", {}).get("spanNulls"))

    def test_grafana_shows_both_and_changes_nothing(self):
        self.assertEqual({d["uid"]: d["title"] for d in grafana("/api/search?type=dash-db")}, BOARDS)
        for uid in BOARDS:
            board = grafana(f"/api/dashboards/uid/{uid}")
            self.assertTrue(board["meta"]["provisioned"])
            self.assertFalse(board["meta"]["canSave"])
            self.assertIn("Not a proof of correctness", json.dumps(board["dashboard"]))
        # The way of a panel: from Grafana through the data source to Prometheus.
        obs.wait_until("scraped", lambda: obs.query("up == 1"), 30)
        answer = grafana("/api/ds/query", {"from": "now-5m", "to": "now", "queries": [
            {"refId": "A", "datasource": {"uid": "np-prometheus"}, "expr": "up", "instant": True}]})
        self.assertEqual(len(answer["results"]["A"]["frames"]), 3)
        for path, body in (("/api/datasources", {"name": "x"}), ("/api/dashboards/db", {"dashboard": {"title": "x"}}),
                           ("/api/users", None), ("/api/admin/settings", None)):
            with self.subTest(path), self.assertRaises(urllib.error.HTTPError) as refused:
                grafana(path, body)
            self.assertEqual(refused.exception.code, 403)
            refused.exception.close()

    def test_everything_is_open_on_this_machine_only(self):
        text = obs.compose("ps", "--format", "json", stdout=subprocess.PIPE).stdout
        ports = [(q["URL"], q["PublishedPort"]) for line in text.splitlines()
                 for q in json.loads(line)["Publishers"] if q["PublishedPort"]]
        self.assertEqual(sorted(ports), [("127.0.0.1", 3300), ("127.0.0.1", 9090)])

    def test_a_stopped_prometheus_leaves_a_gap(self):
        obs.wait_until("scraped", lambda: obs.query('up{job="np-api"}'), 30)
        time.sleep(10)
        obs.compose("stop", "prometheus", capture_output=True)
        stopped = time.time()
        time.sleep(25)
        obs.up()
        back = time.time()
        obs.wait_until("scraped again", lambda: (obs.value('timestamp(up{job="np-api"})') or 0) > back, 30)
        time.sleep(2)   # the last step of the query below must lie after that scrape
        # The same question that a graph asks.
        answer = obs.ask("/api/v1/query_range", query='up{job="np-api"}', start=stopped - 10, end=time.time(), step=1)
        seen = [float(t) for t, _ in answer["data"]["result"][0]["values"]]
        gaps = [b - a for a, b in zip(seen, seen[1:])]
        self.assertGreater(max(gaps), 10, "a graph must show a gap, and not a line")
        print(f"\nPrometheus was away at {time.strftime('%H:%M:%S', time.localtime(stopped))}; "
              f"the gap in a graph is {max(gaps):.0f} s")

    def test_p2_grafana_starts_without_a_network(self):
        """Only a loopback interface: no name can be resolved and nothing can be downloaded."""
        name = "networkpulse-obs-offline-test"
        remove = lambda: subprocess.run(["docker", "rm", "--force", name], capture_output=True)  # noqa: E731
        config = json.loads(obs.compose("config", "--format", "json", stdout=subprocess.PIPE).stdout)["services"]["grafana"]
        remove()
        self.addCleanup(remove)
        flags = [x for key, value in config["environment"].items() for x in ("--env", f"{key}={value}")]
        flags += [x for v in config["volumes"] for x in ("--volume", f"{v['source']}:{v['target']}:ro")]
        subprocess.run(["docker", "run", "--detach", "--name", name, "--network", "none", "--memory", "512m",
                        *flags, config["image"]], check=True, capture_output=True)

        def inside(path):
            done = subprocess.run(["docker", "exec", name, "wget", "-q", "-O", "-", f"http://127.0.0.1:3000{path}"],
                                  capture_output=True, text=True)
            return json.loads(done.stdout) if done.returncode == 0 else None
        took = obs.wait_until("healthy", lambda: inside("/api/health"), 120, 1)
        obs.wait_until("both dashboards", lambda: {d["uid"] for d in inside("/api/search?type=dash-db") or []} == set(BOARDS), 30, 1)
        self.assertEqual(inside("/api/dashboards/uid/np-pipeline")["dashboard"]["uid"], "np-pipeline")
        print(f"\nP2: without a network, Grafana was ready after {took:.0f} s")


if __name__ == "__main__":
    unittest.main(verbosity=2)
