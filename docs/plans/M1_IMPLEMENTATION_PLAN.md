# M1 Implementation Plan: Telemetry Core

**Revision:** 0.2.1 | **Date:** 2026-12-30 | **Tracking:** XIA-145
**Status:** FINAL REVIEW CANDIDATE. Not approved. This document does not authorize code, oracle work, fixture generation, installs or M1-A.

**Contract:** `docs/specs/m1-telemetry-core-v0.4.md` (**Spec**), `docs/specs/m1-verification-plan-v0.4.md` (**VPlan**) and `docs/specs/M1_SPEC_FINAL_ERRATA.md` (**Errata**, which wins on E01–E05). If this plan disagrees with them, they win: stop and ask the owner.

| Git reference | Commit | Meaning |
|---|---|---|
| Approved inputs | `6f8dace33df54dcb4038cede5442052610baad5e` | M0 baseline: approved documents and golden v1 |
| Baseline evidence | `7e0b227ddc1e1dfa48a7f14a91cb1ccf0908f24f` | Fingerprint and host evidence for that baseline |
| Reviewed revision 0.1 | `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0` | The plan both reviewers returned as CHANGES REQUIRED |
| Reviewed revision 0.2 | `ee82d49d212b929b14964132dc006525c978d9ad` | The plan that received the focused closure review |

The revision 0.2.1 commit and file hash are recorded in Linear, because a file cannot contain its own hash.

**What changed.** Revision 0.2 applied dispositions R01–R09 (`docs/reviews/m1-plan/M1_PLAN_REVISION_RESOLUTION.md`). Revision 0.2.1 applies only the owner-approved closure dispositions C01–C07 from `docs/reviews/m1-plan/M1_PLAN_CLOSURE_DISPOSITIONS.md`. `docs/reviews/m1-plan/M1_PLAN_FINAL_PATCH_RESOLUTION.md` maps each one to its change. Existing case IDs keep their numbers.

## 1. What gets built

| Part | Language | Purpose |
|---|---|---|
| Reference oracle and reference generator | Python, standard library only | Independent expected answers, written first |
| Harness | Python, standard library only | Checks the approval root, runs each case, compares results and process outcomes |
| `np-gen` | Go, standard library only | Deterministic input and manifest |
| `np-engine` library and `np-eval` CLI | Rust | Validate, reconcile, aggregate |

Everything is offline and synchronous. Kafka, databases, async, containers, services and all M2+ work are out of scope.

**Order of work.** Each checkpoint ends with an owner gate:

1. **M1-A:** oracle, harness and frozen fixtures
2. **M1-B:** Go generator and Rust parser
3. **M1-C:** reconciliation and aggregation
4. **M1-D:** full verification, review and owner exercise

M1-A is frozen before any production code exists.

## 2. Owner decisions and approvals

### 2.1 Decisions (approved 2026-12-30, recorded on XIA-145)

| ID | Decision |
|---|---|
| D1 | Codex writes the oracle in a fresh, allowlisted session. Claude Code writes production code. Antigravity audits independently. Section 5 applies. |
| D2 | Native ARM64 Rust 1.101.0, installed only after separate M1-B authorization. No global default change. |
| D3 | A small bounded Rust byte scanner with explicit E01 phases and measured resources. Serde writes results only. |
| D4 | PI-1 to PI-4 as stated in section 12. |
| D5 | 5.5–7.5 learning days as a planning hypothesis, re-estimated at Gate B. Mandatory verification is never cut to fit. |

### 2.2 Entry checklist for M1-A

Task A1 is blocked until every row is satisfied. Historical sign-offs are cited, not reopened.

| # | Requirement | Evidence | State at this revision |
|---:|---|---|---|
| 1 | M0 exit | XIA-142, Done | Satisfied |
| 2 | M1 specification sign-off | XIA-143, Done | Satisfied |
| 3 | Local baseline and host resources | XIA-144, Done; `docs/reviews/M0_BASELINE_EVIDENCE.md` | Satisfied |
| 4 | Review dispositions and D1–D5 | Owner comment on XIA-145, 2026-12-30 | Satisfied |
| 5 | Focused closure review of revision 0.2 and approval of C01–C07 | Closure reports; owner comment on XIA-145, 2026-12-30 | Satisfied |
| 5a | Targeted check of this revision against C01–C07 by the owner and ChatGPT | Owner record on XIA-145 | **Pending** |
| 6 | Owner approval of this plan's exact SHA-256 | Owner record on XIA-145 | **Pending** |
| 7 | Separate M1-A authorization naming its scope (2.3) | Owner record | **Pending** |

Plan approval alone does not start M1-A. An M1-A authorization with any other row open does not start it either.

### 2.3 What each authorization covers

Each authorization covers only its own row. None of them allows a push to a remote, a change to a global default, or work from a later row.

| Authorization | Files | Local Git | Installs and network |
|---|---|---|---|
| **M1-A** | `tests/`, `Makefile`, `.gitattributes`, one appended `.gitignore` rule (`/build/`), M1-A learning notes and evidence | Commits listed in section 6 | None |
| **M1-B** | `simulator/`, `engine/`, Makefile targets, M1-B mutants, notes and evidence | Commits on the working branch | Rust toolchain install, first dependency resolution and one locked fetch (section 3.2) |
| **M1-C** | `engine/`, M1-C mutants, notes and evidence | Commits on the working branch | None |
| **M1-D** | Evidence, notes, review reports, defect fixes | Commits, plus one scratch branch for the owner exercise | None |

An update to `rustup` itself is not covered by any row. It needs its own approval.

### 2.4 Gate evidence

| Gate | The owner receives | The owner's approval records |
|---|---|---|
| **A** | Independence record, hand-versus-reference agreement, oracle agreement, harness self-tests, coverage check, freeze commit | Freeze commit SHA **and** the approval root digest (section 4.2) |
| **B** | Version and lockfile record, parser and generator results, mutants, measured memory, revised effort | Permission to start M1-C |
| **C** | All curated cases, properties and mutants passing | Permission to start M1-D |
| **D** | Full evidence package, independent audit, owner exercise | Acceptance of M1. M2 needs its own approval. |

## 3. Tools and dependencies

### 3.1 Pins

Versions were checked on 2026-12-30 against official sources (section 14). Nothing has been installed.

| Item | Pin | Notes |
|---|---|---|
| Rust | 1.101.0, `aarch64-apple-darwin` | Released 2026-12-24 |
| Go | 1.27.5 | Already installed, arm64 |
| Python | 3.14.11 at `/opt/homebrew/bin/python3.14` | Already installed |
| `sha2` | 0.11.3 | Runtime; needs Rust 1.88 |
| `serde`, `serde_json` | 1.0.230, 1.0.157 | Runtime; result output only |
| `proptest` | 1.12.0 | Tests only |

- `make versions` compares the actual Go, Python and Rust versions with these pins and fails on a difference. Homebrew can upgrade Go or Python; if it does, stop and ask the owner. Never substitute a version silently.
- **The current Rust install is not suitable.** It is version 1.62.0, an Intel build running under emulation. It cannot build the pinned `sha2`, and emulation would distort measurements.
- Deliberately not used: `clap` (two flags, and it exits 2 on usage errors), `chrono` (one fixed timestamp shape) and `thiserror` (hand-written errors are a learning goal).

### 3.2 Rust bootstrap (M1-B only, after authorization)

The first dependency step cannot be `cargo fetch --locked`, because no lockfile exists yet. The order is:

1. Run `rustup toolchain install 1.101.0-aarch64-apple-darwin --profile default --no-self-update`. Without the last flag, this command also tries to update `rustup`. If rustup 1.25.1 cannot install the toolchain, stop and ask.
2. Confirm that `rustup default` still reports the previous toolchain.
3. Smoke check: `rustc -vV` reports host `aarch64-apple-darwin` and release 1.101.0; `cargo`, `rustfmt` and `clippy` all run.
4. Create a minimal crate that Cargo can load. Cargo refuses a manifest with no target, so three files are needed before resolution:
   - `engine/Cargo.toml`: package `np-engine`, exact versions (`=x.y.z`), explicit features, and `[[bin]]` with `name = "np-eval"` and `path = "src/main.rs"`;
   - `engine/src/lib.rs`: a doc comment only;
   - `engine/src/main.rs`: prints "not implemented" to stderr and exits 4, with empty stdout.
5. **Online, the one resolution:** `generate-lockfile`.
6. Review `Cargo.lock`: every direct and transitive version and checksum. Record its hash and commit it.
7. **Online, the last network step:** `fetch --locked`.
8. **Offline, before any build:** review enabled features with `tree -e features` and licenses with `metadata`. Both read the fetched crates, so they cannot run earlier.
9. **Offline, from a clean checkout:** build, test, clippy and format check. A missing pin, component or cached crate must give a visible setup error.

| Step | Exact command, where `CARGO` is `cargo +1.101.0-aarch64-apple-darwin` | Network |
|---|---|---|
| 5 | `CARGO generate-lockfile --manifest-path engine/Cargo.toml` | Yes |
| 7 | `CARGO fetch --locked --manifest-path engine/Cargo.toml` | Yes |
| 8 | `CARGO tree -e features --locked --offline --manifest-path engine/Cargo.toml` | No |
| 8 | `CARGO metadata --format-version 1 --locked --offline --manifest-path engine/Cargo.toml` | No |
| 9 | `CARGO build --release --locked --offline --manifest-path engine/Cargo.toml` | No |
| 9 | `CARGO test --locked --offline --manifest-path engine/Cargo.toml` | No |
| 9 | `CARGO clippy --all-targets --locked --offline --manifest-path engine/Cargo.toml -- -D warnings` | No |
| 9 | `CARGO fmt --manifest-path engine/Cargo.toml --check` | No |

`cargo fmt` does not accept `--locked` or `--offline`, so it never gets them.

**Selecting the toolchain.** Every Rust command names it, inside and outside Make:

- The Makefile and `mutants.py` set `RUSTUP_TOOLCHAIN=1.101.0-aarch64-apple-darwin`.
- Direct commands and the owner exercise use `cargo +1.101.0-aarch64-apple-darwin ...`.
- There is no `rust-toolchain.toml`. Its `channel` format has no documented host field, so on this Mac it could select the Intel build.
- `Cargo.toml` sets `edition = "2024"` and `rust-version = "1.101"`, so a plain call to 1.62.0 fails visibly.

**Features.** Turn default features off for `sha2` and `proptest`, and enable only what the code uses. For `proptest`, the fork, timeout and bit-set features are not needed. Confirm the exact feature names from the published crate metadata at step 4 and the resolved set at step 8. `serde` needs `derive`. This is hygiene, not tuning; do not spend time optimizing it.

**Go.** `simulator/` has its own `go.mod` with no dependencies. Commands use `go -C simulator ...` with `GOTOOLCHAIN=local` and `GOPROXY=off`, so Go cannot download a different toolchain or module. B1 also creates a minimal `cmd/np-gen/main.go` that exits 4, because `go test ./...` and `go vet ./...` fail in a module with no packages.

## 4. File layout and the approval root

### 4.1 Layout

