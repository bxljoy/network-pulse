# M1 Implementation Plan Revision 0.2: Focused Closure Review

- **Reviewer:** Antigravity
- **Model:** Gemini (Antigravity)
- **Date:** 2026-12-30
- **Tracking:** XIA-145
- **Plan Under Review:** `docs/plans/M1_IMPLEMENTATION_PLAN.md` (Revision 0.2)
- **Commit Reviewed (`HEAD`):** `ee82d49d212b929b14964132dc006525c978d9ad`
- **Ancestry Verified:** Approved M0 baseline `6f8dace33df54dcb4038cede5442052610baad5e` and Revision 0.1 baseline `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0` exist as valid commits; working tree was clean prior to saving this report.

---

## 1. Verified Document Fingerprints (SHA-256)

All 6 review inputs (Brief §1 plus the Closure Review Brief itself) and all 11 protected baseline files (Brief §2) were verified locally via `shasum -a 256` before analysis. Every hash matched identically:

### Review Inputs (Brief §1)

| File | Verified SHA-256 | Match |
|---|---|---|
| `docs/plans/M1_IMPLEMENTATION_PLAN.md` (rev 0.2) | `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077` | OK |
| `docs/reviews/m1-plan/M1_PLAN_REVISION_RESOLUTION.md` | `36bf47e3566ed7dca37d3f900b64d16b1175d9027928ba6dacea0f27e953b77f` | OK |
| `docs/reviews/m1-plan/M1_PLAN_CONSOLIDATED_REVIEW.md` | `78272ed0df8fce91b72dd0bd2ca23a6a2d447892ba02c05fab836aa4f30ec160` | OK |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Codex.md` | `4c293c990f7e99e54c6b188903cb979c96563cf4322be16537315cc97cd164f8` | OK |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Antigravity.md` | `94489f3f4c1d700c18a997a41db0abaaf422dfe9cf845fa1bbc4446c7dc303dc` | OK |
| `docs/reviews/m1-plan/M1_PLAN_CLOSURE_REVIEW_BRIEF.md` | `4ec5fda909aa893e427ab96e69f9156575aa2ebb66d4a0955f864fdafd59342e` | OK |

### Protected Baseline (Brief §2)

