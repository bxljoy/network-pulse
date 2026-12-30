# M1 Implementation Plan 0.2.1: Final Patch Resolution

**Date:** 2026-12-30 | **Tracking:** XIA-145 | **Author:** Claude Code (Claude Opus 5.6)
**Status:** Final review candidate. Not approved. It authorizes no code, oracle, fixture, install or M1-A work.

| Item | Value |
|---|---|
| Base revision | 0.2, commit `ee82d49d212b929b14964132dc006525c978d9ad`, plan SHA-256 `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077` |
| Approved dispositions | `M1_PLAN_CLOSURE_DISPOSITIONS.md`, SHA-256 `1f823060d1582da814dbbe164c8fde7e0b7dbaf6364a96c85b482f98f335b358` |
| Owner approval | Comment on XIA-145, 2026-12-30: C01–C07 approved for a documentation-only patch |
| Codex closure review | SHA-256 `2b55bebe1d7cc1dd49913d3bcafd19688a43c7c0a1569ef6e40a4fb4cec1a2f5` |
| Antigravity closure review | SHA-256 `d2b9ef2527c7b22d8f7078514f5b77bd842711b4f4524be404ff66e26e8538e5` |
| **Revised plan 0.2.1** | SHA-256 `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01` |

This report's own hash and the commit are recorded on XIA-145.

## 1. Summary

All seven dispositions are addressed **in the plan text**. No conflict with the Spec, Verification Plan or Errata was found, and no contract text, golden file or approved decision (D1–D5, PI-1 to PI-4) changed. **No runtime check has been run.** Each item below names the gate that owes the runtime evidence.

| ID | Priority | Sources | Plan sections | Due gate | Plan level | Runtime evidence |
|---|---|---|---|---|---|---|
| C01 | P0 | Codex P0-1; Antigravity P2-3 | 4.2, 6.4–6.7, 9.2, 10.1 | A, C | Resolved | Not run |
| C02 | P0 | Codex P0-2; Antigravity P2-3 | 4.1, 4.2, 6.1, 6.5, 9.4 | A, C, D | Resolved | Not run |
| C03 | P0 | Codex P0-3; Antigravity P1-2 | 9.1, 9.2 | A, B, C | Resolved | Not run |
| C04 | P0 | Codex P0-4; Antigravity P2-2 | 4.2, 6.4–6.6, 9.3, 10.2 | A, C, D | Resolved | Not run |
| C05 | P1 | Codex P1-1; Antigravity P1-1 | 5.2, 6.1, 6.7, 7.1, 9.1, 9.3, 10.1 | A, then each gate | Resolved | Not run |
| C06 | P1 | Codex P1-2; Antigravity P2-1 | 6.1, 6.6, 7.4, 10.2 | A, B, D | Resolved | Not run |
| C07 | P1 | Codex P1-3, P2-1; Antigravity P2-2 | 3.2, 7.1, 7.5, 9.2, 10.1 | B | Resolved | Not run |

## 2. Resolution by disposition

### C01: acceptance preflight and independent controls

**Changes**
- 4.2 now defines one **full preflight**: root present, root equal, listed files equal, and no unlisted file. Every acceptance entry point runs it.
- The two shell checksum commands stay as a diagnostic that runs first. They are never enough for acceptance.
- Each control records its rejection stage and its **own** correct result separately.

**Corrected assertions**

| Case | Before | Now |
|---|---|---|
| V01-09 | Compared with "the baseline it pretends to be", with no result of its own stated | Compared with the **original golden v1** fingerprints: `FINGERPRINT`. Evaluator alone: `OK0`, equal to its own result. |
| V01-10 | Would also have failed at `FINGERPRINT` | Its **own** pinned bytes pass, then the original namespace tuple differs: `NAMESPACE_BINDING` |
| V01-14 (new) | Not tested through real commands | Each of the four Make targets without a root: `SETUP` |
| V01-15 (new) | `verify-approved` would have passed | Each of the four Make targets with an unlisted fixture: `FINGERPRINT` |

**Checkpoint:** M1-A (A6a, A7a, A8a, A7c); V01-09 and V01-10 again with `np-eval` at Gate C.
**Limits:** The Makefile is outside the approval root, so `run.py` repeats the preflight itself. The design detects changed files; it cannot stop someone with full access from running other code.

### C02: mutants reach the intended detector

