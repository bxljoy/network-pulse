"""The API's two dataset endpoints on stored rows, without Kafka messages.

AC1, AC2, AC4, AC16, AC21, and the ClickHouse parts of AC10, AC11 and AC19. The rows come
from the approved M1 fixtures, and the approved M1 results are the expected answers. The
tests empty the real local tables first.
"""

import collections
import json
import socket
import subprocess
import threading
import time
import unittest

import api
import fixtures
import reconcile
from clickhouse_http import ClickHouse, ClickHouseError
from test_storage import observation, rows_of

MINUTE = 60_000_000
START = reconcile.to_micros("2026-01-01T00:00:00.000000Z")
server = db = None


def setUpModule():
    global server, db
    db = ClickHouse()
    api.clear_devices()
    for table in ("observations", "rejects"):
        db.run(f"SYSTEM STOP MERGES {table}")   # so that a second copy stays until a test merges
    server = api.Api()


def tearDownModule():
    for table in ("observations", "rejects"):
        db.run(f"SYSTEM START MERGES {table}")
        db.run(f"TRUNCATE TABLE {table}")
    server.stop()
    api.check_leaks()


def store(observations, rejects=()):
    for table, rows in (("observations", observations), ("rejects", list(rejects))):
        db.run(f"TRUNCATE TABLE {table}")
        db.insert(table, rows)


def event(number, at, node="node-A", region="r1", domain="d1", latency=10, **other):
    """One valid observation whose interval starts at the given time."""
    record = {"dataset_id": "hand", "event_id": f"{number:064x}", "node_id": node, "source_seq": number,
              "interval_us": 1_000_000, "observed_at": reconcile.to_text(at + 1_000_000), "region": region,
              "network_domain": domain, "bytes_delta": 100, "packets_sent": 10, "packets_lost": 1,
              "latency_us": latency, **other}
    return observation(record, "r1", number, number % 3, number, "0" * 64)


def stable(answer):
    """An answer without what differs between two requests."""
    body = json.loads(answer.text)
    body["data_status"].pop("catch_up")
    body.pop("request_id", None)
    return answer.status, body


class Fixtures(unittest.TestCase):
    def test_every_fixture_once_twice_and_merged(self):
        """AC1, AC2 and AC21. Incomplete datasets are compared too, as far as M1 has numbers."""
        kinds = collections.Counter()
        for fixture in fixtures.load():
            with self.subTest(fixture.name):
                observations, rejects, _ = rows_of(fixture)
                store(observations, rejects)
                first = self.check(fixture, observations, rejects, kinds)
                db.insert("observations", observations[::-1])
                db.insert("rejects", rejects[::-1])
                self.assertEqual(db.rows("SELECT count() AS n FROM observations")[0]["n"], 2 * len(observations))
                self.assertEqual(self.check(fixture, observations, rejects), first)
                for table in ("observations", "rejects"):
                    db.run(f"SYSTEM START MERGES {table}")
                    db.run(f"OPTIMIZE TABLE {table} FINAL")
                    db.run(f"SYSTEM STOP MERGES {table}")
                self.assertEqual(db.rows("SELECT count() AS n FROM observations")[0]["n"], len(observations))
                self.assertEqual(self.check(fixture, observations, rejects), first)
        print(f"\nfixtures, each stored once, twice and merged: {dict(kinds)}")
        self.assertEqual((kinds["complete"], kinds["complete, no observations"], kinds["conflicted"]), (60, 7, 11))

    def check(self, fixture, observations, rejects, kinds=None):
        status = fixture.expected["status"]
        answer, windows = server.all_windows(fixture)
        nodes = server.nodes(fixture.dataset, limit=200)
        rejected = str(len([r for r in rejects if r["dataset_id"] == fixture.dataset]))
        self.assertEqual(answer.body["data_status"]["completeness"], {"status": "unknown", "rejected_records": rejected})
        if not observations:
            status += ", no observations"
            for a in (answer, nodes):
                self.assertEqual((a.status, a.code), (404, "dataset_not_found"))
                self.assertEqual(a.body["data_status"]["event_freshness"],
                                 {"newest_observed_at": None, "newest_broker_time": None})
        elif status == "conflicted":
            self.check_conflict(fixture, observations, answer, nodes)
        else:
            self.assertEqual(answer.status, 200, answer.text)
            self.assertEqual({w["coverage"] for w in windows}, {"unknown"})
            if fixture.expected["aggregates"]:
                approved = [{**w, "coverage": "unknown"} for w in fixture.expected["aggregates"]]
                self.assertEqual(windows, approved)
            self.check_nodes(observations, nodes)
            newest = max(r["observed_at"] for r in observations).replace(" ", "T") + "Z"
            self.assertEqual(answer.body["data_status"]["event_freshness"]["newest_observed_at"], newest)
        if kinds is not None:
            kinds[status] += 1
        return stable(answer), windows, stable(nodes)

    def check_conflict(self, fixture, observations, answer, nodes):
        hashes = collections.defaultdict(set)
        for row in observations:
            hashes[row["event_id"]].add(row["payload_hash"])
        ids = sorted(e for e, found in hashes.items() if len(found) > 1)
        self.assertTrue(ids)
        width = int(fixture.manifest["window_us"])
        far = reconcile.to_micros(fixture.manifest["window_end"]) + 5 * width
        hidden = [server.metrics(fixture.dataset, far, far + width, width),
                  server.all_windows(fixture, region="nowhere")[0], server.nodes(fixture.dataset, after="zzzz")]
        for a in [answer, nodes, *hidden]:
            self.assertEqual((a.status, a.code), (409, "dataset_conflicted"))
            self.assertEqual((a.body["conflicting_events"], a.body["event_ids"]), (str(len(ids)), ids[:100]))
            self.assertNotIn("windows", a.body)
            self.assertNotIn("nodes", a.body)

    def check_nodes(self, observations, nodes):
        """Counted again in Python, from the rows."""
        events = {row["event_id"]: row for row in observations}.values()
        expected = {}
        for name in sorted({e["node_id"] for e in events}):
            mine = [e for e in events if e["node_id"] == name]
            times = sorted(e["interval_start"].replace(" ", "T") + "Z" for e in mine)
            expected[name] = (str(len(mine)), times[0], times[-1],
                              len({(e["region"], e["network_domain"]) for e in mine}))
        ours = {n["node_id"]: (n["observed"]["observation_count"], n["observed"]["first_interval_start"],
                               n["observed"]["last_interval_start"], len(n["observed"]["labels"]))
                for n in nodes.body["nodes"]}
        self.assertEqual(ours, expected)
        self.assertEqual(list(ours), sorted(ours))


