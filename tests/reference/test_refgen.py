"""Unit tests for the independent reference generator (tests/reference/refgen.py)."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REFGEN = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
GOLDEN_DIR = os.path.join(REPO_ROOT, "tests", "fixtures", "golden")

sys.path.insert(0, os.path.join(REPO_ROOT, "tests", "reference"))
import refgen  # noqa: E402


def base_args(out_input: str, out_manifest: str, **overrides: str) -> list[str]:
    cfg = {
        "--dataset-id": "golden-gen-v1",
        "--seed": "42",
        "--base-time": "2026-01-01T12:00:00.000000Z",
        "--node-count": "1",
        "--observations-per-node": "1",
        "--interval-us": "10000000",
        "--region": "region-1",
        "--network-domain": "core",
        "--window-us": "60000000",
        "--window-start": "2026-01-01T12:00:00.000000Z",
        "--window-end": "2026-01-01T12:01:00.000000Z",
        "--out-input": out_input,
        "--out-manifest": out_manifest,
    }
    cfg.update(overrides)
    args: list[str] = []
    for k, v in cfg.items():
        args.extend([k, v])
    return args


def run_refgen(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", REFGEN, *args],
        capture_output=True,
        check=False,
    )


class TestRefGen(unittest.TestCase):
    def test_generator_vectors(self) -> None:
        self.assertEqual(refgen.generate_values("0", "node-0001", "0"), (633407, 344, 278, 537697))
        self.assertEqual(refgen.generate_values("42", "node-0001", "0"), (71924, 957, 693, None))
        self.assertEqual(refgen.generate_values("42", "node-0001", "1"), (730614, 643, 507, None))
        self.assertEqual(refgen.generate_values("42", "node-0001", "2"), (672766, 806, 433, 901333))

    def test_reproduces_golden_v1_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "in.jsonl")
            mf_path = os.path.join(tmp, "mf.json")
            proc = run_refgen(base_args(in_path, mf_path))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, b"")
            with open(os.path.join(GOLDEN_DIR, "golden-gen-v1.jsonl"), "rb") as f:
                expected_in = f.read()
            with open(os.path.join(GOLDEN_DIR, "golden-gen-v1.manifest.json"), "rb") as f:
                expected_mf = f.read()
            with open(in_path, "rb") as f:
                self.assertEqual(f.read(), expected_in)
            with open(mf_path, "rb") as f:
                self.assertEqual(f.read(), expected_mf)

    def test_reproduces_golden_v2_bytes_and_hand_hashes(self) -> None:
        gv2_in = os.path.join(GOLDEN_DIR, "golden-gen-v2.jsonl")
        gv2_mf = os.path.join(GOLDEN_DIR, "golden-gen-v2.manifest.json")
        if not (os.path.exists(gv2_in) and os.path.exists(gv2_mf)):
            self.skipTest("golden-gen-v2 not yet created")
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "in.jsonl")
            mf_path = os.path.join(tmp, "mf.json")
            proc = run_refgen(
                base_args(
                    in_path,
                    mf_path,
                    **{
                        "--dataset-id": "golden-gen-v2",
                        "--node-count": "2",
                        "--observations-per-node": "3",
                        "--window-us": "20000000",
                        "--window-end": "2026-01-01T12:00:40.000000Z",
                    },
                )
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(in_path, "rb") as f:
                got_in = f.read()
            with open(mf_path, "rb") as f:
                got_mf = f.read()
            self.assertEqual(
                hashlib.sha256(got_in).hexdigest(),
                "e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8",
            )
            self.assertEqual(
                hashlib.sha256(got_mf).hexdigest(),
                "d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc",
            )
            with open(gv2_in, "rb") as f:
                self.assertEqual(got_in, f.read())
            with open(gv2_mf, "rb") as f:
                self.assertEqual(got_mf, f.read())

    def test_node_10000_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "in.jsonl")
            mf_path = os.path.join(tmp, "mf.json")
            proc = run_refgen(
                base_args(
                    in_path,
                    mf_path,
                    **{
                        "--dataset-id": "order-10000",
                        "--node-count": "10000",
                        "--observations-per-node": "1",
                    },
                )
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(in_path, "rb") as f:
                lines = f.read().splitlines()
            self.assertEqual(len(lines), 10000)
            self.assertIn(b'"node_id":"node-9999"', lines[9998])
            self.assertIn(b'"node_id":"node-10000"', lines[9999])

    def test_strict_cli_errors_exit_4_sanitized_no_files(self) -> None:
        marker = "NP_MARKER_REFGEN_USAGE_8A1B2C3D"
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "in.jsonl")
            mf_path = os.path.join(tmp, "mf.json")
            bad_invocations = [
                [],
                ["--unknown", marker],
                ["--dataset-id=" + marker],
                base_args(in_path, mf_path) + ["--seed", "1"],
                base_args(in_path, mf_path, **{"--seed": "01"}),
                base_args(in_path, mf_path, **{"--seed": "+1"}),
                base_args(in_path, mf_path, **{"--seed": "-0"}),
                base_args(in_path, mf_path, **{"--node-count": "2", "--observations-per-node": "50001"}),
                base_args(in_path, mf_path, **{"--window-start": "2026-01-01T12:00:10.000000Z"}),
                base_args(in_path, mf_path, **{"--base-time": "2099-12-31T23:59:59.000000Z"}),
                base_args(in_path, mf_path, **{"--dataset-id": marker + "!"}),
                base_args(in_path, mf_path, **{"--out-manifest": in_path}),
                base_args(in_path, mf_path, **{"--base-now": "x"}),
                ["--help"],
                ["--"],
                base_args(in_path, mf_path)[:-1],
            ]
            for args in bad_invocations:
                proc = run_refgen(args)
                self.assertEqual(proc.returncode, 4, msg=f"args={args!r} stderr={proc.stderr!r}")
                self.assertEqual(proc.stdout, b"")
                self.assertNotEqual(proc.stderr, b"")
                self.assertNotIn(marker.encode("ascii"), proc.stderr)
                self.assertNotIn(tmp.encode("ascii"), proc.stderr)
                self.assertFalse(os.path.exists(in_path))
                self.assertFalse(os.path.exists(mf_path))

    def test_dash_prefixed_identifier_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_path = os.path.join(tmp, "in.jsonl")
            mf_path = os.path.join(tmp, "mf.json")
            proc = run_refgen(base_args(in_path, mf_path, **{"--dataset-id": "--x"}))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            with open(in_path, "rb") as f:
                self.assertIn(b'"dataset_id":"--x"', f.read())


if __name__ == "__main__":
    unittest.main()
