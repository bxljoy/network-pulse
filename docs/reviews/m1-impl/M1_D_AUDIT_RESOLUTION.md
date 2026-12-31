# M1-D Audit Resolution

**Status: AUDIT CLOSED by the owner, 2026-12-31.** The re-audit closed every product finding except D-09, which the owner accepted. Its five findings, about the gate tools and one mutant, were fixed and checked by Codex again. Of the four findings from that check, two are fixed and two are accepted by the owner. Gate D is approved; see `M1_D_EVIDENCE.md` section 7. Date: 2026-12-31.

**Audit:** Codex, `M1_D_AUDIT_Codex.md`, SHA-256 `086e0f89d9da328f1a11686200aaeeb4f84385cafbac2e85cb9b40311dbd72b0`, on production commit `7ec3e0e`. Verdict: CHANGES REQUIRED, with 1 P0, 7 P1, 3 P2 and 1 P3. The report is not in this repository yet.

**Fixes:** `f961f66` (product and Rust or Go tests) and `1c01b39` (gate and mutant tools). The owner asked for them on 2026-12-31, after Claude Code had checked each finding against the Spec, Errata and plan. No specification, frozen fixture, expected result or other approved file changed, and the approval root is the same.

## 1. Findings

| ID | Checked | What was done | Test |
|---|---|---|---|
| **D-01** P0 | Confirmed. Spec section 2 puts a non-object root (`INVALID_JSON`) before `DUPLICATE_KEY`. | `record.rs` checks the root type before it reports a duplicate key | `root_type_comes_before_duplicate_keys`, `wrong_planned_reason_is_not_certified` |
| **D-02** P1 | Confirmed. No recorded result was affected: no two tests share a name. | A name counts only if it ran once, passed, and is in the right language. A resource breach is always an error. A mutant report must be for the same gate. | `test_gate_tools.py` |
| **D-03** P1 | Partly. An empty map passed, and the rerun left out the Python self-tests. The skip option was never used by `make mutants`. | Required mutants come from the approved `COVERAGE.json`. The rerun includes the self-tests. The skip option is gone. | `test_gate_tools.py` |
| **D-04** P1 | Confirmed | `make profile` stops with an error, and shows the output, when a reader or the monitor fails | `test_gate_tools.py` |
| **D-05** P1 | Confirmed; one large mutant, M12 | 5 GiB free disk is required for large cases, and scratch is checked before each source copy | `test_gate_tools.py` |
| **D-06** P1 | Confirmed | `chunk_sizes` covers all 13 V04 cases | `chunk_sizes` |
| **D-07** P1 | Confirmed | The test rebuilds the exact manifests of the six rejected recipe cases, and checks them against the frozen hashes | `manifest_rejection_never_opens_input` |
| **D-08** P1 | Confirmed. Plan 7.5: exit 0 means both files are published. | `np-gen` follows a symlink before it applies `..`. A path that ends in a slash is refused; before, the slash was dropped. | `TestParentOfSymlink`, `TestPathWithoutFileName` |
| **D-09** P2 | Partly. The code makes the check that plan 7.5 step 4 asks for. | No change in behavior. **Accepted by the owner as a known limit, 2026-12-31.** See section 5. | None |
| **D-10** P2 | Confirmed; earlier evidence disclosed it, without an owner decision | Property failures are saved in `engine/tests/*.regressions` and tried first | By hand, below |
| **D-11** P2 | Confirmed (plan 7.6). No output was affected. | Bytes are hashed when a record uses them, not when they are read | `nothing_after_the_record_cap_is_hashed` |
| **D-12** P3 | Not confirmed. The commit map is in `M1_GATE_A_INTEGRATION_EVIDENCE.md`. | A pointer was added to `INDEPENDENCE.md` | None |

- **Failing first:** the tests for D-01, D-08 and D-11 failed on the old code. The D-06 and D-07 tests passed on it, so those two were gaps in the tests, not wrong behavior.
- **D-01 and the oracle:** run as a black box on five hand-made rows, `np-eval` now gives the same status and reasons as the frozen oracle. Before the fix they differed on every row with an array root and a duplicate key, except where a later syntax error decides.
- **D-07:** the manifest bytes were seen by running the harness with a program that copies its input. `recipes.py` was not opened.
- **D-10:** in a scratch copy, mutant M25 produced a saved failure. It was replayed first under another seed, and passed after the mutant was removed.
- **M14** was updated for the D-11 change. It still gives exactly its recorded wrong value.

