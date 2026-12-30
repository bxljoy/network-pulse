# M1 Gate A Resource Supervision Boundary Closure (`XIA-146`, R4: GA04-R4a/b/c)

**Status:** **PROVISIONAL — READY FOR INDEPENDENT TARGETED CODEX CLOSURE VERIFICATION (NOT APPROVED).**
Gate A remains **NOT APPROVED**. M1-B has not started.

Previously **CLOSED** dispositions (not reopened): **GA01, GA02, GA03, GA05, GA06, GA07, GA08, and GA04-R3c**.

## 1. Candidate & Approval Root Summary

| Item | Value |
|---|---|
| Workspace | `/Users/bxl/workspace/np-m1a-cleanroom` (offline, sandbox only) |
| Approved clean-room brief (Rev 1) | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |
| Historical initial candidate (preserved) | `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` (`6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127`, 868 files) |
| Historical R1 candidate (preserved) | `ba35459ffd498a619292073a20aee43c527564e7` (`797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`, 884 files) |
| Historical R2 candidate (preserved) | `7fae92c3e034cd1b19336312790e3f41d076a5c5` (`cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867`, 885 files) |
| Historical R3 candidate (preserved) | `8545189b806d247f3e01c61a932549ec499969a0` (`f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24`, 885 files) |
| R4 pinned-tree commit | `211f7810936d3baf4875b8262034004447bde319` |
| **New R4 provisional approval root (885 files)** | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` |
| New R4 local freeze candidate commit | *HEAD commit containing this report* (exact SHA reported in handoff message) |

No prior commit was amended or rewritten. Changes were kept strictly minimal (`902fa06`: `2 files changed, 62 insertions(+), 25 deletions(-)`) per the owner's simplicity/learning-project scope clarification.

## 2. GA04-R4a / GA04-R4b / GA04-R4c Closure Matrix

| Sub-ID | Status Claimed | RED Commit | GREEN Commit | Affected Paths | Summary of Correction |
|---|---|---|---|---|---|
| **GA04-R4a** | Ready for closure audit (Fixed) | `275be73897728db88dc2f4223e44b42916a4034b` | `902fa06660c8c2d871b719a5b46036cf24cd1e83` | `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Created `np-fp-ipc-*` inside `active_scratch` (`scratch_root` / `scratch_dirs[0]`) and explicitly ensured it is in `tracked_scratch` passed to `run_monitored_command`. Wrapped IPC dir creation and `json.dump(spec, f)` in exception-safe `try/except/finally` raising `HarnessRejection("SETUP", ...)` and cleaning `ipc_dir` on any failure. Adjusted synthetic thresholds only in `GA04-R2-T01/T02` and `GA04-R3a-T02/T03` (`1024` → `16,384` B with `32,768` B bloat) to account for the legitimate tracked IPC baseline while preserving every behavioural assertion. |
| **GA04-R4b** | Ready for closure audit (Fixed) | `275be73897728db88dc2f4223e44b42916a4034b` | `902fa06660c8c2d871b719a5b46036cf24cd1e83` | `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Added `op == 'check_namespace'` branch inside the existing `_run_fingerprint_phase_monitored` worker reusing `run.check_namespace_binding` directly (zero duplicate implementation). Routed both ordinary `evaluator_result` namespace checks (recipe branch `run.py:1712` and committed fixture branch `run.py:1769`) through `_run_fingerprint_phase_monitored(..., phase_name="namespace")`. |
| **GA04-R4c** | Ready for closure audit (Fixed) | `275be73897728db88dc2f4223e44b42916a4034b` | `902fa06660c8c2d871b719a5b46036cf24cd1e83` | `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/harness/INTERFACE.md` | Updated `collect_owned_descendants` to read `errno` after `proc_listchildpids` and `proc_listpids`, treating `< 0` or `(0 and errno != 0)` as an error (raising `MeasurementError` except on `ESRCH`) while preserving `(0, errno=0)` as a valid empty list. Verified empirically on Darwin arm64 (`buf=0` → `(0, errno=12 ENOMEM)`, empty/leaf/nonexistent/reaped → `(0, errno=0)`). |

Pin regeneration commit: `211f7810936d3baf4875b8262034004447bde319` (`tests/harness/INTERFACE.md`, `tests/approved/FINGERPRINTS.sha256`, 885 files).

## 3. Original Defect Reproductions & RED/GREEN Evidence

All 13 new R4 regression tests were committed in `275be73` **before** any fix (`902fa06`) and executed against unmodified `8545189`.

**RED run on unmodified `8545189`:** `total=13, failures=9, errors=2` (2 preservation controls passed: `R4b-T03`, `R4c-T03`; both errors were direct defect reproductions: uncaught `ValueError` in `R4a-T04`, missing `phase_stats['namespace']` `KeyError` in `R4b-T04`).
**GREEN run after `902fa06`:** `50/50 OK` (`13.699 s` — all 13 R4 tests + all prior R3, R2, GA04, GA01, GA05-R2, and GA06-R2 regressions).

| Test Identifier | RED on `8545189` | Original Failure Evidence | GREEN on `902fa06` |
|---|---|---|---|
| `TestGA04R4aIpcScratchAccounting.test_ga04_r4a_t01_real_golden_v1_ipc_over_budget_rejected` | **FAIL** | `HarnessRejection not raised` (real golden-v1 `spec.json` `112,946` B > `32,768` B accepted with `peak_scratch_bytes=0`). | **PASS** (`RESOURCE_BUDGET`, `peak_scratch_bytes > 32,768`, `scratch` empty) |
| `TestGA04R4aIpcScratchAccounting.test_ga04_r4a_t02_ipc_files_measured_in_peak_scratch` | **FAIL** | `0 not greater than or equal to 112946`. | **PASS** (`peak_scratch_bytes >= spec_size`, `scratch` empty) |
| `TestGA04R4aIpcScratchAccounting.test_ga04_r4a_t03_initial_scratch_includes_ipc_baseline_before_spawn` | **FAIL** | `HarnessRejection not raised` (pre `2,000` B + IPC `112,946` B bypassed pre-launch check). | **PASS** (`RESOURCE_BUDGET`, `Popen` not called, no `np-fp-ipc-*` left) |
| `TestGA04R4aIpcScratchAccounting.test_ga04_r4a_t04_ipc_serialization_failure_cleans_and_reports_setup` | **ERROR** | Raw `ValueError: injected ipc dump failure` escaped. | **PASS** (`HarnessRejection("SETUP")`, `scratch` empty) |
| `TestGA04R4aIpcScratchAccounting.test_ga04_r4a_t05_success_and_expected_rejection_cleanup_and_evidence` | **FAIL** | `0 not greater than 0` (IPC bytes omitted). | **PASS** (`accepted` and expected `FINGERPRINT` both report `peak_scratch_bytes > 0`, `scratch` empty) |
| `TestGA04R4bNamespaceSupervision.test_ga04_r4b_t01_ordinary_golden_v1_namespace_runs_supervised` | **FAIL** | `AssertionError: caller-side namespace validation executed`. | **PASS** (caller spy untouched, `phase_stats.namespace` uses `run_monitored_command`) |
| `TestGA04R4bNamespaceSupervision.test_ga04_r4b_t02_resource_breach_during_ordinary_namespace_validation` | **FAIL** | `namespace validation was not cancelled (elapsed=4.23s)`. | **PASS** (cancelled promptly in **`0.495 s`**, `RESOURCE_BUDGET`, bloat cleaned) |
| `TestGA04R4bNamespaceSupervision.test_ga04_r4b_t03_binding_altered_preserves_namespace_binding_rejection` | pass (control) | Tamper control rejected `NAMESPACE_BINDING`. | **PASS** (`eval_alone=accepted`) |
| `TestGA04R4bNamespaceSupervision.test_ga04_r4b_t04_normal_goldens_accepted_with_supervised_namespace` | **ERROR** | `KeyError: 'namespace'`. | **PASS** (`golden-v1` & `golden-v2` accepted, `namespace` supervised) |
| `TestGA04R4cDiscoveryErrorHandling.test_ga04_r4c_t01_proc_listpids_zero_enomem_raises` | **FAIL** | `AssertionError: MeasurementError not raised` on `(0, ENOMEM)`. | **PASS** (`MeasurementError` raised) |
| `TestGA04R4cDiscoveryErrorHandling.test_ga04_r4c_t02_proc_listchildpids_zero_enomem_raises_for_grandchild` | **FAIL** | `AssertionError: MeasurementError not raised` on parent `(0, ENOMEM)`. | **PASS** (`MeasurementError` raised) |
| `TestGA04R4cDiscoveryErrorHandling.test_ga04_r4c_t03_legitimate_empty_and_exited_do_not_error` | pass (control) | Leaf/empty/exited returned `(0, errno=0)` cleanly. | **PASS** |
| `TestGA04R4cDiscoveryErrorHandling.test_ga04_r4c_t04_monitor_propagates_discovery_setup_and_cleans_safely` | **FAIL** | `run_monitored_command` returned `breach_stage=None, exit_code=0`. | **PASS** (`breach_stage=SETUP`, `cleanup_performed=True`, unrelated alive) |

Note on synthetic threshold adaptation in `902fa06`: `GA04-R2-T01/T02` and `GA04-R3a-T02/T03` were raised from `scratch_limit=1024` (bloat `4096`) to `scratch_limit=16,384` (bloat `32,768`) solely so the legitimate tracked `spec.json` IPC file passes pre-launch while the bloat file triggers breach during execution — preserving 100% of every original behavioural assertion. `M01`–`M04` patches dry-run cleanly with zero fuzz.

## 4. Resource Inventory Reconciliation

See `docs/reviews/m1-impl/RESOURCE_SUPERVISION_INVENTORY.md`.
- Every `tempfile.mkdtemp` / `tempfile.mkstemp` in `tests/harness/run.py` and `tests/harness/mutants.py` specifies `dir=` inside a tracked scratch root (zero bare system-temp dirs remain).
- Zero caller-side invocations remain for `run_preflight`, `check_case_fingerprints`, `_verify_recipe_files`, or `check_namespace_binding`.
- Zero acceptance call sites remain for legacy `_measure_in_process_phase`.
- All **861/861** recorded phases in `make verify GATE=A` (including `212` `fingerprint` with `min peak_scratch_bytes=115,121` B and `200` `namespace` phases) and `v16-03-100k-valid`'s `namespace` phase in `make verify-limits GATE=A` execute under `run_monitored_command`.

## 5. Seven Exact Gate A Command Outcomes (`APPROVED_ROOT=48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1`)

Executed sequentially; **all seven exited `0`**, stderr `0` bytes on `verify-approved`, `verify`, `verify-limits`, and `mutants`. (Host pre-check printed `avail=8,437,497,856` B before `make versions`; by the time `verify-limits` and `mutants`' clean rerun reached their unmodified 8 GiB preflight checks, available memory cleared `8,589,934,592` B cleanly with zero threshold changes.)

| Exact Command | Exit | Elapsed | Summary / Output SHA-256 |
|---|---:|---:|---|
| `make versions` | 0 | <1 s | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | 0 | 25 s | `tests/reference`: **15/15** OK (`3.085 s`); `tests/harness`: **64/64** OK (`21.460 s`) |
| `make verify-approved` | 0 | 1 s | `preflight:ok files=885`; stderr 0 B |
| `make coverage-check GATE=A` | 0 | <1 s | **402** IDs: `reference=285`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72` |
| `make verify GATE=A` | 0 | 88 s | **235/235** passed (**861/861** phases use `run_monitored_command`); stderr 0 B; `f6d8a85a55bf77b903f2b50c3d88b6d3b834113ceded03258305dfec5664c4bb` |
| `make verify-limits GATE=A` | 0 | 54 s | **12/12** passed sequentially (`v16-03` `namespace` supervised); stderr 0 B; `1e851e5695431c576359b347c63530bb49e13aa6cce1c072efcc7937e1cd55b5` |
| `make mutants GATE=A` | 0 | 151 s | **4/4** caught + clean reruns (`verify` **235/235**, `verify-limits` **12/12**); stderr 0 B; `c735f922ee3c606b40eae5ec1ee212ff3079dfe4efbf55519a1d0670e7613c17` |

