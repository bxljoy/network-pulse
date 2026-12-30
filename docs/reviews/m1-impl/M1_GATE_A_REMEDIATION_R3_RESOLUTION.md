# M1 Gate A Targeted Remediation Round 3 Resolution (`XIA-146`: GA04-R3a/b/c)

**Status:** **PROVISIONAL — READY FOR INDEPENDENT TARGETED CODEX CLOSURE VERIFICATION (NOT APPROVED).**
Gate A remains **NOT APPROVED**. M1-B has not started.

Seven original dispositions remain independently **CLOSED** and were not reopened: **GA01, GA02, GA03, GA05, GA06, GA07, and GA08**.

## 1. Candidate & Approval Root Summary

| Item | Value |
|---|---|
| Workspace | `/Users/bxl/workspace/np-m1a-cleanroom` (offline, sandbox only) |
| Approved clean-room brief (Rev 1) | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |
| Historical initial candidate (preserved) | `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` (root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127`, 868 files) |
| Historical R1 candidate (preserved) | `ba35459ffd498a619292073a20aee43c527564e7` (root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`, 884 files) |
| Historical R2 candidate (preserved) | `7fae92c3e034cd1b19336312790e3f41d076a5c5` (root `cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867`, 885 files) |
| R3 pinned-tree commit | `698a46d892611f6f8e50b5e690967f4dd97f333a` |
| **New R3 provisional approval root (885 files)** | `f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24` |
| New R3 local freeze candidate commit | *HEAD commit containing this report* (exact SHA reported in handoff message) |

No prior commit was amended or rewritten.

## 2. GA04-R3a / GA04-R3b / GA04-R3c Resolution Matrix

| Sub-ID | Status Claimed | RED Test Commit | GREEN Fix Commit | Affected Paths | Summary of Correction |
|---|---|---|---|---|---|
| **GA04-R3a** | Ready for closure audit (Fixed) | `c99ab3e5ae0ede9bd8148b3f5da13e3fba394a28` | `49f23b9cf8c2cc3b95c2bb643de745d62df80a64` | `tests/harness/run.py`, `tests/harness/mutants.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Added pre-launch `measure_rss_scope` / `memory_limit` / `scratch_limit` enforcement in `run_monitored_command` so initial over-budget conditions block `subprocess.Popen` entry and clean breach scratch. Added `_run_fingerprint_phase_monitored` reusing `run_monitored_command` (cancellable `start_new_session=True` child session). Migrated all 7 acceptance fingerprint/preflight call sites in `run.py`, `cmd_run_case`, and `mutants.py` (`_run_preflight_monitored`). Zero acceptance call sites remain for `_measure_in_process_phase`. |
| **GA04-R3b** | Ready for closure audit (Fixed) | `c99ab3e5ae0ede9bd8148b3f5da13e3fba394a28` | `49f23b9cf8c2cc3b95c2bb643de745d62df80a64` | `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Updated `pid_bsdinfo` to use `ctypes.set_errno(0)` / `use_errno=True`, returning `None` strictly on confirmed non-self `errno=ESRCH` (exited/zombie) and raising `MeasurementError` on any live metadata failure. Updated `collect_owned_descendants` to check `<0` errors on `proc_listchildpids`/`proc_listpids` and re-raise `MeasurementError` (attaching `exc.verified_partial`) instead of silently omitting live owned PIDs. Updated `run_monitored_command` to fail explicitly with `SETUP` and clean breach scratch on metadata failures. Updated `_kill_owned_tree` to catch `MeasurementError` per PID and never send individual `os.kill` signals to unverified/potentially reused PIDs. |
| **GA04-R3c** | Ready for closure audit (Fixed) | `c99ab3e5ae0ede9bd8148b3f5da13e3fba394a28` | `49f23b9cf8c2cc3b95c2bb643de745d62df80a64` | `Makefile`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Replaced `|| { echo "rejected:FINGERPRINT ..."; exit 1; }` in `Makefile` `verify-approved` with explicit `rc` inspection: only `rc == 1` (genuine `shasum -c` failure) appends `rejected:FINGERPRINT` and exits `1`; any other nonzero code (e.g., `guard` `exit 4` on `RESOURCE_BUDGET`, `SETUP`, or `PROCESS`) preserves its original failure diagnostic and exit code without emitting `rejected:FINGERPRINT`. |

Pin regeneration commit: `698a46d892611f6f8e50b5e690967f4dd97f333a` (`tests/harness/INTERFACE.md`, `tests/approved/FINGERPRINTS.sha256`, 885 files).

## 3. Original Defect Reproductions & RED/GREEN Evidence

All 12 new R3 regression tests were committed in `c99ab3e` **before** any fix (`49f23b9`) and run against unmodified `7fae92c`.

