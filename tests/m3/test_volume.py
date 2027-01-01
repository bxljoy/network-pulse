"""100,000 records through the whole pipeline and np-api: AC3 and AC22.

The numbers describe this machine on this day. Only the limits are tested, never the speed.
"""

import threading
import time
import unittest

import api
import np
from pipeline import Consumer, Pipeline
from test_load import Containers, LIMITS_MIB

LIMITS = {**LIMITS_MIB, "networkpulse-postgres-1": 512, "np-api": 128}


class Volume(unittest.TestCase):
    def test_ac03_ac22_100000_records(self):
        LIMITS_MIB["networkpulse-postgres-1"] = 512   # Containers measures what is listed there
        p = Pipeline()
        self.addCleanup(p.folder.cleanup)
        p.reset()
        api.clear_devices()
        began = p.db.rows("SELECT toString(now64(6)) AS t")[0]["t"]
        data = p.generate("m3-load", nodes=100, per_node=1000)
        server = api.Api()
        self.addCleanup(lambda: server.process.poll() is None and server.process.kill())
        containers = Containers()
        self.addCleanup(containers.stop)
        consumer = Consumer()
        self.addCleanup(consumer.kill)
        consumer.wait_for_line('"assigned"')
        api.import_devices(*[(f"node-{i:04}", "r", "d") for i in range(1, 101)])

        p.wait(p.produce(data.input, data.dataset))
        self.compare(server, data)

        # Three copies of every record, and requests while the consumer is inserting.
        reports = [p.produce(data.input, data.dataset) for _ in range(2)]
        statuses, running, lock = {}, True, threading.Lock()

        def ask(path):
            while running:
                answer = server.nodes(data.dataset) if path == "nodes" else server.all_windows(data)[0]
                key = (answer.status, answer.code)
                with lock:
                    statuses[key] = statuses.get(key, 0) + 1
                time.sleep(0.05)   # each request needs a new local port

        threads = [threading.Thread(target=ask, args=(name,)) for name in ("nodes", "metrics", "nodes", "metrics")]
        for thread in threads:
            thread.start()
        for report in reports:
            p.wait(report, 180)
        time.sleep(3)
        running = False
        for thread in threads:
            thread.join()
        self.assertLessEqual(set(statuses), {(200, None), (503, "busy")})
        seconds = self.compare(server, data)
        nodes = server.nodes(data.dataset, limit=200)
        self.assertEqual(sum(int(n["observed"]["observation_count"]) for n in nodes.body["nodes"]), 100_000)
        self.assertEqual(sum(n["registry"] is not None for n in nodes.body["nodes"]), 100)
        print(f"\nAC3: 100000 records equal np-eval. Rows stored at the end: {p.count('observations')}. "
              f"Metrics {seconds * 1000:.0f} ms, nodes {nodes.seconds * 1000:.0f} ms. Answers under load: {statuses}")

        peaks = {"np-ingest": consumer.memory_mib(), "np-api": server.memory_mib(), **containers.stop()}
        print("AC22: peaks in MiB: " + ", ".join(f"{n} {m:.0f} of {LIMITS[n]}" for n, m in peaks.items()))
        p.db.run("SYSTEM FLUSH LOGS")
        for row in self.queries(p.db, began):
            print("AC22:", row)
            self.assertEqual(row["failed"], 0)
            self.assertLess(row["most_rows"], 2_000_000)
            self.assertLess(row["most_mib"], 512)
        self.assertEqual(peaks.keys(), LIMITS.keys())
        for name, mib in peaks.items():
            self.assertLess(mib, LIMITS[name], name)
        np.usage()   # fails above 5 GiB
        self.assertEqual(server.stop()[0], 0)
        self.assertEqual(consumer.terminate()[0], 0)
        api.clear_devices()
        api.check_leaks()

    def queries(self, db, began):
        """What ClickHouse wrote down about our queries, by a name that only one file has."""
        return db.rows("""SELECT multiIf(position(query, 'AS window_start_us') > 0, 'metrics',
                position(query, 'AS first_labels') > 0, 'nodes', position(query, 'AS rejected') > 0, 'rejects',
                'other') AS name, count() AS n, max(read_rows) AS most_rows,
                round(max(memory_usage) / 1048576) AS most_mib, max(query_duration_ms) AS most_ms,
                countIf(exception_code != 0) AS failed
            FROM system.query_log WHERE user = 'np_api' AND type != 'QueryStart'
                AND event_time_microseconds > {began:String} GROUP BY name ORDER BY name""", began=began)

    def compare(self, server, data):
        answer, windows = server.all_windows(data)
        self.assertEqual(windows, [{**w, "coverage": "unknown"} for w in data.expected["aggregates"]])
        self.assertEqual(answer.body["data_status"]["catch_up"]["status"], "caught_up")
        return answer.seconds


if __name__ == "__main__":
    unittest.main(verbosity=2)
