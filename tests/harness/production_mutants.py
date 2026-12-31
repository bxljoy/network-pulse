"""Go and Rust mutants M05-M17 (plan 9.4, Gate B).

Each mutant runs alone in a fresh copy of the source:

1. build the unmodified copy; its detector must pass and show the correct value;
2. apply one patch and build again;
3. run the same detector; it must fail and show exactly the recorded wrong value.

A patch that does not apply, a build error, a crash or a timeout is an error of the mutant,
never a catch. There are two kinds of detector:

- `case`: a frozen case through the unmodified harness. A small recorder stands in front of
  the program and keeps its exit code and output, because the harness reports only the
  rejection stage, not the wrong value.
- `cargo_test`: a library test that prints `observed <value>` before it asserts.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from typing import Any, Callable

import run as harness_run

PY = harness_run.PYTHON_BIN
TOOLCHAIN = "1.101.0-aarch64-apple-darwin"
COPIED = ("docs/specs", "tests/approved", "tests/fixtures", "tests/reference", "tests/harness",
          "tests/mutants/harness", "simulator", "engine")
RUST_PANIC_EXIT = 101

RECORDER = f"""#!{PY} -IB
import json, os, shutil, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
name = os.path.basename(__file__)
args = sys.argv[1:]
done = subprocess.run([os.path.join(here, "real", name), *args], stdout=subprocess.PIPE)
record = os.path.join(here, "record")
shutil.rmtree(record, ignore_errors=True)
os.makedirs(record)
for flag, copy in (("--out-input", "input"), ("--out-manifest", "manifest")):
    if flag in args[:-1]:
        path = args[args.index(flag) + 1]
        if os.path.isfile(path):
            shutil.copyfile(path, os.path.join(record, copy))
with open(os.path.join(record, "stdout"), "wb") as f:
    f.write(done.stdout)
with open(os.path.join(record, "exit"), "w") as f:
    json.dump(done.returncode, f)