## 2. Verification of the first fixes

A clean clone of `1c01b394ae6701e4e6289608a6cd2f7ac71e1027`, network denied, under the same rules as `M1_D_EVIDENCE.md` section 1. The clone had no changed files afterwards.

| Command | Exit | Time | Result |
|---|---:|---:|---|
| `make versions` | 0 | under 1 s | All pins match |
| `make verify-approved` | 0 | under 1 s | 885 files |
| `make lint` | 0 | 6 s | No findings |
| `make build` | 0 | 4 s | Both programs arm64 |
| `make test` | 0 | 38 s | 15 reference, 76 harness, all Go packages, 58 Rust tests |
| `make coverage-check GATE=D` | 0 | 1 s | Definitions only |
| `make verify GATE=D` | 0 | 128 s | 235 of 235 small cases |
| `make verify-limits GATE=D` | 0 | 40 s | 12 of 12 large cases |
| `make mutants GATE=D` | 0 | 447 s | 31 of 31 caught, inventory complete; clean rerun 247 of 247 cases and 40 of 40 named tests |
| `make profile` | 0 | 14 s | Highest: 337 MiB, repeated keys |

- **Peaks:** 1.14 GiB for all processes together and 889 MiB of scratch, both during the mutants. Limits: 4 GiB and 2 GiB.
- **Hashes:** `np-eval` `4a9818781eef94e57d42ba95547b30bca30f714f1a56936fd26933906602230e`; `np-gen` `484f603869b7de9c92dffad40e5766a9a4453f5f1c7fa5a28bed8dede1ac4da1`. `Cargo.lock` is unchanged. The binaries may contain build paths, so another checkout can give other hashes.

## 3. Re-audit

**Report:** Codex, `M1_D_REAUDIT_Codex.md`, SHA-256 `6dbb3f2cf9566fc1f3f1da25bec0af1910077c73c394cf490c0baf8a10b97cd1`, on `176f767`. Verdict: CHANGES REQUIRED, with 4 P1 and 1 P2. The report is not in this repository yet.

It closed D-01, D-04 to D-08 and D-10 to D-12. D-02 and D-03 were partly closed, and D-09 stayed open. The reviewer's own full run passed with the same counts, and no finding shows a wrong result in it. The owner asked for the fixes below on 2026-12-31, after Claude Code had checked each finding. They are in `c381bf1`.

| ID | Checked | What was done |
|---|---|---|
| **R-01** P1 | Confirmed: an empty case list gave no error | The gate report requires every frozen case exactly once, and an exit code that agrees with the results. The clean rerun after the mutants needs a failure count of 0 and `ok: true`. |
| **R-02** P1 | Confirmed, but narrow: the wrong value was already required, but not the reason for the rejection | A case catches a mutant only by a wrong result or the recorded exit code. A Rust test must fail in one `assert_eq!` on the value it printed. A timeout or a resource limit is an error. |
| **R-03** P1 | Half. `PROPTEST_CASES=0` did pass. An empty Python test run already failed, because Python 3.14 exits 5. | The gate report ignores `PROPTEST_*` variables, and the tests refuse zero cases. The number of Python tests is now checked too. |
| **R-04** P1 | Partly: the plan does not ask for outcome checks, but without them a run could measure nothing | `make profile` checks memory and disk first, then each expected outcome and a non-zero peak |
| **R-05** P2 | Confirmed; older than the first fixes | M14 changes only the result at the record cap. At the 256 MiB cap the hash stays null, checked by hand. V16-04 still sees exactly the recorded wrong value. |
| **D-02**, rest | Confirmed: a mutant with another ID could be credited | `gate_report.py` no longer reads mutant reports. Only `mutants.py` judges mutants. |

`test_gate_tools.py` covers R-01 to R-04, apart from the zero-case check in Rust, which was run by hand. Ten of its 20 tests fail on the old code.

**New full run:** a clean clone of `c381bf11882498816784dcf359ee8f1982452f8d`, same rules, network denied. The clone had no changed files afterwards.