```text
.gitattributes                    tests/fixtures/** -text  (no newline conversion)
Makefile                          all commands in section 10
simulator/                        Go module networkpulse/simulator
  cmd/np-gen/main.go              wiring and exit codes
  internal/cli/args.go            strict argument parser
  internal/gen/config.go          validation, bounds, node IDs, time grid
  internal/gen/hash.go            H(field), event ID, payload hash
  internal/gen/encode.go          canonical JSONL and manifest bytes
  internal/publish/publish.go     no-overwrite file publishing
engine/                           one Rust crate: np-engine
  Cargo.toml  Cargo.lock
  src/lib.rs  src/main.rs         library; thin np-eval binary; both forbid unsafe code
  src/cli.rs                      argument parsing, exit codes
  src/source.rs                   trait that opens the manifest and input
  src/limits.rs                   every cap as a named constant
  src/scan.rs                     byte-level JSON scanner
  src/time.rs                     timestamp parse, format, bounds
  src/domain.rs                   Identifier, Count, EventId and similar types
  src/digest.rs                   event ID, payload hash, file hash
  src/framing.rs                  line framing and input caps
  src/record.rs                   row validation and reason precedence
  src/manifest.rs                 E01 phases and semantic checks
  src/reconcile.rs                grouping, dispositions, status
  src/aggregate.rs                windows, sums, ranks
  src/result.rs                   normative output types
  src/error.rs                    RunError
  examples/parse_profile.rs       parser-only memory measurement (Gate B)
  tests/                          integration and property tests
tests/reference/                  oracle.py, refgen.py, test_*.py, HAND_CALCULATIONS.md
tests/harness/                    INTERFACE.md, run.py, compare.py, recipes.py,
                                  mutants.py, test_*.py
tests/fixtures/golden/            golden-gen-v1 (unchanged), golden-gen-v2
tests/fixtures/curated/<case>/    case.json, input.jsonl, manifest.json, expected.json
tests/fixtures/controls/<case>/   tampered files for harness_rejection cases
tests/approved/                   FINGERPRINTS.sha256, RECIPE_FINGERPRINTS.json,
                                  namespace_bindings.json, COVERAGE.json
tests/mutants/{harness,go,rust}/  one patch per mutant, plus one map.json in each folder
docs/learning/                    M1 notes and owner exercise
docs/reviews/m1-impl/             gate records, evidence, audit reports
```

- The `contracts/` folder in the Spec's candidate layout is not needed; the contract is the approved documents.
- `.gitignore` ignores folders named `bin/` and `coverage/`, so neither name is used.
- `unsafe` is forbidden for the library **and** the binary, through `[lints.rust] unsafe_code = "forbid"` in `Cargo.toml`.

### 4.2 The approval root (R01)

**Problem.** `certified=true` only means that an input matches the manifest supplied with it. A checksum table in the working folder is no better if someone can edit the fixture and the table together.

**Two kinds of fingerprint:**

| File | Covers | Checked by |
|---|---|---|
| `FINGERPRINTS.sha256` | Files that exist in a clean checkout: Spec, VPlan, Errata, both goldens, every file in `curated/` and `controls/`, `HAND_CALCULATIONS.md`, `refgen.py`, `oracle.py`, `run.py`, `compare.py`, `recipes.py`, `INTERFACE.md`, the `test_*.py` files beside them, `tests/mutants/harness/` (patches and `map.json`), and the other three files in `tests/approved/` | `shasum -a 256 -c` |
| `RECIPE_FINGERPRINTS.json` | Files built in scratch, keyed by case and logical name (`input`, `manifest`, `expected`), with SHA-256 and byte size. A generator recipe such as V01-07 pins its two output files the same way. A large result also has `expected_canonical`, the hash of the canonical form (10.2). A file that must not exist is recorded as `"absent": true`, never with a made-up hash. | `run.py`, one recipe at a time |

**The root.** The approval root is the SHA-256 of `FINGERPRINTS.sha256` itself. That one digest covers every other approved file.

- The owner records the root digest and freeze commit in the Gate A approval on Linear. That record is outside the working tree.
- It is not circular: `FINGERPRINTS.sha256` does not list itself, and neither value is stored in the freeze commit.
- Every acceptance command needs `APPROVED_ROOT=<digest>`. There is **no default**, and the harness never reads the digest from a repository file. A missing value is a setup failure.
- `docs/reviews/m1-impl/GATE_A.md` repeats the values for convenience. It is not a trust source.

**Full preflight** runs at every acceptance entry point (`verify-approved`, `verify`, `verify-limits`, `mutants`):

1. Require `APPROVED_ROOT`. Missing or empty is `SETUP`.
2. Hash `FINGERPRINTS.sha256` and compare it with `APPROVED_ROOT`. A difference is `APPROVAL_ROOT`.
3. Check every listed file, **and** reject any unlisted file under `tests/fixtures/` or `tests/approved/`, other than the table itself. Either fault is `FINGERPRINT`.
4. Only then read a case, the namespace catalog or an expected result.

`run.py preflight` does all four steps, and `run.py` repeats them whenever it starts an acceptance run. Two plain shell commands (section 10.1) run first. They check the root and the listed files, including `run.py` itself, without trusting harness code. They do not notice unlisted files, so **they are a diagnostic and never an acceptance check by themselves**.

**Tampered fixtures are pinned too.** Files in `controls/` are listed, so nobody can change a control unnoticed. Each control keeps two expectations apart in `case.json`:

| Field | Meaning |
|---|---|
| `expected_rejection` | The one stage at which the harness must reject the control |
| `expected.json` | The control's **own** correct evaluator result. It is used when the evaluator runs alone, and when a mutant skips the rejecting check. It is never golden v1's result. |

After preflight, each case is checked against one fingerprint entry. By default that is the case's own entry. The two controls differ on purpose:

| Control | Compared with | Result |
|---|---|---|
| V01-09 | The **original golden v1** input and manifest fingerprints | Rejected at `FINGERPRINT` |
| V01-10 | Its **own** pinned fingerprints, which pass; then its tuple against the original `golden-gen-v1` entry in `namespace_bindings.json` | Rejected at `NAMESPACE_BINDING` |

**Changing anything under the root** needs a new owner approval with a new digest and a stated reason. This includes fixes to the harness or oracle, and the harness mutants M01–M04. `mutants.py` and `tests/mutants/{go,rust}/` are outside the root because later checkpoints add to them. They cannot change an expected result: each Go or Rust map entry names a frozen case or an exact test, and its correct value must equal the frozen one.

**Before the freeze** there is no approved root. Gate A work passes a **provisional root**, computed from the candidate table, as controlled test input. Its evidence is labelled `provisional`, never approved. After the owner records the digest, the same commands run again with it.

**Limit of this design.** It detects changed files. It cannot stop someone with full access from running different code and claiming otherwise, so the audit reruns the checks from a clean checkout.

## 5. Independence (R06)

### 5.1 Roles

| Role | Who | Produces |
|---|---|---|
| Oracle author | Codex, fresh session | All of M1-A |
| Production author | Claude Code | `simulator/`, `engine/`, Go and Rust mutant patches |
| Auditor | Antigravity | Gate A audit, then the M1-D code review |
| Approver | Owner | Every gate |

### 5.2 Reading rules

| | Oracle author (M1-A) | Production author (M1-B onward) |
|---|---|---|
| **May read** | Spec, VPlan, Errata, golden v1, `AGENTS.md`, and the M1-A task brief | Spec, VPlan, Errata, this plan, `HAND_CALCULATIONS.md`, frozen fixtures and expected results, `INTERFACE.md`, harness output |
| **Must not read** | Anything under `docs/reviews/`, any production source or output, any scratch evaluator, any review-proposed golden v2 value, any Claude Code session | `oracle.py`, `refgen.py`, `tests/reference/test_*.py`, `recipes.py`; no copying from them. The harness is used as a black box through `INTERFACE.md`. |

- **M1-A task brief.** The owner approves the exported text of a short brief taken only from the approved plan:

  | Included | Extent |
  |---|---|
  | Sections 4, 5, 6, 9, 10 and 12 | Without the `simulator/` and `engine/` source file lists in 4.1 |
  | Section 3.1 | Only the version pins used in M1-A: Python and Go |
  | Section 7.3 | Only the E01 phase table, with its approved 4a / 4d (PI-1) split |
  | Section 7.5 | Only flag names, argument grammar and exit codes |

  It leaves out everything else in sections 3, 7 and 8: Rust and Go implementation details, parser and memory design, and publishing internals. Review reports, any scratch evaluator, and production source or output are never included.
- **Known contamination.** An earlier Claude Code session wrote a scratch evaluator and proposed golden v2 hashes. `docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md` contains those hashes. Neither may be used as input or as a target. The scratch evaluator must not be used as a test oracle for production either.
- **Same agent, different session.** Codex also reviewed the specification and this plan. The oracle session must be new and must not resume or import those sessions.

### 5.3 Making separation practical

1. Before M1-A, export only the allowlisted files from the approved commit into a separate folder with `git archive`. The oracle session works there, and its output is copied into the repository for commit.
2. The production session works in a checkout and does not open the barred files. The harness runs the oracle as a separate process, never as an import.
3. Both sessions record which files they opened. `docs/reviews/m1-impl/INDEPENDENCE.md` holds the records.

**Honest limit.** Both sessions run on one Mac under one user account, so these are working rules with a record, not technical isolation. A fresh session is not proof of independence. The evidence must say so.

### 5.4 Two derivations, not one repeated

Hashing the same generated preimages twice would only prove that SHA-256 works. Golden v2 is therefore derived twice from the Spec:

1. **By hand (A2):** write out node order, source sequences, times, every `np-gen-v1|...` preimage, event IDs, payload strings, expected rows, sort order and metrics from the Spec text. Compute hashes with OpenSSL and integers with `bc`. Commit this **before** `refgen.py` exists.
2. **By program (A3, A4):** `refgen.py` builds the same files from the Spec.
3. Compare the two and record the agreement **before** the freeze.

### 5.5 Disagreements

1. Reduce the disagreement to the smallest input.
2. Identify the governing clause, and work out the answer by hand from that clause.
3. If production is wrong, fix production.
4. If the oracle is wrong, the oracle author fixes it from a checkout of the freeze commit, using only the clause and the hand-worked counterexample. They must not see the production diff or be told "the output should be X".
5. If the contract is unclear, stop and ask the owner.

An oracle or fixture change needs a new approval root. Production output is never a reason to change an expected result.

## 6. M1-A: reference and fixtures

### 6.1 Tasks

All tasks belong to the oracle author. The order follows the dependencies, not the numbers.

| Task | Needs | Output | Done when |
|---|---|---|---|
| **A1** | Entry checklist | Folders, `.gitattributes`, Makefile with the Gate A targets (10.1), `/build/` appended to `.gitignore` | Existing ignore rules unchanged; golden v1 hashes unchanged |
| **A2** | A1 | `HAND_CALCULATIONS.md` | Covers 6.2; committed before any Python file |
| **A3** | A2 | `refgen.py`, with `np-gen`'s flags except `--base-now` | Reproduces golden v1 bytes and all four generator vectors |
| **A4** | A2, A3 | Golden v2 | Agrees with the hand derivation byte for byte (6.3) |
| **A5** | A2, A4, **A6a** | `oracle.py`, with the same two flags, output and exit codes as `np-eval` | Matches both goldens and every hand value |
| **A7a** | A1 | `INTERFACE.md`, `run.py` with the resource monitor (10.2), `compare.py`, self-tests, and the M01–M04 patches with their `map.json` | Every self-test in 6.6 passes, except coverage and entry points (A8a, A7c) |
| **A6a** | A2, A4, A7a | Curated cases and controls | Inputs, manifests and expected results written from the Spec and committed **before** work on `oracle.py` starts |
| **A6b** | A5, A6a | Agreement record | The oracle agrees with every expected result; each disagreement is resolved through 5.5 and recorded |
| **A7b** | A3, A5, A7a | `recipes.py` | Each recipe builds identical bytes twice |
| **A8a** | A4, A6b, A7b | The four files in `tests/approved/`, with recipe hashes and coverage entries | With the provisional root: full preflight passes, V01-09 to V01-12 reject at their named stages, and the coverage and entry-point self-tests pass, except those that call `mutants` (A7c) |
| **A7c** | A7a, A8a | `mutants.py` | M01–M04 caught as in 9.4; the `mutants` entry-point self-tests pass; `coverage-check GATE=A` passes in full |
| **A8b** | A7c, A8a | Freeze commit | Everything in 6.7 passes |
| **Gate A** | A8b, Antigravity audit | Freeze commit and root digest | Owner approval recorded. **No production code before this.** |

