# NetworkPulse — M0 Round 2 consolidated review and decision proposal
**Tracking:** XIA-142 | **Date:** 2026-12-29 | **Verdict:** APPROVED WITH CHANGES (architectural direction); M0 exit and M1 coding remain pending owner approval.

## Baseline and evidence
All three reviews (Claude Code, Codex, Antigravity) returned APPROVED WITH CHANGES, compared with three CHANGES REQUIRED verdicts in round 1. All report matching v0.1, v0.2 and ADR fingerprints. The two retained v0.2 local copies also independently hash to:
- Master Plan: 0dbe0b7cef629bca8ce5eeaadddf6e937dc60ee59aaf885d37b27df2137e75d6
- ADR pack: c28b5f4b3251a5e7255516945e657e62654a6edd4ead221f68ba778b9683049f

| Original concern | Claude Code | Codex | Antigravity | Consolidated disposition |
|---|---|---|---|---|
| C01 identity/conflicts | Partial | Resolved in design | Partial | Architecture sound; pin conflict result and wire vectors |
| C02 metric semantics | Partial | Resolved in design | Partial | Math sound; choose aligned interval attribution and exact output |
| C03 time/oracle | Resolved in design | Partial | Resolved in design | Pin finite closure, attempt accounting and oracle independence |
| C07 sequencing | Resolved in design | Resolved in design | Resolved in design | Accept six-week flexible plan |

The reviewers' independence is self-reported. No actual pipeline or benchmark was run. Claude reports throwaway Go parsing probes; the consolidation does not independently reproduce all parser/library claims. No new fundamental architectural blockers identified. No full Round 3 architecture review recommended.

## Proposed decisions and traceability
IDs refer to each report's own R2 finding IDs; CC = Claude Code, CX = Codex, AG = Antigravity. These are proposed decisions, not owner sign-off.

| ID | Timing | Source | Disposition |
|---|---|---|---|
| R2-C01 | Mandatory before M0 exit/M1 spec | CC R2-01; CX R2-01; AG R2-F02 | Dataset-global conflicts; explicit finite closure; withhold certified aggregates |
| R2-C02 | Mandatory before M0 exit/M1 spec | CC R2-02 | Adopt interval-start attribution to UTC half-open windows; update examples |
| R2-C03 | M1 spec gate | CC R2-03/06; CX R2-03/04; AG R2-F01/F03 | Strict lexical/numeric/hash/output contract and independent vectors |
| R2-C04 | M1 spec gate | CC R2-04; CX R2-02 | Independent attempt reference and deterministic rejection precedence |
| R2-C05 | M1 spec gate | CX R2-05/06; CC prerequisites | Independent oracle, validate generator separately; ordinary intervals non-overlapping |
| R2-C06 | M0 procedural gate | CC R2-05/06; CX R2-07; all exit checklist | Threat and resource boundary, Git/AGENTS baseline only with owner authorization, clarify M0 vs M1 gates |
| R2-C07 | Before M2/M4 | AG R2-F02/F03; CC R2-01; CX R2-07 | Conflict evidence preservation, canonical reads and exact math; candidate DDL/verification plan before M2, authorized experiment within M2 |

### R2-C01 — conflict and closure
Choose conservative fail-closed behavior: dataset-global conflict status (distinct from incomplete/unknown) when any fully valid same-ID observation has different typed business content. Report sorted conflicting IDs and distinct payload hashes; do not emit certified aggregate numbers for any affected dataset snapshot. Do not select first/latest or double-count. A diagnostic mode excluding all versions of conflicted IDs can be a later explicit interface, not needed in M1. Windows touched by any version are locally incomplete/conflicted, and even a locally complete unaffected window cannot be certified independently of dataset-global conflict. Treat dataset certification separately from local window coverage.

For offline M1 a run is closed only after consuming an immutable finite input snapshot to EOF and reconciling all planned delivery attempts (including malformed/conflict test attempts) and expected logical IDs/content. Unexpected/missing attempts or unresolved conflicts block certification; planned negative/conflict fixtures may pass the TEST while the data remains uncertified. Scope each certification to specific manifest and input snapshot fingerprints, not to an identity namespace forever. Replay equivalent observations in a new authorized run with recorded attempt expectations; cannot silently amend an already certified snapshot. Additional unseen/conflicting input makes any current result provisional/uncertified; prior artifact is historical evidence only and must not be presented as current. M2 transport completion protocol is later ADR-005.