**RED run on unmodified `7fae92c`:** `total=12, failures=8, errors=0` (4 preservation controls passed: `R3a-T05`, `R3b-T02`, `R3b-T03`, `R3c-T01`).
**GREEN run after fixes:** `37/37 OK` (`10.662 s`, including all 12 R3 tests, all 6 R2 `GA04` tests, all 5 `GA04` phase tests, all 3 `GA01` caller-survival tests, all 5 `GA05-R2` tests, and all 6 `GA06-R2` tests).

| Test Identifier | RED on `7fae92c` | Exact Original Failure Evidence | GREEN on `49f23b9` |
|---|---|---|---|
| `TestGA04R3aCancellableSupervision.test_ga04_r3a_t01_initial_over_budget_prevents_entry` | **FAIL** | `subprocess.Popen` was called (`[['/usr/bin/time', '-l', ...]] != []`) despite initial `4096 > 1024` scratch. | **PASS** (`Popen` never called, `entered.flag` absent, scratch cleaned) |
| `TestGA04R3aCancellableSupervision.test_ga04_r3a_t02_breach_terminates_long_running_fingerprint_promptly` | **FAIL** | `monitor waited for natural completion (elapsed=4.09s)` — `completed.flag` written. | **PASS** (killed promptly in **`0.378 s`**, `completed.flag` absent, `RESOURCE_BUDGET`, scratch cleaned) |
| `TestGA04R3aCancellableSupervision.test_ga04_r3a_t03_breach_on_expected_fingerprint_rejection_terminates_promptly` | **FAIL** | `monitor waited for natural completion (elapsed=4.09s)` — `completed.flag` written. | **PASS** (killed promptly in **`0.376 s`**, `completed.flag` absent, `RESOURCE_BUDGET`, `test_passed=False`, scratch cleaned) |
| `TestGA04R3aCancellableSupervision.test_ga04_r3a_t04_compliant_expected_fingerprint_rejection_uses_supervised_child` | **FAIL** | `'in_process_self_monitored' != 'run_monitored_command'`. | **PASS** (`pair-replaced` & `expected-altered` use `run_monitored_command`, `mutants.py` uses `_run_preflight_monitored`) |
| `TestGA04R3aCancellableSupervision.test_ga04_r3a_t05_caller_survival_and_owned_descendant_cleanup` | pass (control) | Existing GA01 caller-survival protection. | **PASS** (`sib_alive=True`, `gc_alive=False`, `scratch_exists=False`) |
| `TestGA04R3bLiveOwnedAccounting.test_ga04_r3b_t01_live_owned_child_metadata_failure_raises_not_omits` | **FAIL** | `AssertionError: MeasurementError not raised` (live child silently dropped from `collect_owned_descendants`). | **PASS** (`MeasurementError` raised on `EPERM` metadata failure) |
| `TestGA04R3bLiveOwnedAccounting.test_ga04_r3b_t02_genuinely_exited_child_removed_cleanly` | pass (control) | Exited/zombie `ESRCH` child excluded cleanly. | **PASS** |
| `TestGA04R3bLiveOwnedAccounting.test_ga04_r3b_t03_live_task_rss_failure_raises_no_zero_substitution` | pass (control) | Existing R2 `pid_rss_bytes` live failure protection. | **PASS** |
| `TestGA04R3bLiveOwnedAccounting.test_ga04_r3b_t04_metadata_failure_never_signals_unverified_pid` | **FAIL** | `run_monitored_command` returned `breach_stage=None, exit_code=0` when live child metadata failed. | **PASS** (never called `os.kill` on unverified PID; `run_monitored_command` returned `SETUP`, cleaned scratch) |
| `TestGA04R3cMakeFailureClassification.test_ga04_r3c_t01_genuine_fingerprint_rejection_preserved` | pass (control) | Genuine `shasum -c` mismatch emitted `rejected:FINGERPRINT`. | **PASS** |
| `TestGA04R3cMakeFailureClassification.test_ga04_r3c_t02_guarded_resource_budget_not_mislabeled_fingerprint` | **FAIL** | `'rejected:FINGERPRINT' unexpectedly found` after `'rejected:RESOURCE_BUDGET scratch 9999 > limit 1024'`. | **PASS** (`rejected:RESOURCE_BUDGET` preserved, no `rejected:FINGERPRINT`) |
| `TestGA04R3cMakeFailureClassification.test_ga04_r3c_t03_guarded_setup_failure_not_mislabeled_fingerprint` | **FAIL** | `'rejected:FINGERPRINT' unexpectedly found` after `'rejected:SETUP required libproc RSS measurement unavailable'`. | **PASS** (`rejected:SETUP` preserved, no `rejected:FINGERPRINT`) |

