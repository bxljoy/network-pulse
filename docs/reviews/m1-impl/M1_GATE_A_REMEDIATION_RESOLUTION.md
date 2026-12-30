# M1 Gate A Remediation Resolution (`XIA-146`, GA01–GA08)

**Status:** **PROVISIONAL — READY FOR INDEPENDENT CODEX CLOSURE AUDIT (NOT APPROVED).**
Gate A is not approved. M1-B has not started.

## 1. Candidate & Approval Root Summary

| Item | Value |
|---|---|
| Workspace | `/Users/bxl/workspace/np-m1a-cleanroom` (offline, sandbox only) |
| Approved clean-room brief (Rev 1) | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |
| Historical freeze candidate (preserved) | `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` |
| Historical provisional approval root (868 files) | `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` |
| Pinned-tree commit (post-remediation) | `a99aab4f81cee8dc7e10748defba6c07f2460734` |
| New provisional approval root (884 files) | `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36` |
| New local freeze candidate commit | *HEAD commit containing this report* (exact SHA reported in handoff message) |

No prior commit was amended or rewritten. The original candidate `04b77c7` and its fingerprint table remain intact in Git history.

## 2. GA01–GA08 Finding-to-Remediation Matrix

| ID | Sev | Status | Commit(s) | Affected files | New / updated test identifiers | Summary of correction |
|---|---|---|---|---|---|---|
| **GA01** | P0 | Fixed | `e5162a0` | `tests/harness/run.py`, `tests/harness/test_harness.py` | `TestGA01CallerSurvival.test_timeout_preserves_caller_and_kills_owned_tree`, `TestGA01CallerSurvival.test_memory_breach_preserves_caller_kills_tree_and_cleans_scratch`, `TestGA01CallerSurvival.test_scratch_breach_preserves_caller_kills_tree_and_cleans_scratch` | Separated RSS measurement scope from termination scope; added `pid_bsdinfo`, `pid_start_time`, `_ancestor_and_self_pids`, `collect_owned_descendants`, `measure_rss_scope`, and `_kill_owned_tree` (refuses self/parent/ancestors/caller pgrp; start-time PID-reuse check). Changed breach cleanup to fire for any `breach_stage is not None` (including timeout). Verified exact `make test-oracle` exits `0`. |
| **GA02** | P1 | Fixed | `07cdb5f` | `tests/reference/oracle.py`, `tests/reference/test_oracle.py`, `tests/fixtures/curated/v18-ga02-disposition-{array,object}/*` | `TestOracle.test_ga02_unhashable_enum_fields_manifest_invalid`; curated cases `v18-ga02-disposition-array`, `v18-ga02-disposition-object` | Validated `isinstance(disp, str)` before `DISPOSITIONS` membership and `isinstance(profile, str)` before profile membership (`expected_reason` already checked `str`). Audited remaining membership/dict sites in `_validate_manifest`. Added array- and object-valued fixtures returning `RE4(MANIFEST_INVALID; full, null)` exit 4 without traceback and without opening input. |
| **GA03** | P1 | Fixed | `56abc7a` | `tests/reference/oracle.py`, `tests/reference/test_oracle.py` | `TestOracle.test_ga03_open_fifo_limits_abort_without_eof`, `TestOracle.test_ga03_read_counts_remaining_quota_and_exact_limit_controls` | Opened manifest and input with `buffering=0` (`io.FileIO`), constrained raw reads to `min(65_536, (max_bytes - total) + 1)` (and `1` byte once `attempt_count >= max_records and not in_record and not held_cr`), and aborted immediately with `RESOURCE_LIMIT` on first excess byte or excess record byte/delimiter without waiting for EOF. Preserved exact-limit positive controls, final-LF semantics, and hash rules. |
| **GA04** | P1 | Fixed | `2a1244f`, `64f4bf0` | `tests/harness/run.py`, `tests/harness/mutants.py`, `tests/harness/test_harness.py` | `TestGA04PhaseAccounting.test_recipe_build_breach_stops_and_cleans_scratch`, `test_compare_phase_measured_and_aggregated`, `test_mutant_setup_breach_cleans_scratch`, `test_missing_measurement_fails_visibly`, `test_generator_and_v01_12_phases_and_scratch_dirs` | Supervised `preflight`, `recipe_build`, `fingerprint`, `setup_copy` (`V01-12`), `subject`, `compare`, `control`, `control_compare`, `evaluator_alone`, `evaluator_alone_compare`, and in `mutants.py`: `preflight`, `mutant_setup`, `mutant_patch`, `mutant_compile`, `run1`–`run4`, and `clean_rerun`. Unified live scratch accounting via `_all_scratch_dirs` (`repo_root/build` + `scratch_root`). Recorded per-phase and aggregate peaks. Failed visibly (`SETUP`, exit 4) if `_LIBPROC`, `/usr/bin/time -l` peak RSS (normal run), or `available_memory_bytes()` (large preflight) is unavailable. |
| **GA05** | P1 | Fixed | `e38af44` | `tests/approved/COVERAGE.json`, `tests/harness/run.py`, `tests/harness/test_harness.py`, `tests/fixtures/curated/v18-14-{manifest-property-order,attempts-out-of-order}/*` | `TestCoverageAndEntryPoints.test_coverage_rejects_bad_targets_slots_and_verdicts`; curated cases `v18-14-manifest-property-order`, `v18-14-attempts-out-of-order` | Preserved `v18-14-accepted-reordered-curated` and added independent `V18-14/property-order-whitespace` (reversed keys, 4-space pretty whitespace, CRLF, ordered attempts `[0, 1]`) and `V18-14/attempts-out-of-order` (canonical key order, attempts `[1, 0]`), plus `V18-GA02/array` and `V18-GA02/object` (402 total IDs). Replaced weak resolver with `_validate_coverage_target` checking recipes, Makefile targets + test AST, mutant patches, anchors, unique `delivery_index` slots, and exact `expected_verdict` fields. Preserved `E04-03` definition-only and all 72 deferred production rows. |
| **GA06** | P1 | Fixed | `65a8ec1` | `tests/fixtures/curated/v16-26-stdout-closed-pipe/case.json`, `tests/fixtures/curated/v16-27-stdout-closes-midway/case.json`, `tests/harness/run.py`, `tests/harness/test_harness.py` | `TestProcessNonResultAndModeBranch.test_failed_stdout_group` | Updated Gate A failed-stdout stubs to call `os._exit(4)` only inside `except BrokenPipeError:` / `EPIPE` (exit `3` on other `OSError`, exit `0` if writes succeed). Required `midway_pipe` reader to observe `>= midway_read_bytes` before closing, set `partial_stdout_accepted=False`, and verified `compare.parse_strict_json(prefix_bytes)` fails with `RESULT_SYNTAX` (`midway_prefix_rejected_syntax=True`). Added negative tests rejecting unconditional exit-4 no-write stubs on `midway_pipe` and rejecting `v16-26` stub on an open stdout pipe. |
| **GA07** | P2 | Fixed | `61f50f0` | `tests/reference/test_oracle.py` | `TestOracle.test_closed_stdout_pipe_exits_4_sanitized`, `TestOracle.test_manifest_rejection_never_opens_input` | Replaced direct helper invocation with child driver invoking real `oracle.main(['--manifest', mf, '--input', inp])` while spying on both `builtins.open` and `os.open` (input file exists; 4 invalid/depth-33 cases verify `opened == [mf]`, `rc == 4`, empty stderr, exact `run_error_reason`). Derived leak markers in closed-pipe test directly from `case.json` and copied `input.jsonl` (including real region marker `np_payload_marker_7c5d9e2f`, `dataset_id`, `event_id`, path markers). Preserved deferred production reader-injection test. |
| **GA08** | P2 | Fixed | `890b4a9` | `tests/reference/refgen.py`, `tests/harness/INTERFACE.md` | Verified `run_case` / `_run_generator_check` / `recipes.py` always use fresh `tempfile.mkdtemp` output paths | Documented clean-room fresh-output-path assumption (`os.replace`) in `refgen.py` docstring/comment and `INTERFACE.md`. Did not introduce production Go publication code; preserved all Gate B no-overwrite and publication-cleanup requirements. |

