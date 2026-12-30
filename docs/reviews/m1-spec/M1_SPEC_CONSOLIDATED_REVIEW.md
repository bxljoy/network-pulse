# NetworkPulse — Consolidated M1 Specification Review
Date: 2026-12-29 | XIA-143 / XIA-142 | Baseline: v0.3
**Verdict: CHANGES REQUIRED before implementation planning; architectural decisions remain accepted.**
**Status:** Proposed dispositions for owner approval. No files in the local repository, Linear issues or approved baseline have been changed by this consolidation. No production code, oracle or end-to-end implementation tests exist.

## 1. Source review evidence
| Reviewer | Verdict | P0 | P1 | P2 |
|---|---|---:|---:|---:|
| Claude Code / Claude Opus 5.6 | Approved with changes | 0 | 6 | 6 |
| Codex / GPT-6 (reported) | Changes required | 3 | 7 | 2 |
| Antigravity / Gemini Carbon High | Approved with changes | 2 | 2 | 1 |

29 raw findings, consolidated into 10 actionable groups below. Severity definitions differed: Claude called ambiguity P1 rather than P0; this consolidation labels blockers by whether they prevent an unambiguous independently verifiable implementation, not by vote or count. All three report matching six-file fingerprints and no Git baseline; local Mac state is reviewer-reported, not directly accessed here.

| Report | SHA-256 |
|---|---|
| M1_SPEC_REVIEW_Claude_Code.md | 17c65539e0433944d1df398ba0b3f2d956f3d76ee2ee0201157ca4c1d5f26b59 |
| M1_SPEC_REVIEW_Codex.md | ed11d252a27ef5dc1149e51dda7ec37304d4dbe8b8db8d4906712f17f06d40be |
| M1_SPEC_REVIEW_Antigravity.md | 05df39230abd389a9fb160bc6306f83b0f3029da6079f9905bb22c9d2414bf62 |

The six local copies used to author v0.3 still match the Linear fingerprints (independently checked in this workspace). All reviewers independently recomputed the two event IDs and two payload hashes correctly, and confirmed worked arithmetic, epoch-aligned interval-start attribution, null latency, weighted loss, nearest-rank percentiles and global fail-closed conflict handling. Do not reopen these decisions.

## 2. Consolidated disposition register
Labels: CC = Claude Code; CX = Codex; AG = Antigravity; numbers are original report IDs. P0 = must resolve before freezing M1/implementation planning; P1 = resolve semantic/test obligation in spec amendment; exact tooling may be deferred to plan; P2 = clarification or planning item. No automatic closure from reviewer verdict.

| ID | Priority | Consolidated issue | Source findings | Disposition |
|---|---|---|---|---|
| S01 | P0 | Normative manifest grammar and semantic consistency | CC 01,10,11; CX 01,10; AG F01,F04 | Accept; freeze exact types, enums, cross-field rules, bounds and derived versus stored evidence. |
| S02 | P0 | Normative evaluation result and CLI contract | CC 02; CX 09; AG F01 | Accept; exact field names, nullable values, sorted diagnostic structures, four status shapes, exit codes, semantic JSON comparison. |
| S03 | P0 | Namespace reuse cannot be inferred from isolated snapshots | CC 05; CX 02,11 | Accept; harness compares explicit approved prior binding, no permanent registry service; unregistered historical reuse cannot be inferred. |
| S04 | P0 | Certification trust boundary | CX 03; CC 01; AG F04 | Accept; certified is relative to supplied manifest; independent acceptance separately checks approved fingerprints, generator and reference. |
| S05 | P0 | Generator reproducibility and validated vectors | CC 04,08,11; CX 04,11; AG F02 | Accept; explicitly freeze moduli, field order, formatting, source config versus evaluation window, replay base, candidate vectors recalculate before freeze. |
| S06 | P1 | Record parsing, multi-fault validation precedence and Unicode | CC 03,06; CX 06; AG F03 | Accept; exact reason outcomes, depth 32, no nonstandard constants/invalid Unicode, strict numeric lexemes, compound tests. |
| S07 | P1 | Window endpoints and status/certification edge cases | CC 01,06,07,11; CX 10; AG F04 | Accept; positive half-open range, analytical bounds distinct from event timestamp bounds, out-of-range actual records still grouped, planned INVALID can certify; intentional conflict never certifies. |
| S08 | P1 | Verification predicates and coverage | CC 06,08,09; CX 05,07,12; AG F05 | Accept; nested-window additive vs ratio vs raw sample rules, direct overflow injection, disjoint examples, manifest and compound negative tests, mutation detector mapping. |
| S09 | P1 | Resource caps, framing and run-level failures | CC 03,06,09,11; CX 07,08; AG F03,F05 | Accept; bounded manifest, 32 nesting limit, physical bytes including terminators, cap enforced even while draining, resource errors outrank conflicts. |
| S10 | P2 | Learning checkpoint, review evidence and scope | CC 12; CX 12 | Accept; four checkpoints within M1, re-estimate after initial parser work; evidence bundle and owner exercise, no extra infrastructure. |

