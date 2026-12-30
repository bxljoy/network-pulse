# M1 Evidence Record — Gate A Provisional Candidate (`M1_EVIDENCE.md`)

**Status:** **PROVISIONAL (NOT APPROVED).** Gate A requires independent Codex audit and explicit owner approval.
**Milestone / Stage:** M1-A only (no `simulator/`, `engine/`, Go, or Rust code exists; M1-B has not started).
**Provisional Approval Root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
`6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` (868 pinned entries; not stored as a trust source — repeated here for convenience only).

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
| `tests/approved/FINGERPRINTS.sha256` | `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` | — |
| `tests/approved/RECIPE_FINGERPRINTS.json` | `aed4c861782cb53c8eedceae5a6437b1c62471e9680fdb9345abfc961954f43f` | — |
| `tests/approved/namespace_bindings.json` | `db1425d79347358b50e126a4ec8ac9f5b71dac4f912a93c1c7062a45c079afb7` | — |
| `tests/approved/COVERAGE.json` | `548419660e4791252e34351fc57a68f8fe203d248e424fd61300e75fd212e3e1` | — |

## 3. Tool versions, host, and deferred build metadata

- **Python:** `Python 3.14.11` at `/opt/homebrew/bin/python3.14` (matches pin).
- **Go:** `go version go1.27.5 darwin/arm64` (matches pin; version check only, no Go code written).
- **OpenSSL:** `OpenSSL 4.1.1 1 Dec 2026`.
- **`bc`:** `bc 7.0.3`.
- **Rust toolchain, lockfile hash, Cargo features, licenses:** **deferred** (M1-B+).
- **Host:** macOS arm64, 24 GiB RAM (`25769803776` bytes), 303 GiB free disk at entry.
- **Note:** `.gitignore` is intentionally absent here (integrator appends `/build/` when importing A1 per Brief §B5); `/build/` is excluded locally via `.git/info/exclude`.

## 4. Commit order (local clean-room repository, §6.1)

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
| A8b | *HEAD commit* | `docs/learning/m1a-notes.md`, `INDEPENDENCE.md`, `M1_EVIDENCE.md`, `GATE_A.md` (local freeze candidate; final SHA reported in owner handoff message; commit IDs will change upon integration) |

Production commits: **none** (M1-B not started).

## 5. Independence record and A6b resolution

See `docs/reviews/m1-impl/INDEPENDENCE.md` (including the §5.3 honest limit: same Mac, same user account — procedural separation, not technical isolation).

- <a id="e04-01"></a>**E04-01 (`record`):** `golden-gen-v2.jsonl` (`2278` B, `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8`) and `golden-gen-v2.manifest.json` (`5347` B, `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc`) derived by hand with OpenSSL + `bc` in A2 (`68a9eda`), then reproduced byte-for-byte by `refgen.py` in A3/A4 (`fa0f1de`). `golden-gen-v2.expected.json` was written from the A2 hand derivation and subsequently matched by `oracle.py` in A5/A6b (`0957865`).
- <a id="e04-02"></a>**E04-02 (`record`):** `golden-gen-v2` contains both null (`idx 0, 1`) and non-null (`idx 2, 3, 4, 5`) latency samples; two populated buckets (`[12:00:00, 12:00:20)` with 4 obs, `[12:00:20, 12:00:40)` with 2 obs); and sorted `event_id` order (`5, 1, 4, 3, 0, 2` by original delivery index) differs from delivery order (`0, 1, 2, 3, 4, 5`).
- **A6b disagreement resolved (§5.5):** Initial `oracle.py` run against 200 committed cases passed 194 and failed 6 (`golden-gen-v1`, `golden-gen-v2`, wrappers `golden-v1`/`golden-v2`, `pair-replaced`, `binding-altered`). Cause: `oracle.py`'s normal-profile grid validator applied no-leading-zero `UINT_STR_RE` to the zero-padded `node-0001` suffix. Spec §1 mandates minimum width 4 zero-padding (`node-0001`, `node-10000`). Fixed `oracle.py` to accept ASCII digits with `len <= 6` and exact `f"node-{idx:04d}"` match. Rerun: **200/200 passed**.

## 6. Gate A command results (provisional root `6d996ed2...e127`)

