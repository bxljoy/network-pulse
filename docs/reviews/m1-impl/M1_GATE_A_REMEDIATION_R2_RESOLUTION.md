# M1 Gate A Targeted Remediation Round 2 Resolution (`XIA-146`: GA04-R2, GA05-R2, GA06-R2)

**Status:** **PROVISIONAL — READY FOR INDEPENDENT TARGETED CODEX CLOSURE VERIFICATION (NOT APPROVED).**
Gate A remains **NOT APPROVED**. M1-B has not started.

Closed dispositions NOT reopened in Round 2: **GA01, GA02, GA03, GA07, GA08** (no concrete regressions observed; all existing tests pass).

## 1. Candidate & Approval Root Summary

| Item | Value |
|---|---|
| Workspace | `/Users/bxl/workspace/np-m1a-cleanroom` (offline, sandbox only) |
| Approved clean-room brief (Rev 1) | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |
| Historical initial candidate (preserved) | `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` (root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127`, 868 files) |
| Historical R1 candidate (preserved) | `ba35459ffd498a619292073a20aee43c527564e7` (root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`, 884 files) |
| R2 pinned-tree commit | `ba3a0c3b20f05eb0e037d258ed12b2eb877a97b7` |
| **New R2 provisional approval root (885 files)** | `cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867` |
| New R2 local freeze candidate commit | *HEAD commit containing this report* (exact SHA reported in handoff message) |

No prior commit was amended or rewritten.

## 2. GA04-R2 / GA05-R2 / GA06-R2 Disposition Matrix