Note on `TestGA04R2BudgetEnforcement.test_ga04_r2_t01` and `t02`: once `run_case` migrated fingerprinting out-of-process to `run_monitored_command`, the old R2 in-process `mock.patch.object(harness_run, "check_case_fingerprints", ...)` no longer intercepted the child worker. Their injection mechanism was updated in `49f23b9` to override `check_case_fingerprints` inside a scratch repo's `tests/harness/run.py` while keeping 100% of their original assertions unchanged (now testing the real cancellable subprocess path).

## 4. Remaining Supervised Execution Paths (Complete Audit)

`grep -n "_measure_in_process_phase" tests/harness/run.py tests/harness/mutants.py` confirms **only** the deprecated unused function definition at `tests/harness/run.py:1135` remains (retained strictly for direct legacy unit test `test_missing_measurement_fails_visibly`).

Observed `monitored_scope.mechanism` counts from the R3 `make verify GATE=A` run (661 total recorded phases, **100% `run_monitored_command`**):
- `preflight` (`cmd_verify`, `cmd_preflight`, `cmd_run_case`, `mutants.py`): `run_monitored_command`
- `fingerprint` (all 212 `verify` records, all 12 `verify-limits` records, and all 4 `harness_rejection` controls incl. `V01-12` post-copy preflight): `run_monitored_command`
- `recipe_build` (5 small, 12 large): `run_monitored_command`
- `setup_copy` (`V01-12`): `run_monitored_command`
- `subject` (231 small, 12 large): `run_monitored_command`
- `compare` (205 small, 11 large): `run_monitored_command`
- `control` / `control_compare` (`v16-26`, `v16-27`): `run_monitored_command`
- `open_stub_control` (`v16-26`): `run_monitored_command`
- `evaluator_alone` / `evaluator_alone_compare` (`pair-replaced`, `binding-altered`): `run_monitored_command`
- `Makefile` `verify-approved` `shasum` diagnostics: `run.py guard --` (`run_monitored_command`)
- `mutants.py` (`preflight`, `mutant_setup`, `mutant_patch`, `mutant_compile`, `run1`–`run4`, `clean_rerun`): `run_monitored_command`

Preflight/fingerprint IPC note: `_run_fingerprint_phase_monitored` stores short-lived JSON IPC (`spec.json`, `result.json`, `stderr.txt`) in a `tempfile.mkdtemp(prefix="np-fp-ipc-")` directory deleted in `finally:`, preventing `ARG_MAX` limits and preventing JSON IPC overhead from distorting synthetic `scratch_limit=1024` fault-injection tests.

`M01`–`M04` patches all passed `patch -p1 --dry-run` cleanly with zero fuzz/offsets.

## 5. Seven Exact Gate A Command Outcomes (`APPROVED_ROOT=f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24`)

