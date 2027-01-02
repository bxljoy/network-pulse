"""The reliability experiments E0 to E10 (M5 specification, section 9).

Usage: experiments.py E0 E1 ... | cost

Each experiment breaks one thing, and then answers five questions in one JSON file in
docs/reviews/m5-impl/experiments/: what was broken, what was seen and after how long, what the
programs did, how it recovered, and whether the data is right. The numbers come from
Prometheus. The proof never does: it compares ClickHouse with M1's np-eval.

It resets the topic, the tables and the devices, and deletes no volume.
"""

import contextlib
import datetime
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request

import obs  # first: it makes the other folders importable
import api
import np
from clickhouse_http import read_password
from pipeline import BUILD, Consumer, Pipeline

RESULTS = obs.ROOT / "docs" / "reviews" / "m5-impl" / "experiments"
START, END, MINUTE = "2026-01-01T00:00:00.000000Z", "2026-01-01T02:00:00.000000Z", 60_000_000
FRESH = "np:fresh:bool == 1 and on() np:lag_records:sum < 2000"
VALUES = {
    "lag": "np:lag_records:sum", "age_s": "np:stored_age_seconds", "fresh": "np:fresh:bool",
    "queue": "np_ingest_queue_records", "paused": "np_ingest_paused", "pauses": "np_ingest_pauses_total",
    "stored": "np_ingest_stored_records_total", "received": "sum(np_ingest_records_total)",
    "retries": "sum(np_ingest_insert_retries_total)", "sink_retrying": "np_ingest_sink_retrying",
    "ingest_up": 'up{job="np-ingest"}', "api_up": 'up{job="np-api"}',
    "kafka": 'np_dependency_up{dependency="kafka"}', "clickhouse": 'np_dependency_up{dependency="clickhouse"}',
    "postgresql": 'np_dependency_up{dependency="postgresql"}',
    "insert_p95_s": "histogram_quantile(0.95, sum by (le) (rate(np_ingest_insert_seconds_bucket[1m])))",
    "api_p95_s": 'histogram_quantile(0.95, sum by (le) (rate(np_api_request_seconds_bucket{route=~"GET /v1/.*"}[1m])))',
    "errors_1m": 'sum(rate(np_api_requests_total{route=~"GET /v1/.*",code=~"5.."}[1m])) / (sum(rate(np_api_requests_total{route=~"GET /v1/.*"}[1m])) > 0)',
    "ingest_peak_mib": "np_ingest_max_resident_bytes / 2^20",
    "ingest_cores": "rate(np_ingest_cpu_seconds_total[1m])",
    "api_cores": 'rate(process_cpu_seconds_total{job="np-api"}[1m])',
}


def look():
    """All values at this moment. None means that Prometheus knows nothing."""
    found = {}
    for name, expression in VALUES.items():
        number = obs.value(expression)
        found[name] = None if number is None or number != number else round(number, 4)
    return found


class Traffic:
    """A thread that calls `step` again and again until it is stopped."""

    def __init__(self, step, pause):
        self.step, self.pause, self.running, self.error = step, pause, True, None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        next_at = time.monotonic()
        while self.running:
            try:
                self.step()
            except Exception as error:   # shown at the end, and then the experiment fails
                self.error = error
                return
            next_at = max(next_at + self.pause, time.monotonic() - self.pause)
            while self.running and time.monotonic() < next_at:
                time.sleep(0.05)

    def stop(self):
        self.running = False
        self.thread.join(120)
        if self.error:
            raise self.error


class Resources:
    """The highest memory and CPU use of all our containers."""

    def __init__(self):
        self.peaks = {}
        self.traffic = Traffic(self._sample, 3)

    def _sample(self):
        text = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}} {{.MemUsage}}"],
                              capture_output=True, text=True).stdout
        for line in text.splitlines():
            name, cpu, used = line.split()[:3]
            if name.startswith("networkpulse"):
                number, unit = used[:-3], used[-3:]
                if unit not in ("GiB", "MiB", "KiB"):
                    continue   # "0B" of a stopped container
                mib = float(number) * {"GiB": 1024, "MiB": 1, "KiB": 1 / 1024}[unit]
                peak = self.peaks.setdefault(name, {"mib": 0, "cpu_percent": 0})
                peak["mib"] = round(max(peak["mib"], mib))
                peak["cpu_percent"] = round(max(peak["cpu_percent"], float(cpu.rstrip("%"))))

    def stop(self):
        self.traffic.stop()
        return self.peaks


