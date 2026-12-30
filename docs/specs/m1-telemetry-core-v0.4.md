# M1 — Telemetry Core Specification
**Revision:** 0.4 | **Date:** 2026-12-29 | **Tracking:** XIA-143
**Status:** Owner-approved S01–S10 dispositions incorporated; candidate for focused closure review. No implementation authorized until M0 exit and final M1 spec approval.
**Depends on:** NetworkPulse_Master_Plan_v0.4.md; M0_ADRs_v0.4.md; M0_THREAT_MODEL_v0.4.md; m1-verification-plan-v0.4.md. Preserve v0.3 and all review reports. Contract below governs M1; stop on inconsistency.
**Scope:** deterministic Go fixtures; pure synchronous Rust validation, reconciliation and aggregation; independent Python oracle. No Kafka, databases, async, services, production data or networking.

## 1. Generator and namespaces (S03, S05)
- Go CLI emits input JSONL and manifest. Rust library + offline CLI evaluates supplied snapshot. Separate clean-room Python oracle from this spec and approved fixtures, not production Go/Rust code or outputs. No shared production/reference functions. Candidate layout: simulator/, engine/, contracts/, tests/fixtures/, tests/reference/, docs/learning/. Freeze small golden files in Git.
- Normal generator v1 arguments: dataset_id, seed (0..9223372036854775807), base_time (event timestamp), node_count and observations_per_node (positive integers, product <=100000), interval_us (1..86400000000), region, network_domain, and explicit window_us/start/end. Reject invalid config or intervals outside allowed range before publishing outputs. Node IDs are ASCII node- followed by decimal node index 1..node_count padded to minimum width 4 (node-0001, node-10000); numeric node order then source_seq from 0..observations_per_node-1. stream_id literal interval-v1. observed_at = base_time + (source_seq+1)*interval_us. Reject overflow, observed_at or interval_start outside event timestamp domain, or interval_start outside declared analytical range. The normal generator creates one VALID attempt per logical observation, no duplicates, invalid or conflicts; curated profiles exercise those cases.
- Define H(field) as first 8 bytes of SHA-256 over ASCII "np-gen-v1|seed|node_id|source_seq|field" (no newline), interpreted as unsigned big-endian u64. seed and source_seq canonical decimal. bytes_delta=H(bytes_delta)%1000000; packets_sent=H(packets_sent)%1000; packets_lost=H(packets_lost)%(packets_sent+1); latency_us=null if H(latency_presence)%5=0, otherwise H(latency_value)%1000001. Exact tokens shown; no signed conversion or floating arithmetic.
- For normal generation write compact ASCII JSON (subset of UTF-8), literal key order: schema_version,dataset_id,node_id,stream_id,source_seq,event_id,observed_at,interval_us,region,network_domain,bytes_delta,packets_sent,packets_lost,latency_us. No spaces, no unnecessary escapes, no BOM, LF after each record including last, omit ingested_at. JSON numeric tokens canonical decimal. Manifest canonical serialization §4. Same complete resolved configuration and window parameters => byte-identical input and manifest. Optional now-relative invocation resolves base once to exact microsecond UTC within range; persisted generator_config.mode remains "fixed" (resolved base semantics); invocation provenance can be logged separately, never in hashed replay artifacts. Replay passes recorded base and same config as fixed input.
- Dataset namespace policy: distinct business configurations require distinct dataset_id. Verification harness consumes a previously owner-approved namespace binding catalog (or prior approved normal manifest), not merely the new manifest. Compare exact typed tuple (dataset_id,generator_version,seed,base_time,node_count,observations_per_node,interval_us,region,network_domain); mode is normalized fixed, delivery order/window parameters excluded. Known namespace with different tuple fails independent acceptance before blessing new fixture; unknown historical namespace usage is not detectable. Curated fixtures assign explicit distinct namespaces for different business scenarios; equivalent replay/permutations and deliberate mutation tests can reuse IDs against a frozen approved reference. No service, DB or global namespace claim. The Rust snapshot evaluator does not enforce cross-run history.

