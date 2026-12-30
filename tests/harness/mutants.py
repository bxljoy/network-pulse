#!/usr/bin/env python3
"""Mutation test runner for NetworkPulse M1 (Brief §9.4, §10.2).

At Gate A executes harness mutants M01-M04 strictly inside scratch copies with
the original APPROVED_ROOT (never recomputing a root), then executes the clean
rerun on the unmodified source tree.
"""

from __future__ import annotations

import argparse
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import run as harness_run  # noqa: E402

PY = harness_run.PYTHON_BIN
REPO_SUBDIRS = (
    "docs/specs",
    "tests/approved",
    "tests/fixtures",
    "tests/reference",
    "tests/harness",
    "tests/mutants/harness",
)


def _copy_repo_tree(src_root: str, dest_root: str) -> None:
    for sub in REPO_SUBDIRS:
        s = os.path.join(src_root, sub)
        d = os.path.join(dest_root, sub)
        if os.path.isdir(s):
            shutil.copytree(s, d)


def _run_harness_case_subprocess(
    run_py_path: str,
    repo_root: str,
    case_path: str,
    approved_root: str,
    scratch_root: str,
    gate: str,
    raw_outcome: bool,
) -> tuple[str, dict[str, Any]]:
    sub_dir = tempfile.mkdtemp(prefix="mutrun-", dir=scratch_root)
    stdout_path = os.path.join(sub_dir, "stdout.json")
    stderr_path = os.path.join(sub_dir, "stderr.txt")
    try:
        env = dict(os.environ)
        env["APPROVED_ROOT"] = approved_root
        cmd = [
            PY, "-I", "-B", run_py_path,
            "run-case",
            "--repo-root", repo_root,
            "--case", case_path,
            "--gate", gate,
            "--scratch-root", sub_dir,
        ]
        if raw_outcome:
            cmd.append("--raw-outcome")
        stats = harness_run.run_monitored_command(
            cmd,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=[scratch_root],
            cleanup_on_breach=[sub_dir],
            env=env,
            timeout_s=120.0,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", {"detail": stats["breach_detail"], "stats": stats}
        if stats["terminated_by_signal"] or stats["exit_code"] == 101:
            return "rejected:PROCESS", {"detail": f"abnormal exit {stats['exit_code']}", "stats": stats}
        with open(stdout_path, "rb") as f:
            raw_out = f.read()
        data = json.loads(raw_out.decode("utf-8"))
        data["monitor_stats"] = stats
        return str(data["outcome"]), data
    finally:
        shutil.rmtree(sub_dir, ignore_errors=True)


def _run_m04_selftest(compare_dir: str, scratch_root: str) -> tuple[str, dict[str, Any]]:
    sub_dir = tempfile.mkdtemp(prefix="m04-", dir=scratch_root)
    stdout_path = os.path.join(sub_dir, "stdout.json")
    stderr_path = os.path.join(sub_dir, "stderr.txt")
    code = (
        "import json, sys\n"
        f"sys.path.insert(0, {compare_dir!r})\n"
        "import compare\n"
        "exp = json.dumps({'result_version': 1, 'ok': True}).encode('utf-8')\n"
        "act_good = json.dumps({'ok': True, 'result_version': 1}).encode('utf-8')\n"
        "act_bad = json.dumps({'result_version': True, 'ok': True}).encode('utf-8')\n"
        "vg, dg = compare.compare_result_bytes(act_good, exp)\n"
        "vb, db = compare.compare_result_bytes(act_bad, exp)\n"
        "out = {'control_outcome': vg, 'control_detail': dg, "
        "'outcome': ('accepted' if vb == 'accepted' else f'rejected:{vb}'), 'detail': db}\n"
        "print(json.dumps(out))\n"
    )
    try:
        stats = harness_run.run_monitored_command(
            [PY, "-I", "-B", "-c", code],
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=[scratch_root],
            cleanup_on_breach=[sub_dir],
            timeout_s=30.0,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", {"detail": stats["breach_detail"], "stats": stats}
        if stats["terminated_by_signal"] or stats["exit_code"] != 0:
            return "rejected:PROCESS", {"detail": f"selftest exit {stats['exit_code']}", "stats": stats}
        with open(stdout_path, "rb") as f:
            data = json.loads(f.read().decode("utf-8"))
        data["monitor_stats"] = stats
        return str(data["outcome"]), data
    finally:
        shutil.rmtree(sub_dir, ignore_errors=True)


def run_harness_mutant(
    repo_root: str,
    entry: dict[str, Any],
    approved_root: str,
    base_scratch: str,
) -> dict[str, Any]:
    mid = entry["id"]
    m_dir = tempfile.mkdtemp(prefix=f"{mid}-", dir=base_scratch)
    try:
        clean_repo = os.path.join(m_dir, "clean_repo")
        patched_harness_root = os.path.join(m_dir, "patched_harness_root")
        _copy_repo_tree(repo_root, clean_repo)
        shutil.copytree(os.path.join(repo_root, "tests", "harness"), os.path.join(patched_harness_root, "tests", "harness"))

        patch_path = os.path.join(repo_root, entry["patch"])
        if not os.path.isfile(patch_path):
            return {"id": mid, "caught": False, "error": f"missing patch: {entry['patch']}"}
        apply_proc = subprocess.run(
            ["patch", "-p1", "-d", patched_harness_root, "-i", patch_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if apply_proc.returncode != 0:
            return {"id": mid, "caught": False, "error": f"patch failed: {apply_proc.stdout} {apply_proc.stderr}"}

        patched_file = os.path.join(patched_harness_root, entry["file"])
        pyc_out = os.path.join(m_dir, "check.pyc")
        try:
            py_compile.compile(patched_file, cfile=pyc_out, doraise=True)
        except py_compile.PyCompileError as exc:
            return {"id": mid, "caught": False, "error": f"compile failed: {exc}"}

        unmod_run_py = os.path.join(clean_repo, "tests", "harness", "run.py")
        patched_run_py = os.path.join(patched_harness_root, "tests", "harness", "run.py")
        golden_case = os.path.join(clean_repo, "tests", "fixtures", "curated", "golden-v1", "case.json")

        if entry["detector_kind"] == "selftest":
            # M04: run golden-v1 via unmodified and patched run.py, and true_for_1 selftest via both compare.py
            r1, _d1 = _run_harness_case_subprocess(unmod_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False)
            r2, d2 = _run_m04_selftest(os.path.join(clean_repo, "tests", "harness"), m_dir)
            r3, _d3 = _run_harness_case_subprocess(patched_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False)
            r4, d4 = _run_m04_selftest(os.path.join(patched_harness_root, "tests", "harness"), m_dir)
        else:
            detector_tree = clean_repo
            if entry.get("edited_repo_control"):
                edited_repo = os.path.join(m_dir, "edited_repo")
                ctrl_case_path = os.path.join(clean_repo, entry["detector"])
                ctrl_dir = os.path.dirname(ctrl_case_path)
                with open(ctrl_case_path, "rb") as f:
                    ctrl_case = json.loads(f.read().decode("utf-8"))
                harness_run._build_altered_approval_repo(clean_repo, ctrl_dir, ctrl_case, edited_repo)
                detector_tree = edited_repo
            det_case_path = os.path.join(detector_tree, entry["detector"])
            # 4 exact runs per Brief §9.4
            r1, _d1 = _run_harness_case_subprocess(unmod_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False)
            r2, d2 = _run_harness_case_subprocess(unmod_run_py, detector_tree, det_case_path, approved_root, m_dir, "A", True)
            r3, _d3 = _run_harness_case_subprocess(patched_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False)
            r4, d4 = _run_harness_case_subprocess(patched_run_py, detector_tree, det_case_path, approved_root, m_dir, "A", True)

        caught = (
            r1 == "accepted"
            and r2 == entry["correct_value"]
            and r3 == "accepted"
            and r4 == entry["mutated_value"]
        )
        return {
            "id": mid,
            "coverage_id": entry["coverage_id"],
            "field": entry["field"],
            "expected_correct": entry["correct_value"],
            "expected_mutated": entry["mutated_value"],
            "run1_unmod_golden_v1": r1,
            "run2_unmod_detector": r2,
            "run3_patched_golden_v1": r3,
            "run4_patched_detector": r4,
            "caught": caught,
            "run2_stats": d2.get("monitor_stats"),
            "run4_stats": d4.get("monitor_stats"),
        }
    finally:
        shutil.rmtree(m_dir, ignore_errors=True)


def _run_clean_rerun(repo_root: str, gate: str, approved_root: str, scratch_root: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    env = dict(os.environ)
    env["APPROVED_ROOT"] = approved_root
    for subcmd in ("verify", "verify-limits"):
        sub_dir = tempfile.mkdtemp(prefix=f"rerun-{subcmd}-", dir=scratch_root)
        stdout_path = os.path.join(sub_dir, "stdout.json")
        stderr_path = os.path.join(sub_dir, "stderr.txt")
        try:
            cmd = [PY, "-I", "-B", os.path.join(repo_root, "tests", "harness", "run.py"), subcmd, "--repo-root", repo_root, "--gate", gate]
            stats = harness_run.run_monitored_command(
                cmd,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
                scratch_dirs=[os.path.join(repo_root, "build")],
                cleanup_on_breach=[sub_dir],
                env=env,
                timeout_s=600.0,
            )
            payload: Any = None
            if os.path.isfile(stdout_path):
                with open(stdout_path, "rb") as f:
                    raw = f.read()
                if raw:
                    try:
                        payload = json.loads(raw.decode("utf-8"))
                    except ValueError:
                        payload = None
            err_text = ""
            if os.path.isfile(stderr_path):
                with open(stderr_path, "r", encoding="utf-8", errors="replace") as f:
                    err_text = f.read()
            out[subcmd] = {
                "exit_code": stats["exit_code"],
                "breach_stage": stats["breach_stage"],
                "breach_detail": stats["breach_detail"],
                "total": payload.get("total") if isinstance(payload, dict) else None,
                "passed": payload.get("passed") if isinstance(payload, dict) else None,
                "failed": payload.get("failed") if isinstance(payload, dict) else None,
                "time_max_rss_bytes": stats["time_max_rss_bytes"],
                "peak_tree_rss_bytes": stats["peak_tree_rss_bytes"],
                "peak_scratch_bytes": stats["peak_scratch_bytes"],
                "elapsed_s": stats["elapsed_s"],
                "stderr": err_text.strip()[:500],
            }
        finally:
            shutil.rmtree(sub_dir, ignore_errors=True)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mutants.py", description="NetworkPulse M1 mutation runner")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--gate", required=True)
    parser.add_argument("--skip-clean-rerun", action="store_true")
    args = parser.parse_args(argv)

    repo_root = os.path.abspath(args.repo_root)
    if args.gate not in harness_run.GATE_ORDER:
        sys.stderr.write("rejected:SETUP invalid GATE\n")
        return 4
    approved_root = os.environ.get("APPROVED_ROOT")
    # Rule 1: full preflight on unmodified harness with original APPROVED_ROOT.
    try:
        harness_run.run_preflight(repo_root, approved_root)
    except harness_run.HarnessRejection as rej:
        sys.stderr.write(f"rejected:{rej.stage} {rej.detail}\n")
        return 4 if rej.stage == "SETUP" else 1
    assert approved_root is not None

    if args.gate != "A":
        sys.stderr.write(f"mutants: gate {args.gate} requires production mutants (deferred)\n")
        return 4

    map_path = os.path.join(repo_root, "tests", "mutants", "harness", "map.json")
    with open(map_path, "rb") as f:
        m_map = json.loads(f.read().decode("utf-8"))

    base_scratch = os.path.join(repo_root, "build", "mutants-scratch")
    os.makedirs(base_scratch, exist_ok=True)
    results: list[dict[str, Any]] = []
    all_caught = True
    try:
        for entry in m_map["mutants"]:
            if entry.get("gate") != "A":
                continue
            res = run_harness_mutant(repo_root, entry, approved_root, base_scratch)
            results.append(res)
            if not res.get("caught"):
                all_caught = False
        clean_rerun = None
        clean_ok = True
        if not args.skip_clean_rerun:
            clean_rerun = _run_clean_rerun(repo_root, args.gate, approved_root, base_scratch)
            for k, v in clean_rerun.items():
                if v["exit_code"] != 0 or v["breach_stage"] is not None or (v["failed"] or 0) != 0:
                    clean_ok = False
    finally:
        shutil.rmtree(base_scratch, ignore_errors=True)

    summary = {
        "gate": args.gate,
        "total_mutants": len(results),
        "caught": sum(1 for r in results if r.get("caught")),
        "mutants": results,
        "clean_rerun": clean_rerun,
    }
    sys.stdout.write(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return 0 if (all_caught and clean_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
