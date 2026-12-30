# NetworkPulse M1 Harness Interface (`INTERFACE.md`)

This document is the black-box contract for using `tests/harness/run.py` and
`tests/harness/mutants.py`. Production authors interact with the harness through
this interface and must not read `oracle.py`, `refgen.py`,
`tests/reference/test_*.py`, or `recipes.py`.

## 1. Entry points and `APPROVED_ROOT`

All acceptance commands run offline via `/opt/homebrew/bin/python3.14 -I -B` and
require the environment variable `APPROVED_ROOT` set to the SHA-256 hex digest
of `tests/approved/FINGERPRINTS.sha256`. There is no default; a missing or empty
`APPROVED_ROOT` is rejected at `SETUP` (exit 4).

```text
make verify-approved                   # shell diagnostic + run.py preflight
make verify GATE=A|B|C|D               # verify-approved + all small cases
make verify-limits GATE=A|B|C|D        # verify-approved + large recipes sequentially
make coverage-check GATE=A|B|C|D       # run.py coverage --gate <GATE>
make mutants GATE=A|B|C|D              # verify-approved + mutants + clean rerun
run.py guard -- <command...>           # run command under the resource monitor
```

Full preflight executes at every acceptance entry point:
1. Require non-empty `APPROVED_ROOT` (`SETUP`).
2. Compare `SHA-256(tests/approved/FINGERPRINTS.sha256)` with `APPROVED_ROOT` (`APPROVAL_ROOT`).
3. Verify every entry in `FINGERPRINTS.sha256`, reject symlinks/duplicates/traversal,
   and reject any unlisted file under `tests/fixtures/` or `tests/approved/` other
   than `FINGERPRINTS.sha256` itself (`FINGERPRINT`).
4. Only then read `RECIPE_FINGERPRINTS.json`, `namespace_bindings.json`, cases, or
   expected results.

## 2. Case modes (`case.json`)

Every case directory contains a `case.json` declaring exactly one `mode`:

| Mode | Purpose | Acceptance rule |
|---|---|---|
| `evaluator_result` | Any run producing normative JSON (including `run_error`) | Normal exit equals `expected_exit`; stdout passes strict JSON parsing and strict typed equality (or canonical digest + size for large results) |
| `generator_output` | `np-gen` / `refgen.py` success | Normal exit 0; both output files exist and match frozen bytes (or frozen SHA-256 and byte size for recipes). Stdout is not parsed. The harness always passes fresh paths inside a new `tempfile.mkdtemp` directory; `tests/reference/refgen.py` assumes fresh output paths, while production Go `np-gen`'s no-overwrite and publication-cleanup rules are verified at Gate B. |
| `cli_non_result` | Usage errors (`sub_kind="usage"`) and failed stdout (`sub_kind="failed_stdout"`) | Normal exit **4**; stderr contains none of `forbidden_stderr_markers`. For `usage`: stdout empty, stderr non-empty, no `must_not_exist` file created. For `failed_stdout`: partial stdout allowed (never accepted); stderr may be empty. Gate A failed-stdout stubs exit 4 only after catching `BrokenPipeError`/`EPIPE`. On `closed_pipe` with a Gate A stub, the harness runs the same pinned stub with an open reader (requiring exit 0 and exact `expected_open_stdout` bytes) and with a closed reader (requiring exit 4 and a fresh invocation-correlated nonce evidence file under `NP_TEST_WRITE_EVIDENCE`/`NP_TEST_WRITE_NONCE`; test-only and never passed to production binaries), alongside the separate normative real-oracle `OK0` control. On `midway_pipe`, the reader must observe at least `midway_read_bytes` and rejects the captured prefix as incomplete JSON (`RESULT_SYNTAX`). |
| `harness_rejection` | Tampered fixture controls | Steps 1–3 stop at exactly `expected_rejection`. If `evaluator_alone` is true, the evaluator is also run directly against the control's own `expected.json`. |

## 3. Outcomes and rejection stages

Every case reports `outcome` separately from `test_passed`:
- `outcome`: `"accepted"` or `"rejected:<STAGE>"`
- `test_passed`: boolean indicating whether the test expectation was met (for
  example, a `harness_rejection` control expecting `FINGERPRINT` has
  `outcome: "rejected:FINGERPRINT"` and `test_passed: true`; the underlying run
  is never accepted).

Rejection stages, in order (`SETUP` may fire at any step):
1. `APPROVAL_ROOT`
2. `FINGERPRINT`
3. `NAMESPACE_BINDING`
4. `SETUP`
5. `RESOURCE_BUDGET`
6. `PROCESS`
7. `RESULT_SYNTAX`
8. `RESULT_MISMATCH`

A signal, crash, timeout, exit 101, or `SETUP` failure is never a pass in any mode.

## 4. Strict parsing, typed comparison, and canonical form