All 29 original finding IDs are represented; several appear in multiple groups because reviewers combined concerns.

## 3. Proposed owner decisions (minimal correction, no architecture expansion)
### S01 — Manifest
- Freeze top-level required fields and nested shapes: manifest_version numeric token 1; profile normal or curated; generator_version np-gen-v1 for normal, null for curated; normal seed canonical decimal string and config object, curated seed/config/base_time null unless explicitly defined otherwise. business_content uses same numeric JSON tokens as wire, no ingested_at. All other manifest integer fields decimal strings, including delivery_index and window_us. Define exact enum spellings, required/nullable members, no unknown/duplicate keys, bounded nesting and strings.
- Prevalidate embedded business content against the same validity rules, recompute identity and payload hash, require matching dataset, unique IDs, contiguous indices, positive aligned range, bounded lists. Planned VALID exactly once per expected logical ID; DUPLICATE references that ID with planned higher index; CONFLICT requires at least two attempts and no expected canonical entry for that ID; INVALID requires event_id null and enumerated reason; non-invalid reason null. Distinguish invalid or internally impossible expectations (run_error) from a valid manifest whose actual content disagrees (incomplete or conflicted). Raw hash binds attempts; conflict inventory derived from actual typed content, not fake expected canonical entries.
- ADR-003 enumerated counts, bucket, validity are derived from attempt/expected content and window definition, not extra manifest keys. Clarify M1-only manifest versus future transport ledger.

### S02 — Result contract
- Freeze a single result_version=1 object with status, certified, snapshot hashes (each nullable if unavailable), run_error category (nullable), reconciliation and aggregates (nullable). Include attempt counts, per-attempt comparison/diagnostic rows with index, raw digest, disposition, reason and ID, missing/unexpected/content mismatch IDs, out-of-range IDs, sorted conflicting IDs and sorted distinct payload hashes. On run_error, reconciliation=null, no partial aggregates. Define sorting and typed/null fields precisely; compare parsed JSON structures (not cosmetic whitespace) across oracle and Rust.
- Bucket fields: start/end, coverage=complete, observation_count, byte/sent/lost sums, exact unreduced numerator/denominator ratio or null, latency sample count/sum/mean/p95/p99; all metric integers canonical decimal strings. Empty bucket counts zero, ratios and percentiles null.
- Proposed process exit: 0 complete, 2 conflicted, 3 incomplete, 4 run_error. Negative fixture test pass belongs to harness, not exit 0. If output itself cannot be written, nonzero stderr fallback; no successful certification.

### S03/S04 — Provenance and trust
- Small version-controlled approved namespace-to-generation-config binding or previous approved manifest supplied to verification harness. Bind generator version, seed, resolved base, interval, node count, observations per node, region/domain and dataset namespace; exclude delivery permutation and evaluation windows. Harness rejects altered binding for known ID. No claim to detect unknown past datasets; no registry service or DB.
- Snapshot certified=true means EOF and exact reconciliation against supplied manifest only, cannot prove source truth or authenticity. Acceptance independently checks owner-approved input/manifest fingerprints, golden generator behavior and oracle output. A consistently replaced input+manifest may internally reconcile, but fails verification of original approved baseline. Independent reference must not simply read expected numbers from production manifest.

