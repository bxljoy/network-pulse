# M1-D Independent Audit Brief (plan task M1-D.3)

**Status: APPROVED by the owner, 2026-12-31. The audit has not started; the owner launches it.**
**For:** Codex, in a new session. **Date:** 2026-12-31

**Who wrote this.** Claude Code, the author of the production code under audit, drafted this brief. It sets the minimum: the auditor may examine anything in the audited commit, and follows the approved documents where this brief differs from them.

**Why Codex.** The owner's D1 role amendment of 2026-12-30, recorded on XIA-146, names Codex as Gate A auditor and M1-D code reviewer. Antigravity wrote the oracle, fixtures and harness, so it would be auditing its own work. Plan sections 5.1 and 11 still name Antigravity, and so does `M1_D_EVIDENCE.md` section 7 in the checkout below. The amendment supersedes them.

## 1. Task

Decide, from your own reading and your own runs, whether the M1 code and evidence meet the approved documents. Report defects; do not fix them. The owner alone decides Gate D.

| Item | Value |
|---|---|
| Code to audit | `7ec3e0e9fd0efce4bac3a5980c3169cc58589d94` |
| Checkout | `938aa1b3771a7e33cdb8469f55ef88dda5180c3e`, which only adds `M1_D_EVIDENCE.md` |
| Gate A freeze | `36a96a3` |
| Approval root | Supplied by the owner in the launch message, not taken from the repository |

## 2. Rules

- Start a new session. Do not resume or import an earlier review session.
- Treat `/Users/bxl/workspace/network-pulse` as read-only. Work in a separate clone (section 4).
- Do not commit, push, change Linear or GitHub, install anything, or use the network.
- Do not change approved files, expected results, thresholds or acceptance criteria. If a check cannot run, report it as NOT RUN with the reason.
- You may read everything in the clone, including `oracle.py`, `refgen.py`, `recipes.py` and `tests/reference/`. **Do not quote or describe their implementation in the report**, because the production author is barred from reading them and will read the report. Name the file and line only.
- Scratch probes and mutations are allowed in a second, disposable clone. Never run the acceptance commands on a changed clone.
- Do not plant the defect for the owner exercise. That is a separate task with its own instruction.

## 3. What to read

**Criteria:**

- `docs/specs/m1-telemetry-core-v0.4.md` and `docs/specs/m1-verification-plan-v0.4.md`.
- `docs/specs/M1_SPEC_FINAL_ERRATA.md`, which wins on E01–E05.
- `docs/plans/M1_IMPLEMENTATION_PLAN.md` (0.2.1). The specifications and Errata win over the plan.

Report any other conflict between them to the owner; do not pick a side.

**Then the code.** Write down your first findings **before** you open the author's evidence (`M1_B_EVIDENCE.md`, `M1_C_EVIDENCE.md`, `M1_D_EVIDENCE.md`, `docs/learning/`). Those files are claims to test, not proof.

## 4. Setup

```bash
sh <<'SETUP'
set -eu
W=/Users/bxl/workspace/np-m1d-audit
test ! -e "$W"
mkdir "$W"
git clone -q --no-local /Users/bxl/workspace/network-pulse "$W/clone"
cd "$W/clone"
git checkout -q --detach 938aa1b3771a7e33cdb8469f55ef88dda5180c3e
test "$(git diff --name-only 7ec3e0e9fd0efce4bac3a5980c3169cc58589d94 HEAD)" = docs/reviews/m1-impl/M1_D_EVIDENCE.md
test -z "$(git status --porcelain --ignored)"
echo ready
SETUP
```

Run the commands with the network denied, and show that the block works. The harness needs `/usr/bin/time -l` and process information. If your own sandbox blocks them, ask the owner to approve the command; do not weaken the monitor. Crates come from the local Cargo cache.

## 5. Part A: identity and independence

1. The approval root, all 885 approved files, and the 11 baseline fingerprints in `docs/reviews/M0_BASELINE_EVIDENCE.md`.
2. No approved file changed after the freeze, and the freeze precedes the first production commit.
3. The tool pins, `engine/Cargo.lock`, enabled features and licenses, compared with plan section 3.
4. The production author changed files under `tests/harness/` and `tests/mutants/` after Gate A. List every such change, confirm that each is outside the approval root, and decide whether any of them weakens a check.
5. The independence records and their stated limits.