class Lab:
    """Everything that runs during the experiments."""

    def __init__(self):
        api.start_all()
        obs.up()
        self.p = Pipeline()
        self.p.reset()
        self.sets = [self.p.generate(f"m5-load-{i}", nodes=10, per_node=100) for i in range(10)]
        self.large = self.p.generate("m5-burst", nodes=100, per_node=1000)
        names = [f"node-{i}" for i in range(3)]
        api.import_devices(*[(n, "region-1", "core") for n in names])
        self.server = api.Api("--metrics-listen", "127.0.0.1:9465")
        self.consumer = None
        self.reports, self.sent, self.failed_sends = [], 0, 0
        self.origin = {}

    def close(self):
        api.start_all()
        if self.consumer:
            self.consumer.kill()
        self.server.stop()
        self.p.reset()
        self.p.folder.cleanup()
        api.clear_devices()
        api.check_leaks()

    # --- Programs ---

    def consume(self, *flags):
        self.consumer = Consumer("--metrics-listen", "127.0.0.1:9464", *flags)
        self.consumer.wait_for_line('"started"')
        return self.consumer

    def new_start(self, *flags):
        """A new topic, new tables, and a running consumer."""
        if self.consumer:
            self.consumer.kill()
        self.p.reset()
        self.reports, self.sent, self.failed_sends = [], 0, 0
        self.origin = {q: int(o) for q, o in self.p.committed().items()}
        reset_at = time.time()
        self.consume(*flags)
        # Prometheus still has the values of the experiment before. Only a time after the reset
        # shows that it has seen the new topic.
        obs.wait_until("fresh at the start", lambda: (
            obs.value("max(np_kafka_stored_through_timestamp_seconds)") or 0) > reset_at
            and obs.value('up{job="np-ingest"}') == 1 and obs.query(FRESH) and not obs.firing(), 90)

    def send(self, data):
        """One run. During a Kafka outage the producer gives up, and the run is sent again."""
        while True:
            try:
                self.reports.append((data, self.p.produce(data.input, data.dataset)))
                return
            except subprocess.CalledProcessError:
                self.failed_sends += 1
                time.sleep(1)

    def send_next(self):
        self.send(self.sets[self.sent % len(self.sets)])
        self.sent += 1

    def ask_api(self):
        data = self.sets[0]
        self.server.metrics(data.dataset, START, END, MINUTE)
        self.server.nodes(data.dataset)
        self.server.get("/v1/devices")

    @contextlib.contextmanager
    def load(self):
        """Sustained: 1,000 records every 5 seconds, and three API requests every second."""
        producer, client = Traffic(self.send_next, 5), Traffic(self.ask_api, 1)
        try:
            yield
        finally:
            producer.stop()
            client.stop()

    # --- Proof ---

    def no_gap(self):
        """Every committed position is stored. Returns how many are committed."""
        ends = {q: int(o) for q, o in self.p.committed().items()}
        stored = self.p.stored_offsets()
        for q, end in ends.items():
            missing = set(range(self.origin[q], end)) - stored[q]
            assert not missing, f"partition {q}: {len(missing)} committed, but not stored"
        return sum(ends[q] - self.origin[q] for q in ends)

    def prove(self):
        """Waits for the end, then compares every run with np-eval."""
        self.p.wait(self.reports[-1][1], 300)
        for data, report in self.reports:
            self.p.wait(report, 300)
            different = self.p.differences(data, report)
            assert different == [], f"{data.dataset}: {different[:3]}"
        records = sum(json.loads(report.read_text())["records"] for _, report in self.reports)
        return {"runs_equal_to_np_eval": len(self.reports), "records": records, "committed_without_a_gap": self.no_gap()}

    def positions_before(self, moment):
        """Per partition, the first position that reached Kafka at `moment` or later."""
        text = np.must(np.kafka_tool("kafka-get-offsets", "--topic", np.TOPIC, "--time", str(int(moment * 1000))))
        found = dict(line.split(":")[1:3] for line in text.splitlines() if line.startswith(np.TOPIC))
        ends = np.must(np.kafka_tool("kafka-get-offsets", "--topic", np.TOPIC))
        last = dict(line.split(":")[1:3] for line in ends.splitlines() if line.startswith(np.TOPIC))
        return {q: int(found.get(q) or last[q]) for q in last}

    def check_stored_through(self, before):
        """AC5: everything that reached Kafka before the reported time is in ClickHouse now."""
        stored = self.p.stored_offsets()
        for q, first in before.items():
            missing = set(range(self.origin[q], first)) - stored[q]
            assert not missing, f"partition {q}: {len(missing)} records before the reported time are missing"
        return sum(before[q] - self.origin[q] for q in before)


