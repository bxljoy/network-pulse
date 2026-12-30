# NetworkPulse M1 implementation plan closure review

**Reviewer** Codex (GPT-6) · **Date** 2026-12-30 · **Linear** XIA-145  
**Reviewed revision** 0.2 at `ee82d49d212b929b14964132dc006525c978d9ad`  
**Final verdict** **CHANGES REQUIRED**

The owner should withhold approval of revision 0.2. The external approval root and the revised E01 ordering are sound design choices. The plan still routes the namespace negative control through the wrong fingerprint check, makes its first harness mutants incompatible with their own preflight, and freezes at least one assertion that contradicts the contract. Correct the findings below and review the changed sections against the new plan fingerprint before separate M1-A authorization.

## Verified baseline

Every hash below matched the supplied pin, the working file and the reviewed Git object, except for revision 0.1, which was checked at its historical commit. The approved-input commit `6f8dace33df54dcb4038cede5442052610baad5e` and revision 0.1 commit `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0` are ancestors of the reviewed commit. The worktree was clean at intake.

| File | Verified SHA-256 | Result |
|---|---|---|
| `docs/plans/M1_IMPLEMENTATION_PLAN.md` (0.2) | `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077` | Match |
| `docs/reviews/m1-plan/M1_PLAN_REVISION_RESOLUTION.md` | `36bf47e3566ed7dca37d3f900b64d16b1175d9027928ba6dacea0f27e953b77f` | Match |
| `docs/reviews/m1-plan/M1_PLAN_CONSOLIDATED_REVIEW.md` | `78272ed0df8fce91b72dd0bd2ca23a6a2d447892ba02c05fab836aa4f30ec160` | Match |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Codex.md` | `4c293c990f7e99e54c6b188903cb979c96563cf4322be16537315cc97cd164f8` | Match |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Antigravity.md` | `94489f3f4c1d700c18a997a41db0abaaf422dfe9cf845fa1bbc4446c7dc303dc` | Match |
| `docs/reviews/m1-plan/M1_PLAN_CLOSURE_REVIEW_BRIEF.md` | `4ec5fda909aa893e427ab96e69f9156575aa2ebb66d4a0955f864fdafd59342e` | Match |
| `docs/plans/M1_IMPLEMENTATION_PLAN.md` (0.1, historical) | `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f` | Match |
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | Match |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | Match |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | Match |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | Match |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | Match |
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | Match |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Match |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Match |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | Match |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` | Match |
| `docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md` (hash only) | `f386674ed260b75bad9bbc4d336cb44079c781415482d2308b934367ed19c39a` | Match |

## R01–R09 disposition

| ID | Status | Plan evidence and remaining work |
|---|---|---|
| R01 | **PARTIAL** | §§4.2, 6.5–6.6, 9.2 and 10.1 give the root an independent owner record, require it on acceptance entry points and split resident and recipe fingerprints. Missing root, altered expectations and altered tables have appropriate rejection stages. The namespace control and `verify-approved` still conflict with the common preflight rules. See P0-1. |
| R02 | **PARTIAL** | §§9.1–9.4 make substantial progress with parameter-level coverage and whole-result comparisons. The zero-sample assertion contradicts Spec §6, and the manifest matrix leaves required checks without isolated coverage. See P0-3. |
| R03 | **PARTIAL** | §§6.4–6.6 and 9.3 give distinct modes, exact types, intentional missing files, an input-open count and a post-cap read count. Some mutants cannot reach their detectors or cannot produce the promised observation. The output-failure mode also lacks an assertion for sanitized stderr. See P0-2 and P0-4. |
| R04 | **CLOSED** | §§7.3, 9.3 and 12 implement E01 steps 1–4 and PI-1. Bounded read and available hash come first, then lexical/depth order, decoded duplicates, recognized array lengths, scalar/profile shape, valid aligned range, window count and cross-field meaning. E01-01–09 exercise both sides of the relevant phase boundaries. |
| R05 | **PARTIAL** | §§2.2–2.4 and 6–8, 11 cite the historical approvals and gate subsequent work. Plan approval alone leaves A1 blocked. The pre-freeze actor and coverage requirements leave task inputs and executable gate evidence ambiguous. See P1-1. |
| R06 | **CLOSED** | §5 applies both reading restrictions, a scoped export and access records. A2 precedes reference generation, and §5.5 requires contract-derived counterexamples and a new approved root for corrections. §5.3 accurately describes the same-account limit. Actual access and agreement are Gate A evidence. |
| R07 | **PARTIAL** | §§7.2–7.4 and 10.2 provide the lexical ordering, span design, parser-only workloads and separate-process verification. The span arithmetic is plausible, but the stated peak omits sort workspace and the budget procedure has a gap for build scratch. See P1-2. |
| R08 | **PARTIAL** | §§3.2, 7.5 and 10.1 preserve the native pin, strict flag handling and per-file no-clobber publication. The bootstrap has no Cargo target at lockfile creation, and the command table needs narrower flag scope. See P1-3 and P2-1. |
| R09 | **CLOSED** | Header, §§3, 4.1, 8 and 11 cover revision provenance, feature choices, unsafe-code prohibition, Python pin, seed replay and the owner exercises. No separate hygiene or learning blocker emerged. |

## Remaining findings

### P0-1 · The binding control reaches the wrong preflight stage

Plan §4.2 checks every `harness_rejection` candidate against the baseline it imitates. In V01-10 the seed inside the candidate manifest is 43. Comparing those bytes with golden v1 fails `FINGERPRINT`, so the candidate cannot reach `NAMESPACE_BINDING`, even if its own bytes are correctly pinned. `make verify-approved` in §10.1 also runs only the two checksum commands. An extra unlisted fixture leaves both commands green despite the ban in §4.2. The primary verification root is sound and should be retained.

**Smallest fix.** Have V01-09 compare the substituted pair with the original fingerprints and have V01-10 pass its own pinned fingerprint check before comparing against the original namespace tuple. Keep the evaluator-alone `OK0` observations as separate controls. For `make verify-approved`, include the unlisted-file check or explicitly make the shell commands checksum diagnostics and route the acceptance target through the full preflight. Verify a missing root and an unlisted fixture through the actual entry points.

### P0-2 · Several mandatory mutants cannot show their specified result

Plan §§4.2 and 9.4 require the harness under test to pass the same root checks as the validated harness. `run.py` and `compare.py` are fingerprinted. Patching either for M01–M04 changes approved bytes, so an intact preflight fails before the intended detector. Recomputing a root would change the approval evidence, particularly for M03. Separately, M21 says a count-only comparison makes the equal-count ID substitution in V07-07 `OK0`. If only logical reconciliation is mutated, the independent attempt ledger still differs. A correctly matched planned VALID ledger would already require matching logical IDs. The mutant can therefore remain `INC3` and still be wrong in the logical comparison. M29 also leaves the direction and rank open, allowing a p99 index past the last element at `n=20`.

**Smallest fix.** Preflight the pristine harness and frozen test data independently. Run the patched harness only as a test subject on that verified data, with an explicit positive control and an actual transition at the named stage. Specify whether the detector observes passage through a stage or whole-case acceptance, and use the candidate's own result where needed to prevent a later expected-result mismatch from masking that observation. For M21 assert the exact wrong logical diagnostic with the attempt mismatch still present, or explicitly define a broader mutant and its expected exit. For M29 choose a concrete in-bounds change, such as p95 `19` to `20` on `[1..20]`. The revised M14/M15 split and M31's wrapping `-2` are coherent. Confirm actual mutant behavior at its assigned gate.

### P0-3 · Some frozen assertions still conflict with, or omit, mandatory cases

V11-01 says “all null at n = 0” after listing rank, count, sum and mean. Spec §6 requires `sample_count` and `latency_sum_us` to be decimal strings `"0"`; only mean and ranks are null. A population made up entirely of null samples also needs a nonzero observation count if it contains observations. The V18 matrix covers missing keys and selected value faults but does not name a standalone wrong-type recognized list within the caps. V16-13 masks that fault behind the overflow in the other list. V18-11 tests DUPLICATE before a VALID and VALID without a logical entry, but omits an isolated DUPLICATE with no matching VALID. A parser could miss that rule while passing the listed precedence and planning controls. V13-06 and V13-07 cover the event-domain-edge buckets, while the actual allowed analytical endpoints in Spec §4 are midnight December 31, 1999 and midnight January 2, 2100.

**Smallest fix.** State the exact V11-01 fields and give zero samples an explicit fixture. Parameterize V18 with in-cap wrong-type lists and an orphan DUPLICATE with all unrelated constraints legal. Add an accepted range test at both literal analytical endpoints alongside the existing edge-bucket and invalid range controls. Freeze the expectations before production and require each added variant in the coverage check.

### P0-4 · Output failure can pass with unsanitized stderr

The failed-stdout branch of §6.4 and V16-26/27 compare exit and result usability. An evaluator that exits 4 on a closed pipe while echoing the input path or a row value would pass those assertions. Spec §6 requires sanitized stderr on output failure. The usage branch has a marker test, which covers a different operation.

**Smallest fix.** Extend the stderr assertion to both output-failure cases, using a distinctive input/path value that must be absent. Preserve the normal-output control and exact normal exit 4. State the branch points in §6.5 so generator and CLI non-result modes use their own checks without requiring evaluator JSON from stdout.

### P1-1 · Gate A and Gate B need explicit runnable subsets and inputs

Plan §§6.1 and 6.7 tell the harness to exercise every recipe/result with the oracle as the program under test before the freeze. V01 `G` rows require a generator, some `N` rows require production behavior or writer faults, and V01-09/10 are due at C even though M01/M02 need them at A. §9.1 says only `N` rows use stubs at A and defines `Gate` as first production execution. A literal Gate A coverage run can therefore either demand an unavailable binary or omit the negative controls needed by A7c. A5 can also start from its stated dependencies without A6a's committed cases, although the listed commit order puts A6a first. At B, V16-05's cap-free control needs a named parser observation because the positive evaluator path is deliberately unavailable through C5.

**Smallest fix.** Give Gate A an explicit evidence column or equivalent rules for frozen definitions, reference runs, harness stubs and deferred production execution. Run the V01 rejection paths at A with the reference and a provisional root used as test input, and keep production confirmation at C. Name `refgen.py` for generator reference checks. Make the intended A6a-before-A5 dependency explicit, and assign V16-05's positive control to B5's framing test with a full result at C or D. Keep the existing owner entry checklist and scope of each authorization.

### P1-2 · The memory estimate needs an in-place sort and scratch growth needs a check

For `N` keys, the minimum raw cost is at least `5N+1` bytes after accounting for separators and delimiters. A 128 MiB document can hold at most 26,843,545 keys, so 8-byte spans occupy about 205 MiB. The roughly 384 MiB growth estimate in §7.4 is consistent with exact power-of-two doubling and retention of both allocations during a move. It excludes the raw buffer and a sort that allocates auxiliary storage. §10.2 checks recipe sizes before creation, but a shared `CARGO_TARGET_DIR` can continue growing during successive mutant builds without a corresponding check at the point it grows.

**Smallest fix.** Use an in-place unstable sort with decoded-key comparison, or account explicitly for sort workspace and allocation capacity. Include live source copies, build targets and captured files in the scratch budget, and check growth during builds and runs, with cleanup or a recorded stop on breach. Apply aggregate RSS accounting to overlapping processes, including subprocesses when profiling builds. The planned sampling limits and owner disposition for unsafe runs remain appropriate. Host capacity and actual peaks belong at Gates A, B and D.

### P1-3 · Bootstrap needs a Cargo target before lockfile generation

§3.2 says `engine/Cargo.toml` is the only file needed before `cargo generate-lockfile`. This package has an ordinary library/binary, and the proposed `src/lib.rs` and `src/main.rs` do not yet exist at B1 under that sequence. Cargo cannot load a package with no target. §10.1 also applies `--locked --offline` to Rust commands generally, while the initial resolution and locked fetch deliberately need network and formatting uses different arguments. V17-01 names `make test` with only component test targets listed in §10.1.

**Smallest fix.** Create the minimal crate target at B1, use the native pin and explicit manifest path for installation checks and resolution as applicable, and spell out separate online bootstrap, offline Cargo and formatter commands. Add the aggregate test target or name the component targets in V17-01. Run the native smoke/fetch/offline checks at Gate B under the existing authorization.

### P2-1 · State the publication cleanup order explicitly

§7.5 says to exit 4 after a failed second link, followed by removal of the temporary files. Implemented in that order, the exit can leave both temporary files. The B3 test already requires cleanup. State that ordinary failure returns to the CLI after removing invocation-owned temporaries and, when still owned, the first link. Preserve the existing explanation of partial state after interruption.

## Mandatory case and assertion sample

I traced the following from VPlan §2 and the Errata to the revised matrix. The sample includes at least two subcases per V item and each mandatory Errata control. Findings above identify assertions or phase assignments that need correction.

| Requirement | Case IDs and observable |
|---|---|
| V01 | V01-01 compares both frozen files and omission of `ingested_at`. V01-04 compares fixed-clock and explicit-base bytes. V01-09–12 cover both trust stages and the altered expected/root controls, subject to P0-1. |
| V02 | V02-01 checks both published ID/hash pairs. V02-02/03 independently check reordered JSON and changed transport time as equivalent. V02-05 expects a conflict for a changed observation timestamp. |
| V03 | V03-10/11 reject non-object JSON, V03-17 catches a nested escaped duplicate, and V03-42/64 distinguish a valid foreign row from one with a bad ID. Shared planned-invalid cases retain exact raw digests. |
| V04 | V04-04 accepts 65,536 bytes plus CRLF; V04-06 retains the standalone CR at EOF and rejects the oversized content. V04-10 isolates the raw input hash from matching attempt rows. |
| V05 | V05-01 checks exact typed magnitude above `2^53` and at i64 max. V05-03/04 exercise both event-time ends. V05-05/07 distinguish magnitude/domain from lexical failure. |
| V06 | V06-01/02 distinguish equivalent and malformed second rows while certifying one observation. V06-06–09 exercise both cross-window orders, segment splits and sorted multiple conflict IDs. |
| V07 | V07-02 isolates logical content by matching both the input hash and ledger. V07-03/04 assert absent-side nulls. V07-06/07 require unexpected IDs and equal-count substitution diagnostics. |
| V08 | V08-01 compares complete empty aggregates for planned invalids. V08-04 rejects planned-only conflict as incomplete. V08-06–09 distinguish real conflict from later run-level failure. |
| V09 | V09-01 assigns the whole row on either side of the one-microsecond boundary. V09-02/03 distinguish end-at-boundary and spanning intervals from start attribution. |
| V10 | V10-01 checks unreduced `10/100`. V10-03 checks weighted `1/100` and V10-04 requires a null whole ratio at zero sent. |
| V11 | V11-04/07 cover ranks at 20/100 samples. V11-09 separates null from zero and V11-10 preserves repeated samples. V11-01 needs the correction in P0-3. |
| V12 | V12-01/02 require the exact two- and three-maximum sums. V12-03 checks values around `2^53` against rounding. |
| V13 | V13-01/02 check empty buckets and the empty logical set. V13-04/05 assert out-of-range diagnostics with and without conflict. V13-06/07 check minute and seven-hour edge alignment. |
| V14 | V14-01 permits changed provenance after permutation while requiring equal metrics. V14-02 distinguishes read and processing segmentation. V14-03/04 check pooled ranks, the weighted ratio, null exclusion and repeated samples. |
| V15 | M14/M15 separately observe digest and read count. M27 checks a changed p95 and count, and M31 requires a normal finite wrong sum. §9.4 requires a clean rerun. P0-2 identifies detector defects. |
| V16 | V16-03/04 test attempt cap and cap + 1. V16-06/07 distinguish the oversized-row drain at the raw cap from run abort above it. V16-22–27 cover read, arithmetic and output faults, with P0-4 still open. |
| V17 | V17-01/02 require pinned tools and successful clean offline commands. V17-03/04 require learning notes and a reproduced, explained and fixed Rust defect. |
| V18 | V18-08 isolates embedded hash/ID failures. V18-10/11 address index and attempt rules. V18-14–16 distinguish legal reordering, valid but inaccurate expectations and zero input opens on rejection. See P0-3 for gaps. |
| E01 | (a) V16-10 and (b) V16-04 require limit errors with a full manifest hash and null input hash. (c) V16-16/17 reverse lexical/depth order with the full manifest hash. (d) V16-09 requires both hashes null. (e) V16-20 keeps the full hash on malformed input to the manifest parser. E01-01–09 test PI-1 with the expected exit and null fields. |
| E02 | V06-01–03 compare the two complete positive controls and the changed planned reason. V06-04–09 check global conflict, all dispositions and sorted hashes. V08-06/07 exercise accompanying mismatch. |
| E03 | V04-04 compares the legal exact-cap CRLF row. V16-01/02/06 cover planned oversized and overdepth rows with complete output. V16-07/24 and V16-25 exercise raw abort and injected checked overflow. |
| E04 | E04-01/02 require independent agreement, mixed sample populations, several buckets and a nontrivial order. E04-03/V01-02 use exact manifest bytes to catch the missing sort. |
| E05 | E05-01–03 require exit 4, empty stdout and sanitized stderr for the named missing, unknown, duplicate and invalid arguments. E05-04 requires real conflict exit 2 with the exact result. |

## Approved decisions and author choices

| Decision | Assessment |
|---|---|
| D1 | Applied in §§2.1 and 5. Codex authors the independent reference in a fresh allowlisted session, Claude Code writes production, and Antigravity audits. |
| D2 | Applied in §§2.3 and 3.2. Native Rust 1.101.0 requires separate M1-B authorization and preserves the global default. P1-3 concerns the bootstrap steps. |
| D3 | Applied in §§2.1 and 7.2–7.4. The bounded byte scanner controls parse order and Serde is reserved for output. P1-2 concerns resource accounting. |
| D4 | Applied in §12, with the individual PI decisions below. |
| D5 | Applied in §11. The 5.5–7.5 learning-day hypothesis is revised at Gate B without weakening mandatory verification. |
| PI-1 | Applied. With legal early values and aligned 100,001 windows, the cap wins over an invalid generator product, wrong recomputed hash or other semantic inconsistency. The same semantic fault with in-cap windows is invalid. |
| PI-2 | Applied. `np-gen` uses exits 0 and 4. |
| PI-3 | Applied. `--base-now` resolves once, retains explicit windows and fails on an out-of-range interval start. §§7.5 and 12 and V01-04/13 cover replay and the range rule. |
| PI-4 | Applied. Repeated flags are usage errors with exit 4 in both programs. |

- **`generator_output`** is appropriate for successful generation. The required observations are a normal exit 0 and two exact frozen files. §6.5 should make the mode-specific branch explicit as described in P0-4.
- **E01-05 in phase 4d** follows the approved split. A known reason/null and a well-formed ID/null are scalar checks. Their agreement with the disposition is an attempt-plan consistency check. E01-05 pairs the over-cap result with the in-cap `MANIFEST_INVALID` control.
- **The 2 GiB Gate B warning** is appropriate as a local design review trigger. The contract still uses 4 GiB combined RSS and 2 GiB scratch. A parser profile below the warning leaves the full-run measurement due at Gate D.
- **The V13-07 correction to 18:00 is right.** Midnight on January 1, 2000 is 10,957 days after the epoch. That is six hours past a seven-hour boundary, so the bucket begins at `1999-12-31T18:00:00.000000Z`.

## Remaining blockers and verification limits

- **Before owner approval and M1-A** Resolve P0-1 through P0-4 and the M1-A dependencies in P1-1. Include the M1-A scratch accounting portion of P1-2 in the harness plan before A7. The owner should review the corrected plan's exact fingerprint and authorize M1-A separately.
- **Before Gate B work affected by these findings** Resolve the remaining resource procedure in P1-2 and the bootstrap and commands in P1-3. P2-1 can be handled in the publishing task.
- **Deferred evidence** Gate A owns the reference and hand agreement, E04 fixture approval, coverage and harness observations, access records and oracle resource runs. Gates B–D own native installation and offline build evidence, actual parser and publication behavior, exact production results and mutants, combined RSS and scratch, final audit and the owner's Rust exercise. Unmeasured capacity needs explicit owner disposition at the applicable gate.

This was a static document and Git-object review with arithmetic spot checks. The review used the fingerprinted local approval record for D1–D5 and PI-1–PI-4. Linear activity and host/toolchain behavior were outside the checks. The final specification closure report was hashed only. No revision 0.2 peer closure report, excluded prior closure report, scratch evaluator or golden v2 values were consulted. No implementation, oracle, fixture generation or runtime tests were run.