| File | Verified SHA-256 | Match |
|---|---|---|
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | OK |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | OK |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | OK |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | OK |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | OK |
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | OK |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | OK |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | OK |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | OK |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` | OK |
| `docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md` | `f386674ed260b75bad9bbc4d336cb44079c781415482d2308b934367ed19c39a` | OK |

**Oracle independence preserved:** `M1_SPEC_FINAL_CLOSURE_REPORT.md` was verified by SHA-256 only and not opened. `docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md`, scratch evaluators, and peer revision 0.2 closure reports were not opened. No golden v2 hashes, measurements, or expected outputs were computed or recorded.

---

## 2. Final Verdict & Owner Approval Recommendation

- **Final Verdict:** `APPROVED WITH CHANGES`
- **Owner Approval Recommendation:** **Do not approve revision 0.2 (`3a11efd5...`) unmodified**, because two small, surgical P1 defects affect M1-A (one new omission in the §5.2 M1-A task brief section allowlist, and one missing wrong-integer `schema_version` subcase in §9.2 `V03-18..22`). Revision 0.2 cleanly closes **every** P0 architectural, verification-root, E01 phase-order, harness-mode, mutation, bootstrap, resource-design, and CLI-publishing issue from revision 0.1 with zero P0 findings. Once those two 1-line P1 edits are applied and the resulting plan SHA-256 is recorded, the owner can approve the plan directly without another closure review round.

---

## 3. Closure Status of R01–R09

Evaluated directly against `docs/plans/M1_IMPLEMENTATION_PLAN.md` (revision 0.2) and `docs/reviews/m1-plan/M1_PLAN_CONSOLIDATED_REVIEW.md`:

| ID | Priority | Result | Plan Evidence | Verification Notes & Anything Missing |
|---|---|---|---|---|
| **R01** | P0 | **CLOSED** | §§2.4, 4.1, 4.2, 6.5, 6.6, 9.2 (`V01-09..12`), 9.4 (`M01–M03`), 10.1 | External `APPROVED_ROOT` (SHA-256 of `FINGERPRINTS.sha256`, recorded on Linear outside the repo, non-circular, no default, missing value fails `SETUP`) guards every acceptance entry point (`verify-approved`, `verify`, `verify-limits`, `mutants`). Committed files in `FINGERPRINTS.sha256` (`shasum -c` clean-checkout compatible) are separated from ephemeral scratch outputs in `RECIPE_FINGERPRINTS.json` (one recipe at a time; missing paths marked `"absent": true`). Unlisted files under `tests/fixtures/` or `tests/approved/` fail `FINGERPRINT`. All four tampering controls (`V01-09..12`) and approval self-tests (§6.6) fail at their intended named stages (`FINGERPRINT`, `NAMESPACE_BINDING`, `APPROVAL_ROOT`) with unmodified passing controls. |
| **R02** | P0 | **PARTIAL** | §§6.6, 6.7, 9.1–9.4 | Replaced V/E label counting with per-subcase stable IDs and exact observables in frozen `COVERAGE.json`; deleting a single variant fails `run.py coverage --gate X` naming the ID even when its parent V label remains (§6.6, §9.1). Sampled every V01–V18 item (≥2 subcases each) and every E01–E05 control (see §3.1 below). **One remaining gap (P1-2):** `V03-18..22` (`v03-version`) covers `#missing`, `#null`, `#string-1`, `#1.0`, and `#1e0`, but omits a wrong canonical integer `schema_version` (e.g., `schema_version: 2`, required by VPlan V03 `schema_version wrong/missing/1.0`). |
| **R03** | P0 | **CLOSED** | §§6.4, 6.5, 6.6, 9.3 (`V16-21..27`), 9.4 (`M01–M31`), 10.2 | Four explicit case modes (`evaluator_result`, `generator_output`, `cli_non_result`, `harness_rejection`) and ordered rejection stages prevent passing for the wrong reason; signals, crashes, timeouts, exit 101, and `SETUP` errors never pass. Strict parser rejects BOM, invalid UTF-8, lone surrogates, duplicate decoded keys, floats/exponents, `NaN`/`Infinity`, and trailing data; `compare.py` enforces `type(a) is type(b)` (caught by `M04` and §6.6 self-tests). Missing-path cases use `absent` recipes + normative I/O assertions. Direct opener (`V18-16`/`M16`) and counting reader (`V16-24`/`M15`) prove no-input-open and no-read-after-cap independently of emitted hashes (`M14`). Closed-pipe stdout failure has normal-stdout control and requires exit 4 (`V16-26`, `V16-27`). All 31 mutants (`M01–M31`) produce normal wrong values (including `M31` via `i64::wrapping_add` → `-2`, avoiding `overflow-checks` panic) in named detectors, separated by Go/Rust/Python target with clean rerun. |
| **R04** | P0 | **CLOSED** | §§7.3, 9.3 (`E01-01..09`, `V16-15`), 9.4 (`M12`, `M13`), 12 | §7.3 matches E01 steps 1–4 and approved PI-1 cleanly: raw cap read (128 MiB+1) → Phase 1 inline lexical/UTF-8/escapes/surrogates/depth → Phase 2 decoded duplicates → Phase 3 object root + independent decoded-key length check on both arrays → Phase 4a single-field schema/types/scalars + profile nullability → Phase 4b window range/alignment → Phase 4c aligned window count cap (checked arithmetic, no prior bucket allocation) → Phase 4d all cross-field semantic invariants (including generator product, `packets_lost <= packets_sent`, interval-start underflow, recomputed hashes, and attempt reason/ID-disposition agreement). All 9 paired controls (`E01-01..09`) and `M12`/`M13` match E01 and PI-1. |
| **R05** | P1 | **CLOSED** | §§2.2, 2.3, 2.4, 6.1, 7.1, 8, 11 | Entry checklist (§2.2) cites historical sign-offs (XIA-142, XIA-143, XIA-144, baseline evidence) as satisfied without reopening them, and explicitly blocks A1 until closure review, exact plan SHA-256 approval, and separate M1-A authorization are all recorded. Authorization table (§2.3) bounds files, local Git actions, and installs/network per checkpoint (no remote push, no global default change, `rustup` update separately gated, `/build/` `.gitignore` append explicitly scoped to A1). Task DAG is acyclic and every file in §4.1 and mutant in §9.4 (`A7c`, `B9`, `C7`, `M1-D.2`) has an explicit owner task and gate; `recipes.py` (`A7b`) precedes `A8a`. |
| **R06** | P1 | **PARTIAL** | §§5.1–5.5, 6.1, 6.2, 6.3 | Bidirectional reading rules (§5.2), `git archive` allowlist export, access logging in `INDEPENDENCE.md`, honest statement that single-user/single-Mac separation is a recorded process rule rather than technical isolation (§5.3), independent hand derivation of golden v2 (`A2`) committed before `refgen.py` (`A3`/`A4`) and curated expected results (`A6a`) committed before `oracle.py` (`A5`), and contract-only disagreement resolution (§5.5) are well specified. **One new regression (P1-1):** §5.2 restricts the M1-A task brief to *"only from sections 4, 5, 6, 9, 10 and 12"*, which accidentally excludes the Go/Python version pins (§3.1), the E01/PI-1 4a-vs-4d table (§7.3, referenced by §12), and the `np-eval`/`np-gen` CLI flag names, strict argument rules, and exit codes (§7.5) required by M1-A tasks `A1`, `A5`, `A6a`, and `A7a`. |
| **R07** | P1 | **CLOSED** | §§7.2, 7.3, 7.4, 7.6, 10.2 | Bounded byte scanner with one shared lexical walker, inline byte-order escapes/surrogates/depth (`V16-18`), decoded-key matching of both top-level arrays independently (`V16-12`, `V16-13`), and separate row precedence. Duplicate-key LIFO single-vector span algorithm (8-byte spans, sorted and truncated on object close, on-the-fly escape comparison) is sound: 5-byte minimum member (`"":0,`) gives ≤26.84M keys (~205 MiB spans, ~384 MiB during doubling), with no undocumented wire limit. Gate B profiles four parser workloads (`examples/parse_profile.rs`). Process/scratch controls (§10.2) enforce sequential child runs, live combined-RSS polling + `/usr/bin/time -l`, logical-byte scratch pre-checks, streamed recipes, 256 MiB stdout / 64 KiB stderr caps, canonical-hash large-result comparison (self-tested against §6.6), shared scratch `CARGO_TARGET_DIR`, and explicit polling/macOS limitations. |
| **R08** | P1 | **CLOSED** | §§2.3, 3.2, 7.1, 7.5, 9.2 (`V01-13`, `E05`), 10.1 | Rust bootstrap (§3.2) fixes the rev 0.1 lockfile deadlock (`Cargo.toml` → online `cargo generate-lockfile` → lockfile/feature/license review → `cargo fetch --locked` → offline `--locked --offline` smoke check) with `--no-self-update`, unchanged `rustup default`, explicit `1.101.0-aarch64-apple-darwin` pin everywhere, and Go `go -C simulator` with `GOTOOLCHAIN=local` / `GOPROXY=off`. Small strict hand-written CLI parsers replace Go `flag` and enforce `--name value`, canonical decimals, mutual exclusion (`--base-time`/`--base-now`), duplicate/positional rejection, sanitized stderr, and exit 4. Hard-link (`os.Link`) no-clobber publication rejects aliased paths, cleans up only invocation-owned `SameFile` targets on second-link failure, never falls back to `rename`, documents non-atomicity honestly, and tests all failure/alias scenarios in B3. Make commands and Python `-I` import handling (§6.8) are workable as written. |
| **R09** | P2 | **CLOSED** | Header, §§3.1, 3.2, 4.1, 6.8, 8, 11 | Intentional minimal dependency features (confirmed at B1 without premature optimization), replayable `proptest` seeds + regression commits + scratch replay verification, `[lints.rust] unsafe_code = "forbid"` covering both library and binary, explicit Python path/version check (`/opt/homebrew/bin/python3.14 -I -B`), optional early owner Rust exercise alongside mandatory M1-D blind-defect exercise, separate Git baseline/candidate references in header preserving historical rev 0.1 brief unchanged, and 5.5–7.5 learning-day hypothesis with Gate B re-estimation. |

