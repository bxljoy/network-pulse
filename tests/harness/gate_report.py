#!/usr/bin/env python3
"""Reports what is due at one gate, from real runs only.

`run.py verify` runs every case whatever its gate, and `run.py coverage` checks definitions
but not whether named tests ran. Both files are frozen, so this script does the two missing
steps outside the approved root. It never changes a verdict: it runs the unmodified harness
and sorts its results by each case's own frozen `gate`.

- due: the case or test belongs to this gate or an earlier one, and must pass;
- deferred: it belongs to a later gate. It is counted, never called passed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from typing import Any

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HARNESS_DIR)

import run as harness_run  # noqa: E402

RUN_PY = os.path.join(HARNESS_DIR, "run.py")
TOOLCHAIN = "1.101.0-aarch64-apple-darwin"


class Session:
    def __init__(self, repo_root: str, scratch: str) -> None:
        self.repo_root = repo_root
        self.scratch = scratch
        self.phases: dict[str, dict[str, Any]] = {}
        build = os.path.join(repo_root, "build")
        self.env = dict(
            os.environ,
            RUSTUP_TOOLCHAIN=TOOLCHAIN,
            PATH=f"{os.path.expanduser('~')}/.rustup/toolchains/{TOOLCHAIN}/bin:{os.environ['PATH']}",
            CARGO_TARGET_DIR=os.path.join(build, "cargo"), CARGO_NET_OFFLINE="true",
            GOCACHE=os.path.join(build, "gocache"), GOTOOLCHAIN="local", GOPROXY="off",
        )

    def run(self, phase: str, cmd: list[str], timeout_s: float = 1200.0) -> tuple[int, str, str]:
        logs = tempfile.mkdtemp(prefix="report-", dir=self.scratch)
        out, err = os.path.join(logs, "out"), os.path.join(logs, "err")
        stats = harness_run.run_monitored_command(
            cmd, stdout_path=out, stderr_path=err, env=self.env, timeout_s=timeout_s,
            scratch_dirs=[os.path.join(self.repo_root, "build")], cleanup_on_breach=[],
        )
        self.phases[phase] = stats
        texts = []
        for path in (out, err):
            with open(path, encoding="utf-8", errors="replace") as f:
                texts.append(f.read())
            os.remove(path)
        os.rmdir(logs)
        if stats["breach_stage"] is not None:
            texts[1] += f"\n{stats['breach_stage']}: {stats['breach_detail']}"
        return stats["exit_code"], texts[0], texts[1]

    def harness(self, phase: str, *args: str) -> tuple[int, Any, str]:
        code, out, err = self.run(phase, [harness_run.PYTHON_BIN, "-I", "-B", RUN_PY, *args])
        try:
            return code, json.loads(out), err
        except ValueError:
            return code, None, err


def case_file(repo_root: str, case_id: str) -> str:
    for folder in ("curated", "controls"):
        path = os.path.join(repo_root, "tests", "fixtures", folder, case_id, "case.json")
        if os.path.isfile(path):
            return path
    raise SystemExit(f"no case.json for {case_id}")


def report_cases(session: Session, gate: str, tiers: list[str]) -> dict[str, Any]:
    order = harness_run.GATE_ORDER
    due_passed: list[str] = []
    due_failed: list[dict[str, Any]] = []
    deferred: dict[str, int] = {}
    errors: list[str] = []
    for tier in tiers:
        command = "verify" if tier == "small" else "verify-limits"
        code, data, err = session.harness(command, command, "--gate", gate)
        if data is None:
            errors.append(f"{command} gave no report (exit {code}): {err.strip()[-400:]}")
            continue
        for result in data["results"]:
            path = case_file(session.repo_root, result["id"])
            with open(path, encoding="utf-8") as f:
                case_gate = json.load(f)["gate"]
            if order[case_gate] > order[gate]:
                deferred[case_gate] = deferred.get(case_gate, 0) + 1
                continue
            if case_gate == "A" and order[gate] < order["C"] and not result["test_passed"]:
                # Before Gate C the two evaluator-alone controls still use the oracle
                # (plan 10.1), which the harness selects with --gate A. From Gate C on they
                # must pass with np-eval, so there is no second try.
                _, again, _ = session.harness(f"{result['id']}.gate_a", "run-case", "--gate", "A", "--case", path)
                result = again or result
            if result["test_passed"]:
                due_passed.append(result["id"])
            else:
                due_failed.append({"id": result["id"], "outcome": result["outcome"], "detail": result.get("detail")})
    return {"due_passed": due_passed, "due_failed": due_failed, "deferred_by_gate": deferred, "errors": errors}


def report_tests(session: Session) -> tuple[set[str], list[str]]:
    """The names of all Go and Rust tests that ran and passed."""
    passed: set[str] = set()
    errors = []
    code, out, err = session.run("go_test", ["go", "-C", os.path.join(session.repo_root, "simulator"), "test", "-count=1", "-v", "./..."])
    passed.update(re.findall(r"^--- PASS: (\w+) ", out, re.MULTILINE))
    if code != 0:
        errors.append(f"go test exit {code}: {(out + err)[-400:]}")
    code, out, err = session.run("cargo_test", ["cargo", "test", "--locked", "--offline", "--manifest-path", os.path.join(session.repo_root, "engine", "Cargo.toml")])
    passed.update(re.findall(r"^test (\w+) \.\.\. ok$", out, re.MULTILINE))
    if code != 0:
        errors.append(f"cargo test exit {code}: {(out + err)[-400:]}")
    return passed, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--gate", required=True, choices=sorted(harness_run.GATE_ORDER))
    parser.add_argument("--small-only", action="store_true", help="skip the large cases, and say so")
    parser.add_argument("--mutants", help="JSON written by mutants.py; without it they count as not run")
    args = parser.parse_args()
    repo_root = os.path.abspath(args.repo_root)
    scratch = os.path.join(repo_root, "build", "gate-report")
    os.makedirs(scratch, exist_ok=True)
    session = Session(repo_root, scratch)

    cases = report_cases(session, args.gate, ["small"] if args.small_only else ["small", "large"])
    passed_tests, errors = report_tests(session)
    not_run = ["large cases"] if args.small_only else []
    if args.mutants:
        with open(args.mutants, encoding="utf-8") as f:
            passed_tests |= {m["test_name"] for m in json.load(f)["mutants"] if m.get("caught") and "test_name" in m}
    else:
        not_run.append("mutants")

    with open(os.path.join(repo_root, "tests", "approved", "COVERAGE.json"), encoding="utf-8") as f:
        entries = json.load(f)["entries"]
    order = harness_run.GATE_ORDER
    due = [e for e in entries if "test_name" in e and e["production_gate"] in order and order[e["production_gate"]] <= order[args.gate]]
    if not args.mutants:
        due = [e for e in due if not e["test_name"].startswith("mutant_")]
    missing = [e["test_name"] for e in due if e["test_name"] not in passed_tests]

    ok = not (cases["due_failed"] or cases["errors"] or errors or missing)
    print(json.dumps({
        "gate": args.gate,
        "ok": ok,
        "cases": {**cases, "due_passed": len(cases["due_passed"])},
        "named_tests": {"due": len(due), "passed": len(due) - len(missing), "missing_or_failed": missing},
        "test_errors": errors,
        "not_run": not_run,
        "resources": harness_run._aggregate_phase_stats(session.phases),
    }, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
