# M1 Evidence Record — Gate A Provisional Candidate (Post-Remediation, `M1_EVIDENCE.md`)

**Status:** **PROVISIONAL (NOT APPROVED).** Gate A requires independent Codex closure audit and explicit owner approval.
**Milestone / Stage:** M1-A only (no `simulator/`, `engine/`, `.gitignore`, Go, or Rust code exists; M1-B has not started).
**New Provisional Approval Root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
`48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` (885 pinned entries; not stored as a trust source — repeated here for convenience only).
**Superseded Historical Candidates / Roots (preserved intact in Git history):**
- Initial candidate `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` — root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` (868 pinned entries)
- Remediation R1 candidate `ba35459ffd498a619292073a20aee43c527564e7` — root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36` (884 pinned entries)
- Remediation R2 candidate `7fae92c3e034cd1b19336312790e3f41d076a5c5` — root `cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867` (885 pinned entries)
- Remediation R3 candidate `8545189b806d247f3e01c61a932549ec499969a0` — root `f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24` (885 pinned entries)

---

## 1. Baseline fingerprints (7 of 11 held in clean-room folder)

| File | SHA-256 (verified unchanged) |
|---|---|
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |

Remaining 4 of 11 baseline fingerprints: **deferred to integrator** (not exported in clean-room folder per Brief §B5).
Clean-room brief verified: `M1_A_CLEAN_ROOM_BRIEF.md` = `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8`.

## 2. Approved table digests & Golden v2

