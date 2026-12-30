#!/usr/bin/env python3
"""Independent verification harness for NetworkPulse M1.

Implements approval-root preflight (§4.2), case modes (§6.4–§6.5),
libproc + /usr/bin/time -l resource monitoring (§10.2), coverage checking (§9.1),
and guarded command execution for Make targets.
"""

from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

# Python -I does not add the script directory to sys.path (Brief §6.8).
HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if HARNESS_DIR not in sys.path:
    sys.path.insert(0, HARNESS_DIR)

import compare  # noqa: E402

PYTHON_BIN = "/opt/homebrew/bin/python3.14"
MEMORY_LIMIT_BYTES = 4 * 1024 * 1024 * 1024       # 4 GiB
SCRATCH_LIMIT_BYTES = 2 * 1024 * 1024 * 1024      # 2 GiB
STDOUT_CAP_BYTES = 256 * 1024 * 1024              # 256 MiB
STDERR_CAP_BYTES = 64 * 1024                      # 64 KiB
PREFLIGHT_MIN_AVAIL_MEM = 8 * 1024 * 1024 * 1024  # 8 GiB
PREFLIGHT_MIN_FREE_DISK = 5 * 1024 * 1024 * 1024  # 5 GiB

VALID_MODES = frozenset({"evaluator_result", "generator_output", "cli_non_result", "harness_rejection"})
VALID_GATES = ("A", "B", "C", "D")
GATE_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3}

REJECTION_STAGES = (
    "APPROVAL_ROOT",
    "FINGERPRINT",
    "NAMESPACE_BINDING",
    "SETUP",
    "RESOURCE_BUDGET",
    "PROCESS",
    "RESULT_SYNTAX",
    "RESULT_MISMATCH",
)

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
TIME_MAX_RSS_RE = re.compile(r"^\s*(\d+)\s+maximum resident set size\b", re.MULTILINE)
TIME_REAL_RE = re.compile(r"^\s*([0-9.]+)\s+real\b", re.MULTILINE)


class MeasurementError(RuntimeError):
    """Raised when a required measurement of a live monitored process fails."""


class HarnessRejection(Exception):
    """Raised when preflight or a case check rejects at a named stage."""

    def __init__(self, stage: str, detail: str, phase_stats: dict[str, Any] | None = None) -> None:
        super().__init__(f"{stage}: {detail}")
        self.stage = stage
        self.detail = detail
        self.phase_stats = phase_stats


# --- macOS libproc RSS monitor (works inside sandbox where `ps` is blocked) ---

_PROC_PIDTBSDINFO = 3
_PROC_PIDTBSDINFO_SIZE = 136
_PBI_PPID_OFFSET = 16
_PBI_PGID_OFFSET = 100
_PBI_START_TVSEC_OFFSET = 120
_PBI_START_TVUSEC_OFFSET = 128

_PROC_PIDTASKINFO = 4
_PROC_PGRP_ONLY = 2


class _ProcTaskInfo(ctypes.Structure):
    _fields_ = [
        ("pti_virtual_size", ctypes.c_uint64),
        ("pti_resident_size", ctypes.c_uint64),
        ("pti_total_user", ctypes.c_uint64),
        ("pti_total_system", ctypes.c_uint64),
        ("pti_threads_user", ctypes.c_uint64),
        ("pti_threads_system", ctypes.c_uint64),
        ("pti_policy", ctypes.c_int32),
        ("pti_faults", ctypes.c_int32),
        ("pti_pageins", ctypes.c_int32),
        ("pti_cow_faults", ctypes.c_int32),
        ("pti_messages_sent", ctypes.c_int32),
        ("pti_messages_received", ctypes.c_int32),
        ("pti_syscalls_mach", ctypes.c_int32),
        ("pti_syscalls_unix", ctypes.c_int32),
        ("pti_csw", ctypes.c_int32),
        ("pti_threadnum", ctypes.c_int32),
        ("pti_numrunning", ctypes.c_int32),
        ("pti_priority", ctypes.c_int32),
    ]


_LIBPROC: Any = None
try:
    _lp = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    _lp.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
    _lp.proc_pidinfo.restype = ctypes.c_int
    _lp.proc_listchildpids.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    _lp.proc_listchildpids.restype = ctypes.c_int
    _lp.proc_listpids.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_int]
    _lp.proc_listpids.restype = ctypes.c_int
    _LIBPROC = _lp
except OSError:
    _LIBPROC = None


def pid_rss_bytes(pid: int) -> int | None:
    """Return RSS bytes for pid, None if genuinely exited/zombie (ESRCH), or raise MeasurementError."""
    if _LIBPROC is None:
        raise MeasurementError("required libproc RSS measurement unavailable")
    if pid <= 0:
        raise MeasurementError(f"invalid pid for RSS measurement: {pid}")
    info = _ProcTaskInfo()
    sz = ctypes.sizeof(info)
    ctypes.set_errno(0)
    ret = _LIBPROC.proc_pidinfo(pid, _PROC_PIDTASKINFO, 0, ctypes.byref(info), sz)
    if ret == sz:
        return int(info.pti_resident_size)
    err = ctypes.get_errno()
    # Self is unconditionally live; any failure measuring it is an explicit measurement error.
    if pid == os.getpid():
        raise MeasurementError(f"live self RSS measurement failed (pid={pid}, ret={ret}, errno={err})")
    # On macOS arm64, libproc returns ret=0 with errno=ESRCH for exited and unreaped zombie PIDs.
    if err == errno.ESRCH:
        return None
    raise MeasurementError(f"live process RSS measurement failed (pid={pid}, ret={ret}, errno={err})")


def pid_bsdinfo(pid: int) -> tuple[int, int, int, int] | None:
    """Return (ppid, pgid, start_tvsec, start_tvusec) for pid, None if ESRCH (exited/zombie),
    or raise MeasurementError when metadata lookup fails for a live process.
    """
    if _LIBPROC is None:
        raise MeasurementError("required libproc metadata lookup unavailable")
    if pid <= 0:
        raise MeasurementError(f"invalid pid for metadata lookup: {pid}")
    buf = (ctypes.c_uint8 * _PROC_PIDTBSDINFO_SIZE)()
    ctypes.set_errno(0)
    ret = _LIBPROC.proc_pidinfo(pid, _PROC_PIDTBSDINFO, 0, buf, _PROC_PIDTBSDINFO_SIZE)
    if ret == _PROC_PIDTBSDINFO_SIZE:
        raw = bytes(buf)
        ppid = struct.unpack_from("<I", raw, _PBI_PPID_OFFSET)[0]
        pgid = struct.unpack_from("<I", raw, _PBI_PGID_OFFSET)[0]
        sec = struct.unpack_from("<Q", raw, _PBI_START_TVSEC_OFFSET)[0]
        usec = struct.unpack_from("<Q", raw, _PBI_START_TVUSEC_OFFSET)[0]
        return (int(ppid), int(pgid), int(sec), int(usec))
    err = ctypes.get_errno()
    if pid != os.getpid() and err == errno.ESRCH:
        return None
    raise MeasurementError(f"live process metadata lookup failed (pid={pid}, ret={ret}, errno={err})")


def pid_start_time(pid: int) -> tuple[int, int] | None:
    info = pid_bsdinfo(pid)
    if info is None:
        return None
    return (info[2], info[3])


def _ancestor_and_self_pids() -> set[int]:
    """Return self, parent, and ancestor PIDs up to PID 1 (never signal these)."""
    protected = {os.getpid(), os.getppid()}
    cur = os.getppid()
    for _ in range(64):
        if cur <= 1:
            break
        try:
            info = pid_bsdinfo(cur)
        except MeasurementError:
            break
        if info is None:
            break
        ppid = info[0]
        if ppid <= 0 or ppid in protected:
            break
        protected.add(ppid)
        cur = ppid
    return protected