def stored_through():
    """The reported time, in the broker's clock, which has written the time of the records.

    If the virtual machine's clock is behind the Mac's, a record that arrived later can look
    earlier. So the difference is subtracted. It includes the time of the command itself, which
    makes the check a little weaker, and never wrong."""
    moment = obs.scrape(9465).get("np_kafka_stored_through_timestamp_seconds")
    behind = []
    for _ in range(3):
        there = float(np.compose("exec", "-T", "kafka", "date", "+%s.%N", stdout=subprocess.PIPE).stdout)
        behind.append(time.time() - there)
    return moment - max(0, min(behind))


class Story:
    """Collects one experiment's record."""

    def __init__(self, lab, name, fault):
        self.lab, self.resources = lab, Resources()
        self.r = {"experiment": name, "fault": fault, "started": now(), "signals_s": {}, "values": {}}
        self.fault_at = None

    def breaks(self):
        self.fault_at = time.monotonic()
        self.r["fault_at"] = now()

    def sees(self, name, condition, seconds=90):
        """How many seconds after the fault something became visible in Prometheus."""
        obs.wait_until(name, condition, seconds)
        self.r["signals_s"][name] = round(time.monotonic() - self.fault_at, 1)

    def alert(self, name, seconds=90):
        self.sees(name, lambda: name in obs.firing(), seconds)

    def note(self, when):
        self.r["values"][when] = look()

    def fixed(self):
        self.fixed_at = time.monotonic()
        self.r["repaired_after_s"] = round(self.fixed_at - self.fault_at, 1)

    def recovers(self, seconds=120):
        obs.wait_until("fresh again", lambda: obs.query(FRESH), seconds)
        self.r["fresh_again_s_after_repair"] = round(time.monotonic() - self.fixed_at, 1)
        obs.wait_until("no alert", lambda: not obs.firing(), seconds)
        self.r["no_alert_s_after_repair"] = round(time.monotonic() - self.fixed_at, 1)

    def says(self, **facts):
        self.r.setdefault("behavior", {}).update(facts)

    def end(self):
        self.r["proof"] = self.lab.prove()
        self.r["failed_producer_runs"] = self.lab.failed_sends
        self.r["resources"] = self.resources.stop()
        self.r["ingest_peak_footprint_mib"] = None
        if self.lab.consumer.process.poll() is None:
            self.r["ingest_peak_footprint_mib"] = round(self.lab.consumer.memory_mib())
        self.r["api_peak_footprint_mib"] = round(self.lab.server.memory_mib())
        self.r["ended"] = now()
        RESULTS.mkdir(parents=True, exist_ok=True)
        path = RESULTS / f"{self.r['experiment']}.json"
        path.write_text(json.dumps(self.r, indent=1) + "\n")
        print(f"{self.r['experiment']}: signals {self.r['signals_s']}, {self.r.get('behavior')}, "
              f"fresh {self.r.get('fresh_again_s_after_repair')} s after repair, proof {self.r['proof']}", flush=True)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def e0(lab):
    """Baseline."""
    lab.new_start()
    s = Story(lab, "E0", "none: 5 minutes of sustained load")
    with lab.load():
        time.sleep(300)
        s.note("at the end")
        window = "[4m]"
        s.says(
            age_mean_s=round(obs.value(f"avg_over_time(np:stored_age_seconds{window})"), 2),
            age_max_s=round(obs.value(f"max_over_time(np:stored_age_seconds{window})"), 2),
            lag_mean=round(obs.value(f"avg_over_time(np:lag_records:sum{window})")),
            lag_max=obs.value(f"max_over_time(np:lag_records:sum{window})"),
            insert_s={q: round(obs.value(f"histogram_quantile({q}, sum by (le) (rate(np_ingest_insert_seconds_bucket{window})))"), 4) for q in (0.5, 0.95, 0.99)},
            api_s={q: round(obs.value(f'histogram_quantile({q}, sum by (le) (rate(np_api_request_seconds_bucket{{route=~"GET /v1/.*"}}{window})))'), 4) for q in (0.5, 0.95, 0.99)},
            # Not the 30-minute rules: their window can still contain an earlier outage.
            availability=1 - obs.value(f'sum(increase(np_api_requests_total{{route=~"GET /v1/.*",code=~"5.."}}{window})) / sum(increase(np_api_requests_total{{route=~"GET /v1/.*"}}{window}))'),
            fast=obs.value(f'sum(increase(np_api_request_seconds_bucket{{route=~"GET /v1/.*",le="0.5"}}{window})) / sum(increase(np_api_request_seconds_count{{route=~"GET /v1/.*"}}{window}))'),
            fresh_share=round(obs.value(f"avg_over_time(np:fresh:bool{window})"), 4),
            alerts=sorted(obs.firing()))
        # AC10: every panel has data now. Only the list of firing alerts is empty, as it should be.
        empty = [(file, title) for file, title, expression in obs.dashboard_queries()
                 if not [v for _, v in obs.query(expression) if v == v]]
        s.says(dashboard_queries=len(list(obs.dashboard_queries())), empty_panels=empty)
        s.says(series=int(obs.value('sum(scrape_samples_scraped{job=~"np-.*"})')))
    s.end()


