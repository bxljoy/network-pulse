# NetworkPulse — M1 Implementation Plan Consolidated Review

**Date:** 2026-12-30 | **Linear:** XIA-145 | **Status:** CHANGES REQUIRED for revision 0.1; proposed dispositions pending owner approval. No implementation authorization.

## 1. Evidence and scope

- Approved M0/spec baseline: `6f8dace33df54dcb4038cede5442052610baad5e`.
- Plan review commit: `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0`.
- Plan SHA-256: `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f`.
- Review brief SHA-256: `6ae5c1b319ea8c6f245d57d03271696092decf6871a705c71cfba16ad3f52c82`.
- Codex report SHA-256: `4c293c990f7e99e54c6b188903cb979c96563cf4322be16537315cc97cd164f8` (5 P0, 4 P1, 2 P2).
- Antigravity report SHA-256: `94489f3f4c1d700c18a997a41db0abaaf422dfe9cf845fa1bbc4446c7dc303dc` (1 P0, 7 P1, 2 P2).
- All four uploaded files were hashed independently; the plan and brief match the review pins. Both reviewers report matching all 12 review-input hashes. The consolidation also inspected the saved v0.4 Spec, VPlan, and E01–E05 Errata. It did not independently access the local Git objects, execute code, or measure resources.
- Linear activity independently confirms XIA-142, XIA-143, XIA-144 changed to Done after baseline/sign-off comments, and XIA-145 moved to In Progress with the candidate commit recorded. Do not reopen M0 or the spec merely to duplicate existing approval. No Linear mutation was made during this consolidation.

Both reviewers reject revision 0.1 but endorse the architecture, A–D order, independent Python reference, synchronous Rust evaluator, Go generator, minimal dependencies and M1-only scope. Merge overlapping findings rather than count them separately. The following proposed actions are plan-level closure requirements; empirical validation remains at its authorized checkpoint.

## 2. Consolidated dispositions

| ID | Priority | Source findings | Disposition |
|---|---|---|---|
| R01 | P0 | Codex P0-2; Antigravity P0-1, P1-4 | Immutable acceptance root; split committed vs recipe fingerprints |
| R02 | P0 | Codex P0-4; Antigravity P1-6 | Mandatory subcase and assertion coverage |
| R03 | P0 | Codex P0-5; Antigravity P1-4, P1-7 | Distinct process modes, observable negative controls, mutant precision |
| R04 | P0 | Codex P0-3; Antigravity P1-5 | Resolve E01 phase ordering/PI-1 before expected results freeze |
| R05 | P1 | Codex P0-1, P2-1; Antigravity P1-3 | Cite existing approvals and explicit future gate/task authorizations; no repeat M0 review |
| R06 | P1 | Codex P1-2; Antigravity P1-1 | Symmetric clean-room separation and independent derivation |
| R07 | P1 | Codex P1-1; Antigravity P1-5, P2-1 | Bounded scanner and verification resource design |
| R08 | P1 | Codex P1-3, P1-4; Antigravity P1-2, P1-3, P2-2 | Implementable bootstrap, CLI, publication and task ownership |
| R09 | P2 | Codex P2-2; Antigravity P2-1/P2-2 | Build hygiene, replayable properties and owner learning improvements |

### R01 — Acceptance root and artifact integrity (before Gate A)

The evaluator's certified result is not independent fixture acceptance. Each acceptance entry point must check the owner-approved freeze revision or equivalent externally pinned evidence, including contract pins, case definitions, recipe code/expectations, input, manifest, expected result and namespace-binding catalog; edits to both files and a mutable checksum table must not bless themselves. The gate must check the trust root independently of working tree contents; do not make a commit hash self-referential.

Separate repository-resident files in FINGERPRINTS.sha256 (checked by shasum -c on a clean checkout) from ephemeral scratch recipe expectations in RECIPE_FINGERPRINTS.json or equivalent, keyed by case and logical artifact. Generate and verify one recipe at a time; missing-path recipes intentionally record absence, not fake hashes. Freeze recipe definitions and expected hashes/assertions in Gate A.

Isolate negative controls: jointly replaced internally certifiable pair rejected against original fingerprint, alternate internally acceptable candidate with its own pinned bytes but an altered known namespace tuple rejected by binding, altered expected result rejected, altered approval metadata rejected. Baseline passes; each mutant/control must reach the intended check. No fixture changes to match production output.

