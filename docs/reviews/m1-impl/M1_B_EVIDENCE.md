# M1-B Evidence for Gate B (XIA-147)

**Status: GATE B APPROVED by the owner, 2026-12-31**, on the evidence at commit `9b60c70`. The approval does not cover merging the pull request or starting M1-C; each needs its own go-ahead.

Every check due at Gate B has now run and passed, apart from the two frozen commands that cannot pass at this gate (section 4). The large cases first ran on 2026-12-31, once enough memory was free. The threshold was not lowered.

First measured on commit `bb96966`; the full run in section 3 is on `147510b`. Commits after `bb96966` change only this record. Both were measured on 2026-12-31.

## 1. Identity

| Item | Value |
|---|---|
| Approval root | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1`, 885 files, verified |
| Gate A freeze | `36a96a3020ea04bcc86c73aed58a4d72847bc4ee`, an ancestor of every production commit |
| Plan 0.2.1 | `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01`, matches |
| 11 baseline fingerprints | 11 of 11 match |
| Files under the approval root changed since the freeze | None |
| Go, Python | 1.27.5 darwin/arm64, 3.14.11 |
| Rust | rustc 1.101.0 (4fe83d837), host `aarch64-apple-darwin`; rustfmt 1.12.0, clippy 0.1.101 |
| rustup | 1.25.1, not updated; global default unchanged (`stable-x86_64-apple-darwin`) |
| `engine/Cargo.lock` | `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3`, 32 registry packages, all from crates.io with checksums |
| Direct crates | sha2 0.11.3, serde 1.0.230, serde_json 1.0.157; proptest 1.12.0 (tests only); exact pins |
| Licenses | Every crate offers MIT, Apache-2.0 or Unlicense. `unicode-ident` also requires Unicode-3.0. |
| `build/np-eval` | `f80ff7a48201e51c74ef0d7e705520bc091ea87703cd625aa9fb9efc1eedf088`; the clean checkout gave the same bytes |

| Commit | Tasks |
|---|---|
| `e8540b9` | B1: crate, Go module, lockfile |
| `43b0c4d` | B2, B3: generator, CLI, publishing |
| `b84c8d8` | B4 to B8: scanner, framing, records, manifest, `np-eval` |
| `580c759` | B1, B10: Make targets, memory profile |
| `2e46b56` | B9: mutants M05 to M17, per-gate report |
| `11044c9` | B7: recipe-style limits in the no-open test |
| `bb96966` | Learning notes; memory rule for large mutant detectors |

## 2. Results

| Check | Exit | Result |
|---|---:|---|
| `make versions`, `lint`, `build`, `verify-approved` | 0 | Pass |
| `make test` | 0 | 15 reference, 64 harness, all Go packages, 48 Rust tests |
| `make coverage-check GATE=B` | 0 | 402 IDs. Definitions only; see 4.2 |
| Small cases due at Gate B | 0 | **141 of 141 pass** |
| Large cases due at Gate B | 0 | **6 of 6 pass** (V16-07, V16-09 to V16-13) |
| Named Go and Rust tests, without mutants | | **34 of 34 pass** |
| `make mutants GATE=B` | 0 | **17 of 17 caught**, then a clean rerun of every due case and named test |
| `make verify GATE=B` | 2 | Expected; see 4.1 |
| `make verify-limits GATE=B` | 2 | Rejected earlier for low memory. Not repeated by itself: it also runs Gate D cases (4.1). `gate_report.py` ran it and judged the six due cases. |
| Clean clone with network blocked by `sandbox-exec` | 0 | `versions`, `verify-approved`, `lint`, `build`, `test-oracle`, `test-go`, `test-rust`. Run at `2e46b56`. |

**Rows due later, checked early.** Rust tests also compare every row of every committed snapshot, including all V03 reasons, with the frozen digest, reason and event ID.

**Property tests.** Fixed seed 20261231, 4,000 cases each. One extra run used 300,000 cases with seed 7. On a scratch copy with a planted number bug, seed 5 gave the same minimal failure (`-`) twice.

**Mutants.** M01 to M04 are caught as at Gate A. For M05 to M17 the unmodified detector passed first, and the wrong value was recorded in `map.json` before the run.

| ID | Correct | Observed wrong value |
|---|---|---|
| M05 | `10000000` in both files | `10000` in both files, exit 0 |
| M06 | IDs in sorted order | IDs in generation order, exit 0 |
| M07 | DATASET_MISMATCH | VALID |
| M08 | DOMAIN_RANGE | IDENTITY_MISMATCH |
| M09 | SCHEMA_VERSION | FIELD_SHAPE |
| M10 | hash without CR | hash with CR |
| M11 | MANIFEST_INVALID | accepted |
| M12 | RESOURCE_LIMIT | MANIFEST_INVALID |
| M13 | RESOURCE_LIMIT | MANIFEST_INVALID |
| M14 | input hash null | full input hash |
| M15 | 0 late reads | 1 |
| M16 | 0 opens | 1 |
| M17 | exit 4 | exit 2 |

M12's detector is a large case. Two early runs started it below 8 GiB, because my runner did not check the memory rule, so they were not counted. I then added the check. The catch above comes from the full run, which met the rule.

**Correction, added during M1-C:** the baseline runs of M13, M14 and M17 may have used the previous mutant's binary. All were run again with a fixed runner and are still caught. See `M1_C_EVIDENCE.md`, section 4.

## 3. The full run

`make mutants GATE=B` on `147510b`, 09:28 to 09:33 CET, **exit 0**. Available memory just before the start was 9,668,722,688 bytes; 8,589,934,592 are needed.

| Part | Result |
|---|---|
| Mutants | 17 of 17 caught, 0 build or run errors |
| Cases due at Gate B | 147 of 147 pass: 141 small, 6 large |
| Named Go and Rust tests | 34 of 34 pass; the other 13 are the mutants M05 to M17 |

The clean rerun lists "mutants" as not run because the same command had just run them.

**Still not run.** The two independent Gate A large-run checks stay **NOT RUN / OWNER RISK ACCEPTED**, as decided at Gate A. Deferred to later gates: 94 small cases (C), 6 large cases (D), the evaluator, aggregation, and output to a closed pipe.

## 4. Harness conflicts, decided by the owner

**Decision, 2026-12-31:** the owner accepted `gate_report.py` as the Gate B check. `run.py` and the approval root stay unchanged. This settles the two conflicts below. Gate B was approved separately, later the same day.

**4.1 `make verify GATE=B` cannot pass.** The frozen `run.py` runs all 235 small cases whatever their gate. 94 belong to Gate C, and two controls need the finished evaluator. Plan 10.1 says that only due cases run. The same applies to `verify-limits` and to the mutant clean rerun.

**4.2 `coverage-check GATE=B` passes without looking for production tests.** It returned "ok" before any existed. Plan 9.1 says that a missing named test must fail.

`run.py` is under the approval root, so I did not change it. `tests/harness/gate_report.py`, outside the root, runs the unmodified harness, sorts results by each case's frozen `gate`, and checks that every named test ran and passed. The two controls (`pair-replaced`, `binding-altered`) are rerun with the oracle, as plan 10.1 says for Gate B. The alternative, a new root with a corrected `run.py`, was not chosen.

## 5. Resources

Limits: 4 GiB memory, 2 GiB scratch. The review line for the parser is 2 GiB.

| Parser scenario | File | Peak memory |
|---|---:|---:|
| Distinct short keys | 128 MiB | 246 MiB |
| Repeated empty keys (most keys possible) | 128 MiB | **337 MiB** |
| Largest legal manifest, 100,000 + 100,000 entries | 105 MiB | 162 MiB |
| Small manifest padded to the limit | 128 MiB | 130 MiB |
| Input with no line feed | 256 MiB | 2 MiB |

| Verification | Peak memory, all processes | Peak scratch |
|---|---:|---:|
| Small cases and all tests | 389 MiB | 404 MiB |
| Mutants, full 17-mutant run | 1.17 GiB | 862 MiB |
| Clean rerun with the large cases | 507 MiB | 862 MiB |

Polling can miss short peaks. No performance claim is made.

## 6. Deviations

1. **PATH.** The installed `cargo` shim is an Intel binary, and linking through it fails. The Makefile puts the pinned toolchain's own folder first. Versions and arguments are unchanged.
2. **Cargo output folder** is `build/cargo`, not `engine/target`, because the resource monitor measures only `build/`.
3. **rustup printed "Signature verification failed"** for the channel manifest. This is a warning in 1.25.1. HTTPS and component hashes still applied, but the signature was **not verified**. Manifest SHA-256: `bf76cff7e729e65890b3f5a690aec1fcf39a663f1c24fdb79b8bde4a25ab40dc`.
4. **Extra files** beyond plan 4.1: `engine/src/snapshot.rs`, `tests/harness/production_mutants.py`, `tests/harness/gate_report.py`.
5. **V18-16** reads committed fixtures. Recipe-built manifests are covered by equivalents written in the test, not by the frozen bytes.

## 7. Independence

I did not open `oracle.py`, `refgen.py`, `recipes.py` or `tests/reference/test_*.py`. I ran them only through the harness and Make targets. I read `INTERFACE.md`, `HAND_CALCULATIONS.md`, the fixtures and expected results, `mutants.py`, the M1-A notes and records, and parts of `run.py` (monitor, guard, `verify` and case execution). `run.py` holds no evaluator logic, but this goes beyond `INTERFACE.md` alone. No approved file was changed. As at Gate A, this is separation by procedure, not by technical isolation.

## 8. Effort

| | M1-B | M1-C | M1-D | Total with M1-A |
|---|---|---|---|---|
| Plan, owner learning days | 2 to 2.5 | 1 to 1.5 | 1 to 1.5 | 5.5 to 7.5 |
| Now | 2 to 2.5 | 1 to 1.5 | 1 to 1.5 | **6 to 7.5** |

No owner hands-on hours are recorded yet, so this is still judgment. The Rust part is about 2,300 lines, and reading it is most of the M1-B time. Please log your hours for the notes and the exercise; they are the first real data for this estimate.

## 9. Recommendation and decision

**Decision, 2026-12-31: approved by the owner.** The recommendation before the decision was:

Gate B is ready for the owner's decision. Everything due has run and passed, and the section 4 conflicts are settled. Please read section 6 first, above all item 3: the toolchain manifest's signature was not verified. M1-C has not been started.
