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
        src_dir = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe")
        with open(os.path.join(src_dir, "case.json"), "rb") as f:
            case_cfg = json.loads(f.read().decode("utf-8"))
        path_marker = case_cfg["path_marker"]
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, path_marker)
            os.makedirs(sub)
            mf = os.path.join(sub, "manifest.json")
            inp = os.path.join(sub, "input.jsonl")
            with open(os.path.join(src_dir, "manifest.json"), "rb") as f1, open(mf, "wb") as f2:
                f2.write(f1.read())
            with open(os.path.join(src_dir, "input.jsonl"), "rb") as f1:
                raw_in = f1.read()
            with open(inp, "wb") as f2:
                f2.write(raw_in)
            # Derive payload markers directly from the actual wire input copied for this test (GA07).
            first_ev = json.loads(raw_in.splitlines()[0].decode("utf-8"))
            leak_markers = [
                path_marker,
                sub,
                mf,
                inp,
                first_ev["region"],
                first_ev["dataset_id"],
                first_ev["event_id"],
            ]
            for lm in leak_markers:
                self.assertTrue(lm and isinstance(lm, str))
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
            for lm in leak_markers:
                self.assertNotIn(lm.encode("utf-8"), err, f"stderr leaked {lm!r}")

    def test_manifest_rejection_never_opens_input(self) -> None:
        # Exercise the real oracle.main() entry point with both builtins.open and os.open spied (GA07).
        with open(
            os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v18-ga02-disposition-array", "manifest.json"),
            "rb",
        ) as f:
            ga02_array_mf = f.read()
        cases = [
            ("version_2", b'{"manifest_version":2}', "MANIFEST_INVALID"),
            ("syntax_error", b'{"manifest_version":1,', "MANIFEST_INVALID"),
            ("ga02_disposition_array", ga02_array_mf, "MANIFEST_INVALID"),
            ("depth_33", ('{"a":' + '{"d":' * 32 + "1" + "}" * 32 + "}").encode("ascii"), "RESOURCE_LIMIT"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for label, mf_bytes, expected_reason in cases:
                mf = os.path.join(tmp, f"{label}.json")
                inp = os.path.join(tmp, f"never-open-{label}.jsonl")
                with open(mf, "wb") as f:
                    f.write(mf_bytes)
                # Ensure input file actually exists so any premature open would succeed and be caught.
                with open(inp, "wb") as f:
                    f.write(b"{}\n")
                driver = (
                    "import builtins, io, json, os, sys\n"
                    f"sys.path.insert(0, {REF_DIR!r})\n"
                    "import oracle\n"
                    "opened = []\n"
                    "real_open = builtins.open\n"
                    "real_os_open = os.open\n"
                    "def spy_open(path, *a, **kw):\n"
                    "    opened.append(str(path))\n"
                    "    return real_open(path, *a, **kw)\n"
                    "def spy_os_open(path, *a, **kw):\n"
                    "    opened.append(str(path))\n"
                    "    return real_os_open(path, *a, **kw)\n"
                    "builtins.open = spy_open\n"
                    "os.open = spy_os_open\n"
                    "out_buf = io.BytesIO()\n"
                    "err_buf = io.BytesIO()\n"
                    "sys.stdout = io.TextIOWrapper(out_buf)\n"
                    "sys.stderr = io.TextIOWrapper(err_buf)\n"
                    "exit_code = [None]\n"
                    "class _Done(Exception): pass\n"
                    "def fake_exit(code):\n"
                    "    exit_code[0] = code\n"
                    "    raise _Done()\n"
                    "os._exit = fake_exit\n"
                    "try:\n"
                    f"    oracle.main(['--manifest', {mf!r}, '--input', {inp!r}])\n"
                    "except _Done:\n"
                    "    pass\n"
                    "builtins.open = real_open\n"
                    "os.open = real_os_open\n"
                    "real_stdout = os.fdopen(1, 'w', closefd=False)\n"
                    "real_stdout.write(json.dumps({'rc': exit_code[0], 'opened': opened, 'out': out_buf.getvalue().decode('utf-8'), 'err': err_buf.getvalue().decode('utf-8')}))\n"
                    "real_stdout.flush()\n"
                )
                proc = subprocess.run([sys.executable, "-I", "-B", "-c", driver], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, f"{label}: {proc.stderr}")
                info = json.loads(proc.stdout)
                self.assertEqual(info["rc"], 4, label)
                self.assertEqual(info["opened"], [mf], label)
                self.assertNotIn(inp, info["opened"], label)
                self.assertEqual(info["err"], "", label)
                parsed = compare.parse_strict_json(info["out"].encode("utf-8"))
                self.assertEqual(parsed["run_error_reason"], expected_reason, label)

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

    def test_ga03_open_fifo_limits_abort_without_eof(self) -> None:
        import threading

        empty_sha = hashlib.sha256(b"").hexdigest()
        base_mf = {
            "manifest_version": 1, "dataset_id": "ga03-fifo", "generator_version": None,
            "seed": None, "base_time": None, "generator_config": None, "profile": "curated",
            "input_sha256": empty_sha, "window_us": "60000000",
            "window_start": "2026-01-01T12:00:00.000000Z", "window_end": "2026-01-01T12:01:00.000000Z",
            "expected_logical": [], "expected_attempts": [],
        }
        mf_bytes = (json.dumps(base_mf, separators=(",", ":")) + "\n").encode("ascii")
        mf_sha = hashlib.sha256(mf_bytes).hexdigest()

        def run_fifo_case(mf_payload: bytes | None, in_payload: bytes | None, target: str) -> dict:
            with tempfile.TemporaryDirectory() as tmp:
                fifo = os.path.join(tmp, "stream.fifo")
                os.mkfifo(fifo)
                if target == "manifest":
                    mf_path = fifo
                    in_path = os.path.join(tmp, "never-open.jsonl")
                    stream_bytes = mf_payload or b""
                else:
                    mf_path = os.path.join(tmp, "m.json")
                    with open(mf_path, "wb") as f:
                        f.write(mf_bytes)
                    in_path = fifo
                    stream_bytes = in_payload or b""
                stop = threading.Event()
                wrote_all = threading.Event()

                def writer() -> None:
                    try:
                        fd = os.open(fifo, os.O_WRONLY)
                    except OSError:
                        return
                    try:
                        view = memoryview(stream_bytes)
                        pos = 0
                        while pos < len(stream_bytes) and not stop.is_set():
                            try:
                                n = os.write(fd, view[pos : pos + 65536])
                                pos += n
                            except BrokenPipeError:
                                return
                        wrote_all.set()
                        # Keep writer open on purpose until oracle exits or times out!
                        stop.wait(5.0)
                    finally:
                        os.close(fd)

                t = threading.Thread(target=writer, daemon=True)
                t.start()
                proc = subprocess.Popen(
                    [sys.executable, "-I", "-B", ORACLE, "--manifest", mf_path, "--input", in_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                try:
                    out, err = proc.communicate(timeout=4.0)
                finally:
                    stop.set()
                    if proc.poll() is None:
                        proc.kill()
                        proc.communicate()
                    t.join(timeout=3.0)
                self.assertEqual(proc.returncode, 4, f"{target}: rc={proc.returncode} err={err!r}")
                self.assertEqual(err, b"")
                return compare.parse_strict_json(out)

        # Attempt cap (content byte of 100001st record while writer stays open)
        r_att = run_fifo_case(None, b"x\n" * 100_000 + b"y", "input")
        self.assertEqual(r_att["run_error_reason"], "RESOURCE_LIMIT")
        self.assertEqual(r_att["snapshot"], {"manifest_sha256": mf_sha, "input_sha256": None})
        self.assertEqual(r_att["dataset_id"], "ga03-fifo")

        # Attempt cap (extra LF after record 100000 while writer stays open)
        r_lf = run_fifo_case(None, b"x\n" * 100_000 + b"\n", "input")
        self.assertEqual(r_lf["run_error_reason"], "RESOURCE_LIMIT")
        self.assertEqual(r_lf["snapshot"], {"manifest_sha256": mf_sha, "input_sha256": None})
        self.assertEqual(r_lf["dataset_id"], "ga03-fifo")

        # Manifest raw byte cap (128 MiB + 1 while writer stays open)
        r_mf = run_fifo_case(b" " * (oracle.MANIFEST_MAX_BYTES + 1), None, "manifest")
        self.assertEqual(r_mf["run_error_reason"], "RESOURCE_LIMIT")
        self.assertEqual(r_mf["snapshot"], {"manifest_sha256": None, "input_sha256": None})
        self.assertIsNone(r_mf["dataset_id"])

        # Input raw byte cap (256 MiB + 1 while writer stays open)
        r_in = run_fifo_case(None, b"x" * (oracle.INPUT_MAX_BYTES + 1), "input")
        self.assertEqual(r_in["run_error_reason"], "RESOURCE_LIMIT")
        self.assertEqual(r_in["snapshot"], {"manifest_sha256": mf_sha, "input_sha256": None})
        self.assertEqual(r_in["dataset_id"], "ga03-fifo")

    def test_ga03_read_counts_remaining_quota_and_exact_limit_controls(self) -> None:
        class SpyRawReader:
            def __init__(self, data: bytes) -> None:
                self.data = data
                self.pos = 0
                self.requests: list[int] = []

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def read(self, n: int) -> bytes:
                self.requests.append(n)
                chunk = self.data[self.pos : self.pos + n]
                self.pos += len(chunk)
                return chunk

        # Manifest raw cap = 10 bytes: excess at byte 11 triggers RESOURCE_LIMIT with read(11) and NO second read.
        spy_mf = SpyRawReader(b"0123456789Xextra")
        with mock.patch("builtins.open", return_value=spy_mf):
            with self.assertRaises(oracle._RunError) as ctx:
                oracle._read_bounded_manifest("spy-mf", max_bytes=10)
        self.assertEqual(ctx.exception.reason, "RESOURCE_LIMIT")
        self.assertEqual(spy_mf.requests, [11])
        self.assertEqual(spy_mf.pos, 11)

        # Manifest exact limit = 10 bytes succeeds (second read asks for remaining+1 = 1 byte and sees EOF).
        spy_mf_ok = SpyRawReader(b"0123456789")
        with mock.patch("builtins.open", return_value=spy_mf_ok):
            raw, _ = oracle._read_bounded_manifest("spy-mf", max_bytes=10)
        self.assertEqual(raw, b"0123456789")
        self.assertEqual(spy_mf_ok.requests, [11, 1])

        # Attempt cap = 3 records with exact final LF: succeeds; second read asks for 1 byte and sees EOF.
        mf_dummy = {"dataset_id": "spy-ds", "window_start_us": 0, "window_end_us": oracle.EVENT_TIME_MAX_US}
        spy_att_ok = SpyRawReader(b"a\nb\nc\n")
        with mock.patch("builtins.open", return_value=spy_att_ok):
            _sha, atts, _g = oracle._process_input("spy-in", mf_dummy, max_bytes=100, max_records=3)
        self.assertEqual(len(atts), 3)

        # Input raw cap = 5 bytes, excess at byte 6: requests [6] only, never reads past byte 6.
        spy_in_over = SpyRawReader(b"123456789")
        with mock.patch("builtins.open", return_value=spy_in_over):
            with self.assertRaises(oracle._RunError) as ctx:
                oracle._process_input("spy-in", mf_dummy, max_bytes=5, max_records=10)
        self.assertEqual(ctx.exception.reason, "RESOURCE_LIMIT")
        self.assertEqual(spy_in_over.requests, [6])
        self.assertEqual(spy_in_over.pos, 6)

        # Attempt cap = 2 records delivered in chunks of 4 bytes -> after 2nd record completes, asks for 1 byte!
        class Chunk4Reader(SpyRawReader):
            def read(self, n: int) -> bytes:
                self.requests.append(n)
                take = min(n, 4)
                chunk = self.data[self.pos : self.pos + take]
                self.pos += len(chunk)
                return chunk

        spy_rec = Chunk4Reader(b"a\nb\nc\nd\n")
        with mock.patch("builtins.open", return_value=spy_rec):
            with self.assertRaises(oracle._RunError) as ctx:
                oracle._process_input("spy-in", mf_dummy, max_bytes=100, max_records=2)
        self.assertEqual(ctx.exception.reason, "RESOURCE_LIMIT")
        self.assertEqual(spy_rec.requests, [101, 1])
        self.assertEqual(spy_rec.pos, 5)


if __name__ == "__main__":
    unittest.main()
