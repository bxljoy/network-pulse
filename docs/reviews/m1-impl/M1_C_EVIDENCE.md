# M1-C Evidence for Gate C

**Status: GATE C APPROVED by the owner, 2026-12-31**, on the evidence at commit `cc31930`. The approval does not cover merging the pull request or starting M1-D; each needs its own go-ahead.

Every check due at Gate C ran and passed on commit `a082dbe`, 2026-12-31. Later commits on the branch change only documents.

M1-C has no Linear issue of its own. The authorization is recorded on XIA-147.

## 1. Identity

| Item | Value |
|---|---|
| Approval root | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1`, 885 files, verified |
| Approved files changed since the Gate A freeze `36a96a3` | None |
| Base | `c99115c`, `main` after the Dependabot and CodeRabbit configuration merges |
| Toolchain | Go 1.27.5, Python 3.14.11, Rust 1.101.0 `aarch64-apple-darwin` |
| Dependencies | Unchanged. `engine/Cargo.lock` is still `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3`. Nothing was installed. |
| `build/np-eval` | `c0dd2d3305231447ff9eef0e9ded3b6a45c7bae1bdcecc9e524bd97ff4d7f6d4` |

| Commit | Tasks |
|---|---|
| `98557c1` | C1 to C6: `reconcile.rs`, `aggregate.rs`, `evaluation.rs`, full `result.rs`, tests |
| `dbe48ca` | C7: mutants M18 to M31; stale-build fix (section 4) |
| `a082dbe` | Per-gate report: no oracle fallback from Gate C on; `make gate-c` |

## 2. Results

| Command | Exit | Result |
|---|---:|---|
| `make mutants GATE=C` | 0 | **31 of 31 caught**, then the clean rerun below |
| Clean rerun (`gate_report.py`) | 0 | **241 of 241 due cases** (235 small, 6 large); **40 of 40 named tests** apart from mutants |
| `make verify GATE=C` | 0 | 235 of 235 small cases. The frozen command now passes by itself. |
| `make verify-limits GATE=C` | 0 | 12 of 12 large cases, including the 6 that are not due until Gate D |
| `make test` | 0 | 15 reference, 64 harness, all Go packages, 55 Rust tests |
| `make versions`, `lint`, `build`, `verify-approved` | 0 | Pass |
| `make coverage-check GATE=C` | 0 | 402 IDs. Definitions only, as at Gate B. |

- Controls V01-09 and V01-10 now pass with `np-eval`, not the oracle.
- 8,826,830,848 bytes of memory were available at the start; 8,589,934,592 are needed.
- **Properties:** fixed seed 20261231, 1,000 cases. One extra run used 30,000 cases with seed 7. Metrics are compared with a separate model in the test, not only between runs.

## 3. Mutants

Each wrong value was worked out from the frozen fixture and written to `map.json` before the first valid run. No recorded value was changed afterwards.

| ID | Detector | Correct | Observed wrong value |
|---|---|---|---|
| M18 | V06-04 | conflicted, 3 CONFLICT | incomplete; DUPLICATE, DUPLICATE, VALID |
| M19 | V06-05 | conflicted, 3 CONFLICT | incomplete; VALID, DUPLICATE, DUPLICATE |
| M20 | V06-01 | VALID, DUPLICATE | DUPLICATE, VALID |
| M21 | V07-07 | one missing ID, one unexpected ID | both lists empty, still incomplete |
| M22 | V07-02 | incomplete | complete, exit 0 |
| M23 | V08-01, V07-01 | 1 invalid | 0 invalid, row absent |
| M24 | V09-02 | counts 1, 1 | 0, 2 |
| M25 | V09-01 | counts 0, 1 | 1, 0 |
| M26 | V10-03, V14-03 | 1/100 | 90/1800, 27000/1080000 |
| M27 | V11-10 | p95 1, 20 samples | p95 100, 2 samples |
| M28 | V11-09, V14-03 | 1 and 5 samples | 2 and 6 |
| M29 | V11-04 | p95 19, p99 20 | p95 20, p99 20 |
| M30 | V12-03 | 36028797018963969 | 36028797018963967 |
| M31 | V12-01 | 18446744073709551614 | -2 |

M24 as written would place one interval past the last window. The patch keeps it in the last bucket, so that the mutant gives a wrong count and not an error.

## 4. Correction to the Gate B record

`cargo clean -p` cleans only the dev build unless a profile is named. My mutant runner relied on it, so a mutated **release** binary could be reused as the next mutant's unmodified baseline.

- **Affected at Gate B:** the baseline runs of M13, M14 and M17, the release-built Rust mutants that follow another one. The baselines gave the correct value, but perhaps from the wrong binary.
- **Not affected:** the mutated runs, which were rebuilt from patched source, and all results without mutants.
- **Now:** both profiles are cleaned. All of M01 to M31 were run again and caught, with correct baselines.

It showed up here because M19's baseline produced M18's wrong value.

## 5. Resources

Limits: 4 GiB memory, 2 GiB scratch.

| Part | Peak memory | Peak scratch |
|---|---:|---:|
| Mutants, all processes | 1.03 GiB | 947 MiB |
| Clean rerun, all processes | 509 MiB | 947 MiB |
| Largest single case, V16-03 (100,000 attempts) | 473 MiB | |

The case figure is the highest value the harness reported, which may be its own memory and not that of `np-eval`. The full `np-eval` profile is due at Gate D. Polling can miss short peaks. No performance claim is made.

## 6. Not run, and deviations

- The two independent Gate A large-run checks stay **NOT RUN / OWNER RISK ACCEPTED**.
- Due at Gate D and not claimed here: the clean offline checkout, the full profile, the independent audit and the owner exercise. The six Gate D cases passed early, but must run again there.
- **Segments:** evaluation starts only after end of file, so there is no separate processing segment. V06-08 and V14-02 vary where reads end.
- **Extra file** beyond plan 4.1: `engine/src/evaluation.rs`.
- **Property failures** are replayed by seed; no regression files are written. This is unchanged from M1-B.
- `mutants.py`, `production_mutants.py` and `gate_report.py` changed. All are outside the approval root.

## 7. Independence

I did not open `oracle.py`, `refgen.py`, `recipes.py` or `tests/reference/test_*.py`. I read the Spec, Errata, plan, frozen fixtures, expected results and `COVERAGE.json`. The model in `tests/properties.rs` was written from the Spec. Production and that model have the same author, so the frozen cases remain the independent evidence.

## 8. Effort

No owner hands-on hours are recorded, so the estimate stays at 6 to 7.5 learning days in total. M1-C adds about 700 lines of Rust to read in four files.

## 9. Recommendation and decision

**Decision, 2026-12-31: approved by the owner.** The recommendation before the decision was:

Everything due at Gate C has run and passed. Please read section 4 first, because it corrects a record you have already approved. Then Gate C is ready for your decision. M1-D has not been started.
