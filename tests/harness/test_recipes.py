"""Unit tests for deterministic recipe building (tests/harness/recipes.py)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import recipes  # noqa: E402
import run as harness_run  # noqa: E402


class TestRecipes(unittest.TestCase):
    def test_small_recipes_deterministic_twice(self) -> None:
        small = (
            "v01-03-gen-repeat",
            "v01-06-gen-namespace-only",
            "v08-08-cap-after-conflict",
            "v16-04-100001-records",
            "v16-05-extra-lf",
            "v16-21-missing-manifest",
            "v16-21-missing-input",
        )
        for name in small:
            with tempfile.TemporaryDirectory() as tmp:
                d1 = os.path.join(tmp, "a")
                d2 = os.path.join(tmp, "b")
                b1 = recipes.build_recipe(name, d1)
                b2 = recipes.build_recipe(name, d2)
                self.assertEqual(set(b1.keys()), set(b2.keys()), name)
                for k in sorted(b1.keys()):
                    e1, e2 = os.path.exists(b1[k]), os.path.exists(b2[k])
                    self.assertEqual(e1, e2, f"{name}.{k}")
                    if e1:
                        self.assertEqual(
                            harness_run.sha256_file(b1[k]),
                            harness_run.sha256_file(b2[k]),
                            f"{name}.{k}",
                        )


if __name__ == "__main__":
    unittest.main()