## 6. Mutation & Clean-Rerun Results

All four mutants caught for their exact intended semantic transitions:
- `M01`: `accepted` / `rejected:FINGERPRINT` / `accepted` / `accepted` (`caught=True`, `r2_time=36,929,536` B, `r4_time=37,093,376` B, `agg_tree=109,756,416` B, `agg_scratch=4,889,180` B)
- `M02`: `accepted` / `rejected:NAMESPACE_BINDING` / `accepted` / `accepted` (`caught=True`, `r2_time=36,405,248` B, `r4_time=37,355,520` B, `agg_tree=110,051,328` B, `agg_scratch=4,780,357` B)
- `M03`: `accepted` / `rejected:APPROVAL_ROOT` / `accepted` / `accepted` (`caught=True`, `r2_time=36,749,312` B, `r4_time=37,224,448` B, `agg_tree=110,231,552` B, `agg_scratch=7,601,284` B)
- `M04`: `accepted` / `rejected:RESULT_MISMATCH` / `accepted` / `accepted` (`caught=True`, `r2_time=20,889,600` B, `r4_time=20,824,064` B, `agg_tree=110,002,176` B, `agg_scratch=4,508,024` B)

Clean reruns inside `make mutants GATE=A`:
- `verify`: exit `0`, **235/235**, `87.5 s`, `peak_time_rss=54,755,328` B, `peak_tree_rss=132,972,544` B, `peak_scratch=13,051,841` B, `stderr=""`.
- `verify-limits`: exit `0`, **12/12**, `50.01 s`, `peak_time_rss=923,697,152` B, `peak_tree_rss=1,006,157,824` B, `peak_scratch=269,640,284` B, `stderr=""`.

