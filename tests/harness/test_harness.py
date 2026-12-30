"""Self-tests for the M1 verification harness (Brief §6.6, §10.2).

Every self-test group includes an unmodified passing control.
Approval self-tests run strictly on scratch copies with a test root, never on
the real repository files.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HARNESS_DIR, "..", ".."))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import compare  # noqa: E402
import run as harness_run  # noqa: E402

PY = harness_run.PYTHON_BIN


def _base_result_obj() -> dict:
    return {
        "result_version": 1,
        "dataset_id": "selftest-ds",
        "status": "complete",
        "certified": True,
        "snapshot": {"manifest_sha256": "a" * 64, "input_sha256": "b" * 64},
        "run_error_reason": None,
        "reconciliation": {
            "input_sha256_matched": True,
            "attempt_counts": {"total": "1", "valid": "1", "duplicate": "0", "conflict": "0", "invalid": "0"},
            "attempts": [{"delivery_index": "0", "expected": None, "actual": None, "matched": False}],
            "missing_logical_ids": ["a", "b"],
            "unexpected_logical_ids": [],
            "logical_content_mismatches": [],
            "out_of_range_logical_ids": [],
            "conflicts": [],
        },
        "aggregates": [],
    }


def _make_stub_py(code: str) -> list[str]:
    return [PY, "-I", "-B", "-c", code]


def _make_scratch_approval_repo(root_dir: str) -> str:
    """Create a minimal scratch repo with FINGERPRINTS.sha256 and return its test root digest."""
    for sub in ("tests/approved", "tests/fixtures/curated/c1"):
        os.makedirs(os.path.join(root_dir, sub), exist_ok=True)
    with open(os.path.join(root_dir, "tests/fixtures/curated/c1/expected.json"), "wb") as f:
        f.write(b'{"result_version":1}\n')
    with open(os.path.join(root_dir, "tests/approved/namespace_bindings.json"), "wb") as f:
        f.write(b'{"bindings":{}}\n')
    with open(os.path.join(root_dir, "tests/approved/RECIPE_FINGERPRINTS.json"), "wb") as f:
        f.write(b'{"recipes":{}}\n')
    rel_files = [
        "tests/approved/RECIPE_FINGERPRINTS.json",
        "tests/approved/namespace_bindings.json",
        "tests/fixtures/curated/c1/expected.json",
    ]
    lines = []
    for rel in sorted(rel_files):
        digest, _ = harness_run.sha256_file(os.path.join(root_dir, rel))
        lines.append(f"{digest}  {rel}\n")
    fp_path = os.path.join(root_dir, "tests/approved/FINGERPRINTS.sha256")
    with open(fp_path, "wb") as f:
        f.write("".join(lines).encode("utf-8"))
    root_digest, _ = harness_run.sha256_file(fp_path)
    return root_digest


class TestTypesShapeSyntaxAndCanonical(unittest.TestCase):
    def setUp(self) -> None:
        self.expected_obj = _base_result_obj()
        self.expected_raw = json.dumps(self.expected_obj, indent=2).encode("utf-8") + b"\n"
        self.exp_canon = compare.canonical_bytes(self.expected_obj)
        self.exp_canon_sha = hashlib.sha256(self.exp_canon).hexdigest()
        self.exp_canon_size = len(self.exp_canon)

    def _assert_same_verdict(self, actual_raw: bytes, expected_verdict: str) -> None:
        v_norm, _ = compare.compare_result_bytes(actual_raw, self.expected_raw)
        v_canon, _ = compare.compare_result_canonical(actual_raw, self.exp_canon_sha, self.exp_canon_size)
        self.assertEqual(v_norm, expected_verdict)
        self.assertEqual(v_canon, expected_verdict)
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "out.json")
            with open(p, "wb") as f:
                f.write(actual_raw)
            v_file, _ = compare.compare_result_canonical_file(p, self.exp_canon_sha, self.exp_canon_size)
            self.assertEqual(v_file, expected_verdict)

    def test_control_accepts_reordered_keys_and_whitespace(self) -> None:
        reordered = dict(reversed(list(self.expected_obj.items())))
        raw = json.dumps(reordered, separators=(" , "[0:2], " : ")).encode("utf-8") + b"  \r\n"
        self._assert_same_verdict(raw, "accepted")

    def test_types_and_shape(self) -> None:
        # true for 1
        d = _base_result_obj()
        d["result_version"] = True
        self._assert_same_verdict(json.dumps(d).encode("utf-8"), "RESULT_MISMATCH")
        # number for string
        d = _base_result_obj()
        d["dataset_id"] = 123
        self._assert_same_verdict(json.dumps(d).encode("utf-8"), "RESULT_MISMATCH")
        # float
        raw_float = self.expected_raw.replace(b'"result_version": 1', b'"result_version": 1.0')
        self._assert_same_verdict(raw_float, "RESULT_SYNTAX")
        # exponent
        raw_exp = self.expected_raw.replace(b'"result_version": 1', b'"result_version": 1e0')
        self._assert_same_verdict(raw_exp, "RESULT_SYNTAX")
        # extra key
        d = _base_result_obj()
        d["extra"] = 1
        self._assert_same_verdict(json.dumps(d).encode("utf-8"), "RESULT_MISMATCH")
        # missing key
        d = _base_result_obj()
        del d["status"]
        self._assert_same_verdict(json.dumps(d).encode("utf-8"), "RESULT_MISMATCH")
        # unsorted array
        d = _base_result_obj()
        d["reconciliation"]["missing_logical_ids"] = ["b", "a"]
        self._assert_same_verdict(json.dumps(d).encode("utf-8"), "RESULT_MISMATCH")

    def test_syntax_rejections(self) -> None:
        cases = [
            b"\xef\xbb\xbf" + self.expected_raw,  # BOM
            self.expected_raw.replace(b'"result_version": 1', b'"result_version": NaN'),
            self.expected_raw.replace(b'"result_version": 1', b'"result_version": Infinity'),
            b'{"result_version":1,"result\\u005fversion":1}',
            b'{"dataset_id":"\\uD800"}',
            b'{"dataset_id":"\\uDC00"}',
            b'{"result_version":1} trailing',
            b'{"result_version":1}{"x":2}',
            b'{"result_version":',
            b'{"result_version":01}',
            b'{"result_version":-0}',
            b'{"dataset_id":"\xff"}',
            b"",
        ]
        for raw in cases:
            self._assert_same_verdict(raw, "RESULT_SYNTAX")


class TestProcessNonResultAndModeBranch(unittest.TestCase):
    def test_process_group(self) -> None:
        expected_obj = _base_result_obj()
        with tempfile.TemporaryDirectory() as tmp:
            exp_path = os.path.join(tmp, "expected.json")
            with open(exp_path, "wb") as f:
                f.write(json.dumps(expected_obj).encode("utf-8"))
            good_json = json.dumps(expected_obj)
            # Control
            out, det, _ = harness_run._run_evaluator_check(
                _make_stub_py(f"import sys; sys.stdout.write({good_json!r})"),
                "/dev/null", "/dev/null", 0, exp_path, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "accepted", det)
            # Wrong exit code with valid JSON
            out, _, _ = harness_run._run_evaluator_check(
                _make_stub_py(f"import sys; sys.stdout.write({good_json!r}); raise SystemExit(3)"),
                "/dev/null", "/dev/null", 0, exp_path, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Crash (exit 101)
            out, _, _ = harness_run._run_evaluator_check(
                _make_stub_py("raise SystemExit(101)"),
                "/dev/null", "/dev/null", 0, exp_path, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Signal (SIGTERM)
            out, _, _ = harness_run._run_evaluator_check(
                _make_stub_py("import os, signal; os.kill(os.getpid(), signal.SIGTERM)"),
                "/dev/null", "/dev/null", 0, exp_path, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Timeout
            out, _, _ = harness_run._run_evaluator_check(
                _make_stub_py("import time; time.sleep(5)"),
                "/dev/null", "/dev/null", 0, exp_path, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                timeout_s=0.3,
            )
            self.assertEqual(out, "rejected:PROCESS")

    def test_non_result_usage_group(self) -> None:
        marker = "NP_SELFTEST_USAGE_MARKER_11AA22BB"
        with tempfile.TemporaryDirectory() as tmp:
            # Control
            out, det, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import sys; sys.stderr.write('usage error\\n'); raise SystemExit(4)"),
                "usage", [marker], [os.path.join(tmp, "nope")], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "accepted", det)
            # Prints JSON on stdout
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import sys; sys.stdout.write('{}'); sys.stderr.write('err\\n'); raise SystemExit(4)"),
                "usage", [marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Exits 2
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import sys; sys.stderr.write('err\\n'); raise SystemExit(2)"),
                "usage", [marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Echoes marker
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py(f"import sys; sys.stderr.write('{marker}\\n'); raise SystemExit(4)"),
                "usage", [marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:PROCESS")

    def test_failed_stdout_group(self) -> None:
        path_marker = "np_selftest_path_33cc44dd"
        payload_marker = "np_selftest_payload_55ee66ff"
        with tempfile.TemporaryDirectory() as tmp:
            # Control with real closed pipe: exits 4 ONLY on BrokenPipeError (GA06)
            out, det, st_cp = harness_run._run_cli_non_result_check(
                _make_stub_py(
                    "import errno, os, sys\n"
                    "try:\n"
                    "    sys.stdout.write('{\"result_version\":1')\n"
                    "    sys.stdout.flush()\n"
                    "except BrokenPipeError:\n"
                    "    os._exit(4)\n"
                    "except OSError as exc:\n"
                    "    if exc.errno == errno.EPIPE:\n"
                    "        os._exit(4)\n"
                    "    os._exit(3)\n"
                    "os._exit(0)\n"
                ),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="closed_pipe",
            )
            self.assertEqual(out, "accepted", det)
            self.assertFalse(st_cp.get("partial_stdout_accepted"))
            # GA06 negative control: stub that writes NOTHING and exits 4 on midway_pipe -> rejected:PROCESS
            out_nw, det_nw, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import os; os._exit(4)"),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="midway_pipe", midway_read_bytes=1024,
            )
            self.assertEqual(out_nw, "rejected:PROCESS", det_nw)
            self.assertIn("prefix", det_nw)
            # GA06 positive midway control: receives full 1024-byte partial JSON prefix, rejected by strict parser
            out_mw, det_mw, st_mw = harness_run._run_cli_non_result_check(
                _make_stub_py(
                    "import errno, os, sys\n"
                    "head = '{\"aggregates\":[' + (' ' * 4081)\n"
                    "tail = ' ' * 4096\n"
                    "try:\n"
                    "    sys.stdout.write(head); sys.stdout.flush()\n"
                    "    for _ in range(1000):\n"
                    "        sys.stdout.write(tail); sys.stdout.flush()\n"
                    "except BrokenPipeError:\n"
                    "    os._exit(4)\n"
                    "os._exit(0)\n"
                ),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="midway_pipe", midway_read_bytes=1024,
            )
            self.assertEqual(out_mw, "accepted", det_mw)
            self.assertEqual(st_mw["midway_bytes_read"], 1024)
            self.assertTrue(st_mw.get("midway_prefix_rejected_syntax"))
            self.assertFalse(st_mw.get("partial_stdout_accepted"))
            # GA06 negative control: v16-26 stub on an OPEN stdout pipe must NOT exit 4 (returns 0 -> rejected:PROCESS)
            with open(os.path.join(REPO_ROOT, "tests/fixtures/curated/v16-26-stdout-closed-pipe/case.json")) as f:
                v26_stub = json.load(f)["gate_a_stub"]
            out_open, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py(v26_stub),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode=None,
            )
            self.assertEqual(out_open, "rejected:PROCESS")
            # Partial stdout bytes cannot constitute an accepted result
            v_part, _ = compare.compare_result_bytes(b'{"result_version":1', b'{"result_version":1}')
            self.assertEqual(v_part, "RESULT_SYNTAX")
            # Echoes path marker
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py(f"import sys; sys.stderr.write('{path_marker}'); raise SystemExit(4)"),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="closed_pipe",
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Echoes payload marker
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py(f"import sys; sys.stderr.write('{payload_marker}'); raise SystemExit(4)"),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="closed_pipe",
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Exits 0
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("raise SystemExit(0)"),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="closed_pipe",
            )
            self.assertEqual(out, "rejected:PROCESS")
            # Ends by signal
            out, _, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import os, signal; os.kill(os.getpid(), signal.SIGKILL)"),
                "failed_stdout", [path_marker, payload_marker], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="closed_pipe",
            )
            self.assertEqual(out, "rejected:PROCESS")

    def test_mode_branch_group(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exp_in = os.path.join(tmp, "exp.in")
            exp_mf = os.path.join(tmp, "exp.mf")
            with open(exp_in, "wb") as f:
                f.write(b"abc\n")
            with open(exp_mf, "wb") as f:
                f.write(b"def\n")
            # Control generator stub
            out, det, _ = harness_run._run_generator_check(
                _make_stub_py(
                    "import sys\n"
                    "open(sys.argv[1],'wb').write(b'abc\\n')\n"
                    "open(sys.argv[2],'wb').write(b'def\\n')\n"
                ),
                ["{OUT_INPUT}", "{OUT_MANIFEST}"],
                {"input": exp_in, "manifest": exp_mf}, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "accepted", det)
            # One changed byte in one file
            out, _, _ = harness_run._run_generator_check(
                _make_stub_py(
                    "import sys\n"
                    "open(sys.argv[1],'wb').write(b'abd\\n')\n"
                    "open(sys.argv[2],'wb').write(b'def\\n')\n"
                ),
                ["{OUT_INPUT}", "{OUT_MANIFEST}"],
                {"input": exp_in, "manifest": exp_mf}, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:RESULT_MISMATCH")
            # Prints valid evaluator JSON but writes no files
            valid_json = json.dumps(_base_result_obj())
            out, _, _ = harness_run._run_generator_check(
                _make_stub_py(f"import sys; sys.stdout.write({valid_json!r})"),
                ["{OUT_INPUT}", "{OUT_MANIFEST}"],
                {"input": exp_in, "manifest": exp_mf}, None, tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "rejected:RESULT_MISMATCH")
            # Unknown mode -> SETUP (negative harness control: underlying run is rejected:SETUP)
            bad_case = os.path.join(tmp, "case.json")
            with open(bad_case, "wb") as f:
                f.write(b'{"id":"unk","mode":"bogus_mode"}')
            res = harness_run.run_case(tmp, bad_case, None, {}, {}, {}, [PY], [PY], tmp)
            self.assertEqual(res["outcome"], "rejected:SETUP")
            self.assertFalse(res["test_passed"])


class TestResourceMonitor(unittest.TestCase):
    def test_scratch_growth_and_control(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "work")
            os.makedirs(scratch, exist_ok=True)
            # Control: small scratch file passes
            st = harness_run.run_monitored_command(
                _make_stub_py(
                    "import sys\n"
                    f"open({os.path.join(scratch, 'ok.bin')!r},'wb').write(b'x'*1024)\n"
                ),
                stdout_path=os.path.join(tmp, "out"),
                stderr_path=os.path.join(tmp, "err"),
                scratch_dirs=[scratch],
                cleanup_on_breach=[scratch],
                scratch_limit=2 * 1024 * 1024,
                poll_interval_s=0.01,
            )
            self.assertIsNone(st["breach_stage"])
            self.assertEqual(st["exit_code"], 0)
            self.assertIsNotNone(st["time_max_rss_bytes"])
            # Breach: growing scratch file stopped and deleted
            grow_dir = os.path.join(tmp, "grow")
            os.makedirs(grow_dir, exist_ok=True)
            grow_file = os.path.join(grow_dir, "big.bin")
            st = harness_run.run_monitored_command(
                _make_stub_py(
                    "import time\n"
                    f"f = open({grow_file!r}, 'wb')\n"
                    "for _ in range(100):\n"
                    "    f.write(b'a' * (512 * 1024))\n"
                    "    f.flush()\n"
                    "    time.sleep(0.02)\n"
                ),
                stdout_path=os.path.join(tmp, "out2"),
                stderr_path=os.path.join(tmp, "err2"),
                scratch_dirs=[grow_dir],
                cleanup_on_breach=[grow_dir],
                scratch_limit=2 * 1024 * 1024,
                poll_interval_s=0.01,
            )
            self.assertEqual(st["breach_stage"], "RESOURCE_BUDGET")
            self.assertFalse(os.path.exists(grow_dir))

    def test_overlapping_children_combined_memory(self) -> None:
        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            # Measure self RSS + one 48 MiB child, then run two overlapping 48 MiB
            # children with a limit strictly between (1 child) and (2 children).
            self_rss = harness_run.pid_rss_bytes(os.getpid())
            # Child allocates 48 MiB (touches every page) and sleeps briefly.
            alloc_code = (
                "import time\n"
                "b = bytearray(48 * 1024 * 1024)\n"
                "for i in range(0, len(b), 4096): b[i] = 1\n"
                "time.sleep(0.6)\n"
            )
            # Control: one child stays under limit.
            one_limit = self_rss + 96 * 1024 * 1024
            st_one = harness_run.run_monitored_command(
                _make_stub_py(alloc_code),
                stdout_path=os.path.join(tmp, "o1"),
                stderr_path=os.path.join(tmp, "e1"),
                scratch_dirs=[tmp],
                memory_limit=one_limit,
                poll_interval_s=0.02,
            )
            self.assertIsNone(st_one["breach_stage"], st_one)
            self.assertEqual(st_one["exit_code"], 0)
            # Breach: two overlapping children pass the limit ONLY together.
            two_code = (
                "import subprocess, sys, time\n"
                f"c = {alloc_code!r}\n"
                "p1 = subprocess.Popen([sys.executable, '-I', '-B', '-c', c])\n"
                "p2 = subprocess.Popen([sys.executable, '-I', '-B', '-c', c])\n"
                "p1.wait(); p2.wait()\n"
            )
            st_two = harness_run.run_monitored_command(
                _make_stub_py(two_code),
                stdout_path=os.path.join(tmp, "o2"),
                stderr_path=os.path.join(tmp, "e2"),
                scratch_dirs=[tmp],
                memory_limit=one_limit,
                poll_interval_s=0.02,
            )
            self.assertEqual(st_two["breach_stage"], "RESOURCE_BUDGET", st_two)
            self.assertGreater(st_two["peak_tree_rss_bytes"], one_limit)


class TestApprovalPreflight(unittest.TestCase):
    def test_approval_group_on_scratch_copies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Control: unmodified scratch repo passes
            good = os.path.join(tmp, "good")
            root = _make_scratch_approval_repo(good)
            harness_run.run_preflight(good, root)

            # Missing APPROVED_ROOT -> SETUP
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run.run_preflight(good, None)
            self.assertEqual(ctx.exception.stage, "SETUP")

            # Edited expected.json -> FINGERPRINT
            bad_exp = os.path.join(tmp, "bad_exp")
            root_be = _make_scratch_approval_repo(bad_exp)
            with open(os.path.join(bad_exp, "tests/fixtures/curated/c1/expected.json"), "wb") as f:
                f.write(b'{"result_version":2}\n')
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run.run_preflight(bad_exp, root_be)
            self.assertEqual(ctx.exception.stage, "FINGERPRINT")

            # Edited expected.json + matching edit to FINGERPRINTS.sha256 -> APPROVAL_ROOT
            bad_root = os.path.join(tmp, "bad_root")
            root_br = _make_scratch_approval_repo(bad_root)
            exp_p = os.path.join(bad_root, "tests/fixtures/curated/c1/expected.json")
            with open(exp_p, "wb") as f:
                f.write(b'{"result_version":2}\n')
            fp_p = os.path.join(bad_root, "tests/approved/FINGERPRINTS.sha256")
            table = harness_run.parse_fingerprints_table(fp_p)
            lines = []
            for rel in sorted(table):
                d, _ = harness_run.sha256_file(os.path.join(bad_root, rel))
                lines.append(f"{d}  {rel}\n")
            with open(fp_p, "wb") as f:
                f.write("".join(lines).encode("utf-8"))
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run.run_preflight(bad_root, root_br)
            self.assertEqual(ctx.exception.stage, "APPROVAL_ROOT")

            # Edited namespace catalog -> FINGERPRINT
            bad_ns = os.path.join(tmp, "bad_ns")
            root_ns = _make_scratch_approval_repo(bad_ns)
            with open(os.path.join(bad_ns, "tests/approved/namespace_bindings.json"), "wb") as f:
                f.write(b'{"bindings":{"x":{}}}\n')
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run.run_preflight(bad_ns, root_ns)
            self.assertEqual(ctx.exception.stage, "FINGERPRINT")

            # Unlisted extra fixture -> FINGERPRINT
            extra = os.path.join(tmp, "extra")
            root_ex = _make_scratch_approval_repo(extra)
            with open(os.path.join(extra, "tests/fixtures/extra.txt"), "wb") as f:
                f.write(b"unlisted\n")
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run.run_preflight(extra, root_ex)
            self.assertEqual(ctx.exception.stage, "FINGERPRINT")


class TestCoverageAndEntryPoints(unittest.TestCase):
    def test_coverage_variant_removal_detected(self) -> None:
        cov_path = os.path.join(REPO_ROOT, "tests", "approved", "COVERAGE.json")
        # Control: full COVERAGE.json passes
        ok, errs, counts = harness_run.check_coverage(REPO_ROOT, "A", cov_path)
        self.assertTrue(ok, errs)
        self.assertEqual(counts["total"], len(harness_run.REQUIRED_COVERAGE_IDS))
        # Remove one variant while parent V18-10 siblings remain
        with open(cov_path, "rb") as f:
            cov = json.loads(f.read().decode("utf-8"))
        cov["entries"] = [e for e in cov["entries"] if e["id"] != "V18-10/gap"]
        with tempfile.TemporaryDirectory() as tmp:
            tampered = os.path.join(tmp, "COVERAGE.json")
            with open(tampered, "w", encoding="utf-8") as f:
                json.dump(cov, f)
            ok2, errs2, _ = harness_run.check_coverage(REPO_ROOT, "A", tampered)
            self.assertFalse(ok2)
            self.assertTrue(any("V18-10/gap" in e for e in errs2), errs2)

    def test_coverage_rejects_bad_targets_slots_and_verdicts(self) -> None:
        cov_path = os.path.join(REPO_ROOT, "tests", "approved", "COVERAGE.json")
        with open(cov_path, "rb") as f:
            orig_cov = json.loads(f.read().decode("utf-8"))

        def mutate_and_check(mutator, expect_substr: str) -> None:
            cov = json.loads(json.dumps(orig_cov))
            mutator(cov["entries"])
            with tempfile.TemporaryDirectory() as tmp:
                p = os.path.join(tmp, "COVERAGE.json")
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(cov, f)
                ok, errs, _ = harness_run.check_coverage(REPO_ROOT, "A", p)
                self.assertFalse(ok, f"expected failure containing {expect_substr!r}")
                self.assertTrue(any(expect_substr in e for e in errs), errs)

        def by_id(entries, eid):
            return next(e for e in entries if e["id"] == eid)

        # Nonexistent recipe target
        mutate_and_check(lambda es: by_id(es, "V16-03").__setitem__("target", "recipe:does-not-exist"), "does-not-exist")
        # Nonexistent entry target
        mutate_and_check(lambda es: by_id(es, "V01-14/verify").__setitem__("target", "entry:missing-root:bogus"), "bogus")
        # Nonexistent mutant target
        mutate_and_check(lambda es: by_id(es, "V15/M01").__setitem__("target", "mutant:M99"), "M99")
        # Wrong row reason verdict
        mutate_and_check(lambda es: by_id(es, "V03-01")["expected_verdict"].__setitem__("reason", "FIELD_SHAPE"), "V03-01")
        # Wrong status verdict
        mutate_and_check(lambda es: by_id(es, "V01-08/golden-v1")["expected_verdict"].__setitem__("status", "incomplete"), "V01-08/golden-v1")
        # Wrong X rejection verdict
        mutate_and_check(lambda es: by_id(es, "V01-09")["expected_verdict"].__setitem__("rejection", "SETUP"), "V01-09")

        # Incorrect label slot in a scratch repo copy (label points to delivery index 99)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "repo")
            for sub in ("tests/approved", "tests/fixtures/curated", "tests/fixtures/controls", "tests/harness", "tests/mutants/harness", "docs/reviews/m1-impl"):
                shutil.copytree(os.path.join(REPO_ROOT, sub), os.path.join(scratch, sub))
            shutil.copy2(os.path.join(REPO_ROOT, "Makefile"), os.path.join(scratch, "Makefile"))
            cj = os.path.join(scratch, "tests", "fixtures", "curated", "v03-json", "case.json")
            with open(cj, "r", encoding="utf-8") as f:
                c = json.load(f)
            c["labels"]["bom"] = 99
            with open(cj, "w", encoding="utf-8") as f:
                json.dump(c, f)
            ok, errs, _ = harness_run.check_coverage(scratch, "A")
            self.assertFalse(ok)
            self.assertTrue(any("slot '99'" in e or "slot" in e for e in errs), errs)

    def test_entry_points_missing_root_and_unlisted_file(self) -> None:
        # Build a scratch copy of the repo (with its own test root) so real files are never touched.
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "repo")
            os.makedirs(scratch)
            shutil.copy2(os.path.join(REPO_ROOT, "Makefile"), os.path.join(scratch, "Makefile"))
            for sub in ("docs/specs", "tests/approved", "tests/fixtures", "tests/reference", "tests/harness", "tests/mutants/harness"):
                shutil.copytree(os.path.join(REPO_ROOT, sub), os.path.join(scratch, sub))
            fp_path = os.path.join(scratch, "tests", "approved", "FINGERPRINTS.sha256")
            if not os.path.isfile(fp_path):
                # In case tests are run prior to initial table generation
                self.skipTest("FINGERPRINTS.sha256 not yet generated")
            # Recompute scratch test root (handles any local edit in progress; never reported as approved)
            test_root, _ = harness_run.sha256_file(fp_path)
            base_env = {k: v for k, v in os.environ.items() if k not in ("APPROVED_ROOT", "GATE")}

            # Control: make verify-approved passes with test root
            ctrl = subprocess.run(
                ["make", "-C", scratch, "verify-approved"],
                env={**base_env, "APPROVED_ROOT": test_root},
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(ctrl.returncode, 0, ctrl.stdout + ctrl.stderr)

            # V01-14: missing APPROVED_ROOT -> SETUP, nonzero exit, no case run
            for target in ("verify-approved", "verify", "verify-limits", "mutants"):
                proc = subprocess.run(
                    ["make", "-C", scratch, target, "GATE=A"],
                    env=base_env,
                    capture_output=True, text=True, check=False,
                )
                self.assertNotEqual(proc.returncode, 0, target)
                combined = proc.stdout + proc.stderr
                self.assertIn("SETUP", combined, f"{target}: {combined}")
                self.assertNotIn('"results"', combined, f"{target}: ran cases!")

            # V01-15: unlisted extra file under tests/fixtures/ -> FINGERPRINT, nonzero exit, no case run
            unlisted = os.path.join(scratch, "tests", "fixtures", "unlisted-probe.txt")
            with open(unlisted, "wb") as f:
                f.write(b"unlisted\n")
            for target in ("verify-approved", "verify", "verify-limits", "mutants"):
                proc = subprocess.run(
                    ["make", "-C", scratch, target, "GATE=A"],
                    env={**base_env, "APPROVED_ROOT": test_root},
                    capture_output=True, text=True, check=False,
                )
                self.assertNotEqual(proc.returncode, 0, target)
                combined = proc.stdout + proc.stderr
                self.assertIn("FINGERPRINT", combined, f"{target}: {combined}")
                self.assertNotIn('"results"', combined, f"{target}: ran cases!")


class TestGA01CallerSurvival(unittest.TestCase):
    """GA01 regression: timeout, memory, and scratch breaches kill only owned
    descendants, never the calling process, parent, or unrelated pgrp siblings.
    """

    def _run_isolated_breach(self, scenario: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            driver = f"""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, {HARNESS_DIR!r})