def e1(lab):
    """The consumer is killed."""
    lab.new_start()
    s = Story(lab, "E1", "kill -9 of np-ingest under load, for 30 seconds")
    with lab.load():
        time.sleep(30)
        s.note("before")
        s.breaks()
        lab.consumer.kill()
        s.sees("up is 0", lambda: obs.value('up{job="np-ingest"}') == 0)
        s.alert("IngestDown")
        s.says(committed_at_the_kill=lab.no_gap())
        s.says(records_before_the_reported_time=lab.check_stored_through(lab.positions_before(stored_through())))
        time.sleep(max(0, 30 - (time.monotonic() - s.fault_at)))
        s.note("during")
        assert s.r["values"]["during"]["lag"] >= 4000, "the lag must grow without the consumer"
        lab.consume()
        s.fixed()
        s.recovers()
        s.note("after")
    s.end()


def clickhouse_answers():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8123/ping", timeout=1) as answer:
            return answer.status == 200
    except OSError:
        return False


def sink_outage(lab, name, fault, how, back, seconds):
    lab.new_start("--queue-records", "5000")
    s = Story(lab, name, fault)
    with lab.load():
        time.sleep(30)
        s.note("before")
        s.breaks()
        np.compose(how, "clickhouse", capture_output=True)
        s.sees("np_dependency_up is 0", lambda: obs.value(VALUES["clickhouse"]) == 0)
        s.alert("DependencyDown")
        s.alert("SinkRetrying")
        s.alert("DataStale")
        s.sees("paused", lambda: obs.value("np_ingest_paused") == 1)
        time.sleep(max(0, seconds - 8 - (time.monotonic() - s.fault_at)))
        s.note("during")
        alive = lab.consumer.process.poll() is None
        s.says(consumer_still_runs=alive, first_error=lab.consumer.events("insert_retry")[0]["error"][:120],
               kinds=sorted({e["error"][:60] for e in lab.consumer.events("insert_retry")}))
        # The consumer sleeps for a moment, so that it cannot store anything before the check.
        before = lab.positions_before(stored_through())
        lab.consumer.process.send_signal(signal.SIGSTOP)
        np.compose(back, "clickhouse", capture_output=True)
        obs.wait_until("ClickHouse answers", clickhouse_answers, 60, 0.05)
        s.says(records_before_the_reported_time=lab.check_stored_through(before))
        lab.consumer.process.send_signal(signal.SIGCONT)
        s.fixed()
        api.start_all()
        s.recovers()
        s.note("after")
        s.says(unplanned_rebalances=len(lab.consumer.events("revoked")))
    s.end()


def e2a(lab):
    sink_outage(lab, "E2a", "ClickHouse stopped for 60 seconds under load", "stop", "start", 60)


def e2b(lab):
    sink_outage(lab, "E2b", "ClickHouse frozen for 90 seconds under load", "pause", "unpause", 90)