### 3.1 Verification Matrix Sampling Summary (Brief §4.1, R02)

Every V item in VPlan §2 (≥2 subcases each) and every E01–E05 control was cross-checked against §9.2–§9.4:

- **V01:** `V01-01..13` map exact golden v1/v2 bytes, no `ingested_at`, repeat/fixed-now replay, seeds 0 & 42 vectors, namespace-only change, `node-9999` → `node-10000`, and isolated fingerprint/binding/root controls.
- **V02:** `V02-01..06` map both published vectors, independent key-order and `ingested_at` equivalences, payload/timestamp conflicts, and old-ID/new-tuple `IDENTITY_MISMATCH`.
- **V03:** `V03-01..42` and `V03-50..64` cover syntax/encoding/BOM/UTF-16/surrogates/depth-33, escaped & nested duplicates, shape/signed/fraction/exponent/null-`ingested_at`/wrong-case, 400- & 5000-digit magnitudes, identity, valid foreign vs wrong-ID foreign, and all adjacent-category pairs. **Missing:** single-fault wrong canonical integer `schema_version: 2` (P1-2).
- **V04:** `V04-01..11` cover LF/CRLF/no-final-LF, empty/blank, 65536 + CRLF, 65537, 65536+CR EOF, mid-line CR, `\r\r\n`, oversize-then-valid, LF→CRLF old-manifest mismatch, and read-chunk invariance.
- **V05:** `V05-01..07` cover `>2^53`, `i64::MAX`, `i64::MAX+1`, leap/bad-leap/second-60/offset, earliest interval start / latest observed time, underflow, and `FIELD_SHAPE` lexical contrasts.
- **V06 / E02:** `V06-01..09` cover equivalent `X/X` (`OK0`), `X + malformed` (`DOMAIN_RANGE`, null ID, `OK0`) and wrong planned reason (`INC3`), `X/X/Y` and `Y/X/X` across windows and processing segments, and multiple conflict IDs.
- **V07:** `V07-01..09` cover equal-total swap with null invalid ID, isolated `logical_content_mismatches` with matched input/attempts (`V07-02`), extra/missing attempts with absent-side nulls, missing/unexpected in-window logical IDs, equal-count substitution, and sorted diagnostics.
- **V08:** `V08-01..10` cover all-INVALID planned (`OK0`), wrong reason (`INC3`), planned conflict (`CON2`), planned-conflict-without-actual-conflict (`INC3`), hash-only mismatch, conflict+missing/hash (`CON2`), cap and I/O after conflict (`RE4`), and EOF requirement.
- **V09–V13:** `V09-01..03`, `V10-01..04` (unreduced `10/100`, `1/100`, null zero-sent), `V11-01..10` (all populations `0..101`, null-vs-zero, repeated `[1×19, 100]`), `V12-01..03` (exact `i128` sums & `2^53` adjacency), `V13-01..07` (empty bucket/logical, expected & actual out-of-range, conflict out-of-range, `2100-01-01` end, `1999-12-31T18:00` 7h start).
- **V14:** `V14-01..05` cover permuted delivery, segment invariance, nested fine/coarse with unequal denominators + null latency + empty bucket, repeated samples `[1,1,100]`, and `proptest` properties.
- **V15:** `M01–M31` map every required mutant family to a concrete case/test and non-crashing observable delta.
- **V16 / E03:** `V16-01..27` cover exact caps and cap+1 for row bytes, row/manifest depth (32/33), both manifest arrays (100k/100k+1), actual attempts (including LF-only 100,001st), windows (100k/100k+1), raw manifest/input bytes (including planned 256 MiB exact no-newline `OK0` per E03), partial reads of both files, counting reader, overflow unit test, and closed-pipe stdout failure.
- **V17:** `V17-01..04` cover pinned build/lint/test commands, clean offline checkout, learning notes, and owner defect exercise.
- **V18 / E01:** `V18-01..16`, `E01-01..09`, and E01 controls (a)–(e) (`V16-10`, `V16-04`, `V16-16`/`17`, `V16-09`, `V16-20`) cover every structural, scalar, semantic, and precedence rule plus injected opener (`V18-16`) and valid-but-inaccurate contrast (`V18-15`).
- **E04 & E05:** `E04-01..03` + `V01-02` cover independent hand vs `refgen.py` golden v2, required properties, and sort mutant `M06`. `E05-01..04` cover all usage variants (both CLIs, exit 4, empty stdout, sanitized stderr) and conflict exit-2 control.

