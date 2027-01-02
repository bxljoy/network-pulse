"""XIA-163, condition 4: what waiting cannot fix must still stop np-ingest."""

import os
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "infra"), str(ROOT / "tests" / "m2")]

import fixtures  # noqa: E402
import np  # noqa: E402
import pipeline  # noqa: E402


class Permanent(unittest.TestCase):
    def setUp(self):
        self.p = pipeline.Pipeline()
        self.addCleanup(self.p.folder.cleanup)
        self.p.reset()
        small = fixtures.one("golden-v2")
        self.start = self.p.committed()
        self.report = self.p.produce(small.input, small.dataset)
        self.small = small

    def stops_with(self, code):
        consumer = pipeline.Consumer()
        self.addCleanup(consumer.kill)
        self.assertEqual(consumer.wait_for_exit(), 4)
        self.assertIn(f"Code: {code}.", consumer.lines[-1])
        self.assertEqual(consumer.events("insert_retry"), [], "no second attempt")
        self.assertEqual(self.p.committed(), self.start, "nothing may be committed")
        print("\n" + consumer.lines[-1][:150])

    def then_everything_arrives(self):
        consumer = pipeline.Consumer()
        self.addCleanup(consumer.kill)
        self.p.wait(self.report)
        self.assertEqual(self.p.differences(self.small, self.report), [])

    def test_a_missing_table(self):
        self.addCleanup(np.setup)
        self.p.db.run("DROP TABLE observations SYNC")
        self.stops_with(60)
        np.setup()
        self.then_everything_arrives()

    def test_wrong_credentials(self):
        os.environ["CLICKHOUSE_PASSWORD"] = "wrong"
        self.addCleanup(os.environ.pop, "CLICKHOUSE_PASSWORD", None)
        self.stops_with(516)
        del os.environ["CLICKHOUSE_PASSWORD"]
        self.then_everything_arrives()


if __name__ == "__main__":
    unittest.main(verbosity=2)