### S05 — Generator
- Exact field tokens bytes_delta, packets_sent, packets_lost, latency_presence, latency_value. Digest prefix np-gen-v1; first eight bytes unsigned big-endian. Modulo 1000000, 1000, sent+1, 5 and 1000001 respectively. Node IDs node-%04d, numeric ascending node then source sequence; compact UTF-8 output in frozen wire-table order, newline LF after every record, omit ingested_at. Include explicit window parameters; resolved base is saved and replayed as fixed input; define whether manifest bytes are canonical (recommended canonical compact field order for normal generation). No wall-clock variation in fixed replay, including metadata; now-relative mode may record operational provenance separately from byte-stability contract.
- Explicit curated fixture namespaces for different business scenarios; equivalent replay/permutation may use same namespace. Never combine unrelated examples with colliding IDs.
- Independently recomputed values below; include one full golden line, raw digest and canonical manifest fixture in final specification/golden baseline before implementing. Do not take candidate review values on trust.

### S06/S07 — Parsing and windows/status
- Strict UTF-8, no BOM, no unpaired surrogate, no NaN/infinity, max nesting 32 counting root as 1, duplicate decoded keys at any depth in otherwise syntactically valid JSON. Preserve number tokens: invalid JSON syntax first; schema_version accepts only token 1; wrong/missing version SCHEMA_VERSION; canonical nonnegative integer lexical violations FIELD_SHAPE; lexically valid integer exceeding allowed range DOMAIN_RANGE, even huge tokens. Validate precedence from earlier categories to later; wrong identity precedes foreign dataset mismatch.
- Observation and interval-start timestamp range remains 2000–2099. Proposed analytical boundaries may extend no more than one day beyond either end of event range to allow arbitrary allowed epoch-aligned window widths; both boundary timestamps same canonical syntax, range strictly positive and aligned, <=100000 buckets, inclusive start/exclusive end. Final minute of 2099 and earliest events near non-divisor alignment tested. An expected valid logical observation outside declared range invalidates manifest; actual out-of-range events remain valid attempts and participate in global grouping, then prevent certification.
- Planned INVALID attempts fully matched can have complete certified snapshot (meaning expected valid observations + expected rejection accounting); planned conflict always conflicted, aggregates null. All valid attempts for X/X/Y same ID become CONFLICT. Status precedence unchanged run_error > conflicted > incomplete > complete. Distinguish incomplete vs run_error when input cannot finish because of I/O/resource failure.

### S08/S09 — Verification and resources
- V14 split: reorder/batch segmentation preserves logical values, not physical indexes/hashes; nested aligned windows compare additive sums/counts, recompute loss/mean from combined numerators and denominators, recompute percentiles from pooled samples (never average percentiles). Include repeated samples and unequal denominators.
- V16: maximum permitted sum 100000*(2^63-1)=922337203685477580700000, 80 bits; impossible to reach i128 overflow through bounded valid records. Unit-inject accumulator near i128 max for checked overflow; e2e test large values and max/limit+1 caps separately.
- Proposed manifest limit 128 MiB separate from raw JSONL input 256 MiB physical bytes (including LF/CRLF); max 100000 expected logical and attempt entries, bounded nested strings by schema. Enforce streaming raw input cap during oversized-line drain, not after EOF. Record content cap 65536 excludes one CR only when followed by LF; standalone CR at EOF remains hashed content. Resource/I/O failure returns run_error over record-level failure. Target <=4 GiB working RSS and <=2 GiB scratch across the verification run (sequential processes recommended), verify on actual host and re-estimate if cap infeasible; these limits are proposals, not measured operation.
- Add V18 manifest validation; enrich V01/V03/V04/V06/V08/V13/V14/V15/V16 to cover explicit compound cases below. Freeze test fixtures/expected values independently. Every mutant must fail the intended semantic assertion, not merely crash.

### S10 — Execution approach
Use M1-A frozen reference/fixtures, M1-B generator + lexical parser, M1-C reconciliation and analytics, M1-D verification + learning exercise. These are checkpoints in M1, not extra architecture milestones. Re-estimate after parser checkpoint; 4–5 learning days remains a hypothesis, not a deadline. Record contract hashes, input/manifest/expected hashes, oracle source/deps, actual implementation revision, commands and exit codes, mutation-related assertions, final clean baseline and owner learning artifact. No Kafka, databases, async, container setup, production data or future benchmark work in M1.

## 4. Independently recalculated generator evidence (corrected)
Python hashlib SHA-256 first eight bytes (unsigned big-endian); integer modulo exact. Calculation is independent of not-yet-built Go generator; not runtime pipeline evidence.

