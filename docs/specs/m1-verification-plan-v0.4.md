# M1 — Verification Plan
**Revision:** 0.4 | **Date:** 2026-12-29 | **Tracking:** XIA-143
**Status:** Candidate for focused closure review; no empirical implementation evidence exists. Normative contract: m1-telemetry-core-v0.4.md. S01–S10 owner-approved dispositions incorporated; no authorization to implement.

## 1. Independent oracle and acceptance (S03, S04, S10)
Freeze approved spec, hand-derived calculations, canonical fixture bytes and independently verified input/manifest/expected hashes before implementation evaluation. Use separate clean-room Python oracle authoring session: sees only approved spec and fixtures, not production Go/Rust code or outputs. No shared production/reference functions; oracle computes from raw input and contract, not generator's expected aggregates. Independently validate generator mathematics, expected normal generation config/namespace and exact input/manifest bytes. Verify all snapshots against external owner-approved fingerprints and known namespace binding; internal certified=true alone insufficient. The harness must detect jointly replaced input+manifest even if internal reconciliation passes. Confirm reference and hand values agree independently before comparing actual Rust result. Compare exact parsed normative JSON, types, key sets, list order and process exit code. Cosmetic JSON whitespace/key ordering irrelevant for evaluator result; canonical generator bytes are exact. Negative fixtures pass when expected status and diagnostics match, including nonzero exit. Never rewrite expected outcomes to fit code.

## 2. Mandatory P0 verification matrix
| ID | Scenario & mandatory subcases | Expected assertions |
|---|---|---|
| V01 | Same namespace, complete resolved config and seed replay (fixed/now-relative replay with recorded base); seed 0 and 42 generator examples; different namespace; known binding alteration; replaced input+manifest | Exact canonical input + manifest bytes and SHA; numeric order node-9999 then node-10000; omit ingested_at; different namespace IDs; harness fails known altered binding and original fingerprint even if internal snapshot certifies. |
| V02 | Both original ID/payload vectors; reordered JSON and changed ingested_at, changed timestamp/payload under same tuple, old ID with changed tuple | Equal typed business/hash for equivalent payload; changed business conflict, wrong identity invalid. Compare complete result structure and leaf types. |
| V03 | JSON syntax and multi-fault validation precedence; BOM/UTF16, invalid UTF8/escape/unpaired surrogate, NaN, non-object/blank/trailing; duplicate escaped and nested keys; schema_version wrong/missing/1.0; unknown/missing/wrong-case field, null ingested_at, -0, negative/fraction/exponent, leading zero, very long integer; wrong identity+foreign dataset | First applicable reason per truth examples below; no library acceptance or precision fallback. |
| V04 | LF/CRLF and EOF, 65536/65537 bytes content; 65536+CRLF accepted if content otherwise valid; content 65536+standalone CR EOF oversized; final LF/no LF, empty/blank, oversized then valid, LF converted to CRLF with old manifest | Exact raw line digest, file hash differing on physical delimiter change; oversized drained within input cap; no phantom attempt after LF; standalone CR hashed; LF/CRLF with same manifest incomplete despite matched line hashes. |
| V05 | >2^53 and i64 max; max+1, 400-digit integer, lost>sent, valid/invalid leap date, leap seconds, offset, event timestamp ends, interval underflow | Numeric magnitude exact; huge positive token DOMAIN_RANGE, wrong lexical token FIELD_SHAPE; lower/upper bounds accepted if interval start in range. |
| V06 | Same ID same content; X/X/Y under one ID across windows/batches in both orders; multiple conflicting IDs; valid + malformed same-ID record | Every actual valid X/X/Y classified CONFLICT; malformed version INVALID and excluded; sorted distinct hashes and all IDs reported; global aggregates=null. |
| V07 | Invalid attempts missing ID, substituted duplicate/invalid with equal count, altered content with same ID, extra/missing equivalent event | Exact attempt index/raw hash/disposition/reason/ID + logical membership/content comparisons both directions, sorted diagnostics, certified=false when mismatch. |
| V08 | Exact expected INVALID incl. all-INVALID; deliberate conflict; wrong rejection reason, missing/extra/hash mismatch; conflict+hash/missing; resource or I/O after conflict | Four status truth table below, exact parsed normative result and exit codes, test pass distinct from certified, full EOF required. |
| V09 | Interval starts one microsecond before and exactly at boundary; ends exactly at 12:01 vs starts exactly 12:01; spanning boundary | Entire count/sample belongs to bucket at interval_start, no splitting. |
| V10 | A sent10/lost1 and B sent90/lost0, plus zero denominator | Exact 1/100 not 5%; null entire ratio when sent=0. |
| V11 | Null vs zero latency; repeated samples; populations 0,1,19,20,21,99,100,101 | exact nearest-rank formula with repeated samples and null excluded; [1..20] p95=19,p99=20, [1..100] 95/99; null at n=0. |
| V12 | Two/three max i64 inputs, adjacent values beyond 2^53 | 18446744073709551614 / 27670116110564327421 exactly, no floats. |
| V13 | Complete empty bucket, empty logical set with planned invalids, expected valid out-of-window (manifest invalid), actual valid out-of-window alone and with conflict, analytical endpoints | Empty zeros and nulls; expected out-of-window run_error; actual incomplete, conflict wins; latest 2099 minute ends 2100-01-01; earliest 2000 event can use aligned bucket beginning before year 2000. |
| V14 | Delivery permutation with remapped indices/manifest; batch segmentation; nested aligned windows with unequal denominators, repeated samples and empty buckets | Same canonical metrics across order and batch for equally included set, different transport provenance allowed; additive fine totals equal coarse, ratios from combined sums/counts, percentile from pooled sample multiset not averaged fine percentiles. |
| V15 | Mutation tests mapped below; shared generator/manifest wrong units | Each targeted mutant fails intended semantic assertion; restore original baseline, rerun clean. |
| V16 | At max and limit+1 record/attempt/window/manifest/input bounds, delimiter-less stream drain crossing raw cap, manifest nesting/depth, direct accumulator overflow injection, resource/I/O failure, output write failure | No partial certification, streaming cap observed, run_error priority and exit 4; checked overflow unit errors, no impossible e2e overflow claim. Event depth >32 INVALID_JSON; manifest depth >32 RESOURCE_LIMIT. |
| V17 | Formatting/lint/build/test, exact version/command evidence, owner Rust exercise | Owner explains types/ownership/borrowing/Option/Result/checks and fixes a small Rust defect; Go/Rust learning notes, final clean baseline. |
| V18 | Manifest structural & internal consistency: missing/extra/duplicate keys, wrong version/profile/nullability, noncanonical numbers/strings, invalid embedded ID/hash, foreign dataset, duplicate IDs, index gaps/duplicates, impossible planned attempts, config/grid/range/limits, curated normal contrast | Exact run_error_reason; correct-but-inaccurate expectations instead produce incomplete/conflicted once evaluated; normal/curated golden manifests reproducible; null hashes/reconciliation as specified, no input read after definitive manifest rejection. |