---

## 4. Approved Decisions (D1–D5, PI-1 to PI-4)

| ID | Applied Correctly? | Plan Sections & Notes |
|---|---|---|
| **D1** | **Partially** (see P1-1) | §§2.1, 5.1–5.3, 6.1, 11. Roles and bidirectional separation are correctly captured; only the §5.2 M1-A brief section list needs the 1-line fix (P1-1) so Codex receives the CLI interface, phase table, and tool pins. |
| **D2** | **Yes** | §§2.1, 2.3, 3.1, 3.2. Native `1.101.0-aarch64-apple-darwin` gated behind M1-B authorization, `--no-self-update`, unchanged default, lockfile resolution/review before offline build. |
| **D3** | **Yes** | §§2.1, 3.1, 7.2–7.4. Small bounded byte scanner with explicit E01 phases and measured resources; `serde`/`serde_json` for result output (and test cross-checks) only. |
| **D4 / PI-1** | **Yes** | §§7.3, 9.3 (`E01-01..09`), 9.4 (`M13`), 12. Generator product and all cross-field checks run in 4d after aligned window count (4c). |
| **D4 / PI-2** | **Yes** | §§7.5, 9.2 (`V01-13`, `E05-03`), 12. `np-gen` exits 0 or 4 only. |
| **D4 / PI-3** | **Yes** | §§7.5, 9.2 (`V01-04`), 12. Confirms Spec §1 explicit window contract with `--base-now` resolved once and `mode: "fixed"`. |
| **D4 / PI-4** | **Yes** | §§7.5, 9.2 (`E05-02`, `E05-03`), 12. Repeated flags rejected with exit 4 in both CLIs. |
| **D5** | **Yes** | §§2.1, 2.4, 7.1, 11. 5.5–7.5 learning days as hypothesis, re-estimated at Gate B; mandatory verification never cut. |