| Command | Exit | Result | Output SHA-256 | Notes |
|---|---:|---|---|---|
| `make versions` | 0 | PASS | — | `Python 3.14.11`, `go version go1.27.5 darwin/arm64` |
| `make test-oracle` | *not completed* | **canceled** | — | Returned `Tool execution was canceled` 3× when invoked directly via `run_command`; underlying two commands run directly below |
| `python3.14 -I -B -m unittest discover -s tests/reference` | 0 | PASS | — | 12/12 tests, 1.443 s |
| `python3.14 -I -B -m unittest discover -s tests/harness` | 0 | PASS | — | 13/13 tests, 4.213 s (includes coverage-removal, `V01-14`, `V01-15` via `make`, `test_recipes`) |
| `make verify-approved` | 0 | PASS | — | `shasum -c` OK + `preflight:ok files=868` |
| `make coverage-check GATE=A` | 0 | PASS | — | 398 IDs (`reference=281`, `refgen=5`, `stub=22`, `harness=16`, `record=2`, `deferred=72`) |
| `make verify GATE=A` | 0 | PASS | `60429cf5b0b29cb24d4e8b986048e2720c3b7dee67a2da524b6548462196d475` | 231/231 passed (201 `evaluator_result`, 5 `generator_output`, 21 `cli_non_result`, 4 `harness_rejection`); stderr 0 B |
| `make verify-limits GATE=A` | 0 | PASS | `65d2341aac5a441b58948cb6d7cee9779f7b88706fb1bb71f6a4832e591a8222` | 12/12 passed sequentially; stderr 0 B |
| `make mutants GATE=A` | 0 | PASS | `8fa3338e15e1358203300c40692e86f8bcffcf2d4148fbe95d6828b89698d412` | 4/4 caught + clean rerun (`verify` 231/231, `verify-limits` 12/12); stderr 0 B |

### 6.1 Negative harness controls and rejection stages (`verify GATE=A`)

| Control | Matrix ID | Outcome | Test passed | Evaluator alone |
|---|---|---|---|---|
| `pair-replaced` | V01-09 | `rejected:FINGERPRINT` | true | `accepted` (`OK0`) |
| `binding-altered` | V01-10 | `rejected:NAMESPACE_BINDING` | true | `accepted` (`OK0`) |
| `expected-altered` | V01-11 | `rejected:FINGERPRINT` | true | n/a |
| `approval-altered` | V01-12 | `rejected:APPROVAL_ROOT` | true | n/a |
| `entry-missing-root` (4 targets) | V01-14 | `rejected:SETUP` (via `test_harness.py`) | true | n/a |
| `entry-unlisted-file` (4 targets) | V01-15 | `rejected:FINGERPRINT` (via `test_harness.py`) | true | n/a |

Failed-stdout controls (Gate A stubs + `oracle.py` `OK0` controls):
- `v16-26-stdout-closed-pipe`: `accepted` (exit 4, closed pipe, no leaked markers); `OK0` control `accepted` (`time_rss=22,708,224` B, `0.04 s`).
- `v16-27-stdout-closes-midway`: `accepted` (`midway_bytes_read=1024`, exit 4, no leaked markers); `OK0` control `accepted` (`time_rss=119,603,200` B, `tree_rss=251,527,168` B, `scratch=64,804,556` B, `0.64 s`).

### 6.2 Large-recipe measurements (`verify-limits GATE=A`, limits: 4 GiB RSS / 2 GiB scratch)

