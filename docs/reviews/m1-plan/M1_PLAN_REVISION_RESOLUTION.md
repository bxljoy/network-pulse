# M1 Implementation Plan: Revision 0.2 Resolution Report

**Date:** 2026-12-30 | **Tracking:** XIA-145 | **Author:** Claude Code (plan author and future production author)
**Status:** Prepared for focused closure review. Revision 0.2 is a review candidate, not an approved plan.

| Item | Value |
|---|---|
| Revised plan | `docs/plans/M1_IMPLEMENTATION_PLAN.md`, revision 0.2 |
| Revised plan SHA-256 | `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077` |
| Reviewed revision 0.1 | commit `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0`, SHA-256 `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f` |
| Consolidated review | SHA-256 `78272ed0df8fce91b72dd0bd2ca23a6a2d447892ba02c05fab836aa4f30ec160` |
| Codex review | SHA-256 `4c293c990f7e99e54c6b188903cb979c96563cf4322be16537315cc97cd164f8` |
| Antigravity review | SHA-256 `94489f3f4c1d700c18a997a41db0abaaf422dfe9cf845fa1bbc4446c7dc303dc` |
| Owner approval | XIA-145 comment, 2026-12-30: R01–R09, D1–D5, PI-1 to PI-4 |

## How to read this report

- **Resolved in plan** means the plan now contains a concrete rule, task or test. It does **not** mean the behavior works.
- **Runtime evidence** cannot exist yet. No oracle, fixture, harness or production code has been written or run. Every runtime item below is **NOT RUN**.
- No conflict with the frozen specification or Errata was found.

| ID | Priority | Plan-level state | Runtime evidence | First runtime gate |
|---|---|---|---|---|
| R01 | P0 | Resolved in plan | NOT RUN | A |
| R02 | P0 | Resolved in plan | NOT RUN | A |
| R03 | P0 | Resolved in plan | NOT RUN | A |
| R04 | P0 | Resolved in plan | NOT RUN | A (expected results), B (production) |
| R05 | P1 | Resolved in plan | Process evidence at each gate | A |
| R06 | P1 | Resolved in plan | NOT RUN | A |
| R07 | P1 | Resolved in plan | NOT RUN | A (oracle), B, D |
| R08 | P1 | Resolved in plan | NOT RUN | B |
| R09 | P2 | Resolved in plan | NOT RUN | B |

## R01: Approval root and fingerprints (P0)

- **Source findings:** Codex P0-2; Antigravity P0-1, P1-4.
- **Resolution:**
  - The approval root is the SHA-256 of `FINGERPRINTS.sha256`. The owner records it outside the repository at Gate A. Commands require it, with no default.
  - Committed files and scratch recipes have separate fingerprint files. A deliberately missing file is recorded as absent, not hashed.
- **Rationale:** One external digest covers every approved file, needs no Git tooling, and does not refer to itself. Splitting the files makes `shasum -c` work on a clean checkout.
- **Plan sections:** 2.4, 4.1, 4.2, 6.5, 6.6, 9.2 (V01-09 to V01-12), 9.4 (M01–M03), 10.1.
- **Acceptance criteria:**
  - No acceptance command can run without an external root.
  - A replaced pair, a changed namespace binding, a changed expected result and changed approval files each fail at their own named stage.
  - An unmodified control passes.
- **Verification method:** Closure review of 4.2. Later, harness self-tests, `X` cases, and mutants that disable each check.
- **Empirical checkpoint:** Gate A with the oracle as the program under test; V01-09 and V01-10 again at Gate C with `np-eval`.
- **Remaining risk:** This detects changed files. It cannot stop someone with full access from running different code, so the audit reruns from a clean checkout. Any harness or oracle fix after the freeze needs a new root.

## R02: Subcase coverage (P0)

- **Source findings:** Codex P0-4; Antigravity P1-6.
- **Resolution:** Section 9 now lists a stable ID, a case, a gate and an exact observation for every mandatory subcase. Each listed variant is its own entry in a frozen `COVERAGE.json`.
- **Rationale:** A V label can stay green while a required variant is missing. IDs per variant make a deletion visible.
- **Plan sections:** 6.6, 6.7, 9.1, 9.2, 9.3.
- **Acceptance criteria:**
  - Every subcase in the R02 disposition maps to an ID (table below).
  - Removing one variant fails the coverage check and names the ID, even when its parent label remains.
