# M1-D Audit Resolution

**Status: fixes made and verified by the production author; not yet re-audited. Gate D is open.** Date: 2026-12-31.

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
| **D-09** P2 | Partly. The code makes the check that plan 7.5 step 4 asks for. | No change in behavior. The limit is described in `publish.go` and in section 3. | None |
| **D-10** P2 | Confirmed; earlier evidence disclosed it, without an owner decision | Property failures are saved in `engine/tests/*.regressions` and tried first | By hand, below |
| **D-11** P2 | Confirmed (plan 7.6). No output was affected. | Bytes are hashed when a record uses them, not when they are read | `nothing_after_the_record_cap_is_hashed` |
| **D-12** P3 | Not confirmed. The commit map is in `M1_GATE_A_INTEGRATION_EVIDENCE.md`. | A pointer was added to `INDEPENDENCE.md` | None |

- **Failing first:** the tests for D-01, D-08 and D-11 failed on the old code. The D-06 and D-07 tests passed on it, so those two were gaps in the tests, not wrong behavior.
- **D-01 and the oracle:** run as a black box on five hand-made rows, `np-eval` now gives the same status and reasons as the frozen oracle. Before the fix they differed on every row with an array root and a duplicate key, except where a later syntax error decides.
- **D-07:** the manifest bytes were seen by running the harness with a program that copies its input. `recipes.py` was not opened.
- **D-10:** in a scratch copy, mutant M25 produced a saved failure. It was replayed first under another seed, and passed after the mutant was removed.
- **M14** was updated for the D-11 change. It still gives exactly its recorded wrong value.

## 2. Verification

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

## 3. Open points

- **Re-audit.** The production author made and checked these fixes. The gate tools have the same author, so their changes need independent eyes too.
- **D-09 remains as a known limit.** If publishing the manifest fails, and another process replaces the input file between the check and the removal, that file is removed. The system has no call that does both steps at once.
- **No frozen case covers D-01.** The new tests are outside the approval root. Adding a frozen case would need a new root and owner approval.
- `np-eval` alone was not profiled again; the figures in `M1_D_EVIDENCE.md` section 4 are for the old code.
- The two independent Gate A large-run checks stay **NOT RUN / OWNER RISK ACCEPTED**.
- The owner exercise, the review of the learning notes and the acceptance of M1 are still to come.