### R02 — Mandatory subcase coverage (before Gate A)

Replace a mere count of V/E labels with a traceability matrix mapping each mandatory predicate to a case/parameter and its exact observable assertion. Removing a required variant must be detectable even if its parent V label remains. Reuse fixtures and parameterize rather than multiplying files. Use the complete VPlan §2 and E01–E05 as the authority, and both reports' coverage tables as inputs.

- V01: namespace-only variation, unchanged generator measures/different IDs, omit ingested_at, repeat/fixed-now replay, seed 0/42 and exact two-file bytes, node ordering, independent binding and fingerprint controls.
- V02: both published vectors, independent ordering and ingested_at equivalences, changed timestamp/payload, changed identity tuple, exact typed results.
- V03: every syntax/encoding/version/shape/domain/identity/dataset variant and compound/adjacent reason pair; escaped nested duplicate names, UTF-16/BOM, trailing bytes, null ingested_at, wrong-case/missing keys, negative/fraction/exponent/leading-zero/huge numbers, valid foreign row vs wrong-ID foreign row.
- V04: exact framing and file/content digests, no phantom final record, CRLF/EOF limits, mid-line CR and double CR before LF, oversized drain followed by valid row; old manifest with LF→CRLF must have matching attempt rows but mismatched input digest.
- V05: >2^53 and i64 bounds, lexical vs domain errors, earliest legal interval start with later observed time, latest legal observed time.
- V06/E02: equivalent and malformed positive controls plus wrong planned reason; both conflict orderings across windows and processing segments, multiple conflict IDs, exact dispositions/sorted hashes and aggregates.
- V07: exact attempt ledger including null side/invalid ID; in-window unexpected logical ID, equal-count substitution, isolate same-ID content mismatch while attempt ledger and physical digest still match; both directions and sorted diagnostics.
- V08: planned conflict without actual conflict; missing/extra/hash, conflict+hash/missing, I/O or cap after conflict; exact priority/status/nullability/exit, no certification before EOF.
- V09–V14: exact bucket attribution, unreduced ratio (including worked 10/100), zero denominator, repeated/null/zero samples and ranks, exact large decimal sums, empty buckets/logical set and both analytical endpoints, aligned bucket beginning before 2000, permutations/remapped provenance, segmentation and pooled nested metrics with unequal denominators/repeats/empty bucket.
- V15: each named mutant must change its intended assertion, not simply crash or fail to build; clean rerun.
- V16/E03: inclusive limits and limit+1 for line/depth/both manifest lists/windows/actual attempts/raw files, LF-only extra record, exact-cap fully drained planned oversized row -> complete/0 with full hash; partial manifest and input read failures, no-more-reads check, accumulator error injection, output failure controls.
- V17: actual commands, versions, lint/build/tests, learning evidence and owner Rust exercise.
- V18/E01: each schema/profile/scalar/semantic rule and control (a)–(e), input opener must not be called; valid-but-inaccurate manifest distinguished from invalid manifest.
- E04: independently derived second golden bytes, expected result and digests, mixed latency populations and several buckets, nontrivial order and sort mutant.
- E05: usage variants including missing values, positional arguments and duplicates, exit 4/no accepted result, sanitized stderr; correct conflict exit 2 control.

### R03 — Harness modes, faults and mutants

Explicit case modes: normative evaluator result; CLI usage/output non-result; external harness rejection (intentionally different checks). Usage -> exit 4, empty stdout, sanitized stderr; failed stdout -> exit 4 and no accepted result, partial content allowed, no signal/crash counted. Missing path tests intentionally omit the file and require correct normative I/O result, not a harness setup failure. Pair replacement must separately prove evaluator certification and external rejection. Strict comparison must reject bool-for-int, floats, duplicate decoded keys, BOM, nonstandard constants, lone surrogates, trailing content, wrong key sets/order/types and wrong exit. Use exact Python type comparison.

Use an injected opener to prove no input open/read after manifest rejection, a counting/failing reader to prove no further reads after definitive cap (including buffered data distinction), partial reads of each file, and normal-output positive control plus deterministic closed-reader pipe. Assert exact status, reason, nullability and process outcome; generic rejection is not success.

