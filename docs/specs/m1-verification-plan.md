# M1 — Verification Plan
**Status:** Candidate; review jointly with m1-telemetry-core.md. No implementation evidence exists yet.
## Independent oracle protocol
Freeze this spec, hand-calculated golden values and independently produced Python reference in a separate clean-room session before implementation evaluation. Oracle author receives spec/fixtures only, not production Go/Rust code or outputs. Validate Go generator independently against approved examples and seed/config arithmetic, then Rust implementation against oracle, then full generator-to-core preservation. Review scripts and test expectations for tautology. Record hashes of spec, inputs, manifest, oracle and goldens. Never rewrite expected outcomes simply to pass tests.
## Mandatory P0 matrix
| ID | Test | Expected evidence |
|---|---|---|
| V01 | Same namespace/config/seed/base replay; new namespace | exact input/hash equality for replay; different IDs for new namespace; changed config reuse rejected by manifest discipline |
| V02 | Exact identity & payload vectors, JSON reordered, provenance changed | same digest and equivalent typed event; changed payload or timestamp with same tuple is conflict; changed tuple with old ID invalid |
| V03 | Input JSON lexical and structural negative cases | deterministic precedence/reason incl. duplicate escaped keys, missing nullable, wrong case, -0, exponent/fraction, invalid UTF8/BOM, blank, trailing data, null ingested_at, unsupported version |
| V04 | LF/CRLF and EOF, 65536/65537 bytes | exact per-line content digest and expected acceptance/rejection; oversized line drained; no phantom attempt after final newline |
| V05 | Signed bounds >2^53, max+1, lost>sent, timestamp lower/upper/invalid/leap/offset | integer preserved; invalid cases rejected; interval underflow invalid |
| V06 | Same ID same content, then conflicting content across windows / batches / reversed order | exactly one logical for equivalent duplicates; global conflicted, all conflicting IDs/hashes reported, aggregates null irrespective of order |
| V07 | Invalid attempts missing ID, duplicate reject replaces another, equal counts with missing or altered event | exact planned index/hash/classification/content mismatch; certification false |
| V08 | EOF plus missing expected attempt, extra, wrong input hash; valid intentional invalid; deliberate conflict | snapshot incomplete vs complete vs conflicted; test pass distinct from certified; new snapshot required for extra input |
| V09 | Interval-start boundary: record ends exactly 12:01, interval 10s; record starts exactly 12:01; cross boundary | first in 12:00 bucket, second in 12:01, cross boundary attributed entirely to start, no splitting |
| V10 | Weighted loss: A sent10/lost1, B sent90/lost0; zero denominator | 1/100, not 5%; null when total sent zero |
| V11 | Latency null vs zero; populations 0,1,19,20,21,99,100,101 | exact nearest-rank integer formula; [1..20] p95=19,p99=20; [1..100] p95=95,p99=99; null for n=0 |
| V12 | Two/three max i64 inputs | exact decimal 18446744073709551614 / 27670116110564327421; checked i128, no float coercion |
| V13 | Complete empty window, missing expected observation, out-of-range record | empty zero counts + null metrics; other cases not certified, aggregates null |
| V14 | Permutation with remapped manifest, grouping and nested aligned windows | same logical aggregates and status on equally included event sets; physical positions may differ |
| V15 | Mutation tests: averaged loss, off-by-one rank, wrong interval boundary, last-write-wins, count-only, shared incorrect unit | independent comparisons fail every mutant; restore baseline and rerun |
| V16 | Input/attempt/window budget and arithmetic overflow | error, no partial certified output; no crash/panic on invalid input |
| V17 | Go/Rust build/lint/test and owner exercise | reproducible command logs, versions, clean test evidence, owner explains and changes a small Rust defect |

## Independent worked fixture
Same dataset/node/stream; 10-second intervals ending 12:00:10 A (100 bytes, 10 sent, 1 lost, latency 10), 12:00:20 B (200, 90, 9, 40), 12:00:30 C (30, 0, 0, null). Equivalent duplicate A contributes no extra logical count. [12:00,12:01) has 330 bytes, 100 sent, 10 lost, loss 10/100; 3 observations, 2 latency samples, latency sum50, mean50/2, p95=p99=40. A with changed bytes120 creates global conflict: certified=false, aggregates=null, sorted conflicted IDs. Changing B lost to0 in a separate no-conflict fixture gives loss1/100. D ends12:01:00 interval10s belongs 12:00 window; E ends12:01:10 belongs 12:01. Deliberate missing or unexpected input invalidates certification even when aggregate count matches.
## Test vectors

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

These digest vectors were computed with Python independently of the not-yet-built implementation. Reviewer should independently recompute them; do not treat as executed pipeline evidence.
## Evidence and gate
Implementation plan defines exact reproducible Go/Rust/Python commands and dependency versions before coding. Run formatter/lint/test, shared negative fixtures, exact hand and oracle comparison, mutant tests and CLI end-to-end on approved small and 100k maximum dataset if resource budget permits. Archive exit code, command, input/expected/actual hashes, run status, failures and limitations. All P0 required; distinguish functional AC from verification evidence; no unverified performance promises. Independent code review before owner approves M1 and enters M2.
