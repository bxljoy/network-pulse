"""The repeated measurement in infra/np.py (M5 specification, section 8.5)."""

import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "infra"))

import np  # noqa: E402


class Measured(unittest.TestCase):
    def after(self, failures):
        calls = []

        def command():
            calls.append(1)
            if len(calls) <= failures:
                raise subprocess.CalledProcessError(1, "du")
            return "size"
        return calls, lambda: np.measured(command, pause=0)

    def test_it_tries_three_times_and_then_stops(self):
        for failures in (0, 1, 2):
            calls, run = self.after(failures)
            self.assertEqual(run(), "size")
            self.assertEqual(len(calls), failures + 1)
        calls, run = self.after(3)
        self.assertRaises(subprocess.CalledProcessError, run)
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()