- **Verification method:** Closure review of the table below against VPlan §2 and E01–E05. Later, a self-test that removes one variant.
- **Empirical checkpoint:** Gate A for definitions, expected results and oracle agreement; Gates B, C and D for production.
- **Remaining risk:** The matrix was checked by its author. An omission is possible, which is why the closure review should sample it against VPlan §2.

| R02 item | IDs |
|---|---|
| V01 namespace-only change, repeat, fixed-now replay, seeds, bytes, node order, binding, fingerprint | V01-01 to V01-13 |
| V02 vectors, order, `ingested_at`, timestamp, payload, tuple | V02-01 to V02-06 |
| V03 every variant and pair, foreign row with right and wrong ID | V03-01 to V03-42, V03-50 to V03-64 |
| V04 limits, mid-line CR, double CR, drain, LF to CRLF | V04-01 to V04-11 |
| V05 bounds, lexical contrast, earliest start, latest time | V05-01 to V05-07 |
| V06 / E02 both orders across windows and segments | V06-01 to V06-09 |
| V07 unexpected ID, equal-count substitution, content-only mismatch | V07-01 to V07-09 |
| V08 planned conflict without a real one, I/O after conflict, EOF | V08-01 to V08-10 |
| V09–V13 attribution, unreduced ratio, ranks, sums, endpoints | V09-01 to V13-07 |
| V14 permutation, segments, nested windows with a null and an empty bucket | V14-01 to V14-05 |
| V15 mutants and clean rerun | M01 to M31 |
| V16 / E03 exact limits and limit + 1, partial reads, no more reads, output failure | V16-01 to V16-27 |
| V17 commands, versions, learning | V17-01 to V17-04 |
| V18 / E01 rule families, controls (a)–(e), input never opened, inaccurate but valid | V18-01 to V18-16, E01-01 to E01-09, V16-09, 10, 04, 16, 20 |
| E04 second golden | E04-01 to E04-03, V01-02 |
| E05 usage variants and the exit 2 control | E05-01 to E05-04 |

## R03: Harness modes, faults and mutants (P0)

- **Source findings:** Codex P0-5; Antigravity P1-4, P1-7.
- **Resolution:**
  - Each case names one mode, and tampered cases name the stage that must reject them. A crash, signal or setup error never passes.
  - Comparison requires exact Python types.
  - An injected opener and a counting reader observe "never opened" and "stopped reading" directly.
  - Every mutant names its detector, the changed field and the wrong value.
- **Rationale:** A test should fail or pass for the reason it claims. A generic rejection proves nothing.
- **Plan sections:** 6.4, 6.5, 6.6, 9.3 (V16-21 to V16-27), 9.4.
- **Acceptance criteria:**
  - The `i64` mutant uses `wrapping_add` and gives `-2`; it cannot be "caught" by a panic.
  - A mutant that keeps reading after the cap but still prints null is caught by read count (M15), separately from one that prints a hash (M14).
  - The output failure test has a passing normal-output control and expects exit exactly 4.
- **Verification method:** Closure review. Later, stub-based self-tests, then mutants at each gate.
- **Empirical checkpoint:** Gate A (harness and M01–M04), Gate B (M05–M17), Gate C (M18–M31), Gate D (all).
- **Remaining risk:** Recorded wrong values are predictions until each mutant is built.
- **Difference from the disposition:** One mode was added, `generator_output`. V01 needs exact generator bytes, and `np-gen` does not emit a normative result. The three approved modes are unchanged.

## R04: E01 phase order and PI-1 (P0)