## 7. Resource Measurements & Cleanup

| Run | Preflight `time` / `tree` RSS (B) | Peak `time` RSS (B) | Peak `libproc` tree RSS (B) | Peak scratch (B) | Total elapsed (s) |
|---|---:|---:|---:|---:|---:|
| `verify GATE=A` | `34,521,088` / `71,204,864` | `55,066,624` | `92,962,816` | `11,964,731` | `60.22` |
| `verify-limits GATE=A` | `34,471,936` / `72,040,448` | `924,155,904` | `965,853,184` | `269,533,246` | `51.73` |
| `mutants GATE=A` (incl. reruns) | `34,422,784` / `71,974,912` | `923,697,152` | `1,006,157,824` | `269,640,284` | `146.31` |

Representative IPC & namespace measurements (`verify`):
- `golden-v1`: `fp_sc=220,000` B, `ns_sc=108,970` B (both `run_monitored_command`).
- `golden-v2`: `fp_sc=220,000` B, `ns_sc=108,970` B (both `run_monitored_command`).
- `approval-altered`: `fp_sc=2,932,806` B (`run_monitored_command`).
- `v16-03-100k-valid` (`verify-limits`): `fp_sc=166,935,849` B, `ns_mech=run_monitored_command`.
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

## 9. Remaining Limitations & Exceptions

- Sampled ~20 ms polling cannot guarantee catching transient sub-interval spikes or act as an OS hard memory cap; shared pages may double-count across PIDs.
- Fixed `4,096`-entry PID discovery buffer (if ever exceeded, Darwin `ENOMEM` now fails visibly with `SETUP`).
- Unused legacy `_measure_in_process_phase` remains only at `run.py:1151` for direct unit test `test_missing_measurement_fails_visibly`.
- 8 GiB host memory preflight remains sensitive to macOS memory pressure.
- Single-Mac, single-account procedural separation; all 72 deferred `COVERAGE.json` rows, production `np-gen`/`np-eval`, Go publication semantics, `/build/` `.gitignore`, and remaining 4 of 11 baseline fingerprints remain deferred.