**Commits in M1-A:** A1; A2; A3 with A4; A7a; A6a; A5 with A6b; A7b; A8a with A7c; freeze (A8b). Each is local.

### 6.2 What the hand calculations must cover

- VPlan §3 values, the rank table, and the nested populations.
- Golden v2 in full (5.4).
- **Lexical and precedence examples, not only arithmetic:** the CR hold-back rule, one example for each adjacent pair of row reasons, each E01 phase boundary, and the PI-1 controls.
- The difference between physical attempts and canonical observations in a duplicate and a conflict.

### 6.3 Golden v2 (E04)

Use the Errata's recommended candidate: namespace `golden-gen-v2`, seed 42, 2 nodes × 3 observations, 10-second interval, base `2026-01-01T12:00:00.000000Z`, `region-1`/`core`, 20-second windows over [12:00:00, 12:00:40).

Confirm all of these before freezing:

- both null and non-null latency samples;
- at least two buckets with data;
- sorted `event_id` order differs from delivery order.

If the candidate fails one, stop and ask the owner for a different namespace or seed. `golden-gen-v2.expected.json` is written from the hand derivation first and then confirmed by the oracle.

### 6.4 Case modes (R03)

Every `case.json` names exactly one mode. A mode decides which checks apply, so a test cannot pass because an unrelated generic check failed.

| Mode | Used for | Passes only when |
|---|---|---|
| `evaluator_result` | Any run that yields a normative result, including `run_error` | Exit code matches, stdout parses strictly, and the whole result equals `expected.json` |
| `generator_output` | `np-gen` success | Exit 0, and both files equal the frozen bytes, or the frozen SHA-256 **and** byte size for a recipe. Stdout is not parsed. |
| `cli_non_result` | Usage and configuration errors, and failed stdout | Exit is **exactly** 4 through normal termination, and stderr is sanitized. Usage and configuration: stdout empty, stderr non-empty, no output file published. Failed stdout: the harness finds no accepted result; partial stdout is allowed, and stderr may be empty. |
| `harness_rejection` | Tampered fixtures | The harness rejects at the **named stage**. If the case says so, the evaluator is also run directly and must certify the pair. |

`generator_output` is added to the three modes in the review because V01 requires exact generator bytes, and `np-gen` does not produce a normative result.

**Rejection stages**, in order: `APPROVAL_ROOT`, `FINGERPRINT`, `NAMESPACE_BINDING`, `SETUP`, `RESOURCE_BUDGET`, `PROCESS`, `RESULT_SYNTAX`, `RESULT_MISMATCH`. The exception is `SETUP`, which can be reported at any step, for example for a missing root.

- A signal, a crash, a timeout, exit 101 or a `SETUP` failure is never a pass in any mode.
- **Missing-file cases** use `evaluator_result`. The recipe leaves the path missing on purpose, the fingerprint entry says `absent`, and the harness confirms it is absent before running. The expected result is the exact `MANIFEST_IO` or `INPUT_IO` object.
- **Sanitized** means stderr contains no argument value, path, or payload text. Each usage case includes a unique marker string that must not appear. Each failed-stdout case has two: one in the folder name of the manifest and input paths, and one in a payload value. Neither may appear.

### 6.5 Checks for one case

1. Full preflight (4.2), once per run.
2. Compare the case's files with its fingerprint entry (4.2). For a recipe: build it, then check its hashes and sizes before use.
3. For a normal profile, compare the typed tuple in Spec §1 with `namespace_bindings.json`. Cases whose manifest is meant to be rejected record `"namespace_check": "not_applicable"` and why; that choice is frozen too.
4. Run the program, with stdout and stderr written to capped files (section 10.2), and check for normal termination.
5. Branch on the case's mode. An unknown or missing mode is `SETUP`.

| Mode | Step 5 |
|---|---|
| `evaluator_result` | Check the exit code, parse stdout strictly, compare the whole result |
| `generator_output` | Check exit 0, then the two output files. Never look for evaluator JSON. |
| `cli_non_result` | Check exit 4, stdout and stderr as in 6.4. Never require evaluator JSON. |
| `harness_rejection` | Steps 1–3 must stop at `expected_rejection`. Any other stage, or acceptance, fails the case. The evaluator-alone run, where required, is a separate `evaluator_result` check against the control's own `expected.json`. |

`run.py` reports each case's outcome as `accepted` or `rejected:<STAGE>`, separately from whether the test passed. Mutant detectors read that outcome. `INTERFACE.md` documents the modes, the outcomes, the canonical result form (10.2), and the hash and size checks for generator recipes.

**Strict parsing** rejects: a byte-order mark, invalid UTF-8, lone surrogates, duplicate decoded keys, floats and exponents, `NaN` and `Infinity`, trailing content, and more than one value.

**Strict comparison** requires `type(a) is type(b)` at every level, because Python treats `True == 1` as true. It also requires the same key sets, array order and values.

### 6.6 Harness self-tests

They use small stub programs in place of the evaluator, so they run at Gate A.

| Group | Must be rejected | Stage |
|---|---|---|
| Types and shape | `true` for `1`; a number for a string; a float; an extra key; a missing key; an unsorted array | `RESULT_SYNTAX` or `RESULT_MISMATCH`, as named per test |
| Syntax | BOM; `NaN`; duplicate decoded key; lone surrogate; trailing content; truncated JSON | `RESULT_SYNTAX` |
| Process | Correct JSON with the wrong exit code; crash; signal; timeout | `PROCESS` |
| Non-results | Usage stub that prints JSON; usage stub that exits 2; usage stub that echoes the marker | `PROCESS` |
| Failed stdout | Stub that exits 4 but echoes the path marker; the same with the payload marker; exits 0; ends by signal | `PROCESS` |
| Mode branch | Generator stub with one changed byte in one file; generator stub that prints valid evaluator JSON but writes no files; unknown mode | `RESULT_MISMATCH`; `RESULT_MISMATCH`; `SETUP` |
| Resources | With small test limits: a stub whose scratch file keeps growing; two overlapping stubs whose memory passes the limit only together | `RESOURCE_BUDGET`; the monitor stops the stubs and deletes their scratch |
| Approval | Edited `expected.json`; edited `expected.json` plus a matching edit to `FINGERPRINTS.sha256`; edited namespace catalog; unlisted extra fixture; missing `APPROVED_ROOT` | `FINGERPRINT`; `APPROVAL_ROOT`; `FINGERPRINT`; `FINGERPRINT`; `SETUP` |
| Coverage | One required variant removed while its parent V label remains | Coverage check names the missing ID |

| Entry points | `verify-approved`, `verify`, `verify-limits` and `mutants`, each called through Make: once without `APPROVED_ROOT`, once with an unlisted fixture (V01-14, V01-15) | `SETUP`; `FINGERPRINT` |

Each group also has an unmodified control that passes. For the entry points that control is `verify-approved`, which the other three run first. Approval and entry-point tests run on scratch copies with a test root, never on the real files, and the test root is never reported as approved.

### 6.7 Before the freeze

Gate A needs no production program. Section 9.1 says what evidence each kind of row has at this gate.

- The oracle, run through the harness as the program under test, reproduces every `expected.json` and recipe result.
- `refgen.py`, run the same way, reproduces every `generator_output` case.
- Stubs exercise the `cli_non_result` checks.
- V01-09 to V01-12, V01-14 and V01-15 reject at their named stages, with a provisional or test root.
- `COVERAGE.json` contains one entry for every row and variant in section 9. Each `H`, `G`, `N` and `X` row resolves to a real case or labelled row. Each `R` and `T` row has its exact test name and assertion.
- Every production run is listed as `deferred` with its gate. None is reported as run or passed.
- Large recipes have been built and evaluated within the limits in 10.2, or the owner has recorded a disposition for each one that was not.
- The Antigravity audit has checked the independence record, the hand derivation and the coverage list.

### 6.8 Traps for the Python author

- `json.loads` accepts `NaN` and lone surrogates and keeps the last duplicate key, so the oracle needs its own strict scanner.
- Python refuses to convert integers above 4,300 digits by default. Compare the digit count before calling `int()`.
- Read files as bytes, never in text mode.
- With `-I`, Python does not add a script's own folder to the import path. `run.py` must add its folder explicitly. `unittest discover -s` does this by itself. Both behaviors were checked on this Mac.
- Use compiled patterns and slices rather than one Python step per byte, or the largest cases will be very slow.

## 7. M1-B: generator and parser

### 7.1 Tasks

Entry: Gate A approval with its root digest, plus separate M1-B authorization.

| Task | Needs | Work | Main checks |
|---|---|---|---|
| **B1** | Entry | Rust bootstrap (3.2) with the minimal crate; Go module with the minimal command; Rust and Go Make targets | Versions, host, lockfile hash, features and licenses recorded |
| **B2** | B1 | Go config validation, H(field), node and time grid | Four vectors; node order; bounds and overflow |
| **B3** | B2 | Go encoders, strict arguments, publishing | V01 `G` rows; section 7.5 tests |
| **B4** | B1 | Rust `scan`, `time`, `domain`, `digest` | V02 and V05 values; scanner tests |
| **B5** | B4 | Rust `framing`, `source` | V04; caps; counting reader; V16-05/framing |
| **B6** | B4, B5 | Rust `record` | Every V03 row: digest, reason and typed values |
| **B7** | B4, B5 | Rust `manifest` | V18, E01 and PI-1 rows; opener test |
| **B8** | B5–B7 | `np-eval` CLI, plus `result` for `run_error` output | E05; `run_error` cases end to end |
| **B9** | B3, B6–B8 | Generator, parser and CLI mutants | Rows marked B in 9.4 |
| **B10** | B5–B7 | `parse_profile` and memory measurements | Section 7.4 |
| **Gate B** | B1–B10 | Evidence and new effort estimate | Owner approval before M1-C |

At Gate B, a valid snapshot cannot be evaluated yet. Until C5, `np-eval` handles that path by exiting 4 with a plain "not implemented" message and empty stdout. It must never print a made-up result.

### 7.2 Why a hand-written scanner

General JSON libraries do not directly give the behavior the contract needs: depth 32, first fault in byte order, decoded duplicate keys at any depth, and exact number text. A full JSON tree is also too large. About 67 million tiny values fit in 128 MiB; at 32 bytes per node that is about 2 GiB, and growing the vector can briefly need far more.

The scanner stays small. It is not a general JSON library:

- one shared lexical walker over a byte slice, which yields tokens as spans (offset and length);
- no JSON tree, no number conversion, and no public API outside the crate;
- `serde_json` appears in tests only, to cross-check documents where both must agree.

### 7.3 Manifest phases (R04, R07)

**Reading.** Read at most 134,217,729 bytes. The extra byte proves the cap was passed: stop and return `RESOURCE_LIMIT` with null hashes. A read error before that is `MANIFEST_IO` with null hashes. Only a successful end of file sets `manifest_sha256`.

**Then run these phases in order. The first failing phase decides the reason.**