import run as hr

# Unrelated sibling sharing the caller's process group (stands in for Make / shell)
sib = subprocess.Popen([sys.executable, '-I', '-B', '-c', 'import time; time.sleep(10)'])
time.sleep(0.05)

scratch = os.path.join({tmp!r}, 'breach_scratch')
os.makedirs(scratch, exist_ok=True)
gc_pid_file = os.path.join({tmp!r}, 'gc.pid')

if {scenario!r} == 'timeout':
    cmd = [sys.executable, '-I', '-B', '-c',
           f"import os, subprocess, sys, time; gc=subprocess.Popen([sys.executable,'-I','-B','-c','import time; time.sleep(10)']); open({{gc_pid_file!r}},'w').write(str(gc.pid)); time.sleep(10)"]
    kwargs = dict(timeout_s=0.35, cleanup_on_breach=[scratch])
elif {scenario!r} == 'memory':
    self_rss = hr.pid_rss_bytes(os.getpid())
    cmd = [sys.executable, '-I', '-B', '-c',
           f"import subprocess, sys, time; gc=subprocess.Popen([sys.executable,'-I','-B','-c','import time; b=bytearray(64*1024*1024); b[::4096]=bytes([1])*(len(b)//4096); time.sleep(10)']); open({{gc_pid_file!r}},'w').write(str(gc.pid)); time.sleep(10)"]
    kwargs = dict(memory_limit=self_rss + 32*1024*1024, timeout_s=5.0, cleanup_on_breach=[scratch])