- **Strict parsing (`RESULT_SYNTAX`):** rejects UTF-8 BOM, invalid UTF-8,
  unescaped control characters, invalid escapes, lone surrogates, duplicate
  decoded object keys, floats, exponents, `-0`, leading zeros, `NaN`, `Infinity`,
  trailing content, multiple values, empty input, and integers exceeding 4,300 digits.
- **Strict typed equality (`RESULT_MISMATCH`):** requires `type(a) is type(b)` at
  every node (`True` never equals `1`), identical key sets, identical array order,
  and equal leaf values.
- **Canonical form (large results):** sorted object keys, compact separators
  (`,` and `:`), ASCII-escaped strings, no trailing LF, array order preserved.
  Large stdout files are validated strictly via mmap and hashed element-by-element
  without holding two full parsed results in memory, then compared by both SHA-256
  and canonical byte length against `expected_canonical` in
  `tests/approved/RECIPE_FINGERPRINTS.json`.

## 5. Recipe fingerprints (`tests/approved/RECIPE_FINGERPRINTS.json`)

Each recipe entry maps logical names (`input`, `manifest`, `expected`) to either:
- `{"sha256": "<64 lowercase hex>", "size": <byte count>}`
- `{"absent": true}` (file must not exist before running)

Large evaluator results additionally include:
- `"expected_canonical": {"sha256": "<64 lowercase hex>", "size": <byte count>}`

## 6. Resource monitoring and limits

- Limits across all verification processes together: **4 GiB** resident memory,
  **2 GiB** logical scratch (including sparse files via `st_size`).
- Large-run preflight (`verify-limits`): requires at least **8 GiB** available
  memory and **5 GiB** free disk; if available memory cannot be obtained, fails
  visibly with `SETUP` (exit 4); if below thresholds, stops with `RESOURCE_BUDGET`.
- One heavy child runs at a time, wrapped in `/usr/bin/time -l` (for peak RSS in
  bytes and elapsed wall time) while the harness polls `libproc` (`proc_listchildpids`
  and `proc_pidinfo(PROC_PIDTASKINFO)` / `PROC_PIDTBSDINFO`) to sum RSS strictly
  across the harness process and its verified live descendants (never unrelated
  process-group members). If `libproc` or `/usr/bin/time -l` peak RSS is
  unavailable on a normal run, the harness fails visibly with `SETUP`.
- Measurement scope and termination scope are separate: breach termination signals
  only owned child sessions (`start_new_session=True`) and verified descendants
  with start-time matching, never the invoking shell, Make process, parent, or
  unrelated process-group members.
- Relevant phases are individually supervised via cancellable child sessions
  (`run_monitored_command`, `start_new_session=True`) with pre-launch budget
  enforcement and aggregated (`preflight` in `run.py`, `verify`, `run-case`,
  `V01-12`, and `mutants.py`; `shasum` diagnostics in `verify-approved` via
  `run.py guard --` preserving exact failure classification without appending
  `rejected:FINGERPRINT` to `RESOURCE_BUDGET` or `SETUP` breaches;
  `recipe_build`; `fingerprint` (IPC files stored inside tracked scratch roots
  and cleaned in `finally:`, with enforced RSS/scratch budgets and prompt
  termination even on `HarnessRejection` paths); `namespace` (all ordinary
  fixture, recipe, and tamper-control namespace binding checks supervised via
  `run_monitored_command`); `setup_copy` for `V01-12`;
  `subject`; `compare`; `control`/`control_compare`;
  `evaluator_alone`/`evaluator_alone_compare`; `open_stub_control`; and in
  `mutants.py`: `mutant_setup`, `mutant_patch`, `mutant_compile`, `run1`–`run4`,
  `clean_rerun`). Unavailable RSS, metadata lookup, or process-discovery failure
  (including Darwin `0` return with nonzero `errno`, e.g., `ENOMEM`, while
  treating `0` with `errno=0` as a valid empty list and non-self `ESRCH` as
  exited/zombie) fails visibly with `SETUP` rather than silently omitting live
  owned PIDs or substituting zero; individual kill signals are never sent to
  unverified or potentially reused PIDs. All live
  scratch roots (including `<repo_root>/build` and `scratch_root`) are
  accounted together. Polling is best-effort and cannot provide an absolute OS
  hard-memory cap against brief sub-interval spikes; shared pages may
  double-count across PIDs.
- Per-run output caps: stdout **256 MiB**, stderr **64 KiB**. Exceeding either
  stops the owned child tree and reports `PROCESS`.
- Exceeding memory or scratch limits stops the owned child tree, deletes that
  run's scratch, and reports `RESOURCE_BUDGET` with observed amounts. Timeout
  breaches similarly stop the owned child tree, clean breach scratch paths, and
  report `PROCESS`.
- Failed-stdout tests (`V16-26`, `V16-27`) create a real OS pipe and close the
  read end before launch or after reading initial bytes (never `>&-` or `/dev/full`).
  On `midway_pipe`, the reader must observe at least `midway_read_bytes` before
  closing, and captured partial stdout bytes are verified invalid as complete
  JSON and never accepted as a result.