def e3(lab):
    """Kafka is away."""
    lab.new_start()
    s = Story(lab, "E3", "Kafka stopped for 60 seconds under load")
    with lab.load():
        time.sleep(30)
        s.note("before")
        s.breaks()
        np.compose("stop", "kafka", capture_output=True)
        s.sees("lag is absent", lambda: obs.value("np:lag_records:sum") is None and not obs.query("np_kafka_lag_records"))
        s.alert("DependencyDown")
        s.alert("LagUnknown")
        s.alert("DataStale")
        time.sleep(max(0, 60 - (time.monotonic() - s.fault_at)))
        s.note("during")
        assert s.r["values"]["during"]["lag"] is None and s.r["values"]["during"]["age_s"] > 30
        np.compose("up", "--detach", "--wait", "kafka", capture_output=True)
        s.fixed()
        s.recovers()
        s.note("after")
        s.says(consumer_still_runs=lab.consumer.process.poll() is None)
    s.end()


class SlowProxy:
    """Passes everything to ClickHouse, and holds back each answer for `delay` seconds."""

    def __init__(self, port, delay):
        self.delay = delay
        self.listener = socket.create_server(("127.0.0.1", port))
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            server = socket.create_connection(("127.0.0.1", 8123))
            threading.Thread(target=self._pass, args=(client, server, False), daemon=True).start()
            threading.Thread(target=self._pass, args=(server, client, True), daemon=True).start()

    def _pass(self, source, target, is_answer):
        try:
            while data := source.recv(65536):
                if is_answer:
                    time.sleep(self.delay)
                target.sendall(data)
        except OSError:
            pass
        for end in (source, target):
            with contextlib.suppress(OSError):
                end.shutdown(socket.SHUT_RDWR)

    def close(self):
        self.listener.close()


def e4(lab):
    """A slow sink."""
    proxy = SlowProxy(18123, 0)
    lab.new_start("--batch-rows", "500", "--clickhouse", "http://127.0.0.1:18123")
    s = Story(lab, "E4", "each answer of ClickHouse 1 second late, and 100,000 records at once")
    s.note("before")
    s.breaks()
    proxy.delay = 1
    lab.send(lab.large)
    s.sees("paused", lambda: obs.value("np_ingest_paused") == 1)
    s.sees("queue over 80%", lambda: (obs.value("np_ingest_queue_records / np_ingest_queue_capacity_records") or 0) > 0.8)
    s.alert("DataStale")
    time.sleep(30)
    s.note("during")
    first = lab.consumer.memory_mib()
    time.sleep(20)
    s.note("20 s later")
    during, later = s.r["values"]["during"], s.r["values"]["20 s later"]
    assert later["received"] - during["received"] < 20_000, "what is received must stay bounded"
    s.says(footprint_mib=[round(first), round(lab.consumer.memory_mib())], alerts=sorted(obs.firing()))
    proxy.delay = 0
    s.fixed()
    s.recovers()
    obs.wait_until("the queue is empty", lambda: obs.value("np_ingest_queue_records") == 0)
    s.note("after")
    assert s.r["values"]["after"]["pauses"] > 0, "each pause must be counted"
    s.end()
    proxy.close()


def e5(lab):
    """The same records again."""
    lab.new_start()
    data = lab.sets[0]
    s = Story(lab, "E5", "a file that is already stored is sent again, twice")

    def answers():
        metrics = lab.server.metrics(data.dataset, START, END, MINUTE).body
        nodes = lab.server.nodes(data.dataset, limit=200).body
        return json.dumps([metrics["windows"], nodes["nodes"]], sort_keys=True)
    lab.send(data)
    lab.p.wait(lab.reports[-1][1])
    obs.wait_until("all counted", lambda: obs.value("np_ingest_stored_records_total") == 1000)
    s.note("before")
    first = answers()
    s.breaks()
    lab.send(data)
    lab.send(data)
    lab.p.wait(lab.reports[-1][1])
    s.sees("stored_records_total has tripled", lambda: obs.value("np_ingest_stored_records_total") == 3000)
    s.note("after")
    second = answers()
    assert first == second, "repeats must not change an answer"
    s.says(answers_are_the_same_text=True, bytes_compared=len(first))
    s.end()