Map mutant to case ID and targeted differing observable. A crashing i64 addition mutant is not killed: use wrapping or checked i64 behavior yielding wrong value or typed error. Retain required detectors for null/repeat/rank, duplicate omission, foreign dataset, count/ID-only reconciliation, namespace gate and sorted golden; where V14 is credited include relevant null sample. Keep the cap-abort assertion independent of returned digest; a mutant that drains and still emits null must be detected. Separate Go/Rust/Python mutation targets, clean scratch per run, rerun unmodified baseline. Do not add a generic mutation framework beyond required targeted patches.

### R04 — E01 phase order (owner decision before Gate A)

Recommend PI-1 revision consistent with E01: schema/types/required and unknown keys/single-field lexical/domain bounds/profile shape and nullability; valid ordered aligned window range; window count cap; remaining cross-field and semantic invariants (generator product, business lost<=sent and interval-start underflow, identity/hash, grid and planned-attempt consistency). Early malformed window or scalar -> MANIFEST_INVALID. With all earlier phases legal, node_count=2 × observations_per_node=50001 and 100001 aligned windows -> RESOURCE_LIMIT/4, full manifest hash, null input hash and dataset ID, null reconciliation/aggregates, certified=false. Same bad product with in-cap valid windows -> MANIFEST_INVALID/4. Test illegal early scalar and invalid range with would-be over-cap count; include equivalent business cross-field controls. Distinguish lexical hash shape from recomputation mismatch. Confirm explicitly with owner, record in plan as narrow E01 interpretation; no silent change of frozen specification. If an actual contract conflict is uncovered, stop and request a narrowly scoped clarification.

### R05 — Approval and task dependencies

Codex P0-1 identified missing explicit plan entry references, not missing historical approvals: Linear records M0 exit XIA-142, M1 spec approval XIA-143, and baseline evidence XIA-144, all Done. Add checklist citing those records and baseline; require owner approval of revised plan hash plus separate M1-A authorization before A1. Checkpoint gates authorize only the relevant commits/config edits/installs/network operations, not global defaults or subsequent stages; no remote push. Include approved .gitignore append in A1; preserve other rules. Assign recipes.py before A8; assign harness mutants in A, generator/parser mutants in B, reconciliation mutants in C, full verification in D. Distinguish pre-A approval references from prospective Gate A/B/C/D evidence. Historical sign-offs are not reopened.

### R06 — Oracle independence

Use Codex (fresh allowlisted session) for independent reference generation and oracle; Claude Code for production; Antigravity for independent audit, subject to owner approval and access history. Oracle author receives only normative v0.4, Errata, approved golden v1, sanitized approved M1-A requirements/decisions and necessary harness interfaces, not scratch evaluator, review-proposed golden v2 values, production source/output or other contamination. Verify access history; a fresh session alone is not hard isolation. Production author must not inspect/copy oracle.py/refgen.py, may use approved contract, hand calculations, frozen expectations, and black-box harness. Prefer separate session and scoped checkout/access boundary if practical; record actual limitations rather than claiming enforcement solely by prompt.

Derive golden v2 preimages/order/metric expectations/bytes independently, not merely hash reference-generated preimages twice. Hand calculations committed first; independent agreement recorded before freeze and first production commit. Discrepancies and subsequent oracle fixes resolved against contract and independently derived counterexample with owner reapproval; no production output as desired target. No oracle generation during this plan revision.

### R07 — Parser and resource design

Accept a small bounded byte scanner, not a general-purpose new JSON library, with one shared lexical walker driving ordered passes. Raw cap read and hash only on successful EOF; inline UTF-8/escapes/surrogates/depth in byte order; decoded duplicate checks after syntax; decoded-match both recognized arrays independently before shape, including escaped keys and a wrong-type sibling; phase 4 per R04. Test early surrogate vs later depth fault, escaped top-level list overflow, wrong-type sibling plus overflow. Distinguish event-specific reason ladder.

Budget decoded keys, large tokens, active ancestor key sets, retained spans and typed lists; reuse spans/drop completed object state and buffers when possible. Borrowed keys/Cow alone is not a proven cap; account for escaped keys and wide objects without undocumented wire limit. At B profile dense many-key malformed, populated legal and padded manifests plus input drain with parser-only harness (C does not yet exist). At D profile complete Rust/harness/reference large case. Bound captures/writes, stream recipes, sequential processes, clean scratch including mutant targets, account for combined live RSS and logical scratch. Stop safely on breaches where practical; measure actuals and record limitations. Retain 4 GiB RSS/2 GiB scratch and owner disposition for unsafe/unmeasured empirical runs; no invented performance guarantee. Both reports' estimates are hypotheses, not measured memory.

