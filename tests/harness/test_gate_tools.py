"""Self-tests for the gate tools outside the approval root (audit findings D-02 to D-05, R-01 to R-04, F-01, F-03).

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

    def __init__(self, go: str = "", cargo: str = "", code: int = 0, err: str = "",
                 results: list[dict[str, object]] | None = None, gate: str = "D", tier: str = "large") -> None:
        self.repo_root = REPO_ROOT
        self.outputs = {"go_test": go, "cargo_test": cargo}
        self.code = code
        self.err = err
        self.report = {"gate": gate, "tier": tier, "results": results}

    def run(self, phase: str, cmd: list[str], timeout_s: float = 0) -> tuple[int, str, str]:
        return self.code, self.outputs.get(phase, ""), self.err

    def harness(self, phase: str, *args: str) -> tuple[int, dict[str, object], str]:
        return self.code, self.report, ""


class TestCaseInventory(unittest.TestCase):
    def errors(self, results: list[dict[str, object]], code: int, **label: str) -> int:
        session = FakeSession(code=code, results=results, **label)
        return len(gate_report.report_cases(session, "D", ["large"])["errors"])

    def test_every_frozen_case_must_be_reported_once(self) -> None:
        paths = harness_run.discover_cases(REPO_ROOT, "large")
        full = [{"id": os.path.basename(os.path.dirname(p)), "test_passed": True} for p in paths]
        self.assertEqual(self.errors(full, 0), 0)
        for wrong in ([], full[1:], full + full[:1]):
            self.assertEqual(self.errors(wrong, 0), 1)
        self.assertEqual(self.errors(full, 0, gate="A"), 1)
        self.assertEqual(self.errors(full, 0, tier="small"), 1)

    def test_exit_code_must_agree_with_the_results(self) -> None:
        paths = harness_run.discover_cases(REPO_ROOT, "large")
        full = [{"id": os.path.basename(os.path.dirname(p)), "test_passed": True} for p in paths]
        self.assertEqual(self.errors(full, 1), 1)
        failed = [{**full[0], "test_passed": False, "outcome": "x"}, *full[1:]]
        self.assertEqual(self.errors(failed, 1), 0)
        self.assertEqual(self.errors(failed, 0), 1)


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
        due = [{"test_name": "a", "kind": "R"}]
        self.assertEqual(gate_report.missing_tests(due, {"T": {"a"}, "R": set()}), ["a"])
        self.assertEqual(gate_report.missing_tests(due, {"T": set(), "R": {"a"}}), [])

    def test_failed_process_is_an_error(self) -> None:
        _, errors = gate_report.report_tests(FakeSession(cargo="test a ... ok\n", code=101))
        self.assertEqual(len(errors), 2)
        ran = "Ran 3 tests in 0.1s\n\nOK\n"
        self.assertEqual(len(gate_report.report_self_tests(FakeSession(code=1, err=ran))), 2)

    def test_self_tests_must_have_run(self) -> None:
        self.assertEqual(gate_report.report_self_tests(FakeSession(err="Ran 3 tests in 0.1s\n\nOK\n")), [])
        for err in ("", "Ran 0 tests in 0.0s\n\nOK\n"):
            self.assertEqual(len(gate_report.report_self_tests(FakeSession(err=err))), 2)

    def test_property_settings_from_outside_are_dropped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"PROPTEST_CASES": "0"}):
            self.assertNotIn("PROPTEST_CASES", gate_report.Session(REPO_ROOT, tmp).env)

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
        clean = {"gate_report": {"exit_code": 0, "breach_stage": None, "failed": 0,
                                 "report": {"ok": True, "gate": "D", "not_run": ["mutants"]}}}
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

    def test_clean_rerun_needs_a_count_and_a_verdict(self) -> None:
        report = {"ok": True, "gate": "D", "not_run": ["mutants"]}
        good = {"exit_code": 0, "breach_stage": None, "failed": 0, "report": report}
        self.assertTrue(mutants.rerun_passed(good, "D"))
        self.assertTrue(mutants.rerun_passed({k: v for k, v in good.items() if k != "report"}, "D"))
        for wrong in ({"exit_code": 1}, {"breach_stage": "PROCESS"}, {"failed": None}, {"failed": 1},
                      {"report": {}}, {"report": {**report, "ok": False}}, {"report": {**report, "gate": "A"}},
                      {"report": {**report, "not_run": ["mutants", "large cases"]}}):
            self.assertFalse(mutants.rerun_passed({**good, **wrong}, "D"), wrong)


class TestMutantCatch(unittest.TestCase):
    def test_only_a_wrong_answer_counts(self) -> None:
        def wrong(outcome: str, detail: str) -> bool:
            return production_mutants.wrong_answer({"outcome": f"rejected:{outcome}", "detail": detail}, 3)

        self.assertTrue(wrong("RESULT_MISMATCH", "any"))
        self.assertTrue(wrong("PROCESS", "exit 3 != expected 0"))
        self.assertTrue(wrong("PROCESS", "expected exit 4, got 3"))
        self.assertFalse(wrong("PROCESS", "exit 2 != expected 0"), "not the recorded exit code")
        self.assertFalse(wrong("PROCESS", "open stub control expected exit 0, got 3"))
        for stage in ("PROCESS", "RESOURCE_BUDGET", "SETUP", "FINGERPRINT"):
            self.assertFalse(wrong(stage, "timeout"), stage)

    def test_rust_test_must_fail_on_the_value_it_printed(self) -> None:
        panic = "thread 'a' panicked at tests/a.rs:1:5:\n"
        same = panic + "assertion `left == right` failed\n  left: \"VALID\"\n right: \"X\"\n"
        self.assertTrue(production_mutants.failed_on(same, "VALID"))
        self.assertTrue(production_mutants.failed_on(same.replace('"VALID"', "1"), "opens=1"))
        self.assertFalse(production_mutants.failed_on(same, "OTHER"))
        self.assertFalse(production_mutants.failed_on(panic + "index out of bounds\n", "VALID"))
        self.assertFalse(production_mutants.failed_on(same + panic, "VALID"))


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
    PEAK = "  5242880  maximum resident set size"
    # What the stub prints for each scenario; $5 is the file, build/profile-<scenario>.
    GOOD = """case "$5" in