| Seed | Node | Seq | Bytes | Sent | Lost | Presence mod 5 | Latency value mod 1000001 | Output latency |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 0 | node-0001 | 0 | 633407 | 344 | 278 | 4 | 537697 | 537697 |
| 42 | node-0001 | 0 | 71924 | 957 | 693 | 0 | 534224 | null |
| 42 | node-0001 | 1 | 730614 | 643 | 507 | 0 | 511982 | null |
| 42 | node-0001 | 2 | 672766 | 806 | 433 | 3 | 901333 | 901333 |

Codex seed 0 and Claude seed 42 results agree. Antigravity's proposed seed 42 sequence 0 packets_lost=795 is incorrect: unsigned integer 6706045882032412979 modulo 958 = 693. Its unused latency-value candidate 507419 is also incorrect (correct 534224). The null-latency result itself is correct. This is a reviewer calculation error, not a defect in the approved identity or payload vectors. Freeze corrected values only, after human approval.

## 5. Required additional verification cases (extend existing V01–V17 and V18)
| Area | Expected evidence |
|---|---|
| Generator / approved baseline | independently validated seed 0/42, canonical full line/manifest hashes, same fixed resolved-base replay; known namespace changes rejected by harness; jointly replaced input+manifest fails original baseline acceptance |
| Manifest | wrong types/version/profile/nullability, duplicate/unknown fields, noncanonical decimal, embedded hash/ID mismatch, foreign dataset, duplicate/index gap, impossible planned attempts, bad window count/range, curated and empty/negative cases, oversize/depth |
| Result contract | exact normative parsed result across all four statuses, diagnostics sorted, null whole ratios, nullable unavailable hashes, exit status, output write failure |
| Lexical precedence | BOM, UTF-16, malformed UTF-8/escape/surrogate, NaN, duplicate escaped and nested keys, wrong version plus shape faults, leading zero, -0, negative/fraction/exponent, very large integer, identity+foreign dataset |
| Framing | exact 65536 and 65537 content bytes, 65536+CRLF, final LF versus no LF, standalone CR EOF, LF-to-CRLF unchanged line hashes but changed file hash, oversized then valid, streaming limit+1 |
| Reconciliation | planned invalid only, expected invalid reason differs, valid + malformed same-ID record, X/X/Y and multiple conflict groups, foreign dataset, conflict+missing/incorrect hash, run_error after conflict, extra/missing equivalent delivery |
| Window | one microsecond either side, late 2099 and earliest aligned boundary, positive range, valid actual out-of-window alone and with conflict, empty window, expected out-of-window manifest reject |
| Math | additive coarse/fine, ratio recompute, pooled percentiles and repeated samples, large integer precision, unit overflow injection and cap tests |
| Evidence | mapping of each mutant to meaningful detector; no shared production-reference code, frozen expectations, tool versions, actual peak resource profile, owner Rust exercise |

## 6. Gates and next steps
1. Owner approves proposed S01–S10 dispositions (including suggested exit codes and resource caps, which can be adjusted).
2. Amend M1 spec and verification plan as a revision, plus small ADR-003/threat/plan consistency edits where necessary. Preserve v0.3 and all review reports; refresh fingerprints in Linear with traceability.
3. Focused closure check of amended sections and new examples only; no fourth full architecture review. Require evidence that contradictory or ambiguous expected output is resolved. No code prior to owner gate.
4. Owner authorizes local Git baseline setup (three reviewers report absent), confirms real host resources and records baseline commit. Owner explicitly approves M0 exit and M1 spec. Then XIA-142/XIA-143 can close.
5. Produce M1 implementation plan and independent plan review as appropriate. Clean-room oracle/goldens, Go/Rust implementation, test execution, mutation evidence and learning review are future deliverables; not proven by this report.

## 7. Explicit non-goals and remaining limitations
No changes to architecture direction. Do not implement Kafka/ClickHouse/Timescale, async, infra, actual performance targets, AI tools or downstream data retention until their own gates. No production code was run. Reviewer local repo status and document matches are reported; this consolidation directly verifies own baseline copies and generator arithmetic, not Mac machine state. Resource controls, parser behavior across chosen dependency versions, full schema roundtrip, trustworthy goldens, oracle independence and end-to-end verification remain to be demonstrated. Approval is not based on a majority vote.
