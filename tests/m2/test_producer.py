"""Phase 2: the producer against a real broker (producer part of AC15).

It sends a few records to the real topic. Run `make m2-reset` afterwards if you want an
empty one.
"""

import json
import pathlib
import subprocess
import tempfile
import unittest
import uuid

import fixtures
import np

PRODUCE = fixtures.ROOT / "build" / "np-produce"


def end_offsets():
    lines = np.must(np.kafka_tool("kafka-get-offsets", "--topic", np.TOPIC)).splitlines()
    return {partition: int(offset) for _, partition, offset in (line.split(":") for line in lines)}


class Producer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.report = self.folder / "report.json"

    def produce(self, data, brokers="127.0.0.1:9092"):
        source = self.folder / "input.jsonl"
        source.write_bytes(data)
        done = subprocess.run(
            [PRODUCE, "--input", source, "--dataset-id", "producer-test", "--run-id", uuid.uuid4().hex,
             "--brokers", brokers, "--report", self.report], capture_output=True, text=True, timeout=90)
        return done.returncode, done.stderr

    def test_report_matches_the_broker(self):
        before = end_offsets()
        # Blank lines, broken JSON, a repeated node and the longest allowed line.
        nodes = b"".join(b'{"node_id":"node-%d"}\n' % (i % 50) for i in range(500))
        code, message = self.produce(nodes + b"\n\r\n{broken\n" + b"x" * 900_000)
        self.assertEqual(code, 0, message)
        report = json.loads(self.report.read_text())
        self.assertEqual(report["records"], 504)
        self.assertEqual(sum(p["records"] for p in report["partitions"].values()), 504)
        for partition, after in end_offsets().items():
            sent = report["partitions"].get(partition, {"records": 0, "next_offset": before[partition]})
            self.assertEqual(after - before[partition], sent["records"])
            self.assertEqual(after, sent["next_offset"])

    def test_oversized_last_line_sends_nothing(self):
        before = end_offsets()
        code, message = self.produce(b'{"node_id":"node-1"}\n' * 100 + b"x" * 900_001)
        self.assertEqual(code, 4)
        self.assertIn("900,000", message)
        self.assertEqual(end_offsets(), before)
        self.assertFalse(self.report.exists())

    def test_empty_file(self):
        before = end_offsets()
        self.assertEqual(self.produce(b"")[0], 0)
        report = json.loads(self.report.read_text())
        self.assertEqual((report["records"], report["partitions"]), (0, {}))
        self.assertEqual(end_offsets(), before)

    def test_unreachable_broker_leaves_no_report(self):
        code, _ = self.produce(b"{}\n", brokers="127.0.0.1:1")
        self.assertEqual(code, 4)
        self.assertFalse(self.report.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