### R2-C02 — window attribution
Claude alone highlights a valid domain issue: an aligned one-minute record ending at 12:01 currently belongs to the next minute. Existing end-attribution is mathematically defined, not inherently a broken algorithm. Choose interval-start attribution because it better matches the ordinary synthetic reporting model: observation covers [observed_at - interval_us, observed_at); assign all quantities and its sample to the UTC half-open bucket containing interval start; no proportional splitting. For a record of 10s ending at 12:01:00, start 12:00:50, belongs to [12:00,12:01). An interval starting exactly at 12:01 belongs to next bucket. Normal generator intervals non-overlapping per node/stream; overlapping inputs only deliberate documented experiments. Revise ADR-002 worked examples and test bucket boundaries, cross-boundary interval, same included observation sets.

### R2-C03 — lexical, numeric and hash contract
Pin ASCII identifiers case-sensitive, no case folding; strict UTC uppercase T/Z, exactly six fractional digits, valid dates, seconds 00–59, explicit date and interval-start bounds. Reject negative zero, exponent/fractional number tokens, decoded duplicate keys, unknown or case-mismatched names, required nullable latency missing, and out-of-range integers. Specify ingested_at null handling, LF/CRLF, blank-line, size limit and EOF rules. latency_us null or 0..i64::MAX. Explicit payload preimage prefix np-payload-v1| (new proposed version tag), lower-case SHA-256, no trailing newline, recalculate and independently verify vectors for numeric/null samples. Retain identity prefix np-id-v1|. Exact integer nearest rank (95*n+99)/100 or (99*n+99)/100 using checked widened arithmetic; exact aggregate sums and rational components, canonical decimal strings for widened JSON outputs. Distinguish zero and null. Add n=20,100 and two/three maximum sums as fixtures.

Independent check: round 2's old (unprefixed) example identity and payload digests reproduce as 16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87 and 5d639248e2d42e5d225d2e0bafa932829b1adbed30d85bd41063f21ab0d98b38. New prefix requires new payload hashes. AG's float32 example needs qualification: stored 0.99f32 is approximately 0.9900000095367432; high-precision multiplication gives 99.00000095367432, but rounding multiplication itself to binary32 gives 99.0. Use integer ranks regardless; don't claim all native f32 calculations produce rank 100.

### R2-C04 — attempts and deterministic validation
Manifest has logical expected records and a separate delivery-attempt ledger keyed outside payload (fixture/run ID + position or stable planned attempt reference). Validate attempt classification per reference even if malformed JSON has no event ID. Define precedence size -> JSON syntax/decoded keys -> schema version -> exact fields/types -> ranges/time -> identity -> duplicate/conflict; freeze within-stage priority/reason codes to make two implementations agree. Only fully valid events participate in conflict detection. Known intentionally invalid attempts must be accounted for without being mistaken as valid logical identities. Test replacing one reject with duplicate other despite identical counts.

### R2-C05 — independent verification and learning
Separate generator correctness (hand-worked cases validating input units/sequence/identity), Rust implementation behavior (separate reference from approved spec only) and pipeline preservation (manifest comparison). Independent Python oracle is a candidate, not required production service. Assign distinct author/session without implementation access; freeze manually checked golden values before implementation. Required mutants: mean-of-ratios, off-by-one rank, wrong interval boundary, lost+duplicate cancelling counts, conflict last-write-wins, shared generator wrong unit. Maintain owner Rust exercise and learning notes.

### R2-C06 — human gates
Six-week plan accepted as a flexible estimate (25–33 learning days; 30 nominal workdays, actual availability unknown). Minimal Tokio may be needed M2a; M2b adds async tasks/channels/cancellation. Do not start implementation on conditional architecture approval. Amend ADRs/master plan consistently and freeze M1 spec. Create initial threat model/resource and safety assumptions (inspect actual Docker allocation before M2), authorized Git/.gitignore/AGENTS baseline; record fingerprints and approvals. Focus review on changed clauses/M1 spec, not repeat macro review. M0 completion and separate M1 implementation authorization both require human decision.

### R2-C07 — later ADR and experiment gates
ClickHouse ReplacingMergeTree can erase same sorting-key conflicts during background merges; a candidate payload-hash-inclusive key or append-only evidence store must preserve conflict evidence across batches, time buckets and partitions before canonicalization. Test changed timestamps/keys, changed batch boundaries, merges on/off; never assume FINAL alone detects conflicts. Official reference: https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/replacingmergetree . Compare exact rank and widened sum against pinned database versions, not assumed function equivalence. Before M2 approve DDL hypothesis, failure model and verification plan; allow an explicitly authorized early M2 storage experiment to validate it before integrated implementation. No circular requirement to run production code before authorizing experiments. Other ADR-005–010 remain at intended milestone gates.

## Exit recommendation
Accept architectural direction. Complete targeted contract edits and M1 specification, threat/resource baseline, authorized Git guidance and final owner review. No need for third full multi-agent M0 round; review the precise amendments and M1 spec independently. Do not mark XIA-142 done or implement M1 until approval. No repository files, original plan or Linear records were modified by this consolidation.