Pin regeneration commit: `a99aab4` (`tests/approved/FINGERPRINTS.sha256`, 868 → 884 entries; 0 missing, 0 extra).

## 3. Original Failure Evidence & Regression Verification

- **GA01:** Reproduced in an isolated session — a sibling sharing the caller's process group died with `SIGTERM` (`-15`) during `run_monitored_command` timeout breach (caused by adding `os.getpgrp()` to `discovered_pids`). This was the true root cause of the earlier 3× `make test-oracle` cancellations. After `e5162a0`, all three `TestGA01CallerSurvival` tests confirm `sib_alive=True`, `gc_alive=False`, and `scratch_exists=False`; exact `make test-oracle` exited `0`.
- **GA02:** Reproduced `expected_disposition: []` → `rc=1` `TypeError: cannot use 'list' as a set element` and `{}` → `rc=1` `TypeError: cannot use 'dict' as a set element`. After `07cdb5f`, both new curated cases plus `profile` and `expected_reason` `[]`/`{}` cases return exit `4`, `MANIFEST_INVALID`, full manifest hash, null input hash, sanitized empty stderr, and no traceback.
- **GA03:** Reproduced `oracle.py` blocking past 1.0 s on an open FIFO containing `b"x\n" * 100_000 + b"y"` waiting for EOF / 64 KiB `BufferedReader` fill. After `56abc7a`, real open-FIFO tests abort immediately without EOF for attempt cap+`y`, attempt cap+extra `\n`, 128 MiB+1 manifest, and 256 MiB+1 input; spy-reader tests assert exact request sizes (`[11]`, `[11, 1]`, `[6]`, `[101, 1]`) and preserve exact-limit positive controls.
- **GA04:** Previously `recipe_build`, `compare`, `generator_output`/`cli_non_result`/`V01-12` `setup_copy`, and `mutants.py` setup/patch/compile/run phases were either unmonitored or checked `[scratch_root]` instead of `_all_scratch_dirs`. After `2a1244f` + `64f4bf0`, all 5 `TestGA04PhaseAccounting` tests pass, including breach cleanup for `recipe_build`, `mutant_setup`, and `V01-12` `setup_copy`, plus visible `SETUP` failures when `_LIBPROC` or `available_memory_bytes()` is unavailable.
- **GA05:** Previously `check_coverage` could accept bogus target strings, wrong label slots, and wrong expected verdicts, and `V18-14` lacked an independent manifest property-order/whitespace control. After `e38af44`, `test_coverage_rejects_bad_targets_slots_and_verdicts` rejects nonexistent recipes, nonexistent entry targets, nonexistent mutants, wrong reason/status/rejection verdicts, and bad label slot `99`; all 402 entries resolve validly.
- **GA06:** Previously a stub exiting `4` without writing could satisfy failed-stdout acceptance, and `midway_pipe` did not verify the prefix bytes were received and unparseable as complete JSON. After `65a8ec1`, `test_failed_stdout_group` passes with a no-write exit-4 negative control rejected, open-stdout `v16-26` stub rejected as `PROCESS`, partial bytes rejected as `RESULT_SYNTAX`, and live `v16-27` verifying `midway_bytes_read=1024`, `midway_prefix_rejected_syntax=True`, `partial_stdout_accepted=False`.
- **GA07:** Previously `test_closed_stdout_pipe_exits_4_sanitized` checked a hardcoded `"np_oracle_payload_55667788"` absent from `v16-26-stdout-closed-pipe/input.jsonl` (actual wire region marker is `"np_payload_marker_7c5d9e2f"`), and `test_manifest_rejection_never_opens_input` called internal helpers rather than `oracle.main()`. After `61f50f0`, both tests pass zero-warning checks against the real entry point and actual wire payload markers.
- **GA08:** Previously `refgen.py` line 453 carried a misleading collision-recheck comment above `os.replace`. Updated docs/comments clarify fresh-output-path assumption without changing behavior or pulling Gate B Go publication code into M1-A.