## 2. Wire grammar, limits and precedence (S06, S09)
Read binary input, one UTF-8 JSON object per physical line. LF delimits, exclude LF and exactly one immediately preceding CR from record content; final unterminated record accepted with any terminal CR retained as content. Empty file zero attempts; blank lines invalid; final LF creates no extra attempt. Hash exact content bytes (even invalid UTF8) for each line. Input hash includes every physical byte including delimiters. Content cap 65536 bytes inclusive; drain oversized record incrementally to delimiter while hashing without storing the whole line, subject to raw file cap (abort immediately if exceeded). Do not use universal newline normalization. Strict JSON: root object, no BOM, invalid UTF-8, lone surrogate escapes, nonstandard constants (NaN, Infinity), trailing non-whitespace, syntax errors; max nesting depth 32 counting root object as 1, every nested object/array adds 1. Reject decoded duplicate keys at any depth in otherwise syntactically valid JSON. Preserve number tokens, never float-coerce. JSON whitespace allowed; string domain rules apply to decoded values.

Identifiers: ASCII regex ^[A-Za-z0-9_-]{1,64}$, case sensitive. Hash: exactly 64 lowercase ASCII hexadecimal digits. Canonical uint token 0 or [1-9][0-9]*; unbounded lexical scan within byte cap, then bounded magnitude comparison, including enormous integer tokens. Timestamp: exact YYYY-MM-DDTHH:MM:SS.ffffffZ (uppercase T/Z, six fractional digits, real Gregorian date, 00–59 seconds, no leap seconds, no offset). Event time domain 2000-01-01T00:00:00.000000Z through 2099-12-31T23:59:59.999999Z inclusive; observed_at, interval start, optional ingested_at and normal base_time must all be in this domain.

| Field | Type and domain (required except ingested_at) |
|---|---|
| schema_version | numeric token 1 |
| dataset_id, node_id, region, network_domain | identifier string |
| stream_id | string literal interval-v1 |
| source_seq | uint token 0..9223372036854775807 |
| event_id | hash string, recompute |
| observed_at | event timestamp string |
| interval_us | uint token 1..86400000000 |
| bytes_delta, packets_sent, packets_lost | uint tokens 0..9223372036854775807; lost<=sent |
| latency_us | null or uint token 0..9223372036854775807 |
| ingested_at | optional event timestamp string, explicit null invalid |

For each attempt emit exactly the first applicable reason in this order; scan complete record (within limits) for earlier-category faults, never merely follow library parsing order:
1. LINE_TOO_LARGE: content exceeds cap.
2. INVALID_JSON: invalid JSON syntax/UTF-8/BOM, non-object root, depth exceeded, unpaired surrogate, nonstandard constant, blank or trailing non-whitespace. Leading-zero token such as 01 is invalid JSON syntax.
3. DUPLICATE_KEY: any decoded duplicate object member at any depth.
4. SCHEMA_VERSION: missing schema_version or value other than exact numeric token 1 (including null, string "1", 1.0, exponent).
5. FIELD_SHAPE: missing other required field, unknown/case-mismatched field, wrong JSON type, noncanonical signed/fraction/exponent numeric token including -0. Null only for latency_us.
6. DOMAIN_RANGE: canonical integer outside bounds (including 400-digit magnitude), invalid identifier/stream/time, interval underflow, lost>sent.
7. IDENTITY_MISMATCH: event_id string not lowercase hex of expected hash, including incorrect length.
8. DATASET_MISMATCH: otherwise fully valid event whose dataset_id differs from manifest.
No payload contents echoed in diagnostics. Invalid attempt ID is null even when raw JSON contains an apparent ID. For valid record, reason=null. Resource/I/O failure is run-level, not a row reason.

## 3. Logical identity and business hash (unchanged)
event_id = lowercase SHA-256 of ASCII "np-id-v1|dataset_id|node_id|stream_id|source_seq". payload_hash = lowercase SHA-256 of ASCII "np-payload-v1|" followed by | separated fields schema_version,dataset_id,node_id,stream_id,source_seq,event_id,observed_at,interval_us,region,network_domain,bytes_delta,packets_sent,packets_lost,latency_us, in that exact order. Integers canonical decimal; latency null literal null; no newline. Typed business equality definitive, hash evidence; ingested_at, physical delivery, whitespace and property order excluded. Timestamp and values remain outside event ID; different typed business content under same ID is conflict. No last-write-wins.