| File | SHA-256 | Bytes |
|---|---|---:|
| `tests/fixtures/golden/golden-gen-v2.jsonl` | `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8` | 2,278 |
| `tests/fixtures/golden/golden-gen-v2.manifest.json` | `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc` | 5,347 |
| `tests/fixtures/golden/golden-gen-v2.expected.json` | `cbc4eab65f846643722986743705a0aa18a4327ef265e0009df27fc34065674a` | — |
| `tests/approved/FINGERPRINTS.sha256` | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` | — |
| `tests/approved/RECIPE_FINGERPRINTS.json` | `aed4c861782cb53c8eedceae5a6437b1c62471e9680fdb9345abfc961954f43f` | — |
| `tests/approved/namespace_bindings.json` | `db1425d79347358b50e126a4ec8ac9f5b71dac4f912a93c1c7062a45c079afb7` | — |
| `tests/approved/COVERAGE.json` | `edcd28fb21d6950c42c67f5bad677ab20afd0be05e42db87aca5593ade67edfe` | — |
| `tests/approved/COVERAGE_BINDINGS.json` | `2395d9a2caa6a36e3326e4ee1777e1e485d1ddbb45e793e15fc38cea9e0ff269` | — |

## 3. Tool versions, host, and deferred build metadata

- **Python:** `Python 3.14.11` at `/opt/homebrew/bin/python3.14` (matches pin).
- **Go:** `go version go1.27.5 darwin/arm64` (matches pin; version check only, no Go code written).
- **OpenSSL:** `OpenSSL 4.1.1 1 Dec 2026`.
- **`bc`:** `bc 7.0.3`.
- **Rust toolchain, lockfile hash, Cargo features, licenses:** **deferred** (M1-B+).
- **Host:** macOS arm64, 24 GiB RAM (`25,769,803,776` bytes), ~301 GiB (`323,584,000,000` bytes) free disk during remediation verification.
- **Note:** `.gitignore` is intentionally absent here (integrator appends `/build/` when importing A1 per Brief §B5); `/build/` is excluded locally via `.git/info/exclude`.

## 4. Commit order (local clean-room repository, §6.1 + GA01–GA08 remediation)

| Order | Local SHA | Scope |
|---|---|---|
| Input 1 | `57002d3` | Imported clean-room inputs |
| Input 2 | `3f61aea` | Refreshed brief to Revision 1 |
| A1 | `b49518d` | Layout, `.gitattributes`, Gate A `Makefile`, `tests/mutants/{go,rust}/.gitkeep` |
| A2 | `68a9eda` | `tests/reference/HAND_CALCULATIONS.md` (OpenSSL + `bc`, before any Python file) |
| A3+A4 | `fa0f1de` | `refgen.py`, `test_refgen.py`, `golden-gen-v2.*` |
| A7a | `2294a2d` | `INTERFACE.md`, `compare.py`, `run.py`, `test_harness.py`, `M01–M04` patches + `map.json` |
| A6a | `31f677f` | 239 curated case dirs + 4 control dirs (committed before `oracle.py` existed) |
| A5+A6b | `0957865` | `oracle.py`, `test_oracle.py`, 200/200 agreement check |
| A7b | `4ccbf0c` | `recipes.py`, `test_recipes.py` |
| A8a+A7c | `4e14b22` | `tests/approved/*`, `REQUIRED_COVERAGE_IDS`, coverage/entry-point self-tests, `mutants.py` |
| A8b (historical) | `04b77c7` | Original provisional freeze candidate (root `6d996ed2...e127`, preserved untouched) |
| GA01 | `e5162a0` | Separate measurement and termination scopes in `run.py`; `TestGA01CallerSurvival` |
| GA02 | `07cdb5f` | Validate enum scalar types before membership in `oracle.py`; `v18-ga02-disposition-{array,object}` |
| GA03 | `56abc7a` | Unbuffered `remaining+1` streaming reads & immediate limit abort in `oracle.py` |
| GA04 (1) | `2a1244f` | Supervise `recipe_build`, `compare`, `preflight`, and `mutants.py` phases; visible measurement failures |
| GA05 | `e38af44` | Split `V18-14` variants; enforce targets, label slots, and verdicts in `check_coverage` (402 IDs) |
| GA06 | `65a8ec1` | Failed-stdout stubs exit 4 only on `BrokenPipeError`/`EPIPE`; verify `midway_pipe` prefix & syntax rejection |
| GA07 | `61f50f0` | Real `oracle.main()` open-spy test; wire-input-derived leak markers in `test_oracle.py` |
| GA04 (2) | `64f4bf0` | Supervise `generator_output`, `cli_non_result`, and `V01-12` `setup_copy` with full `scratch_dirs` |
| GA08 | `890b4a9` | Document `refgen.py` fresh-output-path assumption and updated `INTERFACE.md` |
| Pin | `a99aab4` | Regenerate `tests/approved/FINGERPRINTS.sha256` (884 files, root `797d8356...8f36`) |
| Docs (R1, historical) | `ba35459` | R1 candidate (`797d8356...8f36`, preserved untouched) |
| R2 tests (RED) | `8def59b` | Add failing regression tests for GA04-R2, GA05-R2, GA06-R2 before fixes (14 fail, 0 err, 3 controls pass) |
| GA04-R2 | `9fe30e6` | Live RSS/scratch budget enforcement in fingerprint, preflight, and `Makefile` `shasum` diagnostics |
| GA05-R2 | `3862242` | Authoritative `COVERAGE_BINDINGS.json`, raw-byte semantic checks, and recipe verdict validation |
| GA06-R2 | `878c7d3` | Paired open/closed pinned-stub execution & nonce-correlated EPIPE evidence on `v16-26` |
| R2 pin | `ba3a0c3` | Update `INTERFACE.md` and regenerate `FINGERPRINTS.sha256` (885 files, root `cc3fa838...5867`) |
| R2 docs (historical) | `7fae92c` | R2 candidate (`cc3fa838...5867`, preserved untouched) |
| R3 tests (RED) | `c99ab3e` | Add failing regression tests for GA04-R3a, GA04-R3b, GA04-R3c before fixes (8 fail, 0 err, 4 controls pass) |
| GA04-R3 | `49f23b9` | Migrate fingerprint/preflight to cancellable `run_monitored_command`, fail on live metadata errors, preserve Make exit classification |
| R3 pin | `698a46d` | Update `INTERFACE.md` and regenerate `FINGERPRINTS.sha256` (885 files, root `f264146f...9f24`) |
| R3 docs (historical) | `8545189` | R3 candidate (`f264146f...9f24`, preserved untouched) |
| R4 tests (RED) | `275be73` | Add failing regression tests for GA04-R4a, GA04-R4b, GA04-R4c before fixes (9 fail, 2 err, 2 controls pass) |
| GA04-R4 | `902fa06` | Track fingerprint IPC in scratch, supervise ordinary namespace checks, handle Darwin `0+ENOMEM` discovery errors |
| R4 pin | `211f781` | Update `INTERFACE.md` and regenerate `FINGERPRINTS.sha256` (885 files, root `48b9835a...9db1`) |
| R4 docs | *HEAD commit* | Updated `INDEPENDENCE.md`, `M1_EVIDENCE.md`, `GATE_A.md`, new `RESOURCE_SUPERVISION_INVENTORY.md` & `M1_GATE_A_REMEDIATION_R4_RESOLUTION.md` |

Production commits: **none** (M1-B not started).

## 5. Independence record and A6b resolution

See `docs/reviews/m1-impl/INDEPENDENCE.md` (including the §5.3 honest limit: same Mac, same user account — procedural separation, not technical isolation).

- <a id="e04-01"></a>**E04-01 (`record`):** `golden-gen-v2.jsonl` (`2278` B, `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8`) and `golden-gen-v2.manifest.json` (`5347` B, `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc`) derived by hand with OpenSSL + `bc` in A2 (`68a9eda`), then reproduced byte-for-byte by `refgen.py` in A3/A4 (`fa0f1de`). `golden-gen-v2.expected.json` was written from the A2 hand derivation and subsequently matched by `oracle.py` in A5/A6b (`0957865`).
- <a id="e04-02"></a>**E04-02 (`record`):** `golden-gen-v2` contains both null (`idx 0, 1`) and non-null (`idx 2, 3, 4, 5`) latency samples; two populated buckets (`[12:00:00, 12:00:20)` with 4 obs, `[12:00:20, 12:00:40)` with 2 obs); and sorted `event_id` order (`5, 1, 4, 3, 0, 2` by original delivery index) differs from delivery order (`0, 1, 2, 3, 4, 5`).
- **A6b disagreement resolved (§5.5):** Initial `oracle.py` run against 200 committed cases passed 194 and failed 6 (`golden-gen-v1`, `golden-gen-v2`, wrappers `golden-v1`/`golden-v2`, `pair-replaced`, `binding-altered`). Cause: `oracle.py`'s normal-profile grid validator applied no-leading-zero `UINT_STR_RE` to the zero-padded `node-0001` suffix. Spec §1 mandates minimum width 4 zero-padding (`node-0001`, `node-10000`). Fixed `oracle.py` to accept ASCII digits with `len <= 6` and exact `f"node-{idx:04d}"` match. Rerun: **200/200 passed**.

## 6. Gate A command results (R4 provisional root `48b9835a...9db1`; R1–R3 history preserved)

All 7 exact approved Gate A commands exited `0` sequentially with `0` B stderr on `verify-approved`, `verify`, `verify-limits`, and `mutants`. See `docs/reviews/m1-impl/M1_GATE_A_REMEDIATION_R4_RESOLUTION.md` and `docs/reviews/m1-impl/RESOURCE_SUPERVISION_INVENTORY.md` for R4 evidence; R1–R3 records remain archived in their respective resolution reports.

| Command | Exit | Result | Output SHA-256 | Elapsed | Notes |
|---|---:|---|---|---:|---|
| `make versions` | 0 | PASS | — | <1 s | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | 0 | PASS | — | 25 s | `tests/reference`: **15/15** (3.085 s); `tests/harness`: **64/64** (21.460 s, incl. 13 R4 tests) |
| `make verify-approved` | 0 | PASS | — | 1 s | `preflight:ok files=885`; stderr 0 B |
| `make coverage-check GATE=A` | 0 | PASS | — | <1 s | 402 IDs verified against `COVERAGE_BINDINGS.json`, raw wire bytes, and recipe verdicts (`deferred=72`) |
| `make verify GATE=A` | 0 | PASS | `f6d8a85a55bf77b903f2b50c3d88b6d3b834113ceded03258305dfec5664c4bb` | 88 s | **235/235** passed; **861/861** phases use `run_monitored_command` (`min fp_sc=115,121 B`, `200` `namespace`); stderr 0 B |
| `make verify-limits GATE=A` | 0 | PASS | `1e851e5695431c576359b347c63530bb49e13aa6cce1c072efcc7937e1cd55b5` | 54 s | **12/12** passed sequentially (`v16-03` `namespace` supervised); stderr 0 B |
| `make mutants GATE=A` | 0 | PASS | `c735f922ee3c606b40eae5ec1ee212ff3079dfe4efbf55519a1d0670e7613c17` | 151 s | **4/4** caught for exact semantic transitions + clean reruns (`verify` **235/235**, `verify-limits` **12/12**); stderr 0 B |

R4 run aggregates: `verify` (`peak_time_rss=55,066,624` B, `peak_tree_rss=92,962,816` B, `peak_scratch=11,964,731` B, `total_elapsed_s=60.22`); `verify-limits` (`peak_time_rss=924,155,904` B, `peak_tree_rss=965,853,184` B, `peak_scratch=269,533,246` B, `total_elapsed_s=51.73`); `mutants` (`peak_time_rss=923,697,152` B, `peak_tree_rss=1,006,157,824` B, `peak_scratch=269,640,284` B, `total_elapsed_s=146.31`; `clean_rerun.verify` 235/235 `87.5 s`, `clean_rerun.verify-limits` 12/12 `50.01 s`, `stderr=""`). `build/harness-scratch/` empty.

### 6.0-R3 Historical R3 Gate A command results (superseded root `f264146f...9f24`)

R3 run aggregates: `verify` (`peak_time_rss=55,033,856` B, `peak_tree_rss=94,142,464` B, `peak_scratch=11,964,731` B, `total_elapsed_s=39.02`); `verify-limits` (`peak_time_rss=923,713,536` B, `peak_tree_rss=1,050,673,152` B, `peak_scratch=269,409,432` B, `total_elapsed_s=46.77`); `mutants` (`preflight` via `run_monitored_command`, `peak_time_rss=923,828,224` B, `peak_tree_rss=1,091,043,328` B, `peak_scratch=269,515,940` B, `total_elapsed_s=125.90`; `clean_rerun.verify` 235/235 `63.75 s`, `clean_rerun.verify-limits` 12/12 `54.12 s`, `stderr=""`). `build/harness-scratch/` empty.

### 6.0-R2 Historical R2 Gate A command results (superseded root `cc3fa838...5867`)

R2 highlights (all previous R1 results remain archived in `M1_GATE_A_REMEDIATION_RESOLUTION.md`):
- `v16-26-stdout-closed-pipe`: `accepted` (`open_stub_control_passed=true`, `epipe_evidence_verified=true`, `partial_stdout_accepted=false`, `control=accepted`).
- `v16-27-stdout-closes-midway`: `accepted` (`midway_bytes_read=1024`, `midway_prefix_rejected_syntax=true`, `partial_stdout_accepted=false`, `control=accepted`).
- `harness_rejection` `phase_stats.fingerprint` now populated on all 4 controls (`pair-replaced`: `41,418,752` B; `binding-altered`: `41,385,984` B; `expected-altered`: `41,418,752` B; `approval-altered`: `41,353,216` B; all `breach_stage=None`).
- R2 run aggregates: `verify` (`peak_time_rss=55,033,856` B, `peak_tree_rss=96,567,296` B, `peak_scratch=11,964,731` B, `total_elapsed_s=19.57`); `verify-limits` (`peak_time_rss=923,877,376` B, `peak_tree_rss=1,052,819,456` B, `peak_scratch=269,398,055` B, `total_elapsed_s=46.26`); `mutants` (`peak_time_rss=923,648,000` B, `peak_tree_rss=1,091,977,216` B, `peak_scratch=269,503,896` B, `total_elapsed_s=89.67`); `clean_rerun.verify` 235/235 (`33.51 s`, `stderr=""`), `clean_rerun.verify-limits` 12/12 (`50.46 s`, `stderr=""`). `build/harness-scratch/` empty.

### 6.0 Historical R1 Gate A command results (superseded root `797d8356...8f36`)

*(Subsections 6.1–6.4 below preserve the exact historical R1 evidence verbatim; R2 results and failure-path evidence appear in §6 above and in `docs/reviews/m1-impl/M1_GATE_A_REMEDIATION_R2_RESOLUTION.md`.)*

### 6.1 Negative harness controls and rejection stages (`verify GATE=A`)

| Control | Matrix ID | Outcome | Test passed | Evaluator alone |
|---|---|---|---|---|
| `pair-replaced` | V01-09 | `rejected:FINGERPRINT` | true | `accepted` (`OK0`) |
| `binding-altered` | V01-10 | `rejected:NAMESPACE_BINDING` | true | `accepted` (`OK0`) |
| `expected-altered` | V01-11 | `rejected:FINGERPRINT` | true | n/a |
| `approval-altered` | V01-12 | `rejected:APPROVAL_ROOT` | true | n/a (`setup_copy` supervised: `2,592,885` B scratch, `71,188,480` B tree RSS) |
| `entry-missing-root` (4 targets) | V01-14 | `rejected:SETUP` (via `test_harness.py`) | true | n/a |
| `entry-unlisted-file` (4 targets) | V01-15 | `rejected:FINGERPRINT` (via `test_harness.py`) | true | n/a |

Failed-stdout controls (Gate A stubs exiting 4 only on `BrokenPipeError`/`EPIPE` + `oracle.py` `OK0` controls):
- `v16-26-stdout-closed-pipe`: `accepted` (exit 4, closed pipe, `partial_stdout_accepted=false`, no leaked markers); `OK0` control `accepted` (`time_rss=23,560,192` B); aggregate `peak_time_rss=38,518,784` B, `peak_tree_rss=59,932,672` B, `peak_scratch=56,896` B.
- `v16-27-stdout-closes-midway`: `accepted` (`midway_bytes_read=1024`, `midway_prefix_rejected_syntax=true`, `partial_stdout_accepted=false`, exit 4, no leaked markers); `OK0` control `accepted`; aggregate `peak_time_rss=120,193,024` B, `peak_tree_rss=165,429,248` B, `peak_scratch=65,394,637` B.

New regression cases in `verify GATE=A`:
- `v18-ga02-disposition-array`: `accepted` (`RE4/MANIFEST_INVALID`, exit 4, no traceback).
- `v18-ga02-disposition-object`: `accepted` (`RE4/MANIFEST_INVALID`, exit 4, no traceback).
- `v18-14-manifest-property-order`: `accepted` (`OK0`, reversed keys + 4-space whitespace + CRLF, attempts in order `[0, 1]`).
- `v18-14-attempts-out-of-order`: `accepted` (`OK0`, compact canonical key order, attempts out of order `[1, 0]`).

### 6.2 Large-recipe measurements (`verify-limits GATE=A`, limits: 4 GiB RSS / 2 GiB scratch)

Preflight: `time_max_rss_bytes=34,586,624`, `peak_tree_rss_bytes=34,586,624`, `peak_scratch_bytes=590,043`, `elapsed_s=0.0421`.
Run aggregate: `peak_time_rss_bytes=921,911,296`, `peak_tree_rss_bytes=1,048,100,864`, `peak_scratch_bytes=269,029,424`, `total_elapsed_s=46.9756`.

| Recipe | Outcome | `recipe_build` time RSS (B) | `subject` time RSS (B) | `compare` time RSS (B) | Agg. `libproc` tree RSS (B) | Agg. scratch (B) | Agg. elapsed (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| `v16-03-100k-valid` | `accepted` (`OK0`) | 106,692,608 | 921,911,296 | 67,223,552 | 1,048,100,864 | 212,821,628 | 18.72 |
| `v16-05-final-lf-result` | `accepted` (`OK0`) | 25,133,056 | 265,551,872 | 57,229,312 | 391,741,440 | 92,959,759 | 7.63 |
| `v16-06-input-256mib` | `accepted` (`OK0`) | 24,379,392 | 23,248,896 | 21,053,440 | 150,552,576 | 269,029,424 | 0.71 |
| `v16-07-input-256mib-plus-1` | `accepted` (`RE4/RESOURCE_LIMIT`) | 24,494,080 | 23,216,128 | 20,840,448 | 150,667,264 | 269,027,322 | 0.69 |
| `v16-08-manifest-128mib` | `accepted` (`OK0`) | 25,264,128 | 293,617,664 | 20,594,688 | 419,774,464 | 134,810,395 | 0.59 |
| `v16-09-manifest-128mib-plus-1` | `accepted` (`RE4/RESOURCE_LIMIT`) | 25,575,424 | 159,367,168 | 20,480,000 | 281,886,720 | 134,809,150 | 0.31 |
| `v16-10-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 24,461,312 | 192,544,768 | 20,873,216 | 316,243,968 | 19,980,850 | 1.17 |
| `v16-11-logical-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 25,182,208 | 569,688,064 | 20,824,064 | 694,386,688 | 56,181,294 | 4.64 |
| `v16-12-escaped-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 25,231,360 | 192,856,064 | 20,889,600 | 235,585,536 | 19,980,879 | 1.17 |
| `v16-13-logical-num-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 24,756,224 | 192,577,536 | 20,840,448 | 235,307,008 | 19,980,885 | 1.17 |
| `v16-14-windows-100000` | `accepted` (`OK0`) | 24,723,456 | 119,930,880 | 52,920,320 | 165,167,104 | 65,392,402 | 5.08 |
| `v16-27-stdout-closes-midway` (stub) | `accepted` (exit 4) | 24,723,456 | 13,041,664 | n/a (`control_compare`) | 165,429,248 | 65,394,637 | 5.06 |

Note: `libproc` tree RSS sums the harness Python process plus its verified live descendants only (never unrelated process-group members). Polling (~20 ms) is best-effort and cannot guarantee catching brief sub-interval spikes or provide an absolute OS hard-memory cap; shared pages may double-count across PIDs.

### 6.3 Small-suite summary (`verify GATE=A`)

- Preflight: `time_max_rss_bytes=34,095,104`, `peak_tree_rss_bytes=34,095,104`, `peak_scratch_bytes=53,082`, `elapsed_s=0.0403`.
- Run aggregate: `peak_time_rss_bytes=55,066,624` (`v08-08-cap-after-conflict`), `peak_tree_rss_bytes=93,814,784` (`v16-04-100001-records`), `peak_scratch_bytes=11,911,565` (`v01-07-gen-node-10000`), `total_elapsed_s=21.4439`.

### 6.4 Harness mutants (`mutants GATE=A`) and clean rerun

Preflight: `time_max_rss_bytes=33,472,512`, `peak_tree_rss_bytes=33,472,512`, `peak_scratch_bytes=599,544`, `elapsed_s=0.0389`.
Overall aggregate (preflight + 4 mutants + both clean reruns): `peak_time_rss_bytes=923,762,688`, `peak_tree_rss_bytes=1,085,669,376`, `peak_scratch_bytes=269,038,925`, `total_elapsed_s=92.6189`.

| Mutant | Run 1 (unmod `golden-v1`) | Run 2 (unmod detector) | Run 3 (patched `golden-v1`) | Run 4 (patched detector) | Caught | `r2`/`r4` time RSS (B) | Agg. tree RSS (B) | Agg. scratch (B) |
|---|---|---|---|---|---|---|---|---|
| M01 | `accepted` | `rejected:FINGERPRINT` | `accepted` | `accepted` | **true** | 34,275,328 / 34,308,096 | 89,014,272 | 3,597,543 |
| M02 | `accepted` | `rejected:NAMESPACE_BINDING` | `accepted` | `accepted` | **true** | 34,488,320 / 34,586,624 | 86,048,768 | 3,596,238 |
| M03 | `accepted` | `rejected:APPROVAL_ROOT` | `accepted` | `accepted` | **true** | 34,095,104 / 34,701,312 | 92,700,672 | 6,138,257 |
| M04 | `accepted` | `rejected:RESULT_MISMATCH` | `accepted` | `accepted` | **true** | 20,922,368 / 20,856,832 | 80,461,824 | 3,407,868 |

Clean rerun on unmodified tree with new provisional root (`797d8356...8f36`):
- `verify GATE=A`: exit `0`, **235/235** passed, `time_max_rss_bytes=55,017,472`, `peak_tree_rss_bytes=127,647,744`, `peak_scratch_bytes=12,458,027`, `elapsed_s=35.81`, stderr `""`.
- `verify-limits GATE=A`: exit `0`, **12/12** passed, `time_max_rss_bytes=923,762,688`, `peak_tree_rss_bytes=1,085,669,376`, `peak_scratch_bytes=269,038,925`, `elapsed_s=51.16`, stderr `""`.

Scratch cleanup: `build/harness-scratch/` was empty (`total 0`) after verification completed.

## 7. Coverage and deferred items (never reported as run or passed)

`COVERAGE.json` holds **402** entries (`make coverage-check GATE=A` passed with 0 errors):
- Gate A executed: `reference=285` (`H` via `oracle.py`, incl. `V18-14/property-order-whitespace`, `V18-14/attempts-out-of-order`, `V18-GA02/array`, `V18-GA02/object`), `refgen=5` (`G` via `refgen.py`), `stub=22` (`N` via Gate A stubs + `oracle.py` controls), `harness=16` (`X`: `V01-09..12`, `V01-14`×4, `V01-15`×4, `V15/M01..M04`), `record=2` (`O`: `E04-01`, `E04-02`).
- **Deferred (72 entries at Gate A):**
  - `E04-03` (`G`, Gate B): definition only — requires Go mutant `M06`.
  - 63 Rust `R` tests (Gates B/C): exact names and assertions frozen in `COVERAGE.json` (including the deferred production reader-injection test).
  - 4 Go `T` tests (`V01-04`, `V01-05`, `V15/M05`, `V15/M06`, Gate B).
  - 4 `V17` `O` rows (`V17-01..04`, Gates B/C/D).
- **Also deferred to later gates:** all `np-gen` / `np-eval` production runs (all `H`, `G`, `N`, plus `V01-09`/`V01-10` rerun with `np-eval` at Gate C), Go `np-gen` no-overwrite and publication-cleanup semantics (GA08), Go/Rust builds/lints/lockfile/licenses, Rust property seeds (`V14-05`), owner defect exercise (`V17-04`), and the remaining 4 of 11 baseline fingerprints (integrator).