sys.stdout.buffer.write(done.stdout)
sys.exit(done.returncode if done.returncode >= 0 else 101)
"""


class MutantError(Exception):
    """The mutant could not be tested. This is never a catch."""


def _read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _observe_case(record: str, field: str) -> dict[str, Any]:
    """The recorded exit code plus the one field that the mutant should change."""
    seen: dict[str, Any] = {"exit": json.loads(_read(os.path.join(record, "exit")))}
    if field == "interval_us":
        first = json.loads(_read(os.path.join(record, "input")).split(b"\n")[0])
        manifest = json.loads(_read(os.path.join(record, "manifest")))
        seen["input"] = str(first["interval_us"])
        seen["manifest"] = manifest["generator_config"]["interval_us"]
    elif field == "logical_order":
        manifest = json.loads(_read(os.path.join(record, "manifest")))
        ids = "\n".join(entry["event_id"] for entry in manifest["expected_logical"])
        seen["sha256"] = hashlib.sha256(ids.encode()).hexdigest()
    elif field == "run_error_reason":
        seen[field] = json.loads(_read(os.path.join(record, "stdout")))[field]
    elif field == "input_sha256":
        seen[field] = json.loads(_read(os.path.join(record, "stdout")))["snapshot"][field]
    elif field != "exit":
        raise MutantError(f"unknown field {field}")
    return seen


class Runner:
    def __init__(self, repo_root: str, approved_root: str, scratch: str) -> None:
        self.repo_root = repo_root
        self.scratch = scratch
        self.stats: dict[str, dict[str, Any]] = {}
        home = os.path.expanduser("~")
        self.env = dict(
            os.environ,
            APPROVED_ROOT=approved_root,
            RUSTUP_TOOLCHAIN=TOOLCHAIN,
            PATH=f"{home}/.rustup/toolchains/{TOOLCHAIN}/bin:{os.environ['PATH']}",
            CARGO_NET_OFFLINE="true",
            CARGO_TARGET_DIR=os.path.join(scratch, "cargo"),
            GOCACHE=os.path.join(scratch, "gocache"),
            GOTOOLCHAIN="local",
            GOPROXY="off",
        )

    def _run(self, phase: str, cmd: list[str]) -> tuple[int, bytes, bytes]:
        """Runs one command under the harness's resource monitor."""
        logs = tempfile.mkdtemp(prefix="log-", dir=self.scratch)
        out, err = os.path.join(logs, "out"), os.path.join(logs, "err")
        try:
            stats = harness_run.run_monitored_command(
                cmd, stdout_path=out, stderr_path=err,
                scratch_dirs=harness_run._all_scratch_dirs(self.repo_root, self.scratch),
                env=self.env,
            )
            self.stats[phase] = stats
            if stats["breach_stage"] is not None:
                raise MutantError(f"{phase}: {stats['breach_stage']} {stats['breach_detail']}")
            if stats["terminated_by_signal"]:
                raise MutantError(f"{phase}: ended by a signal")
            return stats["exit_code"], _read(out), _read(err)
        finally:
            shutil.rmtree(logs, ignore_errors=True)

    def _must(self, phase: str, cmd: list[str]) -> None:
        code, out, err = self._run(phase, cmd)
        if code != 0:
            raise MutantError(f"{phase} failed ({code}): {(out + err).decode(errors='replace')[-600:]}")

    def _require_memory(self, entry: dict[str, Any]) -> None:
        """A large case needs 8 GiB available, as in `verify-limits` (plan 10.2)."""
        if entry["detector_kind"] != "case":
            return
        if json.loads(_read(os.path.join(self.repo_root, entry["detector"])))["tier"] != "large":
            return
        available = harness_run.available_memory_bytes()
        if available is None or available < harness_run.PREFLIGHT_MIN_AVAIL_MEM:
            raise MutantError(f"RESOURCE_BUDGET available memory {available}; not run")

    def _build(self, phase: str, copy: str, entry: dict[str, Any]) -> None:
        crate = ["--locked", "--offline", "--manifest-path", os.path.join(copy, "engine/Cargo.toml")]
        if entry["detector_kind"] == "cargo_test":
            self._must(phase, ["cargo", "test", "--no-run", "--test", entry["test_target"], *crate])
            return
        program = entry["program"]
        real = os.path.join(copy, "build", "real", program)
        if program == "np-gen":
            self._must(phase, ["go", "-C", os.path.join(copy, "simulator"), "build", "-o", real, "./cmd/np-gen"])
        else:
            self._must(phase, ["cargo", "build", "--release", *crate])
            shutil.copy(os.path.join(self.scratch, "cargo", "release", program), real)

    def _detect(self, phase: str, copy: str, entry: dict[str, Any]) -> tuple[bool, Any]:
        """Returns whether the detector passed, and the value it saw."""
        if entry["detector_kind"] == "cargo_test":
            code, out, err = self._run(phase, [
                "cargo", "test", "--locked", "--offline",
                "--manifest-path", os.path.join(copy, "engine/Cargo.toml"),
                "--test", entry["test_target"], entry["test_name"], "--", "--exact", "--nocapture",
            ])
            # libtest ends its own line after "... ", so the marker may not start a line.
            seen = [line.split("observed ", 1)[1].strip()
                    for line in out.decode().splitlines() if "observed " in line]
            if code not in (0, RUST_PANIC_EXIT) or not seen:
                raise MutantError(f"{phase}: test did not run ({code}): {err.decode(errors='replace')[-600:]}")
            if code == 0 and set(seen) != {seen[-1]}:
                raise MutantError(f"{phase}: a passing test saw different values {seen}")
            return code == 0, seen[-1]

        record = os.path.join(copy, "build", "record")
        shutil.rmtree(record, ignore_errors=True)
        code, out, err = self._run(phase, [
            PY, "-I", "-B", os.path.join(self.repo_root, "tests/harness/run.py"), "run-case",
            "--repo-root", copy, "--case", os.path.join(copy, entry["detector"]), "--gate", "B",
        ])
        if not os.path.isdir(record):
            raise MutantError(f"{phase}: the program did not run: {(out + err).decode(errors='replace')[-600:]}")
        seen = _observe_case(record, entry["field"])
        if seen["exit"] < 0 or seen["exit"] == RUST_PANIC_EXIT:
            raise MutantError(f"{phase}: the program crashed")
        return json.loads(out)["test_passed"] and code == 0, seen

    def test(self, entry: dict[str, Any]) -> dict[str, Any]:
        mid = entry["id"]
        result = {key: entry[key] for key in ("id", "coverage_id", "description", "field", "correct_value", "mutated_value")}
        result["test_name"] = f"mutant_{mid}"
        copy = tempfile.mkdtemp(prefix=f"{mid}-", dir=self.scratch)
        try:
            self._require_memory(entry)
            for folder in COPIED:
                shutil.copytree(os.path.join(self.repo_root, folder), os.path.join(copy, folder),
                                ignore=shutil.ignore_patterns("target"))
            if entry["detector_kind"] == "case":
                os.makedirs(os.path.join(copy, "build", "real"))
                recorder = os.path.join(copy, "build", entry["program"])
                with open(recorder, "w", encoding="utf-8") as f:
                    f.write(RECORDER)
                os.chmod(recorder, 0o755)
            # The shared target folder keeps the dependencies. The crate itself must go:
            # Cargo judges freshness by timestamps, which a copy preserves, so it would
            # reuse the previous mutant's binary.
            self._must(f"{mid}.clean", ["cargo", "clean", "-p", "np-engine", "--locked", "--offline",
                                        "--manifest-path", os.path.join(copy, "engine/Cargo.toml")])
            self._build(f"{mid}.build", copy, entry)
            passed, seen = self._detect(f"{mid}.unmodified", copy, entry)
            result["unmodified"] = {"passed": passed, "observed": seen}
            if not passed or seen != entry["correct_value"]:
                raise MutantError("the unmodified detector is not correct")
            self._must(f"{mid}.patch", ["patch", "-p1", "--fuzz=0", "-d", copy, "-i", os.path.join(self.repo_root, entry["patch"])])
            self._build(f"{mid}.mutant_build", copy, entry)
            passed, seen = self._detect(f"{mid}.mutant", copy, entry)
            result["mutant"] = {"passed": passed, "observed": seen}
            result["caught"] = not passed and seen == entry["mutated_value"]
        except MutantError as error:
            result["caught"] = False
            result["error"] = str(error)
        finally:
            shutil.rmtree(copy, ignore_errors=True)
        return result


def run_production_mutants(
    repo_root: str, gate_due: Callable[[str], bool], approved_root: str, scratch: str,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    runner = Runner(repo_root, approved_root, scratch)
    results = []
    for language in ("go", "rust"):
        with open(os.path.join(repo_root, "tests", "mutants", language, "map.json"), "rb") as f:
            entries = json.load(f)["mutants"]
        results += [runner.test(entry) for entry in entries if gate_due(entry["gate"])]
    return results, runner.stats