| Phase | E01 step | Check | Failure |
|---|---|---|---|
| **1. Lexical** | 2 | Syntax, UTF-8, escapes, surrogate pairs and depth, all **inline in byte order** | Depth 33 → `RESOURCE_LIMIT`; any other fault → `MANIFEST_INVALID` |
| **2. Duplicates** | 2 | Decoded duplicate keys in any object | `MANIFEST_INVALID` |
| **3. Root and lengths** | 3 | Object root. Then match **decoded** top-level key names, and check **both** arrays independently, whatever their siblings look like | Non-object → `MANIFEST_INVALID`; length over 100,000 → `RESOURCE_LIMIT` |
| **4a. Shape and single values** | 4 | Required and unknown keys, JSON types, each scalar on its own, and nullability set by `profile` | `MANIFEST_INVALID` |
| **4b. Window range** | 4 | `start < end`, and both aligned to `window_us` | `MANIFEST_INVALID` |
| **4c. Window count** | 4 | At most 100,000 windows | `RESOURCE_LIMIT` |
| **4d. Meaning across fields** | 4 | Everything that relates two or more values | `MANIFEST_INVALID` |

**The 4a / 4d boundary (PI-1).** 4a looks at one value at a time, plus the null-or-not rule for the three profile fields (`generator_version`, `seed`, `base_time`) and `generator_config`. 4d has everything else:

| 4a | 4d |
|---|---|
| `node_count` and `observations_per_node` each 1..100000 | Their product at most 100,000 |
| `packets_sent` and `packets_lost` each in range | `packets_lost <= packets_sent` |
| `observed_at` and `interval_us` each in range | Interval start inside the event domain and the window range |
| A hash is 64 lowercase hex digits | Recomputed `event_id` and `payload_hash` match; item ID equals embedded ID |
| `dataset_id` is a valid identifier | Embedded `dataset_id` equals the manifest's |
| `delivery_index` is canonical and 0..99999 | Indices unique and complete; IDs unique |
| `expected_disposition` and `expected_reason` use known values; `event_id` is a hash or null | Reason and ID agree with the disposition; VALID, DUPLICATE and CONFLICT planning rules |
| | Normal-profile grid: counts, node IDs, sequences, times, region and domain |

The disposition row applies the approved PI-1 rule to a case the Errata does not name individually: E01 places planned-attempt consistency after the window count. It only matters when the same manifest also has too many windows.

**A window-count trap:** compute the count with checked arithmetic after 4b. Never allocate the bucket list before 4c.

**Row precedence is separate.** Rows use the eight reasons in Spec §2. A row at depth 33 is `INVALID_JSON`, not a run error. A row has a 65,536-byte cap, so the same walker handles it with small reused buffers.

### 7.4 Memory design and measurement (R07)

**Duplicate keys in bounded memory.** Phase 2 does not copy keys into hash sets:

- Keep one vector of 8-byte key spans for all objects that are currently open. Each open object owns the tail segment of that vector.
- When an object closes, sort its segment **in place** with `sort_unstable_by` on decoded key bytes, compare neighbors, then truncate the segment. The unstable sort allocates no workspace; a stable sort could need a second buffer. Closed siblings therefore keep nothing.
- Compare escaped keys by decoding them on the fly, without allocating a string.

The smallest object member takes 5 bytes (`"":0,`), so 128 MiB holds at most about 27 million keys. Their spans need about 205 MiB, or about 384 MiB while the vector doubles.

**Everything that is live at once**, by calculation:

| Moment | Live allocations | Total |
|---|---|---|
| Phase 2, dense malformed manifest, while the vector doubles | Raw buffer 128 MiB + old and new span vectors 384 MiB + sort workspace 0 | About 512 MiB |
| Phase 4, largest legal manifest | Raw buffer about 94 MiB + typed lists about 55 MiB + ID index about 10 MiB | About 160 MiB |

The raw buffer is reserved once from the file's reported size, up to the cap plus one byte, so that reading does not double it. The reported size is only a hint; the byte cap is still checked while reading. These are calculations, not measurements. They introduce no extra limit on the wire format.

**Other rules:**

| Data | Bound |
|---|---|
| Manifest bytes | Held once, and dropped before the input is opened |
| Long strings and numbers | Strings are decoded only up to the field's limit (64 bytes for an identifier), then rejected. Numbers are compared as spans. |
| Hashes | Stored as 32 bytes, not 64-character strings |
| Typed lists | Allocated only after phase 3 has proved at most 100,000 entries |
| Input | One reused 64 KiB line buffer; an oversized line is hashed without being stored |
| Result | Written through a buffered writer, never built as one string |

**Gate B measurements.** The aggregator does not exist yet, so `parse_profile` runs only reading, parsing and framing. Run each under `/usr/bin/time -l`:

1. Dense malformed manifest near 128 MiB: one object with as many short distinct keys as fit.
2. Largest legal manifest: 100,000 logical entries and 100,000 attempts, with 64-character identifiers. By calculation this is about 94 MiB for a normal profile, so it fits under the cap.
3. Small valid manifest padded to exactly 128 MiB.
4. 256 MiB input without a newline.

If any peak exceeds 2 GiB, stop and review the design before M1-C. That is half the approved 4 GiB ceiling, and leaves room for the harness. It is a warning level, not a new contract limit.

### 7.5 Command lines (R08)

```text
np-gen  --dataset-id ID --seed N (--base-time TS | --base-now)
        --node-count N --observations-per-node N --interval-us N
        --region ID --network-domain ID
        --window-us N --window-start TS --window-end TS
        --out-input PATH --out-manifest PATH

np-eval --manifest PATH --input PATH
```

| Exit | `np-eval` | `np-gen` |
|---:|---|---|
| 0 | complete | both files published |
| 2 | conflicted | not used |
| 3 | incomplete | not used |
| 4 | run_error, usage error or output failure | any failure |

**One strict argument policy for both programs.** Each has a small hand-written parser. Go's `flag` package is not used: even with `ContinueOnError` it accepts repeated flags, hexadecimal and octal numbers, signs and underscores, and ignores trailing arguments.

- Only the form `--name value` is accepted. `--name=value`, `-name`, `--help` and `--` are unknown arguments.
- `--base-now` is the one exception: it is a switch and takes no value. The token after it is read as the next flag.
- The token after a value flag is always its value, even if it starts with `--`. This keeps legal identifiers such as `--x` usable, and `--seed --base-now` fails because `--base-now` is not a number.
- These are usage errors: a repeated, unknown or missing flag; a flag with no value; any positional argument; both or neither of `--base-time` and `--base-now`.
- Integers must match `0|[1-9][0-9]*` and be in range. `+1`, `-0`, `010`, `0x10`, `1_000` and `1.0` are errors.
- Rust reads arguments as OS strings, so a path that is not UTF-8 cannot cause a panic.
- Stderr names the flag from a fixed list and the kind of problem. It never repeats a supplied value.
- `np-eval` prints nothing to stdout on a usage error (E05).

**Publishing two files without overwriting.** `os.Rename` can replace an existing file, so it is not used:

1. Validate all configuration and build both outputs. Reject equal paths, and reject paths that resolve to the same parent folder and file name.
2. Create each temporary file with exclusive creation in its target's own folder. Write it, then check the write and close results.
3. Publish the input with `os.Link(temp, target)`, then the manifest the same way. A hard link fails if the target exists, even if it appeared a moment ago.
4. If either link fails, clean up first, in this order: remove the first target, only if this run created it and it is still the same file as our temporary; then remove both temporary files. Then return the error, and `main` exits 4. The publishing code never exits the process itself, because that would skip the cleanup.
5. On success, remove both temporary files.

- Existing bytes are never changed. On a case-insensitive disk, names that differ only by case fail at step 3, which is safe.
- If the disk does not support hard links, exit 4. Do not fall back to rename.
- **This is not one atomic operation.** Exit 0 is the only signal that the pair is complete. A kill or power loss can leave a temporary file, or an input without its manifest. The manifest is published last so that a lone manifest is not a normal result.

**Tests for B3:** existing target for each output; target created between validation and publishing (injected); equal, relative-versus-absolute and symlinked-parent aliases; second publish fails (injected): exit 4, first target and both temporary files gone; the same failure after another process replaced the first target (injected): the replacement is kept; existing bytes unchanged; no leftovers after an ordinary failure.

**`--base-now`** resolves the clock once to a microsecond and prints it to stderr. The manifest still says `mode: "fixed"`. Tests inject a fixed clock.

### 7.6 Details that are easy to get wrong

- **CR handling:** hold back one CR until the next byte is known. Drop it only if LF follows; otherwise it counts toward length and hash. For CR CR LF, the first CR stays in the content.
- **Long lines:** keep hashing after 65,536 bytes without storing the rest.
- **Input caps:** stop on the first byte past 256 MiB, or the first byte of record 100,001, even if that byte is only LF. Set `input_sha256` to null in both cases.
- **"Stop reading" and buffers:** after the byte that proves a cap is seen, make no further `read` call. Bytes already in the buffer may be there, but they are not parsed or hashed.
- **Huge integers:** compare digit count, then digits. Never convert first.
- **Go JSON:** write strings and numbers directly, so key order and bytes are explicit.
- **Output:** handle errors from both `write_all` and `flush`. Never use `println!`, which panics on failure.

## 8. M1-C: reconciliation and aggregation

| Task | Needs | Work | Main checks |
|---|---|---|---|
| **C1** | Gate B | Group valid attempts by ID across the whole file; assign dispositions | V02, V06, E02 |
| **C2** | C1 | Compare attempts and logical sets in both directions | V07 |
| **C3** | C2 | Status priority and certification | V08, V13 |
| **C4** | C1 | Windows, checked `i128` sums, exact ratios, nearest rank | V09–V13 |
| **C5** | C3, C4 | Full normative output; remove the "not implemented" path | Both goldens end to end |
| **C6** | C5 | Property tests | V14 |
| **C7** | C5 | Reconciliation and aggregation mutants | Rows marked C in 9.4 |
| **Gate C** | C1–C7 | All `H` cases except large ones pass | Owner approval before M1-D |

**Property tests (`proptest`), with bounded sizes:**

- Reordering attempts, with a remapped manifest, keeps the same aggregates.
- Read size and processing segment size never change the result.
- Fine-window sums equal coarse-window sums; coarse ratios come from summed parts and coarse percentiles from pooled samples.
- Nearest rank matches a simple counting definition.
- The scanner never panics on arbitrary bytes.

**Replay:** commit the regression files `proptest` writes, print the seed on failure, and record the seed for the evidence run. At B1, confirm the exact seed setting for 1.12.0 and prove once, with a deliberately failing property on a scratch copy, that a recorded seed reproduces the failure.

**Arithmetic:** use `checked_add` and `checked_mul` on `i128`, and set `overflow-checks = true` in the release profile. Real input cannot overflow `i128`, so a unit test starts an accumulator near its maximum and expects `ARITHMETIC_ERROR`. A second test checks that this error maps to exit 4 with both file hashes kept.

## 9. Verification matrix (R02)

### 9.1 How to read it

Each row is one mandatory subcase. A V or E label is never credited by itself.

| Column | Meaning |
|---|---|
| **ID** | Stable name, used in `COVERAGE.json` |
| **Case** | Fixture or test. `case#label` is one labelled row inside a shared snapshot. |
| **Kind** | `H` evaluator result, `G` generator output, `N` CLI non-result, `X` harness rejection, `R` Rust test, `T` Go test, `O` evidence reviewed by a person |
| **Gate** | First gate where it must pass on **production** code. For harness-only `X` rows and `O` rows, the gate where the evidence is due. `A, C` means a reference run at A and a production run at C. |

**What Gate A holds for each kind.** `COVERAGE.json` records four things for each entry: its frozen definition and assertion, its Gate A evidence type, its production gate, and its mode or exact test name.