| ID | Status Claimed | Regression Test Commit (RED) | Fix Commit (GREEN) | Affected Paths | Summary of Correction |
|---|---|---|---|---|---|
| **GA04-R2** | Ready for closure audit (Fixed) | `8def59b57fec41bc9f861ae7ac0eacbfe55cc394` | `9fe30e69c8b4e5a4df298ac2cea768cc2fb2bf59` | `tests/harness/run.py`, `Makefile`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Enforced live RSS and scratch budgets during `_measure_in_process_phase` (before, background sampler, and unconditional `finally:`), giving `SETUP` measurement errors and `RESOURCE_BUDGET` breaches precedence over semantic rejections and recording `phase_stats` (incl. `monitored_scope` & `cleanup_performed`) even on `HarnessRejection`. Loaded `libproc` with `use_errno=True`; distinguished `errno=ESRCH` (exited/zombie PIDs) from live measurement failures (raises `MeasurementError`, never substitutes `0`; self failure is always fatal). Added `_run_preflight_monitored` reusing `run_monitored_command` for `cmd_preflight` and `cmd_verify`. Wrapped `Makefile` `verify-approved` `shasum` diagnostics under `run.py guard --` preserving exit codes. |
| **GA05-R2** | Ready for closure audit (Fixed) | `8def59b57fec41bc9f861ae7ac0eacbfe55cc394` | `386224222bf5a0a98592a28169e7dfd9353b7129` | `tests/approved/COVERAGE_BINDINGS.json` (new, pinned), `tests/approved/COVERAGE.json`, `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Added independently reviewable `tests/approved/COVERAGE_BINDINGS.json` (402 entries, pinned in `FINGERPRINTS.sha256`) binding ID, kind, target, gate, deferred/`definition_only` flags, `parent_id`, `test_name`, `expected_verdict`, and machine-checkable raw-byte `semantic_checks` (all 14 `v03-json` labels, all 3 `V18-14` cases, `V18-GA02/{array,object}`). Populated explicit `expected_verdict` on all 20 non-definition-only `recipe:` rows in `COVERAGE.json` and validated them independently against `recipes.py`, `case.json`, and `RECIPE_FINGERPRINTS.json` (`expected_canonical` → `complete`). Preserved all 402 entries, all 72 deferred rows, and `E04-03` definition-only status. |
| **GA06-R2** | Ready for closure audit (Fixed) | `8def59b57fec41bc9f861ae7ac0eacbfe55cc394` | `878c7d39c37cb4494bcce8ec97f26892c5ab7e7f` | `tests/harness/run.py`, `tests/fixtures/curated/v16-26-stdout-closed-pipe/case.json`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Added paired open/closed execution of the same pinned Gate A stub on `closed_pipe`: (1) open-reader control verifies normal exit `0`, sanitized stderr, and exact `expected_open_stdout` bytes; (2) closed-reader invocation generates a fresh per-invocation `secrets.token_hex(16)` nonce and fresh non-existing `epipe-<nonce>.json` path passed via test-only env vars (`NP_TEST_WRITE_NONCE`, `NP_TEST_WRITE_EVIDENCE` — never passed to production Go/Rust binaries), requires normal exit `4`, sanitized stderr (including no nonce/path leak), and strict JSON evidence (`event=="stdout_write_error"`, `error in ("EPIPE","BrokenPipeError")`, `errno==32`, exact matching `nonce`). Preserved the separate normative real-oracle `OK0` control and `midway_pipe` checks. |

Pin regeneration commit: `ba3a0c3b20f05eb0e037d258ed12b2eb877a97b7` (`tests/approved/FINGERPRINTS.sha256`, 884 → **885** files; `INTERFACE.md` updated).

## 3. Regression-First Evidence (Original Defect Reproduction → RED → GREEN)

All 17 new R2 regression tests were committed in `8def59b` **before** any fix commit (`9fe30e6`, `3862242`, `878c7d3`) and executed against unmodified `ba35459`.

**RED run on unmodified `ba35459`:** `total=17, failures=14, errors=0` (only the 3 regression-preservation controls passed: `GA05-R2-T04`, `GA06-R2-T04`, `GA06-R2-T05`).

**GREEN run after fixes:** `18/18 OK` (`17/17` R2 tests + existing `test_failed_stdout_group`, `3.069 s`), and full `make test-oracle` passed (`15/15` reference, **`39/39` harness**).

| Test Identifier | Result on `ba35459` (RED) | Exact Failure Evidence Before Fix | Result After Fix (GREEN) |
|---|---|---|---|
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t01_successful_fingerprint_exceeds_scratch_budget` | **FAIL** | `AssertionError: None != 'RESOURCE_BUDGET'` — fingerprint phase reported `breach_stage=None` despite `peak_scratch_bytes=4096 > 1024`. | **PASS** (rejected `RESOURCE_BUDGET`, scratch cleaned) |
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t02_expected_fingerprint_rejection_cannot_bypass_scratch_budget` | **FAIL** | `expected-altered` returned `outcome='rejected:FINGERPRINT', test_passed=True` — scratch breach bypassed by exception. | **PASS** (rejected `RESOURCE_BUDGET`, `test_passed=False`, scratch cleaned) |
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t03_live_rss_unavailable_during_successful_fingerprint` | **FAIL** | `golden-v1` returned `outcome='accepted', test_passed=True` — `pid_rss_bytes` silently returned `0` when `proc_pidinfo` returned `0`. | **PASS** (rejected `SETUP`, `test_passed=False`) |
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t04_live_rss_unavailable_during_expected_fingerprint_rejection` | **FAIL** | `expected-altered` returned `outcome='rejected:FINGERPRINT', test_passed=True` — semantic rejection hid live RSS measurement failure. | **PASS** (rejected `SETUP`, `test_passed=False`) |
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t05_compliant_expected_fingerprint_rejection_passes_with_evidence` | **FAIL** | `AssertionError: unexpectedly None : pair-replaced missing phase_stats.fingerprint`. | **PASS** (`pair-replaced` & `expected-altered` return `rejected:FINGERPRINT`, `test_passed=True`, `phase_stats.fingerprint` populated with `monitored_scope`, `peak_tree_rss_bytes > 0`) |
| `TestGA04R2BudgetEnforcement.test_ga04_r2_t06_preflight_and_makefile_diagnostics_supervised` | **FAIL** | `AssertionError: 'run.py guard --' not found` in `Makefile` `verify-approved` `shasum` line. | **PASS** (`shasum` supervised via `run.py guard --`; `_run_preflight_monitored` enforces `scratch_limit` and reports scope/cleanup) |
| `TestGA05R2SemanticCoverage.test_ga05_r2_t01_bom_reassigned_to_utf16_rejected` | **FAIL** | `AssertionError: True is not false : semantic validator accepted V03-01 BOM mapped to v03-json#utf16`. | **PASS** (rejected by both binding mismatch and raw prefix `'fffe7b0022007300' != 'efbbbf'`) |
| `TestGA05R2SemanticCoverage.test_ga05_r2_t02_v16_03_recipe_bad_verdict_rejected` | **FAIL** | `AssertionError: True is not false : semantic validator accepted V16-03 with exit 99 and status 'wrong'`. | **PASS** (rejected by binding, `recipes.py` derived verdict, `expected_canonical` check, and `case.json` exit check) |
| `TestGA05R2SemanticCoverage.test_ga05_r2_t03_property_order_reassigned_to_attempts_out_of_order_rejected` | **FAIL** | `AssertionError: True is not false : semantic validator accepted property-order variant mapped to attempts-out-of-order`. | **PASS** (rejected by binding mismatch plus `manifest_has_whitespace=False`, `manifest_first_key`, and `attempts_in_delivery_order=False`) |
| `TestGA05R2SemanticCoverage.test_ga05_r2_t04_existing_negative_coverage_checks_retained` | pass (control) | Existing negative checks already rejected bad recipe/entry/mutant/missing variant/wrong verdicts. | **PASS** |
| `TestGA05R2SemanticCoverage.test_ga05_r2_t05_approved_coverage_and_bindings_pass` | **FAIL** | `AssertionError: False is not true : missing tests/approved/COVERAGE_BINDINGS.json`. | **PASS** (402 entries, 72 deferred, `E04-03` definition-only) |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t01_closed_pipe_no_write_exit_4_rejected` | **FAIL** | Scratch `v16-26` no-write exit-4 stub returned `outcome='accepted', test_passed=True`. | **PASS** (rejected `PROCESS`, `test_passed=False`) |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t02_open_ok_closed_exit_4_without_evidence_rejected` | **FAIL** | Scratch `v16-26` stub (writes on open pipe, exits 4 on closed pipe without evidence) returned `outcome='accepted', test_passed=True`. | **PASS** (rejected `PROCESS`, `test_passed=False`) |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t03_conforming_pinned_stub_passes_paired_checks` | **FAIL** | `AssertionError: None is not true` — missing `open_stub_control_passed` and `epipe_evidence_verified`. | **PASS** (`open_stub_control_passed=True`, `epipe_evidence_verified=True`, `partial_stdout_accepted=False`) |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t04_normative_real_oracle_control_remains_passing` | pass (control) | Real `oracle.py` `OK0` control already passed. | **PASS** |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t05_midway_pipe_controls_preserved` | pass (control) | Midway no-write rejected and 1024-byte prefix / `RESULT_SYNTAX` check passed. | **PASS** |
| `TestGA06R2ClosedPipeEvidence.test_ga06_r2_t06_stale_or_wrong_nonce_evidence_rejected` | **FAIL** | Scratch `v16-26` stub writing stale nonce `'stale-0000'` returned `outcome='accepted', test_passed=True`. | **PASS** (rejected `PROCESS`, `test_passed=False`) |

Darwin arm64 zombie check (empirical): `os.kill(unreaped_zombie, 0)` succeeds on macOS, whereas `libproc` opened with `use_errno=True` returns `ret=0, errno=3 (ESRCH)` for both exited/reaped and unreaped zombie PIDs, and `ret=96, errno=0` for live processes. `pid_rss_bytes` therefore treats `errno == ESRCH` (non-self) as genuinely exited (`None`), and raises `MeasurementError` for self or any non-`ESRCH` failure on a live process.

## 4. Implementation Commits & Affected Paths

| Local SHA | Message | Files |
|---|---|---|
| `8def59b57fec41bc9f861ae7ac0eacbfe55cc394` | `test(m1a-R2): add failing regression tests for GA04-R2, GA05-R2, and GA06-R2 before fixes` | `tests/harness/test_harness.py` |
| `9fe30e69c8b4e5a4df298ac2cea768cc2fb2bf59` | `fix(m1a-GA04-R2): enforce live RSS/scratch budgets in fingerprint, preflight, and Makefile hash diagnostics` | `tests/harness/run.py`, `Makefile` |
| `386224222bf5a0a98592a28169e7dfd9353b7129` | `fix(m1a-GA05-R2): add authoritative COVERAGE_BINDINGS.json, raw-byte semantic checks, and recipe verdict validation` | `tests/approved/COVERAGE.json`, `tests/approved/COVERAGE_BINDINGS.json`, `tests/harness/run.py` |
| `878c7d39c37cb4494bcce8ec97f26892c5ab7e7f` | `fix(m1a-GA06-R2): pair open/closed pinned-stub execution with invocation-correlated EPIPE evidence` | `tests/harness/run.py`, `tests/fixtures/curated/v16-26-stdout-closed-pipe/case.json` |
| `ba3a0c3b20f05eb0e037d258ed12b2eb877a97b7` | `chore(m1a-R2): update INTERFACE.md and regenerate FINGERPRINTS.sha256 (885 files)` | `tests/harness/INTERFACE.md`, `tests/approved/FINGERPRINTS.sha256` |

`M01`–`M04` patches all passed `patch -p1 --dry-run` cleanly with zero fuzz/offsets after R2 edits.

## 5. Seven Exact Gate A Command Outcomes (`APPROVED_ROOT=cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867`)

Executed sequentially; **all seven exited `0`**, stderr `0` bytes on `verify-approved`, `verify`, `verify-limits`, and `mutants`. (Host pre-check printed `avail=8,425,455,616` B at the start of `make versions`; by the time `verify-limits` and `mutants` clean rerun reached their unmodified 8 GiB preflight checks, available memory cleared `8,589,934,592` B cleanly with zero threshold changes.)

| Exact Command | Exit | Elapsed | Summary / Output SHA-256 |
|---|---:|---:|---|
| `make versions` | 0 | <1 s | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | 0 | 16 s | `tests/reference`: **15/15** OK (`3.035 s`); `tests/harness`: **39/39** OK (`13.389 s`); Make survived |
| `make verify-approved` | 0 | 1 s | `shasum` diagnostics under `run.py guard --` + supervised `run.py preflight` → `preflight:ok files=885`; stderr 0 B |
| `make coverage-check GATE=A` | 0 | <1 s | **402** IDs: `reference=285`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72` |
| `make verify GATE=A` | 0 | 33 s | **235/235** passed (205 `evaluator_result`, 5 `generator_output`, 21 `cli_non_result`, 4 `harness_rejection`), 0 failed, stderr 0 B; `2cca86f272268b652d8758466151713288299751a63b8127b166ca54bf23e818` |
| `make verify-limits GATE=A` | 0 | 52 s | **12/12** passed sequentially, 0 failed, stderr 0 B; `a1e40b4a7bd4b4065087d43286d60f23a54552823ff39c1d2aa38a83d985a921` |
| `make mutants GATE=A` | 0 | 94 s | **4/4** caught + clean rerun (`verify` **235/235**, `verify-limits` **12/12**), stderr 0 B; `5a6dfc5dda3e67c78b5ae0b9b4c5425131a7f6a0b8b7b7a0b43b4edb11c6b25e` |