def e6(lab):
    """Each dependency is away while clients ask."""
    lab.new_start()
    data = lab.sets[0]
    s = Story(lab, "E6", "PostgreSQL, ClickHouse and Kafka stopped for 30 seconds each, with API requests")
    lab.send(data)
    lab.p.wait(lab.reports[-1][1])

    def body():
        return [lab.server.metrics(data.dataset, START, END, MINUTE).body["windows"],
                lab.server.nodes(data.dataset).body["nodes"], lab.server.get("/v1/devices").body]
    first = body()
    client = Traffic(lab.ask_api, 1)
    time.sleep(10)
    for service, name in (("postgres", "postgresql"), ("clickhouse", "clickhouse"), ("kafka", "kafka")):
        errors = 'sum(np_api_requests_total{route=~"GET /v1/.*",code=~"5.."})'
        total = 'sum(np_api_requests_total{route=~"GET /v1/.*"})'
        time.sleep(6)
        bad, all_ = obs.value(errors), obs.value(total)
        s.breaks()
        np.compose("--profile", "m3", "stop", service, capture_output=True)
        s.sees(f"{name} is down", lambda n=name: obs.value(VALUES[n]) == 0)
        obs.wait_until("DependencyDown", lambda: "DependencyDown" in obs.firing())
        time.sleep(max(0, 30 - (time.monotonic() - s.fault_at)))
        s.note(f"{name} stopped")
        api.start_all()
        s.fixed()
        obs.wait_until("up again", lambda n=name: obs.value(VALUES[n]) == 1)
        time.sleep(6)
        s.says(**{f"{name}_errors_of_requests": [obs.value(errors) - bad, obs.value(total) - all_]})
        if name != "kafka":
            counted = obs.value(f'sum(np_api_store_errors_total{{store="{name}"}})')
            assert counted > 0, f"errors of {name} must be counted"
            s.says(**{f"{name}_store_errors_so_far": counted})
    s.recovers()
    client.stop()
    assert body() == first, "the answers after the outages must equal those before"
    s.says(answers_equal_those_before=True)
    s.end()


def e7(lab):
    """A polite stop, under load and during an outage."""
    lab.new_start()
    s = Story(lab, "E7", "SIGTERM under load, then SIGTERM during a ClickHouse outage")
    with lab.load():
        for name, outage in (("under load", False), ("during an outage", True)):
            time.sleep(15)
            if outage:
                np.compose("stop", "clickhouse", capture_output=True)
                lab.consumer.wait_for_line("insert_retry")
            s.breaks()
            code, seconds = lab.consumer.terminate()
            real = lab.consumer.stored()
            s.sees(f"up is 0 ({name})", lambda: obs.value('up{job="np-ingest"}') == 0)
            last = obs.value("last_over_time(np_ingest_stored_records_total[1m])")
            assert code == (4 if outage else 0) and seconds < 10, (code, seconds)
            s.says(**{name.replace(" ", "_"): {"exit": code, "seconds": round(seconds, 1),
                                               "stored_by_the_log": real, "stored_by_the_last_scrape": last}})
            if outage:
                api.start_all()
            lab.no_gap()
            lab.consume()
            s.fixed()
            s.recovers()
    s.end()


def e8(lab):
    """Kafka deletes what was never read."""
    lab.new_start()
    s = Story(lab, "E8", "Kafka deletes records that the consumer has not read")
    data = lab.sets[0]
    lab.send(data)
    lab.p.wait(lab.reports[-1][1])
    lab.consumer.terminate()
    report = lab.p.produce(data.input, data.dataset)
    end = json.loads(report.read_text())["partitions"]["1"]["next_offset"]
    s.note("before")
    s.breaks()
    request = json.dumps({"version": 1, "partitions": [{"topic": np.TOPIC, "partition": 1, "offset": end - 1}]})
    np.compose("exec", "-T", "kafka", "sh", "-c", "cat > /tmp/delete.json", input=request)
    np.must(np.kafka_tool("kafka-delete-records", "--offset-json-file", "/tmp/delete.json"))
    s.alert("RetentionGap")
    s.note("during")
    lab.consume()
    code = lab.consumer.wait_for_exit()
    assert code == 4 and "records were deleted" in lab.consumer.lines[-1], lab.consumer.lines[-1]
    s.says(exit=code, last_line=lab.consumer.lines[-1])
    # The runbook: a new topic and new tables, then send the files again.
    lab.p.reset()
    lab.reports = []
    lab.origin = {q: int(o) for q, o in lab.p.committed().items()}
    def old_value_is_gone():
        age = obs.value("np:stored_age_seconds")
        return age is None or age < 30
    obs.wait_until("the old value is gone", old_value_is_gone)
    lab.consume()
    s.fixed()
    lab.send(data)
    s.recovers()
    s.note("after")
    s.end()