class Ranges(unittest.TestCase):
    """AC4, with numbers worked out by hand."""

    def setUp(self):
        end = START + 2 * MINUTE
        store([event(1, START - 1), event(2, START), event(3, START + MINUTE - 1, region="r2", latency=20),
               event(4, START + MINUTE, node="node-B", latency=None), event(5, end - 1, node="node-B", domain="d2"),
               event(6, end, region="r2"), event(7, end + 50 * MINUTE)])

    def ask(self, **filters):
        answer = server.metrics("hand", START, START + 2 * MINUTE, MINUTE, **filters)
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual(answer.body["dataset_observations"], "7")
        windows = [(w["observation_count"], w["sample_count"], w["bytes_sum"], w["latency_sum_us"],
                    w["latency_p95_us"]) for w in answer.body["windows"]]
        return answer.body["outside_range"], windows

    def test_boundaries(self):
        self.assertEqual(self.ask(), ("3", [("2", "2", "200", "30", "20"), ("2", "1", "200", "10", "10")]))

    def test_filters(self):
        empty = ("0", "0", "0", "0", None)
        self.assertEqual(self.ask(region="r1"), ("2", [("1", "1", "100", "10", "10"), ("2", "1", "200", "10", "10")]))
        self.assertEqual(self.ask(region="r2"), ("1", [("1", "1", "100", "20", "20"), empty]))
        self.assertEqual(self.ask(node_id="node-B"), ("0", [empty, ("2", "1", "200", "10", "10")]))
        self.assertEqual(self.ask(network_domain="d2", node_id="node-B"), ("0", [empty, ("1", "1", "100", "10", "10")]))
        self.assertEqual(self.ask(region="r2", node_id="node-B"), ("0", [empty, empty]))
        self.assertEqual(self.ask(region="nowhere"), ("0", [empty, empty]))

    def test_times_before_1970_steps(self):
        """One microsecond before the range must not fall into the first window, for any width."""
        for width in (1, 7, 1_000_000):
            first = (START // width) * width + width
            store([event(1, first - 1), event(2, first)])
            answer = server.metrics("hand", first, first + 2 * width, width)
            self.assertEqual([w["observation_count"] for w in answer.body["windows"]], ["1", "0"])
            self.assertEqual(answer.body["outside_range"], "1")

    def test_more_than_100_conflicts(self):
        rows = [event(i, START) for i in range(120)]
        store(rows + [{**r, "payload_hash": "f" * 64, "kafka_offset": 1000 + i} for i, r in enumerate(rows)])
        answer = server.nodes("hand")
        self.assertEqual((answer.status, answer.body["conflicting_events"]), (409, "120"))
        self.assertEqual(answer.body["event_ids"], [r["event_id"] for r in rows[:100]])

    def test_a_dataset_with_only_rejects(self):
        store([], [{"kafka_topic": "t", "kafka_partition": 0, "kafka_offset": o, "reason": "INVALID_JSON",
                    "dataset_id": "hand", "run_id": "r", "delivery_index": o, "raw_line_sha256": "0" * 64,
                    "raw_size": 1, "broker_time": "2026-01-01 00:00:00.000"} for o in (1, 2, 2)])
        answer = server.nodes("hand")
        self.assertEqual((answer.status, answer.body["data_status"]["completeness"]["rejected_records"]), (404, "2"))


class Nodes(unittest.TestCase):
    """AC16."""

    def test_pages_labels_and_registry(self):
        rows = [event(i, START + i, node="many", region=f"r{i:02}") for i in range(11)]
        rows += [event(20 + i, START, node=f"n{i}") for i in range(5)]
        rows += [event(30, START, node="Upper"), event(31, START, node="_x"), event(32, START, node="-y")]
        store(rows)
        names = sorted({r["node_id"] for r in rows})   # by bytes, as in both stores
        api.import_devices(("many", "now", "core"), ("Upper", "now", "core"), ("unseen", "now", "core"))
        self.addCleanup(api.clear_devices)
        for limit in range(1, 10):
            found, after = [], {}
            while after is not None:
                answer = server.nodes("hand", limit=limit, **after)
                found += answer.body["nodes"]
                after = {"after": answer.body["next_after"]} if answer.body["next_after"] else None
            self.assertEqual([n["node_id"] for n in found], names)
        by_name = {n["node_id"]: n for n in found}
        self.assertEqual({n for n in names if by_name[n]["registry"]}, {"many", "Upper"})
        observed = by_name["many"]["observed"]
        self.assertEqual([l["region"] for l in observed["labels"]], [f"r{i:02}" for i in range(10)])
        self.assertTrue(observed["labels_truncated"])
        self.assertFalse(by_name["n0"]["observed"]["labels_truncated"])
        beyond = server.nodes("hand", after="zzz")
        self.assertEqual((beyond.status, beyond.body["nodes"], beyond.body["next_after"]), (200, [], None))

    def test_devices_page_in_the_same_order(self):
        names = ["a", "B", "_", "-", "Z9", "z", "a-1", "a_1", "A"]
        api.import_devices(*[(n, "r", "d") for n in names])
        self.addCleanup(api.clear_devices)
        for limit in (1, 2, 4, 9, 200):
            found, after = [], {}
            while after is not None:
                answer = server.get("/v1/devices", limit=limit, **after)
                found += [d["node_id"] for d in answer.body["devices"]]
                after = {"after": answer.body["next_after"]} if answer.body["next_after"] else None
            self.assertEqual(found, sorted(names))
        self.assertEqual(server.get("/v1/devices/Z9").body["region"], "r")
        self.assertEqual(server.get("/v1/devices/Z8").code, "device_not_found")


class TheApiUser(unittest.TestCase):
    """AC10 and AC11, asked directly and not through np-api."""

    def refused(self, sql, code, **params):
        with self.assertRaises(ClickHouseError) as caught:
            api.as_api_user().run(sql, **params)
        self.assertEqual(caught.exception.code, code, str(caught.exception)[:200])

    def test_rights(self):
        for sql in ("INSERT INTO observations (dataset_id) VALUES ('x')", "TRUNCATE TABLE rejects",
                    "ALTER TABLE rejects DELETE WHERE 1", "DROP TABLE observations",
                    "CREATE TABLE x (a Int8) ENGINE = Memory", "SELECT * FROM system.query_log",
                    "SYSTEM STOP MERGES observations", "KILL QUERY WHERE 1"):
            with self.subTest(sql):
                self.refused(sql, 497)
        for name in ("max_execution_time", "max_rows_to_read", "max_memory_usage", "readonly",
                     "max_concurrent_queries_for_user"):
            with self.subTest(name):
                self.refused(f"SELECT 1 SETTINGS {name} = 0", 164)
                self.refused(f"SET {name} = 0", 164)
        self.assertEqual(api.as_api_user().run("SELECT count() >= 0 FROM observations").strip(), "1")

    def test_settings(self):
        wanted = {"max_execution_time": "5", "max_rows_to_read": "2000000", "max_memory_usage": "536870912",
                  "max_concurrent_queries_for_user": "2", "readonly": "1", "join_use_nulls": "false",
                  "http_wait_end_of_query": "true", "cancel_http_readonly_queries_on_client_close": "true",
                  "http_write_exception_in_output_format": "false"}
        text = api.as_api_user().run("SELECT " + ", ".join(f"toString(getSetting('{name}'))" for name in wanted))
        self.assertEqual(dict(zip(wanted, text.split())), wanted)

    SLOW = "SELECT count() FROM numbers(1000000) AS a, numbers(1000000) AS b WHERE sipHash64(a.number, b.number) = 1"

    def test_limits(self):
        self.refused("SELECT sum(number) FROM numbers(2000001)", 158)
        self.refused("SELECT length(groupArray(repeat('x', 1000))) FROM numbers(1000000)", 241)
        started = time.monotonic()
        self.refused(self.SLOW, 159)
        self.assertLess(time.monotonic() - started, 7)

    def test_two_queries_at_a_time(self):
        threads = [threading.Thread(target=self.refused, args=(self.SLOW, 159)) for _ in range(2)]
        for thread in threads:
            thread.start()
        time.sleep(1)
        self.refused("SELECT 1", 202)
        for thread in threads:
            thread.join()


class Large(unittest.TestCase):
    """Limits and cancellation through np-api, with generated rows."""

    def fill(self, rows):
        for table in ("observations", "rejects"):
            db.run(f"TRUNCATE TABLE {table}")
        db.run("""INSERT INTO observations SELECT 'large', lower(hex(SHA256(toString(number)))), repeat('0', 64),
               'node-' || toString(number % 100), number, toDateTime64('2026-01-01 00:00:01', 6, 'UTC'), 1000000,
               toDateTime64('2026-01-01 00:00:00', 6, 'UTC'), 'r', 'd', 1, 1, 0, 1, 'run', number, repeat('0', 64),
               't', 0, number, toDateTime64('2026-01-01 00:00:00', 3, 'UTC') FROM numbers({n:UInt64})""", n=rows)

    def test_over_the_row_limit(self):
        self.fill(2_000_001)
        for answer in (server.metrics("large", START, START + MINUTE, MINUTE), server.nodes("large")):
            self.assertEqual((answer.status, answer.code), (422, "query_too_large"), answer.text)
            self.assertNotIn("windows", answer.body)

    def test_a_client_that_leaves_ends_its_query(self):
        """AC19 against the real server, and R4: how long does it take?"""
        self.fill(1_000_000)
        cancelled = 0
        for delay in (0.05, 0.1, 0.15, 0.2, 0.3):
            db.run("SYSTEM FLUSH LOGS")
            before = self.latest()
            connection = socket.create_connection(("127.0.0.1", api.PORT))
            connection.sendall(b"GET /v1/datasets/large/metrics?start=2026-01-01T00:00:00.000000Z&end=2026-01-01"
                               b"T00:01:00.000000Z&window_us=60000000 HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer "
                               + api.SECRETS["NP_API_TOKEN"].encode() + b"\r\n\r\n")
            time.sleep(delay)
            connection.close()
            left = time.monotonic()
            while db.rows("SELECT count() AS n FROM system.processes WHERE user = 'np_api'")[0]["n"]:
                self.assertLess(time.monotonic() - left, 5)
                time.sleep(0.02)
            seconds = time.monotonic() - left
            db.run("SYSTEM FLUSH LOGS")
            codes = [row["c"] for row in db.rows(
                "SELECT toInt64(exception_code) AS c FROM system.query_log WHERE user = 'np_api' AND type != 'QueryStart' "
                "AND event_time_microseconds > {t:String}", t=before)]
            if 394 in codes:   # QUERY_WAS_CANCELLED
                cancelled += 1
                print(f"\nclient left after {delay} s: the query was cancelled, gone {seconds * 1000:.0f} ms later")
        self.assertGreater(cancelled, 0)
        # The place is free again.
        self.assertIn(server.nodes("large").status, (200, 422))

    def latest(self):
        return db.rows("SELECT toString(now64(6)) AS t")[0]["t"]


if __name__ == "__main__":
    unittest.main(verbosity=2)