| Kind | Frozen at Gate A | Run at Gate A | Evidence type | Deferred to the row's gate |
|---|---|---|---|---|
| `H` | Files or recipe, expected result | `oracle.py` as the program under test | `reference` | `np-eval` run |
| `G` | Arguments, expected files | `refgen.py` as the program under test. E04-03 is definition only, because it needs the Go mutant. | `refgen` | `np-gen` run |
| `N` | Command, mode, markers, assertion | Stubs with correct and faulty behavior | `stub` | Real process run |
| `X` | Control files and named stage | The harness, with the oracle where a case needs an evaluator, and a provisional or test root | `harness` | V01-09 and V01-10 again with `np-eval` at C |
| `R`, `T` | Exact test name and assertion | Nothing | `deferred` | Rust or Go test |
| `O` | What the record must show | Rows due at A only | `record` or `deferred` | Reviewed record |

A row marked `H, R` has one entry for each kind.

**Result shorthand.** Every `H` row compares the whole result object, not just the parts named.

| Code | Meaning |
|---|---|
| `OK0` | complete, certified, aggregates present, exit 0 |
| `INC3` | incomplete, not certified, aggregates null, exit 3 |
| `CON2` | conflicted, not certified, aggregates null, exit 2 |
| `RE4(reason; M, I)` | run_error, not certified, reconciliation and aggregates null, exit 4. M and I say whether the manifest and input hashes are `full` or `null`. `dataset_id` is null unless the manifest was accepted. |

**Variants are counted one by one.** When a row lists several cases, labels or variants, each gets its own entry in `COVERAGE.json`, such as `V18-10/gap` and `V18-10/duplicate`. "Missing and unknown in each" means one entry for every combination.

**Coverage check.** `run.py coverage --gate A|B|C|D` fails, naming the ID, when a definition is missing at any gate, or when a row due by that gate has no case, no labelled row, or no passing named test. At Gate A it also requires the evidence in the table above, and lists production runs as `deferred`, never as passed. Removing a row from `COVERAGE.json` changes the approval root. Rust and Go results are read from test output by exact test name, so a deleted or ignored test is a failure.

At Gate B, before the full evaluator exists, Rust tests read the frozen `expected.json` and compare each row's digest and reason. Gate C compares the whole result.

Shared snapshots keep the file count down: one planned-INVALID snapshot can hold many bad rows and still be `OK0`, because each row's exact reason is planned and compared.

### 9.2 Matrix

**V01: generation, namespaces and acceptance**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V01-01 | `gen-golden-v1` | G | B | Both files equal golden v1 bytes; no `ingested_at` |
| V01-02 | `gen-golden-v2` | G | B | Both files equal golden v2 bytes |
| V01-03 | `gen-repeat` | G | B | Two runs with the same arguments give identical files |
| V01-04 | `base_now_replay` | T | B | Fixed clock with `--base-now`, then `--base-time` with the recorded base: identical bytes, `mode` is `fixed` |
| V01-05 | `vectors` | T | B | All four generator vectors, seeds 0 and 42, all fields |
| V01-06 | `gen-namespace-only` | G | B | Only `dataset_id` differs from golden v2: every event ID differs, every generated measure is equal |
| V01-07 | `gen-node-10000` (recipe) | G | B | `node-9999` is followed by `node-10000`; exact file hashes |
| V01-08 | `golden-v1`, `golden-v2` | H | C | `OK0` |
| V01-09 | `pair-replaced` | X | A, C | Same namespace tuple as golden v1, one measure changed, all hashes consistent. Evaluator alone: `OK0`, equal to its own `expected.json`. Harness, against the **original golden v1** fingerprints: `FINGERPRINT`. |
| V01-10 | `binding-altered` | X | A, C | Seed 43 in namespace `golden-gen-v1`. Evaluator alone: `OK0`, equal to its own `expected.json`. Harness: its **own** pinned fingerprints pass, then the original namespace tuple differs: `NAMESPACE_BINDING`. |
| V01-11 | `expected-altered` | X | A | `FINGERPRINT` |
| V01-12 | `approval-altered` | X | A | The V01-09 pair and its own correct result replace golden v1, and the fingerprint table is edited to match. Everything agrees internally; harness: `APPROVAL_ROOT`. |
| V01-13 | `gen-invalid-config` | N | B | Product over 100,000; interval start outside window; time overflow: exit 4, no file published |
| V01-14 | `entry-missing-root`: `verify-approved`, `verify`, `verify-limits`, `mutants` | X | A | Each Make target without `APPROVED_ROOT`: `SETUP`, nonzero exit, no case run |
| V01-15 | `entry-unlisted-file`: the same four targets | X | A | One extra file under `tests/fixtures/`, table and root unchanged: `FINGERPRINT`, nonzero exit, no case run |

**V02: identity and typed equality**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V02-01 | `vectors-ds001` | H, R | B/C | Both published event IDs and payload hashes; `OK0` |
| V02-02 | `reordered-json` | H | C | Same values, different key order: VALID, DUPLICATE; same payload hash |
| V02-03 | `ingested-at-differs` | H | C | Only `ingested_at` differs: VALID, DUPLICATE |
| V02-04 | `payload-changed` | H | C | `CON2`, two payload hashes |
| V02-05 | `timestamp-changed` | H | C | Only `observed_at` differs: `CON2` |
| V02-06 | `old-id-new-tuple` | H | C | `INVALID` / `IDENTITY_MISMATCH`, null ID |

**V03: row reasons.** All rows are planned INVALID in shared `OK0` snapshots, next to one valid row. Each fault sits in an otherwise legal record. Rust checks digest and reason at Gate B; the full result is compared at Gate C.

| ID | Case and labels | Expected reason |
|---|---|---|
| V03-01..09 | `v03-json`: `#bom`, `#utf16`, `#bad-utf8`, `#bad-escape`, `#lone-surrogate`, `#nan`, `#infinity`, `#syntax-error`, `#leading-zero` | INVALID_JSON |
| V03-10..13 | `v03-json`: `#root-array`, `#root-scalar`, `#blank`, `#trailing-bytes` | INVALID_JSON |
| V03-14 | `v03-json#depth-33` | INVALID_JSON |
| V03-15..17 | `v03-keys`: `#plain-duplicate`, `#escaped-duplicate` (`"bytes\u005fdelta"`), `#nested-escaped-duplicate` in an unknown field | DUPLICATE_KEY |
| V03-18..22 | `v03-version`: `#missing`, `#null`, `#string-1`, `#1.0`, `#1e0` | SCHEMA_VERSION |
| V03-23..28 | `v03-shape`: `#missing-field`, `#unknown-field`, `#wrong-case`, `#wrong-type`, `#null-ingested-at`, `#null-required` | FIELD_SHAPE |
| V03-29..32 | `v03-shape`: `#minus-zero`, `#negative`, `#fraction`, `#exponent` | FIELD_SHAPE |
| V03-33 | `v03-shape#depth-32` (unknown nested field; depth itself is legal) | FIELD_SHAPE |
| V03-34..36 | `v03-domain`: `#digits-400`, `#digits-5000`, `#bad-identifier` | DOMAIN_RANGE |
| V03-37..38 | `v03-domain`: `#bad-stream`, `#bad-ingested-at` | DOMAIN_RANGE |
| V03-39..41 | `v03-identity`: `#wrong-id`, `#short-id`, `#uppercase-id` | IDENTITY_MISMATCH |
| V03-42 | `v03-identity#foreign-valid` (fully valid row, other dataset) | DATASET_MISMATCH |
| V03-43 | `v03-version#int-2` (`"schema_version":2`, everything else legal) | SCHEMA_VERSION |

| ID | Two faults in one row (`v03-pairs`) | Expected reason |
|---|---|---|
| V03-50 | Oversized + invalid UTF-8 | LINE_TOO_LARGE |
| V03-51, 52 | Bad escape + duplicate key; depth 33 + duplicate key | INVALID_JSON |
| V03-53, 54 | Duplicate key + wrong version; duplicate key + missing field | DUPLICATE_KEY |
| V03-55..57 | Version `"1"`, `1.0` and missing, each + unknown field | SCHEMA_VERSION |
| V03-58..60 | `-0`, `-1` and `1e0`, each + wrong ID | FIELD_SHAPE |
| V03-61 | `-1` in one field + 400 digits in another | FIELD_SHAPE |
| V03-62, 63 | Lost > sent + wrong ID; 400 digits + wrong ID | DOMAIN_RANGE |
| V03-64 | Wrong ID + other dataset | IDENTITY_MISMATCH |

**V04: framing**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V04-01 | `lf`, `crlf`, `no-final-lf` | H, R | B/C | Same line digests; different file hashes; exact attempt count; `OK0` each |
| V04-02 | `empty-file` | H | C | Zero attempts; `OK0` with empty buckets |
| V04-03 | `blank-line` | H | C | One attempt, INVALID_JSON, digest of empty content |
| V04-04 | `content-65536`, `65536-crlf` | H, R | B/C | Both VALID; the CR is not counted or hashed |
| V04-05 | `content-65537` | H, R | B/C | LINE_TOO_LARGE; digest covers all 65,537 bytes; `OK0` when planned |
| V04-06 | `65536-cr-eof` | H, R | B/C | LINE_TOO_LARGE; the final CR is counted and hashed |
| V04-07 | `mid-line-cr` | H, R | B/C | CR between JSON tokens: VALID; digest includes it |
| V04-08 | `cr-cr-lf` | H, R | B/C | VALID; digest includes the first CR only |
| V04-09 | `oversize-then-valid` | H | C | LINE_TOO_LARGE, then VALID with index 1 |
| V04-10 | `lf-to-crlf-old-manifest` | H | C | Every attempt `matched=true`, `input_sha256_matched=false`, `INC3` |
| V04-11 | `chunk_sizes` | R | B | All cases above are identical at read sizes 1, 7 and 65,536 |

**V05: numbers and times**

| ID | Case and labels | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V05-01 | `v05-valid#above-2p53`, `#i64-max` | H, R | B/C | VALID; exact typed value |
| V05-02 | `v05-valid#leap-day` | H, R | B/C | 2028-02-29 VALID |
| V05-03 | `v05-valid#earliest` | H, R | B/C | Interval start exactly 2000-01-01T00:00:00.000000Z, observed later: VALID |
| V05-04 | `v05-valid#latest` | H, R | B/C | Observed 2099-12-31T23:59:59.999999Z: VALID |
| V05-05 | `v05-invalid#i64-max-plus-1`, `#lost-gt-sent`, `#interval-underflow` | H, R | B/C | DOMAIN_RANGE |
| V05-06 | `v05-invalid#bad-leap-day`, `#second-60`, `#offset`, `#before-2000`, `#after-2099` | H, R | B/C | DOMAIN_RANGE |
| V05-07 | `v05-invalid#negative`, `#fraction`, `#exponent` | H, R | B/C | FIELD_SHAPE, as the lexical contrast |

**V06 and E02: duplicates and conflicts**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V06-01 | `xx-equivalent` | H | C | VALID, DUPLICATE; one observation; `OK0` |
| V06-02 | `x-plus-malformed` | H | C | Second row INVALID / DOMAIN_RANGE, null ID; one observation; `OK0` |
| V06-03 | `x-plus-malformed-wrong-reason` | H | C | Same input, only the planned reason differs: `INC3` |
| V06-04, 05 | `xxy`, `yxx` | H | C | All three CONFLICT; two sorted hashes; `CON2` |
| V06-06, 07 | `xxy-across-windows`, `yxx-across-windows` | H | C | Versions fall in different windows, both orders: same as above |
| V06-08 | `xxy_yxx_segments` | R | C | Both orders with a segment boundary at every position: same result |
| V06-09 | `two-conflicts` | H | C | Both IDs reported, sorted; each hash list sorted |

