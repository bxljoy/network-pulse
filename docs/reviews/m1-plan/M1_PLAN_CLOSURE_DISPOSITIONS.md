# NetworkPulse — M1 Plan 0.2 Focused Closure Dispositions
**Date:** 2026-12-30 | **Linear:** XIA-145 | **Status:** Proposed owner dispositions; revision 0.2 is not approved. No implementation authorization.

## Evidence
- Reviewed candidate: `ee82d49d212b929b14964132dc006525c978d9ad`.
- Plan: `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077`.
- Resolution: `36bf47e3566ed7dca37d3f900b64d16b1175d9027928ba6dacea0f27e953b77f`.
- Brief: `4ec5fda909aa893e427ab96e69f9156575aa2ebb66d4a0955f864fdafd59342e`.
- Codex closure: `2b55bebe1d7cc1dd49913d3bcafd19688a43c7c0a1569ef6e40a4fb4cec1a2f5` (CHANGES REQUIRED: 4 P0, 3 P1, 1 P2).
- Antigravity closure: `d2b9ef2527c7b22d8f7078514f5b77bd842711b4f4524be404ff66e26e8538e5` (APPROVED WITH CHANGES: 0 P0, 2 P1, 3 P2).
- Independently hashed the five uploaded documents and compared the reported findings to the revised plan. The first three hashes match the frozen review pins. Both reviewers attest the local Git objects and all 11 protected fingerprints match. No local Git or runtime verification was performed in this consolidation.

## Decision
Accept the concrete remaining findings, not another architecture redesign. Retain all previously approved D1–D5 and PI-1–PI-4 decisions. R04 and R09 are closed at plan level; R06's independence design is sound except the brief allowlist omission. R01–R03 require narrow corrections; R05, R07 and R08 need precise execution details. The proposed disposition groups below consolidate the closure reports without reopening prior architecture/spec decisions.

## Final patch list (proposed revision 0.2.1)

### C01 — P0 — Acceptance preflight and independent controls
Sources: Codex P0-1; Antigravity P2-3.
- Sections 4.2, 6.4–6.6, 9.2, 9.4 and 10.1: V01-09 must compare its substituted pair to original pinned input/manifest fingerprints, yet its own correct result when testing the bypass mutant. V01-10 must first pass its own pinned bytes, then compare against the original known namespace tuple. Preserve separate evaluator-alone certification controls. Do not conflate original and candidate expectations.
- All acceptance entry points, including make verify-approved, verify, verify-limits and mutants, must check external root, listed files AND reject unlisted fixture/approval files. Two shell checksum commands alone are only diagnostic; route acceptance through full preflight. Missing root and extra file must fail via actual entry points, not only helper tests.

### C02 — P0 — Mutants must reach the intended detector
Sources: Codex P0-2; Antigravity P2-3.
- Sections 4.2 and 9.4: verify pristine harness source, approved inputs and detector definitions against original external root via a trusted runner. Patched harness M01–M04 is a scratch test subject, not a trusted acceptance path. Do not recalculate/reapprove a root to bless it. Run the unmodified harness and matching positive control first. For deliberately altered artifacts use isolated pinned control recipes and original external root as intended. Capture exact stage bypass or whole-case acceptance as appropriate, so an unrelated result mismatch cannot masquerade as a meaningful kill.
- M21 (logical count-only comparison) on V07-07 must check exact wrong logical missing/unexpected diagnostic(s), while preserving physical attempt mismatch and INC3 if those checks still fail. Do not demand impossible OK0 just because logical counts match.
- M29 exact in-bounds p95 off-by-one on n=20, e.g. [1..20], 19 -> 20 with p99 unchanged. No crash/invalid index counted.
- Preserve normal baseline and clean rerun; actual mutant execution remains at assigned gates.

### C03 — P0 — Exact assertion and mandatory coverage fixes
Sources: Codex P0-3; Antigravity P1-2.
- Section 9.2 V11-01: at n=0 sample_count and latency_sum_us are string "0"; latency_mean_us, latency_p95_us and latency_p99_us are null. Distinguish zero observations from nonzero all-null observations. Do not mark counters null.
- Add isolated wrong canonical integer event schema_version=2 -> SCHEMA_VERSION (e.g. new stable V03 ID, avoid renumbering existing IDs).
- Add independent in-cap wrong-type expected_logical and expected_attempts controls, plus orphan DUPLICATE with no VALID and unrelated rules satisfied -> MANIFEST_INVALID/4, full manifest hash, null input hash.
- Add accepted analytical-boundary range tests at actual literal lower and upper endpoints (1999-12-31T00:00:00.000000Z, 2100-01-02T00:00:00.000000Z) using valid aligned ranges within window-count cap. Preserve event-edge bucket tests.
- Update COVERAGE.json design, case references and resolution mapping, including every new variant independently. Runtime fixtures must be independently derived in M1-A, not here.