---

## 5. Assessment of Plan Author's Four Choices (Brief §4.3)

1. **Added `generator_output` harness mode (§6.4):** **Accept — sound addition, no regression.** V01 requires verifying exact canonical two-file output from `np-gen`, which does not emit a normative evaluator JSON result on stdout. Giving generator cases their own mode keeps `evaluator_result`, `cli_non_result`, and `harness_rejection` crisp and unambiguous. (See P2-2 for a minor `INTERFACE.md` note on recipe `V01-07` hash verification.)
2. **Placing "reason and ID agree with the disposition" in phase 4d (§7.3, `E01-05`):** **Accept — consistent with E01 and PI-1, no regression.** Errata E01 step 4 places *"remaining semantic cross-field invariants ... and planned-attempt consistency"* after the window-count cap. Checking whether `expected_reason` and `event_id` agree with `expected_disposition` is a cross-field relation within an `expected_attempts` entry and part of planned-attempt consistency. Placing it in 4d keeps 4a strictly single-field (plus top-level `profile` nullability) and 4d cleanly cross-field, and `E01-05` pins both cases explicitly.
3. **2 GiB warning level at Gate B (§7.4):** **Accept — prudent guard, no contract conflict.** Explicitly stated as an early design-review warning level, not a new contract limit. Since Gate B measures parser/framing alone without reconciliation, aggregation, or the Python harness, reviewing if parsing alone exceeds half the approved 4 GiB ceiling is sensible risk management.
4. **V13-07 bucket start `1999-12-31T18:00:00.000000Z` vs Antigravity's `19:00`:** **Correct — verified mathematically.** Between `1970-01-01T00:00:00Z` and `2000-01-01T00:00:00Z` are `30 × 365 + 7 = 10,957` days (leap years 1972–1996) = `262,968` hours. Because `262,968 = 7 × 37,566 + 6`, the 7-hour epoch-aligned bucket containing `2000-01-01T00:00:00Z` starts 6 hours earlier at **`1999-12-31T18:00:00.000000Z`** (and ends `2000-01-01T01:00:00.000000Z`), inside the analytical boundary domain. The revision 0.1 Antigravity review was off by 1 hour; revision 0.2's `18:00` is exact.