## 4. Normative manifest v1 (S01, S03, S04, S07, S09)
Exactly one UTF-8 JSON object; same strict syntax/depth/duplicates/Unicode rules as §2. No unknown or omitted members at any level; business_content is exactly the 14 business fields in §3 (wire types, no ingested_at). Unless explicitly nullable, null invalid. Canonical decimal string means decoded ASCII 0 or [1-9][0-9]* with specified bound; not a JSON number. All hash and identifier strings follow §2. The table order is canonical output order for normal generation; input parser accepts any property order.

| Required key | Type and rule |
|---|---|
| manifest_version | numeric token 1 |
| dataset_id | identifier |
| generator_version | "np-gen-v1" for normal; null for curated |
| seed | canonical decimal string 0..9223372036854775807 for normal; null for curated |
| base_time | event timestamp string for normal; null for curated |
| generator_config | object below for normal; null for curated |
| profile | string normal or curated |
| input_sha256 | hash of entire raw input |
| window_us | canonical decimal string 1..86400000000 |
| window_start, window_end | analytical boundary timestamp strings (see below) |
| expected_logical | array of objects below, length 0..100000 |
| expected_attempts | array of objects below, length 0..100000 |

generator_config exact keys in canonical order: node_count, observations_per_node (decimal strings 1..100000, product <=100000); interval_us (decimal string 1..86400000000); region, network_domain (identifiers); mode (literal fixed). Normal generator serializes manifest as compact ASCII JSON in top-level and nested listed orders, business fields in §3 order, expected_logical sorted lexically by event_id and expected_attempts ascending numeric index, LF after object. Curated manifest accepts arbitrary valid JSON whitespace/key ordering; raw hashes remain byte-specific.

Each expected_logical item exact keys: event_id (hash), payload_hash (hash), business_content (object above). Validate typed business content under §2 excluding ingested_at, correct manifest dataset and in-window interval_start; recompute embedded event_id and payload_hash; top-level item ID must equal embedded ID. IDs unique.

Each expected_attempts item exact keys: delivery_index (decimal string 0..99999), raw_line_sha256 (hash), expected_disposition (VALID, DUPLICATE, CONFLICT or INVALID), expected_reason (one §2 reason for INVALID, null otherwise), event_id (null for INVALID, hash otherwise). Indices unique and cover exactly 0..length-1; manifest input may list in arbitrary order. Cross-field requirements:
- Each expected logical ID has exactly one planned VALID; its delivery index is lowest among planned VALID/DUPLICATE for that ID. DUPLICATE requires matching planned VALID and later index. No VALID/DUPLICATE for a missing logical entry.
- Each planned CONFLICT ID has >=2 CONFLICT attempts, no logical entry, no planned VALID/DUPLICATE for that ID. Planned CONFLICT attempts may include equivalent repeats; distinct raw hashes do not prove differing typed content; actual groups decide conflict. No proof of planned typed conflict versions from manifest alone.
- INVALID has no usable logical ID. Planned all-INVALID/empty snapshot permitted with empty logical set and nonempty window range. Deliberate negative tests can use valid but inaccurate expectations (e.g. correct embedded hash for changed content versus actual input); structurally or internally inconsistent manifest is run_error, not incomplete.
- Normal profile expects exactly node_count*observations_per_node logical entries and attempts, all planned VALID; content must match declared namespace, configured region/domain, interval, node indices, source sequences and generated timestamps (complete unique grid). Actual numerical generator values independently validated by harness, not derived as a second generator in core. Curated negative cases use curated profile. All timestamp/config bounds checked before input processing.

Analytical boundaries use same lexical format as event time but supported inclusive range 1999-12-31T00:00:00.000000Z through 2100-01-02T00:00:00.000000Z, enabling epoch-aligned buckets near event-domain ends. Require window_start < window_end, both aligned to UNIX epoch in integer microseconds modulo window_us, 1..100000 exact windows. Expected logical interval_start in [window_start,window_end). Actual out-of-window record remains valid for identity grouping, subsequently marked out-of-range. Source interval may cross bucket or analytical end; only start determines attribution.