### C04 — P0 — Failed stdout and mode branching
Sources: Codex P0-4; Antigravity P2-2.
- Sections 6.4–6.6, 9.3 V16-26/27: both failed-stdout controls must assert sanitized stderr (unique distinctive path/payload markers absent), normal exit exactly 4 and no accepted result; partial stdout allowed for write failure. Preserve normal stdout positive control. Usage still requires empty stdout and sanitized stderr. A crash/signal is not success.
- Section 6.5 branch by explicit case mode; generator_output checks exact output file bytes (or frozen recipe digest and byte size), not evaluator stdout JSON; cli_non_result checks process/diagnostics; harness_rejection observes exact named stage; evaluator_result strict parse/compare.
- Pin canonical expected result hash for large-result equivalent semantic comparison, and record recipe generator file size/hash checks in INTERFACE.md.

### C05 — P1, before M1-A — Gate evidence, task dependencies and oracle inputs
Sources: Codex P1-1; Antigravity P1-1.
- Sections 5.2, 6.1, 6.7 and 9.1: allow sanitized interface excerpts from 3.1 (pins used in A), 7.3 (approved E01 phase table only), 7.5 (CLI flags/grammar/status only), in addition to prior allowed sections. Exclude Rust/Go implementation details, publishing internals, review reports, scratch evaluator and production source/output. Owner approves exported task brief; new oracle session.
- A6a is an explicit prerequisite for A5, not merely a suggested commit order. Avoid dependency cycles.
- For every case distinguish Gate A frozen definition and expected assertion, reference/oracle or refgen run, stub/injected harness test, deferred production test. At Gate A use refgen.py for generator reference checks, oracle for meaningful evaluator references, stubs for production-only process/fault behavior. Explicit V01-09/10 controls run at A with reference/stubs and provisional root as controlled test input; production confirmation at C. Never mislabel pre-freeze test root as owner-approved or mark nonexistent production tests as executed. Gate A audit includes expected coverage closure, with actual production proof required later.
- V16-05 positive cap-free framing control at B5 (no cap error and correct observations), full normative evaluator result at C/D. Split build/lint/test commands by gate; don't demand unimplemented evaluator at A or completed C behavior at B.

### C06 — P1, before affected A/B/D tasks — Memory and scratch budget
Sources: Codex P1-2; Antigravity P2-1.
- Section 7.4 use in-place unstable sort of decoded key spans (or explicitly budget sort workspace). Include raw buffer and every concurrent allocation in estimate; 2 GiB warning remains a warning, 4 GiB combined RSS/2 GiB scratch remain approved ceilings.
- Section 10.2 account for live scratch copies, build targets/cache growth and captured files. Check growth during builds/runs, combined working set of overlapping child processes, cleanup/stop on breach. Enforce scratch allowance in A harness/mutants as well as B–D; acknowledge polling limitations and record unmeasured runs. No new performance claims or infrastructure.

### C07 — P1, before M1-B — Executable bootstrap and command table
Sources: Codex P1-3 and P2-1; Antigravity P2-2.
- Section 3.2 create a minimal Cargo.toml AND minimal declared/existing crate target before authorized online cargo generate-lockfile; review lock then locked fetch, clean offline smoke check. Clearly separate online bootstrap, offline build/test/clippy, and formatter arguments; preserve native pin and no global default change. Verify exact commands and paths. No installs during this patch.
- Section 10.1 add make test aggregate or change V17-01 to named component test commands; provide checkpoint-specific executable subsets.
- Section 7.5 ordinary second-publication failure removes only invocation-owned first link and both temporary files before returning exit 4; preserve no-clobber semantics and documented non-atomic pair limitation. Clarify --base-now is the standalone switch exception to the value-flag grammar.
- Fold minor INTERFACE.md and mutant pointer clarifications into C01–C04 rather than introducing a third complete review.

## Closure policy
1. Owner approves C01–C07 for a strictly documentation-only patch. Keep XIA-145 In Progress and M0/spec sign-offs unchanged.
2. Claude Code revises exact candidate to 0.2.1 (or 0.3 if local naming convention requires). Retain historical review commits/reports. Produce a small finding-to-change table for C01–C07 and source IDs, changed section, exact assertion, due gate and remaining evidence. Verify frozen 11 baseline hashes, full targeted diff, ID uniqueness/references, gate dependencies, mode/rejection paths and command ordering. Pin new plan hash; documentation-only local commit if authorized.
3. No new full independent review. The owner/ChatGPT verifies the changed sections and resolution table against C01–C07. Ask the relevant reviewer only if a concrete disputed blocker survives. No actual code, fixture/oracle generation or installs before separate authorization. After exact final plan hash approval, close XIA-145 and explicitly authorize M1-A. Preserve fresh scoped Codex session and Gate A external approval root; empirical checks remain at A–D.
4. This is a proposed closure disposition, not proof of correctness or implementation approval. No Linear edits have been made by this consolidation.