- **Source findings:** Codex P0-3; Antigravity P1-5 and its PI-1 assessment.
- **Resolution:** Section 7.3 splits E01 step 4 into 4a single values, 4b window range, 4c window count and 4d cross-field rules. A two-column table assigns each check. The product check moved to 4d.
- **Rationale:** This follows the approved PI-1 decision and E01's own order. All cross-field checks sit in one phase.
- **Plan sections:** 7.3, 9.3 (E01-01 to E01-09, V16-15), 9.4 (M12, M13), 12.
- **Acceptance criteria:**
  - Legal scalars, a bad product and 100,001 aligned windows give `RESOURCE_LIMIT`, exit 4, a full manifest hash and a null input hash.
  - The same product with few windows gives `MANIFEST_INVALID`.
  - An illegal scalar or a bad range wins over the window count.
- **Verification method:** Closure review against E01 step 4. Later, nine paired controls and two mutants.
- **Empirical checkpoint:** Expected results frozen at Gate A; production at Gate B.
- **Remaining question for reviewers:** E01 does not name one relation individually: an attempt's reason and ID agreeing with its disposition. The plan puts it in 4d, because E01 places planned-attempt consistency after the window count. It only affects manifests that also have too many windows (E01-05).

## R05: Approvals and task dependencies (P1)

- **Source findings:** Codex P0-1, P2-1; Antigravity P1-3.
- **Resolution:** An entry checklist cites XIA-142, XIA-143, XIA-144 and the baseline evidence as done, and shows what is still pending. A table states what each authorization covers. Every task lists what it needs, and `recipes.py`, `mutants.py`, each mutant group and the `.gitignore` line have an owner task.
- **Rationale:** The missing part was the reference to past approvals, not the approvals. Past sign-offs are not reopened.
- **Plan sections:** 2.2, 2.3, 2.4, 6.1, 7.1, 8, 11.
- **Acceptance criteria:**
  - Plan approval alone leaves A1 blocked.
  - Every file in 4.1 and every mutant has a task and a gate.
  - The dependency graph has no cycle.
- **Verification method:** Closure review. A scripted check of the task tables found no cycle and no undefined case ID.
- **Empirical checkpoint:** Every gate, through recorded owner approvals.
- **Remaining risk:** Gates are enforced by process, not by software.

## R06: Independence (P1)

- **Source findings:** Codex P1-2; Antigravity P1-1.
- **Resolution:**
  - Reading rules now apply in both directions: production may not read `oracle.py`, `refgen.py`, their tests or `recipes.py`.
  - The oracle author works from an exported allowlist and a sanitized brief.
  - Golden v2 is derived by hand from the Spec, committed, and only then compared with `refgen.py`.
  - Disagreements are settled from the contract, never from production output.
- **Rationale:** Commit order alone cannot prove independence, and hashing the same preimages twice proves nothing about the preimages.
- **Plan sections:** 5 (all), 6.1, 6.2, 6.3.
- **Acceptance criteria:**
  - The hand derivation commit comes before `refgen.py`.
  - Curated expected results are committed before `oracle.py`.
  - Access records exist, and the agreement is recorded before the freeze.
- **Verification method:** Closure review. Later, Git order and the Antigravity audit at Gate A.
- **Empirical checkpoint:** Gate A; production-side access record at Gates B to D.
- **Remaining risk:** Both agents run on one Mac under one account, so isolation is a recorded rule, not a technical barrier. Codex has also reviewed earlier documents, so a new session reduces contamination but does not prove its absence.

## R07: Parser and resources (P1)

- **Source findings:** Codex P1-1; Antigravity P1-5, P2-1.
- **Resolution:**
  - Escapes and surrogates are checked inline in byte order. Both arrays are matched by decoded name and checked independently.
  - Duplicate detection uses one vector of 8-byte spans, sorted as each object closes, instead of hash sets of copied keys.
  - The harness budgets memory and scratch across processes, caps captured output and handles one recipe at a time.
- **Rationale:** Borrowed keys alone do not bound a very wide object. Spans give a bound that can be calculated, with no hidden wire limit.
- **Plan sections:** 7.2, 7.3, 7.4, 7.6, 10.2.
- **Acceptance criteria:**
  - Lone surrogate before depth 33, an escaped list name, and a wrong-type sibling next to an over-long list each give the stated result (V16-12, 13, 18).
  - Four parser workloads are measured at Gate B, and large results including the harness at Gate D.
