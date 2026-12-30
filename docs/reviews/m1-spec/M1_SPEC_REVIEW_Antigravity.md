# NetworkPulse — M1 Telemetry Core Specification & Verification Plan Review

**Reviewer:** Antigravity  
**Model:** Gemini Carbon (High)  
**Date:** 2026-12-29  
**Tracking Issues:** `XIA-143` (M1 Spec & Verification Review), `XIA-142` (M0 Finalization & Fingerprint Baseline)  
**Verdict:** **APPROVED WITH CHANGES**  
**Review Status:** Independent read-only specification review complete. Specification sufficiency is evaluated below; **zero production code, clean-room oracle code, or executed pipeline evidence exists yet.**

---

## 1. Review Metadata, Document SHA-256 Fingerprints & Vector Recomputation

### 1.1 Baseline Fingerprint Verification Against `XIA-142`

All six required local files exist under [/Users/bxl/workspace/network-pulse](file:///Users/bxl/workspace/network-pulse) and match the SHA-256 digests recorded in Linear issue `XIA-142` bit-for-bit. Git is not yet initialized in the workspace (consistent with [AGENTS.md](file:///Users/bxl/workspace/network-pulse/AGENTS.md#L7-L8) requiring explicit owner authorization before `git init`). Peer reviewer reports and Linear comments were not inspected.

| Required File | Lines | Expected SHA-256 (`XIA-142`) | Actual Local SHA-256 | Status |
|---|---:|---|---|---|
| [NetworkPulse_Master_Plan_v0.3.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.3.md) | 89 | `8c6811b22af3fdcb5b829ecb0ea5e006906288c0060d12583ef45fe4a52209d9` | `8c6811b22af3fdcb5b829ecb0ea5e006906288c0060d12583ef45fe4a52209d9` | **EXACT MATCH** |
| [M0_ADRs_v0.3.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.3.md) | 71 | `00b6be3a20406739d532df92c5e026e477770ed60374e1beec2ee98010b9db85` | `00b6be3a20406739d532df92c5e026e477770ed60374e1beec2ee98010b9db85` | **EXACT MATCH** |
| [M0_THREAT_MODEL.md](file:///Users/bxl/workspace/network-pulse/docs/M0_THREAT_MODEL.md) | 14 | `e93aff93abef3a80e7273427ffba503dd8ecb72eed3f503d74555b1514042169` | `e93aff93abef3a80e7273427ffba503dd8ecb72eed3f503d74555b1514042169` | **EXACT MATCH** |
| [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md) | 43 | `6b0fcad9a24f514b1941331737bb82298ace533e6ba793dc13ef01a860f33dbd` | `6b0fcad9a24f514b1941331737bb82298ace533e6ba793dc13ef01a860f33dbd` | **EXACT MATCH** |
| [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md) | 50 | `e385a6caf761b6b031938d44bd7d4955950af9c53b85ccb708247569c01710ef` | `e385a6caf761b6b031938d44bd7d4955950af9c53b85ccb708247569c01710ef` | **EXACT MATCH** |
| [AGENTS.md](file:///Users/bxl/workspace/network-pulse/AGENTS.md) | 8 | `f29fc580858bdea6eaa2a8321e3b29959dc21892a2d08ddbe110b43943bfbdb8` | `f29fc580858bdea6eaa2a8321e3b29959dc21892a2d08ddbe110b43943bfbdb8` | **EXACT MATCH** |

### 1.2 Independent Digest Vector & Worked Fixture Recomputation

All four SHA-256 digests in [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L30-L46) were independently recomputed from the specification rules in [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L29-L30) using both Python `hashlib.sha256` and `openssl dgst -sha256` over exact UTF-8 ASCII preimages (no trailing newline):

| Vector | Field Order / Rule Check | Spec Digest | Independently Recomputed Digest | Match |
|---|---|---|---|---|
| **Vector 1 `event_id`** | `np-id-v1\|ds-001\|node-A\|interval-v1\|0` (5 tokens, uppercase `A` valid under `^[A-Za-z0-9_-]{1,64}$`) | `16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87` | `16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87` | **PASS** |
| **Vector 1 `payload_hash`** | `np-payload-v1\|` + 14 ordered business fields (`latency_us = 10`) | `3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1` | `3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1` | **PASS** |
| **Vector 2 `event_id`** | `np-id-v1\|ds-001\|node-A\|interval-v1\|1` | `b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500` | `b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500` | **PASS** |
| **Vector 2 `payload_hash`** | `np-payload-v1\|` + 14 ordered business fields (`latency_us = null`) | `4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60` | `4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60` | **PASS** |

The independent worked fixture in [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L26-L27) and [M0_ADRs_v0.3.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.3.md#L47-L48) also verifies cleanly under **interval-start attribution** (`[observed_at - interval_us, observed_at)`):
- `A` (`observed_at = 12:00:10`, `interval_us = 10s` -> `interval_start = 12:00:00`), `B` (`12:00:20` -> `12:00:10`), `C` (`12:00:30` -> `12:00:20`), and `D` (`12:01:00` -> `12:00:50`) all map to `[12:00:00, 12:01:00)`; `E` (`12:01:10` -> `12:01:00`) maps to `[12:01:00, 12:02:00)`.
- For `{A, B, C}`: `observation_count = 3`, `bytes = 330`, `sent = 100`, `lost = 10`, unreduced `loss = 10/100` (`1/10`), `sample_count = 2`, `latency_sum_us = 50`, unreduced `mean = 50/2` (`25`), `p95 = 40`, `p99 = 40`.
- Integer rank checks: `[1..20]` -> `(95*20+99)//100 = 19`, `(99*20+99)//100 = 20`; `[1..100]` -> `(95*100+99)//100 = 95`, `(99*100+99)//100 = 99`.
- Wide sum checks: `2 * i64::MAX = 18446744073709551614`; `3 * i64::MAX = 27670116110564327421`.

---

## 2. Executive Verdict

### Verdict: **APPROVED WITH CHANGES**

The v0.3 baseline and M1 specification suite represent very strong specification engineering. All Round 2 architectural amendments (`interval-start` attribution `[observed_at - interval_us, observed_at)`, global conflict fail-closed with `status = conflicted` and `aggregates = null`, `np-payload-v1|` domain separation, case-sensitive `^[A-Za-z0-9_-]{1,64}$` identifiers, uppercase non-leap microsecond UTC timestamps, `latency_us` `0..=i64::MAX`, base-10 string output integers with exact unreduced rational pairs, and snapshot-scoped EOF + attempt + logical set reconciliation) are **internally consistent across all six v0.3 documents**, stay strictly within offline synchronous M1 boundaries (zero premature Kafka/ClickHouse coupling), and preserve the six-week Rust learning goals.

However, because [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4) enforces a **strict clean-room boundary** (*"Oracle author receives spec/fixtures only, not production Go/Rust code or outputs"*), **two `P0` clean-room contract gaps (`M1-F01`, `M1-F02`)** and **two `P1` boundary/precedence ambiguities (`M1-F03`, `M1-F04`)**—plus one minor `P2` test-mechanics clarification (`M1-F05`)—must be amended directly into `m1-telemetry-core.md` and `m1-verification-plan.md` (~30–35 lines total) **before** launching the clean-room Python oracle session and authorizing M1 implementation planning:

1. **`M1-F01` (`P0`):** Exact JSON key names/structures for the **CLI/Oracle Evaluation Output Report** (and `generator_config` nullability on hand-curated non-generator manifests) are described in prose rather than frozen field names, guaranteeing a JSON schema diff failure between an isolated Python oracle and the Rust CLI.
2. **`M1-F02` (`P0`):** The `np-gen-v1` deterministic PRNG specification mixes range notation and modulus notation (`bytes_delta 0..999999, packets_sent 0..999` vs. `latency_value modulo 1000001`), leaves normal-mode wire formatting (`ingested_at` omission, JSON key order/spacing) implicit despite requiring byte-identical replay (`V01`), and lacks a worked generator vector.

Once `M1-F01`–`M1-F04` (and `M1-F05`) are incorporated and approved by the owner, M1 implementation planning is ready to proceed without another review round.

---

## 3. Specification Correctness and Completeness

| Checklist Area (`XIA-143`) | Assessment |
|---|---|
| **Wire & manifest grammar, reproducibility, vectors, precedence & limits** | **Strong, subject to `M1-F02` & `M1-F03`:** Record framing (`LF`/`CRLF`, `65536`-byte cap), integer/timestamp domains, and identity/payload hash vectors are exact and verified across all six docs. Needs explicit `% 1000000` / `% 1000` generator moduli + deterministic wire formatting (`M1-F02`) and sharper `SCHEMA_VERSION` / `FIELD_SHAPE` / `DOMAIN_RANGE` + Python BOM/surrogate/`-0` boundaries (`M1-F03`). |
| **Attempt & logical reconciliation, EOF closure, global conflict fail-closed, negative fixtures** | **Strong, subject to `M1-F01` & `M1-F04`:** Two-phase global grouping (`VALID`/`DUPLICATE`/`CONFLICT`/`INVALID`), `delivery_index` + `raw_line_sha256` binding, and `aggregates = null` fail-closed posture prevent silent data corruption and count-only tautologies. Needs frozen output JSON field names (`M1-F01`) and explicit confirmation of planned-`INVALID` certification (`V08`) + out-of-window attempt disposition (`M1-F04`). |
| **Half-open UTC interval-start attribution, exact arithmetic, nulls, nearest-rank & empty windows** | **Sound (`M1-F04` upper-window tweak only):** Interval-start attribution `[observed_at - interval_us, observed_at)` is 100% consistent across `ADR-002` v0.3, Master Plan v0.3, M1 Spec, and Verification Plan; integer nearest-rank `(p*n+99)//100` and unreduced rational outputs eliminate float drift. Only manifest/output `window_end` needs allowance up to `2100-01-02T00:00:00.000000Z` so valid late-`2099-12-31` timestamps (`V05`) have a legal aligned bucket (`M1-F04`). |
| **Alignment with approved ADRs, Threat Model, `AGENTS.md` & six-week learning scope** | **Fully Aligned:** Pure synchronous Rust (`engine/`), zero async/Kafka/DB leakage, minimal dependencies, bounded resource ceilings (`100k` attempts, `256 MiB`, `100k` windows, `64 KiB` line, `<= 4 GiB` RSS, `<= 2 GiB` scratch), explicit Go-vs-Rust learning notes, and a mandatory owner hands-on Rust defect-fix gate (`V17`). |

---

## 4. Verification Plan Assessment

[m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md) is well-structured: its clean-room oracle isolation protocol ([L4](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4)), 17-row P0 matrix (`V01`–`V17`), hand-worked fixture ([L26–L27](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L26-L27)), verified cryptographic vectors ([L30–L46](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L30-L46)), and explicit mutation tests (`V15`) directly guard against AI-generated tautologies and count-only validation bugs.

To make the verification plan fully executable across an isolated Python clean-room oracle, Go generator, and Rust core, add the following concrete vector and sub-scenarios:

### 4.1 Proposed Vector 3 (Deterministic Generator `np-gen-v1` Arithmetic)

Add to [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L28-L48) (`seed = 42`, `node_id = "node-0001"`, `source_seq = 0`, big-endian first 8 bytes of SHA-256):

```text
np-gen-v1|42|node-0001|0|bytes_delta      -> sha256[:8]=1d997142f80dc1f4 (u64=2132860430980071924)  % 1000000 = 71924
np-gen-v1|42|node-0001|0|packets_sent     -> sha256[:8]=ab38ee1eb6accb7d (u64=12337872994862680957) % 1000    = 957
np-gen-v1|42|node-0001|0|packets_lost     -> sha256[:8]=5d10a93316035933 (u64=6706045882032412979)  % 958     = 795
np-gen-v1|42|node-0001|0|latency_presence -> sha256[:8]=421b3a957e690ab8 (u64=4763465444619782840)  % 5       = 0 -> latency_us = null
np-gen-v1|42|node-0001|0|latency_value    -> sha256[:8]=73ac74840c7317ec (u64=8335165120849319916)  % 1000001 = 507419 (unused when presence % 5 == 0)
```

### 4.2 Missing Verification Sub-Scenarios to Pin in `V01`–`V16`

| Matrix ID | Concrete Sub-Scenario to Pin | Failure Mode Caught |
|---|---|---|
| `V01` | Verify `Vector 3` fields and verify `ingested_at` is omitted so two invocations at different wall-clock times produce identical `input_sha256` | `% 999999` vs. `% 1000000` modulus bug and wall-clock `ingested_at` breaking replay hash (`M1-F02`) |
| `V02` / `V08` | Canonical JSON structural equality check between clean-room Python oracle output and Rust CLI output across `complete`, `incomplete`, `conflicted`, and `run_error` fixtures | Divergent JSON property names/shapes between isolated oracle and Rust CLI (`M1-F01`) |
| `V03` | Multi-fault precedence probes: (a) UTF-8 BOM on line 0 (`INVALID_JSON`), (b) lone surrogate `"\uD800"` (`INVALID_JSON`), (c) nested duplicate key inside unknown field (`DUPLICATE_KEY`), (d) `{"schema_version": "1"}` and `{"schema_version": 2, "bad": 1}` (`SCHEMA_VERSION`), (e) `{"bytes_delta": -0}` and `{"bytes_delta": -1}` (`FIELD_SHAPE`) | Python `json.loads(bytes)` BOM stripping, Python surrogate acceptance, `-0` coercion, and `#4`/`#5`/`#6` precedence inversion (`M1-F03`) |
| `V04` | Exact `65,536`-byte valid JSON object terminated by `\r\n` (`65,538` raw bytes -> `VALID`) vs. `65,536`-byte content + `\r` at EOF without `\n` (`65,537` content bytes -> `LINE_TOO_LARGE`) | Fixed `65,536`-byte buffer truncation before `CRLF` stripping or accidental stripping of standalone `\r` (`M1-F05`) |
| `V05` | Valid event at `observed_at = 2099-12-31T23:59:59.999999Z` (`interval_us = 999999`) in bucket `[2099-12-31T23:59:00.000000Z, 2100-01-01T00:00:00.000000Z)`; plus `{"bytes_delta": 9223372036854775808}` (`DOMAIN_RANGE`, not `FIELD_SHAPE`) | Manifest `window_end` rejecting `2100-01-01T00:00:00.000000Z` (`M1-F04`) and `serde_json` `i64` overflow misclassified as `FIELD_SHAPE` (`M1-F03`) |
| `V08` | Contrast (a) snapshot with 1 **planned** `INVALID` attempt in `expected_attempts` (`status = "complete", certified = true`) vs. (b) snapshot where an expected `VALID` attempt is corrupted (`status = "incomplete", certified = false`) | Confusion between planned reject reconciliation and dataset corruption (`M1-F04`) |
| `V13` | Valid record for matching `dataset_id` whose `interval_start` is outside `[window_start, window_end)` AND a second sub-case where that out-of-window record also conflicts with an in-window `event_id` | First yields `status = "incomplete"` (disposition `VALID`, flagged out-of-range); second yields `status = "conflicted"` (`conflicted` > `incomplete`, `M1-F04`) |
| `V16` | Direct Rust unit test triggering `i128::checked_add` overflow on the core accumulator (`Err` -> `run_error`), plus streaming `> 268,435,456`-byte single line without `\n` aborting immediately at byte cap | Unreachable file-level `i128` overflow and unbounded memory/I/O while draining delimiter-less streams (`M1-F05`) |

---

## 5 & 6. Findings Classified as P0, P1, or P2 (With Evidence, Counterexamples, Proposed Amendments & Required Verification)

### Summary Table

| ID | Severity | Title | Primary File(s) |
|---|---|---|---|
| `M1-F01` | **P0** | Unpinned JSON Field Names for Evaluation Output Report and Curated-Manifest `generator_config` Prevent Clean-Room Oracle Interoperability | `m1-telemetry-core.md` §4–5, `m1-verification-plan.md` |
| `M1-F02` | **P0** | Ambiguous `np-gen-v1` Modulo Divisors (`% 1000000` vs. `% 999999`), Unpinned Canonical Generator Wire Format, and Missing Generator Vector | `m1-telemetry-core.md` §1–2, `m1-verification-plan.md` `V01` |
| `M1-F03` | **P1** | Validation Precedence Ambiguities (`SCHEMA_VERSION` / `FIELD_SHAPE` / `DOMAIN_RANGE`) and Python `json.loads` BOM / Surrogate / `-0` Divergence | `m1-telemetry-core.md` §2, `m1-verification-plan.md` `V03`/`V05` |
| `M1-F04` | **P1** | Upper-Bound Manifest `window_end` (`2100-01-01T00:00:00.000000Z`), Planned-`INVALID` Snapshot Certification (`V08`), and Out-of-Window Attempt Disposition (`V13`) | `m1-telemetry-core.md` §2 & §4, `m1-verification-plan.md` `V05`/`V08`/`V13` |
| `M1-F05` | **P2** | Streaming `256 MiB` Byte Cap During Oversized-Line Draining, `65536 + CRLF` Framing Edge Case, and Unit-Level `i128` Overflow Injection | `m1-telemetry-core.md` §1, §2, §4, §5, `M0_THREAT_MODEL.md`, `m1-verification-plan.md` `V04`/`V16` |

---

### `M1-F01` (`P0`) — Unpinned JSON Field Names for Evaluation Output Report and Curated-Manifest `generator_config` Prevent Clean-Room Oracle Interoperability
- **Affected Files & Sections:** [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L33-L40) (§4 L33–37, §5 L40); [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4) (§Independent oracle protocol L4).
- **Evidence & Counterexample:**
  1. **Evaluation Output Schema Gap:** Under [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4), the Python oracle author works in an isolated clean-room session seeing **only** the spec and fixtures, and [NetworkPulse_Master_Plan_v0.3.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.3.md#L15) compares Rust actual output vs. Python oracle expected output. In [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L35-L40), output contents are listed conceptually (*"Report missing, unexpected, mismatch, conflicted IDs, physical counts/dispositions and snapshot pair... exact sums of bytes/sent/lost, sample_count and latency_sum_us; weighted loss = sum_lost/sum_sent... numerator/denominator exact unreduced pairs"*), without exact JSON property names.
     - *Counterexample:* Clean-room Python emits `{"status": "complete", "certified": true, "aggregates": [{"window_start": "...", "bytes_sum": "330", "packet_loss": {"numerator": "10", "denominator": "100"}, ...}]}` while clean-room Rust emits `{"certification_status": "complete", "certified": true, "aggregates": [{"bucket_start": "...", "bytes_delta_sum": "330", "weighted_loss": ["10", "100"], ...}]}`. Both satisfy every word of §4–5, yet automated oracle comparison fails 100% of fixtures.
  2. **Curated-Fixture `Manifest v1` `generator_config` & `mode`/`profile` Literals ([L33](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L33)):** §4 L33 requires strict manifest decoding (no missing/unknown keys) and states `generator_config contains node_count, observations_per_node, interval_us as decimal strings, region, network_domain, mode` plus `seed (integer string)`. Curated hand-written fixtures (`V02`–`V13`, e.g., malformed JSON lines, mixed intervals, or hand-worked `A, B, C`) are not produced by `generator_config`. If a curated fixture sets `"generator_config": null` or `"seed": null` (or uses `"mode": "now-relative"` vs. `"now_relative"`), strict manifest decoding raises `run_error` unless nullability and exact enum strings are specified.
- **Impact:** Immediate integration blockage between the clean-room Python oracle, curated fixtures, and the Rust CLI.
- **Proposed Amendment:**
  1. In `m1-telemetry-core.md` §4 (L33), specify exact manifest field types: `manifest_version` (JSON integer `1`), `profile` (`"normal" | "curated"`), `seed` (canonical decimal string `"0"`..`"9223372036854775807"`, or `null` only when `profile == "curated"`), and `generator_config` (required object with `mode` in `"fixed" | "now_relative"` when `profile == "normal"`, or `null` when `profile == "curated"`).
  2. Add a frozen `EvaluationOutput v1` JSON contract block to §5 specifying exact keys:
     - Top level: `report_version` (`1`), `status` (`"complete" | "incomplete" | "conflicted" | "run_error"`), `certified` (`bool`), `run_error_reason` (`string | null`), `snapshot` (`{"manifest_sha256": string, "input_sha256": string}` | `null` on unreadable input/manifest), `reconciliation` (`null` on `run_error`, else `{"input_sha256_matched": bool, "attempt_counts": {"total": str, "valid": str, "duplicate": str, "conflict": str, "invalid": str}, "missing_logical_ids": [str], "unexpected_logical_ids": [str], "logical_content_mismatches": [str], "out_of_range_logical_ids": [str], "attempt_mismatches": [str], "conflicts": [{"event_id": str, "payload_hashes": [str]}]}` with all arrays sorted ascending), and `aggregates` (`null` unless `status == "complete"`, else array of `{"window_start": str, "window_end": str, "coverage": "complete", "observation_count": str, "bytes_sum": str, "packets_sent_sum": str, "packets_lost_sum": str, "packet_loss": {"numerator": str, "denominator": str} | null, "sample_count": str, "latency_sum_us": str, "latency_mean_us": {"numerator": str, "denominator": str} | null, "latency_p95_us": str | null, "latency_p99_us": str | null}`).
- **Required Verification:** JSON Schema / golden structural equality check in `V02`/`V08` asserting exact parsed JSON equality between clean-room Python oracle output and Rust CLI output across `complete`, `incomplete`, `conflicted`, and `run_error` fixtures.

---

### `M1-F02` (`P0`) — Ambiguous `np-gen-v1` Modulo Divisors (`% 1000000` vs. `% 999999`), Unpinned Canonical Generator Wire Format, and Missing Generator Vector
- **Affected Files & Sections:** [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L9) (§1 L9), [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L25) (§2 L25); [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L8) (`V01` L8, §Test vectors L28–48).
- **Evidence & Counterexample:**
  1. **Range vs. Modulus Ambiguity ([L9](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L9)):** §1 L9 states: *"first 8 bytes unsigned big-endian modulo selected range: `bytes_delta` `0..999999`, `packets_sent` `0..999`, `packets_lost` modulo `sent+1`, `latency_us` null when `latency_presence` modulo 5 = 0 else `latency_value` modulo 1000001."*
     - *Concrete Counterexample (`seed=42`, `node_id="node-0001"`, `source_seq=0`):*
       - `SHA256("np-gen-v1|42|node-0001|0|bytes_delta")[:8]` = `0x1d997142f80dc1f4` (`u64_be = 2132860430980071924`).
       - `SHA256("np-gen-v1|42|node-0001|0|packets_sent")[:8]` = `0xab38ee1eb6accb7d` (`u64_be = 12337872994862680957`).
       - `SHA256("np-gen-v1|42|node-0001|0|packets_lost")[:8]` = `0x5d10a93316035933` (`u64_be = 6706045882032412979`).
       - Implementer A interprets `0..999999` and `0..999` as inclusive value ranges `[0, 999999]` and `[0, 999]` (consistent with `0..9223372036854775807` in §2 and `latency_value modulo 1000001` for `[0, 1000000]`), dividing by **`1000000`** and **`1000`** -> `bytes_delta = 71924`, `packets_sent = 957`, `packets_lost = 795`.
       - Implementer B uses `999999` and `999` as the modulo divisors (or Rust half-open `0..999999`) -> `bytes_delta = 890197`, `packets_sent = 540`, `packets_lost = 232`.
  2. **Byte-Identical Replay vs. `ingested_at` & JSON Serialization ([L9](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L9), [L25](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L25)):** §1 L9 requires *"Same exact config replay byte-identical"* and `V01` requires *"exact input/hash equality for replay"*. If the Go generator populates optional `ingested_at` with `time.Now().UTC()`, or does not fix JSON key order, compact no-space separators (`:` and `,`), `\n` LF line endings, and `node_id` width (`node-0001`..`node-9999`, `node-10000` via `%04d`), two replays or an independent generator verifier will produce different `raw_line_sha256` and `input_sha256` digests.
- **Impact:** Independent generator verification ([m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4): *"Validate Go generator independently against approved examples and seed/config arithmetic"*) and `V01` byte-identical replay can fail despite both authors following §1 L9 in good faith.
- **Proposed Amendment:**
  1. Rewrite the modulus clause in §1 L9 explicitly as moduli: `bytes_delta = u64_be("bytes_delta") % 1000000` (`0..=999999`), `packets_sent = u64_be("packets_sent") % 1000` (`0..=999`), `packets_lost = u64_be("packets_lost") % (packets_sent + 1)`, and `latency_us = null` if `u64_be("latency_presence") % 5 == 0` else `u64_be("latency_value") % 1000001` (`0..=1000000`), using exact `field` tokens `bytes_delta`, `packets_sent`, `packets_lost`, `latency_presence`, `latency_value`, and `node_id` formatted as `node-%04d` for `1..=node_count` (`node-0001`, `node-10000`).
  2. State that normal generator v1 omits `ingested_at` and writes compact UTF-8 JSON (no extra whitespace, `\n` terminator after each line) in the exact 14-field order of §3 (`schema_version` through `latency_us`).
  3. Add **Vector 3 (`np-gen-v1` `seed=42`, `node-0001`, `source_seq=0`)** from §4.1 above to `m1-verification-plan.md`.
- **Required Verification:** `V01` independent Python generator-math check asserting `Vector 3` values and byte-for-byte `input_sha256` equality across two separate runs of the Go generator.

---

### `M1-F03` (`P1`) — Validation Precedence Ambiguities (`SCHEMA_VERSION` / `FIELD_SHAPE` / `DOMAIN_RANGE`) and Python `json.loads` BOM / Surrogate / `-0` Divergence
- **Affected Files & Sections:** [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L12) (§2 L12, L27); [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L10) (`V03` L10, `V05` L12).
- **Evidence & Counterexamples:**
  1. **`SCHEMA_VERSION` (#4) vs. `FIELD_SHAPE` (#5) on non-integer `schema_version`:** For `{"schema_version": "1", ...}` or `{"schema_version": 1.0, ...}`, L27 lists `SCHEMA_VERSION (missing/wrong version)` ahead of `FIELD_SHAPE (unknown/missing required key or wrong JSON type incl. invalid integer token form)`. Checking `schema_version != 1` directly emits `SCHEMA_VERSION`, whereas checking JSON value types first emits `FIELD_SHAPE`.
  2. **`FIELD_SHAPE` (#5) vs. `DOMAIN_RANGE` (#6) on `-1` and `i64::MAX + 1`:** L12 defines integer token syntax as *nonnegative* `0` or `[1-9][0-9]*` (rejecting `-0`, negative, fraction, exponent). Thus `{"bytes_delta": -1}` fails raw token syntax (`#5 FIELD_SHAPE`) in a lexical parser, but fails `#6 DOMAIN_RANGE` in a parser that decodes signed integers first. Conversely, `{"bytes_delta": 9223372036854775808}` (`i64::MAX + 1`) matches `^[1-9][0-9]*$`—so Python's arbitrary-precision `int` passes `#5` and emits `#6 DOMAIN_RANGE`, whereas a Rust parser deserializing directly into `i64` fails during deserialization and risks emitting `#5 FIELD_SHAPE` (or `#2 INVALID_JSON`)!
  3. **Empirically Verified Python `json.loads` vs. Rust `serde_json` Traps:**
     - Passing `bytes` to Python 3 `json.loads(b"\xef\xbb\xbf{\"a\":1}")` **silently strips the UTF-8 BOM and succeeds** (violating §2 L12 `Reject BOM`), whereas `raw.decode("utf-8")` + explicit `raw.startswith(b"\xef\xbb\xbf")` rejects it as `#2 INVALID_JSON`.
     - Python `json.loads('{"node_id": "\\uD800"}')` **succeeds** (returning a lone UTF-16 surrogate string that fails later at `#4`/`#6`), whereas Rust `serde_json` rejects unpaired UTF-16 surrogates (`\uD800`–`\uDFFF`) immediately at **`#2 INVALID_JSON`**.
     - Both Python `json.loads` and Rust `serde_json` integer deserializers **silently parse `-0` to `0`** unless raw numeric tokens are lexically validated before numeric conversion.
- **Impact:** Mismatched `expected_reason` codes (`INVALID_JSON` vs. `FIELD_SHAPE` vs. `DOMAIN_RANGE`) between the clean-room Python oracle, curated `V03`/`V05` manifests, and the Rust validator.
- **Proposed Amendment:** Tighten §2 L27 category definitions as follows:
  - `#2 INVALID_JSON`: raw byte prefix `0xEF 0xBB 0xBF` (UTF-8 BOM) or UTF-16/32 BOM, invalid UTF-8 bytes, blank/whitespace-only line, non-object root value, trailing non-whitespace tokens, JSON syntax errors, or unpaired UTF-16 surrogate escapes (`\uD800`–`\uDFFF`).
  - `#3 DUPLICATE_KEY`: duplicate decoded key names inside *any* JSON object (root or nested).
  - `#4 SCHEMA_VERSION`: root object lacks `"schema_version"`, or `"schema_version"` raw token is not canonical integer `"1"` (all missing, wrong-type, negative/float, or `!= 1` values for `schema_version` emit `SCHEMA_VERSION`).
  - `#5 FIELD_SHAPE`: on a `schema_version == 1` object, unknown keys, missing required keys, `ingested_at: null`, wrong JSON value kind, or any integer field whose raw JSON token does not lexically match `^(0|[1-9][0-9]*)$` (so `-0`, `-1`, `1.0`, `1e3` deterministically emit `FIELD_SHAPE`).
  - `#6 DOMAIN_RANGE`: any integer field matching `^(0|[1-9][0-9]*)$` whose arbitrary-precision integer value exceeds its field range (`interval_us == 0` or `> 86400000000`; `source_seq`, `bytes_delta`, `packets_sent`, `packets_lost`, `latency_us > 9223372036854775807`), `packets_lost > packets_sent`, invalid `stream_id` / identifier / timestamp strings, or `observed_at - interval_us < 2000-01-01T00:00:00.000000Z`.
- **Required Verification:** Include explicit precedence pairs in `V03`/`V05`: `{"schema_version": "1"}` -> `SCHEMA_VERSION`; `{"schema_version": 2, "unknown": 1}` -> `SCHEMA_VERSION`; `{"bytes_delta": -0}` and `{"bytes_delta": -1}` -> `FIELD_SHAPE`; `{"bytes_delta": 9223372036854775808}` and `{"interval_us": 0}` -> `DOMAIN_RANGE`; UTF-8 BOM prefix and `"\uD800"` -> `INVALID_JSON`.

---

### `M1-F04` (`P1`) — Upper-Bound Manifest `window_end` (`2100-01-01T00:00:00.000000Z`), Planned-`INVALID` Snapshot Certification (`V08`), and Out-of-Window Attempt Disposition (`V13`)
- **Affected Files & Sections:** [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L12) (§2 L12, §4 L33–38); [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L12) (`V05` L12, `V08` L15, `V13` L20).
- **Evidence & Counterexamples:**
  1. **Upper-Bound `window_end` Paradox (`V05`):** §2 L12 permits event `observed_at` up to `2099-12-31T23:59:59.999999Z` inclusive (e.g., `interval_us = 999999` -> `interval_start = 2099-12-31T23:59:59.000000Z`). Any epoch-aligned half-open window `[window_start, window_end)` covering that `interval_start` (for `window_us = 1s`, `1m`, `1h`, or `1d`) must have **`window_end >= 2100-01-01T00:00:00.000000Z`** (up to `2100-01-02T00:00:00.000000Z` for non-day-dividing `window_us <= 86400000000`). If manifest timestamp validation applies the event upper bound (`<= 2099-12-31T23:59:59.999999Z`) to `manifest.window_end`, every manifest covering the upper timestamp boundary in `V05` fails with `run_error`! Also, §4 L34 should state `window_start < window_end` explicitly (since `0` is divisible by `window_us`).
  2. **Planned `INVALID` Attempts vs. `complete` Status (`V08`):** Under §4 L37's boolean criteria, a snapshot containing 3 planned `VALID` attempts and 1 planned `INVALID` attempt (recorded in `expected_attempts` with `expected_disposition = "INVALID"` and omitted from `expected_logical`, matching `input_sha256`) reconciles every planned attempt and logical record with zero conflicts -> **`status = "complete", certified = true`** (matching `V08`: *"valid intentional invalid | snapshot incomplete vs complete vs conflicted"* and `ADR-003` L55). However, the adjacent sentence (*"Deliberate negative/conflict case can pass test while dataset not certified"*) could mislead an implementer into forcing `certified = false` whenever any `INVALID` attempt is present.
  3. **Out-of-Window Valid Record Disposition (`V13`):** When an unconflicted event passes §2 record validation (`dataset_id` matches manifest, timestamps within `2000..=2099`) but its `interval_start` lies outside `[manifest.window_start, manifest.window_end)`, §4 L34–37 flags it as out-of-range (`status = "incomplete", certified = false, aggregates = null`). Explicitly confirming that its Phase 2 attempt disposition remains `VALID` / `DUPLICATE` / `CONFLICT` (never `INVALID` / `DOMAIN_RANGE`, so cross-window conflicts in `V06` even outside `window_end` still trigger `conflicted`!) prevents misclassification.
- **Impact:** `V05` upper-bound acceptance test blocked by manifest validation; potential Rust-vs-Python status mismatch on `V08` and `V13`.
- **Proposed Amendment:**
  1. In §4 L34, specify `2000-01-01T00:00:00.000000Z <= window_start < window_end <= 2100-01-02T00:00:00.000000Z` (both aligned to UNIX epoch by `window_us`).
  2. In §4 L37, add one clarifying sentence: *"Planned `INVALID` or `DUPLICATE` attempts that match `expected_attempts` (with `expected_logical` matching all valid observations in range) satisfy `complete` (`certified = true`); unplanned invalid, missing, extra, or out-of-window valid attempts yield `incomplete` (`certified = false`), and any valid-group conflict yields `conflicted` (`certified = false`) even if planned in `expected_attempts`."*
  3. Confirm in §4 L35 that `[window_start, window_end)` range checking occurs **after** Phase 2 global conflict/disposition grouping and does not change an attempt's `VALID`/`DUPLICATE`/`CONFLICT` disposition.
- **Required Verification:** `V05` test with `observed_at = 2099-12-31T23:59:59.999999Z` in `[2099-12-31T23:59:00.000000Z, 2100-01-01T00:00:00.000000Z)` (`status = "complete"`); `V08` sub-case with 1 planned `INVALID` attempt (`status = "complete", certified = true`) vs. 1 unplanned `INVALID` attempt (`status = "incomplete", certified = false`).

---

### `M1-F05` (`P2`) — Streaming `256 MiB` Byte Cap During Oversized-Line Draining, `65536 + CRLF` Framing Edge Case, and Unit-Level `i128` Overflow Injection
- **Affected Files & Sections:** [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md#L9) (§1 L9, §2 L12, §4 L37, §5 L40); [M0_THREAT_MODEL.md](file:///Users/bxl/workspace/network-pulse/docs/M0_THREAT_MODEL.md#L9) (L9); [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L11) (`V04` L11, `V16` L23).
- **Evidence & Counterexamples:**
  1. **Streaming `256 MiB` Cap While Draining Oversized Lines:** §2 L12 states *"consume oversized line to delimiter while hashing incrementally without storing full line, reject"*, and §1 L9 / `M0_THREAT_MODEL.md` L9 cap total input at `256 MiB` (`268,435,456` binary bytes) and `100,000` attempts. If an input stream contains a single `300 MiB` line with no `\n`, draining to `\n` without checking cumulative raw file bytes during the drain loop breaks the `256 MiB` resource guard.
  2. **`65,536` Content Bytes + `CRLF` (`65,538` Raw Bytes):** Under §2 L12 (*"remove terminal LF and one preceding CR from record bytes... Max record content 65536 bytes, inclusive"*), a line with `65,536` content bytes followed by `\r\n` has `65,536` content bytes (**valid**), whereas reading a fixed `65,537`-byte chunk before stripping `\r\n` off-by-one rejects it as `LINE_TOO_LARGE` or hashes the trailing `\r`.
  3. **`i128` Sum Overflow Unreachable From `<= 100,000` File Lines Alone (`V16`):** Because `100,000 * i64::MAX` ($\approx 9.22 \times 10^{23}$) is 14 orders of magnitude smaller than `i128::MAX` ($\approx 1.70 \times 10^{38}$), no `<= 100,000`-attempt JSONL file can overflow `i128` summation via CLI file ingestion alone.
- **Impact:** Minor risk of unbounded read on delimiter-less streams, `CRLF` boundary off-by-one bug, or untestable CLI-only `i128` overflow assertion in `V16`.
- **Proposed Amendment:**
  1. Define `256 MiB` explicitly as `268,435,456` raw input bytes (including delimiters), enforced incrementally on every byte read (including while draining oversized lines), immediately returning `status = "run_error"` if raw bytes exceed `268,435,456`, attempts exceed `100,000`, or enumerated windows exceed `100,000`.
  2. Explicitly include `65,536` content bytes + `\r\n` (accepted) and `65,537` content bytes + `\n` (`LINE_TOO_LARGE`) in `V04`, and specify in `V16` that `i128` checked-addition overflow is verified via a direct Rust unit test on the core checked-accumulator API (alongside CLI tests for generator `base + (seq+1)*interval_us` overflow and `100,001`-attempt / `100,001`-window / `> 256 MiB` budget `run_error`s).
- **Required Verification:** `V04` (`65536 + CRLF` pass, `65537 + LF` `LINE_TOO_LARGE`) and `V16` (Rust unit test seeding accumulator at `i128::MAX` + `1` -> `Err(Overflow)` without panic; CLI stream > `268,435,456` bytes without `\n` -> immediate `run_error`).

---

## 7. Implementation Readiness Recommendation

1. **Verdict:** **APPROVED WITH CHANGES** — no further full architecture or specification review round is needed once the owner consolidates peer `XIA-143` findings and applies the targeted inline amendments for `M1-F01` through `M1-F05` (~30–35 lines in [m1-telemetry-core.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-telemetry-core.md) and [m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md)).
2. **Recommended Sequence to Close `XIA-142` (M0 Exit) and Authorize M1 Implementation Planning (`XIA-143`):**
   - Apply consolidated `P0`/`P1`/`P2` spec patches (`M1-F01`–`M1-F05`), freezing exact `EvaluationOutput v1` JSON keys, `Manifest v1` curated-profile fields, `np-gen-v1` moduli + `Vector 3`, `#2`–`#6` precedence boundaries, and `window_end` upper limit.
   - Authorize local Git initialization and `.gitignore`, verify local Mac free disk/memory headroom against [M0_THREAT_MODEL.md](file:///Users/bxl/workspace/network-pulse/docs/M0_THREAT_MODEL.md#L14), and commit the frozen v0.3 baseline + historical review artifacts + refreshed SHA-256 fingerprints.
   - Launch the isolated clean-room Python oracle session strictly from the amended M1 specification and curated fixtures (zero visibility into Go/Rust code), freeze golden expected outputs, and then authorize M1 implementation planning.

---

## 8. Verification Limitations and Remaining Risks

### 8.1 Specification Sufficiency vs. Executed Evidence
- **No implementation or test execution has occurred:** This review validates internal specification consistency, deterministic grammar, and mathematical vector correctness only. Recomputed SHA-256 digests (`Vector 1`–`Vector 3`) prove contract math consistency, **not** pipeline behavior.
- **Pending M1 Execution Risks:**
  1. *Clean-room isolation discipline:* Any leakage of Rust implementation code or generated outputs into the Python oracle session would invalidate independent verification ([m1-verification-plan.md](file:///Users/bxl/workspace/network-pulse/docs/specs/m1-verification-plan.md#L4)).
  2. *Custom JSON lexical strictness in Rust and Python:* Both `serde_json` and Python `json.loads` accept `-0` (and Python `json.loads` accepts BOM on `bytes` and lone UTF-16 surrogates); both implementations must include explicit lexical token/byte guards verified by `V03`/`V05`.
  3. *Local host resource confirmation:* Actual available RAM/scratch disk under the owner's active Mac workload (`<= 4 GiB` RSS, `<= 2 GiB` scratch) remains unmeasured until M1 runs execute (`V16`).

### 8.2 Properly Deferred Downstream Risks (Out of M1 Scope)
All M2–M7 distributed-system and database decisions remain intentionally deferred to their scheduled gates in [NetworkPulse_Master_Plan_v0.3.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.3.md#L46-L51) & [L83–L88](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.3.md#L83-L88) and must **not** be pulled into M1:
- `ADR-005` & `ADR-006` (Before M2a/M2b): Kafka/`rdkafka` manual offset watermarks, backpressure `pause()/resume()`, quarantine topic/table mechanics, ClickHouse `ReplacingMergeTree` DDL + equal-key conflict ledger, and pinned ClickHouse storage validation.
- `ADR-007` (Before M3): PostgreSQL metadata DDL, least-privilege DB roles/timeouts, and API multi-clock freshness/completeness envelope.
- `ADR-008` (Before M4a/M4b): Isolated single-engine Docker VM benchmark tuning, durability matrix, and optional rollups / `10M` / live TimescaleDB sink.
- `ADR-009` & `ADR-010` (Before M5 / M7 stretch): Prometheus/Grafana baseline alert thresholds, optional VictoriaMetrics comparison, and read-only MCP tools + held-out agent evals.