def e9(lab):
    """The consumer hangs, but its metrics thread answers."""
    lab.new_start("--batch-rows", "100")
    s = Story(lab, "E9", "nobody reads the log of np-ingest, so its threads block")
    lab.consumer.kill()
    time.sleep(11)   # until Kafka has given up the dead member
    reader, writer = obs.blocked_log()
    process = subprocess.Popen([BUILD / "np-ingest", "run", "--batch-rows", "100", "--metrics-listen", "127.0.0.1:9464"],
                               stderr=writer, env={**os.environ, "CLICKHOUSE_PASSWORD": read_password()})
    os.close(writer)
    try:
        s.breaks()
        with lab.load():
            s.alert("ConsumerStuck", 120)
            s.note("during")
            stands = lab.p.committed()
            time.sleep(10)
            assert lab.p.committed() == stands, "nothing may be committed any more"
            tile = next(q for _, title, q in obs.dashboard_queries() if title == "np-ingest")
            assert obs.value(tile) == 2, "the tile must say STUCK"
            s.says(tile="STUCK", up=obs.value('up{job="np-ingest"}'), alerts=sorted(obs.firing()), committed_stands_still=True)
            lab.no_gap()
            process.kill()
            process.wait()
            lab.consume()
            s.fixed()
            s.recovers()
            s.note("after")
    finally:
        process.kill()
        os.close(reader)
    s.end()


def e10(lab):
    """A longer run with two bursts."""
    lab.new_start("--batch-rows", "500")
    s = Story(lab, "E10", "none: 20 minutes of sustained load with two bursts of 100,000 records")
    began = time.monotonic()
    with lab.load():
        for number, minute in ((1, 5), (2, 12)):
            time.sleep(max(0, minute * 60 - (time.monotonic() - began)))
            s.note(f"before burst {number}")
            s.breaks()
            lab.send(lab.large)
            s.sees(f"burst {number}: lag over 10,000", lambda: (obs.value("np:lag_records:sum") or 0) > 10_000)
            s.fixed()
            s.recovers(300)
            s.says(**{f"burst_{number}": {
                "fresh_again_s": s.r.pop("fresh_again_s_after_repair"), "no_alert_s": s.r.pop("no_alert_s_after_repair"),
                "highest_lag": obs.value("max_over_time(np:lag_records:sum[3m])"),
                "highest_age_s": round(obs.value("max_over_time(np:stored_age_seconds[3m])"), 1)}})
        time.sleep(max(0, 20 * 60 - (time.monotonic() - began)))
        s.note("at the end")
        s.says(alerts=sorted(obs.firing()), highest_queue=obs.value("max_over_time(np_ingest_queue_records[20m])"),
               pauses=obs.value("np_ingest_pauses_total"))
    s.end()


def cost(lab):
    """AC13: the same burst with and without the metrics, in turn."""
    seconds = {"off": [], "on": []}
    for round_ in range(5):
        for mode in ("off", "on") if round_ % 2 == 0 else ("on", "off"):
            if lab.consumer:
                lab.consumer.kill()
            lab.p.reset()
            report = lab.p.produce(lab.large.input, lab.large.dataset)
            lab.consumer = Consumer("--batch-rows", "500", *(["--metrics-listen", "127.0.0.1:9464"] if mode == "on" else []))
            lab.consumer.wait_for_line('"assigned"')
            started = time.monotonic()
            lab.consumer.wait_until("all stored", lambda: lab.consumer.stored() == 100_000, 120)
            seconds[mode].append(round(time.monotonic() - started, 2))
            assert lab.p.differences(lab.large, report) == []
    path = RESULTS / "cost.json"
    path.write_text(json.dumps({"what": "seconds from the assignment until 100,000 records are stored, batches of 500",
                                "scrapes": "every 5 seconds while on", "ended": now(), **seconds}, indent=1) + "\n")
    print("cost:", seconds)


ALL = {"E0": e0, "E1": e1, "E2a": e2a, "E2b": e2b, "E3": e3, "E4": e4, "E5": e5, "E6": e6, "E7": e7,
       "E8": e8, "E9": e9, "E10": e10, "cost": cost}


def main(names):
    lab = Lab()
    try:
        for name in names:
            np.usage_check()
            ALL[name](lab)
    finally:
        lab.close()


if __name__ == "__main__":
    if not sys.argv[1:] or not set(sys.argv[1:]) <= ALL.keys():
        sys.exit(__doc__)
    main(sys.argv[1:])
