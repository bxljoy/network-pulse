"""Phase 5: 100,000 records, with time and memory measured (AC2 and AC17).

The numbers describe this machine on this day. Only the limits are tested, never the speed.
"""

import json
import subprocess
import threading
import time
import unittest

import fixtures  # noqa: F401  (makes the files in infra/ importable)
import np
import reconcile
from pipeline import Consumer, Pipeline

LIMITS_MIB = {"np-ingest": 256, "networkpulse-kafka-1": 1024, "networkpulse-clickhouse-1": 3072}


class Containers:
    """Remembers the highest memory use of both containers, sampled about every two seconds."""

    def __init__(self):
        self.peaks, self.running = {}, True
        self.thread = threading.Thread(target=self._sample)
        self.thread.start()

    def _sample(self):
        names = [name for name in LIMITS_MIB if name.startswith("networkpulse")]
        while self.running:
            text = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *names],
                                  capture_output=True, text=True).stdout
            for line in text.splitlines():
                name, used = line.split()[:2]
                for unit, factor in (("GiB", 1024), ("MiB", 1), ("KiB", 1 / 1024)):
                    if used.endswith(unit):
                        mib = float(used.removesuffix(unit)) * factor
                        self.peaks[name] = max(self.peaks.get(name, 0), mib)

    def stop(self):
        self.running = False
        self.thread.join()
        return self.peaks


class Load(unittest.TestCase):
    def test_ac02_ac17_100000_records(self):
        p = Pipeline()
        self.addCleanup(p.folder.cleanup)
        p.reset()
        data = p.generate("m2-load", nodes=100, per_node=1000)
        self.assertEqual(data.expected["status"], "complete")
        containers = Containers()
        self.addCleanup(containers.stop)
        self.addCleanup(np.compose, "up", "--detach", "--wait", capture_output=True)
        consumer = Consumer()
        self.addCleanup(consumer.kill)
        consumer.wait_for_line('"assigned"')

        # 1. A clean run.
        started = time.monotonic()
        report = p.produce(data.input, data.dataset)
        sent = time.monotonic() - started
        p.wait(report)
        stored = time.monotonic() - started
        self.assertEqual(json.loads(report.read_text())["records"], 100_000)
        self.assertEqual(p.differences(data, report), [])
        started = time.monotonic()
        reconcile.load_metrics(p.db, data.dataset, data.manifest)
        query = time.monotonic() - started
        calm = consumer.memory_mib()
        print(f"\nAC2: 100000 records equal np-eval. Sent in {sent:.1f} s, all stored and committed after "
              f"{stored:.1f} s, metrics query {query * 1000:.0f} ms, np-ingest peak {calm:.0f} MiB")

        # 2. The same file twice more during an outage, then the catch-up.
        np.compose("stop", "clickhouse", capture_output=True)
        reports = [p.produce(data.input, data.dataset) for _ in range(2)]
        consumer.wait_for_health("paused", lambda h: h["paused"] and not h["healthy"])
        np.compose("up", "--detach", "--wait", "clickhouse", capture_output=True)
        started = time.monotonic()
        for report in reports:
            p.wait(report, 120)
        caught_up = time.monotonic() - started
        for report in reports:
            self.assertEqual(p.differences(data, report), [])
        peaks = {"np-ingest": consumer.memory_mib(), **containers.stop()}
        print(f"AC17: 200000 records caught up in {caught_up:.1f} s. Peaks in MiB: "
              + ", ".join(f"{name} {mib:.0f} of {LIMITS_MIB[name]}" for name, mib in peaks.items()))
        self.assertEqual(peaks.keys(), LIMITS_MIB.keys())
        for name, mib in peaks.items():
            self.assertLess(mib, LIMITS_MIB[name], name)
        np.usage()   # fails above 5 GiB
        self.assertEqual(consumer.terminate()[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