## 6. Coverage & Mutation Validation Results

- **Coverage (`tests/approved/COVERAGE.json` + `tests/approved/COVERAGE_BINDINGS.json`):**
  - `COVERAGE.json` SHA-256: `edcd28fb21d6950c42c67f5bad677ab20afd0be05e42db87aca5593ade67edfe`
  - `COVERAGE_BINDINGS.json` SHA-256: `2395d9a2caa6a36e3326e4ee1777e1e485d1ddbb45e793e15fc38cea9e0ff269`
  - Counts: `total=402`, `reference=285`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72`.
  - `E04-03` remains `definition_only=true`, `deferred=true`, `gate_a_evidence="deferred"`.
  - All 63 Rust `R`, 4 Go `T`, 4 `V17` `O`, and production `np-gen`/`np-eval` runs remain `deferred`.
  - Semantic validator negative checks ran directly against scratch `COVERAGE.json` files (not fingerprint rejection): `T01` (`V03-01` → `v03-json#utf16`), `T02` (`V16-03` exit 99 / status `wrong`), `T03` (`V18-14/property-order-whitespace` → `v18-14-attempts-out-of-order`), and `T04` all rejected.
- **Mutants (`M01`–`M04`, all caught for their intended semantic transitions):**
  - `M01`: `accepted` / `rejected:FINGERPRINT` / `accepted` / `accepted` (`caught=True`, `r2_time=36,683,776` B, `r4_time=37,027,840` B, `agg_tree=80,691,200` B, `agg_scratch=4,414,485` B)
  - `M02`: `accepted` / `rejected:NAMESPACE_BINDING` / `accepted` / `accepted` (`caught=True`, `r2_time=36,225,024` B, `r4_time=36,880,384` B, `agg_tree=86,294,528` B, `agg_scratch=4,413,188` B)
  - `M03`: `accepted` / `rejected:APPROVAL_ROOT` / `accepted` / `accepted` (`caught=True`, `r2_time=36,585,472` B, `r4_time=37,486,592` B, `agg_tree=96,190,464` B, `agg_scratch=7,189,719` B)
  - `M04`: `accepted` / `rejected:RESULT_MISMATCH` / `accepted` / `accepted` (`caught=True`, `r2_time=20,955,136` B, `r4_time=20,807,680` B, `agg_tree=83,722,240` B, `agg_scratch=4,164,961` B)
  - Clean reruns: `verify` exit `0` (**235/235**, `33.51 s`, `stderr=""`), `verify-limits` exit `0` (**12/12**, `50.46 s`, `stderr=""`).