---

## 6. New Regressions & Remaining Findings

### P0 Findings

None.

### P1 Findings

#### P1-1 (New regression — affects M1-A): §5.2 M1-A task brief allowlist omits the CLI interface (§7.5), E01/PI-1 phase table (§7.3), and Go/Python tool pins (§3.1)
- **Priority:** P1 (blocks M1-A start if §5.2 is followed literally)
- **Plan section:** §5.2 ("M1-A task brief"), cross-referenced by §§3.1, 6.1 (`A1`, `A5`, `A6a`, `A7a`), 7.3, 7.5, 9.2 (`V01`, `E05`), 10.1, 12 (`PI-1`)
- **Concrete failure example:** §5.2 states: *"The owner approves a short brief taken only from sections 4, 5, 6, 9, 10 and 12 of the approved plan. It leaves out the Rust and Go designs in sections 7 and 8."* However, an isolated M1-A session given only those sections never sees:
  1. `np-eval`'s flag names (`--manifest`, `--input`), `np-gen`'s 13 flag names (`--dataset-id`, `--seed`, `--base-time`, `--base-now`, `--out-input`, `--out-manifest`, etc.), the strict CLI grammar (`--name value` only, rejecting `--name=value`, `-name`, `--help`, `--`, noncanonical integers), or exit code rules — all of which appear **only** in §7.5, yet are required to build `oracle.py` (`A5`), `run.py` (`A7a`), and cases `V01-01..07`, `V01-13`, `E05-01..03` (`A6a`).
  2. The explicit 4a-vs-4d boundary table in §7.3, which §12 `PI-1` explicitly cross-references (`"(7.3)"`) and which `oracle.py` and `E01-01..09` must implement identically.
  3. The exact Go (`1.27.5`) and Python (`3.14.11`) version strings in §3.1 required to write `make versions` in `A1`.
- **Smallest fix:** Amend the single bullet in §5.2 to include the interface and pin excerpts: *"taken from sections 3.1 (tool pins), 4, 5, 6, 7.3 (E01/PI-1 phase table), 7.5 (CLI flags, argument policy, and exit codes), 9, 10 and 12, leaving out the Rust and Go implementation designs in 7.1, 7.2, 7.4, 7.6 and 8 (and Go publishing internals in 7.5)."*