**V07: attempt and logical comparison.** All are `INC3`. Except in V07-09, `input_sha256` matches the actual file, so the result cannot be `INC3` just because the file hash differs.

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V07-01 | `reject-swapped-for-duplicate` | H | C | Equal totals; the two changed indexes have `matched=false`; INVALID side has null ID |
| V07-02 | `logical-content-only` | H | C | Input hash and every attempt match. Only `logical_content_mismatches` has the ID. |
| V07-03 | `extra-equivalent` | H | C | Extra index has `expected=null` |
| V07-04 | `missing-equivalent` | H | C | Missing index has `actual=null` |
| V07-05 | `logical-missing` | H | C | ID in `missing_logical_ids` only |
| V07-06 | `logical-unexpected` | H | C | Extra in-window ID in `unexpected_logical_ids` only |
| V07-07 | `equal-count-substitution` | H | C | Same counts; one ID missing and a different one unexpected |
| V07-08 | `sorted-diagnostics` | H | C | Several IDs in each list, planned out of order: lists sorted |
| V07-09 | `raw-content-altered` | H | C | Same ID, changed bytes: digest differs, `matched=false`, ID in `logical_content_mismatches` |

**V08: status priority**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V08-01 | `all-invalid-planned` | H | C | `OK0` with empty logical set |
| V08-02 | `invalid-wrong-reason` | H | C | `INC3` |
| V08-03 | `conflict-planned` | H | C | Every attempt matched, still `CON2` |
| V08-04 | `conflict-planned-not-actual` | H | C | Two equivalent rows planned as CONFLICT: `INC3` |
| V08-05 | `hash-mismatch-only` | H | C | `INC3` |
| V08-06, 07 | `conflict-plus-missing`, `conflict-plus-hash` | H | C | `CON2`; the mismatch is still reported |
| V08-08 | `cap-after-conflict` (recipe) | H | C | `RE4(RESOURCE_LIMIT; full, null)` |
| V08-09 | `io_after_conflict` | R | C | Reader fails after conflicting rows: `RE4(INPUT_IO; full, null)` |
| V08-10 | `no_status_before_eof` | R | C | No status is produced before end of file |

**V09–V13: metrics**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V09-01 | `start-1us-before`, `start-on-boundary` | H | C | Whole row in the earlier, then the later bucket; the other bucket is zero |
| V09-02 | `worked-boundary` | H | C | Ends 12:01:00 → 12:00 bucket; starts 12:01:00 → 12:01 bucket |
| V09-03 | `spans-boundary` | H | C | All counts and the sample in the start bucket only |
| V10-01 | `worked-base` | H | C | VPlan §3: 330, 100, 10; loss `10/100` **unreduced**; mean `50/2`; p95 = p99 = 40 |
| V10-02 | `worked-loss` | H | C | Loss `1/100` |
| V10-03 | `weighted-loss` | H | C | 10/1 and 90/0: `1/100`, not 5% |
| V10-04 | `zero-sent` | H | C | `packet_loss` is null |
| V11-01 | `ranks-0`: `zero-observations`, `all-null` | H | C | Both: `sample_count` `"0"`, `latency_sum_us` `"0"`; `latency_mean_us`, `latency_p95_us` and `latency_p99_us` null. `zero-observations`: `observation_count` `"0"`, all sums `"0"`, `packet_loss` null. `all-null`: two rows with null latency and non-zero traffic: `observation_count` `"2"`, real sums and loss. |
| V11-02..08 | `ranks-n`, n = 1, 19, 20, 21, 99, 100, 101 | H | C | Hand-calculated p95, p99, count, sum and mean. One bucket each. |
| V11-09 | `null-vs-zero` | H | C | Null is not a sample; zero is |
| V11-10 | `repeated-samples` | H | C | Nineteen 1s and one 100: p95 = 1, p99 = 100, count 20 |
| V12-01 | `two-max` | H | C | `18446744073709551614` |
| V12-02 | `three-max` | H | C | `27670116110564327421` |
| V12-03 | `adjacent-2p53` | H | C | Values either side of 2^53 stay distinct in sums and ranks |
| V13-01 | `empty-bucket` | H | C | Zero counts, null ratios and ranks, `coverage` complete |
| V13-02 | `empty-logical` | H | C | Planned INVALID rows only: `OK0`, all buckets empty |
| V13-03 | `expected-out-of-range` | H | B | `RE4(MANIFEST_INVALID; full, null)` |
| V13-04 | `actual-out-of-range` | H | C | `INC3`; ID in `out_of_range_logical_ids` and `unexpected_logical_ids` |
| V13-05 | `out-of-range-conflict` | H | C | `CON2`; ID also in the out-of-range list |
| V13-06 | `end-2099` | H | C | Last minute bucket ends 2100-01-01T00:00:00.000000Z |
| V13-07 | `start-2000` | H | C | 7-hour windows: the bucket starts **1999-12-31T18:00:00.000000Z**. Shorter common windows align to 2000 exactly and would not test this. |
| V13-08 | `range-lower-endpoint` | H | C | One-day windows, range 1999-12-31T00:00:00.000000Z to 2000-01-02T00:00:00.000000Z, one valid row starting 2000-01-01T00:00:00.000000Z: `OK0`, two buckets, the first starting at the literal endpoint and empty |
| V13-09 | `range-upper-endpoint` | H | C | One-day windows, range 2099-12-31T00:00:00.000000Z to 2100-01-02T00:00:00.000000Z, one valid row observed 2099-12-31T23:59:59.999999Z: `OK0`, two buckets, the last ending at the literal endpoint and empty |

**V14: same facts, different arrangement**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V14-01 | `permuted` | H | C | Same aggregates as `worked-base`; different attempt provenance |
| V14-02 | `segments` | R | C | Same result at several read and segment sizes |
| V14-03 | `nested-fine`, `nested-coarse` | H | C | [1,100] with loss 1/10 and [2,3,4] with loss 0/90, plus one null-latency row and one empty bucket. Coarse: loss `1/100`, p95 = p99 = 100, five samples. |
| V14-04 | `nested-repeated` | H | C | [1,1,100] keeps three samples |
| V14-05 | `prop_*` | R | C | Properties in section 8 |

**V15** is section 9.4. **V16, E01 and E03** are section 9.3. **E02** is covered by V06-01 to V06-07, and **E03** by V16-01, V16-02 and V16-06; `COVERAGE.json` tags those entries with both labels.

**V17: build and learning**

| ID | Evidence | Kind | Gate | Exact observation |
|---|---|---|---|---|
| V17-01 | `make versions`, `make lint`, `make test`, `make build` | O | B, C, D | Each exits 0; versions match pins |
| V17-02 | Clean offline checkout | O | B, D | Build, test and lint pass with no network |
| V17-03 | Learning notes | O | D | Topics in section 11 |
| V17-04 | Owner defect exercise | O | D | Failing case, explanation, fix and new test |

**V18: manifest rules.** Unless stated, every row is `RE4(MANIFEST_INVALID; full, null)` at Gate B. Each is one small fixture that differs from a valid manifest in one way.

| ID | Family | Variants |
|---|---|---|
| V18-01 | Top-level keys | missing, unknown, duplicate, escaped duplicate |
| V18-02 | Nested keys: `generator_config`, logical item, `business_content`, attempt item | missing and unknown in each; `ingested_at` in `business_content` |
| V18-03 | Version and profile | version `2`, `"1"`, `1.0`; unknown profile |
| V18-04 | Nullability | each of the four generator fields null in normal; non-null in curated; null elsewhere |
| V18-05 | Decimal strings | number instead of string; `"01"`, `"+1"`, `"-1"`, `""`; over the bound |
| V18-06 | Scalars | bad identifier; hash with 63 digits; uppercase hash; bad timestamp; wrong `mode` |
| V18-07 | Window range | start = end; reversed; start unaligned; end unaligned; outside the analytical range |
| V18-08 | Embedded identity | wrong `event_id`; wrong `payload_hash`; item ID differs from embedded ID; other dataset |
| V18-09 | Logical set | duplicate ID; interval start before and at the end of the range; lost > sent |
| V18-10 | Attempt indexes | gap; duplicate; not starting at 0 |
| V18-11 | Attempt plan | logical ID without VALID; two VALID; DUPLICATE before VALID; VALID without a logical entry; one lone CONFLICT; CONFLICT with a logical entry; CONFLICT with VALID; INVALID with an ID; INVALID without a reason; VALID with a reason |
| V18-12 | Normal profile | product over 100,000; wrong counts; wrong node ID, sequence, time, region, domain or interval; planned DUPLICATE |
| V18-13 | Encoding | BOM; invalid UTF-8; lone surrogate; `NaN`; trailing bytes; array root |
| V18-14 | **Accepted** controls | curated manifest with other key order and whitespace; attempts listed out of order: `OK0` (Gate C) |
| V18-15 | **Inaccurate but valid** | correct embedded hash for content that differs from the input: `INC3`, not a run error (Gate C; same shape as V07-02) |
| V18-16 | `manifest_rejection_never_opens_input` (R, Gate B) | For **every** rejected manifest in the frozen set, the injected opener counts zero input opens |
| V18-17 | Wrong-type `expected_logical` | number; object; null. `expected_attempts` is `[]` and the input is empty, so nothing else is wrong and an evaluator that treats the value as an empty list would accept it. |
| V18-18 | Wrong-type `expected_attempts` | number; object; null. `expected_logical` is `[]` and the input is empty, for the same reason. |
| V18-19 | Orphan DUPLICATE | One ID is planned correctly (logical entry, VALID at index 0). A **different** ID has only a DUPLICATE at index 1, with no VALID and no logical entry. |

V18-19 necessarily breaks two linked clauses of Spec §4: DUPLICATE needs an earlier VALID, and it needs a logical entry. Adding the logical entry would instead break "each logical ID has exactly one VALID", which V18-11 already tests. Every other rule is satisfied.

**E04 and E05**

| ID | Case | Kind | Gate | Exact observation |
|---|---|---|---|---|
| E04-01 | Hand and `refgen.py` derivations | O | A | Byte-equal; both recorded before the freeze |
| E04-02 | Golden v2 properties | O | A | Null and non-null samples, several buckets, sorted order differs from delivery order |
| E04-03 | `gen-golden-v2` with the sort mutant (M06) | G | B | M06 is caught: manifest bytes differ |
| E05-01 | `usage-none`, `usage-missing-flag`, `usage-missing-value` | N | B | Exit 4, stdout empty, stderr sanitized |
| E05-02 | `usage-unknown`, `usage-positional`, `usage-duplicate`, `usage-equals-form` | N | B | Same |
| E05-03 | `gen-usage`: E05-01 and 02 variants, noncanonical integers, both and neither base flags | N | B | Same; no file published |
| E05-04 | `xxy` | H | C | A real conflict still exits 2 with exact JSON |

### 9.3 Limits and failures (V16, E01, E03)