## 6. Part B: code review

Review all of `simulator/` and `engine/`, including the tests, against the Spec and Errata. Cover at least:

| Area | Questions |
|---|---|
| Generator | Preimages, ordering, payload bytes, time handling, no-overwrite publication and cleanup |
| Parser | JSON grammar, duplicate and unknown keys, number and string limits, line framing, invalid UTF-8, error order |
| Manifest | Validation phases, E01 order, PI-1, limits at and just past each boundary |
| Reconciliation | Duplicates, conflicts, missing and unexpected records, status precedence |
| Aggregation | Window edges, nearest rank, ratios, checked arithmetic, no floating point where exactness is required |
| Failure behavior | Exit codes, error text, partial output, and whether any failure can look like success |
| Resources | Bounded reads, behavior near the memory and scratch limits |
| Rust and Go quality | Panics, `unwrap`, integer casts, ignored errors, `unsafe`, misleading comments |

For each area, try inputs that the frozen cases do not cover. Work out the expected answer from the Spec by hand first.

## 7. Part C: coverage by ID

Go through every ID in the plan's section 9 matrix that is due by Gate D. For each one, find the test or case that proves it and judge whether it would fail if the behavior were wrong. `make coverage-check` checks definitions only, so it is not enough. Report:

- IDs with no real check, or with a check weaker than the matrix requires;
- owner-run (`O`) rows that are still open;
- mutants that are caught for a reason other than the one stated.

## 8. Part D: rerun the evidence

Large cases need 8,589,934,592 bytes of available memory and 5 GiB of free disk. The limits are 4 GiB of memory and 2 GiB of scratch. If the preflight refuses, stop and ask the owner to free memory.

Set `APPROVED_ROOT` from the launch message, then run these one at a time in the clean clone:

```bash
make versions
```

```bash
make verify-approved
```

```bash
make lint
```

```bash
make build
```

```bash
make test
```

```bash
make coverage-check GATE=D
```

```bash
make verify GATE=D
```

```bash
make verify-limits GATE=D
```

```bash
make mutants GATE=D
```

```bash
make profile
```

Record for each: exit code, time, case counts, peak memory and scratch. Then compare with `M1_D_EVIDENCE.md` and explain every difference. Also:

- Rebuild at least three mutants by hand in the disposable clone, without the author's runner. Include one of M13, M14 and M17.
- Run the property tests with a seed of your own.
- Read `tests/harness/gate_report.py`. The production author wrote it, and the owner accepted it as the gate check for named tests. Confirm that it cannot report success when a test is missing, skipped or failing.

## 9. Known exceptions

The owner has decided the first two. Report on them, but do not reopen Gate A because of them alone.

- Two independent Gate A large-run checks are NOT RUN / OWNER RISK ACCEPTED. A full Part D run gives new evidence for Gate D; it does not change that record.
- `gate_report.py` is the accepted gate check, because the frozen harness does not look for production tests.
- The signature of the rustup channel manifest was not checked at installation.
- The author's mutant runner had a stale-build fault at Gate B. `M1_C_EVIDENCE.md` section 4 describes the fault and the fix. Check both.

## 10. Report

Write only `/Users/bxl/workspace/np-m1d-audit/M1_D_AUDIT_Codex.md`, and tell the owner when it is ready. Include:

1. **Verdict:** PASS, PASS WITH FINDINGS, or CHANGES REQUIRED.
2. **Findings**, most severe first. Give each an ID, a severity, the file and line, the governing clause, the smallest failing input, and the expected and actual result.

   | Severity | Meaning |
   |---|---|
   | P0 | Wrong result accepted as correct, or the evidence cannot be trusted |
   | P1 | Contract violation, or a required check that is missing or ineffective |
   | P2 | Real defect with limited effect |
   | P3 | Clarity or maintenance |

3. **Coverage table** by ID, with gaps.
4. **Commands** actually run, with results, and everything NOT RUN.
5. **Differences** from the author's evidence.
6. **Limits** of the audit, including files not reviewed and any earlier involvement with this project.

State what you verified yourself and what you only read.