def collect_owned_descendants(child_root_pid: int, owned_pgid: int) -> dict[int, tuple[int, int]]:
    """Collect ONLY the owned child session (started with start_new_session=True)
    and its verified recursive descendants, mapped to (start_tvsec, start_tvusec).

    Confirmed exited/zombie PIDs (errno=ESRCH) are excluded cleanly. Live PIDs whose
    metadata lookup fails raise MeasurementError (never silently dropped). Partial
    verified siblings are attached to exc.verified_partial for safe termination.
    Never inspects or returns the caller's PID, parent, or caller's process group.
    """
    if _LIBPROC is None:
        raise MeasurementError("required libproc process discovery unavailable")
    if child_root_pid <= 0:
        return {}
    caller_pgrp = os.getpgrp()
    protected = _ancestor_and_self_pids()
    seen: set[int] = set()
    stack = [child_root_pid]
    buf = (ctypes.c_int * 4096)()
    while stack:
        cur = stack.pop()
        if cur <= 0 or cur in seen or cur in protected:
            continue
        seen.add(cur)
        # proc_listchildpids returns PID count (not byte count); <0 or (0 with nonzero errno) indicates failure.
        ctypes.set_errno(0)
        count = _LIBPROC.proc_listchildpids(cur, buf, ctypes.sizeof(buf))
        err = ctypes.get_errno()
        if count < 0 or (count == 0 and err != 0):
            if err != errno.ESRCH:
                raise MeasurementError(f"proc_listchildpids failed (pid={cur}, ret={count}, errno={err})")
            continue
        for i in range(count):
            cp = int(buf[i])
            if cp > 0 and cp not in seen and cp not in protected:
                stack.append(cp)
    if owned_pgid > 0 and owned_pgid != caller_pgrp and owned_pgid not in protected:
        # proc_listpids returns byte count; (0 with nonzero errno, e.g. ENOMEM) indicates failure.
        ctypes.set_errno(0)
        nbytes = _LIBPROC.proc_listpids(_PROC_PGRP_ONLY, owned_pgid, buf, ctypes.sizeof(buf))
        err = ctypes.get_errno()
        if nbytes < 0 or (nbytes == 0 and err != 0):
            if err != errno.ESRCH:
                raise MeasurementError(f"proc_listpids failed (pgid={owned_pgid}, ret={nbytes}, errno={err})")
        else:
            for i in range(nbytes // ctypes.sizeof(ctypes.c_int)):
                cp = int(buf[i])
                if cp > 0 and cp not in protected:
                    seen.add(cp)
    verified: dict[int, tuple[int, int]] = {}
    for p in seen:
        try:
            st = pid_start_time(p)
        except MeasurementError as exc:
            exc.verified_partial = verified  # type: ignore[attr-defined]
            raise
        if st is not None:
            verified[p] = st
    return verified


def measure_rss_scope(
    owned_pids: set[int],
    include_self_rss: bool = True,
    extra_measure_pids: list[int] | None = None,
) -> int:
    """Measure RSS strictly over owned child descendants plus self / named orchestrators.

    Raises MeasurementError if libproc is unavailable or a live monitored process
    cannot be measured. Never silently substitutes zero for a live measurement failure.
    Measurement scope is strictly separate from termination scope.
    """
    if _LIBPROC is None:
        raise MeasurementError("required libproc RSS measurement unavailable")
    scope: set[int] = set(owned_pids)
    if include_self_rss:
        scope.add(os.getpid())
    if extra_measure_pids:
        for ep in extra_measure_pids:
            if ep > 0:
                scope.add(ep)
    total = 0
    self_pid = os.getpid()
    for p in scope:
        val = pid_rss_bytes(p)
        if val is None:
            if p == self_pid:
                raise MeasurementError("live self RSS measurement returned None")
            continue
        total += val
    return total


def dir_logical_bytes(paths: list[str]) -> int:
    """Sum logical file sizes (st_size, including sparse files) without following symlinks."""
    total = 0
    visited_files: set[tuple[int, int]] = set()
    for p in paths:
        if not os.path.exists(p) and not os.path.islink(p):
            continue
        if os.path.islink(p):
            continue
        if os.path.isfile(p):
            try:
                st = os.lstat(p)
                key = (st.st_dev, st.st_ino)
                if key not in visited_files:
                    visited_files.add(key)
                    total += st.st_size
            except OSError:
                pass
            continue
        for dirpath, _dirnames, filenames in os.walk(p, followlinks=False):
            for name in filenames:
                fp = os.path.join(dirpath, name)
                try:
                    st = os.lstat(fp)
                    if not os.path.islink(fp):
                        key = (st.st_dev, st.st_ino)
                        if key not in visited_files:
                            visited_files.add(key)
                            total += st.st_size
                except OSError:
                    pass
    return total


def available_memory_bytes() -> int | None:
    """Read approximate reclaimable/free memory on macOS via vm_stat."""
    try:
        out = subprocess.check_output(["vm_stat"], text=True, stderr=subprocess.DEVNULL)
        m_ps = re.search(r"page size of (\d+) bytes", out)
        if not m_ps:
            return None
        ps = int(m_ps.group(1))
        vals: dict[str, int] = {}
        for line in out.splitlines():
            m = re.match(r"(.+?):\s+(\d+)\.", line)
            if m:
                vals[m.group(1).strip()] = int(m.group(2))
        pages = vals.get("Pages free", 0) + vals.get("Pages inactive", 0) + vals.get("Pages speculative", 0)
        return pages * ps
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def free_disk_bytes(path: str) -> int:
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize


def _kill_owned_tree(owned_pgid: int, owned_pid_starts: dict[int, tuple[int, int]]) -> None:
    """Terminate ONLY the owned child session and verified descendant PIDs.

    Refuses to signal self, parent, any ancestor, the caller's process group,
    or any PID whose start time no longer matches (PID reuse guard).
    """
    caller_pgrp = os.getpgrp()
    protected = _ancestor_and_self_pids()
    safe_pgid = owned_pgid if (owned_pgid > 0 and owned_pgid != caller_pgrp and owned_pgid not in protected) else 0

    def _verified_targets() -> list[int]:
        targets: list[int] = []
        for p, start_ts in owned_pid_starts.items():
            if p <= 0 or p in protected:
                continue
            try:
                cur_ts = pid_start_time(p)
            except MeasurementError:
                # Never send an individual signal to an unverified or potentially reused PID.
                continue
            if cur_ts is not None and cur_ts == start_ts:
                targets.append(p)
        return targets

    if safe_pgid:
        try:
            os.killpg(safe_pgid, signal.SIGTERM)
        except OSError:
            pass
    for p in _verified_targets():
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass
    time.sleep(0.15)
    if safe_pgid:
        try:
            os.killpg(safe_pgid, signal.SIGKILL)
        except OSError:
            pass
    for p in _verified_targets():
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass


def _parse_time_file(path: str) -> tuple[int | None, float | None]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return None, None
    m_rss = TIME_MAX_RSS_RE.search(txt)
    m_real = TIME_REAL_RE.search(txt)
    rss = int(m_rss.group(1)) if m_rss else None
    real = float(m_real.group(1)) if m_real else None
    return rss, real


def _remove_scratch_paths(paths: list[str]) -> None:
    for p in paths:
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.exists(p) or os.path.islink(p):
                os.unlink(p)
        except OSError:
            pass


def run_monitored_command(
    cmd: list[str],
    stdout_path: str | None,
    stderr_path: str,
    scratch_dirs: list[str],
    cleanup_on_breach: list[str] | None = None,
    cwd: str | None = None,
    env: dict[str, str] | None = None,
    memory_limit: int = MEMORY_LIMIT_BYTES,
    scratch_limit: int = SCRATCH_LIMIT_BYTES,
    stdout_cap: int = STDOUT_CAP_BYTES,
    stderr_cap: int = STDERR_CAP_BYTES,
    timeout_s: float = 300.0,
    poll_interval_s: float = 0.02,
    pipe_mode: str | None = None,
    midway_read_bytes: int = 1024,
    include_self_rss: bool = True,
) -> dict[str, Any]:
    """Run cmd wrapped in /usr/bin/time -l while monitoring tree RSS, scratch, and caps.

    pipe_mode:
      None          - capture stdout to stdout_path (capped at stdout_cap)
      "closed_pipe" - pass write end of a pipe whose read end is closed before exec
      "midway_pipe" - read midway_read_bytes then close read end while child writes
    """
    os.makedirs(os.path.dirname(os.path.abspath(stderr_path)), exist_ok=True)
    time_fd, time_path = tempfile.mkstemp(prefix=".np-time-", dir=os.path.dirname(os.path.abspath(stderr_path)))
    os.close(time_fd)

    if _LIBPROC is None:
        os.unlink(time_path)
        if cleanup_on_breach:
            _remove_scratch_paths(cleanup_on_breach)
        return {
            "exit_code": 4,
            "terminated_by_signal": False,
            "breach_stage": "SETUP",
            "breach_detail": "required libproc RSS measurement unavailable",
            "peak_tree_rss_bytes": None,
            "time_max_rss_bytes": None,
            "peak_scratch_bytes": dir_logical_bytes(scratch_dirs),
            "elapsed_s": 0.0,
            "midway_bytes_read": None,
            "midway_prefix_bytes": None,
            "monitored_scope": {
                "mechanism": "run_monitored_command",
                "include_self_rss": include_self_rss,
                "scratch_dirs": list(scratch_dirs),
            },
            "cleanup_performed": bool(cleanup_on_breach),
        }

    # Check executable exists before invoking /usr/bin/time + sh.
    if not cmd:
        os.unlink(time_path)
        raise HarnessRejection("SETUP", "empty command")

    wrapped = [
        "/usr/bin/time",
        "-l",
        "sh",
        "-c",
        'err="$1"; shift; exec "$@" 2>"$err"',
        "_",
        stderr_path,
        *cmd,
    ]

    r_fd: int | None = None
    w_fd: int | None = None
    stdout_file_obj = None
    reader_thread: threading.Thread | None = None
    midway_bytes_read = [0]
    midway_prefix = bytearray()

    if pipe_mode is None:
        if stdout_path is None:
            os.unlink(time_path)
            raise HarnessRejection("SETUP", "stdout_path required when pipe_mode is None")
        os.makedirs(os.path.dirname(os.path.abspath(stdout_path)), exist_ok=True)
        stdout_file_obj = open(stdout_path, "wb")
        stdout_arg: Any = stdout_file_obj
    elif pipe_mode == "closed_pipe":
        r_fd, w_fd = os.pipe()
        os.close(r_fd)
        r_fd = None
        stdout_arg = w_fd
    elif pipe_mode == "midway_pipe":
        r_fd, w_fd = os.pipe()
        stdout_arg = w_fd
    else:
        os.unlink(time_path)
        raise HarnessRejection("SETUP", f"unknown pipe_mode: {pipe_mode}")

    time_file_obj = open(time_path, "wb")
    t0 = time.monotonic()
    peak_rss: int | None = None
    peak_scratch = dir_logical_bytes(scratch_dirs)
    breach_stage: str | None = None
    breach_detail = ""
    discovered_owned: dict[int, tuple[int, int]] = {}
    owned_pgid = 0
    proc: subprocess.Popen[bytes] | None = None

    # GA04-R3a: enforce initial measurement availability and resource ceilings BEFORE spawning child.
    init_err_stage: str | None = None
    init_err_detail = ""
    try:
        init_rss = measure_rss_scope(set(), include_self_rss=include_self_rss)
        peak_rss = init_rss
    except MeasurementError as exc:
        init_err_stage = "SETUP"
        init_err_detail = f"initial RSS measurement failure: {exc}"
    if init_err_stage is None and peak_rss is not None and peak_rss > memory_limit:
        init_err_stage = "RESOURCE_BUDGET"
        init_err_detail = f"initial memory {peak_rss} > limit {memory_limit}"
    if init_err_stage is None and peak_scratch > scratch_limit:
        init_err_stage = "RESOURCE_BUDGET"
        init_err_detail = f"initial scratch {peak_scratch} > limit {scratch_limit}"
    if init_err_stage is not None:
        if r_fd is not None:
            try:
                os.close(r_fd)
            except OSError:
                pass
        if w_fd is not None:
            try:
                os.close(w_fd)
            except OSError:
                pass
        if stdout_file_obj is not None:
            stdout_file_obj.close()
        time_file_obj.close()
        try:
            os.unlink(time_path)
        except OSError:
            pass
        cleanup_performed = False
        if cleanup_on_breach:
            _remove_scratch_paths(cleanup_on_breach)
            cleanup_performed = True
        return {
            "exit_code": 4 if init_err_stage == "SETUP" else 1,
            "terminated_by_signal": False,
            "breach_stage": init_err_stage,
            "breach_detail": init_err_detail,
            "peak_tree_rss_bytes": peak_rss,
            "time_max_rss_bytes": None,
            "peak_scratch_bytes": peak_scratch,
            "elapsed_s": round(time.monotonic() - t0, 4),
            "midway_bytes_read": None,
            "midway_prefix_bytes": None,
            "monitored_scope": {
                "mechanism": "run_monitored_command",
                "child_pgid": 0,
                "include_self_rss": include_self_rss,
                "scratch_dirs": list(scratch_dirs),
                "owned_pids_observed": 0,
                "prelaunch_blocked": True,
            },
            "cleanup_performed": cleanup_performed,
        }

    try:
        proc = subprocess.Popen(
            wrapped,
            stdin=subprocess.DEVNULL,
            stdout=stdout_arg,
            stderr=time_file_obj,
            cwd=cwd,
            env=env,
            start_new_session=True,
        )
        if w_fd is not None:
            os.close(w_fd)
            w_fd = None
        if pipe_mode == "midway_pipe" and r_fd is not None:
            local_r = r_fd
            r_fd = None

            def _midway_reader() -> None:
                try:
                    got = 0
                    while got < midway_read_bytes:
                        chunk = os.read(local_r, min(4096, midway_read_bytes - got))
                        if not chunk:
                            break
                        midway_prefix.extend(chunk)
                        got += len(chunk)
                    midway_bytes_read[0] = got
                finally:
                    try:
                        os.close(local_r)
                    except OSError:
                        pass

            reader_thread = threading.Thread(target=_midway_reader, daemon=True)
            reader_thread.start()

        owned_pgid = proc.pid
        assert owned_pgid != os.getpgrp(), "child must run in its own session"
        while True:
            # Termination scope: ONLY the owned child session and its verified descendants.
            try:
                owned_now = collect_owned_descendants(proc.pid, owned_pgid)
            except MeasurementError as exc:
                partial = getattr(exc, "verified_partial", None)
                if isinstance(partial, dict):
                    discovered_owned.update(partial)
                breach_stage = "SETUP"
                breach_detail = f"process metadata failure: {exc}"
                _kill_owned_tree(owned_pgid, discovered_owned)
                break
            discovered_owned.update(owned_now)
            # Measurement scope: owned descendants plus self (never caller's process group).
            try:
                cur_rss = measure_rss_scope(set(owned_now.keys()), include_self_rss=include_self_rss)
            except MeasurementError as exc:
                breach_stage = "SETUP"
                breach_detail = f"RSS measurement failure: {exc}"
                _kill_owned_tree(owned_pgid, discovered_owned)
                break
            if peak_rss is None or cur_rss > peak_rss:
                peak_rss = cur_rss

            cur_scratch = dir_logical_bytes(scratch_dirs)
            if cur_scratch > peak_scratch:
                peak_scratch = cur_scratch

            if cur_rss > memory_limit:
                breach_stage = "RESOURCE_BUDGET"
                breach_detail = f"memory {cur_rss} > limit {memory_limit}"
                _kill_owned_tree(owned_pgid, discovered_owned)
                break
            if cur_scratch > scratch_limit:
                breach_stage = "RESOURCE_BUDGET"
                breach_detail = f"scratch {cur_scratch} > limit {scratch_limit}"
                _kill_owned_tree(owned_pgid, discovered_owned)
                break

            if stdout_path is not None and pipe_mode is None:
                try:
                    if os.lstat(stdout_path).st_size > stdout_cap:
                        breach_stage = "PROCESS"
                        breach_detail = f"stdout exceeded cap {stdout_cap}"
                        _kill_owned_tree(owned_pgid, discovered_owned)
                        break
                except OSError:
                    pass

            try:
                if os.lstat(stderr_path).st_size > stderr_cap:
                    breach_stage = "PROCESS"
                    breach_detail = f"stderr exceeded cap {stderr_cap}"
                    _kill_owned_tree(owned_pgid, discovered_owned)
                    break
            except OSError:
                pass

            if (time.monotonic() - t0) > timeout_s:
                breach_stage = "PROCESS"
                breach_detail = f"timeout after {timeout_s}s"
                _kill_owned_tree(owned_pgid, discovered_owned)
                break

            if proc.poll() is not None:
                break
            time.sleep(poll_interval_s)

        rc = proc.wait(timeout=5.0)
    finally:
        if r_fd is not None:
            try:
                os.close(r_fd)
            except OSError:
                pass
        if w_fd is not None:
            try:
                os.close(w_fd)
            except OSError:
                pass
        if stdout_file_obj is not None:
            stdout_file_obj.close()
        time_file_obj.close()
        if reader_thread is not None:
            reader_thread.join(timeout=2.0)

    elapsed_wall = time.monotonic() - t0
    time_max_rss, time_real = _parse_time_file(time_path)
    try:
        os.unlink(time_path)
    except OSError:
        pass

    final_scratch = dir_logical_bytes(scratch_dirs)
    if final_scratch > peak_scratch:
        peak_scratch = final_scratch

    # Final cap checks after process exit (catches fast bursts between polls).
    if breach_stage is None:
        if final_scratch > scratch_limit:
            breach_stage = "RESOURCE_BUDGET"
            breach_detail = f"scratch {final_scratch} > limit {scratch_limit}"
        elif stdout_path is not None and pipe_mode is None:
            try:
                if os.lstat(stdout_path).st_size > stdout_cap:
                    breach_stage = "PROCESS"
                    breach_detail = f"stdout exceeded cap {stdout_cap}"
            except OSError:
                pass
        if breach_stage is None:
            try:
                if os.lstat(stderr_path).st_size > stderr_cap:
                    breach_stage = "PROCESS"
                    breach_detail = f"stderr exceeded cap {stderr_cap}"
            except OSError:
                pass

    cleanup_performed = False
    if breach_stage is not None and cleanup_on_breach:
        _remove_scratch_paths(cleanup_on_breach)
        cleanup_performed = True

    # /usr/bin/time -l reports 128+sig when a child is terminated by a signal.
    terminated_by_signal = rc < 0 or rc >= 128
    # Fail visibly if a normal (non-breach, non-signal) run lacks /usr/bin/time -l peak RSS.
    if breach_stage is None and not terminated_by_signal and time_max_rss is None:
        breach_stage = "SETUP"
        breach_detail = "required /usr/bin/time -l peak RSS measurement unavailable"
    if breach_stage is None and not terminated_by_signal and peak_rss is None:
        breach_stage = "SETUP"
        breach_detail = "required libproc peak tree RSS measurement unavailable"
    return {
        "exit_code": rc,
        "terminated_by_signal": terminated_by_signal,
        "breach_stage": breach_stage,
        "breach_detail": breach_detail,
        "peak_tree_rss_bytes": peak_rss if _LIBPROC is not None else None,
        "time_max_rss_bytes": time_max_rss,
        "peak_scratch_bytes": peak_scratch,
        "elapsed_s": time_real if time_real is not None else round(elapsed_wall, 4),
        "midway_bytes_read": midway_bytes_read[0] if pipe_mode == "midway_pipe" else None,
        "midway_prefix_bytes": bytes(midway_prefix) if pipe_mode == "midway_pipe" else None,
        "monitored_scope": {
            "mechanism": "run_monitored_command",
            "child_pgid": owned_pgid,
            "include_self_rss": include_self_rss,
            "scratch_dirs": list(scratch_dirs),
            "owned_pids_observed": len(discovered_owned),
        },
        "cleanup_performed": cleanup_performed,
    }


# --- Hashing & Preflight (§4.2) ---

def sha256_file(path: str) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def parse_fingerprints_table(table_path: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    with open(table_path, "rb") as f:
        raw_lines = f.read().splitlines()
    for raw in raw_lines:
        if not raw:
            continue
        try:
            line = raw.decode("utf-8", "strict")
        except UnicodeDecodeError as exc:
            raise HarnessRejection("FINGERPRINT", "non-UTF-8 fingerprint line") from exc
        if "  " not in line:
            raise HarnessRejection("FINGERPRINT", "malformed fingerprint line")
        digest, relpath = line.split("  ", 1)
        if not HEX64_RE.fullmatch(digest):
            raise HarnessRejection("FINGERPRINT", f"invalid digest for {relpath}")
        if os.path.isabs(relpath) or ".." in relpath.split("/") or relpath.startswith("./"):
            raise HarnessRejection("FINGERPRINT", f"unsafe path in fingerprint table: {relpath}")
        if relpath == "tests/approved/FINGERPRINTS.sha256":
            raise HarnessRejection("FINGERPRINT", "fingerprint table must not list itself")
        if relpath in entries:
            raise HarnessRejection("FINGERPRINT", f"duplicate fingerprint entry: {relpath}")
        entries[relpath] = digest
    return entries


def run_preflight(repo_root: str, approved_root: str | None) -> tuple[dict[str, str], dict[str, Any], dict[str, Any]]:
    """Full 4-step preflight per Brief §4.2."""
    # Step 1: require APPROVED_ROOT
    if not approved_root:
        raise HarnessRejection("SETUP", "APPROVED_ROOT is missing or empty")

    fp_path = os.path.join(repo_root, "tests", "approved", "FINGERPRINTS.sha256")
    if not os.path.isfile(fp_path):
        raise HarnessRejection("SETUP", "missing tests/approved/FINGERPRINTS.sha256")

    # Step 2: hash FINGERPRINTS.sha256 and compare with APPROVED_ROOT
    # Mutant M03 anchor: approval root check
    actual_root, _ = sha256_file(fp_path)
    if actual_root != approved_root:
        raise HarnessRejection(
            "APPROVAL_ROOT",
            f"root digest mismatch: got {actual_root}, expected {approved_root}",
        )

    # Step 3: verify every listed file AND reject unlisted files in tests/fixtures/ or tests/approved/
    fp_table = parse_fingerprints_table(fp_path)
    for relpath, expected_sha in fp_table.items():
        full = os.path.join(repo_root, relpath)
        if os.path.islink(full) or not os.path.isfile(full):
            raise HarnessRejection("FINGERPRINT", f"missing listed file: {relpath}")
        got_sha, _ = sha256_file(full)
        if got_sha != expected_sha:
            raise HarnessRejection("FINGERPRINT", f"hash mismatch: {relpath}")

    for sub in ("tests/fixtures", "tests/approved"):
        base = os.path.join(repo_root, sub)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirnames, filenames in os.walk(base):
            for fname in filenames:
                full = os.path.join(dirpath, fname)
                rel = os.path.relpath(full, repo_root).replace(os.sep, "/")
                if rel == "tests/approved/FINGERPRINTS.sha256":
                    continue
                if rel not in fp_table:
                    raise HarnessRejection("FINGERPRINT", f"unlisted file: {rel}")

    # Step 4: only now read approved metadata JSON files
    recipe_fp_path = os.path.join(repo_root, "tests", "approved", "RECIPE_FINGERPRINTS.json")
    ns_path = os.path.join(repo_root, "tests", "approved", "namespace_bindings.json")
    recipe_fps: dict[str, Any] = {}
    bindings: dict[str, Any] = {}
    if os.path.isfile(recipe_fp_path):
        with open(recipe_fp_path, "rb") as f:
            recipe_fps = compare.parse_strict_json(f.read())
    if os.path.isfile(ns_path):
        with open(ns_path, "rb") as f:
            bindings = compare.parse_strict_json(f.read())
    return fp_table, recipe_fps, bindings


def check_case_fingerprints(
    repo_root: str,
    case_dir: str,
    case: dict[str, Any],
    fp_table: dict[str, str],
) -> None:
    """Compare the case's committed files against their target fingerprint entry (§4.2, §6.5 step 2)."""
    # Mutant M01 anchor: case fingerprint comparison
    checks = case.get("fingerprint_checks")
    if checks is None:
        files = case.get("files", {})
        checks = {name: os.path.relpath(os.path.join(case_dir, rel), repo_root).replace(os.sep, "/") for name, rel in files.items()}
    for name, ref_relpath in checks.items():
        if ref_relpath not in fp_table:
            raise HarnessRejection("FINGERPRINT", f"reference path not pinned: {ref_relpath}")
        if name not in case.get("files", {}):
            raise HarnessRejection("SETUP", f"case missing file mapping for {name}")
        full = os.path.join(case_dir, case["files"][name])
        if not os.path.isfile(full):
            raise HarnessRejection("FINGERPRINT", f"missing case file: {name}")
        got_sha, _ = sha256_file(full)
        if got_sha != fp_table[ref_relpath]:
            raise HarnessRejection("FINGERPRINT", f"case file {name} does not match pinned {ref_relpath}")


def check_namespace_binding(
    manifest_path: str,
    case: dict[str, Any],
    bindings: dict[str, Any],
) -> None:
    """Compare normal-profile typed namespace tuple against namespace_bindings.json (§6.5 step 3)."""
    # Mutant M02 anchor: namespace binding check
    ns_check = case.get("namespace_check")
    if ns_check == "not_applicable":
        if not case.get("namespace_check_reason"):
            raise HarnessRejection("SETUP", "not_applicable namespace_check requires reason")
        return
    if ns_check != "required":
        raise HarnessRejection("SETUP", f"invalid namespace_check value: {ns_check!r}")
    if not os.path.isfile(manifest_path):
        raise HarnessRejection("SETUP", "manifest missing for namespace check")
    with open(manifest_path, "rb") as f:
        try:
            mf = compare.parse_strict_json(f.read(), max_depth=32)
        except compare.ResultSyntaxError as exc:
            raise HarnessRejection("NAMESPACE_BINDING", f"invalid manifest JSON: {exc}") from exc
    if not isinstance(mf, dict) or mf.get("profile") != "normal":
        raise HarnessRejection("NAMESPACE_BINDING", "expected normal profile manifest")
    gc = mf.get("generator_config")
    if not isinstance(gc, dict) or gc.get("mode") != "fixed":
        raise HarnessRejection("NAMESPACE_BINDING", "invalid generator_config or mode")
    tuple_obj = {
        "dataset_id": mf.get("dataset_id"),
        "generator_version": mf.get("generator_version"),
        "seed": mf.get("seed"),
        "base_time": mf.get("base_time"),
        "node_count": gc.get("node_count"),
        "observations_per_node": gc.get("observations_per_node"),
        "interval_us": gc.get("interval_us"),
        "region": gc.get("region"),
        "network_domain": gc.get("network_domain"),
    }
    binding_key = case.get("binding_key") or mf.get("dataset_id")
    catalog = bindings.get("bindings", bindings)
    if not isinstance(catalog, dict) or binding_key not in catalog:
        raise HarnessRejection("NAMESPACE_BINDING", f"unknown namespace binding: {binding_key!r}")
    expected_tuple = catalog[binding_key]
    ok, msg = compare.strict_equal(tuple_obj, expected_tuple)
    if not ok:
        raise HarnessRejection("NAMESPACE_BINDING", f"tuple mismatch for {binding_key}: {msg}")


def _verify_recipe_files(
    recipe_key: str,
    paths: dict[str, str],
    recipe_fps: dict[str, Any],
) -> dict[str, Any]:
    recipes_map = recipe_fps.get("recipes", recipe_fps)
    if recipe_key not in recipes_map:
        raise HarnessRejection("FINGERPRINT", f"missing recipe fingerprint entry: {recipe_key}")
    entry = recipes_map[recipe_key]
    for logical_name, fp_info in entry.items():
        if logical_name == "expected_canonical":
            continue
        if logical_name not in paths:
            raise HarnessRejection("SETUP", f"recipe did not declare path for {logical_name}")
        p = paths[logical_name]
        if fp_info.get("absent") is True:
            if os.path.exists(p):
                raise HarnessRejection("FINGERPRINT", f"expected absent file exists: {recipe_key}.{logical_name}")
            continue
        if not os.path.isfile(p):
            raise HarnessRejection("FINGERPRINT", f"missing built recipe file: {recipe_key}.{logical_name}")
        got_sha, got_size = sha256_file(p)
        if got_sha != fp_info.get("sha256") or got_size != fp_info.get("size"):
            raise HarnessRejection(
                "FINGERPRINT",
                f"recipe mismatch for {recipe_key}.{logical_name}: got ({got_sha}, {got_size})",
            )
    return entry


def _all_scratch_dirs(repo_root: str, scratch_root: str) -> list[str]:
    """Return deduplicated list of all active scratch roots (always including repo build/)."""
    candidates = [os.path.join(repo_root, "build"), scratch_root]
    out: list[str] = []
    seen: set[str] = set()
    for p in candidates:
        ap = os.path.abspath(p)
        if ap not in seen:
            seen.add(ap)
            out.append(ap)
    return out


def _aggregate_phase_stats(phases: dict[str, dict[str, Any] | None]) -> dict[str, Any]:
    """Compute aggregate peaks across all recorded phase measurement dicts."""
    peak_time_rss: int | None = None
    peak_tree_rss: int | None = None
    peak_scratch = 0
    total_elapsed = 0.0
    for st in phases.values():
        if not st:
            continue
        tr = st.get("time_max_rss_bytes")
        if tr is not None:
            peak_time_rss = tr if peak_time_rss is None else max(peak_time_rss, tr)
        rr = st.get("peak_tree_rss_bytes")
        if rr is not None:
            peak_tree_rss = rr if peak_tree_rss is None else max(peak_tree_rss, rr)
        sc = st.get("peak_scratch_bytes")
        if sc is not None and sc > peak_scratch:
            peak_scratch = sc
        el = st.get("elapsed_s")
        if el is not None:
            total_elapsed += float(el)
    return {
        "peak_time_rss_bytes": peak_time_rss,
        "peak_tree_rss_bytes": peak_tree_rss,
        "peak_scratch_bytes": peak_scratch,
        "total_elapsed_s": round(total_elapsed, 4),
    }


def _snapshot_dir_entries(path: str | None) -> set[str]:
    if not path or not os.path.isdir(path):
        return set()
    try:
        return set(os.listdir(path))
    except OSError:
        return set()


def _cleanup_new_scratch_entries(scratch_root: str | None, before: set[str], extra: list[str] | None) -> bool:
    cleaned = False
    targets: list[str] = list(extra or [])
    if scratch_root and os.path.isdir(scratch_root):
        for name in sorted(_snapshot_dir_entries(scratch_root) - before):
            targets.append(os.path.join(scratch_root, name))
    if targets:
        _remove_scratch_paths(targets)
        cleaned = True
    return cleaned


def _run_fingerprint_phase_monitored(
    spec: dict[str, Any],
    scratch_dirs: list[str],
    *,
    scratch_root: str | None = None,
    memory_limit: int = MEMORY_LIMIT_BYTES,
    scratch_limit: int = SCRATCH_LIMIT_BYTES,
    cleanup_on_breach: list[str] | None = None,
    timeout_s: float = 120.0,
    phase_stats_out: dict[str, dict[str, Any] | None] | None = None,
    phase_name: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Run fingerprint/namespace verification in a cancellable supervised child session (GA04-R3a).

    Reuses run_monitored_command so initial over-budget conditions block entry,
    sampled breaches kill the child session promptly, live measurement/metadata
    failures yield SETUP, and structured semantic rejections preserve phase evidence.
    """
    before_entries = _snapshot_dir_entries(scratch_root)
    active_scratch = scratch_root or (scratch_dirs[0] if scratch_dirs else None)
    tracked_scratch = list(scratch_dirs)
    ipc_dir: str | None = None
    try:
        if active_scratch:
            os.makedirs(active_scratch, exist_ok=True)
        ipc_dir = tempfile.mkdtemp(prefix="np-fp-ipc-", dir=active_scratch)
        ipc_abs = os.path.abspath(ipc_dir)
        if not any(ipc_abs == os.path.abspath(sd) or ipc_abs.startswith(os.path.abspath(sd) + os.sep) for sd in tracked_scratch):
            tracked_scratch.append(ipc_abs)
        spec_p = os.path.join(ipc_dir, "spec.json")
        out_p = os.path.join(ipc_dir, "result.json")
        err_p = os.path.join(ipc_dir, "stderr.txt")
        with open(spec_p, "w", encoding="utf-8") as f:
            json.dump(spec, f)
    except (OSError, TypeError, ValueError) as exc:
        if ipc_dir is not None:
            shutil.rmtree(ipc_dir, ignore_errors=True)
        raise HarnessRejection("SETUP", f"fingerprint IPC preparation failed: {exc}") from exc
    worker_code = (
        "import json, os, sys\n"
        f"sys.path.insert(0, {HARNESS_DIR!r})\n"
        "import run\n"
        f"with open({spec_p!r}, 'r', encoding='utf-8') as f:\n"
        "    spec = json.load(f)\n"
        "op = spec['op']\n"
        "try:\n"
        "    if op == 'verify_recipe':\n"
        "        res = run._verify_recipe_files(spec['recipe_name'], spec['built'], spec['recipe_fps'])\n"
        "        print(json.dumps({'ok': True, 'result': res}))\n"
        "    elif op == 'check_case':\n"
        "        run.check_case_fingerprints(spec['repo_root'], spec['case_dir'], spec['case'], spec['fp_table'])\n"
        "        print(json.dumps({'ok': True, 'result': None}))\n"
        "    elif op == 'check_namespace':\n"
        "        run.check_namespace_binding(spec['manifest_path'], spec['case'], spec['bindings'])\n"
        "        print(json.dumps({'ok': True, 'result': None}))\n"
        "    elif op == 'harness_rejection_check':\n"
        "        fp_cur = spec['fp_table']\n"
        "        b_cur = spec['bindings']\n"
        "        if spec.get('re_preflight'):\n"
        "            fp_cur, _rf, b_cur = run.run_preflight(spec['repo_root'], spec['approved_root'])\n"
        "        run.check_case_fingerprints(spec['repo_root'], spec['case_dir'], spec['case'], fp_cur)\n"
        "        if 'manifest' in spec['case'].get('files', {}):\n"
        "            mp = os.path.join(spec['case_dir'], spec['case']['files']['manifest'])\n"
        "            run.check_namespace_binding(mp, spec['case'], b_cur)\n"
        "        print(json.dumps({'ok': True, 'result': {'fp': fp_cur, 'bindings': b_cur}}))\n"
        "    else:\n"
        "        print(json.dumps({'ok': False, 'stage': 'SETUP', 'detail': f'unknown op: {op}'}))\n"
        "        raise SystemExit(4)\n"
        "except run.HarnessRejection as rej:\n"
        "    print(json.dumps({'ok': False, 'stage': rej.stage, 'detail': rej.detail}))\n"
        "    raise SystemExit(4 if rej.stage == 'SETUP' else 1)\n"
    )
    try:
        stats = run_monitored_command(
            [PYTHON_BIN, "-I", "-B", "-c", worker_code],
            stdout_path=out_p,
            stderr_path=err_p,
            scratch_dirs=tracked_scratch,
            cleanup_on_breach=cleanup_on_breach,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        if stats["breach_stage"] is not None:
            cleaned_new = _cleanup_new_scratch_entries(scratch_root, before_entries, cleanup_on_breach)
            stats["cleanup_performed"] = bool(stats.get("cleanup_performed") or cleaned_new)
            stats["outcome"] = f"rejected:{stats['breach_stage']}"
            if phase_stats_out is not None and phase_name is not None:
                phase_stats_out[phase_name] = stats
            raise HarnessRejection(stats["breach_stage"], f"fingerprint: {stats['breach_detail']}", phase_stats=stats)
        if stats["terminated_by_signal"]:
            stats["outcome"] = "rejected:PROCESS"
            if phase_stats_out is not None and phase_name is not None:
                phase_stats_out[phase_name] = stats
            raise HarnessRejection("PROCESS", f"fingerprint killed by signal rc={stats['exit_code']}", phase_stats=stats)
        with open(out_p, "rb") as f:
            payload = compare.parse_strict_json(f.read())
        if not payload.get("ok"):
            stage = str(payload["stage"])
            detail = str(payload["detail"])
            stats["outcome"] = f"rejected:{stage}"
            if phase_stats_out is not None and phase_name is not None:
                phase_stats_out[phase_name] = stats
            raise HarnessRejection(stage, detail, phase_stats=stats)
        stats["outcome"] = "accepted"
        if phase_stats_out is not None and phase_name is not None:
            phase_stats_out[phase_name] = stats
        return payload.get("result"), stats
    finally:
        shutil.rmtree(ipc_dir, ignore_errors=True)


def _measure_in_process_phase(
    fn: Any,
    scratch_dirs: list[str],
    *,
    memory_limit: int = MEMORY_LIMIT_BYTES,
    scratch_limit: int = SCRATCH_LIMIT_BYTES,
    scratch_root: str | None = None,
    cleanup_on_breach: list[str] | None = None,
    poll_interval_s: float = 0.02,
    phase_stats_out: dict[str, dict[str, Any] | None] | None = None,
    phase_name: str | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Legacy helper (unused by acceptance paths; retained solely for direct unit tests).

    All acceptance-critical preflight and fingerprint paths use _run_preflight_monitored
    and _run_fingerprint_phase_monitored via run_monitored_command (GA04-R3a).
    """
    t0 = time.monotonic()
    before_entries = _snapshot_dir_entries(scratch_root)
    try:
        rss_before = measure_rss_scope(set(), include_self_rss=True)
    except MeasurementError as exc:
        raise HarnessRejection("SETUP", f"RSS measurement failure: {exc}") from exc
    sc_before = dir_logical_bytes(scratch_dirs)
    if rss_before > memory_limit:
        _cleanup_new_scratch_entries(scratch_root, before_entries, cleanup_on_breach)
        raise HarnessRejection("RESOURCE_BUDGET", f"initial memory {rss_before} > limit {memory_limit}")
    if sc_before > scratch_limit:
        _cleanup_new_scratch_entries(scratch_root, before_entries, cleanup_on_breach)
        raise HarnessRejection("RESOURCE_BUDGET", f"initial scratch {sc_before} > limit {scratch_limit}")
    result = fn()
    try:
        rss_after = measure_rss_scope(set(), include_self_rss=True)
    except MeasurementError as exc:
        raise HarnessRejection("SETUP", f"RSS measurement failure: {exc}") from exc
    sc_after = dir_logical_bytes(scratch_dirs)
    peak_rss = max(rss_before, rss_after)
    peak_scratch = max(sc_before, sc_after)
    stats: dict[str, Any] = {
        "exit_code": 0,
        "terminated_by_signal": False,
        "breach_stage": None,
        "breach_detail": "",
        "outcome": "accepted",
        "peak_tree_rss_bytes": peak_rss,
        "time_max_rss_bytes": peak_rss,
        "peak_scratch_bytes": peak_scratch,
        "elapsed_s": round(time.monotonic() - t0, 4),
        "monitored_scope": {"mechanism": "legacy_in_process", "pids": [os.getpid()], "scratch_dirs": list(scratch_dirs)},
        "cleanup_performed": False,
    }
    if phase_stats_out is not None and phase_name is not None:
        phase_stats_out[phase_name] = stats
    return result, stats


def _run_preflight_monitored(
    repo_root: str,
    approved_root: str | None,
    *,
    scratch_root: str | None = None,
    extra_scratch_dirs: list[str] | None = None,
    cleanup_on_breach: list[str] | None = None,
    memory_limit: int = MEMORY_LIMIT_BYTES,
    scratch_limit: int = SCRATCH_LIMIT_BYTES,
    timeout_s: float = 120.0,
) -> tuple[tuple[dict[str, str], dict[str, Any], dict[str, Any]], dict[str, Any]]:
    """Run 4-step preflight inside a supervised child session via run_monitored_command."""
    active_scratch = scratch_root or os.path.join(repo_root, "build")
    os.makedirs(active_scratch, exist_ok=True)
    scratch_dirs = _all_scratch_dirs(repo_root, active_scratch)
    for ep in extra_scratch_dirs or []:
        ap = os.path.abspath(ep)
        if ap not in scratch_dirs:
            scratch_dirs.append(ap)
    log_dir = tempfile.mkdtemp(prefix="pre-", dir=active_scratch)
    out_p = os.path.join(log_dir, "result.json")
    err_p = os.path.join(log_dir, "stderr.txt")
    code = (
        "import json, sys\n"
        f"sys.path.insert(0, {HARNESS_DIR!r})\n"
        "import run\n"
        "try:\n"
        f"    fp, rf, b = run.run_preflight({repo_root!r}, {approved_root!r})\n"
        "    print(json.dumps({'ok': True, 'fp': fp, 'rf': rf, 'b': b}))\n"
        "except run.HarnessRejection as rej:\n"
        "    print(json.dumps({'ok': False, 'stage': rej.stage, 'detail': rej.detail}))\n"
        "    raise SystemExit(4 if rej.stage == 'SETUP' else 1)\n"
    )
    try:
        cleanup_paths = [log_dir, *(cleanup_on_breach or [])]
        stats = run_monitored_command(
            [PYTHON_BIN, "-I", "-B", "-c", code],
            stdout_path=out_p,
            stderr_path=err_p,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=cleanup_paths,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        if stats["breach_stage"] is not None:
            stats["outcome"] = f"rejected:{stats['breach_stage']}"
            raise HarnessRejection(stats["breach_stage"], f"preflight: {stats['breach_detail']}", phase_stats=stats)
        if stats["terminated_by_signal"]:
            stats["outcome"] = "rejected:PROCESS"
            raise HarnessRejection("PROCESS", f"preflight killed by signal rc={stats['exit_code']}", phase_stats=stats)
        with open(out_p, "rb") as f:
            payload = compare.parse_strict_json(f.read())
        if not payload.get("ok"):
            stage = str(payload["stage"])
            detail = str(payload["detail"])
            stats["outcome"] = f"rejected:{stage}"
            raise HarnessRejection(stage, detail, phase_stats=stats)
        stats["outcome"] = "accepted"
        return (payload["fp"], payload["rf"], payload["b"]), stats
    finally:
        shutil.rmtree(log_dir, ignore_errors=True)


def _run_recipe_build_monitored(
    repo_root: str,
    recipe_name: str,
    rec_dir: str,
    scratch_root: str,
    scratch_dirs: list[str],
    memory_limit: int,
    scratch_limit: int,
    timeout_s: float = 300.0,
) -> tuple[dict[str, str], dict[str, Any]]:
    """Build a recipe in a supervised child session so limits and cleanup apply."""
    recipes_py = os.path.join(repo_root, "tests", "harness", "recipes.py")
    log_dir = tempfile.mkdtemp(prefix="rec-log-", dir=scratch_root)
    stdout_path = os.path.join(log_dir, "stdout.json")
    stderr_path = os.path.join(log_dir, "stderr.txt")
    try:
        stats = run_monitored_command(
            [PYTHON_BIN, "-I", "-B", recipes_py, recipe_name, rec_dir],
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[rec_dir, log_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        if stats["breach_stage"] is not None:
            raise HarnessRejection(stats["breach_stage"], f"recipe_build: {stats['breach_detail']}")
        if stats["terminated_by_signal"] or stats["exit_code"] != 0:
            raise HarnessRejection("SETUP", f"recipe_build failed rc={stats['exit_code']}")
        with open(stdout_path, "rb") as f:
            built = compare.parse_strict_json(f.read())
        return built, stats
    finally:
        shutil.rmtree(log_dir, ignore_errors=True)


def _run_compare_monitored(
    stdout_path: str,
    expected_path: str | None,
    expected_canonical: dict[str, Any] | None,
    scratch_root: str,
    scratch_dirs: list[str],
    memory_limit: int,
    scratch_limit: int,
    timeout_s: float = 120.0,
) -> tuple[str, str, dict[str, Any]]:
    """Run strict JSON parsing and comparison in a supervised child session."""
    cmp_dir = tempfile.mkdtemp(prefix="cmp-", dir=scratch_root)
    out_p = os.path.join(cmp_dir, "verdict.json")
    err_p = os.path.join(cmp_dir, "stderr.txt")
    if expected_canonical is not None:
        code = (
            "import json, sys\n"
            f"sys.path.insert(0, {HARNESS_DIR!r})\n"
            "import compare\n"
            f"v, d = compare.compare_result_canonical_file({stdout_path!r}, {expected_canonical['sha256']!r}, {int(expected_canonical['size'])})\n"
            "print(json.dumps({'verdict': v, 'detail': d}))\n"
        )
    elif expected_path is not None:
        code = (
            "import json, sys\n"
            f"sys.path.insert(0, {HARNESS_DIR!r})\n"
            "import compare\n"
            f"act = open({stdout_path!r}, 'rb').read()\n"
            f"exp = open({expected_path!r}, 'rb').read()\n"
            "v, d = compare.compare_result_bytes(act, exp)\n"
            "print(json.dumps({'verdict': v, 'detail': d}))\n"
        )
    else:
        shutil.rmtree(cmp_dir, ignore_errors=True)
        return "rejected:SETUP", "no expected result supplied", {}
    try:
        stats = run_monitored_command(
            [PYTHON_BIN, "-I", "-B", "-c", code],
            stdout_path=out_p,
            stderr_path=err_p,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[cmp_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", f"compare: {stats['breach_detail']}", stats
        if stats["terminated_by_signal"] or stats["exit_code"] != 0:
            return "rejected:PROCESS", f"compare subprocess failed rc={stats['exit_code']}", stats
        with open(out_p, "rb") as f:
            payload = compare.parse_strict_json(f.read())
        return payload["verdict"], payload["detail"], stats
    finally:
        shutil.rmtree(cmp_dir, ignore_errors=True)


def _run_evaluator_check(
    eval_cmd: list[str],
    manifest_path: str,
    input_path: str,
    expected_exit: int,
    expected_path: str | None,
    expected_canonical: dict[str, Any] | None,
    scratch_root: str,
    scratch_dirs: list[str],
    memory_limit: int,
    scratch_limit: int,
    timeout_s: float = 300.0,
) -> tuple[str, str, dict[str, Any]]:
    run_dir = tempfile.mkdtemp(prefix="eval-", dir=scratch_root)
    stdout_path = os.path.join(run_dir, "stdout.json")
    stderr_path = os.path.join(run_dir, "stderr.txt")
    try:
        cmd = [*eval_cmd, "--manifest", manifest_path, "--input", input_path]
        stats = run_monitored_command(
            cmd,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[run_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        stats = dict(stats)
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", stats["breach_detail"], stats
        if stats["terminated_by_signal"] or stats["exit_code"] == 101:
            return "rejected:PROCESS", f"abnormal termination rc={stats['exit_code']}", stats
        if stats["exit_code"] != expected_exit:
            return "rejected:PROCESS", f"exit {stats['exit_code']} != expected {expected_exit}", stats

        verdict, detail, cmp_stats = _run_compare_monitored(
            stdout_path,
            expected_path,
            expected_canonical,
            scratch_root,
            scratch_dirs,
            memory_limit,
            scratch_limit,
        )
        stats["compare_stats"] = cmp_stats
        if verdict == "accepted":
            return "accepted", "", stats
        if verdict.startswith("rejected:"):
            return verdict, detail, stats
        return f"rejected:{verdict}", detail, stats
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def _run_generator_check(
    gen_cmd: list[str],
    gen_args: list[str],
    expected_files: dict[str, str] | None,
    recipe_fp_entry: dict[str, Any] | None,
    scratch_root: str,
    scratch_dirs: list[str],
    memory_limit: int,
    scratch_limit: int,
    timeout_s: float = 300.0,
) -> tuple[str, str, dict[str, Any]]:
    run_dir = tempfile.mkdtemp(prefix="gen-", dir=scratch_root)
    out_input = os.path.join(run_dir, "input.jsonl")
    out_manifest = os.path.join(run_dir, "manifest.json")
    stdout_path = os.path.join(run_dir, "stdout.txt")
    stderr_path = os.path.join(run_dir, "stderr.txt")
    try:
        resolved_args = [
            a.replace("{OUT_INPUT}", out_input).replace("{OUT_MANIFEST}", out_manifest)
            for a in gen_args
        ]
        cmd = [*gen_cmd, *resolved_args]
        stats = run_monitored_command(
            cmd,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[run_dir],
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            timeout_s=timeout_s,
        )
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", stats["breach_detail"], stats
        if stats["terminated_by_signal"] or stats["exit_code"] == 101:
            return "rejected:PROCESS", f"abnormal termination rc={stats['exit_code']}", stats
        if stats["exit_code"] != 0:
            return "rejected:PROCESS", f"generator exit {stats['exit_code']} != 0", stats

        if not os.path.isfile(out_input) or not os.path.isfile(out_manifest):
            return "rejected:RESULT_MISMATCH", "generator did not write both output files", stats

        if expected_files is not None:
            with open(out_input, "rb") as f1, open(expected_files["input"], "rb") as f2:
                if f1.read() != f2.read():
                    return "rejected:RESULT_MISMATCH", "input bytes differ", stats
            with open(out_manifest, "rb") as f1, open(expected_files["manifest"], "rb") as f2:
                if f1.read() != f2.read():
                    return "rejected:RESULT_MISMATCH", "manifest bytes differ", stats
        elif recipe_fp_entry is not None:
            for logical, path in (("input", out_input), ("manifest", out_manifest)):
                fp = recipe_fp_entry[logical]
                got_sha, got_size = sha256_file(path)
                if got_sha != fp["sha256"] or got_size != fp["size"]:
                    return (
                        "rejected:RESULT_MISMATCH",
                        f"{logical} hash/size mismatch: got ({got_sha}, {got_size})",
                        stats,
                    )
        else:
            return "rejected:SETUP", "no expected generator outputs supplied", stats

        return "accepted", "", stats
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def _verify_epipe_evidence(ev_path: str, expected_nonce: str) -> tuple[bool, str]:
    """Validate invocation-correlated Gate A stub write-error evidence file (GA06-R2)."""
    if os.path.islink(ev_path) or not os.path.isfile(ev_path):
        return False, "missing or symlinked closed-pipe write-error evidence"
    try:
        with open(ev_path, "rb") as f:
            raw = f.read(4097)
        if len(raw) > 4096:
            return False, "write-error evidence exceeded 4096 bytes"
        obj = compare.parse_strict_json(raw)
    except (OSError, compare.ResultSyntaxError) as exc:
        return False, f"unreadable or invalid write-error evidence: {exc}"
    if not isinstance(obj, dict):
        return False, "write-error evidence must be a JSON object"
    if obj.get("event") != "stdout_write_error":
        return False, f"unexpected evidence event: {obj.get('event')!r}"
    if obj.get("error") not in ("EPIPE", "BrokenPipeError"):
        return False, f"unexpected evidence error: {obj.get('error')!r}"
    if type(obj.get("errno")) is not int or obj.get("errno") != errno.EPIPE:
        return False, f"unexpected evidence errno: {obj.get('errno')!r}"
    if obj.get("nonce") != expected_nonce:
        return False, "stale or mismatched write-error evidence nonce"
    return True, ""


def _run_cli_non_result_check(
    cmd: list[str],
    sub_kind: str,
    forbidden_markers: list[str],
    must_not_exist: list[str],
    scratch_root: str,
    scratch_dirs: list[str],
    memory_limit: int,
    scratch_limit: int,
    pipe_mode: str | None = None,
    midway_read_bytes: int = 1024,
    timeout_s: float = 60.0,
    paired_stub_epipe: bool = False,
    expected_open_stdout: bytes | None = None,
) -> tuple[str, str, dict[str, Any]]:
    run_dir = tempfile.mkdtemp(prefix="nonres-", dir=scratch_root)
    stdout_path = os.path.join(run_dir, "stdout.bin") if pipe_mode is None else None
    stderr_path = os.path.join(run_dir, "stderr.bin")
    child_env: dict[str, str] | None = None
    ev_nonce: str | None = None
    ev_path: str | None = None
    open_stub_stats: dict[str, Any] | None = None
    try:
        if sub_kind == "failed_stdout" and pipe_mode == "closed_pipe" and paired_stub_epipe:
            # GA06-R2: execute the SAME pinned stub with an open reader first to prove it writes & exits 0.
            open_out = os.path.join(run_dir, "open-stub.stdout.bin")
            open_err = os.path.join(run_dir, "open-stub.stderr.bin")
            open_stub_stats = run_monitored_command(
                cmd,
                stdout_path=open_out,
                stderr_path=open_err,
                scratch_dirs=scratch_dirs,
                cleanup_on_breach=[run_dir],
                memory_limit=memory_limit,
                scratch_limit=scratch_limit,
                pipe_mode=None,
                timeout_s=timeout_s,
            )
            open_stub_stats.pop("midway_prefix_bytes", None)
            if open_stub_stats["breach_stage"] is not None:
                return f"rejected:{open_stub_stats['breach_stage']}", f"open stub control: {open_stub_stats['breach_detail']}", open_stub_stats
            if open_stub_stats["terminated_by_signal"] or open_stub_stats["exit_code"] != 0:
                return "rejected:PROCESS", f"open stub control expected exit 0, got {open_stub_stats['exit_code']}", open_stub_stats
            with open(open_err, "rb") as f:
                open_err_b = f.read()
            for marker in forbidden_markers:
                if marker.encode("utf-8") in open_err_b:
                    return "rejected:PROCESS", "open stub control leaked forbidden marker", open_stub_stats
            with open(open_out, "rb") as f:
                open_bytes = f.read()
            if not open_bytes:
                return "rejected:PROCESS", "open stub control produced no output", open_stub_stats
            if expected_open_stdout is not None and open_bytes != expected_open_stdout:
                return "rejected:PROCESS", f"open stub control stdout mismatch ({len(open_bytes)} B)", open_stub_stats

            # Fresh invocation-specific nonce & evidence path (test-only Gate A stub mechanism).
            ev_nonce = secrets.token_hex(16)
            ev_path = os.path.join(run_dir, f"epipe-{ev_nonce}.json")
            if os.path.exists(ev_path) or os.path.islink(ev_path):
                return "rejected:SETUP", "fresh evidence path unexpectedly already exists", open_stub_stats
            child_env = {
                **os.environ,
                "NP_TEST_WRITE_NONCE": ev_nonce,
                "NP_TEST_WRITE_EVIDENCE": ev_path,
            }

        stats = run_monitored_command(
            cmd,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=scratch_dirs,
            cleanup_on_breach=[run_dir],
            env=child_env,
            memory_limit=memory_limit,
            scratch_limit=scratch_limit,
            pipe_mode=pipe_mode,
            midway_read_bytes=midway_read_bytes,
            timeout_s=timeout_s,
        )
        prefix_bytes = stats.pop("midway_prefix_bytes", None)
        if open_stub_stats is not None:
            stats["open_stub_stats"] = open_stub_stats
            stats["open_stub_control_passed"] = True
        if stats["breach_stage"] is not None:
            return f"rejected:{stats['breach_stage']}", stats["breach_detail"], stats
        if stats["terminated_by_signal"] or stats["exit_code"] == 101:
            return "rejected:PROCESS", f"abnormal termination rc={stats['exit_code']}", stats
        if stats["exit_code"] != 4:
            return "rejected:PROCESS", f"expected exit 4, got {stats['exit_code']}", stats

        with open(stderr_path, "rb") as f:
            stderr_bytes = f.read()
        check_markers = list(forbidden_markers)
        if ev_nonce is not None:
            check_markers.append(ev_nonce)
        if ev_path is not None:
            check_markers.append(ev_path)
        for marker in check_markers:
            if marker.encode("utf-8") in stderr_bytes:
                return "rejected:PROCESS", "stderr leaked forbidden marker", stats

        if sub_kind == "usage":
            if stdout_path is not None:
                with open(stdout_path, "rb") as f:
                    if f.read() != b"":
                        return "rejected:PROCESS", "usage error emitted stdout", stats
            if stderr_bytes == b"":
                return "rejected:PROCESS", "usage error emitted empty stderr", stats
            for p in must_not_exist:
                if os.path.exists(p):
                    return "rejected:PROCESS", "usage error published an output file", stats
        elif sub_kind == "failed_stdout":
            # Verify midway pipe actually delivered the full required prefix before closing.
            stats["partial_stdout_accepted"] = False
            if pipe_mode == "closed_pipe" and paired_stub_epipe:
                assert ev_path is not None and ev_nonce is not None
                ok_ev, ev_err = _verify_epipe_evidence(ev_path, ev_nonce)
                stats["epipe_evidence_verified"] = ok_ev
                if not ok_ev:
                    return "rejected:PROCESS", ev_err, stats
            if pipe_mode == "midway_pipe":
                got_prefix = stats.get("midway_bytes_read") or 0
                if got_prefix < midway_read_bytes:
                    return (
                        "rejected:PROCESS",
                        f"midway pipe received {got_prefix} bytes < required prefix {midway_read_bytes}",
                        stats,
                    )
                if prefix_bytes is not None:
                    # Confirm captured partial bytes cannot constitute an accepted normative result.
                    try:
                        compare.parse_strict_json(prefix_bytes)
                        return "rejected:PROCESS", "midway prefix unexpectedly parsed as complete JSON", stats
                    except compare.ResultSyntaxError:
                        stats["midway_prefix_rejected_syntax"] = True
        else:
            return "rejected:SETUP", f"unknown cli_non_result sub_kind: {sub_kind}", stats

        return "accepted", "", stats
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def run_case(
    repo_root: str,
    case_path: str,
    approved_root: str | None,
    fp_table: dict[str, str],
    recipe_fps: dict[str, Any],
    bindings: dict[str, Any],
    eval_cmd: list[str],
    gen_cmd: list[str],
    scratch_root: str,
    memory_limit: int = MEMORY_LIMIT_BYTES,
    scratch_limit: int = SCRATCH_LIMIT_BYTES,
    raw_outcome_mode: bool = False,
) -> dict[str, Any]:
    """Run one case directory through steps 1–5 (§6.5).

    Returns dict with separate `outcome` ('accepted' or 'rejected:<STAGE>')
    and `test_passed` (bool).
    """
    case_dir = os.path.dirname(os.path.abspath(case_path))
    with open(case_path, "rb") as f:
        case = compare.parse_strict_json(f.read())
    case_id = case.get("id", os.path.basename(case_dir))
    mode = case.get("mode")
    if mode not in VALID_MODES:
        return {
            "id": case_id,
            "mode": mode,
            "outcome": "rejected:SETUP",
            "test_passed": False,
            "detail": f"missing or unknown mode: {mode!r}",
            "stats": None,
        }

    scratch_dirs = _all_scratch_dirs(repo_root, scratch_root)
    phase_stats: dict[str, dict[str, Any] | None] = {}

    if mode == "evaluator_result":
        recipe_name = case.get("recipe")
        if recipe_name:
            import recipes as recipes_mod  # lazy import (A7b)

            rec_dir = tempfile.mkdtemp(prefix=f"rec-{case_id}-", dir=scratch_root)
            try:
                est_bytes = recipes_mod.estimated_bytes(recipe_name)
                if dir_logical_bytes(scratch_dirs) + est_bytes > scratch_limit:
                    return {
                        "id": case_id,
                        "mode": mode,
                        "outcome": "rejected:RESOURCE_BUDGET",
                        "test_passed": False,
                        "detail": f"estimated recipe size exceeds scratch budget ({est_bytes})",
                        "stats": None,
                        "phase_stats": phase_stats,
                        "aggregate_stats": _aggregate_phase_stats(phase_stats),
                    }
                built, rb_stats = _run_recipe_build_monitored(
                    repo_root, recipe_name, rec_dir, scratch_root, scratch_dirs, memory_limit, scratch_limit
                )
                phase_stats["recipe_build"] = rb_stats
                fp_entry, fp_stats = _run_fingerprint_phase_monitored(
                    {"op": "verify_recipe", "recipe_name": recipe_name, "built": built, "recipe_fps": recipe_fps},
                    scratch_dirs,
                    scratch_root=scratch_root,
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                    cleanup_on_breach=[rec_dir],
                    phase_stats_out=phase_stats,
                    phase_name="fingerprint",
                )
                manifest_path = built["manifest"]
                input_path = built["input"]
                if case.get("namespace_check") == "required":
                    _run_fingerprint_phase_monitored(
                        {"op": "check_namespace", "manifest_path": manifest_path, "case": case, "bindings": bindings},
                        scratch_dirs,
                        scratch_root=scratch_root,
                        memory_limit=memory_limit,
                        scratch_limit=scratch_limit,
                        cleanup_on_breach=[rec_dir],
                        phase_stats_out=phase_stats,
                        phase_name="namespace",
                    )
                exp_canon = fp_entry.get("expected_canonical")
                exp_path = built.get("expected") if exp_canon is None else None
                outcome, detail, stats = _run_evaluator_check(
                    eval_cmd,
                    manifest_path,
                    input_path,
                    int(case["expected_exit"]),
                    exp_path,
                    exp_canon,
                    scratch_root,
                    scratch_dirs,
                    memory_limit,
                    scratch_limit,
                )
                phase_stats["subject"] = stats
                if isinstance(stats, dict) and stats.get("compare_stats"):
                    phase_stats["compare"] = stats["compare_stats"]
            except HarnessRejection as rej:
                return {
                    "id": case_id,
                    "mode": mode,
                    "outcome": f"rejected:{rej.stage}",
                    "test_passed": False,
                    "detail": rej.detail,
                    "stats": None,
                    "phase_stats": phase_stats,
                    "aggregate_stats": _aggregate_phase_stats(phase_stats),
                }
            finally:
                shutil.rmtree(rec_dir, ignore_errors=True)
            return {
                "id": case_id,
                "mode": mode,
                "outcome": outcome,
                "test_passed": outcome == "accepted",
                "detail": detail,
                "stats": stats,
                "phase_stats": phase_stats,
                "aggregate_stats": _aggregate_phase_stats(phase_stats),
            }

        # Committed fixture case
        try:
            _, fp_stats = _run_fingerprint_phase_monitored(
                {"op": "check_case", "repo_root": repo_root, "case_dir": case_dir, "case": case, "fp_table": fp_table},
                scratch_dirs,
                scratch_root=scratch_root,
                memory_limit=memory_limit,
                scratch_limit=scratch_limit,
                phase_stats_out=phase_stats,
                phase_name="fingerprint",
            )
            manifest_path = os.path.join(case_dir, case["files"]["manifest"])
            input_path = os.path.join(case_dir, case["files"]["input"])
            expected_path = os.path.join(case_dir, case["files"]["expected"])
            _run_fingerprint_phase_monitored(
                {"op": "check_namespace", "manifest_path": manifest_path, "case": case, "bindings": bindings},
                scratch_dirs,
                scratch_root=scratch_root,
                memory_limit=memory_limit,
                scratch_limit=scratch_limit,
                phase_stats_out=phase_stats,
                phase_name="namespace",
            )
        except HarnessRejection as rej:
            return {
                "id": case_id,
                "mode": mode,
                "outcome": f"rejected:{rej.stage}",
                "test_passed": False,
                "detail": rej.detail,
                "stats": None,
                "phase_stats": phase_stats,
                "aggregate_stats": _aggregate_phase_stats(phase_stats),
            }
        outcome, detail, stats = _run_evaluator_check(
            eval_cmd,
            manifest_path,
            input_path,
            int(case["expected_exit"]),
            expected_path,
            None,
            scratch_root,
            scratch_dirs,
            memory_limit,
            scratch_limit,
        )
        phase_stats["subject"] = stats
        if isinstance(stats, dict) and stats.get("compare_stats"):
            phase_stats["compare"] = stats["compare_stats"]
        return {
            "id": case_id,
            "mode": mode,
            "outcome": outcome,
            "test_passed": outcome == "accepted",
            "detail": detail,
            "stats": stats,
            "phase_stats": phase_stats,
            "aggregate_stats": _aggregate_phase_stats(phase_stats),
        }

    if mode == "generator_output":
        recipe_name = case.get("recipe")
        expected_files: dict[str, str] | None = None
        recipe_fp_entry: dict[str, Any] | None = None
        if recipe_name:
            recipes_map = recipe_fps.get("recipes", recipe_fps)
            if recipe_name not in recipes_map:
                return {
                    "id": case_id,
                    "mode": mode,
                    "outcome": "rejected:FINGERPRINT",
                    "test_passed": False,
                    "detail": f"missing recipe fingerprint entry: {recipe_name}",
                    "stats": None,
                    "phase_stats": phase_stats,
                    "aggregate_stats": _aggregate_phase_stats(phase_stats),
                }
            recipe_fp_entry = recipes_map[recipe_name]
        else:
            try:
                _, fp_stats = _run_fingerprint_phase_monitored(
                    {"op": "check_case", "repo_root": repo_root, "case_dir": case_dir, "case": case, "fp_table": fp_table},
                    scratch_dirs,
                    scratch_root=scratch_root,
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                    phase_stats_out=phase_stats,
                    phase_name="fingerprint",
                )
            except HarnessRejection as rej:
                return {
                    "id": case_id,
                    "mode": mode,
                    "outcome": f"rejected:{rej.stage}",
                    "test_passed": False,
                    "detail": rej.detail,
                    "stats": None,
                    "phase_stats": phase_stats,
                    "aggregate_stats": _aggregate_phase_stats(phase_stats),
                }
            expected_files = {
                "input": os.path.join(repo_root, case["expected_paths"]["input"]),
                "manifest": os.path.join(repo_root, case["expected_paths"]["manifest"]),
            }
        outcome, detail, stats = _run_generator_check(
            gen_cmd,
            case["args"],
            expected_files,
            recipe_fp_entry,
            scratch_root,
            scratch_dirs,
            memory_limit,
            scratch_limit,
        )
        phase_stats["subject"] = stats
        return {
            "id": case_id,
            "mode": mode,
            "outcome": outcome,
            "test_passed": outcome == "accepted",
            "detail": detail,
            "stats": stats,
            "phase_stats": phase_stats,
            "aggregate_stats": _aggregate_phase_stats(phase_stats),
        }

    if mode == "cli_non_result":
        sub_kind = case["sub_kind"]
        program = eval_cmd if case["program"] == "eval" else gen_cmd
        stub_code = case.get("gate_a_stub")
        is_gate_a = len(program) >= 4 and program[-1].endswith(("oracle.py", "refgen.py"))
        rec_name = case.get("recipe")
        rec_dir: str | None = None
        control_result: dict[str, Any] | None = None
        try:
            replacements: dict[str, str] = {}
            run_dir_ctx = tempfile.mkdtemp(prefix="nonres-ctx-", dir=scratch_root)
            if rec_name:
                import recipes as recipes_mod

                marker_dir = os.path.join(run_dir_ctx, case.get("path_marker", "np_path_marker"))
                os.makedirs(marker_dir, exist_ok=True)
                rec_dir = marker_dir
                est = recipes_mod.estimated_bytes(rec_name)
                if dir_logical_bytes(scratch_dirs) + est > scratch_limit:
                    return {
                        "id": case_id,
                        "mode": mode,
                        "outcome": "rejected:RESOURCE_BUDGET",
                        "test_passed": False,
                        "detail": f"estimated recipe size exceeds scratch budget ({est})",
                        "stats": None,
                        "phase_stats": phase_stats,
                        "aggregate_stats": _aggregate_phase_stats(phase_stats),
                    }
                built, rb_stats = _run_recipe_build_monitored(
                    repo_root, rec_name, rec_dir, scratch_root, scratch_dirs, memory_limit, scratch_limit
                )
                phase_stats["recipe_build"] = rb_stats
                fp_entry, fp_stats = _run_fingerprint_phase_monitored(
                    {"op": "verify_recipe", "recipe_name": rec_name, "built": built, "recipe_fps": recipe_fps},
                    scratch_dirs,
                    scratch_root=scratch_root,
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                    cleanup_on_breach=[rec_dir],
                    phase_stats_out=phase_stats,
                    phase_name="fingerprint",
                )
                replacements["{MANIFEST}"] = built["manifest"]
                replacements["{INPUT}"] = built["input"]
                if case.get("with_control"):
                    c_out, c_det, c_stats = _run_evaluator_check(
                        eval_cmd,
                        built["manifest"],
                        built["input"],
                        int(case.get("control_exit", 0)),
                        built.get("expected") if fp_entry.get("expected_canonical") is None else None,
                        fp_entry.get("expected_canonical"),
                        scratch_root,
                        scratch_dirs,
                        memory_limit,
                        scratch_limit,
                    )
                    phase_stats["control"] = c_stats
                    if isinstance(c_stats, dict) and c_stats.get("compare_stats"):
                        phase_stats["control_compare"] = c_stats["compare_stats"]
                    control_result = {"outcome": c_out, "detail": c_det, "stats": c_stats}
            elif "files" in case:
                _, fp_stats = _run_fingerprint_phase_monitored(
                    {"op": "check_case", "repo_root": repo_root, "case_dir": case_dir, "case": case, "fp_table": fp_table},
                    scratch_dirs,
                    scratch_root=scratch_root,
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                    cleanup_on_breach=[run_dir_ctx],
                    phase_stats_out=phase_stats,
                    phase_name="fingerprint",
                )
                marker_sub = os.path.join(run_dir_ctx, case.get("path_marker", "np_path_marker"))
                os.makedirs(marker_sub, exist_ok=True)
                if "manifest" in case["files"]:
                    dst_mf = os.path.join(marker_sub, "manifest.json")
                    shutil.copy2(os.path.join(case_dir, case["files"]["manifest"]), dst_mf)
                    replacements["{MANIFEST}"] = dst_mf
                if "input" in case["files"]:
                    dst_in = os.path.join(marker_sub, "input.jsonl")
                    shutil.copy2(os.path.join(case_dir, case["files"]["input"]), dst_in)
                    replacements["{INPUT}"] = dst_in
                if case.get("with_control") and "expected" in case["files"]:
                    c_out, c_det, c_stats = _run_evaluator_check(
                        eval_cmd,
                        replacements["{MANIFEST}"],
                        replacements["{INPUT}"],
                        int(case.get("control_exit", 0)),
                        os.path.join(case_dir, case["files"]["expected"]),
                        None,
                        scratch_root,
                        scratch_dirs,
                        memory_limit,
                        scratch_limit,
                    )
                    phase_stats["control"] = c_stats
                    if isinstance(c_stats, dict) and c_stats.get("compare_stats"):
                        phase_stats["control_compare"] = c_stats["compare_stats"]
                    control_result = {"outcome": c_out, "detail": c_det, "stats": c_stats}

            replacements["{OUT_INPUT}"] = os.path.join(run_dir_ctx, "out-input.jsonl")
            replacements["{OUT_MANIFEST}"] = os.path.join(run_dir_ctx, "out-manifest.json")

            def _subst(items: list[str]) -> list[str]:
                out_list: list[str] = []
                for it in items:
                    val = it
                    for k, v in replacements.items():
                        val = val.replace(k, v)
                    out_list.append(val)
                return out_list

            must_not = _subst(case.get("must_not_exist", []))
            cmd_args = _subst(case.get("args", []))
            if is_gate_a and stub_code is not None:
                # Gate A exercises cli_non_result with a deterministic stub (Brief §6.7, §9.1).
                cmd = [PYTHON_BIN, "-I", "-B", "-c", stub_code, *cmd_args]
            else:
                cmd = [*program, *cmd_args]
            paired_stub = bool(
                is_gate_a and stub_code is not None and sub_kind == "failed_stdout" and case.get("pipe_mode") == "closed_pipe"
            )
            exp_open = case["expected_open_stdout"].encode("utf-8") if "expected_open_stdout" in case else None
            outcome, detail, stats = _run_cli_non_result_check(
                cmd,
                sub_kind,
                case.get("forbidden_stderr_markers", []),
                must_not,
                scratch_root,
                scratch_dirs,
                memory_limit,
                scratch_limit,
                pipe_mode=case.get("pipe_mode"),
                midway_read_bytes=int(case.get("midway_read_bytes", 1024)),
                paired_stub_epipe=paired_stub,
                expected_open_stdout=exp_open,
            )
            if isinstance(stats, dict) and stats.get("open_stub_stats"):
                phase_stats["open_stub_control"] = stats["open_stub_stats"]
            phase_stats["subject"] = stats
            passed = outcome == "accepted"
            if control_result is not None and control_result["outcome"] != "accepted":
                passed = False
            return {
                "id": case_id,
                "mode": mode,
                "outcome": outcome,
                "test_passed": passed,
                "detail": detail,
                "stats": stats,
                "control": control_result,
                "phase_stats": phase_stats,
                "aggregate_stats": _aggregate_phase_stats(phase_stats),
            }
        except HarnessRejection as rej:
            return {
                "id": case_id,
                "mode": mode,
                "outcome": f"rejected:{rej.stage}",
                "test_passed": False,
                "detail": rej.detail,
                "stats": None,
                "control": control_result,
                "phase_stats": phase_stats,
                "aggregate_stats": _aggregate_phase_stats(phase_stats),
            }
        finally:
            if "run_dir_ctx" in locals():
                shutil.rmtree(run_dir_ctx, ignore_errors=True)

    # mode == "harness_rejection"
    expected_stage = case["expected_rejection"]
    eval_alone_result: dict[str, Any] | None = None
    rejection_kind = case.get("rejection_kind", "standard")

    # Build a scratch edited copy when running V01-12 inside normal verify (not raw_outcome_mode).
    temp_repo: str | None = None
    try:
        active_repo = repo_root
        active_fp = fp_table
        active_bindings = bindings
        active_case_dir = case_dir
        if rejection_kind == "approval_root_altered" and not raw_outcome_mode:
            temp_repo = tempfile.mkdtemp(prefix="v01-12-", dir=scratch_root)
            copy_log_dir = tempfile.mkdtemp(prefix="v01-12-log-", dir=scratch_root)
            try:
                copy_code = (
                    "import json, sys\n"
                    f"sys.path.insert(0, {HARNESS_DIR!r})\n"
                    "import run\n"
                    f"run._build_altered_approval_repo({repo_root!r}, {case_dir!r}, json.loads({json.dumps(case)!r}), {temp_repo!r})\n"
                )
                copy_stats = run_monitored_command(
                    [PYTHON_BIN, "-I", "-B", "-c", copy_code],
                    stdout_path=os.path.join(copy_log_dir, "stdout.txt"),
                    stderr_path=os.path.join(copy_log_dir, "stderr.txt"),
                    scratch_dirs=scratch_dirs,
                    cleanup_on_breach=[temp_repo, copy_log_dir],
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                    timeout_s=120.0,
                )
                phase_stats["setup_copy"] = copy_stats
                if copy_stats["breach_stage"] is not None:
                    raise HarnessRejection(copy_stats["breach_stage"], f"setup_copy: {copy_stats['breach_detail']}")
                if copy_stats["terminated_by_signal"] or copy_stats["exit_code"] != 0:
                    raise HarnessRejection("SETUP", f"setup_copy failed rc={copy_stats['exit_code']}")
            finally:
                shutil.rmtree(copy_log_dir, ignore_errors=True)
            active_repo = temp_repo
            try:
                (active_fp, _rf, active_bindings), fp_stats = _run_preflight_monitored(
                    active_repo,
                    approved_root,
                    scratch_root=scratch_root,
                    extra_scratch_dirs=scratch_dirs,
                    cleanup_on_breach=[temp_repo],
                    memory_limit=memory_limit,
                    scratch_limit=scratch_limit,
                )
                phase_stats["fingerprint"] = fp_stats
            except HarnessRejection as rej:
                if rej.phase_stats is not None:
                    phase_stats["fingerprint"] = rej.phase_stats
                raise
            active_case_dir = os.path.join(active_repo, "tests", "fixtures", "golden")
        else:
            fp_res, fp_stats = _run_fingerprint_phase_monitored(
                {
                    "op": "harness_rejection_check",
                    "repo_root": active_repo,
                    "case_dir": active_case_dir,
                    "case": case,
                    "fp_table": fp_table,
                    "bindings": bindings,
                    "approved_root": approved_root,
                    "re_preflight": bool(raw_outcome_mode and rejection_kind == "approval_root_altered"),
                },
                scratch_dirs,
                scratch_root=scratch_root,
                memory_limit=memory_limit,
                scratch_limit=scratch_limit,
                phase_stats_out=phase_stats,
                phase_name="fingerprint",
            )
            active_fp = fp_res["fp"]
            active_bindings = fp_res["bindings"]
        # If steps 1–3 passed (e.g. under a mutant skipping a check), run evaluator!
        manifest_path = os.path.join(active_case_dir, case["files"]["manifest"])
        input_path = os.path.join(active_case_dir, case["files"]["input"])
        expected_path = os.path.join(active_case_dir, case["files"]["expected"])
        outcome, detail, stats = _run_evaluator_check(
            eval_cmd,
            manifest_path,
            input_path,
            int(case.get("expected_exit", 0)),
            expected_path,
            None,
            scratch_root,
            scratch_dirs,
            memory_limit,
            scratch_limit,
        )
        phase_stats["subject"] = stats
        if isinstance(stats, dict) and stats.get("compare_stats"):
            phase_stats["compare"] = stats["compare_stats"]
    except HarnessRejection as rej:
        outcome = f"rejected:{rej.stage}"
        detail = rej.detail
        stats = None
    finally:
        if temp_repo is not None:
            shutil.rmtree(temp_repo, ignore_errors=True)

    if case.get("evaluator_alone") and not raw_outcome_mode and outcome not in ("rejected:RESOURCE_BUDGET", "rejected:SETUP"):
        mf_path = os.path.join(case_dir, case["files"]["manifest"])
        in_path = os.path.join(case_dir, case["files"]["input"])
        ex_path = os.path.join(case_dir, case["files"]["expected"])
        ev_out, ev_det, ev_stats = _run_evaluator_check(
            eval_cmd,
            mf_path,
            in_path,
            int(case.get("expected_exit", 0)),
            ex_path,
            None,
            scratch_root,
            scratch_dirs,
            memory_limit,
            scratch_limit,
        )
        phase_stats["evaluator_alone"] = ev_stats
        if isinstance(ev_stats, dict) and ev_stats.get("compare_stats"):
            phase_stats["evaluator_alone_compare"] = ev_stats["compare_stats"]
        eval_alone_result = {"outcome": ev_out, "detail": ev_det, "stats": ev_stats}

    if raw_outcome_mode:
        test_passed = outcome == "accepted"
    else:
        test_passed = outcome == f"rejected:{expected_stage}"
        if eval_alone_result is not None and eval_alone_result["outcome"] != "accepted":
            test_passed = False

    return {
        "id": case_id,
        "mode": mode,
        "outcome": outcome,
        "expected_rejection": expected_stage,
        "test_passed": test_passed,
        "detail": detail,
        "stats": stats,
        "evaluator_alone": eval_alone_result,
        "phase_stats": phase_stats,
        "aggregate_stats": _aggregate_phase_stats(phase_stats),
    }


def _build_altered_approval_repo(repo_root: str, case_dir: str, case: dict[str, Any], dest: str) -> str:
    """Create a scratch repo copy where golden-gen-v1 is replaced by the control pair
    and FINGERPRINTS.sha256 is rewritten to match everything internally (V01-12).
    """
    for sub in ("docs/specs", "tests/approved", "tests/fixtures", "tests/reference", "tests/harness", "tests/mutants/harness"):
        src = os.path.join(repo_root, sub)
        dst = os.path.join(dest, sub)
        if os.path.isdir(src):
            shutil.copytree(src, dst)
    repl = case["replace_golden"]
    golden_dir = os.path.join(dest, "tests", "fixtures", "golden")
    shutil.copy2(os.path.join(case_dir, repl["input"]), os.path.join(golden_dir, "golden-gen-v1.jsonl"))
    shutil.copy2(os.path.join(case_dir, repl["manifest"]), os.path.join(golden_dir, "golden-gen-v1.manifest.json"))
    shutil.copy2(os.path.join(case_dir, repl["expected"]), os.path.join(golden_dir, "golden-gen-v1.expected.json"))
    fp_path = os.path.join(dest, "tests", "approved", "FINGERPRINTS.sha256")
    old_table = parse_fingerprints_table(fp_path)
    lines: list[str] = []
    for relpath in sorted(old_table.keys()):
        digest, _ = sha256_file(os.path.join(dest, relpath))
        lines.append(f"{digest}  {relpath}\n")
    with open(fp_path, "wb") as f:
        f.write("".join(lines).encode("utf-8"))
    return dest


# --- Coverage checking (§9.1) ---

# Populated in A8a from the complete Section 9 verification matrix.
REQUIRED_COVERAGE_IDS: tuple[str, ...] = (
    "E01-01",
    "E01-01/contrast",
    "E01-02",
    "E01-02/contrast",
    "E01-03",
    "E01-03/contrast",
    "E01-04",
    "E01-04/contrast",
    "E01-05",
    "E01-05/contrast",
    "E01-06",
    "E01-07",
    "E01-08",
    "E01-09",
    "E04-01",
    "E04-02",
    "E04-03",
    "E05-01/usage-missing-flag",
    "E05-01/usage-missing-value",
    "E05-01/usage-none",
    "E05-02/usage-duplicate",
    "E05-02/usage-equals-form",
    "E05-02/usage-positional",
    "E05-02/usage-unknown",
    "E05-03/both-base-flags",
    "E05-03/neither-base-flags",
    "E05-03/noncanonical-int",
    "E05-03/usage-duplicate",
    "E05-03/usage-equals-form",
    "E05-03/usage-missing-flag",
    "E05-03/usage-missing-value",
    "E05-03/usage-none",
    "E05-03/usage-positional",
    "E05-03/usage-unknown",
    "E05-04",
    "V01-01",
    "V01-02",
    "V01-03",
    "V01-04",
    "V01-05",
    "V01-06",
    "V01-07",
    "V01-08/golden-v1",
    "V01-08/golden-v2",
    "V01-09",
    "V01-10",
    "V01-11",
    "V01-12",
    "V01-13/outside-window",
    "V01-13/product-over",
    "V01-13/time-overflow",
    "V01-14/mutants",
    "V01-14/verify",
    "V01-14/verify-approved",
    "V01-14/verify-limits",
    "V01-15/mutants",
    "V01-15/verify",
    "V01-15/verify-approved",
    "V01-15/verify-limits",
    "V02-01",
    "V02-01/rust",
    "V02-02",
    "V02-03",
    "V02-04",
    "V02-05",
    "V02-06",
    "V03-01",
    "V03-02",
    "V03-03",
    "V03-04",
    "V03-05",
    "V03-06",
    "V03-07",
    "V03-08",
    "V03-09",
    "V03-10",
    "V03-11",
    "V03-12",
    "V03-13",
    "V03-14",
    "V03-15",
    "V03-16",
    "V03-17",
    "V03-18",
    "V03-19",
    "V03-20",
    "V03-21",
    "V03-22",
    "V03-23",
    "V03-24",
    "V03-25",
    "V03-26",
    "V03-27",
    "V03-28",
    "V03-29",
    "V03-30",
    "V03-31",
    "V03-32",
    "V03-33",
    "V03-34",
    "V03-35",
    "V03-36",
    "V03-37",
    "V03-38",
    "V03-39",
    "V03-40",
    "V03-41",
    "V03-42",
    "V03-43",
    "V03-50",
    "V03-51",
    "V03-52",
    "V03-53",
    "V03-54",
    "V03-55",
    "V03-56",
    "V03-57",
    "V03-58",
    "V03-59",
    "V03-60",
    "V03-61",
    "V03-62",
    "V03-63",
    "V03-64",
    "V04-01/crlf",
    "V04-01/lf",
    "V04-01/no-final-lf",
    "V04-01/rust-crlf",
    "V04-01/rust-lf",
    "V04-01/rust-no-final-lf",
    "V04-02",
    "V04-03",
    "V04-04/65536",
    "V04-04/65536-crlf",
    "V04-04/rust-65536",
    "V04-04/rust-65536-crlf",
    "V04-05",
    "V04-05/rust",
    "V04-06",
    "V04-06/rust",
    "V04-07",
    "V04-07/rust",
    "V04-08",
    "V04-08/rust",
    "V04-09",
    "V04-10",
    "V04-11",
    "V05-01/above-2p53",
    "V05-01/i64-max",
    "V05-01/rust-above-2p53",
    "V05-01/rust-i64-max",
    "V05-02",
    "V05-02/rust",
    "V05-03",
    "V05-03/rust",
    "V05-04",
    "V05-04/rust",
    "V05-05/i64-max-plus-1",
    "V05-05/interval-underflow",
    "V05-05/lost-gt-sent",
    "V05-05/rust-i64-max-plus-1",
    "V05-05/rust-interval-underflow",
    "V05-05/rust-lost-gt-sent",
    "V05-06/after-2099",
    "V05-06/bad-leap-day",
    "V05-06/before-2000",
    "V05-06/offset",
    "V05-06/rust-after-2099",
    "V05-06/rust-bad-leap-day",
    "V05-06/rust-before-2000",
    "V05-06/rust-offset",
    "V05-06/rust-second-60",
    "V05-06/second-60",
    "V05-07/exponent",
    "V05-07/fraction",
    "V05-07/negative",
    "V05-07/rust-exponent",
    "V05-07/rust-fraction",
    "V05-07/rust-negative",
    "V06-01",
    "V06-02",
    "V06-03",
    "V06-04",
    "V06-05",
    "V06-06",
    "V06-07",
    "V06-08",
    "V06-09",
    "V07-01",
    "V07-02",
    "V07-03",
    "V07-04",
    "V07-05",
    "V07-06",
    "V07-07",
    "V07-08",
    "V07-09",
    "V08-01",
    "V08-02",
    "V08-03",
    "V08-04",
    "V08-05",
    "V08-06",
    "V08-07",
    "V08-08",
    "V08-09",
    "V08-10",
    "V09-01/before",
    "V09-01/on-boundary",
    "V09-02",
    "V09-03",
    "V10-01",
    "V10-02",
    "V10-03",
    "V10-04",
    "V11-01/all-null",
    "V11-01/zero-observations",
    "V11-02",
    "V11-03",
    "V11-04",
    "V11-05",
    "V11-06",
    "V11-07",
    "V11-08",
    "V11-09",
    "V11-10",
    "V12-01",
    "V12-02",
    "V12-03",
    "V13-01",
    "V13-02",
    "V13-03",
    "V13-04",
    "V13-05",
    "V13-06",
    "V13-07",
    "V13-08",
    "V13-09",
    "V14-01",
    "V14-02",
    "V14-03/coarse",
    "V14-03/fine",
    "V14-04",
    "V14-05",
    "V15/M01",
    "V15/M02",
    "V15/M03",
    "V15/M04",
    "V15/M05",
    "V15/M06",
    "V15/M07",
    "V15/M08",
    "V15/M09",
    "V15/M10",
    "V15/M11",
    "V15/M12",
    "V15/M13",
    "V15/M14",
    "V15/M15",
    "V15/M16",
    "V15/M17",
    "V15/M18",
    "V15/M19",
    "V15/M20",
    "V15/M21",
    "V15/M22",
    "V15/M23",
    "V15/M24",
    "V15/M25",
    "V15/M26",
    "V15/M27",
    "V15/M28",
    "V15/M29",
    "V15/M30",
    "V15/M31",
    "V16-01",
    "V16-02/depth-32",
    "V16-02/depth-33",
    "V16-03",
    "V16-04",
    "V16-05/extra-lf",
    "V16-05/framing",
    "V16-05/result",
    "V16-06",
    "V16-07",
    "V16-08",
    "V16-09",
    "V16-10",
    "V16-11",
    "V16-12",
    "V16-13",
    "V16-14",
    "V16-15",
    "V16-16",
    "V16-17",
    "V16-18",
    "V16-19",
    "V16-20",
    "V16-21/input-missing",
    "V16-21/manifest-missing",
    "V16-22",
    "V16-23",
    "V16-24",
    "V16-25",
    "V16-26",
    "V16-27",
    "V17-01",
    "V17-02",
    "V17-03",
    "V17-04",
    "V18-01/duplicate",
    "V18-01/escaped-duplicate",
    "V18-01/missing",
    "V18-01/unknown",
    "V18-02/attempt-missing",
    "V18-02/attempt-unknown",
    "V18-02/business_content-ingested_at",
    "V18-02/business_content-missing",
    "V18-02/business_content-unknown",
    "V18-02/generator_config-missing",
    "V18-02/generator_config-unknown",
    "V18-02/logical-missing",
    "V18-02/logical-unknown",
    "V18-03/unknown-profile",
    "V18-03/version-1.0",
    "V18-03/version-2",
    "V18-03/version-string-1",
    "V18-04/curated-nonnull-base_time",
    "V18-04/curated-nonnull-generator_config",
    "V18-04/curated-nonnull-generator_version",
    "V18-04/curated-nonnull-seed",
    "V18-04/normal-null-base_time",
    "V18-04/normal-null-generator_config",
    "V18-04/normal-null-generator_version",
    "V18-04/normal-null-seed",
    "V18-04/null-elsewhere",
    "V18-05/empty",
    "V18-05/leading-zero",
    "V18-05/negative",
    "V18-05/number",
    "V18-05/over-bound",
    "V18-05/plus",
    "V18-06/bad-identifier",
    "V18-06/bad-timestamp",
    "V18-06/hash-63",
    "V18-06/uppercase-hash",
    "V18-06/wrong-mode",
    "V18-07/end-unaligned",
    "V18-07/outside-range",
    "V18-07/reversed",
    "V18-07/start-eq-end",
    "V18-07/start-unaligned",
    "V18-08/item-id-mismatch",
    "V18-08/other-dataset",
    "V18-08/wrong-event-id",
    "V18-08/wrong-payload-hash",
    "V18-09/duplicate-id",
    "V18-09/lost-gt-sent",
    "V18-09/start-at-end",
    "V18-09/start-before-range",
    "V18-10/duplicate",
    "V18-10/gap",
    "V18-10/not-starting-at-0",
    "V18-11/conflict-with-logical",
    "V18-11/conflict-with-valid",
    "V18-11/duplicate-before-valid",
    "V18-11/invalid-with-id",
    "V18-11/invalid-without-reason",
    "V18-11/logical-without-valid",
    "V18-11/lone-conflict",
    "V18-11/two-valid",
    "V18-11/valid-with-reason",
    "V18-11/valid-without-logical",
    "V18-12/planned-duplicate",
    "V18-12/product-over-100000",
    "V18-12/wrong-counts",
    "V18-12/wrong-domain",
    "V18-12/wrong-interval",
    "V18-12/wrong-node-id",
    "V18-12/wrong-region",
    "V18-12/wrong-sequence",
    "V18-12/wrong-time",
    "V18-13/array-root",
    "V18-13/bom",
    "V18-13/invalid-utf8",
    "V18-13/lone-surrogate",
    "V18-13/nan",
    "V18-13/trailing-bytes",
    "V18-14",
    "V18-14/attempts-out-of-order",
    "V18-14/property-order-whitespace",
    "V18-15",
    "V18-16",
    "V18-17/null",
    "V18-17/number",
    "V18-17/object",
    "V18-18/null",
    "V18-18/number",
    "V18-18/object",
    "V18-19",
    "V18-GA02/array",
    "V18-GA02/object",
)


def _load_makefile_targets(repo_root: str) -> set[str]:
    mk = os.path.join(repo_root, "Makefile")
    if not os.path.isfile(mk):
        return set()
    targets: set[str] = set()
    with open(mk, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"^([A-Za-z0-9_.-]+):", line)
            if m and not line.startswith("."):
                targets.add(m.group(1))
    return targets


def _entry_point_targets_tested(repo_root: str) -> set[str]:
    """Inspect test_harness.py AST for executable targets tested in entry-point test."""
    import ast

    th = os.path.join(repo_root, "tests", "harness", "test_harness.py")
    if not os.path.isfile(th):
        return set()
    with open(th, "r", encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=th)
    tested: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "test_entry_points_missing_root_and_unlisted_file":
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    if sub.value in ("verify-approved", "verify", "verify-limits", "mutants"):
                        tested.add(sub.value)
    return tested


def _extract_recipe_expected_verdicts(repo_root: str) -> dict[str, dict[str, Any]]:
    """Independently derive expected recipe verdicts from recipes.py + case.json."""
    rec_py = os.path.join(repo_root, "tests", "harness", "recipes.py")
    if not os.path.isfile(rec_py):
        return {}
    with open(rec_py, "r", encoding="utf-8") as f:
        rtxt = f.read()
    verdicts: dict[str, dict[str, Any]] = {}
    for m in re.finditer(r'if name == "([^"]+)":(.*?)(?=if name == "|raise ValueError)', rtxt, re.S):
        rname, body = m.group(1), m.group(2)
        cj = os.path.join(repo_root, "tests", "fixtures", "curated", rname, "case.json")
        if not os.path.isfile(cj):
            continue
        with open(cj, "rb") as f:
            c = json.loads(f.read().decode("utf-8"))
        mode = c.get("mode")
        if mode == "generator_output":
            verdicts[rname] = {"exit": 0}
        elif mode == "cli_non_result":
            verdicts[rname] = {"exit": 4, "pipe_mode": c.get("pipe_mode")}
        elif mode == "evaluator_result":
            err_m = re.search(r'_write_run_error\(exp_path,.*?"([A-Z_]+)"\)', body)
            if err_m:
                verdicts[rname] = {"exit": 4, "status": "run_error", "run_error_reason": err_m.group(1)}
            else:
                verdicts[rname] = {"exit": 0, "status": "complete", "run_error_reason": None}
    return verdicts


def _max_json_brace_depth(raw: bytes) -> int:
    depth = 0
    best = 0
    in_str = False
    esc = False
    for b in raw:
        if in_str:
            if esc:
                esc = False
            elif b == 0x5C:
                esc = True
            elif b == 0x22:
                in_str = False
            continue
        if b == 0x22:
            in_str = True
        elif b in (0x7B, 0x5B):
            depth += 1
            if depth > best:
                best = depth
        elif b in (0x7D, 0x5D) and depth > 0:
            depth -= 1
    return best


def _check_semantic_invariants(
    eid: str,
    case_dir: str,
    case: dict[str, Any],
    label: str | None,
    sem_checks: dict[str, Any] | None,
) -> list[str]:
    """Verify machine-checkable semantic invariants directly against fixture wire bytes."""
    if not sem_checks:
        return []
    errs: list[str] = []
    files = case.get("files") or {}

    if any(k.startswith("input_line_") for k in sem_checks):
        if label is None:
            return [f"{eid}: semantic check requires #label slot"]
        labels = case.get("labels") or {}
        if label not in labels:
            return [f"{eid}: semantic check missing label {label!r}"]
        slot_idx = int(labels[label])
        in_rel = files.get("input")
        if not in_rel:
            return [f"{eid}: semantic check missing input file"]
        with open(os.path.join(case_dir, in_rel), "rb") as f:
            raw_lines = f.read().split(b"\n")
        if slot_idx < 0 or slot_idx >= len(raw_lines):
            return [f"{eid}: semantic check slot {slot_idx} out of range"]
        line = raw_lines[slot_idx]
        if line.endswith(b"\r"):
            line = line[:-1]
        if "input_line_prefix_hex" in sem_checks:
            want_hex = sem_checks["input_line_prefix_hex"]
            if not line.hex().startswith(want_hex):
                errs.append(f"{eid}: semantic mismatch slot {label!r} prefix {line[:8].hex()!r} != {want_hex!r}")
        if "input_line_exact_hex" in sem_checks:
            want_hex = sem_checks["input_line_exact_hex"]
            if line.hex() != want_hex:
                errs.append(f"{eid}: semantic mismatch slot {label!r} exact hex {line[:16].hex()!r} != {want_hex!r}")
        if "input_line_exact_ascii" in sem_checks:
            want_b = sem_checks["input_line_exact_ascii"].encode("ascii")
            if line != want_b:
                errs.append(f"{eid}: semantic mismatch slot {label!r} exact bytes != {want_b!r}")
        if "input_line_contains_ascii" in sem_checks:
            want_b = sem_checks["input_line_contains_ascii"].encode("ascii")
            if want_b not in line:
                errs.append(f"{eid}: semantic mismatch slot {label!r} missing token {want_b!r}")
        if "input_line_ends_with_ascii" in sem_checks:
            want_b = sem_checks["input_line_ends_with_ascii"].encode("ascii")
            if not line.endswith(want_b):
                errs.append(f"{eid}: semantic mismatch slot {label!r} does not end with {want_b!r}")
        if sem_checks.get("input_line_invalid_utf8") is True:
            try:
                line.decode("utf-8", "strict")
                errs.append(f"{eid}: semantic mismatch slot {label!r} expected invalid UTF-8")
            except UnicodeDecodeError:
                pass
        if "input_line_brace_depth_ge" in sem_checks:
            want_d = int(sem_checks["input_line_brace_depth_ge"])
            got_d = _max_json_brace_depth(line)
            if got_d < want_d:
                errs.append(f"{eid}: semantic mismatch slot {label!r} brace depth {got_d} < {want_d}")

    if any(k.startswith(("manifest_", "attempts_")) for k in sem_checks):
        mf_rel = files.get("manifest")
        if not mf_rel:
            return [*errs, f"{eid}: semantic check missing manifest file"]
        with open(os.path.join(case_dir, mf_rel), "rb") as f:
            raw_mf = f.read()
        mf_body = raw_mf[:-1] if raw_mf.endswith(b"\n") else raw_mf
        if "manifest_has_whitespace" in sem_checks:
            has_ws = any(b in mf_body for b in (0x20, 0x09, 0x0A, 0x0D))
            if has_ws != bool(sem_checks["manifest_has_whitespace"]):
                errs.append(f"{eid}: semantic mismatch manifest_has_whitespace={has_ws}")
        mf_obj = json.loads(raw_mf.decode("utf-8"))
        if "manifest_first_key" in sem_checks:
            first_k = next(iter(mf_obj.keys()), None)
            if first_k != sem_checks["manifest_first_key"]:
                errs.append(f"{eid}: semantic mismatch manifest_first_key {first_k!r} != {sem_checks['manifest_first_key']!r}")
        if "attempts_in_delivery_order" in sem_checks:
            atts = [int(a["delivery_index"]) for a in mf_obj.get("expected_attempts", [])]
            in_order = atts == sorted(atts)
            if in_order != bool(sem_checks["attempts_in_delivery_order"]):
                errs.append(f"{eid}: semantic mismatch attempts_in_delivery_order={in_order} (got {atts})")
        if "manifest_first_attempt_disposition_type" in sem_checks:
            disp = (mf_obj.get("expected_attempts") or [{}])[0].get("expected_disposition")
            got_t = type(disp).__name__
            if got_t != sem_checks["manifest_first_attempt_disposition_type"]:
                errs.append(f"{eid}: semantic mismatch disposition type {got_t!r} != {sem_checks['manifest_first_attempt_disposition_type']!r}")
    return errs


def _validate_coverage_target(
    repo_root: str,
    entry: dict[str, Any],
    recipe_fps: dict[str, Any],
    recipe_names: set[str],
    recipe_verdicts: dict[str, dict[str, Any]],
    mutant_map: dict[str, dict[str, Any]],
    mk_targets: set[str],
    tested_entry_targets: set[str],
    sem_checks: dict[str, Any] | None = None,
) -> list[str]:
    """Validate target existence, label slot integrity, semantic invariants, and expected verdict match."""
    eid = entry["id"]
    kind = entry["kind"]
    target = entry.get("target", "")
    verdict = entry.get("expected_verdict")
    errs: list[str] = []
    if not target:
        return [f"{eid}: missing target"]

    if target.startswith("recipe:"):
        rname = target.split(":", 1)[1]
        if not rname:
            return [f"{eid}: empty recipe target"]
        case_json = os.path.join(repo_root, "tests", "fixtures", "curated", rname, "case.json")
        if entry.get("definition_only") is True:
            if not os.path.isfile(case_json):
                return [f"{eid}: definition-only recipe target missing case.json: {rname}"]
            with open(case_json, "rb") as f:
                c = json.loads(f.read().decode("utf-8"))
            if c.get("mode") != "generator_output":
                return [f"{eid}: definition-only target {rname} is not generator_output"]
            return []
        if rname not in recipe_names:
            errs.append(f"{eid}: unknown recipe {rname!r} (not in recipes.py)")
        if rname not in recipe_fps:
            errs.append(f"{eid}: recipe {rname!r} missing from RECIPE_FINGERPRINTS.json")
        if not os.path.isfile(case_json):
            errs.append(f"{eid}: recipe {rname!r} missing case.json")
        else:
            with open(case_json, "rb") as f:
                c = json.loads(f.read().decode("utf-8"))
            if c.get("recipe") != rname:
                errs.append(f"{eid}: case.json recipe mismatch for {rname!r}")
            # GA05-R2: validate recipe expected_verdict against case.json + recipes.py + RECIPE_FINGERPRINTS.json.
            if not isinstance(verdict, dict):
                errs.append(f"{eid}: recipe target {rname!r} missing expected_verdict")
            elif rname in recipe_verdicts:
                want_v = recipe_verdicts[rname]
                ok_v, msg_v = compare.strict_equal(verdict, want_v)
                if not ok_v:
                    errs.append(f"{eid}: recipe {rname!r} expected_verdict {verdict!r} != {want_v!r} ({msg_v})")
                rfp_ent = recipe_fps.get(rname) or {}
                if kind == "H" and "expected_canonical" in rfp_ent and verdict.get("status") != "complete":
                    errs.append(f"{eid}: recipe {rname!r} has expected_canonical so status must be 'complete'")
                if c.get("mode") in ("evaluator_result", "generator_output") and verdict.get("exit") != int(c["expected_exit"]):
                    errs.append(f"{eid}: recipe {rname!r} expected_verdict.exit {verdict.get('exit')!r} != case exit {c.get('expected_exit')!r}")
        return errs

    if target.startswith("entry:"):
        parts = target.split(":")
        if len(parts) != 3 or parts[1] not in ("missing-root", "unlisted-file"):
            return [f"{eid}: malformed entry target {target!r}"]
        ep_kind, mk_target = parts[1], parts[2]
        if mk_target not in mk_targets:
            errs.append(f"{eid}: Makefile missing target {mk_target!r}")
        if mk_target not in tested_entry_targets:
            errs.append(f"{eid}: entry-point test does not assert target {mk_target!r}")
        exp_rej = "SETUP" if ep_kind == "missing-root" else "FINGERPRINT"
        if not isinstance(verdict, dict) or verdict.get("rejection") != exp_rej:
            errs.append(f"{eid}: entry target expected_verdict.rejection must be {exp_rej!r}")
        return errs

    if target.startswith("mutant:"):
        mid = target.split(":", 1)[1]
        if mid not in mutant_map:
            return [f"{eid}: unknown harness mutant {mid!r}"]
        ment = mutant_map[mid]
        patch_p = os.path.join(repo_root, ment["patch"])
        if not os.path.isfile(patch_p):
            errs.append(f"{eid}: missing mutant patch {ment['patch']!r}")
        if not isinstance(verdict, dict) or verdict.get("correct") != ment["correct_value"] or verdict.get("mutated") != ment["mutated_value"]:
            errs.append(f"{eid}: mutant expected_verdict does not match map.json")
        return errs

    if target.startswith("docs/") and "#" in target:
        doc_rel, anchor = target.split("#", 1)
        doc_p = os.path.join(repo_root, doc_rel)
        if not os.path.isfile(doc_p):
            return [f"{eid}: missing doc target {doc_rel!r}"]
        with open(doc_p, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
        if f'id="{anchor}"' not in txt and f"id='{anchor}'" not in txt:
            errs.append(f"{eid}: missing anchor {anchor!r} in {doc_rel!r}")
        return errs

    # Case (and optional #label) resolution with slot + verdict verification
    if "#" in target:
        case_rel, label = target.split("#", 1)
    else:
        case_rel, label = target, None
    case_dir: str | None = None
    for base in ("tests/fixtures/curated", "tests/fixtures/controls"):
        cand = os.path.join(repo_root, base, case_rel)
        if os.path.isfile(os.path.join(cand, "case.json")):
            case_dir = cand
            break
    if case_dir is None:
        return [f"{eid}: unresolved case target {target!r}"]

    with open(os.path.join(case_dir, "case.json"), "rb") as f:
        c = json.loads(f.read().decode("utf-8"))

    if kind == "X":
        if not isinstance(verdict, dict) or verdict.get("rejection") != c.get("expected_rejection"):
            errs.append(f"{eid}: X expected_verdict.rejection mismatch for {case_rel!r}")
        return errs

    if kind == "H":
        if not isinstance(verdict, dict):
            return [f"{eid}: H row missing expected_verdict"]
        exp_path = os.path.join(case_dir, c["files"]["expected"])
        if not os.path.isfile(exp_path):
            return [f"{eid}: missing expected.json for {case_rel!r}"]
        with open(exp_path, "rb") as f:
            exp = json.loads(f.read().decode("utf-8"))
        if verdict.get("exit") != int(c["expected_exit"]):
            errs.append(f"{eid}: expected_verdict.exit {verdict.get('exit')!r} != case exit {c.get('expected_exit')!r}")
        if verdict.get("status") != exp.get("status"):
            errs.append(f"{eid}: expected_verdict.status {verdict.get('status')!r} != expected {exp.get('status')!r}")
        if verdict.get("run_error_reason") != exp.get("run_error_reason"):
            errs.append(f"{eid}: expected_verdict.run_error_reason mismatch")
        if label is not None:
            labels = c.get("labels", {})
            if label not in labels:
                return [*errs, f"{eid}: missing label {label!r} in {case_rel!r}"]
            slot_idx = str(labels[label])
            atts = ((exp.get("reconciliation") or {}).get("attempts") or [])
            matched = [a for a in atts if a.get("delivery_index") == slot_idx]
            if len(matched) != 1:
                return [*errs, f"{eid}: label {label!r} slot {slot_idx!r} not uniquely present in expected attempts"]
            actual_side = matched[0].get("actual") or {}
            if "disposition" not in verdict or verdict.get("disposition") != actual_side.get("disposition"):
                errs.append(f"{eid}: expected_verdict.disposition {verdict.get('disposition')!r} != slot {slot_idx} {actual_side.get('disposition')!r}")
            if "reason" not in verdict or verdict.get("reason") != actual_side.get("reason"):
                errs.append(f"{eid}: expected_verdict.reason {verdict.get('reason')!r} != slot {slot_idx} {actual_side.get('reason')!r}")
        errs.extend(_check_semantic_invariants(eid, case_dir, c, label, sem_checks))
        return errs

    if label is not None:
        if label not in c.get("labels", {}):
            errs.append(f"{eid}: missing label {label!r} in {case_rel!r}")
    errs.extend(_check_semantic_invariants(eid, case_dir, c, label, sem_checks))
    return errs


def check_coverage(
    repo_root: str,
    gate: str,
    coverage_path: str | None = None,
    bindings_path: str | None = None,
) -> tuple[bool, list[str], dict[str, int]]:
    if gate not in GATE_ORDER:
        return False, [f"invalid gate: {gate}"], {}
    cov_file = coverage_path or os.path.join(repo_root, "tests", "approved", "COVERAGE.json")
    if not os.path.isfile(cov_file):
        return False, ["missing tests/approved/COVERAGE.json"], {}
    bind_file = bindings_path or os.path.join(repo_root, "tests", "approved", "COVERAGE_BINDINGS.json")
    if not os.path.isfile(bind_file):
        return False, ["missing tests/approved/COVERAGE_BINDINGS.json"], {}
    with open(cov_file, "rb") as f:
        cov = compare.parse_strict_json(f.read())
    with open(bind_file, "rb") as f:
        bind_doc = compare.parse_strict_json(f.read())
    entries = cov.get("entries", [])
    bindings_list = bind_doc.get("bindings", [])
    by_id: dict[str, dict[str, Any]] = {}
    bindings_by_id: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    counts = {"total": 0, "reference": 0, "refgen": 0, "stub": 0, "harness": 0, "record": 0, "deferred": 0}

    for b in bindings_list:
        bid = b.get("id")
        if not bid:
            errors.append("binding missing id")
            continue
        if bid in bindings_by_id:
            errors.append(f"duplicate binding id: {bid}")
            continue
        bindings_by_id[bid] = b

    rfp_path = os.path.join(repo_root, "tests", "approved", "RECIPE_FINGERPRINTS.json")
    recipe_fps: dict[str, Any] = {}
    if os.path.isfile(rfp_path):
        with open(rfp_path, "rb") as f:
            recipe_fps = compare.parse_strict_json(f.read()).get("recipes", {})
    import recipes as recipes_mod

    recipe_names = set(recipes_mod.ESTIMATED_BYTES.keys())
    recipe_verdicts = _extract_recipe_expected_verdicts(repo_root)
    mutant_map: dict[str, dict[str, Any]] = {}
    mm_path = os.path.join(repo_root, "tests", "mutants", "harness", "map.json")
    if os.path.isfile(mm_path):
        with open(mm_path, "rb") as f:
            for m in compare.parse_strict_json(f.read()).get("mutants", []):
                mutant_map[m["id"]] = m
    mk_targets = _load_makefile_targets(repo_root)
    tested_entry_targets = _entry_point_targets_tested(repo_root)

    for entry in entries:
        eid = entry.get("id")
        if not eid:
            errors.append("entry missing id")
            continue
        if eid in by_id:
            errors.append(f"duplicate coverage id: {eid}")
            continue
        by_id[eid] = entry

    for req_id in REQUIRED_COVERAGE_IDS:
        if req_id not in by_id:
            errors.append(f"missing required coverage id: {req_id}")
        if req_id not in bindings_by_id:
            errors.append(f"missing authoritative binding for required id: {req_id}")
    for extra_id in sorted(set(by_id) - set(bindings_by_id)):
        errors.append(f"{extra_id}: coverage entry lacks authoritative binding")
    for extra_bid in sorted(set(bindings_by_id) - set(REQUIRED_COVERAGE_IDS)):
        errors.append(f"{extra_bid}: unexpected binding not in REQUIRED_COVERAGE_IDS")

    for eid, entry in sorted(by_id.items()):
        counts["total"] += 1
        kind = entry.get("kind")
        ev = entry.get("gate_a_evidence")
        if kind not in {"H", "G", "N", "X", "R", "T", "O"}:
            errors.append(f"{eid}: invalid kind {kind!r}")
            continue
        if not entry.get("assertion"):
            errors.append(f"{eid}: missing assertion")
        if not entry.get("production_gate"):
            errors.append(f"{eid}: missing production_gate")
        if "parent_id" in entry and (not isinstance(entry["parent_id"], str) or not entry["parent_id"]):
            errors.append(f"{eid}: invalid parent_id")
        if ev in counts:
            counts[ev] += 1
        else:
            errors.append(f"{eid}: invalid gate_a_evidence {ev!r}")
            continue

        # GA05-R2: compare coverage entry strictly against authoritative semantic binding.
        binding = bindings_by_id.get(eid)
        sem_checks: dict[str, Any] | None = None
        if binding is not None:
            sem_checks = binding.get("semantic_checks")
            if entry.get("kind") != binding.get("kind"):
                errors.append(f"{eid}: kind {entry.get('kind')!r} != bound {binding.get('kind')!r}")
            if entry.get("target") != binding.get("target"):
                errors.append(f"{eid}: target {entry.get('target')!r} != bound {binding.get('target')!r}")
            if entry.get("production_gate") != binding.get("production_gate"):
                errors.append(f"{eid}: production_gate {entry.get('production_gate')!r} != bound {binding.get('production_gate')!r}")
            if entry.get("gate_a_evidence") != binding.get("gate_a_evidence"):
                errors.append(f"{eid}: gate_a_evidence {entry.get('gate_a_evidence')!r} != bound {binding.get('gate_a_evidence')!r}")
            if bool(entry.get("definition_only") is True) != bool(binding.get("definition_only") is True):
                errors.append(f"{eid}: definition_only mismatch against authoritative binding")
            if (ev == "deferred") != bool(binding.get("deferred") is True):
                errors.append(f"{eid}: deferred status mismatch against authoritative binding")
            if entry.get("parent_id") != binding.get("parent_id"):
                errors.append(f"{eid}: parent_id mismatch against authoritative binding")
            if entry.get("test_name") != binding.get("test_name"):
                errors.append(f"{eid}: test_name mismatch against authoritative binding")
            if binding.get("expected_verdict") is not None:
                ok_bv, msg_bv = compare.strict_equal(entry.get("expected_verdict"), binding.get("expected_verdict"))
                if not ok_bv:
                    errors.append(f"{eid}: expected_verdict mismatch against authoritative binding ({msg_bv})")
            elif entry.get("expected_verdict") is not None:
                errors.append(f"{eid}: unexpected expected_verdict where binding specifies null")

        if kind == "H":
            if ev != "reference":
                errors.append(f"{eid}: H row must have gate_a_evidence='reference'")
            errors.extend(_validate_coverage_target(repo_root, entry, recipe_fps, recipe_names, recipe_verdicts, mutant_map, mk_targets, tested_entry_targets, sem_checks))
        elif kind == "G":
            if entry.get("definition_only") is True:
                if ev != "deferred":
                    errors.append(f"{eid}: definition-only G row must be 'deferred'")
            elif ev != "refgen":
                errors.append(f"{eid}: G row must have gate_a_evidence='refgen'")
            errors.extend(_validate_coverage_target(repo_root, entry, recipe_fps, recipe_names, recipe_verdicts, mutant_map, mk_targets, tested_entry_targets, sem_checks))
        elif kind == "N":
            if ev != "stub":
                errors.append(f"{eid}: N row must have gate_a_evidence='stub'")
            errors.extend(_validate_coverage_target(repo_root, entry, recipe_fps, recipe_names, recipe_verdicts, mutant_map, mk_targets, tested_entry_targets, sem_checks))
        elif kind == "X":
            if ev != "harness":
                errors.append(f"{eid}: X row must have gate_a_evidence='harness'")
            errors.extend(_validate_coverage_target(repo_root, entry, recipe_fps, recipe_names, recipe_verdicts, mutant_map, mk_targets, tested_entry_targets, sem_checks))
        elif kind in {"R", "T"}:
            if ev != "deferred":
                errors.append(f"{eid}: {kind} row must be 'deferred' at Gate A")
            if not entry.get("test_name"):
                errors.append(f"{eid}: {kind} row missing exact test_name")
        elif kind == "O":
            if ev not in {"record", "deferred"}:
                errors.append(f"{eid}: O row must have gate_a_evidence 'record' or 'deferred'")
            if ev == "record":
                errors.extend(_validate_coverage_target(repo_root, entry, recipe_fps, recipe_names, recipe_verdicts, mutant_map, mk_targets, tested_entry_targets, sem_checks))

    if not REQUIRED_COVERAGE_IDS:
        errors.append("REQUIRED_COVERAGE_IDS is empty")
    return len(errors) == 0, errors, counts


# --- Case discovery & CLI ---

def discover_cases(repo_root: str, tier: str) -> list[str]:
    """Return sorted case.json paths for tier in ('small', 'large')."""
    found: list[str] = []
    for base in ("tests/fixtures/curated", "tests/fixtures/controls"):
        root = os.path.join(repo_root, base)
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            cj = os.path.join(root, name, "case.json")
            if not os.path.isfile(cj):
                continue
            with open(cj, "rb") as f:
                c = json.loads(f.read().decode("utf-8"))
            c_tier = c.get("tier", "small")
            if c_tier == tier:
                found.append(cj)
    return found


def default_eval_cmd(repo_root: str, gate: str) -> list[str]:
    if gate == "A":
        return [PYTHON_BIN, "-I", "-B", os.path.join(repo_root, "tests", "reference", "oracle.py")]
    return [os.path.join(repo_root, "build", "np-eval")]


def default_gen_cmd(repo_root: str, gate: str) -> list[str]:
    if gate == "A":
        return [PYTHON_BIN, "-I", "-B", os.path.join(repo_root, "tests", "reference", "refgen.py")]
    return [os.path.join(repo_root, "build", "np-gen")]


def _default_scratch_root(repo_root: str) -> str:
    p = os.path.join(repo_root, "build", "harness-scratch")
    os.makedirs(p, exist_ok=True)
    return p


def _print_result(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, sort_keys=True) + "\n")


def cmd_preflight(args: argparse.Namespace) -> int:
    repo_root = os.path.abspath(args.repo_root)
    approved_root = os.environ.get("APPROVED_ROOT")
    try:
        (fp_table, _rf, _b), _pstats = _run_preflight_monitored(repo_root, approved_root)
    except HarnessRejection as rej:
        sys.stderr.write(f"rejected:{rej.stage} {rej.detail}\n")
        return 4 if rej.stage == "SETUP" else 1
    sys.stdout.write(f"preflight:ok files={len(fp_table)}\n")
    return 0


def cmd_coverage(args: argparse.Namespace) -> int:
    repo_root = os.path.abspath(args.repo_root)
    ok, errors, counts = check_coverage(repo_root, args.gate, args.coverage_file)
    if not ok:
        for err in errors:
            sys.stderr.write(f"coverage:error {err}\n")
        return 1
    _print_result({"coverage": "ok", "gate": args.gate, "counts": counts})
    return 0


def cmd_verify(args: argparse.Namespace, tier: str) -> int:
    repo_root = os.path.abspath(args.repo_root)
    if args.gate not in GATE_ORDER:
        sys.stderr.write("rejected:SETUP invalid GATE\n")
        return 4
    approved_root = os.environ.get("APPROVED_ROOT")
    try:
        (fp_table, recipe_fps, bindings), preflight_stats = _run_preflight_monitored(repo_root, approved_root)
    except HarnessRejection as rej:
        sys.stderr.write(f"rejected:{rej.stage} {rej.detail}\n")
        return 4 if rej.stage == "SETUP" else 1

    if tier == "large":
        avail = available_memory_bytes()
        if avail is None:
            sys.stderr.write("rejected:SETUP required available memory measurement unavailable\n")
            return 4
        free_disk = free_disk_bytes(repo_root)
        if avail < PREFLIGHT_MIN_AVAIL_MEM:
            sys.stderr.write(f"rejected:RESOURCE_BUDGET available memory {avail} < {PREFLIGHT_MIN_AVAIL_MEM}\n")
            return 1
        if free_disk < PREFLIGHT_MIN_FREE_DISK:
            sys.stderr.write(f"rejected:RESOURCE_BUDGET free disk {free_disk} < {PREFLIGHT_MIN_FREE_DISK}\n")
            return 1

    scratch_root = _default_scratch_root(repo_root)
    eval_cmd = default_eval_cmd(repo_root, args.gate)
    gen_cmd = default_gen_cmd(repo_root, args.gate)
    case_paths = discover_cases(repo_root, tier)
    results: list[dict[str, Any]] = []
    all_phases: dict[str, dict[str, Any] | None] = {"preflight": preflight_stats}
    all_ok = True
    for cp in case_paths:
        res = run_case(
            repo_root,
            cp,
            approved_root,
            fp_table,
            recipe_fps,
            bindings,
            eval_cmd,
            gen_cmd,
            scratch_root,
        )
        results.append(res)
        for pk, pv in (res.get("phase_stats") or {}).items():
            all_phases[f"{res['id']}.{pk}"] = pv
        if res.get("stats") and "subject" not in (res.get("phase_stats") or {}):
            all_phases[f"{res['id']}.subject"] = res["stats"]
        if not res["test_passed"]:
            all_ok = False
    summary = {
        "gate": args.gate,
        "tier": tier,
        "total": len(results),
        "passed": sum(1 for r in results if r["test_passed"]),
        "failed": sum(1 for r in results if not r["test_passed"]),
        "preflight_stats": preflight_stats,
        "aggregate_stats": _aggregate_phase_stats(all_phases),
        "results": results,
    }
    _print_result(summary)
    return 0 if all_ok else 1


def cmd_run_case(args: argparse.Namespace) -> int:
    repo_root = os.path.abspath(args.repo_root)
    approved_root = os.environ.get("APPROVED_ROOT")
    try:
        (fp_table, recipe_fps, bindings), _pstats = _run_preflight_monitored(repo_root, approved_root)
    except HarnessRejection as rej:
        _print_result(
            {
                "id": os.path.basename(os.path.dirname(os.path.abspath(args.case))),
                "outcome": f"rejected:{rej.stage}",
                "test_passed": False,
                "detail": rej.detail,
            }
        )
        return 4 if rej.stage == "SETUP" else 1
    scratch_root = args.scratch_root or _default_scratch_root(repo_root)
    os.makedirs(scratch_root, exist_ok=True)
    eval_cmd = default_eval_cmd(repo_root, args.gate)
    gen_cmd = default_gen_cmd(repo_root, args.gate)
    res = run_case(
        repo_root,
        os.path.abspath(args.case),
        approved_root,
        fp_table,
        recipe_fps,
        bindings,
        eval_cmd,
        gen_cmd,
        scratch_root,
        raw_outcome_mode=args.raw_outcome,
    )
    _print_result(res)
    return 0 if res["test_passed"] else 1


def cmd_guard(args: argparse.Namespace) -> int:
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        sys.stderr.write("rejected:SETUP missing command after guard --\n")
        return 4
    repo_root = os.path.abspath(args.repo_root)
    scratch_root = _default_scratch_root(repo_root)
    run_dir = tempfile.mkdtemp(prefix="guard-", dir=scratch_root)
    stdout_path = os.path.join(run_dir, "stdout.bin")
    stderr_path = os.path.join(run_dir, "stderr.bin")
    try:
        stats = run_monitored_command(
            cmd,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            scratch_dirs=[os.path.join(repo_root, "build")],
            cleanup_on_breach=[run_dir],
        )
        if os.path.isfile(stdout_path):
            with open(stdout_path, "rb") as f:
                sys.stdout.buffer.write(f.read())
        if os.path.isfile(stderr_path):
            with open(stderr_path, "rb") as f:
                sys.stderr.buffer.write(f.read())
        if stats["breach_stage"] is not None:
            sys.stderr.write(f"rejected:{stats['breach_stage']} {stats['breach_detail']}\n")
            return 4
        return int(stats["exit_code"])
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run.py", description="NetworkPulse M1 harness")
    sub = parser.add_subparsers(dest="subcmd", required=True)

    p_pre = sub.add_parser("preflight")
    p_pre.add_argument("--repo-root", default=".")

    p_cov = sub.add_parser("coverage")
    p_cov.add_argument("--repo-root", default=".")
    p_cov.add_argument("--gate", required=True)
    p_cov.add_argument("--coverage-file", default=None)

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--repo-root", default=".")
    p_ver.add_argument("--gate", required=True)

    p_lim = sub.add_parser("verify-limits")
    p_lim.add_argument("--repo-root", default=".")
    p_lim.add_argument("--gate", required=True)

    p_rc = sub.add_parser("run-case")
    p_rc.add_argument("--repo-root", default=".")
    p_rc.add_argument("--case", required=True)
    p_rc.add_argument("--gate", default="A")
    p_rc.add_argument("--scratch-root", default=None)
    p_rc.add_argument("--raw-outcome", action="store_true")

    p_g = sub.add_parser("guard")
    p_g.add_argument("--repo-root", default=".")
    p_g.add_argument("cmd", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.subcmd == "preflight":
        return cmd_preflight(args)
    if args.subcmd == "coverage":
        return cmd_coverage(args)
    if args.subcmd == "verify":
        return cmd_verify(args, "small")
    if args.subcmd == "verify-limits":
        return cmd_verify(args, "large")
    if args.subcmd == "run-case":
        return cmd_run_case(args)
    if args.subcmd == "guard":
        return cmd_guard(args)
    return 4


if __name__ == "__main__":
    raise SystemExit(main())