Note on `M01`–`M04` patches: all four passed `patch -p1 --dry-run` cleanly with zero fuzz/offsets after remediation.

## 4. Full Gate A Verification Results (`APPROVED_ROOT=797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`)

Initial attempt at `make verify-limits GATE=A` and `make mutants GATE=A`'s clean rerun of `verify-limits` were correctly rejected by the unmodified 8 GiB (`8,589,934,592` B) available-memory preflight (`7,933,935,616` B, `8,194,228,224` B, `8,248,295,424` B, and `8,562,475,008` B observed while the host was under memory pressure). Thresholds were **not** relaxed. After the owner freed host memory (`9,073,868,800` B available, `+461.52` MiB headroom), all seven exact Gate A commands completed with exit `0`:

| Exact Command | Exit | Elapsed | Summary / Output SHA-256 |
|---|---:|---:|---|
| `make versions` | 0 | <1 s | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | 0 | 11.4 s | `tests/reference`: **15/15** OK (2.898 s); `tests/harness`: **22/22** OK (8.543 s); Make survived |
| `make verify-approved` | 0 | <1 s | `shasum -c` OK + `preflight:ok files=884` |
| `make coverage-check GATE=A` | 0 | <1 s | **402** IDs: `reference=285`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72` |
| `make verify GATE=A` | 0 | 36 s | **235/235** passed (205 `evaluator_result`, 5 `generator_output`, 21 `cli_non_result`, 4 `harness_rejection`), 0 failed, stderr 0 B; `ce203bdd0c99182a670ede2cd8c5e65c8a814d97f860cf0d8b2d22df8d40d628` |
| `make verify-limits GATE=A` | 0 | 52 s | **12/12** passed sequentially, 0 failed, stderr 0 B; `18630af8d3ced7b0cd21d2166e15a08c386dd13c616a3ec848f2c6c006584986` |
| `make mutants GATE=A` | 0 | 97 s | **4/4** caught + clean rerun (`verify` **235/235**, `verify-limits` **12/12**), stderr 0 B; `a1af1d3cce9fe28d35e163a1c236da7cc4b1b0d4506f521f1ad1c62a660be679` |

Negative-control rejection stages: `pair-replaced` → `rejected:FINGERPRINT` (`eval_alone=accepted`), `binding-altered` → `rejected:NAMESPACE_BINDING` (`eval_alone=accepted`), `expected-altered` → `rejected:FINGERPRINT`, `approval-altered` → `rejected:APPROVAL_ROOT`, `V01-14`×4 → `rejected:SETUP`, `V01-15`×4 → `rejected:FINGERPRINT`.

Mutant outcomes (all 4 `caught=True`, all 7 phases supervised per mutant):
- `M01`: `accepted` / `rejected:FINGERPRINT` / `accepted` / `accepted`
- `M02`: `accepted` / `rejected:NAMESPACE_BINDING` / `accepted` / `accepted`
- `M03`: `accepted` / `rejected:APPROVAL_ROOT` / `accepted` / `accepted`
- `M04`: `accepted` / `rejected:RESULT_MISMATCH` / `accepted` / `accepted`

Clean reruns inside `make mutants GATE=A`:
- `verify`: `exit_code=0`, `235/235`, `35.81 s`, stderr `""`
- `verify-limits`: `exit_code=0`, `12/12`, `51.16 s`, stderr `""`

## 5. Aggregate Resource Measurements & Scratch Cleanup

Limits unchanged: **4 GiB** RSS (`4,294,967,296` B), **2 GiB** logical scratch (`2,147,483,648` B), **256 MiB** stdout, **64 KiB** stderr; large-run preflight **8 GiB** available memory, **5 GiB** free disk (`323,584,000,000` B observed free).

| Run | Preflight `time` RSS (B) | Peak `time` RSS (B) | Peak `libproc` tree RSS (B) | Peak scratch (B) | Total elapsed (s) |
|---|---:|---:|---:|---:|---:|
| `verify GATE=A` | 34,095,104 | 55,066,624 | 93,814,784 | 11,911,565 | 21.44 |
| `verify-limits GATE=A` | 34,586,624 | 921,911,296 | 1,048,100,864 | 269,029,424 | 46.98 |
| `mutants GATE=A` (incl. reruns) | 33,472,512 | 923,762,688 | 1,085,669,376 | 269,038,925 | 92.62 |

Phase-level peak breakdown for the heaviest recipe (`v16-03-100k-valid`): `recipe_build` `time_rss=106,692,608` B, `subject` `time_rss=921,911,296` B, `compare` `time_rss=67,223,552` B, aggregate `tree_rss=1,048,100,864` B, aggregate `scratch=212,821,628` B.
`build/harness-scratch/` was verified empty (`total 0`) after verification.

## 6. Protected Input & Fixture Integrity Verification

All 8 approved clean-room inputs, golden v1, and golden v2 matched their original SHA-256 digests unchanged:

| File | Verified SHA-256 |
|---|---|
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |
| `M1_A_CLEAN_ROOM_BRIEF.md` | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |
| `tests/fixtures/golden/golden-gen-v2.jsonl` | `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8` |
| `tests/fixtures/golden/golden-gen-v2.manifest.json` | `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc` |
| `tests/fixtures/golden/golden-gen-v2.expected.json` | `cbc4eab65f846643722986743705a0aa18a4327ef265e0009df27fc34065674a` |

Scope check: no `simulator/`, `engine/`, `.gitignore`, `*.go`, or `*.rs` files exist.

New regression fixture digests:
- `v18-ga02-disposition-array`: `manifest.json` `4b30a46c3b30cf4c1ee3716d28a3599612166827369e6b733f1c23f1e6cdd14b`, `expected.json` `32d2cdca45db88714b65aef58fc56ad2aef816081b0f52719b511cfc91ca4a55`, `input.jsonl` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `v18-ga02-disposition-object`: `manifest.json` `0c8e395cddc3b93017a84652a4ddf2ace3ebab09758cd5b9b8ba2685110386fa`, `expected.json` `0733815356024815285147aa022cc24829af24fde1a3a6073db4bb9e6100b114`, `input.jsonl` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `v18-14-manifest-property-order`: `manifest.json` `12b5a4ba277076686f462e77a2bcc3044ebc1adef842266366f14353057e8122`, `expected.json` `9167cedcc46bde648f3b2f13bc9f956a0bbc482f1100ba9ee85cd1c57f582126`, `input.jsonl` `fb2b1bf50ec8b0cbe034fe4500c49d014e79470fcad24434a50af1630eb3f44d`
- `v18-14-attempts-out-of-order`: `manifest.json` `ef044b99da6b49366174a4ab2fcfe0df91e5578ad1d76480d8a5bc7bd9e074a7`, `expected.json` `f47316ebfbf47e143d59311a86b6cc226ef34825a7b7b3d3424bb959411a9733`, `input.jsonl` `e3d064d1fcc7055a9e981d38195121444f8be766195219cab2cf7f7bbdf16f81`

## 7. Deferred Production Requirements

All 72 deferred `COVERAGE.json` rows remain marked `deferred`:
- `E04-03` (`G`, Gate B, definition only — requires Go mutant `M06`).
- 63 Rust `R` tests (Gates B/C, including deferred production reader-injection test).
- 4 Go `T` tests (`V01-04`, `V01-05`, `V15/M05`, `V15/M06`, Gate B).
- 4 `V17` `O` rows (`V17-01..04`, Gates B/C/D).

Also deferred: all production `np-gen`/`np-eval` runs, Go `np-gen` no-overwrite and publication-cleanup verification (GA08 / Gate B), Rust toolchain/lockfile/licenses, Rust property seeds (`V14-05`), owner defect exercise (`V17-04`), integrator `/build/` `.gitignore` entry, and the remaining 4 of 11 baseline fingerprints.

## 8. Remaining Limitations, Risks & Unresolved Items

- **Unresolved GA01–GA08 findings:** none in M1-A scope; awaiting independent Codex closure audit and owner approval.
- **Polling limitation (documented):** ~20 ms `libproc` polling is best-effort and cannot provide an absolute OS hard-memory cap against transient sub-interval spikes; shared pages may double-count across PIDs in the monitored tree.
- **Aborted in-process `fingerprint` phase metrics:** in `harness_rejection` controls (`binding-altered`, `expected-altered`, `pair-replaced`, and post-copy `approval-altered`), raising `HarnessRejection` inside `_measure_in_process_phase` exits the phase before returning a `fingerprint` stats dict (supervision of `setup_copy`, `evaluator_alone`, and `evaluator_alone_compare` still records cleanly).
- **Host memory sensitivity:** the 8 GiB `available_memory_bytes()` preflight rejected initial runs when host pressure left 7.39–7.97 GiB free+inactive+speculative on this 24 GiB Mac; once headroom was freed, runs passed cleanly with unmodified limits.
- **Closed-pipe no-write ambiguity nuance (GA06):** on `closed_pipe`, a binary that exits `4` without writing cannot be distinguished from the closed fd alone; protection combines (a) stubs exiting `4` only inside `BrokenPipeError`/`EPIPE`, (b) open-pipe `with_control: true` (`OK0`) rejecting unconditional exit-4 stubs, and (c) `midway_pipe` verifying `>= midway_read_bytes` received and rejecting partial JSON as `RESULT_SYNTAX`.
- **Independence limit:** single Mac, single user account (procedural separation, not technical isolation).
- **Integration note:** commit SHAs change on import into the main repository; approval root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36` depends only on file bytes and must remain identical.