### V03 compound reason examples
All cases use otherwise legal records except stated defects; maintain exact physical raw digest even if invalid.
| Defects | Expected reason |
|---|---|
| Oversized + invalid UTF8 | LINE_TOO_LARGE |
| Invalid escape or depth 33 + duplicate keys | INVALID_JSON |
| Duplicate decoded keys + unsupported version/missing field | DUPLICATE_KEY |
| version "1"/1.0/missing + unknown field | SCHEMA_VERSION |
| canonical integer form violation (-0/-1/1e0) + incorrect ID | FIELD_SHAPE |
| lost>sent or canonical 400-digit integer + wrong ID | DOMAIN_RANGE |
| wrong event_id and another dataset | IDENTITY_MISMATCH |
| fully valid record from another dataset | DATASET_MISMATCH |
| unpaired surrogate, NaN, BOM, leading zero | INVALID_JSON |
| unknown nested field containing decoded duplicate names | DUPLICATE_KEY |

Add pairwise adjacent category cases; preserve known-legal independent variants. Apply equivalent syntax/depth checks to manifests under §4.

### V08 status / exit examples
| Condition | Status | certified | aggregates | exit |
|---|---|---|---|---:|
| EOF + all hashes/attempts/logical content match | complete | true | array | 0 |
| Expected INVALID fully reconciled, including no logical data | complete | true | array of buckets | 0 |
| Actual valid out-of-range without conflict | incomplete | false | null | 3 |
| Expected valid but actual invalid, missing, extra, wrong digest or content | incomplete | false | null | 3 |
| Deliberate actual same-ID conflict, even if planned and matching | conflicted | false | null | 2 |
| Conflict + missing attempt or input hash mismatch | conflicted | false | null | 2 |
| Invalid/unreadable manifest or input I/O/resource failure after conflict | run_error | false | null | 4 |
| Unit checked arithmetic overflow or output write failure | run_error (output failure may have no valid JSON) | false | null | 4 |

For non-run_error compare every array and exact per-index expected/actual/matched row. For run_error reconciliation=null, available full-file hashes only and exact run_error_reason. No input file read when manifest rejected. CLI write failure verified through exit 4 and harness rejection of truncated/nonconforming JSON, not by requiring output that cannot be written.