| Recipe | Outcome | `/usr/bin/time -l` peak RSS (B) | `libproc` peak tree RSS (B) | Peak scratch (B) | Elapsed (s) |
|---|---|---:|---:|---:|---:|
| `v16-03-100k-valid` | `accepted` (`OK0`) | 923,713,536 | 1,053,458,432 | 212,231,547 | 10.70 |
| `v16-05-final-lf-result` | `accepted` (`OK0`) | 265,453,568 | 395,296,768 | 92,369,678 | 1.76 |
| `v16-06-input-256mib` | `accepted` (`OK0`) | 23,396,352 | 153,223,168 | 268,439,343 | 0.30 |
| `v16-07-input-256mib-plus-1` | `accepted` (`RE4/RESOURCE_LIMIT`) | 23,134,208 | 153,976,832 | 268,437,175 | 0.27 |
| `v16-08-manifest-128mib` | `accepted` (`OK0`) | 293,502,976 | 425,394,176 | 134,220,314 | 0.34 |
| `v16-09-manifest-128mib-plus-1` | `accepted` (`RE4/RESOURCE_LIMIT`) | 158,908,416 | 285,474,816 | 134,218,925 | 0.11 |
| `v16-10-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 192,659,456 | 322,060,288 | 19,390,708 | 0.99 |
| `v16-11-logical-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 569,704,448 | 701,546,496 | 55,591,155 | 4.22 |
| `v16-12-escaped-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 192,741,376 | 322,142,208 | 19,390,713 | 1.05 |
| `v16-13-logical-num-attempts-100001` | `accepted` (`RE4/RESOURCE_LIMIT`) | 192,577,536 | 321,978,368 | 19,390,707 | 1.00 |
| `v16-14-windows-100000` | `accepted` (`OK0`) | 119,701,504 | 251,609,088 | 64,802,321 | 0.57 |
| `v16-27-stdout-closes-midway` (stub) | `accepted` (exit 4) | 13,139,968 | 131,989,504 | 32,403,448 | 0.03 |

Note: `libproc` tree RSS sums the harness Python process plus all live descendants, which is why it exceeds `/usr/bin/time -l`'s single-process peak RSS. Polling (~20 ms) can miss transient spikes, and shared pages may be counted twice (§10.2).

### 6.3 Small-suite summary (`verify GATE=A`)

- Max `/usr/bin/time -l` peak RSS: `55,132,160` B (`v16-05-extra-lf`).
- Max `libproc` peak tree RSS: `93,454,336` B (`v16-04-100001-records`).
- Max logical scratch: `11,858,483` B (`v01-07-gen-node-10000`).

### 6.4 Harness mutants (`mutants GATE=A`) and clean rerun

| Mutant | Run 1 (unmod `golden-v1`) | Run 2 (unmod detector) | Run 3 (patched `golden-v1`) | Run 4 (patched detector) | Caught | `r2`/`r4` time RSS (B) |
|---|---|---|---|---|---|---|
| M01 | `accepted` | `rejected:FINGERPRINT` | `accepted` | `accepted` | **true** | 32,063,488 / 31,834,112 |
| M02 | `accepted` | `rejected:NAMESPACE_BINDING` | `accepted` | `accepted` | **true** | 31,883,264 / 32,194,560 |
| M03 | `accepted` | `rejected:APPROVAL_ROOT` | `accepted` | `accepted` | **true** | 31,703,040 / 32,129,024 |
| M04 | `accepted` | `rejected:RESULT_MISMATCH` | `accepted` | `accepted` | **true** | 20,824,064 / 20,529,152 |

Clean rerun on unmodified tree with original provisional root:
- `verify GATE=A`: exit `0`, `231/231` passed, `time_max_rss_bytes=55,246,848`, `peak_tree_rss_bytes=128,843,776`, `peak_scratch_bytes=12,103,090`, `elapsed_s=17.78`.
- `verify-limits GATE=A`: exit `0`, `12/12` passed, `time_max_rss_bytes=923,828,224`, `peak_tree_rss_bytes=1,088,094,208`, `peak_scratch_bytes=268,683,950`, `elapsed_s=47.24`.

## 7. Coverage and deferred items (never reported as run or passed)

`COVERAGE.json` holds **398** entries (`make coverage-check GATE=A` passed with 0 missing IDs):
- Gate A executed: `reference=281` (`H` via `oracle.py`), `refgen=5` (`G` via `refgen.py`), `stub=22` (`N` via Gate A stubs + `oracle.py` controls), `harness=16` (`X`: `V01-09..12`, `V01-14`×4, `V01-15`×4, `V15/M01..M04`), `record=2` (`O`: `E04-01`, `E04-02`).
- **Deferred (72 entries at Gate A):**
  - `E04-03` (`G`, Gate B): definition only — requires Go mutant `M06`.
  - 63 Rust `R` tests (Gates B/C): exact names and assertions frozen in `COVERAGE.json`.
  - 4 Go `T` tests (`V01-04`, `V01-05`, `V15/M05`, `V15/M06`, Gate B).
  - 4 `V17` `O` rows (`V17-01..04`, Gates B/C/D).
- **Also deferred to later gates:** all `np-gen` / `np-eval` production runs (all `H`, `G`, `N`, plus `V01-09`/`V01-10` rerun with `np-eval` at Gate C), Go/Rust builds/lints/lockfile/licenses, Rust property seeds (`V14-05`), owner defect exercise (`V17-04`), and the remaining 4 of 11 baseline fingerprints (integrator).
- **Not run directly:** `make test-oracle` (canceled 3× by tool environment; underlying two `unittest discover` commands both passed).