| Command | Exit | Time | Result |
|---|---:|---:|---|
| `make versions` | 0 | under 1 s | All pins match |
| `make verify-approved` | 0 | under 1 s | 885 files |
| `make lint` | 0 | 6 s | No findings |
| `make build` | 0 | 4 s | Both programs built |
| `make test` | 0 | 37 s | 15 reference, 84 harness, all Go packages, 58 Rust tests |
| `make coverage-check GATE=D` | 0 | under 1 s | Definitions only |
| `make verify GATE=D` | 0 | 118 s | 235 of 235 small cases |
| `make verify-limits GATE=D` | 0 | 37 s | 12 of 12 large cases |
| `make mutants GATE=D` | 0 | 411 s | 31 of 31 caught, inventory complete; clean rerun 247 of 247 cases and 40 of 40 named tests |
| `make profile` | 0 | 14 s | All five outcomes as expected; highest 337 MiB, repeated keys |

- **Peaks:** 1.11 GiB for all processes together and 889 MiB of scratch. Limits: 4 GiB and 2 GiB.
- **Hashes:** `np-eval` is the same as in section 2; its source did not change. `np-gen` is `de142894183f7610d62a316877944d26a190df3042f723e90a9f928e3ba63b68`. Its source did not change either; the clone is in another folder.

## 4. Codex check of those fixes

**Report:** Codex, `M1_D_FIXCHECK_Codex.md`, SHA-256 `a26aaa8e0e91231f41737c02bb1ab2e723c9257ee53b991c3cb193d5d58463e1`, on `dd62878`. Verdict: CHANGES REQUIRED, with 3 P1 and 1 P2. The report is not in this repository yet.

It closed R-03 and D-02, and called R-01, R-02, R-04, R-05 and D-03 partly closed because of the findings below. Its own full run passed with the same counts. Claude Code checked the findings: all four behaviors are real, but none showed a wrong result in a real run, and none is in the product. On 2026-12-31 the owner asked for F-01 and the limit check of F-03 to be fixed, accepted F-02 and F-04, and chose no further Codex check. The fixes are in `db19aa6`.

| ID | Finding | Decision |
|---|---|---|
| **F-01** P1 | The tools accepted a made-up report with the wrong gate, or a clean rerun without the large cases | **Fixed.** The gate and tier must match. The clean rerun must be for the same gate, with only the mutants left out. Totals are not compared: the tool counts the cases itself. |
| **F-02** P1 | A Rust test that fails in another assertion could count as a catch if the left values match. A value that contains `=` could be refused. | **Accepted by the owner as a known limit.** In all seven Rust detectors the intended assertion comes right after the printed value. A new detector must keep to that. |
| **F-03** P1 | `make profile` passed with a measured peak over 4 GiB, or with a malformed line | **Fixed.** Both now fail. Exactly 4 GiB passes. |
| **F-04** P2 | If an input breaks both caps, M14 prints the hash of the first 256 MiB | **Accepted by the owner as a known limit.** The product gives null, as Errata E01 asks. No frozen case has such an input. |

The new checks in `test_gate_tools.py` fail on the old code.

**Full run after these fixes:** a clean clone of `db19aa623e412c6608a14548dddc389c32d8a35d`, same rules, network denied. All ten commands of section 3 exited 0, and the clone had no changed files afterwards: 885 approved files; 15 reference, 84 harness and 58 Rust tests, and all Go packages; 235 of 235 small and 12 of 12 large cases; 31 of 31 mutants, inventory complete; clean rerun 247 of 247 cases and 40 of 40 named tests; all five profile outcomes, highest 337 MiB. Peaks: 1.11 GiB for all processes together and 889 MiB of scratch. `np-eval` is the same as in section 2.

## 5. Known limits and deferred items

- **The fixes in section 4** were checked only by their author, by the owner's choice.
- **D-09, accepted by the owner as a known limit, 2026-12-31.** If publishing the manifest fails, and another process replaces the input file between the check and the removal, that file is removed. Moving the file aside before checking it would avoid the deletion. It would also move another process's file for a moment and add more ways to fail, which is not worth it in a local tool with one user.
- **No frozen case covers D-01.** The new tests are outside the approval root. Adding a frozen case would need a new root and owner approval.
- `np-eval` alone was not profiled again; the figures in `M1_D_EVIDENCE.md` section 4 are for the old code.
- The two independent Gate A large-run checks stay **NOT RUN / OWNER RISK ACCEPTED**.
- The owner deferred the exercise on 2026-12-31 (`M1_D_EVIDENCE.md` section 7). The review of the learning notes is deferred too. M1 is accepted.