### V14/V15/V16 independent assertions
- Fine buckets [1,100] latency and [2,3,4] latency: pooled [1,2,3,4,100] p95=100, p99=100, not an average of fine percentiles (100 and 4). Fine loss 1/10 and 0/90 -> coarse 1/100, latency means recomputed from sums and sample counts. For repeated [1,1,100] retain three samples. Both included event sets and windows must be equivalent.
- Mutants/detectors: average loss -> V10/V14; drop repeated/null/sample or off-by-one rank -> V11/V14; end attribution/partition -> V09; last-write-wins/first-write-wins/omit earlier equivalent duplicates -> V06/V08; count-only or ID-only -> V07; ignore invalids -> V07/V08; shared wrong unit -> V01/independent golden; float coercion or signed i64 aggregate -> V12; wrong namespace/manifest trust -> V01/V18; dropped dataset validation or reason precedence -> V03; wrong CRLF hashing -> V04. Each mutant must fail relevant assertion, not only crash or formatting check.
- At most 100000 valid records * (2^63-1) = 922337203685477580700000 (80 bits), below i128. Unit-inject accumulator near i128 max for checked addition overflow -> ARITHMETIC_ERROR. Test large permitted sums and physical/structural resource caps separately. Actual max-size workload if confirmed host budget permits; otherwise explicitly report unmeasured operational capacity. Test manifest raw size and attempt/window list limit-plus-one deterministically, no unbounded allocations. Use binary I/O and cap while draining no-newline input.

## 3. Independent worked fixture
Use curated namespace worked-base-v1, node-A, interval-v1, source_seq A=0 B=1 C=2 D=3 E=4, region-1/core, date 2026-01-01, 10-second intervals ending 12:00:10 A (100 bytes,10 sent,1 lost,latency10), 12:00:20 B (200,90,9,40), 12:00:30 C (30,0,0,null). Equivalent A duplicate contributes no extra logical count. [12:00,12:01) has 330 bytes,100 sent,10 lost, loss=10/100; 3 observations,2 samples,latency sum50,mean50/2,p95=p99=40. A with changed bytes120 under same ID is global conflict (deliberate variant, new snapshot; no new generation binding). Changing B lost to0 in separate curated namespace worked-loss-v1 yields loss1/100 for A+B+C. D ends12:01:00 interval10s belongs 12:00 bucket; E ends12:01:10 belongs 12:01. D/E are separate boundary extension under namespace worked-boundary-v1, with independently chosen measurements e.g. bytes1,sent1,lost0,latency null. Old published digest vector namespace ds-001 remains separate. No unintended collisions among examples; deliberate mutations explicitly reuse IDs only against known expectations.

## 4. Golden vectors

Vector 1 (ASCII, no newline):

```text
np-id-v1|ds-001|node-A|interval-v1|0
16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87
np-payload-v1|1|ds-001|node-A|interval-v1|0|16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87|2026-01-01T12:00:10.000000Z|10000000|region-1|core|100|10|1|10
3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1
```

Vector 2 (ASCII, no newline):

```text
np-id-v1|ds-001|node-A|interval-v1|1
b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500
np-payload-v1|1|ds-001|node-A|interval-v1|1|b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500|2026-01-01T12:00:20.000000Z|10000000|region-1|core|100|10|1|null
4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60
```

### Generator vectors (independent calculation, no Go/Rust implementation)
Use exact preimage np-gen-v1|seed|node-0001|source_seq|field; SHA-256 first 8 bytes unsigned big-endian. Corrected seed42/seq0 lost=693 (not 795), unused latency value=534224 (not 507419). Null remains null.
| Seed | Seq | Bytes | Sent | Lost | Presence mod 5 | Latency value mod 1000001 | Output latency |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 633407 | 344 | 278 | 4 | 537697 | 537697 |
| 42 | 0 | 71924 | 957 | 693 | 0 | 534224 | null |
| 42 | 1 | 730614 | 643 | 507 | 0 | 511982 | null |
| 42 | 2 | 672766 | 806 | 433 | 3 | 901333 | 901333 |

### Complete normal golden fixture and expected result
The following single-record golden uses namespace golden-gen-v1, seed 42, node_count=1, observations_per_node=1, interval_us=10000000, base_time=2026-01-01T12:00:00.000000Z, region-1/core, window_us=60000000, range [12:00,12:01). Each JSONL/manifest code block represents exact compact ASCII bytes with one terminal LF, no Markdown fences. Result compared semantically, not by raw bytes. Hashes computed independently using Python hashlib and integer arithmetic from the contract; reviewers must independently recompute, not run a production generator.

**golden-gen-v1.jsonl**