*-keys) echo "bytes=1 sha256=x outcome=Invalid" ;;
*largest-legal) echo "bytes=1 sha256=x outcome=accepted logical=100000 attempts=100000" ;;
*padded) echo "bytes=1 sha256=x outcome=accepted logical=0 attempts=0" ;;
*one-line) echo "sha256=x records=1 oversized=1" ;;
esac"""

    def profile(self, reader: str, host_exit: int = 0) -> subprocess.CompletedProcess[str]:
        """Runs the real recipe. Only its guarded commands are replaced, by a small script."""
        with tempfile.TemporaryDirectory() as tmp:
            stub = os.path.join(tmp, "guard")
            with open(stub, "w", encoding="utf-8") as f:
                f.write(f'#!/bin/sh\ncase "$*" in *host_check.py) exit {host_exit} ;; esac\n'
                        f'[ "$1" = /usr/bin/time ] || exit 0\n{reader}\n')
            os.chmod(stub, 0o755)
            return subprocess.run(
                ["make", "-f", os.path.join(REPO_ROOT, "Makefile"), "-C", tmp, "profile", f"GUARD={stub}"],
                capture_output=True, text=True, check=False)

    def test_failed_reader_fails_the_target(self) -> None:
        good = self.profile(f'{self.GOOD}\necho "{self.PEAK}"')
        self.assertEqual((good.returncode, good.stdout.count("maximum resident")), (0, 5), good.stderr)
        self.stops_at_once(f'{self.GOOD}\necho "{self.PEAK}"\nexit 1', "outcome=Invalid")

    def stops_at_once(self, reader: str, shown: str) -> None:
        bad = self.profile(reader)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(shown, bad.stderr)
        self.assertEqual(bad.stdout.count("== "), 1, "it must stop at the first failure")

    def test_wrong_outcome_or_missing_peak_fails_the_target(self) -> None:
        self.stops_at_once(f'echo "outcome=accepted"\necho "{self.PEAK}"', "outcome=accepted")
        self.stops_at_once(self.GOOD, "memory peak")
        for line in ("0  maximum resident set size", "123  maximum resident bogus",
                     f"{4 * GIB + 1}  maximum resident set size"):
            self.stops_at_once(f'{self.GOOD}\necho "  {line}"', "memory peak")
        at_limit = self.profile(f'{self.GOOD}\necho "  {4 * GIB}  maximum resident set size"')
        self.assertEqual(at_limit.returncode, 0, at_limit.stderr)

    def test_unfit_host_fails_the_target(self) -> None:
        bad = self.profile(f'{self.GOOD}\necho "{self.PEAK}"', host_exit=1)
        self.assertNotEqual(bad.returncode, 0)
        self.assertNotIn("== ", bad.stdout)


if __name__ == "__main__":
    unittest.main()