| ID | Case | Kind | Gate | Expected |
|---|---|---|---|---|
| V16-01 | Row of 65,537 bytes, planned | H | C | Row LINE_TOO_LARGE; `OK0` (V04-05) |
| V16-02 | Row depth 32, then 33, planned | H | C | FIELD_SHAPE, then INVALID_JSON; `OK0` |
| V16-03 | Exactly 100,000 attempts and logical entries (recipe) | H | D | `OK0`, equal to the oracle |
| V16-04 | 100,001 short input records (recipe) | H | B | `RE4(RESOURCE_LIMIT; full, null)` — E01 control (b) |
| V16-05/extra-lf | `extra-lf`: 100,000 records, then a single extra LF (recipe) | H | B | Same as V16-04 |
| V16-05/framing | `final_lf_is_not_a_record`: the same input with only the final LF of record 100,000 | R | B | Framing test (B5): exactly 100,000 records, normal end of file, full input hash, no cap error |
| V16-05/result | `final-lf-result`: the same input, every row planned INVALID (recipe) | H | D | `OK0`, 100,000 attempts |
| V16-06 | Input of exactly 256 MiB with no newline; its one oversized row is planned (recipe) | H | D | `OK0`, full input hash |
| V16-07 | Input of 256 MiB + 1 byte with no newline (recipe) | H | B | `RE4(RESOURCE_LIMIT; full, null)` |
| V16-08 | Manifest of exactly 128 MiB, padded (recipe) | H | D | `OK0` |
| V16-09 | Manifest of 128 MiB + 1 (recipe) | H | B | `RE4(RESOURCE_LIMIT; null, null)` — E01 control (d) |
| V16-10 | 100,001 `expected_attempts`; item 0 lacks `raw_line_sha256` (recipe) | H | B | `RE4(RESOURCE_LIMIT; full, null)` — E01 control (a) |
| V16-11 | 100,001 `expected_logical` (recipe) | H | B | Same |
| V16-12 | V16-10 with key `"expected\u005fattempts"` (recipe) | H | B | Same |
| V16-13 | `expected_logical` is a number, and 100,001 `expected_attempts` (recipe) | H | B | Same |
| V16-14 | Exactly 100,000 windows (recipe) | H | D | `OK0`, equal to the oracle |
| V16-15 | 100,001 windows, everything else legal | H | B | `RE4(RESOURCE_LIMIT; full, null)` |
| V16-16 | Manifest depth 33, then a syntax fault | H | B | `RE4(RESOURCE_LIMIT; full, null)` — E01 control (c) |
| V16-17 | Syntax fault, then depth 33 | H | B | `RE4(MANIFEST_INVALID; full, null)` |
| V16-18 | Lone surrogate, then depth 33 | H | B | Same as V16-17 |
| V16-19 | Manifest depth 32 in an unknown field | H | B | `RE4(MANIFEST_INVALID; full, null)`, not a limit |
| V16-20 | Malformed manifest within the cap | H | B | `RE4(MANIFEST_INVALID; full, null)` — E01 control (e) |
| V16-21 | Manifest path missing; input path missing (recipe, `absent`) | H | B | `RE4(MANIFEST_IO; null, null)`; `RE4(INPUT_IO; full, null)` with the dataset ID |
| V16-22 | `manifest_read_fails_partway` | R | B | `RE4(MANIFEST_IO; null, null)` |
| V16-23 | `input_read_fails_partway` | R | B | `RE4(INPUT_IO; full, null)` |
| V16-24 | `no_read_after_cap` for attempts, input bytes and manifest bytes | R | B | Counting reader sees **no `read` call** after the byte that proves the cap, at read sizes 1 and 65,536 |
| V16-25 | `accumulator_overflow` | R | C | Typed `ARITHMETIC_ERROR`; maps to exit 4, both hashes kept |
| V16-26 | `stdout-closed-pipe`, with a normal-stdout control | N | C | Control: `OK0`. Closed pipe: exit exactly 4 by normal termination, no accepted result, and neither the path marker nor the payload marker in stderr |
| V16-27 | `stdout-closes-midway`: reader closes after the first bytes of a large result (recipe), with a normal-reader control | N | D | Control: `OK0`. Closed midway: exit exactly 4 by normal termination, partial content allowed but not accepted, and neither marker in stderr |

**PI-1 phase controls.** All use small manifests, because 100,001 windows need only a small `window_us`. Gate B.

| ID | 100,001 aligned windows, plus | Expected | Same fault with few windows |
|---|---|---|---|
| E01-01 | `node_count` 2 × `observations_per_node` 50001 | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-02 | `packets_lost > packets_sent` in `business_content` | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-03 | Interval start underflow | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-04 | Well-formed but wrong `payload_hash` | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-05 | INVALID attempt with an `event_id` | `RESOURCE_LIMIT` | `MANIFEST_INVALID` |
| E01-06 | `payload_hash` with 63 digits | `MANIFEST_INVALID` | — |
| E01-07 | `node_count` of `"0"` | `MANIFEST_INVALID` | — |
| E01-08 | Range unaligned, otherwise over the cap | `MANIFEST_INVALID` | — |
| E01-09 | Range reversed | `MANIFEST_INVALID` | — |

Every row has exit 4, a full manifest hash, a null input hash and a null dataset ID.

**Output failure trap.** macOS has no `/dev/full`, and closing stdout (`>&-`) proves nothing: Rust reopens it as `/dev/null`. The harness creates a pipe, closes the read end **before** starting the program, and passes the write end as stdout.

### 9.4 Mutants (V15)

**Rules.** `mutants.py` first runs the full preflight with the unmodified harness and the original `APPROVED_ROOT`. This proves the pristine harness, the approved inputs and the frozen detectors. It then works on one mutant at a time in a fresh scratch copy: run the unmodified detector and require a pass, apply one patch, build, then run the detector again.

- A mutant is **caught** only if it builds, ends normally, and the **named field** has the **recorded wrong value**.
- A compile error, panic, signal, timeout or patch that does not apply is a failure of the mutant, not a catch.
- Each `map.json` records the target, patch, case or test, field, correct value and mutated value. The wrong value is worked out from the mutation, then confirmed.
- Go, Rust and Python mutants use their own build steps.
- At Gate B, a Rust mutant whose case needs the full evaluator (M07 to M11) is detected by the library test for the same frozen case.
- After the last mutant, the full suite reruns on the unmodified source.

**Harness mutants M01–M04.** The patched harness is a **test subject**, never a trusted acceptance path. Its result is recorded and never counts as acceptance.

1. The patched `run.py` and `compare.py` live in their own scratch folder. They are pointed at a separate, unmodified copy of the repository tree, so the approved files they check are still the original ones. Only the V01-12 detector runs use a different tree: the control's edited copy.
2. They receive the original root. **No root is recomputed or approved again to make a mutant pass.** At Gate A the original root is the provisional one (4.2).
3. Four runs, in order: the unmodified harness accepts golden v1; the unmodified harness gives the detector's correct outcome; the patched harness still accepts golden v1; the patched harness runs the detector.
4. The mutant is caught only if the last outcome is exactly the recorded one. For M01–M03 that is whole-case `accepted`, which is reachable because each control carries its own correct `expected.json`. A `RESULT_MISMATCH`, or any other stage, is **not** a catch.
5. M01 skips only the case fingerprint comparison (6.5 step 2). M02 skips only step 3, and M03 only preflight step 2 (4.2).

| ID | Target | Mutant | Detector | What changes | Gate |
|---|---|---|---|---|---|
| M01 | Harness | Skip the case fingerprint comparison | V01-09 | `rejected:FINGERPRINT` → `accepted` | A |
| M02 | Harness | Skip namespace check | V01-10 | `rejected:NAMESPACE_BINDING` → `accepted` | A |
| M03 | Harness | Skip approval root check | V01-12 | `rejected:APPROVAL_ROOT` → `accepted` | A |
| M04 | Harness | Compare with plain `==` | `true` for `1` self-test | `rejected:RESULT_MISMATCH` → `accepted` | A |
| M05 | Go | Write `interval_us` in milliseconds in **both** files (shared wrong unit) | V01-01 | input and manifest bytes; still exits 0 | B |
| M06 | Go | Skip the `expected_logical` sort | V01-02 | manifest bytes | B |
| M07 | Rust | Skip dataset check | V03-42 | reason DATASET_MISMATCH → row VALID | B |
| M08 | Rust | Swap DOMAIN_RANGE and IDENTITY_MISMATCH | V03-62 | reason | B |
| M09 | Rust | Swap SCHEMA_VERSION and FIELD_SHAPE | V03-55 | reason | B |
| M10 | Rust | Include CR in the CRLF line hash | V04-01 `crlf` | `raw_line_sha256` | B |
| M11 | Rust | Skip identity and hash checks in the manifest | V18-08 | `MANIFEST_INVALID` → accepted | B |
| M12 | Rust | Check shape before list length | V16-10 | `RESOURCE_LIMIT` → `MANIFEST_INVALID` | B |
| M13 | Rust | Check the product before window count | E01-01 | `RESOURCE_LIMIT` → `MANIFEST_INVALID` | B |
| M14 | Rust | After the attempt cap, hash to the end and output the hash | V16-04 | `input_sha256` null → hash | B |
| M15 | Rust | After the attempt cap, read to the end but still output null | V16-24 | read calls after the cap: 0 → more than 0 | B |
| M16 | Rust | Open the input before checking the manifest, and ignore the error | V18-16 | opens: 0 → 1 | B |
| M17 | Rust | Usage error exits 2 | E05-01 | exit 4 → 2 | B |
| M18 | Rust | Last write wins | V06-04 | `CON2` → not conflicted | C |
| M19 | Rust | First write wins | V06-05 | `CON2` → not conflicted | C |
| M20 | Rust | Keep only the latest equivalent copy | V06-01 | VALID, DUPLICATE → reversed | C |
| M21 | Rust | Compare **logical** sets by count only | V07-07 | `missing_logical_ids` and `unexpected_logical_ids`: one exact ID each → both `[]`. The changed attempt still has `matched=false`, and the result stays `INC3`. | C |
| M22 | Rust | Compare logical IDs only | V07-02 | `INC3` → `OK0` | C |
| M23 | Rust | Ignore invalid rows | V08-01, V07-01 | `attempt_counts.invalid` and rows | C |
| M24 | Rust | Use interval end for the bucket | V09-02 | bucket counts | C |
| M25 | Rust | Treat the bucket end as inclusive | V09-01 `start-on-boundary` | bucket counts | C |
| M26 | Rust | Average the loss rates | V10-03, V14-03 | ratio | C |
| M27 | Rust | Remove repeated samples | V11-10 | p95 1 → 100; count 20 → 2 | C |
| M28 | Rust | Count null as a zero sample | V11-09, V14-03 | `sample_count` | C |
| M29 | Rust | p95 rank plus one; p99 unchanged | V11-04 (samples 1 to 20) | `latency_p95_us` `"19"` → `"20"`; `latency_p99_us` stays `"20"` | C |
| M30 | Rust | Convert counts through `f64` | V12-03 | sum | C |
| M31 | Rust | Sum with `i64::wrapping_add` | V12-01 | `18446744073709551614` → `-2` | C |

- **M31** uses `wrapping_add` on purpose. Plain `+` would panic under `overflow-checks`, and a panic is not a catch.
- **M21** cannot give `OK0`: the substituted event also changes its attempt's digest and ID, and the attempt comparison still sees that.
- **M29** stays inside the sample list: rank 20 of 20 exists. An index past the end would panic, and a panic is not a catch.
- **M14 and M15** are separate because a program that keeps reading but still prints null looks correct from outside.

## 10. Commands, resources and evidence

### 10.1 Commands

`PY` is `/opt/homebrew/bin/python3.14 -I -B`. Every Rust command uses the pinned toolchain and the exact arguments in the 3.2 table: `build`, `test` and `clippy` are locked and offline, `fmt` takes neither flag. The two online commands in 3.2 are run by hand once at B1. **No Make target uses the network.**