### R08 — CLI, tool bootstrap, local publication and commands

Approve native host-qualified Rust 1.101.0 direction conditional on M1-B separately authorized installation and smoke checks; do not change global default or silently update rustup. Create minimal Cargo.toml, authorize initial online resolution/generate Cargo.lock and review exact resolved versions/features/licenses; locked fetch then locked offline commands. Use explicit native pin on Make, direct commands, mutants, owner exercise; record actual compiler host, tools and lock hash. Make build copies binary from Cargo's real release output; Go module location and Python isolated-mode imports must work. Installation/actual compatibility remains untested.

Implement strict generator flag policy rather than relying solely on Go ContinueOnError: repeated/extra/missing/unknown flags, canonical decimal (no hex/octal/sign/underscore/fraction), base-time/base-now exclusive, sanitized errors and selected exit codes. E05 conflict control still exit 2 for evaluator. Use small strict parser or appropriate wrapped flags.

Reject coincident/aliased output destinations; validate before publish. Prepare files in target parents, use no-clobber publication (e.g. atomic hard link per file on supported local filesystem), preserve existing bytes and clean only invocation-owned outputs on ordinary failure. Two-file publish is not a single atomic transaction: CLI success denotes complete pair; document interruption/partial state. Test existing and newly occupied targets, aliases and second publication failure. No transaction service or other M2 infrastructure.

### R09 — Non-blocking hygiene

Intentional dependency features (do not prematurely optimize), reproducible property seeds/regressions, unsafe prohibited for both library and binary, explicit Python path/version; add optional early owner Rust exercise and retain mandatory blind-defect exercise. Clarify approved-input vs candidate commit and stale uncommitted note in review brief via new review pin, without rewriting historical evidence. Budget 5.5–7.5 learning days as hypothesis; reassess after B, extend within six-week horizon if required.

## 3. Proposed owner decisions (not yet approved)

| ID | Recommendation |
|---|---|
| D1 | Codex oracle/refgen; Claude Code production; Antigravity independent code review/audit, with R06 isolation. |
| D2 | Native Rust 1.101.0 at authorized M1-B; toolchain/initial lock resolution and offline smoke check, no global default change. |
| D3 | Small bounded Rust byte scanner, subject to E01 and measured capacity; Serde for result output. |
| D4 | PI-1 revised to semantic phase after aligned window count; PI-2 generator 0/4; PI-3 confirm existing explicit window/base-now contract; PI-4 reject repeated flags with exit 4. |
| D5 | 5.5–7.5 learning days estimate; re-estimate at Gate B; no weakening of mandatory verification. |

## 4. Closure procedure

1. Owner approves dispositions and D1–D5 (especially PI-1). Keep XIA-145 In Progress.
2. Claude Code revises current plan to 0.2, produces finding-to-change resolution matrix (R01–R09, source finding references, plan section, acceptance check, deferred empirical gate), updates review pin, preserves old Git baseline and normative inputs. No code, fixtures, installed tools, or M1-A.
3. Commit revised document(s) and review evidence locally only if specifically authorized. Report new hashes, diff, protected baseline check and working status. Record revised candidate and unresolved questions on XIA-145.
4. One targeted closure review by Codex and/or Antigravity against changed plan and disposition matrix; no full re-review unless substantive new contract risk. Any actual remaining P0 or affected-checkpoint P1 must be fixed; clarify/explicitly defer P2. Avoid repeatedly reopening resolved architecture questions.
5. Owner approves exact revised plan hash; close XIA-145 only after sign-off. Separately authorize M1-A and its exact changes. Gate A freezes independent reference artifacts before production M1-B. Runtime proofs remain at B–D.

**Limitations:** Static assessment from uploaded plan/reports, saved contract, and recorded Linear activity. No direct verification of local Git objects, actual dependency installation, oracle implementation, fixture generation, fault injection, resource peaks or mutation outcomes. The proposal does not claim that v0.2 is approved or that the implementation is correct.
