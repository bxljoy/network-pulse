"""Go and Rust mutants M05-M31 (plan 9.4, Gates B and C).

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

An `also` list names further detectors for the same patch. Every one must catch the mutant.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from typing import Any, Callable

import host_check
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


def _pluck(value: Any, path: str) -> Any:
    """Follows a dotted path. `*` collects from every item of a list."""
    key, _, rest = path.partition(".")
    if not key or value is None:
        return value
    if key == "*":
        return [_pluck(item, rest) for item in value]
    return _pluck(value[key], rest)


def _observe_case(record: str, entry: dict[str, Any]) -> dict[str, Any]:
    """The recorded exit code plus the values that the mutant should change."""
    field = entry["field"]
    seen: dict[str, Any] = {"exit": json.loads(_read(os.path.join(record, "exit")))}
    if "observe" in entry:
        try:
            result = json.loads(_read(os.path.join(record, "stdout")))
        except ValueError:
            return seen  # a crash leaves no result; the exit code shows it
        seen.update({path: _pluck(result, path) for path in entry["observe"]})
    elif field == "interval_us":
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


def wrong_answer(report: dict[str, Any], exit_code: int) -> bool:
    """Whether the harness rejected a case for its answer: a wrong result or a wrong exit code.

    A timeout, a resource limit or a setup error also rejects a case, but proves nothing.
    """
    if report["outcome"] == "rejected:RESULT_MISMATCH":
        return True
    wrong_exit = rf"exit {exit_code} != expected \d+|expected exit \d+, got {exit_code}"
    return report["outcome"] == "rejected:PROCESS" and re.fullmatch(wrong_exit, report["detail"]) is not None


def failed_on(stderr: str, seen: str) -> bool:
    """Whether a Rust test ended in one `assert_eq!` whose left side is the value it printed."""
    left = re.findall(r"^ *left: (.*)$", stderr, re.MULTILINE)
    return stderr.count("panicked at") == 1 and [v.strip('"') for v in left] == [seen.rpartition("=")[2]]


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

    def _require_host(self, entry: dict[str, Any]) -> None:
        """A large case needs 8 GiB of memory and 5 GiB of disk, as in `verify-limits` (plan 10.2)."""
        if entry["detector_kind"] != "case":
            return
        if json.loads(_read(os.path.join(self.repo_root, entry["detector"])))["tier"] != "large":
            return
        problem = host_check.problem(self.repo_root)
        if problem:
            raise MutantError(f"{problem}; not run")

    def _require_scratch(self) -> None:
        """Checks before the source copy that it still fits (plan 10.2)."""
        incoming = harness_run.dir_logical_bytes([os.path.join(self.repo_root, folder) for folder in COPIED])
        used = harness_run.dir_logical_bytes(harness_run._all_scratch_dirs(self.repo_root, self.scratch))
        if used + incoming > harness_run.SCRATCH_LIMIT_BYTES:
            raise MutantError(f"RESOURCE_BUDGET scratch {used} plus copy {incoming}; not copied")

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
            # A new file each time: macOS may kill a signed binary that was overwritten.
            if os.path.exists(real):
                os.remove(real)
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
            if code != 0 and not failed_on(err.decode(errors="replace"), seen[-1]):
                raise MutantError(f"{phase}: failed for another reason: {err.decode(errors='replace')[-600:]}")
            return code == 0, seen[-1]

        record = os.path.join(copy, "build", "record")
        shutil.rmtree(record, ignore_errors=True)
        code, out, err = self._run(phase, [
            PY, "-I", "-B", os.path.join(self.repo_root, "tests/harness/run.py"), "run-case",
            "--repo-root", copy, "--case", os.path.join(copy, entry["detector"]), "--gate", entry["gate"],
        ])
        if not os.path.isdir(record):
            raise MutantError(f"{phase}: the program did not run: {(out + err).decode(errors='replace')[-600:]}")
        seen = _observe_case(record, entry)
        if seen["exit"] < 0 or seen["exit"] == RUST_PANIC_EXIT:
            raise MutantError(f"{phase}: the program crashed")
        report = json.loads(out)
        if report["test_passed"] != (code == 0):
            raise MutantError(f"{phase}: exit {code} does not agree with the report")
        if code != 0 and not wrong_answer(report, seen["exit"]):
            raise MutantError(f"{phase}: {report['outcome']} {report['detail']}")
        return code == 0, seen

    def test(self, entry: dict[str, Any]) -> dict[str, Any]:
        mid = entry["id"]
        checks = [entry, *({**entry, **more} for more in entry.get("also", []))]
        result = {key: entry[key] for key in ("id", "coverage_id", "description", "field", "correct_value", "mutated_value")}
        result["test_name"] = f"mutant_{mid}"
        copy = tempfile.mkdtemp(prefix=f"{mid}-", dir=self.scratch)
        try:
            for check in checks:
                self._require_host(check)
            self._require_scratch()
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
            # reuse the previous mutant's binary. Each profile needs its own call: without
            # --release, `clean -p` leaves the release build in place.
            for profile in ("dev", "release"):
                self._must(f"{mid}.clean_{profile}", [
                    "cargo", "clean", "-p", "np-engine", "--profile", profile, "--locked", "--offline",
                    "--manifest-path", os.path.join(copy, "engine/Cargo.toml")])
            self._build(f"{mid}.build", copy, entry)
            result["unmodified"] = []
            for i, check in enumerate(checks):
                passed, seen = self._detect(f"{mid}.unmodified.{i}", copy, check)
                result["unmodified"].append({"coverage_id": check["coverage_id"], "passed": passed, "observed": seen})
                if not passed or seen != check["correct_value"]:
                    raise MutantError(f"the unmodified detector {check['coverage_id']} is not correct")
            self._must(f"{mid}.patch", ["patch", "-p1", "--fuzz=0", "-d", copy, "-i", os.path.join(self.repo_root, entry["patch"])])
            self._build(f"{mid}.mutant_build", copy, entry)
            result["mutant"], caught = [], []
            for i, check in enumerate(checks):
                passed, seen = self._detect(f"{mid}.mutant.{i}", copy, check)
                result["mutant"].append({"coverage_id": check["coverage_id"], "passed": passed, "observed": seen})
                caught.append(not passed and seen == check["mutated_value"])
            result["caught"] = all(caught)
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