| Command | Runs | Success |
|---|---|---|
| `make versions` | Compare Go, Python and (from M1-B) Rust with the pins | All equal |
| `make verify-approved` | Require `APPROVED_ROOT`; the two shell commands below; then `$PY tests/harness/run.py preflight` | Full preflight (4.2) passes. A failure prints its stage name. |
| `make lint` | `gofmt -l simulator`, `go -C simulator vet ./...`, `cargo fmt`, `cargo clippy` | No `gofmt` output; all exit 0 |
| `make test-go` | `go -C simulator test ./...` | Exit 0 |
| `make test-rust` | `cargo test` | Exit 0 |
| `make test` | `test-oracle`, `test-go` and `test-rust` | All exit 0 |
| `make build` | `go -C simulator build -o ../build/np-gen ./cmd/np-gen`; `cargo build --release`; copy `engine/target/release/np-eval` to `build/np-eval` | Both files are arm64 |
| `make test-oracle` | `$PY -m unittest discover -s tests/reference`, then `-s tests/harness` | Exit 0 |
| `make coverage-check GATE=X` | `run.py coverage` | No missing ID |
| `make verify GATE=X` | `verify-approved`, then every committed and small recipe case due by that gate | All pass |
| `make verify-limits GATE=X` | `verify-approved`, then the large cases due by that gate, one at a time | All pass within budget |
| `make mutants GATE=X` | `verify-approved`, section 9.4 for mutants due by that gate, then the clean rerun | All caught; clean rerun passes |
| `make profile` | Section 7.4 at Gate B; the full large cases at Gate D | Peaks recorded |

```text
test "$(shasum -a 256 tests/approved/FINGERPRINTS.sha256 | cut -d' ' -f1)" = "$APPROVED_ROOT"
shasum -a 256 -c tests/approved/FINGERPRINTS.sha256
```

These two commands are a diagnostic. They miss unlisted files, so they are never used alone for acceptance.

**What can run at each gate.** A target that is not listed is not expected to work yet.

| Gate | Commands | Program under test |
|---|---|---|
| A | `versions` (Python and Go), `test-oracle`, `verify-approved`, `verify GATE=A`, `verify-limits GATE=A`, `coverage-check GATE=A`, `mutants GATE=A` | `oracle.py` for every `H` case and `refgen.py` for every `G` case, whatever its production gate; stubs for `N` cases; no production code |
| B | All of the above with `GATE=B`, plus `lint`, `test`, `build`, `profile` (parser only) | `np-gen` in full; `np-eval` only for cases marked B, which all end in `run_error` or a usage error. V01-09, V01-10 and M01–M04 still use the oracle. |
| C | The same with `GATE=C` | `np-gen` and the complete `np-eval`; cases marked D still deferred |
| D | The same with `GATE=D`, from a clean offline checkout, plus the full `profile` | Everything |

The clean rerun after mutants uses the same gate's list. At Gate B, frozen `H` cases marked C are read by Rust library tests only (9.1).

The build copies the binary because stable Cargo has no stable option for choosing the final output folder.

### 10.2 Resource rules (R07)

The approved ceilings are 4 GiB of memory and 2 GiB of scratch across **all** verification processes together. The rules apply from Gate A onward, to the oracle, harness and M01–M04 runs as well as to production. One monitor in `run.py` enforces them. `mutants.py` uses it, and the Make targets that build, lint, test or profile run their commands through it (`run.py guard -- <command>`).

| Rule | How |
|---|---|
| Preflight | Large runs need at least 8 GiB available memory and 5 GiB free disk; otherwise stop and report |
| One heavy process | Oracle, `np-gen` and `np-eval` run one after another, as child processes. The harness never runs the oracle inside itself. |
| Memory while running | The monitor adds up resident memory for the harness and **every live descendant**, such as `cargo` with several `rustc` processes. When the total passes 4 GiB it stops them and reports `RESOURCE_BUDGET`. |
| Memory peak | `/usr/bin/time -l` records the peak in bytes on macOS. For a command with several processes it shows only the largest one, so the monitor's highest total is recorded too. |
| Scratch: what counts | All of it together: live source copies, `CARGO_TARGET_DIR`, `engine/target/`, `build/`, the Go build cache (`GOCACHE` is set to a scratch folder), recipes, generated files, and captured stdout and stderr |
| Scratch: when it is checked | Logical bytes, including sparse files. Before a recipe is built, from its declared size; before each source copy or build; and by polling **during** every build and run. One recipe exists at a time and is deleted before the next. |
| Breach | Stop the processes, delete that run's scratch, report `RESOURCE_BUDGET` with the amounts seen, and record the case as not measured. If cached build output alone uses up the allowance, delete the shared target folder and restart that mutant. |
| Recipes | Written in chunks, never built in memory |
| Output | stdout goes to a scratch file capped at 256 MiB, stderr at 64 KiB. Passing a cap stops the child and fails the case. |
| Large results | Do not hold two full parsed results. Parse the actual result strictly, write it in canonical form (sorted keys, compact, ASCII, no final LF; array order kept), and compare that hash with the frozen `expected_canonical`. Different key order or whitespace from `np-eval` therefore still matches. Load the expected result only to explain a difference. A self-test proves that this gives the same verdict as the normal comparison on every tampered result in 6.6. |
| Mutants | One shared `CARGO_TARGET_DIR` in scratch, counted and polled as above. Each source copy is deleted after its run. |

By calculation, a 100,000-attempt result is about 44 MiB of attempts, and 100,000 windows add up to about 52 MiB. The 256 MiB cap is far above both.

**Limits of these checks.** Polling can miss a short spike in memory or scratch, and a shared page can be counted twice. macOS does not enforce a reliable per-process memory cap, so the recorded peaks are the evidence. Any case not run or not measured is reported as such and needs an owner disposition. No performance claim is made.

### 10.3 Evidence package

`docs/reviews/m1-impl/M1_EVIDENCE.md` records:

- approval root, freeze commit and all 11 baseline fingerprints, checked again;
- tool versions, compiler host, lockfile hash, features and licenses;
- source commits for the oracle and for production, showing the freeze came first;
- the independence record and its limits;
- every command with its exit code, result hashes, time, peak memory and scratch use;
- coverage by ID, mutant results with the observed field change, and the clean rerun;
- property seeds;
- what was not run, and the owner's disposition;
- the owner exercise.

## 11. M1-D, learning and effort

| Task | Needs | Work |
|---|---|---|
| **M1-D.1** | Gate C | Full suite from a clean, offline checkout |
| **M1-D.2** | M1-D.1 | All mutants, limits and profiling, including the harness's own memory |
| **M1-D.3** | M1-D.2 | Independent audit by Antigravity: code, coverage by ID, evidence rerun |
| **M1-D.4** | M1-D.1 | Owner exercise and learning notes |
| **Gate D** | All | Owner accepts M1 |

**Required owner exercise.** The auditor plants one small Rust defect on a scratch branch and does not say where. The owner reproduces it from a failing case, explains the type, ownership or contract rule involved, fixes it and adds a test. Good candidates are CR handling, a rank error or a missed checked operation.

**Optional earlier exercise.** The owner writes one small function first: timestamp parsing in `time.rs` (B4) or nearest rank in `aggregate.rs` (C4). The frozen cases check it. This spreads hands-on Rust across the heavier checkpoints and does not replace the required exercise.

| Checkpoint | Topics for `docs/learning/` |
|---|---|
| M1-A | Why an oracle must be independent; what a trust root is; exact versus floating arithmetic |
| M1-B | Ownership, borrowing and lifetimes in the scanner; newtypes; `Option` and `Result`; traits for injected readers; Go error values compared with Rust enums |
| M1-C | Iterators, checked arithmetic, exhaustive `match` for status |
| M1-D | Property tests, mutation testing, reading a profile |

**Effort, in owner learning days.** These are judgment, not measurement (D5):

| M1-A | M1-B | M1-C | M1-D | Total |
|---|---|---|---|---|
| 1.5–2 | 2–2.5 | 1–1.5 | 1–1.5 | **5.5–7.5** |

Revisions 0.2 and 0.2.1 add verification detail, so the upper end is more likely. Track the owner's hands-on hours separately from setup, review and agent time. Re-estimate at Gate B from those records. If time runs short, extend the schedule within the flexible six-week horizon; do not drop mandatory cases.

## 12. Plan interpretations (approved, D4)

| ID | Question | Approved answer |
|---|---|---|
| PI-1 | A bad cross-field value and too many windows in one manifest | Cross-field checks run **after** the window count (7.3). With legal single values and a legal, aligned range of more than 100,000 windows, the result is `RESOURCE_LIMIT`, exit 4, full manifest hash, null input hash. With windows in range, it is `MANIFEST_INVALID`. |
| PI-2 | `np-gen` exit codes | 0 or 4 only |
| PI-3 | `--base-now` with explicit windows | Existing contract: resolve the base once, keep the given windows, and fail if a generated interval start falls outside them |
| PI-4 | Repeated flags | Usage error, exit 4, in both programs |

PI-1 is a narrow reading of E01 step 4. It does not change the frozen documents.

## 13. Risks

| Risk | Response |
|---|---|
| Oracle and production share a misreading of the Spec | Hand derivations first, different authors, audit; disagreements go through 5.5 |
| Independence rests on rules, not technical isolation | Scoped export, access records, stated limit (5.3) |
| The oracle author's agent has seen earlier reviews | New session and allowlist; the owner checks the record at Gate A |
| Large manifest exceeds the memory limit | Bounded design (7.4); measured at Gate B, before M1-C |
| Python is too slow or too large for the biggest cases | Measured in M1-A; owner disposition if a case cannot run |
| Fixture count grows beyond the estimate | Shared snapshots with labelled rows; re-estimate at Gate B |
| A harness fix after the freeze needs new approval | Accepted cost; self-tests and the audit come before the freeze |
| Mutant patches go stale | A patch that does not apply is a failure, not a skip |
| rustup 1.25.1 cannot install the pinned toolchain | Stop; a rustup update is a separate owner decision |
| An agent misses the Errata, because `AGENTS.md` does not mention it | Every task brief names it; the owner may update `AGENTS.md` separately |

## 14. Sources

- Rust 1.101.0: <https://blog.rust-lang.org/2026/12/24/Rust-1.101.0/> and <https://static.rust-lang.org/dist/channel-rust-stable.toml>
- rustup toolchain file: <https://rust-lang.github.io/rustup/overrides.html>
- Cargo lockfile and fetch: <https://doc.rust-lang.org/cargo/commands/cargo-generate-lockfile.html> and <https://doc.rust-lang.org/cargo/commands/cargo-fetch.html> (cited by the Codex review)
- Crate versions and minimum Rust versions: <https://index.crates.io/>
- Go releases: <https://go.dev/dl/>
- Go `os.Rename`: <https://pkg.go.dev/os#Rename> (cited by the Codex review)
- `serde_json` depth limit: <https://github.com/serde-rs/json/blob/v1.0.157/src/de.rs>
- `clap` usage exit code: <https://github.com/clap-rs/clap/blob/v4.6.10/clap_builder/src/util/mod.rs>
- Go `flag` behavior: <https://github.com/golang/go/blob/go1.27.5/src/flag/flag.go>
- Rust stdout and startup behavior: <https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/io/stdio.rs> and <https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/sys/pal/unix/mod.rs>

**Checked on this Mac:** tool versions, the `--no-self-update` option in rustup 1.25.1, Python's isolated-mode imports, the Python digit limit, and the arithmetic for bucket starts, ranks, sums and file sizes. For revision 0.2.1, also with the installed tools on empty scratch projects: Cargo rejects a manifest with no target; the argument forms in 3.2 for `generate-lockfile`, `fetch`, `tree`, `metadata`, `clippy` and `fmt` are accepted by Cargo 1.62.0; and Go's `test` and `vet` fail in a module with no packages. The installed Intel Rust could not link on this Mac, so `build` and `test` were not confirmed. **Read, not run:** everything else, including all of 1.101.0.

## 15. Next step

1. The owner and ChatGPT check this revision against C01–C07. No further full review round.
2. The owner approves this file's exact SHA-256, and XIA-145 closes.
3. M1-A starts only under its own authorization (2.2, 2.3).
