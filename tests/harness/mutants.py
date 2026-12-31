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
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import run as harness_run  # noqa: E402
import production_mutants  # noqa: E402

PY = harness_run.PYTHON_BIN
REPO_SUBDIRS = (
    "docs/specs",
    "tests/approved",
    "tests/fixtures",
    "tests/reference",
    "tests/harness",
    "tests/mutants/harness",
)


def _run_harness_case_subprocess(
    run_py_path: str,
    repo_root: str,
    case_path: str,
    approved_root: str,
    scratch_root: str,
    gate: str,
    raw_outcome: bool,
    scratch_dirs: list[str] | None = None,
    memory_limit: int = harness_run.MEMORY_LIMIT_BYTES,
    scratch_limit: int = harness_run.SCRATCH_LIMIT_BYTES,
) -> tuple[str, dict[str, Any]]:
    sub_dir = tempfile.mkdtemp(prefix="mutrun-", dir=scratch_root)
    stdout_path = os.path.join(sub_dir, "stdout.json")
    stderr_path = os.path.join(sub_dir, "stderr.txt")
    tracked = scratch_dirs or harness_run._all_scratch_dirs(repo_root, scratch_root)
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
            scratch_dirs=tracked,
            cleanup_on_breach=[sub_dir],
            env=env,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=120.0,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", {"detail": stats["breach_detail"], "monitor_stats": stats}
        if stats["terminated_by_signal"] or stats["exit_code"] == 101:
            return "rejected:PROCESS", {"detail": f"abnormal exit {stats['exit_code']}", "monitor_stats": stats}
        with open(stdout_path, "rb") as f:
            raw_out = f.read()
        data = json.loads(raw_out.decode("utf-8"))
        data["monitor_stats"] = stats
        return str(data["outcome"]), data
    finally:
        shutil.rmtree(sub_dir, ignore_errors=True)