#### P1-2 (Remaining R02 gap — affects M1-A): `V03-18..22` omits a wrong canonical integer `schema_version`
- **Priority:** P1 (affects M1-A curated fixture and `COVERAGE.json` freeze)
- **Plan section:** §9.2 (`V03-18..22`)
- **Concrete failure example:** VPlan §2 V03 requires `schema_version wrong/missing/1.0`, and Spec §2 defines `SCHEMA_VERSION` as *"missing schema_version or value other than exact numeric token 1 (including null, string '1', 1.0, exponent)."* Currently `V03-18..22` tests `#missing`, `#null`, `#string-1`, `#1.0`, and `#1e0`, and `V03-55..57` tests `"1"`, `1.0`, and missing — none of which is a canonical integer other than `1` (e.g., `schema_version: 2`). (`V03-53` pairs "wrong version" with a duplicate key where `DUPLICATE_KEY` wins before `SCHEMA_VERSION` is evaluated; by contrast, `V18-03` explicitly includes `version 2` for manifests.) An evaluator that checks only canonical-uint syntax on `schema_version` and forgets to check `== 1` would pass every `SCHEMA_VERSION` test in §9.2.
- **Smallest fix:** Add `#wrong-int` (`schema_version: 2`) to `v03-version` in §9.2 (e.g., expanding `V03-18..22` to six variants).

### P2 Findings (Non-blocking)

- **P2-1 (§7.4 duplicate-key sort memory):** Specify `slice::sort_unstable_by` (rather than stable `sort_by`) when sorting a closing object's span segment so Rust does not allocate an auxiliary merge/drift sort buffer (~205 MiB on ~27M spans). Non-blocking because total peak remains well under 2 GiB either way.
- **P2-2 (§6.4, §10.2 `INTERFACE.md` clarifications):** During A7a, note explicitly in `INTERFACE.md` that (a) `generator_output` checks frozen SHA-256 and byte size from `RECIPE_FINGERPRINTS.json` for recipe `V01-07` (`gen-node-10000`) rather than committing 10,000-node bytes, and (b) `RECIPE_FINGERPRINTS.json` pins the canonicalized expected result hash for §10.2 large-result comparisons so cosmetic key ordering/whitespace in `np-eval` stdout still matches.
- **P2-3 (§9.2 `V01-09`, §9.4 `M01`):** Ensure `controls/pair-replaced/` (`V01-09`) compares against its own matching `expected.json` (as `V01-12` implies: *"The V01-09 pair and its own correct result"*) so that skipping `FINGERPRINT` in `M01` transitions cleanly from `FINGERPRINT` to `accepted` rather than hitting `RESULT_MISMATCH`.

---

## 7. Remaining Blockers

Two small P1 items affecting M1-A block approving revision 0.2 (`3a11efd5...`) unmodified:

1. **P1-1 (§5.2):** Add §3.1 (tool pins), §7.3 (E01/PI-1 phase table), and §7.5 (CLI flags, strict argument policy, exit codes) to the M1-A task brief allowlist while still excluding Rust/Go implementation designs.
2. **P1-2 (§9.2):** Add a wrong canonical integer `schema_version` (`#wrong-int`, e.g., `2`) to `V03-18..22` (`v03-version`).

Both are 1-line fixes with no architectural, specification, or gate impact; once applied and re-hashed, no further review round is required before owner approval.

---

## 8. What Was Not Checked & Deferred Runtime Evidence

- **Not checked (by rule or scope):**
  - `docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md` (verified by SHA-256 only, not opened).
  - `docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md` and any peer revision 0.2 closure report (not opened).
  - Linear issue state on XIA-142 through XIA-145 (relied on the owner-approved consolidated review record and plan citations; no Linear reads/writes performed).
  - Settled M0 architecture, v0.4 Spec/VPlan/Errata semantics, and technology choices (out of scope per Brief §4.4).
- **Deferred runtime evidence (appropriately deferred to authorized checkpoints, not planning blockers):**
  - All Gate A artifacts and checks: hand calculations (`A2`), golden v2 derivation/agreement (`A4`), `oracle.py`/`refgen.py`/`recipes.py` execution, harness self-tests, `M01–M04`, and Gate A large-recipe memory/time measurements.
  - All Gate B–D empirical proofs: `rustup 1.25.1` compatibility with `1.101.0-aarch64-apple-darwin --no-self-update`, Cargo lockfile resolution/features/licenses, `parse_profile` peak RSS on 128 MiB / 256 MiB workloads, Go/Rust CLI and hard-link publishing tests, `proptest 1.12.0` seed replay, mutants `M05–M31`, full clean-checkout offline verification, and the owner Rust exercise.