**Changes**
- The unmodified harness first proves itself, the approved inputs and the frozen detectors against the original root.
- Patched M01–M04 code runs from its own scratch folder as a **test subject**, pointed at an unmodified tree. No root is recomputed.
- The M01–M04 patches and their `map.json` are now under the approval root, so their detector definitions are frozen too. Task A7a writes them, before the fingerprint table in A8a.
- `run.py` reports `accepted` or `rejected:<STAGE>`, and detectors read that outcome.

**Corrected assertions**

| Mutant | Before | Now |
|---|---|---|
| M01, M02, M03 | "→ accepted", which the harness's own preflight would have blocked | Whole-case `accepted`. Any other stage, including `RESULT_MISMATCH`, is not a catch. |
| M04 | "rejected → accepted" | `rejected:RESULT_MISMATCH` → `accepted` |
| M21 | `INC3` → `OK0`, which is impossible | `missing_logical_ids` and `unexpected_logical_ids` go from one exact ID each to `[]`. The attempt mismatch and `INC3` remain. |
| M29 | "p95 or p99", which could run past the list | On samples 1 to 20, p95 `"19"` → `"20"`; p99 stays `"20"` |

**Checkpoint:** M01–M04 at Gate A, M21 and M29 at Gate C, all again at Gate D.
**Limits:** `mutants.py` and the Go and Rust patches stay outside the root because later checkpoints add to them. The audit reviews them.

### C03: exact assertions and missing cases

| Case | Assertion |
|---|---|
| V11-01 (corrected) | `sample_count` and `latency_sum_us` are `"0"`; mean, p95 and p99 are null. Two variants: `zero-observations` has `observation_count` `"0"`; `all-null` has `"2"` with real traffic sums. |
| V03-43 (new) | `"schema_version":2`, otherwise legal: `SCHEMA_VERSION` |
| V13-08 (new) | Range starting at the literal 1999-12-31T00:00:00.000000Z: accepted, `OK0`, two one-day buckets |
| V13-09 (new) | Range ending at the literal 2100-01-02T00:00:00.000000Z: accepted, `OK0`, two one-day buckets |
| V18-17, V18-18 (new) | `expected_logical`, then `expected_attempts`, as a number, object or null: `RE4(MANIFEST_INVALID; full, null)`. The other list and the input are empty, so the wrong type is the only fault. |
| V18-19 (new) | DUPLICATE with no VALID, beside a correctly planned ID: `RE4(MANIFEST_INVALID; full, null)` |

V13-06 and V13-07 (event-edge buckets) are unchanged. Every variant needs its own `COVERAGE.json` entry.

**Checkpoint:** definitions at Gate A; V18-17 to V18-19 at Gate B; the rest in full at Gate C.
**Limits:** V18-19 cannot break only one clause. The Spec ties a DUPLICATE to both an earlier VALID and a logical entry. The plan states this and picks the form that V18-11 does not already cover. The fixtures themselves are derived independently in M1-A.

### C04: mode branches and sanitized stderr

**Changes**
- 6.5 branches explicitly on the case mode, and an unknown mode is `SETUP`.
- `generator_output` compares the two files, or their frozen hash **and** size for a recipe. It never looks for evaluator JSON.
- `expected_canonical` pins the canonical result hash for large results, so key order and whitespace do not matter. `INTERFACE.md` documents this and the generator recipe checks.
- New self-tests cover faulty failed-stdout stubs and mode mix-ups.

**Corrected assertions:** V16-26 and V16-27 now need normal termination, exit exactly 4, no accepted result, **and** neither the path marker nor the payload marker in stderr. Both have a normal-stdout control. Partial stdout is allowed. Usage errors still need empty stdout and sanitized stderr.

**Checkpoint:** stubs at Gate A; V16-26 at Gate C; V16-27 at Gate D.
**Limits:** Stderr may be empty on an output failure, because the contract requires it to be sanitized, not present.

### C05: oracle inputs, dependencies and gate evidence

**Changes**
- The M1-A brief may now include three excerpts: the Python and Go pins (3.1), the E01 phase table with its 4a / 4d split (7.3), and flag names, grammar and exit codes (7.5). Implementation design, publishing internals, review reports, scratch evaluators and production output stay out. The owner approves the exported text.
- A6a is now a stated prerequisite of A5. A6a also needs A4, because it uses golden v2.
- 9.1 states, per kind of row, what is frozen at Gate A, what runs then and with which program, and what is deferred. 10.1 lists the runnable commands per gate.
- Before the freeze, evidence uses a **provisional** root and is labelled that way.

**Corrected assertions:** V16-05 is split into `extra-lf` (Gate B), `framing` (Rust test in B5: 100,000 records and no cap error) and `result` (full `OK0` at Gate D). V01-09 and V01-10 are due at A and C instead of C only.