Resource ceilings: raw JSONL <=256 MiB physical bytes (268435456); manifest <=128 MiB raw bytes (134217728), including trailing whitespace. Each attempt/logical list and actual attempts <=100000; windows <=100000; depth and string/token constraints above. Limits checked during streaming before extra allocation; a manifest length/count/window count violation is run_error RESOURCE_LIMIT (for syntax/shape or internal contradiction inside limits, MANIFEST_INVALID). Manifest depth >32 is RESOURCE_LIMIT; event depth >32 INVALID_JSON unless a run-level budget is exhausted. For fully read manifests within raw cap, check depth during parse; if depth exceeds cap abort RESOURCE_LIMIT. Otherwise invalid JSON/decoded duplicate keys or wrong top-level/nested structure is MANIFEST_INVALID; for a structurally readable manifest, lengths of recognized expected_logical/expected_attempts arrays and positive aligned window count exceeding caps are RESOURCE_LIMIT, then check remaining semantic predicates. A syntactically valid but unaligned/reversed/empty window range is MANIFEST_INVALID. Max working RSS <=4 GiB and scratch <=2 GiB across verification processes, sequential by default. Local budget must be confirmed before execution; if cannot safely meet caps, abort with RESOURCE_LIMIT rather than silent partial output. Cap exceed takes priority over syntax failure for material already read; no scan beyond raw byte cap. No oversized artifacts in Git.

## 5. Snapshot evaluation and certification (S04, S07)
1. Read bounded manifest fully, hash raw bytes at EOF; validate syntax, shapes, bounds and internal consistency before reading input. On definitive failure stop. No independent expected fingerprint is assumed by evaluator.
2. Read input with binary framing and caps, assign 0-based delivery_index, hash raw snapshot on EOF and record content per attempt; validate §2. Group only fully valid attempts globally by event_id across all batches/windows, never discard versions.
3. For each valid group, compare typed content: multiple distinct contents -> every valid attempt is CONFLICT; record sorted distinct payload hashes. Otherwise lowest index VALID, remaining DUPLICATE. Invalid rows stay INVALID with reason, event_id=null. Compare actual vs planned per index, digest, disposition, reason, ID in both directions. Compare canonical logical ID sets (only non-conflicting group representatives) and typed content/hash. Out-of-range set includes all valid versions outside declared interval-start range, including conflicts. Classify no matter whether manifest matched actual raw hash.
4. Status priority run_error > conflicted > incomplete > complete. run_error on manifest read/validation, input interruption/I/O, resource or arithmetic failure; unclosed finite stream never certifies. conflicted if any actual valid group conflict even if input hash, attempts or expected sets differ. incomplete if no conflict but hash mismatch, attempt mismatch, logical difference, out-of-range ID or pending/unreconciled expectation. complete only after EOF, matching input hash and all attempt/expected logical content reconciled, no conflict, no out-of-range, no error. A planned INVALID exactly reconciled does not by itself prevent complete. Planned CONFLICT always yields non-complete (actual conflict => conflicted; absent actual conflict => incomplete due to mismatch). Negative test pass is harness judgment, not certification.
5. certified=true iff complete, **relative to supplied manifest**. This is snapshot reconciliation, not proof of authenticity, source truth or independently correct generator. Independently accepted fixture also requires external owner-approved input/manifest fingerprints, namespace binding and oracle expectations. Consistent replacement of both files can internally certify but fails original-baseline acceptance. Additional input creates new snapshot. Never certify global conflicting snapshot or emit provisional aggregates in M1.

## 6. Exact metrics and normative CLI output (S02)
For complete snapshot, interval=[observed_at-interval_us,observed_at), start identifies aligned bucket: epoch+floor((interval_start-epoch)/window_us)*window_us. No splitting, no inferred intra-window traffic or availability. Aggregate canonical observations once per bucket, include empty expected buckets. Checked i128 totals and rank products. Count, exact byte/sent/lost sums, weighted loss = sum_lost/sum_sent, sample_count and latency_sum_us over non-null samples, mean = sum/sample_count; unreduced rational, null whole object if denominator zero. p95/p99 nearest-rank sorted non-null population (repeated samples retained), one-based (p*n+99)//100, p=95 or 99; null when n=0. Empty count/totals/samples zero, ratios/percentiles null. Nested windows recompute from sums and pooled samples, not average ratios or percentiles.

