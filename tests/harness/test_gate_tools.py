"""Self-tests for the gate tools outside the approval root (audit findings D-02 to D-05).

Each test feeds a tool a run that must not count as success.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HARNESS_DIR))
sys.path.insert(0, HARNESS_DIR)

import gate_report  # noqa: E402
import mutants  # noqa: E402
import production_mutants  # noqa: E402
import run as harness_run  # noqa: E402

GIB = 1024**3


class FakeSession:
    """Returns prepared output instead of running a command."""

    def __init__(self, go: str = "", cargo: str = "", code: int = 0) -> None:
        self.repo_root = REPO_ROOT
        self.outputs = {"go_test": go, "cargo_test": cargo}
        self.code = code

    def run(self, phase: str, cmd: list[str], timeout_s: float = 0) -> tuple[int, str, str]:
        return self.code, self.outputs.get(phase, ""), ""


class TestNamedTests(unittest.TestCase):
    def rust(self, *lines: str) -> set[str]:
        return gate_report.report_tests(FakeSession(cargo="\n".join(lines) + "\n"))[0]["R"]

    def test_only_a_single_pass_is_credited(self) -> None:
        self.assertEqual(self.rust("test a ... ok", "test b ... ok"), {"a", "b"})
        self.assertEqual(self.rust("test a ... ignored"), set())
        self.assertEqual(self.rust("test a ... FAILED"), set())

    def test_a_pass_elsewhere_does_not_hide_a_skip(self) -> None:
        self.assertEqual(self.rust("test a ... ignored", "test a ... ok"), set())
        self.assertEqual(self.rust("test a ... ignored, slow", "test a ... ok"), set())
        self.assertEqual(self.rust("test a ... ok", "test a ... ok"), set())
        self.assertEqual(self.rust("test other::a ... ok"), set())

    def test_go_results(self) -> None:
        out = "--- PASS: TestA (0.00s)\n    --- PASS: TestA/sub (0.00s)\n--- SKIP: TestB (0.00s)\n"
        passed, errors = gate_report.report_tests(FakeSession(go=out))
        self.assertEqual((passed["T"], errors), ({"TestA"}, []))

    def test_language_must_match(self) -> None:
        due = [{"test_name": "a", "kind": "R"}, {"test_name": "mutant_M07", "kind": "R"}]
        self.assertEqual(gate_report.missing_tests(due, {"T": {"a"}, "R": set()}, {"mutant_M07"}), ["a"])
        self.assertEqual(gate_report.missing_tests(due, {"T": set(), "R": {"a", "mutant_M07"}}, set()), ["mutant_M07"])
        self.assertEqual(gate_report.missing_tests(due, {"T": set(), "R": {"a"}}, {"mutant_M07"}), [])

    def test_failed_process_is_an_error(self) -> None:
        _, errors = gate_report.report_tests(FakeSession(cargo="test a ... ok\n", code=101))
        self.assertEqual(len(errors), 2)
        self.assertEqual(len(gate_report.report_self_tests(FakeSession(code=1))), 2)

    def test_mutant_report_must_be_for_this_gate(self) -> None:
        report = {"gate": "C", "mutants": [
            {"id": "M07", "test_name": "mutant_M07", "caught": True},
            {"id": "M08", "test_name": "mutant_M08", "caught": False}]}
        self.assertEqual(gate_report.caught_mutants(report, "C"), {"mutant_M07"})
        with self.assertRaises(SystemExit):
            gate_report.caught_mutants(report, "D")

    def test_breach_is_recorded_when_the_command_exits_0(self) -> None:
        def breached(cmd: list[str], stdout_path: str, stderr_path: str, **_: object) -> dict[str, object]:
            for path in (stdout_path, stderr_path):
                with open(path, "w", encoding="utf-8"):
                    pass
            return {"exit_code": 0, "breach_stage": "RESOURCE_BUDGET", "breach_detail": "memory"}

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(harness_run, "run_monitored_command", breached):
            session = gate_report.Session(REPO_ROOT, tmp)
            session.run("go_test", ["true"])
        self.assertEqual(session.breaches, ["go_test: RESOURCE_BUDGET memory"])


class TestMutantInventory(unittest.TestCase):
    def test_required_mutants_come_from_the_approved_table(self) -> None:
        def ids(last: int) -> list[str]:
            return [f"M{n:02}" for n in range(1, last + 1)]

        found = {gate: mutants.required_mutants(REPO_ROOT, gate) for gate in "ABCD"}
        self.assertEqual(found, {"A": ids(4), "B": ids(17), "C": ids(31), "D": ids(31)})

    def run_main(self, results: list[dict[str, object]]) -> tuple[int, dict[str, object]]:
        """`mutants.py --gate D` with every slow step replaced by a passing one."""
        clean = {"gate_report": {"exit_code": 0, "breach_stage": None, "failed": 0}}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"APPROVED_ROOT": "x"}), \
                mock.patch.object(harness_run, "_run_preflight_monitored", return_value=(None, None)), \
                mock.patch.object(mutants, "run_harness_mutant", side_effect=lambda _r, e, *_: {"id": e["id"], "caught": True}), \
                mock.patch.object(production_mutants, "run_production_mutants", return_value=(results, {})), \
                mock.patch.object(mutants, "_run_clean_rerun", return_value=clean), \
                mock.patch("sys.stdout.write") as write:
            for folder in ("approved", "mutants"):
                os.makedirs(os.path.join(tmp, "tests"), exist_ok=True)
                os.symlink(os.path.join(REPO_ROOT, "tests", folder), os.path.join(tmp, "tests", folder))
            code = mutants.main(["--repo-root", tmp, "--gate", "D"])
        return code, json.loads(write.call_args.args[0])

    def test_incomplete_inventory_fails(self) -> None:
        full: list[dict[str, object]] = [{"id": f"M{n:02}", "caught": True} for n in range(5, 32)]
        code, summary = self.run_main(full)
        self.assertEqual((code, summary["complete"]), (0, True))
        for wrong in ([], full[1:], full + full[:1]):
            code, summary = self.run_main(wrong)
            self.assertEqual((code, summary["complete"]), (1, False))


class TestMutantResources(unittest.TestCase):
    LARGE = {"detector_kind": "case", "detector": "tests/fixtures/curated/v16-10-attempts-100001/case.json"}

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runner = production_mutants.Runner(REPO_ROOT, "x", tmp.name)

    def require_host(self, memory: int, disk: int) -> None:
        with mock.patch.object(harness_run, "available_memory_bytes", return_value=memory), \
                mock.patch.object(harness_run, "free_disk_bytes", return_value=disk):
            self.runner._require_host(self.LARGE)

    def test_large_case_needs_memory_and_disk(self) -> None:
        self.require_host(8 * GIB, 5 * GIB)
        for memory, disk in ((8 * GIB - 1, 5 * GIB), (8 * GIB, 5 * GIB - 1)):
            with self.assertRaisesRegex(production_mutants.MutantError, "RESOURCE_BUDGET"):
                self.require_host(memory, disk)

    def test_scratch_is_checked_before_the_copy(self) -> None:
        def sizes(used: int, incoming: int) -> object:
            return lambda paths: used if len(paths) == 2 else incoming

        limit = harness_run.SCRATCH_LIMIT_BYTES
        with mock.patch.object(harness_run, "dir_logical_bytes", sizes(limit - 10, 10)):
            self.runner._require_scratch()
        with mock.patch.object(harness_run, "dir_logical_bytes", sizes(limit - 10, 11)):
            with self.assertRaisesRegex(production_mutants.MutantError, "RESOURCE_BUDGET"):
                self.runner._require_scratch()


class TestProfileTarget(unittest.TestCase):
    def profile(self, reader_exit: int) -> subprocess.CompletedProcess[str]:
        """Runs the real recipe. Only its guarded commands are replaced, by a small script."""
        with tempfile.TemporaryDirectory() as tmp:
            stub = os.path.join(tmp, "guard")
            with open(stub, "w", encoding="utf-8") as f:
                f.write(f'#!/bin/sh\n[ "$1" = /usr/bin/time ] || exit 0\necho "outcome=x"\nexit {reader_exit}\n')
            os.chmod(stub, 0o755)
            return subprocess.run(
                ["make", "-f", os.path.join(REPO_ROOT, "Makefile"), "-C", tmp, "profile", f"GUARD={stub}"],
                capture_output=True, text=True, check=False)

    def test_failed_reader_fails_the_target(self) -> None:
        good = self.profile(0)
        self.assertEqual((good.returncode, good.stdout.count("outcome=x")), (0, 5), good.stderr)
        bad = self.profile(1)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("outcome=x", bad.stderr)
        self.assertEqual(bad.stdout.count("== "), 1, "it must stop at the first failure")


if __name__ == "__main__":
    unittest.main()