Executed sequentially; **all seven exited `0`**, stderr `0` bytes on `verify-approved`, `verify`, `verify-limits`, and `mutants`. (Host pre-check printed `avail=8,313,520,128` B at the start before `make versions`; by the time `verify-limits` and `mutants`' clean rerun reached their unmodified 8 GiB preflight checks, available memory cleared `8,589,934,592` B cleanly with zero threshold changes.)

| Exact Command | Exit | Elapsed | Summary / Output SHA-256 |
|---|---:|---:|---|
| `make versions` | 0 | <1 s | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | 0 | 21 s | `tests/reference`: **15/15** OK (`3.021 s`); `tests/harness`: **51/51** OK (`18.386 s`); Make survived |
| `make verify-approved` | 0 | 1 s | `shasum` via `run.py guard --` + supervised `run.py preflight` → `preflight:ok files=885`; stderr 0 B |
| `make coverage-check GATE=A` | 0 | <1 s | **402** IDs: `reference=285`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72` |
| `make verify GATE=A` | 0 | 62 s | **235/235** passed (205 `evaluator_result`, 5 `generator_output`, 21 `cli_non_result`, 4 `harness_rejection`), 0 failed, stderr 0 B; `f2ab942608577f0a0e1a40f85356cd2bea3a91326c9f661c67f43107a710d3ff` |
| `make verify-limits GATE=A` | 0 | 53 s | **12/12** passed sequentially, 0 failed, stderr 0 B; `e2a049c3c1770a6d4811cf205ef1e4ea06b623155cf0dfd87258c5dc5e0138e3` |
| `make mutants GATE=A` | 0 | 130 s | **4/4** caught + clean rerun (`verify` **235/235**, `verify-limits` **12/12**), stderr 0 B; `0fc09932e70fd837ad5b26a18e9f16346d6d1d3fef52af2804be6241d6fab309` |

## 6. Mutation Detector & Clean Rerun Results

All four mutants were caught for their **exact intended semantic transitions** (not setup, timeout, or subprocess errors):

| Mutant | Run 1 | Run 2 (unmod) | Run 3 | Run 4 (patched) | Caught | `r2`/`r4` `time` RSS (B) | Agg. tree RSS (B) | Agg. scratch (B) |
|---|---|---|---|---|---|---|---|---|
| `M01` | `accepted` | `rejected:FINGERPRINT` | `accepted` | `accepted` | **true** | `36,962,304` / `36,569,088` | `109,428,736` | `4,620,235` |
| `M02` | `accepted` | `rejected:NAMESPACE_BINDING` | `accepted` | `accepted` | **true** | `36,913,152` / `36,700,160` | `109,281,280` | `4,502,065` |
| `M03` | `accepted` | `rejected:APPROVAL_ROOT` | `accepted` | `accepted` | **true** | `36,470,784` / `37,175,296` | `109,527,040` | `7,309,831` |
| `M04` | `accepted` | `rejected:RESULT_MISMATCH` | `accepted` | `accepted` | **true** | `20,561,920` / `20,955,136` | `108,478,464` | `4,355,584` |

Clean reruns inside `make mutants GATE=A`:
- `verify`: `exit_code=0`, **235/235** passed, `0` failed, `63.75 s`, `peak_time_rss=55,033,856` B, `peak_tree_rss=132,743,168` B, `peak_scratch=12,935,042` B, `stderr=""`.
- `verify-limits`: `exit_code=0`, **12/12** passed, `0` failed, `54.12 s`, `peak_time_rss=923,828,224` B, `peak_tree_rss=1,091,043,328` B, `peak_scratch=269,515,940` B, `stderr=""`.

## 7. Resource Measurements & Cleanup Evidence

Unchanged ceilings: **4 GiB** RSS, **2 GiB** scratch, **256 MiB** stdout, **64 KiB** stderr; large preflight **8 GiB** available memory, **5 GiB** free disk.

| Run | Preflight `time` / `tree` RSS (B) | Peak `time` RSS (B) | Peak `libproc` tree RSS (B) | Peak scratch (B) | Total elapsed (s) |
|---|---:|---:|---:|---:|---:|
| `verify GATE=A` | `34,471,936` / `71,548,928` | `55,033,856` | `94,142,464` | `11,964,731` | `39.02` |
| `verify-limits GATE=A` | `34,209,792` / `71,041,024` | `923,713,536` | `1,050,673,152` | `269,409,432` | `46.77` |
| `mutants GATE=A` (incl. reruns) | `34,193,408` / `71,270,400` | `923,828,224` | `1,091,043,328` | `269,515,940` | `125.90` |

Representative `verify` phase evidence:
- `v16-26-stdout-closed-pipe`: `fp_mech=run_monitored_command`, `fp_tree=76,169,216` B, `open_stub_control_passed=true`, `epipe_evidence_verified=true`, `control=accepted`.
- `approval-altered`: `fp_mech=run_monitored_command`, `fp_outcome=rejected:APPROVAL_ROOT`, `fp_tree=71,450,624` B, `breach_stage=None`.
- `binding-altered`: `fp_mech=run_monitored_command`, `fp_outcome=rejected:NAMESPACE_BINDING`, `fp_tree=76,529,664` B, `breach_stage=None`.
- `expected-altered`: `fp_mech=run_monitored_command`, `fp_outcome=rejected:FINGERPRINT`, `fp_tree=76,382,208` B, `breach_stage=None`.
- `pair-replaced`: `fp_mech=run_monitored_command`, `fp_outcome=rejected:FINGERPRINT`, `fp_tree=76,218,368` B, `breach_stage=None`.
- `v16-27-stdout-closes-midway` (`verify-limits`): `fp_mech=run_monitored_command`, `midway_bytes_read=1024`, `midway_prefix_rejected_syntax=true`, `partial_stdout_accepted=false`, `control=accepted`.
- `build/harness-scratch/` verified empty (`total 0`) after completion.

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

## 9. Outstanding Limitations & Exceptions

- **Failed Gate A checks:** none (`7/7` exited `0`).
- **Unresolved GA04-R3a/b/c items:** none in M1-A scope; awaiting independent targeted Codex closure verification and owner approval.
- **Sampled-monitor limitation:** ~20 ms polling cannot guarantee catching sub-interval spikes or act as an OS hard memory cap; shared pages may double-count across PIDs.
- **Legacy unused `_measure_in_process_phase`:** retained only because `TestGA04PhaseAccounting.test_missing_measurement_fails_visibly` calls it directly; zero acceptance paths invoke it.
- **Host memory sensitivity & independence limit:** 8 GiB host preflight remains sensitive to macOS memory pressure; single-Mac, single-account procedural separation remains unchanged.
- **Deferred items:** all 72 deferred `COVERAGE.json` rows, production `np-gen`/`np-eval`, Go no-overwrite/publication cleanup, integrator `/build/` `.gitignore`, and remaining 4 of 11 baseline fingerprints.