## 7. Resource Measurements & Failure-Path Evidence

Unchanged ceilings: **4 GiB** RSS, **2 GiB** scratch, **256 MiB** stdout, **64 KiB** stderr; large preflight **8 GiB** available memory, **5 GiB** free disk.

| Run | Preflight mechanism / `tree` RSS (B) | Peak `time` RSS (B) | Peak `libproc` tree RSS (B) | Peak scratch (B) | Elapsed (s) |
|---|---:|---:|---:|---:|---:|
| `verify GATE=A` | `run_monitored_command` / `71,172,096` | `55,033,856` | `96,567,296` | `11,964,731` | `19.57` |
| `verify-limits GATE=A` | `run_monitored_command` / `70,172,672` | `923,877,376` | `1,052,819,456` | `269,398,055` | `46.26` |
| `mutants GATE=A` (incl. reruns) | `in_process_self_monitored` / `35,913,728` | `923,648,000` | `1,091,977,216` | `269,503,896` | `89.67` |

Failure/rejection-path `phase_stats.fingerprint` evidence (previously absent on `ba35459`):
- `approval-altered` (`V01-12`): `outcome=rejected:APPROVAL_ROOT`, `fp_rss=41,353,216` B, `breach_stage=None`, `phases=['fingerprint', 'setup_copy']`.
- `binding-altered` (`V01-10`): `outcome=rejected:NAMESPACE_BINDING`, `fp_rss=41,385,984` B, `breach_stage=None`, `phases=['evaluator_alone', 'evaluator_alone_compare', 'fingerprint']`, `eval_alone=accepted`.
- `expected-altered` (`V01-11`): `outcome=rejected:FINGERPRINT`, `fp_rss=41,418,752` B, `breach_stage=None`, `phases=['fingerprint']`.
- `pair-replaced` (`V01-09`): `outcome=rejected:FINGERPRINT`, `fp_rss=41,418,752` B, `breach_stage=None`, `phases=['evaluator_alone', 'evaluator_alone_compare', 'fingerprint']`, `eval_alone=accepted`.
- `v16-26-stdout-closed-pipe`: `phases=['control', 'control_compare', 'fingerprint', 'open_stub_control', 'subject']`, `open_stub_control_passed=True`, `epipe_evidence_verified=True`, `control=accepted`.
- `v16-27-stdout-closes-midway`: `midway_bytes_read=1024`, `midway_prefix_rejected_syntax=True`, `partial_stdout_accepted=False`, `control=accepted`.
- `build/harness-scratch/` verified empty (`total 0`) after verification.

