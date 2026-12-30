# Independent Implementation Plan Review: NetworkPulse M1

- **Reviewer:** Antigravity
- **Model:** Gemini (Antigravity)
- **Date:** 2026-12-30
- **Tracking:** XIA-145
- **Plan Under Review:** `docs/plans/M1_IMPLEMENTATION_PLAN.md` (Revision 0.1)
- **Review Baseline Git Commit (`HEAD`):** `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0`
- **M0 Approved Baseline Commit:** `6f8dace33df54dcb4038cede5442052610baad5e`
- **Working Tree Before Review Write:** Clean (`git status --short` empty)

## 1. Verified Document Fingerprints (SHA-256)

All 12 required files were verified locally via `shasum -a 256` before analysis and matched the Review Brief and task prompt identically:

| File | Verified SHA-256 | Match |
|---|---|---|
| `docs/plans/M1_IMPLEMENTATION_PLAN.md` | `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f` | OK |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_BRIEF.md` | `6ae5c1b319ea8c6f245d57d03271696092decf6871a705c71cfba16ad3f52c82` | OK |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | OK |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | OK |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` | OK |
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | OK |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | OK |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | OK |
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | OK |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | OK |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | OK |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | OK |

Excluded files (`docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md` and other reviewers' plan reviews) were not opened.

---

## 2. Executive Summary & Overall Verdict

**Verdict:** `CHANGES REQUIRED`

**Ready for owner approval?** **No (as revision 0.1).** The plan's overall direction is strong—checkpoint sequencing (M1-A → M1-D), minimal dependencies, the hand-written Rust JSON scanner with multi-pass E01 validation, native arm64 Rust selection, and strict M1 scope discipline are all well-founded and need no architectural rework. However, revision 0.1 contains **1 P0 finding** (a broken verification gate in `make verify-approved` as specified) and **7 P1 findings** (symmetric oracle isolation gap, Go `flag` violating PI-4, missing task ownership for `recipes.py`/`mutants.py`/`.gitignore`, harness contract gaps for non-JSON and negative-rejection cases, Pass 2 memory and Pass 1/3 edge cases in the manifest parser, specific V03/V04/V07/V08 coverage gaps, and a crashing `"sum in i64"` mutant under `overflow-checks = true`). Folding these targeted fixes into revision 0.2 will make the plan ready for owner approval.

---

## 3. Findings

### P0 Findings

#### P0-1: `make verify-approved` cannot succeed as specified because ephemeral `$NP_SCRATCH` recipe outputs are placed inside `tests/approved/FINGERPRINTS.sha256`
- **Priority:** P0 (verification gate breaks if followed literally)
- **Plan section:** §4 (File layout), §6 (Task A8), §10 (`make verify-approved`, Resource rules)
- **Conflicting document section:** VPlan §1 & §5 (reproducible external approved fingerprint checks); Plan internal inconsistency between §6 A8 and §10
- **Concrete failure:** Task A8 puts *"Every fixture and recipe output"* into `tests/approved/FINGERPRINTS.sha256`, and §10 defines `make verify-approved` as `shasum -a 256 -c tests/approved/FINGERPRINTS.sha256` requiring `"All OK"`. However, §4 states recipe outputs are generated in `$NP_SCRATCH` outside the repo and not committed, and §10 states *"The harness deletes each large file after use"* to stay under 2 GiB scratch. Therefore: (1) on any clean checkout, `shasum -a 256 -c` immediately fails with `No such file or directory` for every recipe path (and `shasum -c` does not expand `$NP_SCRATCH`); (2) even during `verify-limits`, all large recipe outputs never coexist on disk simultaneously.
- **Smallest fix:** Split approved hashes into two files:
  1. `tests/approved/FINGERPRINTS.sha256` — committed repository files only (approved v0.4 specs, Errata, `golden-gen-v1`, `golden-gen-v2`, and all committed `tests/fixtures/curated/**` files), checked directly by `make verify-approved` (`shasum -a 256 -c`).
  2. `tests/approved/RECIPE_FINGERPRINTS.json` (or `.sha256`) — keyed by recipe/case ID and logical filename (`input.jsonl`, `manifest.json`, `expected.json`), verified dynamically by `run.py` immediately after `recipes.py` materializes each recipe in `$NP_SCRATCH` and before invoking `np-eval`.
- **How to verify the fix:** Confirm in revision 0.2 that `make verify-approved` checks only committed repo files and that the harness step explicitly checks committed fixtures against `FINGERPRINTS.sha256` and materialized recipes against `RECIPE_FINGERPRINTS.*`.

---

### P1 Findings

#### P1-1: Oracle independence is only enforced one-way—production author is not barred from reading `oracle.py` and `refgen.py`
- **Priority:** P1 (implementation risk / verification integrity; must be fixed before M1-A/M1-B)
- **Plan section:** §5 (Oracle independence)
- **Conflicting document section:** Spec §1, VPlan §1, ADR-003 (independent oracle; prevent shared spec misreadings between oracle and production)
- **Concrete failure:** Section 5 prevents the M1-A oracle author from seeing production code or Claude Code's closure scratch evaluator, and freezes M1-A before M1-B. Once M1-A is committed to Git, `tests/reference/oracle.py` and `tests/reference/refgen.py` sit in the repository when M1-B/M1-C starts. Nothing in §5 forbids the production author from reading `oracle.py`/`refgen.py` while implementing Go/Rust. If the production author inspects `oracle.py` (for example, to see how it handles a tricky E01 edge case or timestamp boundary), any bug in `oracle.py` is replicated into production and passes all tests silently. Additionally, §5 states the oracle author *"sees only the approved documents and golden v1"*, yet M1-A also requires the CLI flags (§7.3), `case.json` schema, curated case list (§9), and owner-approved PI-1–PI-4 (§12).
- **Smallest fix:**
  1. Add a symmetric rule to §5: during M1-B and M1-C, the production author **must not read `tests/reference/oracle.py` or `tests/reference/refgen.py`** (it may read approved specs/Errata, `HAND_CALCULATIONS.md`, fixture inputs/manifests/expected outputs, and run the harness as a black box; any disagreement between production and oracle is escalated to the owner rather than resolved by inspecting oracle code).
  2. Explicitly include the owner-approved Implementation Plan (or a sanitized M1-A task brief extracted from it) in the oracle author's reading list, while continuing to exclude `M1_SPEC_CLOSURE_Claude_Code.md` and any scratch evaluator.
- **How to verify the fix:** Check §5 table for both the symmetric production-author restriction and the exact M1-A reading list before approving M1-A.

#### P1-2: Go `flag.ContinueOnError` in §7.3 violates PI-4 and silently accepts non-canonical numeric flags and trailing positional arguments
- **Priority:** P1 (specification/plan self-contradiction; must be fixed before M1-B)
- **Plan section:** §7.3 (Command lines), §12 (PI-4)
- **Conflicting document section:** Plan §12 PI-4 (*"Repeated CLI flags -> Usage error, exit 4"*); Spec §1 (canonical decimal generator arguments); Errata E05
- **Concrete counterexample:**
  1. Running `np-gen --seed 1 --seed 2 ...` with Go's `flag.NewFlagSet(..., flag.ContinueOnError)` silently overwrites `--seed` to `2` and returns `err == nil` (exit 0), directly violating PI-4.
  2. If `np-gen` defines integer flags with `flag.Int64Var`, Go's `flag` calls `strconv.ParseInt(s, 0, 64)` (base 0), silently accepting `--seed 0x2a`, `--seed 010` (octal), `--seed +42`, and `--seed 1_000` instead of canonical decimal.
  3. Running `np-gen --dataset-id x ... extra_arg` causes `flag.FlagSet.Parse` to stop at `extra_arg` and return `nil` unless `fs.NArg() > 0` is explicitly rejected.
  4. `flag.FlagSet` writes default parse diagnostics to stderr unless `fs.SetOutput(io.Discard)` is set.
- **Smallest fix:** Update §7.3 so `np-gen` either uses a small custom strict argument parser (matching `engine/src/cli.rs`) or wraps `flag.FlagSet` with: `SetOutput(io.Discard)`, custom string-backed `flag.Value` types that record seen flags (rejecting duplicates per PI-4) and validate canonical decimal strings strictly, explicit rejection of `fs.NArg() > 0`, and mapping `flag.ErrHelp` and all parse errors to exit 4 with sanitized stderr.
- **How to verify the fix:** Review updated §7.3 and add unit/CLI tests in B3 for repeated flags, extra positional args, `--base-time` + `--base-now` together/neither, and non-canonical integers (`0x10`, `010`, `+1`).

#### P1-3: Missing task ownership for `recipes.py`, `mutants.py`, non-C1–C5 mutant patches, and `.gitignore` modification
- **Priority:** P1 (task dependency & approval-rule gap; must be fixed before M1-A)
- **Plan section:** §4, §6 (Tasks A1–A8), §7.2 (Tasks B1–B8), §8 (Task C7), §9.2, §10, §11 (M1-D.2)
- **Conflicting document section:** `AGENTS.md` (*"Do not ... alter existing configuration ... never overwrite existing AGENTS.md or .gitignore without checking"*); VPlan V15 & V16
- **Concrete failure:**
  1. Task A8 freezes hashes of *"Every fixture and recipe output"*, which depends on `tests/harness/recipes.py` existing prior to A8—yet `recipes.py` is never assigned to any task in A1–A8 (or B/C/D).
  2. `tests/harness/mutants.py` and the mutant patches for M1-A (harness fingerprint/namespace mutants) and M1-B (Go generator wrong unit / unsorted `expected_logical`, Rust V03/V04/V18/E01/E05 mutants) have no authoring task: Task C7 covers only *"Targeted mutants for C1–C5"*, and M1-D.2 assumes all mutants already exist. Also §9.2 describes *"copies the source to scratch, applies one patch, builds it"* without distinguishing that mutants span three toolchains/targets: Go (`simulator/`), Rust (`engine/`), and Python (`tests/harness/`).
  3. Section 10 casually states *"M1-A adds `/build/` to `.gitignore`"*, omitting it from Task A1's deliverable table and explicit configuration-change approval.
- **Smallest fix:**
  1. Add `recipes.py` to Task A7 (before A8).
  2. Explicitly list appending `/build/` to `.gitignore` (preserving existing rules) in Task A1 so M1-A authorization explicitly covers it.
  3. Assign `mutants.py` and each phase's mutant patches explicitly (e.g., harness mutants in A7, Go/Rust parser/CLI/E01 mutants in B8 or a dedicated task, C1–C5 mutants in C7, and specify per-target Go/Rust/Python execution in §9.2).
- **How to verify the fix:** Trace every file listed in §4 and every mutant row in §9.2 to an explicit task in §6/§7.2/§8 before approving M1-A.

#### P1-4: Harness specification (§6) lacks explicit modes for non-JSON CLI cases (E05, output failure), negative harness-rejection cases (`pair-replaced`, `binding-altered`), and Python strict-type traps
- **Priority:** P1 (harness correctness gap; must be fixed before M1-A Task A7)
- **Plan section:** §6 (Harness behavior, Harness self-tests), §9.1 (V01, E05), §9.3 (Output failure)
- **Conflicting document section:** Errata E05 (usage errors exit 4, empty stdout, harness rejects as result); Spec §6 & VPlan V08/V16 (output failure exit 4, harness rejects nonconforming/truncated JSON); VPlan V01 (`pair-replaced` certified by evaluator, rejected by harness)
- **Concrete failure:**
  1. Section 6 Steps 4–5 unconditionally parse stdout as one JSON object and compare it to `expected.json`. Under that pipeline, E05 (`usage-*`, empty stdout) and V16 output failure (closed pipe) cannot pass as test cases unless `case.json` defines an explicit CLI/non-result mode verifying exit 4, empty/rejected stdout, and sanitized non-empty stderr.
  2. For V01 `pair-replaced` and `binding-altered`, Step 1 (fingerprint check) and Step 2 (namespace binding check) are *supposed* to fail—and for `pair-replaced` the harness must also prove that `np-eval` itself certifies the tampered pair (`complete`/exit 0) while external acceptance rejects it. Section 6 does not define how `case.json` represents these expected-rejection cases without colliding with `FINGERPRINTS.sha256`.
  3. In Python, `bool` is a subclass of `int` (`True == 1` and `False == 0` evaluate `True`), and `json.loads` accepts `NaN`/`Infinity` unless `parse_constant` rejects them. Without explicit `type(a) is type(b)` checks and strict non-standard constant/BOM/trailing-data rejection in `compare.py`, a buggy evaluator emitting `"result_version": true` would pass equality checks.
- **Smallest fix:** Extend §6's harness specification with three explicit `case.json` modes (`evaluator_result`, `cli_non_result` for E05/output-failure, and `harness_rejection` for `pair-replaced`/`binding-altered` referencing the original baseline entry), and require `compare.py` to enforce exact Python type identity (`type(a) is type(b)`), reject `NaN`/`Infinity`/BOM/lone surrogates/trailing data, and add a `bool`-vs-`int` (`true` for `1`) case to harness self-tests.
- **How to verify the fix:** Verify §6 defines all three harness modes and that Task A7 self-tests include `bool`-for-`int`, `NaN`, E05 non-result rejection, and `pair-replaced`/`binding-altered` rejection.

#### P1-5: Multi-pass manifest parser (§7.1) omits Pass 2 worst-case memory bounds, Pass 1 inline surrogate checks, Pass 3 decoded-key matching, and E01 step 4a/4c boundary for `business_content`
- **Priority:** P1 (specification conformance & memory risk; must be fixed before M1-B Task B7)
- **Plan section:** §7.1 (Why a hand-written scanner), §12 (PI-1)
- **Conflicting document section:** Errata E01 steps 2–4; Spec §2 & §4 (strict Unicode/surrogates, decoded keys, 4 GiB RSS cap)
- **Concrete counterexamples:**
  1. **Pass 1 surrogates:** E01 step 2 requires first fault in byte order between depth 33 (`RESOURCE_LIMIT`) and syntax/encoding (`MANIFEST_INVALID`). If Pass 1 scans strings superficially and defers escape/surrogate-pair validation to Pass 2 or Pass 4, then `{"a":"\uD800","b":[[[...33 deep...]]]}` would wrongly return `RESOURCE_LIMIT` instead of `MANIFEST_INVALID`.
  2. **Pass 2 memory on adversarial many-key manifests:** A 128 MiB flat object `{"aaaa":0,"aaab":0,...}` holds ~14.9M distinct 4-char keys. A naive `HashSet<String>` (heap-allocating each key + power-of-two table doubling) can spike to ~1.5–2.0 GiB RSS, and even worse if per-object sets for closed sibling objects are retained rather than dropped/cleared on `}`.
  3. **Pass 3 decoded keys & independent array checks:** In `{"expected\u005flogical":[...100001 items...]}`, comparing raw unescaped bytes against `"expected_logical"` misses the cap and lets step 4 return `MANIFEST_INVALID` instead of `RESOURCE_LIMIT` (E01 step 3). Similarly, if `"expected_logical": 123` (wrong type) appears before `"expected_attempts": [...100001 items...]`, Pass 3 must still inspect `expected_attempts` and return `RESOURCE_LIMIT` before step 4 rejects `expected_logical`.
  4. **E01 step 4a vs 4c boundary:** PI-1 classifies `node_count * observations_per_node <= 100000` in step 4a (before window count), leaving unspecified whether cross-field checks inside `expected_logical[*].business_content` (`packets_lost <= packets_sent`, `interval_start` underflow) also run in 4a (`MANIFEST_INVALID`) or in 4c (`RESOURCE_LIMIT` when `window_count > 100000`).
- **Smallest fix:** Update §7.1 to specify:
  - Pass 1 validates UTF-8, JSON escapes, and surrogate pairs inline in byte order.
  - Pass 2 borrows unescaped keys as `&str` (`Cow<'a, str>`), tracks only active ancestor objects on the nesting stack (max depth 32), and clears/drops each object's set upon `}`.
  - Pass 3 decodes top-level keys before matching `"expected_logical"` and `"expected_attempts"`, checking both arrays independently before step 4.
  - Explicitly state the exact 4a vs 4c placement for all cross-field checks (both `node_count * observations_per_node` and `business_content` cross-field checks), ideally keeping 4a strictly single-field schema/type/scalar-bounds + profile nullability and 4c for all cross-field invariants (see PI-1 recommendation in §5).
- **How to verify the fix:** Add unit/curated cases in B7 for: lone surrogate before depth 33, escaped `"expected\u005flogical"` >100k, wrong-type `expected_logical` + >100k `expected_attempts`, and a 128 MiB many-key manifest memory test at Gate B.

#### P1-6: Specific mandatory subcases in VPlan V03, V04, V05, V07, V08, and V16 are not explicitly covered by §9.1 / §9.3
- **Priority:** P1 (verification coverage gap; must be fixed before M1-A Task A6)
- **Plan section:** §9.1 (Requirements to cases), §9.3 (Limits and failures)
- **Conflicting document section:** VPlan §2 (V03, V04, V05, V07, V08, V16) and Spec §2, §4, §5
- **Concrete gaps:**
  1. **V03:** *"One case per VPlan row, plus adjacent pairs"* risks covering only the 10-row V03 compound table and missing mandatory subcases listed in the VPlan V03 matrix row: UTF-16/UTF-16 BOM, non-object root (`[]`, scalar), trailing non-whitespace (`{...}x`), explicit `null` `ingested_at`, wrong-case field (`Dataset_id`), missing required field when `schema_version` is `1`, `Infinity`, fraction (`1.0`) on a uint field, and escaped duplicate key (`"bytes\u005fdelta"`).
  2. **V04:** `65536-cr-eof` tests CR at EOF (which triggers `LINE_TOO_LARGE`), but no V04 case tests a **mid-line standalone CR** or **double CR before LF (`\r\r\n`)** within the 65,536-byte cap. Because `0x0D` is legal RFC 8259 JSON whitespace, `{"schema_version":1,...}\r\r\n` must remain a valid record whose `raw_line_sha256` includes the first `\r`—a direct test of the CR hold-back state machine in §7.2.
  3. **V07:** None of the 5 named cases (`reject-swapped-for-duplicate`, `content-altered`, `extra-equivalent`, `missing-equivalent`, `logical-missing`) populates `unexpected_logical_ids` with an in-window extra valid event (only `actual-out-of-range` in V13 would incidentally populate it).
  4. **V05:** The expected column mentions `FIELD_SHAPE`, yet all 10 named cases exercise bounds/`DOMAIN_RANGE` (add explicit lexical `FIELD_SHAPE` contrast such as negative/fraction/exponent alongside `digits-400`).
  5. **V08:** Spec §5 states *"Planned CONFLICT always yields non-complete (actual conflict => conflicted; absent actual conflict => incomplete due to mismatch)"*, but §9.1 only tests `conflict-planned` with an actual conflict, not the planned-conflict-without-actual-conflict case (`incomplete`/exit 3).
  6. **V16 (§9.3):** Includes a failing-reader unit test for partial **input** read (`INPUT_IO`, null input hash), but omits the matching failing-reader unit test for partial **manifest** read (`MANIFEST_IO`, null manifest and input hashes, null `dataset_id`) required by E01 step 1; also clarify that the 256 MiB exact sparse-input case plans the single `LINE_TOO_LARGE` attempt so it verifies `complete`/exit 0 with full input hash per E03, and that row 6 tests 100,001 items for **both** `expected_logical` and `expected_attempts`.
- **Smallest fix:** Expand §9.1 and §9.3 tables explicitly to list these concrete subcases (about 8–10 small curated cases + 1 unit test).
- **How to verify the fix:** Cross-check the updated §9.1/§9.3 tables against every clause of VPlan §2 before approving M1-A.

#### P1-7: `"sum in i64"` mutant conflicts with `overflow-checks = true` and the "no crash" mutant rule, plus three mutant-to-case mapping defects in §9.2
- **Priority:** P1 (verification harness failure; must be fixed before mutant authoring)
- **Plan section:** §8 (Arithmetic), §9.2 (Mutants)
- **Conflicting document section:** VPlan V15 (*"Each mutant must fail relevant assertion, not only crash or formatting check"*); Plan internal conflict between §8 and §9.2
- **Concrete failures:**
  1. Section 8 enables `overflow-checks = true` in the release profile, and §9.2 requires that a mutant *"builds, runs normally and gives a wrong answer... A compile error or crash does not count."* If the `"sum in i64"` mutant replaces `i128` addition with bare `i64` `+`, V12 (`two-max`) panics (exit 101) and fails the mutant-caught rule! It must explicitly use `i64::wrapping_add` (wrong sum `-2`, exit 0) or `i64::checked_add` (wrong `ARITHMETIC_ERROR`, exit 4).
  2. `"count null as a sample"` is mapped to `V11, V14`, yet VPlan's V14 fine/coarse fixtures (`[1,100]` and `[2,3,4]`) contain no `null` latency sample—so the mutant will pass V14 unless V14's fixture explicitly includes a `null` latency observation (or this mutant targets V11 only).
  3. `"Drop earlier equivalent duplicates"` is mapped to `V06, V08`, yet none of the non-conflict V08 cases in §9.1 contains an equivalent duplicate (only `conflict-planned` if constructed as `xxy` would lose an attempt); map it to exact case IDs (`xx-equivalent`, `xxy`/`conflict-planned`).
  4. `"Keep hashing after the attempt cap | E01 control (b)"`: E01 control (b) only catches this if the mutant actually emits a non-null `input_sha256` (continuing to hash while still returning `null` would not change output). Reword to *"Continue hashing to EOF and emit non-null `input_sha256` after attempt cap"*.
- **Smallest fix:** Clarify those four mutant definitions and exact case bindings in §9.2 (and include a `null` latency observation in the V14 nested fixture if keeping V14 on `"count null as a sample"`).
- **How to verify the fix:** Review §9.2 against §8 and §9.1 so every mutant produces a deterministic non-crashing wrong answer in every case listed in its "Must fail" column.

---

### P2 Findings

#### P2-1: Operational resource details for 100k-attempt Python oracle runs, `mutants.py` scratch `CARGO_TARGET_DIR`, and Gate B memory measurement
- **Priority:** P2 (useful operational clarification; does not block design)
- **Plan section:** §5, §7.2 (Gate B), §9.2, §9.3, §10
- **Conflicting document section:** Threat Model (<=4 GiB RSS, <=2 GiB scratch across sequential processes)
- **Details & smallest fix:**
  1. **100k-attempt oracle memory/speed (§9.3):** A 100k-attempt snapshot is ~34 MiB JSONL + ~72 MiB manifest + ~43.5 MiB JSON result. A pure-Python byte-by-byte loop scanner on ~106 MiB can take 30–100s+ and ~1.5–2.0 GiB RSS; running `oracle.py` in-process inside `run.py` while holding both parsed 43.5 MiB JSON dicts could push combined RSS near 3–4 GiB. Specify that `run.py` executes `oracle.py` and `np-eval` as separate sequential subprocesses (measuring each with `/usr/bin/time -l`) and that `oracle.py`'s strict scanner uses compiled regex / C-level slicing rather than per-byte Python loops.
  2. **`mutants.py` scratch disk (§9.2):** Building ~25 Rust mutants in separate scratch directories without a shared `CARGO_TARGET_DIR` can exceed 2 GiB scratch (25 × ~200+ MiB). Specify a single shared `CARGO_TARGET_DIR` inside `$NP_SCRATCH` and immediate deletion of each mutant's source copy after its run.
  3. **Gate B memory measurement (§7.2):** At Gate B, M1-C does not exist yet so `make profile` cannot run end-to-end. Specify that Gate B measures RSS using a dedicated parser/framing test binary or `cargo test --release` harness over the 128 MiB manifests (space-padded and many-key) and 256 MiB sparse input drain.

#### P2-2: Minor implementation and build hygiene details (`np-gen` atomic publishing, `make build` binary copy, `#![forbid(unsafe_code)]`, baseline commit note, earlier Rust practice)
- **Priority:** P2
- **Plan section:** §4, §7.3, §10, §11
- **Details & smallest fix:**
  1. **`np-gen` no-overwrite (§7.3):** On POSIX/macOS, `os.Rename` overwrites an existing target. Create temporary files in each target's parent directory (avoiding cross-filesystem `EXDEV`), reject `--out-input == --out-manifest` (after path cleaning), and use `os.Link`+`os.Remove` (or `O_CREATE|O_EXCL` lock/check) rather than relying on `os.Rename` not to overwrite.
  2. **`make build` to `build/` (§10):** Stable Cargo does not have a stable `--out-dir` flag; specify building with `cargo build --release --locked --offline` and copying `engine/target/release/np-eval` into `build/np-eval`.
  3. **`#![forbid(unsafe_code)]` (§4):** Also apply `#![forbid(unsafe_code)]` in `engine/src/main.rs` (or via `[lints.rust]` in `Cargo.toml`) so the binary crate is covered alongside `lib.rs`.
  4. **Task A4 Golden v2 `expected.json`:** Clarify that `golden-gen-v2.expected.json` is derived by hand in A4 (extending A2) and then cross-checked by `oracle.py` in A5.
  5. **Baseline commit header:** Plan header cites `6f8dace...`, while commit `49cfe9d` froze the plan on top of `7e0b227`; note the exact M0 baseline vs plan-revision commit in revision 0.2.
  6. **Rust hands-on learning (§11):** One debugging exercise in M1-D meets Spec §7's minimum, but adding an optional small owner-authored task in M1-B or M1-C (e.g., implementing `time.rs` or nearest-rank in `aggregate.rs`) would reduce passive reading during the heaviest Rust checkpoints.

### P3 Findings
None.

---

## 4. Answers to the Ten Review Questions

1. **Coverage (V01–V18, E01–E05):** Mostly strong—all 18 V-items and 5 E-items are mapped, and E01–E05 are well integrated. However, specific mandatory subcases are missing or underspecified in §9.1/§9.3: V03 matrix items beyond the 10 compound rows, V04 mid-line CR / `\r\r\n`, V05 `FIELD_SHAPE` contrast, V07 `logical-unexpected` (`unexpected_logical_ids`), V08 planned-conflict-without-actual-conflict, and V16 partial-manifest `MANIFEST_IO` + 100,001 items for both manifest arrays (**P1-6**). Also note V13 `start-2000` must choose a `window_us` that does not divide `10957 * 86,400,000,000` (e.g., 7 hours = `25200000000` us, whose aligned bucket starts `1999-12-31T19:00:00.000000Z`), since 1-minute/1-hour/1-day windows align exactly on `2000-01-01T00:00:00Z`.
2. **Expected results (§7.3, §9.1, §9.3):** All stated statuses, reasons, exit codes, and hash nullability rules match the Spec and Errata E01–E05 (`V06/E02`: `0, 0, 3, 2...`; `V13`: `0, 0, 4, 3, 2, 0, 0`; `E01` controls (a)–(e); `E03` row limits vs run limits; `E05` usage exit 4). One clarification needed in §9.3 row 4: state that the exact 256 MiB sparse-input case plans the single `LINE_TOO_LARGE` attempt so its expected status is `complete`/exit 0 with full input hash.
3. **Oracle independence (§5):** The M1-A isolation rules (separate agent, fresh session, freeze commit before production code, hand calculations first, OpenSSL/`bc` cross-check for golden v2, excluding `M1_SPEC_CLOSURE_Claude_Code.md`) are well-designed, **but one-way**: nothing stops the production author from reading `oracle.py`/`refgen.py` during M1-B/M1-C, which would allow shared unnoticed bugs (**P1-1**).
4. **Parser design (§7.1):** The 4-pass structure matches E01's phase order well, the DOM memory argument is actually *conservative* (see §5 below), and a hand-written byte scanner is clearly justified. However, Pass 1 must validate escapes/surrogates inline in byte order, Pass 2 needs an explicit memory-bounded strategy (`Cow<'a, str>` + stack-scoped sets) against 128 MiB many-key objects, Pass 3 must match decoded keys and check both arrays independently, and E01 step 4a vs 4c needs a crisp boundary (**P1-5**).
5. **Harness and mutants (§6, §9.2):** The harness has three gaps that could let bad behavior slip through or block legitimate cases: `FINGERPRINTS.sha256` mixing ephemeral recipes with `shasum -c` (**P0-1**), missing explicit harness modes for E05/output-failure and V01 `pair-replaced`/`binding-altered`, and Python `bool == int` / `NaN` traps (**P1-4**). For mutants, `"sum in i64"` can panic under `overflow-checks = true` and fail the no-crash rule, three other mutant-to-case mappings need tightening (**P1-7**), and `mutants.py` must handle Go, Rust, and Python targets while sharing `CARGO_TARGET_DIR` (**P1-3, P2-1**).
6. **Order and gates:** All approval gates are respected—no code, fixture generation, or tool install occurs before explicit owner authorization, and M1-A freezes before any production code. Task dependencies have three gaps: `recipes.py` is needed before A8 but unassigned, `mutants.py` and M1-A/M1-B mutant patches have no authoring task, and `.gitignore` editing should be explicitly listed in A1 (**P1-3**).
7. **Tools and dependencies (§3):** All pinned versions (`Rust 1.101.0`, `Go 1.27.5`, `Python 3.14.11`, `sha2 0.11.3` [MSRV 1.88], `serde 1.0.230`, `serde_json 1.0.157`, `proptest 1.12.0`) were verified valid, compatible, and minimal. Local inspection confirms `rustup 1.25.1` and `rustc 1.62.0` are both `x86_64` binaries under Rosetta 2 on `arm64` macOS, validating why `rust-toolchain.toml` is avoided and why `RUSTUP_TOOLCHAIN=1.101.0-aarch64-apple-darwin` + `rust-version` is the right project-scoped approach. Note that `rustup 1.25.1` (July 2022) may require an owner-approved `rustup` update at M1-B if it fails to fetch `1.101.0-aarch64-apple-darwin`.
8. **Resources (4 GiB RSS, 2 GiB scratch):** Achievable for `np-eval` (100k attempts should stay around ~200–350 MiB RSS in Rust; 128 MiB manifest stays well under 4 GiB once Pass 2 is bounded per **P1-5**). Two hidden risks to guard against: running Python `oracle.py` + `compare.py` in-process on 100k attempts (~106 MiB inputs + ~43.5 MiB JSON result) and building ~25 Rust mutants without a shared `CARGO_TARGET_DIR` (**P2-1**).
9. **Learning and effort (§11):** Effort of 5.5–7.5 learning days is far more realistic than the Master Plan's 4–5 day hypothesis (likely closer to the 6–7.5 day end given ~70+ fixtures, a strict Python oracle scanner, and a strict Rust scanner/manifest validator), and re-estimating at Gate B is right. The plan meets Spec §7's minimum hands-on learning requirement via the M1-D debugging exercise, with an optional small earlier Rust exercise suggested (**P2-2**).
10. **Scope:** Cleanly bounded to M1. Zero Kafka, databases, containers, async/Tokio, network services, or M2+ scope creep.

---

## 5. Second-Opinion Assessments & Recommendations (D1–D5, PI-1–PI-4)

### Recommendations on Owner Decisions (D1–D5)

| ID | Recommendation | Rationale |
|---|---|---|
| **D1** | **Accept, with symmetric isolation added (P1-1)** | Claude Code wrote the plan and closure scratch evaluator, so a fresh Codex or Antigravity session should author M1-A. Add the symmetric ban preventing the production author from reading `oracle.py`/`refgen.py`, and clarify the M1-A reading list. |
| **D2** | **Accept native arm64 Rust at M1-B** | Local `rustc 1.62.0` (`x86_64`) is unusable. `1.101.0` (2026-12-24) is acceptable for an offline, safe-Rust, 4-crate learning project; if the owner prefers avoiding a 6-day-old `.0` release in case of a `.1` hotfix, `1.100.0` is a slightly more conservative alternative (update `rust-version` accordingly). Expect a possible owner gate to update 4.5-year-old `rustup 1.25.1` (`x86_64`). |
| **D3** | **Accept, with Pass 1/2/3 hardening (P1-5)** | Hand-written byte scanner is justified by E01 depth/syntax precedence, depth 32, decoded duplicate keys, exact number tokens, and avoiding DOM memory blowup. Must bound Pass 2 memory and validate escapes/surrogates in Pass 1. |
| **D4** | **Accept PI-2, PI-3, PI-4 (with Go CLI fix P1-2); refine PI-1** | See PI-1–PI-4 evaluation below. |
| **D5** | **Accept 5.5–7.5 learning days; re-estimate at Gate B** | Realistic working range for strict dual-scanner verification + full fixture matrix; matches ADR-004's flexible schedule without compromising P0 coverage. |

### Evaluation of PI-1 to PI-4

- **PI-1 (`node_count × observations_per_node > 100,000` vs `window_count > 100,000`):** **Genuine small ambiguity in E01 step 4.** E01 step 4 places *"scalar domain/lexical bounds and profile rules"* before window count (`MANIFEST_INVALID`) and *"remaining semantic cross-field invariants ... grid"* after window count (`RESOURCE_LIMIT`). Because `node_count × observations_per_node <= 100,000` is a cross-field constraint on `generator_config`, either phase is defensible—**however**, placing it in step **4c** (so `RESOURCE_LIMIT` wins, keeping 4a strictly single-field schema/type/scalar-bounds + profile nullability and 4c for *all* cross-field checks including `business_content` `packets_lost <= packets_sent` and `interval_start` underflow) is cleaner and avoids splitting `generator_config` cross-field checks across two phases. Whichever side the owner chooses, document the exact 4a/4c boundary for both oracle and engine.
- **PI-2 (`np-gen` exit codes 0 or 4):** **Genuine gap in Spec** (Spec §1/§6 define `np-eval` exit codes, not `np-gen`). **Accept**—0/4 aligns with `np-eval` and E05.
- **PI-3 (`--base-now` with explicit windows):** **Already answered by Spec §1** (Spec §1 mandates explicit `window_us/start/end` and rejecting intervals outside the declared analytical range, with `--base-now` resolving `base_time` once). **Accept** as a faithful confirmation of Spec §1.
- **PI-4 (Repeated CLI flags -> usage error, exit 4):** **Genuine gap** (Spec §6 delegates CLI flag rules to the plan). **Accept**, and fix §7.3 so Go's `np-gen` actually enforces it rather than relying on `flag.ContinueOnError` alone (**P1-2**).

### Second Opinion on Author's Four Technical Claims (Brief §4)

1. **Manifest memory (~2 GiB+ for JSON tree):** **Sound—in fact conservative.** On 64-bit Rust, `size_of::<serde_json::Value>()` is 32 bytes. A 128 MiB `[0,0,...]` array contains ~67.1M elements = 2.0 GiB exact for the backing `Vec` alone; during capacity doubling from $2^{26}$ to $2^{27}$, `Vec` briefly holds 2.0 GiB + 4.0 GiB = **~6.0 GiB peak RSS**, breaching the 4 GiB limit. However, the plan overlooked **Pass 2's** worst-case memory on a 128 MiB flat object with ~14.9M unique keys (**P1-5**).
2. **Library behavior claims (`serde_json`, `clap`, Go `flag`, Rust `stdout`):**
   - `serde_json` depth limit 128 (`remaining_depth: 128` in `de.rs`): **Verified accurate.**
   - `clap` usage exit code (`USAGE_CODE = 2` in `clap_builder/src/util/mod.rs`): **Accurate for `.parse()`**, though `try_parse()` *could* map errors to exit 4; skipping `clap` is still clearly right for a 2-flag CLI to keep dependencies minimal.
   - Go `flag` default exit 2: **Accurate** for `ExitOnError`, **but incomplete**—`flag.ContinueOnError` still allows repeated flags (breaking PI-4), base-0 `flag.Int64` accepts hex/octal/`+`/`_`, and trailing positional args are ignored unless checked (**P1-2**).
   - Rust `stdout` (`sanitize_standard_fds` + closed pipe): **Verified accurate.** Rust's Unix startup opens `/dev/null` for closed fd 0/1/2 (`sanitize_standard_fds`) and sets `SIGPIPE` to `SIG_IGN` by default, so a closed pipe returns `ErrorKind::BrokenPipe` on `write_all`/`flush` (whereas `println!` panics).
3. **Rust 1.101.0 freshness (released 2026-12-24):** **Reasonable, with minor caveat.** Verified released 2026-12-24 and well above `sha2 0.11.3`'s MSRV 1.88. Low risk for a safe-Rust, 4-crate offline project, though `1.100.0` avoids any first-week `.0` compiler/Clippy regression risk if preferred.
4. **Effort (5.5–7.5 learning days):** **Reasonable judgment**, likely leaning toward 6–7.5 days once full curated fixture authoring, dual strict JSON scanners, and cross-language mutation testing are accounted for; Gate B re-estimation is essential.

---

## 6. Required Changes Before Implementation Approval

Before approving revision 0.2 (and before authorizing M1-A):
1. **[P0-1]** Split committed fixture/spec hashes (`FINGERPRINTS.sha256` checked by `make verify-approved`) from ephemeral scratch recipe hashes (`RECIPE_FINGERPRINTS.*` checked dynamically by `run.py`).
2. **[P1-1]** Add the symmetric rule barring the M1-B/M1-C production author from reading `oracle.py` and `refgen.py`, and specify the exact M1-A reading list.
3. **[P1-2]** Replace bare `flag.ContinueOnError` guidance in §7.3 with strict duplicate-flag, canonical-decimal, and extra-positional-arg rejection for `np-gen`.
4. **[P1-3]** Assign tasks for `recipes.py` (before A8), `mutants.py` + all Go/Rust/Python mutant patches, and explicit `.gitignore` `/build/` update in A1.
5. **[P1-4]** Define `evaluator_result`, `cli_non_result`, and `harness_rejection` modes in §6, plus Python `type(a) is type(b)` and `NaN`/BOM/surrogate checks in `compare.py`.
6. **[P1-5]** Harden §7.1 for Pass 1 inline escapes/surrogates, Pass 2 bounded key memory (`Cow<'a, str>` + stack-scoped sets), Pass 3 decoded-key independent array checks, and a crisp E01 step 4a/4c boundary (resolving PI-1 and `business_content` together).
7. **[P1-6]** Add the missing V03, V04 (`\r\r\n`/mid-line CR), V05 (`FIELD_SHAPE`), V07 (`logical-unexpected`), V08 (planned conflict without actual conflict), and V16 (partial manifest `MANIFEST_IO`, both 100,001 arrays, planned 256 MiB sparse row) subcases to §9.1/§9.3.
8. **[P1-7]** Fix `"sum in i64"` mutant specification (use `wrapping_add`/`checked_add`, not panicking `+`) and align the V14/V08/E01(b) mutant bindings in §9.2.

---

## 7. Remaining Risks, Verification Limitations & What Was Not Checked

- **Not executed (read-only plan review):** No code, fixtures, golden v2 hashes, `rustup` installs, Cargo fetches, memory benchmarks, or closed-pipe stdout tests were executed.
- **Unverified empirically until M1-B/M1-D:**
  - Whether local `rustup 1.25.1` (`x86_64`) can install `1.101.0-aarch64-apple-darwin` without updating `rustup` first.
  - Actual peak RSS of the 4-pass Rust manifest parser on 128 MiB adversarial manifests and of Python `oracle.py` + `compare.py` on the 100,000-attempt / 100,000-window recipes.
  - Actual host free memory/disk at execution time (Threat Model notes 24 GiB RAM / ~304 GiB disk are unverified runtime actuals).
  - Exact transitive dependency tree of `sha2 0.11.3`, `serde 1.0.230`, `serde_json 1.0.157`, and `proptest 1.12.0` (verified direct crate versions and `sha2` MSRV via public docs, not via `cargo fetch`).
- **Residual risk:** Even with symmetric isolation, both the oracle and production authors read the same approved Implementation Plan; any subtle error in plan-level clarifications (e.g., PI-1 or `case.json` expectations) requires owner review at Gate A to catch.