def _run_m04_selftest(
    compare_dir: str,
    scratch_root: str,
    scratch_dirs: list[str] | None = None,
    memory_limit: int = harness_run.MEMORY_LIMIT_BYTES,
    scratch_limit: int = harness_run.SCRATCH_LIMIT_BYTES,
) -> tuple[str, dict[str, Any]]:
    sub_dir = tempfile.mkdtemp(prefix="m04-", dir=scratch_root)
    stdout_path = os.path.join(sub_dir, "stdout.json")
    stderr_path = os.path.join(sub_dir, "stderr.txt")
    tracked = scratch_dirs or [scratch_root]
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
            scratch_dirs=tracked,
            cleanup_on_breach=[sub_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=30.0,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", {"detail": stats["breach_detail"], "monitor_stats": stats}
        if stats["terminated_by_signal"] or stats["exit_code"] != 0:
            return "rejected:PROCESS", {"detail": f"selftest exit {stats['exit_code']}", "monitor_stats": stats}
        with open(stdout_path, "rb") as f:
            data = json.loads(f.read().decode("utf-8"))
        data["monitor_stats"] = stats
        return str(data["outcome"]), data
    finally:
        shutil.rmtree(sub_dir, ignore_errors=True)


def _run_phase_monitored(
    cmd: list[str],
    scratch_dirs: list[str],
    cleanup_on_breach: list[str],
    log_root: str,
    memory_limit: int = harness_run.MEMORY_LIMIT_BYTES,
    scratch_limit: int = harness_run.SCRATCH_LIMIT_BYTES,
    timeout_s: float = 120.0,
) -> tuple[dict[str, Any], bytes, bytes]:
    log_dir = tempfile.mkdtemp(prefix="mphase-", dir=log_root)
    out_p = os.path.join(log_dir, "stdout.bin")
    err_p = os.path.join(log_dir, "stderr.bin")
    try:
        stats = harness_run.run_monitored_command(
            cmd,
            stdout_path=out_p,
            stderr_path=err_p,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[*cleanup_on_breach, log_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        out_b = open(out_p, "rb").read() if os.path.isfile(out_p) else b""
        err_b = open(err_p, "rb").read() if os.path.isfile(err_p) else b""
        return stats, out_b, err_b
    finally:
        shutil.rmtree(log_dir, ignore_errors=True)


def run_harness_mutant(
    repo_root: str,
    entry: dict[str, Any],
    approved_root: str,
    base_scratch: str,
    memory_limit: int = harness_run.MEMORY_LIMIT_BYTES,
    scratch_limit: int = harness_run.SCRATCH_LIMIT_BYTES,
) -> dict[str, Any]:
    mid = entry["id"]
    m_dir = tempfile.mkdtemp(prefix=f"{mid}-", dir=base_scratch)
    scratch_dirs = harness_run._all_scratch_dirs(repo_root, base_scratch)
    phase_stats: dict[str, dict[str, Any] | None] = {}
    try:
        clean_repo = os.path.join(m_dir, "clean_repo")
        patched_harness_root = os.path.join(m_dir, "patched_harness_root")
        edited_repo = os.path.join(m_dir, "edited_repo")
        patch_path = os.path.join(repo_root, entry["patch"])
        if not os.path.isfile(patch_path):
            return {"id": mid, "caught": False, "error": f"missing patch: {entry['patch']}", "phase_stats": phase_stats}

        # Supervised phase 1: source copying (and edited repo build for M03).
        setup_code = (
            "import json, os, shutil, sys\n"
            f"sys.path.insert(0, {HARNESS_DIR!r})\n"
            "import run as hr\n"
            f"repo_root = {repo_root!r}\n"
            f"clean_repo = {clean_repo!r}\n"
            f"patched_root = {patched_harness_root!r}\n"
            f"subdirs = {REPO_SUBDIRS!r}\n"
            "for sub in subdirs:\n"
            "    s = os.path.join(repo_root, sub)\n"
            "    d = os.path.join(clean_repo, sub)\n"
            "    if os.path.isdir(s): shutil.copytree(s, d)\n"
            "shutil.copytree(os.path.join(repo_root, 'tests', 'harness'), os.path.join(patched_root, 'tests', 'harness'))\n"
            f"if {bool(entry.get('edited_repo_control'))!r}:\n"
            f"    ctrl_case_path = os.path.join(clean_repo, {entry['detector']!r})\n"
            "    ctrl_case = json.loads(open(ctrl_case_path, 'rb').read().decode('utf-8'))\n"
            f"    hr._build_altered_approval_repo(clean_repo, os.path.dirname(ctrl_case_path), ctrl_case, {edited_repo!r})\n"
        )
        st_setup, _so, se = _run_phase_monitored(
            [PY, "-I", "-B", "-c", setup_code],
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[m_dir],
            log_root=base_scratch,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=120.0,
        )
        phase_stats["mutant_setup"] = st_setup
        if st_setup["breach_stage"] is not None:
            return {
                "id": mid, "caught": False,
                "error": f"setup breach {st_setup['breach_stage']}: {st_setup['breach_detail']}",
                "phase_stats": phase_stats,
                "aggregate_stats": harness_run._aggregate_phase_stats(phase_stats),
            }
        if st_setup["terminated_by_signal"] or st_setup["exit_code"] != 0:
            return {
                "id": mid, "caught": False,
                "error": f"setup failed rc={st_setup['exit_code']}: {se.decode('utf-8', 'replace')}",
                "phase_stats": phase_stats,
                "aggregate_stats": harness_run._aggregate_phase_stats(phase_stats),
            }

        # Supervised phase 2: apply patch.
        st_patch, po, pe = _run_phase_monitored(
            ["patch", "-p1", "-d", patched_harness_root, "-i", patch_path],
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[m_dir],
            log_root=base_scratch,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=30.0,
        )
        phase_stats["mutant_patch"] = st_patch
        if st_patch["breach_stage"] is not None or st_patch["terminated_by_signal"] or st_patch["exit_code"] != 0:
            return {
                "id": mid, "caught": False,
                "error": f"patch failed: {st_patch['breach_stage'] or st_patch['exit_code']} {po.decode('utf-8', 'replace')} {pe.decode('utf-8', 'replace')}",
                "phase_stats": phase_stats,
                "aggregate_stats": harness_run._aggregate_phase_stats(phase_stats),
            }

        # Supervised phase 3: compile check (no __pycache__ left behind).
        patched_file = os.path.join(patched_harness_root, entry["file"])
        pyc_out = os.path.join(m_dir, "check.pyc")
        compile_code = f"import py_compile; py_compile.compile({patched_file!r}, cfile={pyc_out!r}, doraise=True)"
        st_comp, _co, ce = _run_phase_monitored(
            [PY, "-I", "-B", "-c", compile_code],
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[m_dir],
            log_root=base_scratch,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=30.0,
        )
        phase_stats["mutant_compile"] = st_comp
        if st_comp["breach_stage"] is not None or st_comp["terminated_by_signal"] or st_comp["exit_code"] != 0:
            return {
                "id": mid, "caught": False,
                "error": f"compile failed: {st_comp['breach_stage'] or st_comp['exit_code']} {ce.decode('utf-8', 'replace')}",
                "phase_stats": phase_stats,
                "aggregate_stats": harness_run._aggregate_phase_stats(phase_stats),
            }

        unmod_run_py = os.path.join(clean_repo, "tests", "harness", "run.py")
        patched_run_py = os.path.join(patched_harness_root, "tests", "harness", "run.py")
        golden_case = os.path.join(clean_repo, "tests", "fixtures", "curated", "golden-v1", "case.json")

        if entry["detector_kind"] == "selftest":
            r1, d1 = _run_harness_case_subprocess(unmod_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False, scratch_dirs, memory_limit, scratch_limit)
            r2, d2 = _run_m04_selftest(os.path.join(clean_repo, "tests", "harness"), m_dir, scratch_dirs, memory_limit, scratch_limit)
            r3, d3 = _run_harness_case_subprocess(patched_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False, scratch_dirs, memory_limit, scratch_limit)
            r4, d4 = _run_m04_selftest(os.path.join(patched_harness_root, "tests", "harness"), m_dir, scratch_dirs, memory_limit, scratch_limit)
        else:
            detector_tree = edited_repo if entry.get("edited_repo_control") else clean_repo
            det_case_path = os.path.join(detector_tree, entry["detector"])
            # 4 exact runs per Brief §9.4
            r1, d1 = _run_harness_case_subprocess(unmod_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False, scratch_dirs, memory_limit, scratch_limit)
            r2, d2 = _run_harness_case_subprocess(unmod_run_py, detector_tree, det_case_path, approved_root, m_dir, "A", True, scratch_dirs, memory_limit, scratch_limit)
            r3, d3 = _run_harness_case_subprocess(patched_run_py, clean_repo, golden_case, approved_root, m_dir, "A", False, scratch_dirs, memory_limit, scratch_limit)
            r4, d4 = _run_harness_case_subprocess(patched_run_py, detector_tree, det_case_path, approved_root, m_dir, "A", True, scratch_dirs, memory_limit, scratch_limit)

        phase_stats["run1_unmod_golden_v1"] = d1.get("monitor_stats")
        phase_stats["run2_unmod_detector"] = d2.get("monitor_stats")
        phase_stats["run3_patched_golden_v1"] = d3.get("monitor_stats")
        phase_stats["run4_patched_detector"] = d4.get("monitor_stats")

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
            "phase_stats": phase_stats,
            "aggregate_stats": harness_run._aggregate_phase_stats(phase_stats),
        }
    finally:
        shutil.rmtree(m_dir, ignore_errors=True)


def required_mutants(repo_root: str, gate: str) -> list[str]:
    """The mutant IDs that the approved coverage table requires by `gate`.

    The Go and Rust maps are not approved files, so they cannot say what is complete.
    """
    with open(os.path.join(repo_root, "tests", "approved", "COVERAGE.json"), "rb") as f:
        entries = json.load(f)["entries"]
    order = harness_run.GATE_ORDER
    return sorted(e["id"].removeprefix("V15/") for e in entries
                  if e["id"].startswith("V15/") and order[e["production_gate"]] <= order[gate])


def _run_clean_rerun(repo_root: str, gate: str, approved_root: str, scratch_root: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    env = dict(os.environ)
    env["APPROVED_ROOT"] = approved_root
    if gate != "A":
        # From Gate B on, `verify` also runs cases of later gates and so cannot pass.
        # gate_report.py runs the same commands and judges only what is due.
        script = os.path.join(repo_root, "tests", "harness", "gate_report.py")
        done = subprocess.run(
            [PY, "-I", "-B", script, "--repo-root", repo_root, "--gate", gate],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, check=False,
        )
        report = json.loads(done.stdout) if done.stdout else {"stderr": done.stderr.decode("utf-8", "replace")[-500:]}
        failed = None if "cases" not in report else len(report["cases"]["due_failed"])
        return {"gate_report": {**report.get("resources", {}), "exit_code": done.returncode,
                                "breach_stage": None, "failed": failed, "report": report}}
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


def rerun_passed(phase: dict[str, Any], gate: str) -> bool:
    """One part of the clean rerun. A missing count or verdict is a failure, not a zero.

    A gate report must be for this gate, with nothing left out except the mutants.
    """
    if phase["exit_code"] != 0 or phase["breach_stage"] is not None or phase["failed"] != 0:
        return False
    if "report" not in phase:
        return True
    report = phase["report"]
    return report.get("ok") is True and report.get("gate") == gate and report.get("not_run") == ["mutants"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mutants.py", description="NetworkPulse M1 mutation runner")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--gate", required=True)
    args = parser.parse_args(argv)

    repo_root = os.path.abspath(args.repo_root)
    if args.gate not in harness_run.GATE_ORDER:
        sys.stderr.write("rejected:SETUP invalid GATE\n")
        return 4
    approved_root = os.environ.get("APPROVED_ROOT")
    # Rule 1: full preflight on unmodified harness with original APPROVED_ROOT.
    try:
        _pf, preflight_stats = harness_run._run_preflight_monitored(repo_root, approved_root)
    except harness_run.HarnessRejection as rej:
        sys.stderr.write(f"rejected:{rej.stage} {rej.detail}\n")
        return 4 if rej.stage == "SETUP" else 1
    assert approved_root is not None

    map_path = os.path.join(repo_root, "tests", "mutants", "harness", "map.json")
    with open(map_path, "rb") as f:
        m_map = json.loads(f.read().decode("utf-8"))

    base_scratch = os.path.join(repo_root, "build", "mutants-scratch")
    os.makedirs(base_scratch, exist_ok=True)
    results: list[dict[str, Any]] = []
    all_phases: dict[str, dict[str, Any] | None] = {"preflight": preflight_stats}
    all_caught = True
    try:
        for entry in m_map["mutants"]:
            if entry.get("gate") != "A":
                continue
            res = run_harness_mutant(repo_root, entry, approved_root, base_scratch)
            results.append(res)
            for pk, pv in (res.get("phase_stats") or {}).items():
                all_phases[f"{res['id']}.{pk}"] = pv
            if not res.get("caught"):
                all_caught = False
        if args.gate != "A":
            due = lambda g: g != "A" and harness_run.GATE_ORDER[g] <= harness_run.GATE_ORDER[args.gate]
            prod_results, prod_stats = production_mutants.run_production_mutants(
                repo_root, due, approved_root, base_scratch
            )
            results.extend(prod_results)
            all_phases.update(prod_stats)
            all_caught = all_caught and all(r["caught"] for r in prod_results)
        clean_rerun = _run_clean_rerun(repo_root, args.gate, approved_root, base_scratch)
        clean_ok = bool(clean_rerun)
        for k, v in clean_rerun.items():
            all_phases[f"clean_rerun.{k}"] = v
            clean_ok = clean_ok and rerun_passed(v, args.gate)
    finally:
        shutil.rmtree(base_scratch, ignore_errors=True)

    required = required_mutants(repo_root, args.gate)
    complete = sorted(r["id"] for r in results) == required
    summary = {
        "gate": args.gate,
        "required_mutants": required,
        "complete": complete,
        "total_mutants": len(results),
        "caught": sum(1 for r in results if r.get("caught")),
        "preflight_stats": preflight_stats,
        "aggregate_stats": harness_run._aggregate_phase_stats(all_phases),
        "mutants": results,
        "clean_rerun": clean_rerun,
    }
    sys.stdout.write(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return 0 if (complete and all_caught and clean_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