## 8. Protected Input & Golden Verification

All 8 approved clean-room inputs, golden v1, and golden v2 matched their original SHA-256 digests unchanged:
- `AGENTS.md`: `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b`
- `docs/specs/m1-telemetry-core-v0.4.md`: `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50`
- `docs/specs/m1-verification-plan-v0.4.md`: `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b`
- `docs/specs/M1_SPEC_FINAL_ERRATA.md`: `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f`
- `tests/fixtures/golden/golden-gen-v1.jsonl`: `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866`
- `tests/fixtures/golden/golden-gen-v1.manifest.json`: `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79`
- `tests/fixtures/golden/golden-gen-v1.expected.json`: `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d`
- `M1_A_CLEAN_ROOM_BRIEF.md`: `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8`
- `tests/fixtures/golden/golden-gen-v2.jsonl`: `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8`
- `tests/fixtures/golden/golden-gen-v2.manifest.json`: `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc`
- `tests/fixtures/golden/golden-gen-v2.expected.json`: `cbc4eab65f846643722986743705a0aa18a4327ef265e0009df27fc34065674a`

Scope check: no `simulator/`, `engine/`, `.gitignore`, `*.go`, or `*.rs` files exist.

## 9. Unresolved Limitations & Exceptions

- **Unresolved GA04-R2 / GA05-R2 / GA06-R2 items:** none in M1-A scope; awaiting independent Codex closure verification and owner approval.
- **Sampled-monitor limitation:** ~20 ms polling cannot guarantee catching transient sub-interval spikes or act as an OS hard memory cap; shared pages may double-count across PIDs.
- **`mutants.py` preflight:** `mutants.py` currently invokes `_measure_in_process_phase` (now enforcing live RSS & scratch budgets with `monitored_scope` recorded), while `cmd_preflight` and `cmd_verify` invoke `_run_preflight_monitored` (`run_monitored_command` child session).
- **Authoritative binding review:** `tests/approved/COVERAGE_BINDINGS.json` is pinned in `FINGERPRINTS.sha256` and grounded in raw fixture bytes / `recipes.py` / `case.json` / `RECIPE_FINGERPRINTS.json`; independent closure audit should inspect it directly alongside `COVERAGE.json`.
- **Gate A stub-only EPIPE instrumentation:** `NP_TEST_WRITE_NONCE` / `NP_TEST_WRITE_EVIDENCE` apply exclusively to Gate A Python stubs in `closed_pipe` mode and are never passed to or required from production Go/Rust binaries.
- **Host memory sensitivity & independence limit:** 8 GiB host preflight remains sensitive to macOS memory pressure; single-Mac, single-account procedural separation remains unchanged.
- **Deferred items:** all 72 deferred `COVERAGE.json` rows, production `np-gen`/`np-eval`, Go no-overwrite/publication cleanup, integrator `/build/` `.gitignore`, and remaining 4 of 11 baseline fingerprints.