```json
{"schema_version":1,"dataset_id":"golden-gen-v1","node_id":"node-0001","stream_id":"interval-v1","source_seq":0,"event_id":"c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863","observed_at":"2026-01-01T12:00:10.000000Z","interval_us":10000000,"region":"region-1","network_domain":"core","bytes_delta":71924,"packets_sent":957,"packets_lost":693,"latency_us":null}
```

**golden-gen-v1.manifest.json**

```json
{"manifest_version":1,"dataset_id":"golden-gen-v1","generator_version":"np-gen-v1","seed":"42","base_time":"2026-01-01T12:00:00.000000Z","generator_config":{"node_count":"1","observations_per_node":"1","interval_us":"10000000","region":"region-1","network_domain":"core","mode":"fixed"},"profile":"normal","input_sha256":"bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866","window_us":"60000000","window_start":"2026-01-01T12:00:00.000000Z","window_end":"2026-01-01T12:01:00.000000Z","expected_logical":[{"event_id":"c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863","payload_hash":"91fb4d114d9eae211ae95a04c0b6bee0d52a698d14442f8e70b2cb4571c59517","business_content":{"schema_version":1,"dataset_id":"golden-gen-v1","node_id":"node-0001","stream_id":"interval-v1","source_seq":0,"event_id":"c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863","observed_at":"2026-01-01T12:00:10.000000Z","interval_us":10000000,"region":"region-1","network_domain":"core","bytes_delta":71924,"packets_sent":957,"packets_lost":693,"latency_us":null}}],"expected_attempts":[{"delivery_index":"0","raw_line_sha256":"ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90","expected_disposition":"VALID","expected_reason":null,"event_id":"c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863"}]}
```

| Digest | SHA-256 |
|---|---|
| Raw line (no LF) | `ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90` |
| Input (including LF) | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| Manifest (including LF) | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| Business payload | `91fb4d114d9eae211ae95a04c0b6bee0d52a698d14442f8e70b2cb4571c59517` |

**Expected result, exit 0**

```json
{
  "result_version": 1,
  "dataset_id": "golden-gen-v1",
  "status": "complete",
  "certified": true,
  "snapshot": {
    "manifest_sha256": "a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79",
    "input_sha256": "bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866"
  },
  "run_error_reason": null,
  "reconciliation": {
    "input_sha256_matched": true,
    "attempt_counts": {
      "total": "1",
      "valid": "1",
      "duplicate": "0",
      "conflict": "0",
      "invalid": "0"
    },
    "attempts": [
      {
        "delivery_index": "0",
        "expected": {
          "raw_line_sha256": "ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90",
          "disposition": "VALID",
          "reason": null,
          "event_id": "c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863"
        },
        "actual": {
          "raw_line_sha256": "ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90",
          "disposition": "VALID",
          "reason": null,
          "event_id": "c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863"
        },
        "matched": true
      }
    ],
    "missing_logical_ids": [],
    "unexpected_logical_ids": [],
    "logical_content_mismatches": [],
    "out_of_range_logical_ids": [],
    "conflicts": []
  },
  "aggregates": [
    {
      "window_start": "2026-01-01T12:00:00.000000Z",
      "window_end": "2026-01-01T12:01:00.000000Z",
      "coverage": "complete",
      "observation_count": "1",
      "bytes_sum": "71924",
      "packets_sent_sum": "957",
      "packets_lost_sum": "693",
      "packet_loss": {
        "numerator": "693",
        "denominator": "957"
      },
      "sample_count": "0",
      "latency_sum_us": "0",
      "latency_mean_us": null,
      "latency_p95_us": null,
      "latency_p99_us": null
    }
  ]
}
```

## 5. Evidence, learning checkpoints and exit
M1-A: freeze spec, hand/reference fixtures and independent expectations, obtain owner approval before production implementation. M1-B: generator and parser correctness. Re-estimate days and actual resource requirements. M1-C: reconciliation/aggregate metrics. M1-D: all mandatory tests, mutation and resource evidence, independent code review and owner exercise. Implementation plan defines exact reproducible Go/Rust/Python commands, test tooling/pinned dependencies and task order; no code until final M0 and M1 spec approvals. Record contract/fixture/manifest hashes, hand calculations, oracle source revision and dependency versions, approved expected fingerprints, actual implementation revision, command + exit status, actual result hashes, elapsed time/peak RSS/scratch, mutant-to-detector evidence and restored clean baseline, failure/limitations and owner learning artifact. Run formatter/lint/test, shared negative fixtures, exact hand and oracle comparison, mutants and E2E; max 100k only if actual host budget permits, explicitly distinguish untested capacity from design limit. All P0 required with owner-approved explicit disposition of resource-limited empirical runs; no unverified performance promises. Independent code review and explicit owner M1 acceptance before M2. No future milestone infrastructure required for M1 closure.
