"""Runs the real programs against the real containers, for the end-to-end tests."""

import json
import os
import pathlib
import signal
import subprocess
import tempfile
import threading
import time

import fixtures
import np
import reconcile
from clickhouse_http import ClickHouse, read_password

BUILD = fixtures.ROOT / "build"
WAIT_SECONDS = 60


class Consumer:
    """A running `np-ingest run`. Its log lines are collected in the background."""

    def __init__(self, *flags, crash_point=None):
        binary = BUILD / ("np-ingest-crash" if crash_point else "np-ingest")
        env = {**os.environ, "CLICKHOUSE_PASSWORD": read_password()}
        if crash_point:
            env["NP_CRASH_POINT"] = crash_point
        self.lines = []
        self.process = subprocess.Popen([binary, "run", *flags], env=env, stderr=subprocess.PIPE, text=True)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.process.stderr:
            self.lines.append(line.strip())

    def wait_for_line(self, text, seconds=WAIT_SECONDS):
        deadline = time.monotonic() + seconds
        while not any(text in line for line in list(self.lines)):
            if time.monotonic() > deadline or self.process.poll() is not None:
                raise AssertionError(f"no {text!r} in the log: {self.lines[-5:]}")
            time.sleep(0.02)

    def events(self, name):
        """All log lines of one kind, oldest first."""
        found = []
        for line in list(self.lines):
            if line.startswith("{"):
                event = json.loads(line)
                if event["event"] == name:
                    found.append(event)
        return found

    def wait_until(self, what, condition, seconds=WAIT_SECONDS):
        deadline = time.monotonic() + seconds
        while not condition():
            if time.monotonic() > deadline or self.process.poll() is not None:
                raise AssertionError(f"never happened: {what}. Log: {self.lines[-5:]}")
            time.sleep(0.02)

    def wait_for_health(self, what, condition, seconds=WAIT_SECONDS):
        """Waits for a *new* health line, written at most every five seconds, that fits."""
        seen = len(self.events("health"))
        self.wait_until(what, lambda: any(condition(h) for h in self.events("health")[seen:]), seconds)
        return next(h for h in self.events("health")[seen:] if condition(h))

    def stored(self):
        return sum(e["observations"] + e["rejects"] for e in self.events("stored"))

    def memory_mib(self):
        """The highest memory use so far, as macOS counts it (physical footprint)."""
        text = subprocess.run(["footprint", str(self.process.pid)], capture_output=True, text=True).stdout
        peak = next(line for line in text.splitlines() if "phys_footprint_peak" in line)
        number, unit = peak.split(":")[1].split()
        return float(number) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[unit]

    def terminate(self, seconds=15):
        """SIGTERM. Returns the exit code and how long the exit took."""
        started = time.monotonic()
        self.process.send_signal(signal.SIGTERM)
        return self.wait_for_exit(seconds), time.monotonic() - started

    def wait_for_exit(self, seconds=WAIT_SECONDS):
        code = self.process.wait(seconds)
        self.reader.join(5)
        return code

    def kill(self):
        """kill -9: the program gets no chance to clean up or to leave the group."""
        self.process.kill()
        self.process.wait()
        self.reader.join(5)
        self.process.stderr.close()


class Pipeline:
    def __init__(self):
        self.db = ClickHouse()
        self.folder = tempfile.TemporaryDirectory()
        self.runs = 0

    def reset(self):
        """A killed consumer stays in its group for up to 10 seconds, so try for longer."""
        deadline = time.monotonic() + 30
        while True:
            try:
                np.reset()
                break
            except SystemExit:
                if time.monotonic() > deadline:
                    raise
                time.sleep(1)
        self.ingest("init-group")

    def ingest(self, *args, ok=True):
        done = subprocess.run([BUILD / "np-ingest", *args], capture_output=True, text=True)
        if ok and done.returncode != 0:
            raise AssertionError(done.stderr)
        return done

    def empty_tables(self):
        for table in ("observations", "rejects"):
            self.db.run(f"TRUNCATE TABLE {table}")

    def produce(self, path, dataset):
        """Sends one file under a new run ID. Returns the path of its report."""
        self.runs += 1
        report = pathlib.Path(self.folder.name) / f"report-{self.runs}.json"
        subprocess.run([BUILD / "np-produce", "--input", path, "--dataset-id", dataset,
                        "--run-id", f"run-{self.runs}", "--brokers", "127.0.0.1:9092",
                        "--report", report], check=True)
        return report

    def write(self, name, data):
        path = pathlib.Path(self.folder.name) / name
        path.write_bytes(data)
        return path

    def generate(self, name, nodes, per_node):
        """A dataset from M1's np-gen, with the result of M1's np-eval as the expected one."""
        source, manifest = (pathlib.Path(self.folder.name) / f"{name}.{end}" for end in ("jsonl", "json"))
        subprocess.run([BUILD / "np-gen", "--dataset-id", name, "--seed", "42",
                        "--base-time", "2026-01-01T00:00:00.000000Z", "--node-count", str(nodes),
                        "--observations-per-node", str(per_node), "--interval-us", "10000000",
                        "--region", "region-1", "--network-domain", "core", "--window-us", "60000000",
                        "--window-start", "2026-01-01T00:00:00.000000Z",
                        "--window-end", "2026-01-02T00:00:00.000000Z",
                        "--out-input", source, "--out-manifest", manifest], check=True)
        done = subprocess.run([BUILD / "np-eval", "--input", source, "--manifest", manifest],
                              capture_output=True)
        expected = self.write(f"{name}.expected.json", done.stdout)
        return fixtures.Fixture(name, {"input": source, "manifest": manifest, "expected": expected})

    def wait(self, report, seconds=WAIT_SECONDS):
        self.ingest("wait-for", "--report", str(report), "--timeout", str(seconds))

    def differences(self, fixture, report):
        """What differs between ClickHouse and the approved M1 result."""
        ours = reconcile.build(self.db, json.loads(report.read_text()), fixture.manifest)
        return reconcile.compare(ours, fixture.expected)

    def committed(self):
        lines = np.must(np.kafka_tool("kafka-consumer-groups", "--describe", "--offsets",
                                      "--group", np.GROUP)).splitlines()
        rows = [line.split() for line in lines if np.TOPIC in line]
        return {row[2]: row[3] for row in rows}

    def stored_offsets(self):
        """Every position that is in one of the two tables, per partition."""
        found = {"0": set(), "1": set(), "2": set()}
        for table in ("observations", "rejects"):
            for row in self.db.rows(f"SELECT DISTINCT kafka_partition AS p, kafka_offset AS o FROM {table}"):
                found[str(row["p"])].add(int(row["o"]))
        return found

    def count(self, table):
        return self.db.rows(f"SELECT count() AS n FROM {table}")[0]["n"]