Normative JSON output: one object, exact required keys below (no unknown fields at any level). JSON property order/whitespace not compared; compare parsed structure with exact string types and array ordering. All metric integer values/count/index values are canonical decimal strings; version numeric token 1. Hashes/identifiers/timestamps as defined above.

| Top-level key | Type / invariant |
|---|---|
| result_version | numeric token 1 |
| dataset_id | manifest dataset ID when validated, null on manifest validation/read failure |
| status | complete, incomplete, conflicted, run_error |
| certified | boolean, true only complete |
| snapshot | object {manifest_sha256,input_sha256}, each hash or null if full file hash unavailable |
| run_error_reason | null for other statuses; one enum below for run_error |
| reconciliation | object below for complete/incomplete/conflicted; null for run_error |
| aggregates | array of bucket objects below for complete; null for all other statuses |

run_error_reason enum: MANIFEST_IO, MANIFEST_INVALID, INPUT_IO, RESOURCE_LIMIT, ARITHMETIC_ERROR. Read/validate manifest first, then input, then reconcile/aggregate; first definitive run-level failure in this ordered processing, except cap exceed as described §4. Record fully read hash even if manifest invalid, input hash only after EOF; never fabricate a hash. Arithmetic overflow => run_error, no partial aggregates. If result output itself fails, exit 4, sanitized stderr; partial output not accepted as a result. No exception/crash counts as correct rejection.

reconciliation exact keys:
- input_sha256_matched boolean;
- attempt_counts object {total,valid,duplicate,conflict,invalid} (actual count strings, sum classifications=total);
- attempts array of objects {delivery_index,expected,actual,matched} sorted ascending numeric index over union of expected and actual indexes. expected and actual are either null when absent or exact object {raw_line_sha256,disposition,reason,event_id}. Use expected manifest and actual observed values respectively, reason and ID null rules as §4; matched true iff both sides present and all four fields equal.
- missing_logical_ids, unexpected_logical_ids, logical_content_mismatches, out_of_range_logical_ids: each array of unique hash strings sorted lexically ascending. Missing = expected minus actual canonical; unexpected = actual canonical minus expected; mismatches = intersection whose typed content/hash differs. Conflicting IDs omitted from actual canonical set; report conflicts separately. Out-of-range per §5.
- conflicts: array sorted lexically by event_id, exact objects {event_id,payload_hashes}, payload_hashes sorted distinct lowercase hashes (typed equality definitive even in theoretical digest collision).

Each bucket exact keys: window_start, window_end (aligned timestamps), coverage (literal complete), observation_count, bytes_sum, packets_sent_sum, packets_lost_sum, packet_loss (null or object {numerator,denominator} decimal strings), sample_count, latency_sum_us, latency_mean_us (null or same ratio object), latency_p95_us, latency_p99_us (null or decimal strings). Buckets ascending start. Count metrics nonnegative. CLI emits a single complete JSON result to stdout (trailing LF permitted), stderr only sanitized optional diagnostic text excluded from oracle. Exit codes: 0 complete, 2 conflicted, 3 incomplete, 4 run_error or inability to produce valid result. Harness checks exit status and parsed result shape, not exit 0 for negative fixtures. Exact CLI flag names and command packaging belong in implementation plan.

## 7. Learning and gate (S10)
M1-A frozen reference/fixtures; M1-B generator + lexical parser; M1-C logical reconciliation + analytics; M1-D verification + owner exercise. These are checkpoints, not new milestones. Re-estimate after M1-B, flexible six-week horizon. Refer to v0.4 verification plan. Owner explains ownership/borrowing, domain types, Option/Result, parse failures, checked aggregation, identity vs attempt, and fixes a small Rust defect. Learning notes compare Go/Rust. No implementation until final M0 and M1 spec approvals, no spec/golden edits to fit code. Scope changes require review.
