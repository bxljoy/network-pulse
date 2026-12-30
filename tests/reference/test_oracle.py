"""Unit tests for the independent clean-room oracle (tests/reference/oracle.py)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REF_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(REF_DIR, "..", ".."))
ORACLE = os.path.join(REF_DIR, "oracle.py")
GOLDEN_DIR = os.path.join(REPO_ROOT, "tests", "fixtures", "golden")
HARNESS_DIR = os.path.join(REPO_ROOT, "tests", "harness")

if REF_DIR not in sys.path:
    sys.path.insert(0, REF_DIR)
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import compare  # noqa: E402
import oracle  # noqa: E402


def _run_oracle(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", ORACLE, *args],
        capture_output=True,
        check=False,
    )


class TestOracle(unittest.TestCase):
    def test_matches_golden_v1_and_v2(self) -> None:
        for base in ("golden-gen-v1", "golden-gen-v2"):
            mf = os.path.join(GOLDEN_DIR, f"{base}.manifest.json")
            inp = os.path.join(GOLDEN_DIR, f"{base}.jsonl")
            exp = os.path.join(GOLDEN_DIR, f"{base}.expected.json")
            proc = _run_oracle(["--manifest", mf, "--input", inp])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, b"")
            with open(exp, "rb") as f:
                verdict, detail = compare.compare_result_bytes(proc.stdout, f.read())
            self.assertEqual(verdict, "accepted", detail)

    def test_cli_usage_errors_exit_4_sanitized(self) -> None:
        marker = "NP_ORACLE_USAGE_MARKER_99AA88BB"
        bad = [
            [],
            ["--manifest", marker],
            ["--manifest", marker, "--input"],
            ["--unknown", marker],
            [marker],
            ["--manifest", marker, "--manifest", "x", "--input", "y"],
            [f"--manifest={marker}", "--input", "y"],
            ["--help"],
            ["--"],
        ]
        for args in bad:
            proc = _run_oracle(args)
            self.assertEqual(proc.returncode, 4, msg=f"args={args!r}")
            self.assertEqual(proc.stdout, b"")
            self.assertNotEqual(proc.stderr, b"")
            self.assertNotIn(marker.encode("ascii"), proc.stderr)

    def test_closed_stdout_pipe_exits_4_sanitized(self) -> None:
        path_marker = "np_oracle_path_11223344"
        payload_marker = "np_oracle_payload_55667788"
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, path_marker)
            os.makedirs(sub)
            src_dir = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe")
            mf = os.path.join(sub, "manifest.json")
            inp = os.path.join(sub, "input.jsonl")
            with open(os.path.join(src_dir, "manifest.json"), "rb") as f1, open(mf, "wb") as f2:
                f2.write(f1.read())
            with open(os.path.join(src_dir, "input.jsonl"), "rb") as f1, open(inp, "wb") as f2:
                f2.write(f1.read())
            r_fd, w_fd = os.pipe()
            os.close(r_fd)
            try:
                proc = subprocess.Popen(
                    [sys.executable, "-I", "-B", ORACLE, "--manifest", mf, "--input", inp],
                    stdin=subprocess.DEVNULL,
                    stdout=w_fd,
                    stderr=subprocess.PIPE,
                )
            finally:
                os.close(w_fd)
            _out, err = proc.communicate(timeout=5.0)
            self.assertEqual(proc.returncode, 4, err)
            self.assertNotIn(path_marker.encode("ascii"), err)
            self.assertNotIn(payload_marker.encode("ascii"), err)

    def test_manifest_rejection_never_opens_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mf = os.path.join(tmp, "bad.json")
            with open(mf, "wb") as f:
                f.write(b'{"manifest_version":2}')
            inp = os.path.join(tmp, "never-open.jsonl")
            opened: list[str] = []
            real_open = open

            def spy_open(path, *args, **kwargs):
                opened.append(str(path))
                return real_open(path, *args, **kwargs)

            with mock.patch("builtins.open", side_effect=spy_open):
                raw, _sha = oracle._read_bounded_manifest(mf)
                with self.assertRaises(oracle._ManifestError):
                    oracle._validate_manifest(raw)
            self.assertEqual(opened, [mf])
            self.assertNotIn(inp, opened)

    def test_duplicate_key_before_depth_33_returns_resource_limit(self) -> None:
        inner = "1"
        for _ in range(32):
            inner = '{"d":' + inner + "}"
        mf_bytes = ('{"a":1,"a":2,"b":' + inner + "}").encode("ascii")
        with self.assertRaises(oracle._ManifestError) as ctx:
            oracle._validate_manifest(mf_bytes)
        self.assertEqual(ctx.exception.reason, "RESOURCE_LIMIT")

    def test_cr_split_across_65536_chunk_boundary(self) -> None:
        # 65535 spaces + CR + LF -> CR sits at byte 65535 (last byte of chunk 0),
        # LF sits at byte 65536 (first byte of chunk 1). Content is valid 65535 bytes!
        ds = "cr-chunk-v1"
        eid = hashlib.sha256(f"np-id-v1|{ds}|node-A|interval-v1|0".encode("ascii")).hexdigest()
        ev = {
            "schema_version": 1, "dataset_id": ds, "node_id": "node-A", "stream_id": "interval-v1",
            "source_seq": 0, "event_id": eid, "observed_at": "2026-01-01T12:00:10.000000Z",
            "interval_us": 10_000_000, "region": "region-1", "network_domain": "core",
            "bytes_delta": 10, "packets_sent": 1, "packets_lost": 0, "latency_us": 5,
        }
        base = json.dumps(ev, separators=(",", ":")).encode("ascii")
        padded = base + b" " * (65535 - len(base))
        assert len(padded) == 65535
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "in.jsonl")
            with open(p, "wb") as f:
                f.write(padded + b"\r\n")
            mf = {
                "dataset_id": ds,
                "window_start_us": 0,
                "window_end_us": oracle.EVENT_TIME_MAX_US,
            }
            in_sha, attempts, _groups = oracle._process_input(p, mf)
            self.assertEqual(len(attempts), 1)
            self.assertEqual(attempts[0]["raw_line_sha256"], hashlib.sha256(padded).hexdigest())
            self.assertEqual(attempts[0]["disposition"], "PENDING")
            self.assertEqual(in_sha, hashlib.sha256(padded + b"\r\n").hexdigest())

            # Now replace LF with EOF -> trailing CR becomes byte 65536 (still <= 65536!)
            p2 = os.path.join(tmp, "in2.jsonl")
            with open(p2, "wb") as f:
                f.write(padded + b"\r")
            _sha2, attempts2, _g2 = oracle._process_input(p2, mf)
            self.assertEqual(attempts2[0]["raw_line_sha256"], hashlib.sha256(padded + b"\r").hexdigest())
            self.assertEqual(attempts2[0]["disposition"], "PENDING")

            # Now 65536 bytes + CR at EOF -> 65537 bytes -> LINE_TOO_LARGE
            padded64k = base + b" " * (65536 - len(base))
            p3 = os.path.join(tmp, "in3.jsonl")
            with open(p3, "wb") as f:
                f.write(padded64k + b"\r")
            _sha3, attempts3, _g3 = oracle._process_input(p3, mf)
            self.assertEqual(attempts3[0]["raw_line_sha256"], hashlib.sha256(padded64k + b"\r").hexdigest())
            self.assertEqual(attempts3[0]["disposition"], "INVALID")
            self.assertEqual(attempts3[0]["reason"], "LINE_TOO_LARGE")

    def test_ga02_unhashable_enum_fields_manifest_invalid(self) -> None:
        empty_sha = hashlib.sha256(b"").hexdigest()
        # Both committed curated GA02 cases
        for slug in ("array", "object"):
            cdir = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", f"v18-ga02-disposition-{slug}")
            mf = os.path.join(cdir, "manifest.json")
            inp = os.path.join(cdir, "input.jsonl")
            exp = os.path.join(cdir, "expected.json")
            proc = _run_oracle(["--manifest", mf, "--input", inp])
            self.assertEqual(proc.returncode, 4, proc.stderr)
            self.assertEqual(proc.stderr, b"")
            with open(exp, "rb") as f:
                verdict, detail = compare.compare_result_bytes(proc.stdout, f.read())
            self.assertEqual(verdict, "accepted", detail)
        # Additional unhashable enum variants (profile, expected_reason) and precedence (100001 attempts beats bad enum)
        base_mf = {
            "manifest_version": 1, "dataset_id": "ga02-extra", "generator_version": None,
            "seed": None, "base_time": None, "generator_config": None, "profile": "curated",
            "input_sha256": empty_sha, "window_us": "60000000",
            "window_start": "2026-01-01T12:00:00.000000Z", "window_end": "2026-01-01T12:01:00.000000Z",
            "expected_logical": [],
            "expected_attempts": [{
                "delivery_index": "0", "raw_line_sha256": empty_sha,
                "expected_disposition": "INVALID", "expected_reason": "INVALID_JSON", "event_id": None,
            }],
        }
        mutations = [
            ("profile_array", lambda m: m.__setitem__("profile", [])),
            ("profile_object", lambda m: m.__setitem__("profile", {})),
            ("reason_array", lambda m: m["expected_attempts"][0].__setitem__("expected_reason", [])),
            ("reason_object", lambda m: m["expected_attempts"][0].__setitem__("expected_reason", {})),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for label, fn in mutations:
                m = json.loads(json.dumps(base_mf))
                fn(m)
                raw = (json.dumps(m, separators=(",", ":")) + "\n").encode("ascii")
                mp = os.path.join(tmp, f"{label}.json")
                with open(mp, "wb") as f:
                    f.write(raw)
                proc = _run_oracle(["--manifest", mp, "--input", os.path.join(tmp, "absent.jsonl")])
                self.assertEqual(proc.returncode, 4, label)
                self.assertEqual(proc.stderr, b"", label)
                got = compare.parse_strict_json(proc.stdout)
                self.assertEqual(got["run_error_reason"], "MANIFEST_INVALID", label)
                self.assertEqual(got["dataset_id"], None, label)
                self.assertEqual(got["snapshot"]["manifest_sha256"], hashlib.sha256(raw).hexdigest(), label)
                self.assertEqual(got["snapshot"]["input_sha256"], None, label)
                self.assertIsNone(got["reconciliation"], label)
                self.assertIsNone(got["aggregates"], label)


if __name__ == "__main__":
    unittest.main()