- **Verification method:** Closure review of the design and arithmetic. Later, `/usr/bin/time -l` measurements.
- **Empirical checkpoint:** Gate A for the oracle's large cases, Gate B for the parser, Gate D for the whole run.
- **Remaining risk:** All memory figures are calculations. Polling can miss a short spike. If a case cannot run safely, it is reported as untested and the owner decides.

## R08: Toolchain, command lines and publishing (P1)

- **Source findings:** Codex P1-3, P1-4; Antigravity P1-2, P1-3, P2-2.
- **Resolution:**
  - The bootstrap creates `Cargo.toml`, resolves once online, reviews the lockfile, then works offline. Every Rust command names the native toolchain.
  - Both programs use small strict parsers, not Go's `flag`.
  - Files are published with hard links, which fail if the target exists.
- **Rationale:** `--locked` cannot work before a lockfile exists. `flag` accepts repeats and non-decimal numbers. `rename` can overwrite.
- **Plan sections:** 2.3, 3.2, 7.1, 7.5, 9.2 (V01-13, E05), 10.1.
- **Acceptance criteria:**
  - A clean checkout builds, tests and lints offline with an arm64 compiler, and the global default is unchanged.
  - Repeated, unknown, missing, positional and noncanonical arguments exit 4 with empty stdout.
  - Existing files are never changed, and an ordinary second-publish failure leaves nothing behind.
- **Verification method:** Closure review. Later, the smoke check, CLI cases and injected publishing failures.
- **Empirical checkpoint:** Gate B.
- **Remaining risk:** It is unknown whether rustup 1.25.1 can install the pinned toolchain; an update needs separate approval. Publishing two files is not atomic, and the plan says so.
- **Added detail:** `--no-self-update` is included because this rustup version otherwise also tries to update itself. The option was confirmed from its local help text.

## R09: Hygiene and learning (P2)

- **Source findings:** Codex P2-2; Antigravity P2-1, P2-2.
- **Resolution:** Explicit dependency features, recorded property seeds with one replay check, `unsafe` forbidden in library and binary, a pinned Python path with a version check, an optional early Rust exercise, and separate Git references for approved inputs and the reviewed plan.
- **Plan sections:** header, 3.1, 3.2, 4.1, 6.8, 8, 11.
- **Acceptance criteria:** The lockfile review lists features. One deliberately failing property can be replayed from its seed. The required owner exercise remains.
- **Verification method:** Closure review. Later, lockfile and seed evidence.
- **Empirical checkpoint:** Gate B for tooling, Gate C for properties, Gate D for the exercise.
- **Remaining risk:** Exact feature names and the seed setting for `proptest` 1.12.0 are confirmed at B1. The review brief for revision 0.1 is left unchanged as history, including its note that the plan was uncommitted.

## Approved decisions

| Decision | Where applied |
|---|---|
| D1 | 2.1, 5.1 to 5.3, 6.1, 11 |
| D2 | 2.3, 3.2 |
| D3 | 7.2 to 7.4 |
| D4 | 7.3, 7.5, 12 |
| D5 | 2.1, 11 |

## Points the closure review should know

1. **Correction to a review figure.** The Antigravity report says a 7-hour window containing 2000-01-01 starts at 1999-12-31T19:00. Recalculated, it starts at **18:00**. V13-07 uses 18:00. The idea behind the case is right and was adopted.
2. **Depth 32 is not a pass.** No legal row or manifest is that deep. At depth 32 the expected results are `FIELD_SHAPE` for a row and `MANIFEST_INVALID` for a manifest. The control shows only that the depth limit does not fire early (V16-02, V16-19).
3. **Three choices are the plan author's own:** the `generator_output` mode, the 4d placement described under R04, and the 2 GiB warning level at Gate B. None changes the contract.
4. **Author conflict.** The plan author is also the future production author and wrote this report, so these resolutions need independent confirmation.

## Open items

- Focused closure review, then owner approval of the exact plan hash.
- Separate M1-A authorization.
- Every runtime check listed above.