else:
    grow_path = os.path.join(scratch, 'grow.bin')
    cmd = [sys.executable, '-I', '-B', '-c',
           f"import subprocess, sys, time; gc=subprocess.Popen([sys.executable,'-I','-B','-c','import time; time.sleep(10)']); open({{gc_pid_file!r}},'w').write(str(gc.pid)); f=open({{grow_path!r}},'wb'); [ (f.write(b'x'*(512*1024)), f.flush(), time.sleep(0.02)) for _ in range(100) ]"]
    kwargs = dict(scratch_limit=2*1024*1024, timeout_s=5.0, cleanup_on_breach=[scratch])

st = hr.run_monitored_command(
    cmd,
    stdout_path=os.path.join({tmp!r}, 'out'),
    stderr_path=os.path.join({tmp!r}, 'err'),
    scratch_dirs=[scratch],
    poll_interval_s=0.02,
    include_self_rss=True,
    **kwargs,
)
time.sleep(0.2)
gc_alive = False
if os.path.exists(gc_pid_file):
    gc_pid = int(open(gc_pid_file).read().strip())
    try:
        os.kill(gc_pid, 0)
        gc_alive = (hr.pid_start_time(gc_pid) is not None)
    except OSError:
        gc_alive = False
sib_alive = (sib.poll() is None)
sib.terminate()
sib.wait(timeout=3)
print(json.dumps({{
    'breach_stage': st['breach_stage'],
    'sib_alive': sib_alive,
    'gc_alive': gc_alive,
    'scratch_exists': os.path.exists(scratch),
    'terminated_by_signal': st['terminated_by_signal'],
}}))
"""
            proc = subprocess.Popen(
                [PY, "-I", "-B", "-c", driver],
                start_new_session=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            out, err = proc.communicate(timeout=15)
            self.assertEqual(proc.returncode, 0, f"{scenario}: rc={proc.returncode} err={err}")
            return json.loads(out.strip().splitlines()[-1])

    def test_timeout_preserves_caller_and_kills_owned_tree(self) -> None:
        res = self._run_isolated_breach("timeout")
        self.assertEqual(res["breach_stage"], "PROCESS")
        self.assertTrue(res["sib_alive"], res)
        self.assertFalse(res["gc_alive"], res)
        self.assertTrue(res["terminated_by_signal"], res)
        self.assertFalse(res["scratch_exists"], res)

    def test_memory_breach_preserves_caller_kills_tree_and_cleans_scratch(self) -> None:
        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        res = self._run_isolated_breach("memory")
        self.assertEqual(res["breach_stage"], "RESOURCE_BUDGET")
        self.assertTrue(res["sib_alive"], res)
        self.assertFalse(res["gc_alive"], res)
        self.assertFalse(res["scratch_exists"], res)

    def test_scratch_breach_preserves_caller_kills_tree_and_cleans_scratch(self) -> None:
        res = self._run_isolated_breach("scratch")
        self.assertEqual(res["breach_stage"], "RESOURCE_BUDGET")
        self.assertTrue(res["sib_alive"], res)
        self.assertFalse(res["gc_alive"], res)
        self.assertFalse(res["scratch_exists"], res)


class TestGA04PhaseAccounting(unittest.TestCase):
    """GA04 regression: recipe_build, compare, mutant_setup supervised and missing measurement fails visibly."""

    def test_recipe_build_breach_stops_and_cleans_scratch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rec_dir = os.path.join(tmp, "rec")
            os.makedirs(rec_dir)
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run._run_recipe_build_monitored(
                    REPO_ROOT, "v01-07-gen-node-10000", rec_dir, tmp, [tmp],
                    harness_run.MEMORY_LIMIT_BYTES, scratch_limit=1024, timeout_s=10.0,
                )
            self.assertEqual(ctx.exception.stage, "RESOURCE_BUDGET")
            self.assertFalse(os.path.exists(rec_dir))

    def test_compare_phase_measured_and_aggregated(self) -> None:
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        gdir = os.path.join(REPO_ROOT, "tests", "fixtures", "golden")
        with tempfile.TemporaryDirectory() as tmp:
            out, det, stats = harness_run._run_evaluator_check(
                [PY, "-I", "-B", oracle_py],
                os.path.join(gdir, "golden-gen-v1.manifest.json"),
                os.path.join(gdir, "golden-gen-v1.jsonl"),
                0,
                os.path.join(gdir, "golden-gen-v1.expected.json"),
                None,
                tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES,
                harness_run.SCRATCH_LIMIT_BYTES,
            )
            self.assertEqual(out, "accepted", det)
            cmp_stats = stats.get("compare_stats")
            self.assertIsNotNone(cmp_stats)
            self.assertGreater(cmp_stats["time_max_rss_bytes"], 0)
            self.assertGreater(cmp_stats["peak_tree_rss_bytes"], 0)
            agg = harness_run._aggregate_phase_stats({"subject": stats, "compare": cmp_stats})
            self.assertGreaterEqual(agg["peak_time_rss_bytes"], max(stats["time_max_rss_bytes"], cmp_stats["time_max_rss_bytes"]))
            self.assertGreaterEqual(agg["peak_tree_rss_bytes"], max(stats["peak_tree_rss_bytes"], cmp_stats["peak_tree_rss_bytes"]))

    def test_mutant_setup_breach_cleans_scratch(self) -> None:
        import mutants as mutants_mod

        with open(os.path.join(REPO_ROOT, "tests", "mutants", "harness", "map.json"), "rb") as f:
            entry = json.loads(f.read().decode("utf-8"))["mutants"][0]
        with tempfile.TemporaryDirectory() as tmp:
            res = mutants_mod.run_harness_mutant(
                REPO_ROOT, entry, "0" * 64, tmp,
                memory_limit=harness_run.MEMORY_LIMIT_BYTES,
                scratch_limit=64 * 1024,
            )
            self.assertFalse(res["caught"])
            self.assertIn("RESOURCE_BUDGET", res.get("error", ""), res)
            self.assertEqual(os.listdir(tmp), [], "mutant scratch directory was not cleaned up")

    def test_missing_measurement_fails_visibly(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(harness_run, "_LIBPROC", None):
                st = harness_run.run_monitored_command(
                    [PY, "-I", "-B", "-c", "pass"],
                    stdout_path=os.path.join(tmp, "o"),
                    stderr_path=os.path.join(tmp, "e"),
                    scratch_dirs=[tmp],
                )
                self.assertEqual(st["breach_stage"], "SETUP")
                with self.assertRaises(harness_run.HarnessRejection) as ctx:
                    harness_run._measure_in_process_phase(lambda: 1, [tmp])
                self.assertEqual(ctx.exception.stage, "SETUP")

            # Large-run preflight fails visibly if available_memory_bytes() returns None.
            repo = os.path.join(tmp, "repo")
            root = _make_scratch_approval_repo(repo)
            ns = type("Args", (), {"repo_root": repo, "gate": "A"})()
            with mock.patch.dict(os.environ, {"APPROVED_ROOT": root}), mock.patch.object(
                harness_run, "available_memory_bytes", return_value=None
            ):
                rc = harness_run.cmd_verify(ns, "large")
            self.assertEqual(rc, 4)

    def test_generator_and_v01_12_phases_and_scratch_dirs(self) -> None:
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        fp_table = harness_run.parse_fingerprints_table(os.path.join(REPO_ROOT, "tests", "approved", "FINGERPRINTS.sha256"))
        with open(os.path.join(REPO_ROOT, "tests", "approved", "RECIPE_FINGERPRINTS.json"), "rb") as f:
            recipe_fps = json.loads(f.read().decode("utf-8"))
        with open(os.path.join(REPO_ROOT, "tests", "approved", "namespace_bindings.json"), "rb") as f:
            bindings = json.loads(f.read().decode("utf-8"))
        root, _ = harness_run.sha256_file(os.path.join(REPO_ROOT, "tests", "approved", "FINGERPRINTS.sha256"))
        with tempfile.TemporaryDirectory() as tmp:
            gen_case = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v01-01-gen-golden-v1", "case.json")
            res_gen = harness_run.run_case(
                REPO_ROOT, gen_case, root, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                tmp,
            )
            self.assertTrue(res_gen["test_passed"], res_gen)
            self.assertIn("fingerprint", res_gen["phase_stats"])
            self.assertIn("subject", res_gen["phase_stats"])
            self.assertGreater(res_gen["aggregate_stats"]["peak_time_rss_bytes"], 0)

            # V01-12 setup_copy monitors the altered-repo copy and cleans scratch on breach.
            ctrl_case = os.path.join(REPO_ROOT, "tests", "fixtures", "controls", "approval-altered", "case.json")
            res_copy = harness_run.run_case(
                REPO_ROOT, ctrl_case, root, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                tmp,
                scratch_limit=64 * 1024,
            )
            self.assertEqual(res_copy["outcome"], "rejected:RESOURCE_BUDGET", res_copy)
            self.assertFalse(res_copy["test_passed"], res_copy)
            self.assertIn("setup_copy", res_copy["phase_stats"])
            self.assertEqual(res_copy["phase_stats"]["setup_copy"]["breach_stage"], "RESOURCE_BUDGET")
            self.assertEqual(os.listdir(tmp), [], "V01-12 scratch directory not cleaned on setup_copy breach")

            # Also confirm cli_non_result passes repo build/ in scratch_dirs.
            from unittest import mock
            cli_case = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe", "case.json")
            seen_dirs: list[list[str]] = []
            orig_run_mon = harness_run.run_monitored_command
            def spy_mon(*args, **kwargs):
                seen_dirs.append(list(kwargs.get("scratch_dirs") or []))
                return orig_run_mon(*args, **kwargs)
            with mock.patch.object(harness_run, "run_monitored_command", side_effect=spy_mon):
                res_cli = harness_run.run_case(
                    REPO_ROOT, cli_case, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    tmp,
                )
            self.assertIn("subject", res_cli["phase_stats"])
            self.assertIn("aggregate_stats", res_cli)
            self.assertTrue(seen_dirs, "expected monitored command")
            expected_build = os.path.abspath(os.path.join(REPO_ROOT, "build"))
            for sd in seen_dirs:
                self.assertIn(expected_build, [os.path.abspath(p) for p in sd])


def _load_real_approval_state() -> tuple[str, dict, dict, dict]:
    fp_path = os.path.join(REPO_ROOT, "tests", "approved", "FINGERPRINTS.sha256")
    fp_table = harness_run.parse_fingerprints_table(fp_path)
    with open(os.path.join(REPO_ROOT, "tests", "approved", "RECIPE_FINGERPRINTS.json"), "rb") as f:
        recipe_fps = json.loads(f.read().decode("utf-8"))
    with open(os.path.join(REPO_ROOT, "tests", "approved", "namespace_bindings.json"), "rb") as f:
        bindings = json.loads(f.read().decode("utf-8"))
    root, _ = harness_run.sha256_file(fp_path)
    return root, fp_table, recipe_fps, bindings


def _make_scratch_v16_26_case(base_dir: str, stub_code: str, *, expected_open_stdout: str | None = '{"result_version":1') -> tuple[str, dict]:
    src = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe")
    dst = os.path.join(base_dir, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe")
    shutil.copytree(src, dst)
    os.makedirs(os.path.join(base_dir, "scratch"), exist_ok=True)
    case_path = os.path.join(dst, "case.json")
    with open(case_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["gate_a_stub"] = stub_code
    if expected_open_stdout is not None:
        cfg["expected_open_stdout"] = expected_open_stdout
    with open(case_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    fp_table: dict[str, str] = {}
    for fn in ("case.json", "input.jsonl", "manifest.json", "expected.json"):
        rel = f"tests/fixtures/curated/v16-26-stdout-closed-pipe/{fn}"
        digest, _ = harness_run.sha256_file(os.path.join(base_dir, rel))
        fp_table[rel] = digest
    return case_path, fp_table


class TestGA04R2BudgetEnforcement(unittest.TestCase):
    """GA04-R2 regression tests: enforce RSS/scratch budgets & live RSS errors across fingerprint/preflight."""

    def _make_minimal_case_repo(self, root_dir: str, *, harness_rejection: bool = False) -> tuple[str, str, dict, dict, dict]:
        sub = "tests/fixtures/controls/expected-altered" if harness_rejection else "tests/fixtures/curated/golden-v1"
        src = os.path.join(REPO_ROOT, sub)
        dst = os.path.join(root_dir, sub)
        os.makedirs(os.path.join(root_dir, "build"), exist_ok=True)
        os.makedirs(os.path.join(root_dir, "tests", "approved"), exist_ok=True)
        shutil.copytree(src, dst)
        with open(os.path.join(root_dir, "tests", "approved", "RECIPE_FINGERPRINTS.json"), "wb") as f:
            f.write(b'{"recipes":{}}\n')
        shutil.copy2(
            os.path.join(REPO_ROOT, "tests", "approved", "namespace_bindings.json"),
            os.path.join(root_dir, "tests", "approved", "namespace_bindings.json"),
        )
        fp_table: dict[str, str] = {}
        for fn in sorted(os.listdir(dst)):
            rel = f"{sub}/{fn}"
            fp_table[rel], _ = harness_run.sha256_file(os.path.join(root_dir, rel))
        for rel in ("tests/approved/RECIPE_FINGERPRINTS.json", "tests/approved/namespace_bindings.json"):
            fp_table[rel], _ = harness_run.sha256_file(os.path.join(root_dir, rel))
        if not harness_rejection:
            g_src = os.path.join(REPO_ROOT, "tests", "fixtures", "golden")
            g_dst = os.path.join(root_dir, "tests", "fixtures", "golden")
            shutil.copytree(g_src, g_dst)
            for fn in sorted(os.listdir(g_dst)):
                rel = f"tests/fixtures/golden/{fn}"
                fp_table[rel], _ = harness_run.sha256_file(os.path.join(root_dir, rel))
        fp_lines = [f"{fp_table[k]}  {k}\n" for k in sorted(fp_table)]
        fp_path = os.path.join(root_dir, "tests", "approved", "FINGERPRINTS.sha256")
        with open(fp_path, "wb") as f:
            f.write("".join(fp_lines).encode("utf-8"))
        root_digest, _ = harness_run.sha256_file(fp_path)
        with open(os.path.join(root_dir, "tests", "approved", "namespace_bindings.json"), "rb") as f:
            bindings = json.loads(f.read().decode("utf-8"))
        return os.path.join(dst, "case.json"), root_digest, fp_table, {"recipes": {}}, bindings

    def _make_failing_taskinfo_libproc(self) -> object:
        real = harness_run._LIBPROC

        class _FailTaskInfoLibproc:
            def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                if flavor == harness_run._PROC_PIDTASKINFO:
                    return 0
                return real.proc_pidinfo(pid, flavor, arg, buf, sz)

            def proc_listchildpids(self, pid, buf, sz):
                return real.proc_listchildpids(pid, buf, sz)

            def proc_listpids(self, kind, typeinfo, buf, sz):
                return real.proc_listpids(kind, typeinfo, buf, sz)

        return _FailTaskInfoLibproc()

    def test_ga04_r2_t01_successful_fingerprint_exceeds_scratch_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            bloat = os.path.join(scratch, "fp-bloat.bin")
            # Inject bloat inside the real supervised child worker (GA04-R3a migrated fingerprint out-of-process).
            override = (
                "def check_case_fingerprints(repo_root, case_dir, case, fp_table):\n"
                f"    with open({bloat!r}, 'wb') as _f:\n"
                "        _f.write(b'x' * 32768)\n"
            )
            helper = TestGA04R3aCancellableSupervision()
            repo, case_path, root = helper._make_scratch_run_repo(tmp, harness_rejection=False, override_code=override)
            # Threshold accounts for legitimate tracked IPC spec.json baseline (GA04-R4a).
            res, _elapsed = helper._run_driver_in_scratch_repo(repo, case_path, root, scratch, scratch_limit=16_384)
            self.assertEqual(res["outcome"], "rejected:RESOURCE_BUDGET", res)
            self.assertFalse(res["test_passed"], res)
            self.assertIn("fingerprint", res.get("phase_stats") or {}, res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "RESOURCE_BUDGET", res)
            self.assertFalse(os.path.exists(bloat), "fingerprint scratch breach did not clean scratch")

    def test_ga04_r2_t02_expected_fingerprint_rejection_cannot_bypass_scratch_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            bloat = os.path.join(scratch, "fp-rej-bloat.bin")
            override = (
                "def check_case_fingerprints(repo_root, case_dir, case, fp_table):\n"
                f"    with open({bloat!r}, 'wb') as _f:\n"
                "        _f.write(b'y' * 32768)\n"
                "    raise HarnessRejection('FINGERPRINT', 'simulated mismatch')\n"
            )
            helper = TestGA04R3aCancellableSupervision()
            repo, case_path, root = helper._make_scratch_run_repo(tmp, harness_rejection=True, override_code=override)
            # Threshold accounts for legitimate tracked IPC spec.json baseline (GA04-R4a).
            res, _elapsed = helper._run_driver_in_scratch_repo(repo, case_path, root, scratch, scratch_limit=16_384)
            self.assertEqual(res["outcome"], "rejected:RESOURCE_BUDGET", res)
            self.assertFalse(res["test_passed"], res)
            self.assertIn("fingerprint", res.get("phase_stats") or {}, res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "RESOURCE_BUDGET", res)
            self.assertFalse(os.path.exists(bloat), "fingerprint rejection scratch breach did not clean scratch")

    def test_ga04_r2_t03_live_rss_unavailable_during_successful_fingerprint(self) -> None:
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            case_path, root, fp_table, recipe_fps, bindings = self._make_minimal_case_repo(repo, harness_rejection=False)
            with mock.patch.object(harness_run, "_LIBPROC", self._make_failing_taskinfo_libproc()):
                res = harness_run.run_case(
                    repo, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    scratch,
                )
            self.assertEqual(res["outcome"], "rejected:SETUP", res)
            self.assertFalse(res["test_passed"], res)
            self.assertIn("fingerprint", res.get("phase_stats") or {}, res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "SETUP", res)

    def test_ga04_r2_t04_live_rss_unavailable_during_expected_fingerprint_rejection(self) -> None:
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            case_path, root, fp_table, recipe_fps, bindings = self._make_minimal_case_repo(repo, harness_rejection=True)
            with mock.patch.object(harness_run, "_LIBPROC", self._make_failing_taskinfo_libproc()):
                res = harness_run.run_case(
                    repo, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    scratch,
                )
            self.assertEqual(res["outcome"], "rejected:SETUP", res)
            self.assertFalse(res["test_passed"], res)
            self.assertIn("fingerprint", res.get("phase_stats") or {}, res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "SETUP", res)

    def test_ga04_r2_t05_compliant_expected_fingerprint_rejection_passes_with_evidence(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            for ctrl_name, expect_alone in (("pair-replaced", True), ("expected-altered", False)):
                case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "controls", ctrl_name, "case.json")
                res = harness_run.run_case(
                    REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    tmp,
                )
                self.assertEqual(res["outcome"], "rejected:FINGERPRINT", f"{ctrl_name}: {res}")
                self.assertTrue(res["test_passed"], f"{ctrl_name}: {res}")
                fp_st = (res.get("phase_stats") or {}).get("fingerprint")
                self.assertIsNotNone(fp_st, f"{ctrl_name} missing phase_stats.fingerprint: {res}")
                self.assertIsNone(fp_st["breach_stage"], fp_st)
                self.assertGreater(fp_st["peak_tree_rss_bytes"], 0, fp_st)
                self.assertIsInstance(fp_st.get("monitored_scope"), dict, fp_st)
                self.assertEqual(fp_st.get("outcome"), "rejected:FINGERPRINT", fp_st)
                if expect_alone:
                    self.assertEqual(res["evaluator_alone"]["outcome"], "accepted", res)

    def test_ga04_r2_t06_preflight_and_makefile_diagnostics_supervised(self) -> None:
        # 1. Makefile verify-approved must supervise external shasum diagnostics via run.py guard --
        with open(os.path.join(REPO_ROOT, "Makefile"), "r", encoding="utf-8") as f:
            mk = f.read()
        verify_block = mk.split("verify-approved:", 1)[1].split("\ntest-oracle:", 1)[0]
        for line in verify_block.splitlines():
            if "shasum" in line and "echo " not in line:
                self.assertIn("run.py guard --", line, f"unsupervised shasum in Makefile: {line!r}")

        # 2. run_preflight under controlled scratch_limit enforces budget and reports scope/cleanup
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, "repo")
            root = _make_scratch_approval_repo(repo)
            os.makedirs(os.path.join(repo, "build"), exist_ok=True)
            with open(os.path.join(repo, "build", "big.bin"), "wb") as f:
                f.write(b"z" * 4096)
            ns = type("Args", (), {"repo_root": repo})()
            # Passing scratch_limit via env is test-only or via _run_preflight_monitored helper:
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run._run_preflight_monitored(repo, root, scratch_limit=1024)
            self.assertEqual(ctx.exception.stage, "RESOURCE_BUDGET")
            self.assertIsNotNone(getattr(ctx.exception, "phase_stats", None))
            self.assertIsInstance(ctx.exception.phase_stats.get("monitored_scope"), dict)
            # Clean build/ and confirm compliant _run_preflight_monitored succeeds with measurements
            os.unlink(os.path.join(repo, "build", "big.bin"))
            (_fp, _rf, _b), pstats = harness_run._run_preflight_monitored(repo, root)
            self.assertIsNone(pstats["breach_stage"])
            self.assertGreater(pstats["peak_tree_rss_bytes"], 0)
            self.assertIsInstance(pstats.get("monitored_scope"), dict)
            self.assertFalse(pstats.get("cleanup_performed"))
            with __import__("unittest.mock", fromlist=["patch"]).patch.dict(os.environ, {"APPROVED_ROOT": root}):
                self.assertEqual(harness_run.cmd_preflight(ns), 0)


class TestGA05R2SemanticCoverage(unittest.TestCase):
    """GA05-R2 regression tests: semantic requirement-to-assertion bindings & recipe verdicts."""

    def _check_mutated_cov(self, mutator) -> tuple[bool, list[str]]:
        cov_path = os.path.join(REPO_ROOT, "tests", "approved", "COVERAGE.json")
        with open(cov_path, "rb") as f:
            cov = json.loads(f.read().decode("utf-8"))
        mutator(cov["entries"])
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "COVERAGE.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(cov, f)
            return harness_run.check_coverage(REPO_ROOT, "A", p)[:2]

    @staticmethod
    def _by_id(entries: list[dict], eid: str) -> dict:
        return next(e for e in entries if e["id"] == eid)

    def test_ga05_r2_t01_bom_reassigned_to_utf16_rejected(self) -> None:
        ok, errs = self._check_mutated_cov(lambda es: self._by_id(es, "V03-01").__setitem__("target", "v03-json#utf16"))
        self.assertFalse(ok, "semantic validator accepted V03-01 BOM mapped to v03-json#utf16")
        self.assertTrue(any("V03-01" in e for e in errs), errs)

    def test_ga05_r2_t02_v16_03_recipe_bad_verdict_rejected(self) -> None:
        ok, errs = self._check_mutated_cov(
            lambda es: self._by_id(es, "V16-03").__setitem__(
                "expected_verdict", {"exit": 99, "status": "wrong", "run_error_reason": None}
            )
        )
        self.assertFalse(ok, "semantic validator accepted V16-03 with exit 99 and status 'wrong'")
        self.assertTrue(any("V16-03" in e for e in errs), errs)

    def test_ga05_r2_t03_property_order_reassigned_to_attempts_out_of_order_rejected(self) -> None:
        ok, errs = self._check_mutated_cov(
            lambda es: self._by_id(es, "V18-14/property-order-whitespace").__setitem__(
                "target", "v18-14-attempts-out-of-order"
            )
        )
        self.assertFalse(ok, "semantic validator accepted property-order variant mapped to attempts-out-of-order")
        self.assertTrue(any("V18-14/property-order-whitespace" in e for e in errs), errs)

    def test_ga05_r2_t04_existing_negative_coverage_checks_retained(self) -> None:
        checks = [
            (lambda es: self._by_id(es, "V16-03").__setitem__("target", "recipe:does-not-exist"), "V16-03"),
            (lambda es: self._by_id(es, "V01-14/verify").__setitem__("target", "entry:missing-root:bogus"), "V01-14/verify"),
            (lambda es: self._by_id(es, "V15/M01").__setitem__("target", "mutant:M99"), "V15/M01"),
            (lambda es: es[:] if False else es.remove(self._by_id(es, "V18-10/gap")), "V18-10/gap"),
            (lambda es: self._by_id(es, "V03-01")["expected_verdict"].__setitem__("reason", "FIELD_SHAPE"), "V03-01"),
            (lambda es: self._by_id(es, "V01-08/golden-v1")["expected_verdict"].__setitem__("status", "incomplete"), "V01-08/golden-v1"),
            (lambda es: self._by_id(es, "V01-09")["expected_verdict"].__setitem__("rejection", "SETUP"), "V01-09"),
        ]
        for mutator, needle in checks:
            ok, errs = self._check_mutated_cov(mutator)
            self.assertFalse(ok, f"expected rejection mentioning {needle}")
            self.assertTrue(any(needle in e for e in errs), errs)

    def test_ga05_r2_t05_approved_coverage_and_bindings_pass(self) -> None:
        bindings_path = os.path.join(REPO_ROOT, "tests", "approved", "COVERAGE_BINDINGS.json")
        self.assertTrue(os.path.isfile(bindings_path), "missing tests/approved/COVERAGE_BINDINGS.json")
        ok, errs, counts = harness_run.check_coverage(REPO_ROOT, "A")
        self.assertTrue(ok, errs)
        self.assertEqual(counts["total"], 402)
        self.assertEqual(counts["deferred"], 72)
        with open(bindings_path, "rb") as f:
            bdoc = json.loads(f.read().decode("utf-8"))
        self.assertEqual(len(bdoc["bindings"]), 402)
        e0403 = next(b for b in bdoc["bindings"] if b["id"] == "E04-03")
        self.assertTrue(e0403["definition_only"])
        self.assertTrue(e0403["deferred"])


class TestGA06R2ClosedPipeEvidence(unittest.TestCase):
    """GA06-R2 regression tests: paired open/closed pinned-stub execution & invocation-correlated EPIPE evidence."""

    def test_ga06_r2_t01_closed_pipe_no_write_exit_4_rejected(self) -> None:
        _root, _fp, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            case_path, fp_table = _make_scratch_v16_26_case(tmp, "import os; os._exit(4)")
            res = harness_run.run_case(
                tmp, case_path, "0" * 64, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                os.path.join(tmp, "scratch"),
            )
            self.assertEqual(res["outcome"], "rejected:PROCESS", res)
            self.assertFalse(res["test_passed"], res)

    def test_ga06_r2_t02_open_ok_closed_exit_4_without_evidence_rejected(self) -> None:
        _root, _fp, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        stub_no_evidence = (
            "import errno, os, sys\n"
            "try:\n"
            "    sys.stdout.write('{\"result_version\":1')\n"
            "    sys.stdout.flush()\n"
            "except BrokenPipeError:\n"
            "    os._exit(4)\n"
            "except OSError as exc:\n"
            "    if exc.errno == errno.EPIPE:\n"
            "        os._exit(4)\n"
            "    os._exit(3)\n"
            "os._exit(0)\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            case_path, fp_table = _make_scratch_v16_26_case(tmp, stub_no_evidence)
            res = harness_run.run_case(
                tmp, case_path, "0" * 64, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                os.path.join(tmp, "scratch"),
            )
            self.assertEqual(res["outcome"], "rejected:PROCESS", res)
            self.assertFalse(res["test_passed"], res)

    def test_ga06_r2_t03_conforming_pinned_stub_passes_paired_checks(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe", "case.json")
            res = harness_run.run_case(
                REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                tmp,
            )
            self.assertEqual(res["outcome"], "accepted", res)
            self.assertTrue(res["test_passed"], res)
            self.assertTrue(res["stats"].get("open_stub_control_passed"), res["stats"])
            self.assertTrue(res["stats"].get("epipe_evidence_verified"), res["stats"])
            self.assertFalse(res["stats"].get("partial_stdout_accepted"), res["stats"])

    def test_ga06_r2_t04_normative_real_oracle_control_remains_passing(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "v16-26-stdout-closed-pipe", "case.json")
            res = harness_run.run_case(
                REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                tmp,
            )
            self.assertIsNotNone(res.get("control"), res)
            self.assertEqual(res["control"]["outcome"], "accepted", res["control"])

    def test_ga06_r2_t05_midway_pipe_controls_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_nw, det_nw, _ = harness_run._run_cli_non_result_check(
                _make_stub_py("import os; os._exit(4)"),
                "failed_stdout", [], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="midway_pipe", midway_read_bytes=1024,
            )
            self.assertEqual(out_nw, "rejected:PROCESS", det_nw)
            with open(os.path.join(REPO_ROOT, "tests/fixtures/curated/v16-27-stdout-closes-midway/case.json")) as f:
                v27_stub = json.load(f)["gate_a_stub"]
            out_mw, det_mw, st_mw = harness_run._run_cli_non_result_check(
                _make_stub_py(v27_stub),
                "failed_stdout", [], [], tmp, [tmp],
                harness_run.MEMORY_LIMIT_BYTES, harness_run.SCRATCH_LIMIT_BYTES,
                pipe_mode="midway_pipe", midway_read_bytes=1024,
            )
            self.assertEqual(out_mw, "accepted", det_mw)
            self.assertEqual(st_mw["midway_bytes_read"], 1024)
            self.assertTrue(st_mw.get("midway_prefix_rejected_syntax"))
            self.assertFalse(st_mw.get("partial_stdout_accepted"))

    def test_ga06_r2_t06_stale_or_wrong_nonce_evidence_rejected(self) -> None:
        _root, _fp, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        stub_stale_nonce = (
            "import errno, json, os, sys\n"
            "try:\n"
            "    sys.stdout.write('{\"result_version\":1')\n"
            "    sys.stdout.flush()\n"
            "except (BrokenPipeError, OSError) as exc:\n"
            "    if isinstance(exc, BrokenPipeError) or exc.errno == errno.EPIPE:\n"
            "        ev = os.environ.get('NP_TEST_WRITE_EVIDENCE')\n"
            "        if ev:\n"
            "            with open(ev, 'w', encoding='utf-8') as f:\n"
            "                json.dump({'event':'stdout_write_error','error':'EPIPE','errno':32,'nonce':'stale-0000'}, f)\n"
            "        os._exit(4)\n"
            "    os._exit(3)\n"
            "os._exit(0)\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            case_path, fp_table = _make_scratch_v16_26_case(tmp, stub_stale_nonce)
            res = harness_run.run_case(
                tmp, case_path, "0" * 64, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                os.path.join(tmp, "scratch"),
            )
            self.assertEqual(res["outcome"], "rejected:PROCESS", res)
            self.assertFalse(res["test_passed"], res)


class TestGA04R3aCancellableSupervision(unittest.TestCase):
    """GA04-R3a regression tests: cancellable child-process supervision for fingerprint and preflight."""

    def _make_scratch_run_repo(self, base: str, *, harness_rejection: bool, override_code: str | None = None) -> tuple[str, str, str]:
        repo = os.path.join(base, "repo")
        os.makedirs(os.path.join(repo, "build"), exist_ok=True)
        os.makedirs(os.path.join(repo, "tests", "approved"), exist_ok=True)
        shutil.copytree(os.path.join(REPO_ROOT, "tests", "harness"), os.path.join(repo, "tests", "harness"))
        sub = "tests/fixtures/controls/expected-altered" if harness_rejection else "tests/fixtures/curated/golden-v1"
        shutil.copytree(os.path.join(REPO_ROOT, sub), os.path.join(repo, sub))
        with open(os.path.join(repo, "tests", "approved", "RECIPE_FINGERPRINTS.json"), "wb") as f:
            f.write(b'{"recipes":{}}\n')
        shutil.copy2(
            os.path.join(REPO_ROOT, "tests", "approved", "namespace_bindings.json"),
            os.path.join(repo, "tests", "approved", "namespace_bindings.json"),
        )
        fp_table: dict[str, str] = {}
        for fn in sorted(os.listdir(os.path.join(repo, sub))):
            rel = f"{sub}/{fn}"
            fp_table[rel], _ = harness_run.sha256_file(os.path.join(repo, rel))
        for rel in ("tests/approved/RECIPE_FINGERPRINTS.json", "tests/approved/namespace_bindings.json"):
            fp_table[rel], _ = harness_run.sha256_file(os.path.join(repo, rel))
        if not harness_rejection:
            g_dst = os.path.join(repo, "tests", "fixtures", "golden")
            shutil.copytree(os.path.join(REPO_ROOT, "tests", "fixtures", "golden"), g_dst)
            for fn in sorted(os.listdir(g_dst)):
                rel = f"tests/fixtures/golden/{fn}"
                fp_table[rel], _ = harness_run.sha256_file(os.path.join(repo, rel))
        fp_path = os.path.join(repo, "tests", "approved", "FINGERPRINTS.sha256")
        with open(fp_path, "wb") as f:
            f.write("".join(f"{fp_table[k]}  {k}\n" for k in sorted(fp_table)).encode("utf-8"))
        root_digest, _ = harness_run.sha256_file(fp_path)
        if override_code is not None:
            with open(os.path.join(repo, "tests", "harness", "run.py"), "a", encoding="utf-8") as f:
                f.write("\n" + override_code + "\n")
        return repo, os.path.join(repo, sub, "case.json"), root_digest

    def _run_driver_in_scratch_repo(self, repo: str, case_path: str, root: str, scratch: str, scratch_limit: int) -> tuple[dict, float]:
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        driver = (
            "import json, os, sys\n"
            f"sys.path.insert(0, {os.path.join(repo, 'tests', 'harness')!r})\n"
            "import run as hr\n"
            f"fp_t = hr.parse_fingerprints_table({os.path.join(repo, 'tests', 'approved', 'FINGERPRINTS.sha256')!r})\n"
            f"ns_b = json.load(open({os.path.join(repo, 'tests', 'approved', 'namespace_bindings.json')!r}))\n"
            f"res = hr.run_case({repo!r}, {case_path!r}, {root!r}, fp_t, {{'recipes': {{}}}}, ns_b, "
            f"[{PY!r}, '-I', '-B', {oracle_py!r}], [{PY!r}, '-I', '-B', {refgen_py!r}], {scratch!r}, scratch_limit={scratch_limit})\n"
            "print(json.dumps(res))\n"
        )
        t0 = time.monotonic()
        proc = subprocess.run([PY, "-I", "-B", "-c", driver], capture_output=True, text=True, timeout=15.0, check=False)
        elapsed = time.monotonic() - t0
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return json.loads(proc.stdout.strip().splitlines()[-1]), elapsed

    def test_ga04_r3a_t01_initial_over_budget_prevents_entry(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            bloat = os.path.join(scratch, "preexisting-bloat.bin")
            with open(bloat, "wb") as f:
                f.write(b"x" * 4096)
            entered = os.path.join(tmp, "entered.flag")
            err_p = os.path.join(tmp, "stderr.txt")
            out_p = os.path.join(tmp, "stdout.txt")
            popen_calls: list[list[str]] = []
            real_popen = harness_run.subprocess.Popen

            def spy_popen(args, *a, **kw):
                popen_calls.append(list(args))
                return real_popen(args, *a, **kw)

            with mock.patch.object(harness_run.subprocess, "Popen", side_effect=spy_popen):
                st = harness_run.run_monitored_command(
                    _make_stub_py(f"open({entered!r}, 'w').write('entered')"),
                    stdout_path=out_p,
                    stderr_path=err_p,
                    scratch_dirs=[scratch],
                    cleanup_on_breach=[bloat],
                    scratch_limit=1024,
                )
            self.assertEqual(st["breach_stage"], "RESOURCE_BUDGET", st)
            self.assertEqual(popen_calls, [], "subprocess.Popen was invoked despite initial over-budget condition")
            self.assertFalse(os.path.exists(entered), "monitored command was entered despite initial over-budget condition")
            self.assertFalse(os.path.exists(bloat), "initial breach did not clean scratch")

    def test_ga04_r3a_t02_breach_terminates_long_running_fingerprint_promptly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            started = os.path.join(tmp, "started.flag")
            completed = os.path.join(tmp, "completed.flag")
            bloat = os.path.join(scratch, "fp-live-bloat.bin")
            override = (
                "def check_case_fingerprints(repo_root, case_dir, case, fp_table):\n"
                f"    open({started!r}, 'w').write('started')\n"
                f"    open({bloat!r}, 'wb').write(b'x' * 32768)\n"
                "    import time as _t\n"
                "    _t.sleep(4.0)\n"
                f"    open({completed!r}, 'w').write('done')\n"
            )
            repo, case_path, root = self._make_scratch_run_repo(tmp, harness_rejection=False, override_code=override)
            # Threshold accounts for legitimate tracked IPC spec.json baseline (GA04-R4a).
            res, elapsed = self._run_driver_in_scratch_repo(repo, case_path, root, scratch, scratch_limit=16_384)
            self.assertTrue(os.path.exists(started), "fingerprint worker never started")
            self.assertFalse(os.path.exists(completed), f"monitor waited for natural completion (elapsed={elapsed:.2f}s)")
            self.assertLess(elapsed, 2.5, f"breach termination was not prompt: {elapsed:.2f}s")
            self.assertEqual(res["outcome"], "rejected:RESOURCE_BUDGET", res)
            self.assertFalse(res["test_passed"], res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "RESOURCE_BUDGET", res)
            self.assertFalse(os.path.exists(bloat), "breach scratch artifact was not cleaned")

    def test_ga04_r3a_t03_breach_on_expected_fingerprint_rejection_terminates_promptly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            started = os.path.join(tmp, "started.flag")
            completed = os.path.join(tmp, "completed.flag")
            bloat = os.path.join(scratch, "fp-rej-live-bloat.bin")
            override = (
                "def check_case_fingerprints(repo_root, case_dir, case, fp_table):\n"
                f"    open({started!r}, 'w').write('started')\n"
                f"    open({bloat!r}, 'wb').write(b'y' * 32768)\n"
                "    import time as _t\n"
                "    _t.sleep(4.0)\n"
                f"    open({completed!r}, 'w').write('done')\n"
                "    raise HarnessRejection('FINGERPRINT', 'simulated')\n"
            )
            repo, case_path, root = self._make_scratch_run_repo(tmp, harness_rejection=True, override_code=override)
            # Threshold accounts for legitimate tracked IPC spec.json baseline (GA04-R4a).
            res, elapsed = self._run_driver_in_scratch_repo(repo, case_path, root, scratch, scratch_limit=16_384)
            self.assertTrue(os.path.exists(started), "fingerprint rejection worker never started")
            self.assertFalse(os.path.exists(completed), f"monitor waited for natural completion (elapsed={elapsed:.2f}s)")
            self.assertLess(elapsed, 2.5, f"breach termination was not prompt: {elapsed:.2f}s")
            self.assertEqual(res["outcome"], "rejected:RESOURCE_BUDGET", res)
            self.assertFalse(res["test_passed"], res)
            self.assertEqual(res["phase_stats"]["fingerprint"]["breach_stage"], "RESOURCE_BUDGET", res)
            self.assertFalse(os.path.exists(bloat), "breach scratch artifact was not cleaned")

    def test_ga04_r3a_t04_compliant_expected_fingerprint_rejection_uses_supervised_child(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            for ctrl_name, expect_alone in (("pair-replaced", True), ("expected-altered", False)):
                case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "controls", ctrl_name, "case.json")
                res = harness_run.run_case(
                    REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    tmp,
                )
                self.assertEqual(res["outcome"], "rejected:FINGERPRINT", f"{ctrl_name}: {res}")
                self.assertTrue(res["test_passed"], f"{ctrl_name}: {res}")
                fp_st = (res.get("phase_stats") or {}).get("fingerprint")
                self.assertIsNotNone(fp_st, f"{ctrl_name} missing phase_stats.fingerprint")
                self.assertEqual(fp_st["monitored_scope"]["mechanism"], "run_monitored_command", fp_st)
                self.assertIsNone(fp_st["breach_stage"], fp_st)
                self.assertGreater(fp_st["peak_tree_rss_bytes"], 0, fp_st)
                if expect_alone:
                    self.assertEqual(res["evaluator_alone"]["outcome"], "accepted", res)
        # Mutant preflight must also use _run_preflight_monitored (not _measure_in_process_phase).
        with open(os.path.join(REPO_ROOT, "tests", "harness", "mutants.py"), "r", encoding="utf-8") as f:
            m_src = f.read()
        self.assertIn("_run_preflight_monitored", m_src, "mutants.py preflight must reuse supervised child monitor")
        self.assertNotIn("_measure_in_process_phase", m_src, "mutants.py must not use in-process callback monitor")

    def test_ga04_r3a_t05_caller_survival_and_owned_descendant_cleanup(self) -> None:
        res = TestGA01CallerSurvival()._run_isolated_breach("scratch")
        self.assertEqual(res["breach_stage"], "RESOURCE_BUDGET", res)
        self.assertTrue(res["sib_alive"], res)
        self.assertFalse(res["gc_alive"], res)
        self.assertFalse(res["scratch_exists"], res)


class TestGA04R3bLiveOwnedAccounting(unittest.TestCase):
    """GA04-R3b regression tests: live owned process metadata/RSS failures never silently omit or zero."""

    def test_ga04_r3b_t01_live_owned_child_metadata_failure_raises_not_omits(self) -> None:
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        child = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            # Control: live child is discovered and contributes positive RSS.
            time.sleep(0.05)
            found = harness_run.collect_owned_descendants(child.pid, child.pid)
            self.assertIn(child.pid, found, f"live child missing from control discovery: {found}")
            rss_ok = harness_run.measure_rss_scope({child.pid}, include_self_rss=False)
            self.assertGreater(rss_ok, 0)

            real = harness_run._LIBPROC

            class _FailBsdInfoLibproc:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    if pid == child.pid and flavor == harness_run._PROC_PIDTBSDINFO:
                        ctypes.set_errno(errno.EPERM)
                        return 0
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    return real.proc_listpids(kind, typeinfo, buf, sz)

            import ctypes, errno

            with mock.patch.object(harness_run, "_LIBPROC", _FailBsdInfoLibproc()):
                with self.assertRaises(harness_run.MeasurementError):
                    harness_run.collect_owned_descendants(child.pid, child.pid)
        finally:
            child.terminate()
            child.wait(timeout=5.0)

    def test_ga04_r3b_t02_genuinely_exited_child_removed_cleanly(self) -> None:
        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        child = subprocess.Popen([PY, "-I", "-B", "-c", "pass"], start_new_session=True)
        try:
            time.sleep(0.2)
            # Both unreaped zombie and reaped child must be excluded without MeasurementError.
            self.assertIsNone(harness_run.pid_rss_bytes(child.pid))
            self.assertIsNone(harness_run.pid_bsdinfo(child.pid))
            self.assertEqual(harness_run.measure_rss_scope({child.pid}, include_self_rss=False), 0)
            child.wait(timeout=5.0)
            self.assertIsNone(harness_run.pid_rss_bytes(child.pid))
            self.assertEqual(harness_run.collect_owned_descendants(child.pid, child.pid), {})
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=5.0)

    def test_ga04_r3b_t03_live_task_rss_failure_raises_no_zero_substitution(self) -> None:
        import ctypes, errno
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        child = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            time.sleep(0.05)
            real = harness_run._LIBPROC

            class _FailTaskInfoChildLibproc:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    if pid == child.pid and flavor == harness_run._PROC_PIDTASKINFO:
                        ctypes.set_errno(errno.EPERM)
                        return 0
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    return real.proc_listpids(kind, typeinfo, buf, sz)

            with mock.patch.object(harness_run, "_LIBPROC", _FailTaskInfoChildLibproc()):
                with self.assertRaises(harness_run.MeasurementError):
                    harness_run.pid_rss_bytes(child.pid)
                with self.assertRaises(harness_run.MeasurementError):
                    harness_run.measure_rss_scope({child.pid}, include_self_rss=False)
        finally:
            child.terminate()
            child.wait(timeout=5.0)

    def test_ga04_r3b_t04_metadata_failure_never_signals_unverified_pid(self) -> None:
        import ctypes, errno
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        unrelated = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            time.sleep(0.05)
            killed_pids: list[int] = []
            real = harness_run._LIBPROC

            class _FailUnverifiedBsdInfo:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    if pid == unrelated.pid and flavor == harness_run._PROC_PIDTBSDINFO:
                        ctypes.set_errno(errno.EPERM)
                        return 0
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    return real.proc_listpids(kind, typeinfo, buf, sz)

            def spy_kill(pid, sig):
                killed_pids.append(pid)

            with mock.patch.object(harness_run, "_LIBPROC", _FailUnverifiedBsdInfo()), mock.patch.object(
                harness_run.os, "kill", side_effect=spy_kill
            ):
                harness_run._kill_owned_tree(0, {unrelated.pid: (12345, 0)})
            self.assertNotIn(unrelated.pid, killed_pids, "sent individual signal to unverified PID")
            self.assertIsNone(unrelated.poll(), "unrelated process was terminated")

            # Also verify run_monitored_command treats live child metadata failure as SETUP breach & cleans scratch.
            with tempfile.TemporaryDirectory() as tmp:
                scratch_file = os.path.join(tmp, "cleanup-target.bin")
                with open(scratch_file, "wb") as f:
                    f.write(b"x" * 64)
                out_p = os.path.join(tmp, "out")
                err_p = os.path.join(tmp, "err")

                class _FailAnyNonSelfBsdInfo:
                    def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                        if pid != os.getpid() and pid != os.getppid() and flavor == harness_run._PROC_PIDTBSDINFO:
                            ctypes.set_errno(errno.EPERM)
                            return 0
                        return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                    def proc_listchildpids(self, pid, buf, sz):
                        return real.proc_listchildpids(pid, buf, sz)

                    def proc_listpids(self, kind, typeinfo, buf, sz):
                        return real.proc_listpids(kind, typeinfo, buf, sz)

                with mock.patch.object(harness_run, "_LIBPROC", _FailAnyNonSelfBsdInfo()):
                    st = harness_run.run_monitored_command(
                        _make_stub_py("import time; time.sleep(2.0)"),
                        stdout_path=out_p, stderr_path=err_p, scratch_dirs=[tmp],
                        cleanup_on_breach=[scratch_file], timeout_s=5.0,
                    )
                self.assertEqual(st["breach_stage"], "SETUP", st)
                self.assertFalse(os.path.exists(scratch_file), "scratch was not cleaned after metadata failure")
        finally:
            unrelated.terminate()
            unrelated.wait(timeout=5.0)


class TestGA04R3cMakeFailureClassification(unittest.TestCase):
    """GA04-R3c regression tests: Makefile verify-approved preserves actual failure classification."""

    def _make_scratch_make_repo(self, base: str, stub_run_py: str | None = None) -> tuple[str, str]:
        repo = os.path.join(base, "repo")
        os.makedirs(os.path.join(repo, "tests", "harness"), exist_ok=True)
        shutil.copy2(os.path.join(REPO_ROOT, "Makefile"), os.path.join(repo, "Makefile"))
        if stub_run_py is None:
            shutil.copy2(os.path.join(REPO_ROOT, "tests", "harness", "run.py"), os.path.join(repo, "tests", "harness", "run.py"))
            shutil.copy2(os.path.join(REPO_ROOT, "tests", "harness", "compare.py"), os.path.join(repo, "tests", "harness", "compare.py"))
        else:
            with open(os.path.join(repo, "tests", "harness", "run.py"), "w", encoding="utf-8") as f:
                f.write(stub_run_py)
        root = _make_scratch_approval_repo(repo)
        return repo, root

    def test_ga04_r3c_t01_genuine_fingerprint_rejection_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, root = self._make_scratch_make_repo(tmp)
            # Tamper a pinned file without changing FINGERPRINTS.sha256 -> APPROVED_ROOT matches, shasum -c fails.
            with open(os.path.join(repo, "tests/fixtures/curated/c1/expected.json"), "wb") as f:
                f.write(b'{"result_version":999}\n')
            proc = subprocess.run(
                ["make", "-C", repo, "verify-approved"],
                env={**os.environ, "APPROVED_ROOT": root},
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            combined = proc.stdout + proc.stderr
            self.assertIn("rejected:FINGERPRINT", combined)
            self.assertNotIn("rejected:RESOURCE_BUDGET", combined)
            self.assertNotIn("rejected:SETUP", combined)

    def test_ga04_r3c_t02_guarded_resource_budget_not_mislabeled_fingerprint(self) -> None:
        stub = (
            "import subprocess, sys\n"
            "args = sys.argv[1:]\n"
            "if args and args[0] == 'guard':\n"
            "    idx = args.index('--') + 1\n"
            "    cmd = args[idx:]\n"
            "    if '-c' in cmd:\n"
            "        sys.stderr.write('rejected:RESOURCE_BUDGET scratch 9999 > limit 1024\\n')\n"
            "        raise SystemExit(4)\n"
            "    raise SystemExit(subprocess.run(cmd).returncode)\n"
            "print('preflight:ok files=3')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo, root = self._make_scratch_make_repo(tmp, stub_run_py=stub)
            proc = subprocess.run(
                ["make", "-C", repo, "verify-approved"],
                env={**os.environ, "APPROVED_ROOT": root},
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            combined = proc.stdout + proc.stderr
            self.assertIn("rejected:RESOURCE_BUDGET", combined)
            self.assertNotIn("rejected:FINGERPRINT", combined, f"mislabeled RESOURCE_BUDGET as FINGERPRINT: {combined}")

    def test_ga04_r3c_t03_guarded_setup_failure_not_mislabeled_fingerprint(self) -> None:
        stub = (
            "import subprocess, sys\n"
            "args = sys.argv[1:]\n"
            "if args and args[0] == 'guard':\n"
            "    idx = args.index('--') + 1\n"
            "    cmd = args[idx:]\n"
            "    if '-c' in cmd:\n"
            "        sys.stderr.write('rejected:SETUP required libproc RSS measurement unavailable\\n')\n"
            "        raise SystemExit(4)\n"
            "    raise SystemExit(subprocess.run(cmd).returncode)\n"
            "print('preflight:ok files=3')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo, root = self._make_scratch_make_repo(tmp, stub_run_py=stub)
            proc = subprocess.run(
                ["make", "-C", repo, "verify-approved"],
                env={**os.environ, "APPROVED_ROOT": root},
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            combined = proc.stdout + proc.stderr
            self.assertIn("rejected:SETUP", combined)
            self.assertNotIn("rejected:FINGERPRINT", combined, f"mislabeled SETUP as FINGERPRINT: {combined}")


class TestGA04R4aIpcScratchAccounting(unittest.TestCase):
    """GA04-R4a regression tests: fingerprint IPC files live inside tracked scratch roots and obey budgets."""

    def _golden_v1_spec(self) -> tuple[dict, dict]:
        _root, fp_table, _rfp, _bindings = _load_real_approval_state()
        case_dir = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "golden-v1")
        with open(os.path.join(case_dir, "case.json"), "rb") as f:
            case = json.loads(f.read().decode("utf-8"))
        return {"op": "check_case", "repo_root": REPO_ROOT, "case_dir": case_dir, "case": case, "fp_table": fp_table}, case

    def test_ga04_r4a_t01_real_golden_v1_ipc_over_budget_rejected(self) -> None:
        spec, _case = self._golden_v1_spec()
        self.assertGreater(len(json.dumps(spec).encode("utf-8")), 32_768)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run._run_fingerprint_phase_monitored(
                    spec, [scratch], scratch_root=scratch, scratch_limit=32_768
                )
            self.assertEqual(ctx.exception.stage, "RESOURCE_BUDGET")
            self.assertIsNotNone(ctx.exception.phase_stats)
            self.assertGreater(ctx.exception.phase_stats["peak_scratch_bytes"], 32_768)
            self.assertEqual(os.listdir(scratch), [], "IPC directory leaked after budget breach")

    def test_ga04_r4a_t02_ipc_files_measured_in_peak_scratch(self) -> None:
        spec, _case = self._golden_v1_spec()
        spec_size = len(json.dumps(spec).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            _res, stats = harness_run._run_fingerprint_phase_monitored(
                spec, [scratch], scratch_root=scratch, scratch_limit=2 * 1024 * 1024
            )
            self.assertIsNone(stats["breach_stage"], stats)
            self.assertGreaterEqual(stats["peak_scratch_bytes"], spec_size, stats)
            self.assertEqual(os.listdir(scratch), [], "IPC directory leaked after success")

    def test_ga04_r4a_t03_initial_scratch_includes_ipc_baseline_before_spawn(self) -> None:
        from unittest import mock

        spec, _case = self._golden_v1_spec()
        spec_size = len(json.dumps(spec).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            pre = os.path.join(scratch, "pre.bin")
            with open(pre, "wb") as f:
                f.write(b"a" * 2000)
            popen_calls: list[list[str]] = []
            real_popen = harness_run.subprocess.Popen
            limit = spec_size + 500  # pre(2000) + spec > limit, though pre(2000) alone < limit
            with mock.patch.object(
                harness_run.subprocess, "Popen", side_effect=lambda a, *ar, **kw: (popen_calls.append(list(a)), real_popen(a, *ar, **kw))[1]
            ):
                with self.assertRaises(harness_run.HarnessRejection) as ctx:
                    harness_run._run_fingerprint_phase_monitored(
                        spec, [scratch], scratch_root=scratch, scratch_limit=limit
                    )
            self.assertEqual(ctx.exception.stage, "RESOURCE_BUDGET")
            self.assertEqual(popen_calls, [], "subprocess spawned despite pre-existing + IPC exceeding limit")
            self.assertFalse(any(n.startswith("np-fp-ipc-") for n in os.listdir(scratch)))

    def test_ga04_r4a_t04_ipc_serialization_failure_cleans_and_reports_setup(self) -> None:
        from unittest import mock

        spec, _case = self._golden_v1_spec()
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            with mock.patch.object(harness_run.json, "dump", side_effect=ValueError("injected ipc dump failure")):
                with self.assertRaises(harness_run.HarnessRejection) as ctx:
                    harness_run._run_fingerprint_phase_monitored(
                        spec, [scratch], scratch_root=scratch, scratch_limit=2 * 1024 * 1024
                    )
            self.assertEqual(ctx.exception.stage, "SETUP")
            self.assertEqual(os.listdir(scratch), [], "IPC temp dir leaked after serialization failure")

    def test_ga04_r4a_t05_success_and_expected_rejection_cleanup_and_evidence(self) -> None:
        root, fp_table, _rfp, bindings = _load_real_approval_state()
        spec_ok, _ = self._golden_v1_spec()
        ctrl_dir = os.path.join(REPO_ROOT, "tests", "fixtures", "controls", "expected-altered")
        with open(os.path.join(ctrl_dir, "case.json"), "rb") as f:
            ctrl_case = json.loads(f.read().decode("utf-8"))
        spec_rej = {
            "op": "harness_rejection_check",
            "repo_root": REPO_ROOT,
            "case_dir": ctrl_dir,
            "case": ctrl_case,
            "fp_table": fp_table,
            "bindings": bindings,
            "approved_root": root,
            "re_preflight": False,
        }
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            _r, st_ok = harness_run._run_fingerprint_phase_monitored(
                spec_ok, [scratch], scratch_root=scratch, scratch_limit=2 * 1024 * 1024
            )
            self.assertEqual(st_ok["outcome"], "accepted")
            self.assertGreater(st_ok["peak_scratch_bytes"], 0)
            self.assertEqual(os.listdir(scratch), [])

            with self.assertRaises(harness_run.HarnessRejection) as ctx:
                harness_run._run_fingerprint_phase_monitored(
                    spec_rej, [scratch], scratch_root=scratch, scratch_limit=2 * 1024 * 1024
                )
            self.assertEqual(ctx.exception.stage, "FINGERPRINT")
            self.assertIsNotNone(ctx.exception.phase_stats)
            self.assertGreater(ctx.exception.phase_stats["peak_scratch_bytes"], 0)
            self.assertEqual(os.listdir(scratch), [])


class TestGA04R4bNamespaceSupervision(unittest.TestCase):
    """GA04-R4b regression tests: ordinary namespace validation executes under supervised worker."""

    def test_ga04_r4b_t01_ordinary_golden_v1_namespace_runs_supervised(self) -> None:
        from unittest import mock

        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", "golden-v1", "case.json")
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(
                harness_run, "check_namespace_binding", side_effect=AssertionError("caller-side namespace validation executed")
            ):
                res = harness_run.run_case(
                    REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    tmp,
                )
            self.assertEqual(res["outcome"], "accepted", res)
            self.assertTrue(res["test_passed"], res)
            ns_st = (res.get("phase_stats") or {}).get("namespace")
            self.assertIsNotNone(ns_st, f"missing phase_stats.namespace: {res.get('phase_stats')}")
            self.assertEqual(ns_st["monitored_scope"]["mechanism"], "run_monitored_command", ns_st)

    def test_ga04_r4b_t02_resource_breach_during_ordinary_namespace_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = os.path.join(tmp, "scratch")
            os.makedirs(scratch)
            bloat = os.path.join(scratch, "ns-bloat.bin")
            completed = os.path.join(tmp, "ns-completed.flag")
            override = (
                "def check_namespace_binding(manifest_path, case, bindings):\n"
                f"    with open({bloat!r}, 'wb') as _f:\n"
                "        _f.write(b'n' * 131072)\n"
                "    import time as _t\n"
                "    _t.sleep(4.0)\n"
                f"    open({completed!r}, 'w').write('done')\n"
            )
            helper = TestGA04R3aCancellableSupervision()
            repo, case_path, root = helper._make_scratch_run_repo(tmp, harness_rejection=False, override_code=override)
            res, elapsed = helper._run_driver_in_scratch_repo(repo, case_path, root, scratch, scratch_limit=65_536)
            self.assertEqual(res["outcome"], "rejected:RESOURCE_BUDGET", res)
            self.assertFalse(res["test_passed"], res)
            self.assertFalse(os.path.exists(completed), f"namespace validation was not cancelled (elapsed={elapsed:.2f}s)")
            self.assertLess(elapsed, 2.5)
            self.assertIn("namespace", res.get("phase_stats") or {}, res)
            self.assertEqual(res["phase_stats"]["namespace"]["breach_stage"], "RESOURCE_BUDGET", res)
            self.assertFalse(os.path.exists(bloat), "namespace breach scratch artifact not cleaned")

    def test_ga04_r4b_t03_binding_altered_preserves_namespace_binding_rejection(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "controls", "binding-altered", "case.json")
        with tempfile.TemporaryDirectory() as tmp:
            res = harness_run.run_case(
                REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                tmp,
            )
            self.assertEqual(res["outcome"], "rejected:NAMESPACE_BINDING", res)
            self.assertTrue(res["test_passed"], res)
            self.assertEqual(res["evaluator_alone"]["outcome"], "accepted", res)

    def test_ga04_r4b_t04_normal_goldens_accepted_with_supervised_namespace(self) -> None:
        root, fp_table, recipe_fps, bindings = _load_real_approval_state()
        oracle_py = os.path.join(REPO_ROOT, "tests", "reference", "oracle.py")
        refgen_py = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
        with tempfile.TemporaryDirectory() as tmp:
            for cname in ("golden-v1", "golden-v2"):
                case_path = os.path.join(REPO_ROOT, "tests", "fixtures", "curated", cname, "case.json")
                res = harness_run.run_case(
                    REPO_ROOT, case_path, root, fp_table, recipe_fps, bindings,
                    [PY, "-I", "-B", oracle_py], [PY, "-I", "-B", refgen_py],
                    tmp,
                )
                self.assertEqual(res["outcome"], "accepted", f"{cname}: {res}")
                self.assertTrue(res["test_passed"], f"{cname}: {res}")
                self.assertEqual(res["phase_stats"]["namespace"]["monitored_scope"]["mechanism"], "run_monitored_command")


class TestGA04R4cDiscoveryErrorHandling(unittest.TestCase):
    """GA04-R4c regression tests: Darwin 0 + ENOMEM from proc_listpids/proc_listchildpids fails explicitly."""

    def test_ga04_r4c_t01_proc_listpids_zero_enomem_raises(self) -> None:
        import ctypes, errno
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        child = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            time.sleep(0.05)
            found = harness_run.collect_owned_descendants(child.pid, child.pid)
            self.assertIn(child.pid, found)
            self.assertGreater(harness_run.measure_rss_scope({child.pid}, include_self_rss=False), 0)
            real = harness_run._LIBPROC

            class _EnomemListPids:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    ctypes.set_errno(errno.ENOMEM)
                    return 0

            with mock.patch.object(harness_run, "_LIBPROC", _EnomemListPids()):
                with self.assertRaises(harness_run.MeasurementError):
                    harness_run.collect_owned_descendants(child.pid, child.pid)
        finally:
            child.terminate()
            child.wait(timeout=5.0)

    def test_ga04_r4c_t02_proc_listchildpids_zero_enomem_raises_for_grandchild(self) -> None:
        import ctypes, errno
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        parent = subprocess.Popen(
            [
                PY, "-I", "-B", "-c",
                "import subprocess, sys, time\n"
                "gc = subprocess.Popen([sys.executable, '-I', '-B', '-c', 'import time; time.sleep(5.0)'])\n"
                "try:\n    time.sleep(5.0)\nfinally:\n    gc.terminate(); gc.wait(timeout=2)\n",
            ],
            start_new_session=True,
        )
        try:
            time.sleep(0.2)
            found = harness_run.collect_owned_descendants(parent.pid, parent.pid)
            self.assertGreaterEqual(len(found), 2, f"expected parent + grandchild: {found}")
            real = harness_run._LIBPROC

            class _EnomemListChildPids:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    if pid == parent.pid:
                        ctypes.set_errno(errno.ENOMEM)
                        return 0
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    return real.proc_listpids(kind, typeinfo, buf, sz)

            with mock.patch.object(harness_run, "_LIBPROC", _EnomemListChildPids()):
                with self.assertRaises(harness_run.MeasurementError):
                    harness_run.collect_owned_descendants(parent.pid, parent.pid)
        finally:
            parent.terminate()
            parent.wait(timeout=5.0)

    def test_ga04_r4c_t03_legitimate_empty_and_exited_do_not_error(self) -> None:
        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        leaf = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            time.sleep(0.05)
            found = harness_run.collect_owned_descendants(leaf.pid, leaf.pid)
            self.assertEqual(set(found.keys()), {leaf.pid})
            # Nonexistent pgid returns (0, errno=0) -> valid empty result
            self.assertEqual(harness_run.collect_owned_descendants(999999, 999999), {})
        finally:
            leaf.terminate()
            leaf.wait(timeout=5.0)
        self.assertEqual(harness_run.collect_owned_descendants(leaf.pid, leaf.pid), {})

    def test_ga04_r4c_t04_monitor_propagates_discovery_setup_and_cleans_safely(self) -> None:
        import ctypes, errno
        from unittest import mock

        if harness_run._LIBPROC is None:
            self.skipTest("libproc unavailable")
        unrelated = subprocess.Popen([PY, "-I", "-B", "-c", "import time; time.sleep(5.0)"], start_new_session=True)
        try:
            time.sleep(0.05)
            real = harness_run._LIBPROC

            class _EnomemMonitorDiscovery:
                def proc_pidinfo(self, pid, flavor, arg, buf, sz):
                    return real.proc_pidinfo(pid, flavor, arg, buf, sz)

                def proc_listchildpids(self, pid, buf, sz):
                    return real.proc_listchildpids(pid, buf, sz)

                def proc_listpids(self, kind, typeinfo, buf, sz):
                    ctypes.set_errno(errno.ENOMEM)
                    return 0

            with tempfile.TemporaryDirectory() as tmp:
                sc_file = os.path.join(tmp, "cleanup.bin")
                with open(sc_file, "wb") as f:
                    f.write(b"x" * 64)
                out_p = os.path.join(tmp, "out")
                err_p = os.path.join(tmp, "err")
                with mock.patch.object(harness_run, "_LIBPROC", _EnomemMonitorDiscovery()):
                    st = harness_run.run_monitored_command(
                        _make_stub_py("import time; time.sleep(2.0)"),
                        stdout_path=out_p, stderr_path=err_p, scratch_dirs=[tmp],
                        cleanup_on_breach=[sc_file], timeout_s=5.0,
                    )
                self.assertEqual(st["breach_stage"], "SETUP", st)
                self.assertTrue(st["cleanup_performed"], st)
                self.assertFalse(os.path.exists(sc_file))
                self.assertIsNone(unrelated.poll(), "unrelated process was harmed")
        finally:
            unrelated.terminate()
            unrelated.wait(timeout=5.0)


if __name__ == "__main__":
    unittest.main()