**Checkpoint:** before M1-A for the brief and order; each gate for its own evidence.
**Limits:** Separation between sessions is still a recorded rule on one Mac, not technical isolation.

### C06: memory and scratch

**Changes**
- Key spans are sorted in place with `sort_unstable_by`, so the sort needs no workspace.
- 7.4 adds up everything live at once: about 512 MiB for the dense malformed manifest while the vector doubles, and about 160 MiB for the largest legal one.
- 10.2 counts source copies, build targets, the Go cache, recipes, generated and captured files together. It checks them before **and during** builds and runs, and adds memory over all live descendants.
- One monitor applies from Gate A. On a breach it stops, cleans up and records the case as not measured.

The 2 GiB Gate B warning and the approved ceilings (4 GiB memory, 2 GiB scratch) are unchanged.

**Checkpoint:** monitor and self-tests in A7a; parser measurement in B10; full measurement at Gate D.
**Limits:** All memory figures are calculations. Polling can miss short spikes and can count shared pages twice.

### C07: bootstrap, commands and publication cleanup

**Changes**
- Bootstrap creates `Cargo.toml`, `src/lib.rs` and `src/main.rs` before the online resolution.
- Feature and license review moved to after the locked fetch, because it reads the fetched crates. It still comes before any build.
- 3.2 lists every exact command and marks the two online ones. `cargo fmt` never gets `--locked` or `--offline`.
- B1 also creates a minimal Go command, because `go test` and `go vet` fail in a module with no packages.
- `make test` now exists, and V17-01 names the four commands.
- If either link fails, the run removes its own first target and both temporary files, and only then exits 4. A target replaced by another process is kept.
- `--base-now` is stated as the one flag that takes no value.

**Checkpoint:** B1 and B3, only under a separate M1-B authorization.
**Limits:** It is still unknown whether rustup 1.25.1 can install Rust 1.101.0. Publishing two files is still not one atomic operation, as the plan says.

## 3. Document-level verification

| Check | Result |
|---|---|
| 11 protected baseline fingerprints | 11 of 11 match |
| Case IDs | 225 unique: all 217 from revision 0.2, plus V01-14, V01-15, V03-43, V13-08, V13-09, V18-17, V18-18 and V18-19. None removed or renumbered. |
| References | Every V, E and M reference and every section reference resolves |
| Mutants | 31. No mutant is due before its detector. |
| Task dependencies | All named tasks exist; no cycle; A6a comes before A5 |
| Gate A | Needs no production program (6.7, 9.1, 10.1) |
| Rejection paths | A paper model of the check order puts V01-09 to V01-12 at their named stages |
| Mutant paths | In the same model, M01–M03 accept both golden v1 and their control |
| Expected results | Checked by hand against Spec §2, §4 and §6, VPlan V03, V11, V13, V16 and V18, and Errata E01–E03 |
| Arithmetic | Endpoint alignment for one-day windows, p95 and p99 ranks at n = 19 and 20, and span memory recalculated |

**Commands tried with tools already installed**, on empty scratch projects outside the repository, with no network:
- Cargo 1.62.0 rejects a manifest with no target, and accepts the 3.2 forms of `generate-lockfile`, `fetch`, `tree`, `metadata`, `clippy` and `fmt`. It rejects `fmt --locked`.
- The installed Intel Rust **could not link** on this Mac, so `build` and `test` are not confirmed. This agrees with the plan's decision to replace it.
- Go 1.27.5 fails `test` and `vet` with no packages, and passes `test`, `vet` and `build` with a minimal command.

These checks show command order and syntax only. They are not evidence for Rust 1.101.0.

## 4. Deferred runtime evidence

| Gate | Still to be shown |
|---|---|
| A | Hand and `refgen.py` agreement, oracle agreement, preflight and entry-point tests, stubs, M01–M04, resource monitor, access records |
| B | Rust installation, lockfile and license review, offline build, generator bytes, parser cases, publication cleanup, M05–M17, parser memory |
| C | Full results against frozen expectations, V01-09 and V01-10 with `np-eval`, V16-26, M18–M31 |
| D | Large cases, V16-05/result, V16-27, full memory and scratch, all mutants again, independent audit, owner exercise |

## 5. Remaining blockers

No unresolved C01–C07 item is known at plan level. M1-A stays blocked until:

1. the owner and ChatGPT finish the targeted check of this revision;
2. the owner approves the exact plan SHA-256 above;
3. the owner separately authorizes M1-A.
