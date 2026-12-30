# NetworkPulse — M0 Round 2 Independent Design Re-review

**Reviewer:** Antigravity  
**Verdict:** **APPROVED WITH CHANGES**  
**Review baseline:** Master Plan v0.2 + M0 ADRs v0.2 (delta vs. Master Plan v0.1)  
**Tracking issue:** XIA-142  
**Review status:** Independent Round 2 re-review complete. M0 remains subject to human approval.

---

## 1. Review Metadata and Document Fingerprints

| Attribute | Value |
|---|---|
| **Reviewing Agent** | Antigravity (Independent M0 Round 2 Re-review) |
| **Model Identifier** | Gemini Carbon (High) |
| **Review Date** | 2026-12-29 |
| **Linear Tracking Issue** | `XIA-142` (*M0 — Round 2: targeted architecture & contract re-review (read-only)*; retrieved via Linear MCP summary/description only; shared comments and peer review files were not inspected) |
| **Repository Root** | [/Users/bxl/workspace/network-pulse](file:///Users/bxl/workspace/network-pulse) |
| **Git Revision / `AGENTS.md`** | Not initialized yet (explicitly deferred pending owner authorization per [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L81)) |
| **Prior Baseline Consulted** | Own Round 1 report ([M0_Antigravity_Review.md](file:///Users/bxl/workspace/network-pulse/docs/reviews/M0_Antigravity_Review.md)) and v0.1 Master Plan only |
| **Verification Scope & Limitation** | Strictly read-only delta design verification of candidate v0.2 documents, worked arithmetic examples, and official engine documentation ([ClickHouse](https://clickhouse.com/docs), [PostgreSQL](https://www.postgresql.org/docs/), [Apache Kafka](https://kafka.apache.org/documentation/), [librdkafka](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md)). **Design-level resolution (`RESOLVED IN DESIGN`) means the specification is coherent and falsifiable—not that runtime code, SQL queries, or fault tests have been executed.** |

### Verified Document Fingerprints

| Document | Path | Lines / Bytes | Expected SHA-256 (`XIA-142`) | Actual Local SHA-256 | Match |
|---|---|---|---|---|---|
| **Master Plan v0.1** (historical baseline) | [NetworkPulse_Master_Plan.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan.md) | 128 lines / 19,324 B | `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd` | `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd` | **EXACT MATCH** |
| **Master Plan v0.2** (candidate baseline) | [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md) | 89 lines / 17,406 B | `0dbe0b7cef629bca8ce5eeaadddf6e937dc60ee59aaf885d37b27df2137e75d6` | `0dbe0b7cef629bca8ce5eeaadddf6e937dc60ee59aaf885d37b27df2137e75d6` | **EXACT MATCH** |
| **M0 ADRs v0.2** (`ADR-001`–`ADR-004`) | [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md) | 71 lines / 15,950 B | `c28b5f4b3251a5e7255516945e657e62654a6edd4ead221f68ba778b9683049f` | `c28b5f4b3251a5e7255516945e657e62654a6edd4ead221f68ba778b9683049f` | **EXACT MATCH** |

---

## 2. Executive Summary

The v0.2 revision ([NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md) + [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md)) is a **major step up in architectural rigor, internal consistency, and scope discipline**:

1. **Fundamental Round 1 contradictions are eliminated:** By scoping core v1 strictly to immutable source observations carrying interval delta counts (`bytes_delta`, `packets_sent`, `packets_lost`) and a nullable single probe latency sample (`latency_us`), with UTC half-open `[start, end)` end-attribution and stateless normalization (`ADR-001`, `ADR-002`), the v0.1 tension between stateful counter differentiation, out-of-order permutation invariance, and cross-window conservation is **completely resolved at the design level**. Deferring cumulative counter resets/wraparound, availability inference, histograms/sketches, and late revisions to separately versioned extensions is the right engineering call.
2. **All worked arithmetic examples in `ADR-002` verify cleanly:** Every numerical example in [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L47-L48)—sums (`330` bytes, `100` sent, `10` lost), weighted loss (`1/10` and `1/100` vs. unweighted `5%`), exact nearest-rank `ceil(p*n)` (`[10,20,30,40] -> 40`, `[1..20] -> p95=19, p99=20`), half-open boundary exclusion at `12:01:00`, `null` zero denominators, and widened two-row `i64::MAX` summation (`18446744073709551614`)—is mathematically exact.
3. **Progressive architecture and schedule (`C07` / `ADR-004`) are well-calibrated:** Splitting M2 into **M2a** (single-topic `telemetry.raw.v1` direct ClickHouse consumer/writer with basic logs/metrics) followed by **M2b** (stateless processor + `telemetry.processed.v1` + independent sink), splitting **M4a** (raw 1M comparisons, one DB active at a time) from **M4b** (rollups, retention, optional 10M / live Timescale sink), starting with Prometheus before optional VictoriaMetrics, and adopting a flexible ~6-week learning horizon directly address cognitive-load and 24 GiB macOS host constraints without sacrificing educational depth.
4. **Master Plan v0.2 and `ADR-001`–`ADR-004` agree across boundaries:** Remaining distributed-delivery, ClickHouse DDL, API freshness, benchmark fairness, operational, and AI-eval decisions (`C04–C06`, `C08–C12`) are explicitly gated by `ADR-005` through `ADR-010` before their respective milestones rather than hand-waved as solved.

### Remaining Precision Gaps Found in Delta Audit
Applying the two-implementer reproducibility test in [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L67) surfaced **zero remaining architectural blockers**, **two bounded specification ambiguities (`R2-F01`, `R2-F02`, MEDIUM)** that could cause two independent implementers (Go generator/manifest vs. Rust core vs. clean-room oracle) to diverge on hash bytes or conflict-case outputs if not pinned before M1 coding, and **one cross-engine implementation guardrail (`R2-F03`, LOW)** regarding ClickHouse `quantileExact` / `sum(Int64)` and JSON `> 2^53` serialization.

### What Should NOT Be Changed
Do **not** reopen or alter:
- The progressive `M1 -> M2a -> M2b -> M3 -> M4a/M4b -> M5` milestone structure or flexible 6-week learning horizon (`ADR-004`).
- The decision to keep v1 observations immutable, use source-assigned deterministic SHA-256 `event_id` independent of payload/timestamp, and treat same-ID payload differences as certification-failing conflicts rather than last-write-wins revisions (`ADR-001`).
- The minimal v1 metric set (interval deltas + nullable single `latency_us` probe sample + exact nearest-rank `ceil(p*n)`) or the deferral of counters, availability, histograms, and sketches (`ADR-002`).
- The dual-clock fixture model, manifest + transport ledger separation, and bidirectional ID-and-content reconciliation architecture (`ADR-003`).
- The deferral of `ADR-005`–`ADR-010` to their respective milestone gates.

---

## 3. Review Verdict

### Verdict: **APPROVED WITH CHANGES**

### Rationale
`CHANGES REQUIRED` is no longer warranted: every fundamental correctness contradiction and architectural overreach identified in Round 1 has been cleanly resolved in design, and **no Round 3 architectural re-review is needed**.

Approval is conditional (`APPROVED WITH CHANGES` rather than unconditional `APPROVED`) solely because two narrow contract details in `ADR-001` and `ADR-002` remain slightly under-pinned for independent clean-room implementations:
1. **`R2-F01` (Canonical `payload_hash` prefix/test-vector, strict lexical grammar for identifiers & RFC 3339 timestamps, and explicit `i64::MAX` cap on `latency_us`):** Two clean-room implementers can currently disagree on whether `payload_hash` carries a version prefix tag like `"np-id-v1|"` or starts directly with `"1|"`, whether uppercase ASCII in identifiers or RFC 3339 lowercase `t`/`z` and `:60` leap seconds are valid, and whether `latency_us` shares the `<= i64::MAX` cap.
2. **`R2-F02` (Deterministic aggregate return rule on conflicted datasets/windows & ClickHouse equal-key conflict survival):** Because `ADR-001` forbids arbitrary winners while `ADR-002` merges `absent/conflicted/invalid` into `coverage = incomplete`, two implementers can disagree on whether a conflicted window returns `null`/error for numerical metrics or returns sums excluding *all* copies of conflicted `event_id`s under a distinct `conflicted` status.

Both items require ~15 lines of specification text—either applied as a minor polish to `M0_ADRs_v0.2.md` during owner sign-off **or** locked verbatim in the mandatory M1 specification (`docs/specs/m1-telemetry-core.md`) before M1 implementation begins.

---

## 4. Finding Resolution Matrix

### 4.1 Consolidated Dispositions (`C01`–`C03`, `C07`, and Scheduled Gates `C04`–`C06`, `C08`–`C12`)

| Finding | Resolution Status | Evidence | Remaining Risk | Required Action |
|---|---|---|---|---|
| **C01:** Event identity, immutability, duplicate & conflict semantics (`ADR-001`) | **PARTIALLY RESOLVED** *(architecturally sound; minor lexical/hash-vector & conflict-output tightening needed)* | [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L6-L30), [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L40-L44): deterministic `event_id = sha256("np-id-v1|dataset_id|node_id|stream_id|source_seq")`, immutable v1, `ingested_at` excluded from equality, same-ID/different-content fails certification, M2 conflict detection required before `FINAL` hides duplicates | (1) `payload_hash` ([L26](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L26)) lacks a literal test vector clarifying no `"np-..."` prefix tag precedes `schema_version`; identifier case rule (`A-Z` vs `a-z`), RFC 3339 `:60` leap-second/lowercase `t`/`z` rejection, and `latency_us <= i64::MAX` need explicit pinning (`R2-F01`). (2) Equal-key ClickHouse background merges can erase conflict evidence before audit unless `ADR-006` puts `payload_hash` in `ORDER BY` or keeps a raw/conflict ledger (`R2-F02`). (3) Design-only; unverified in code | Freeze exact regexes, timestamp grammar, `latency_us` cap, and 1 literal `event_id` + `payload_hash` test vector in M0/M1 spec (`R2-F01`); enforce equal-key conflict survival in M2 `ADR-006` (`R2-F02`) |
| **C02:** Telemetry metric semantics, numeric bounds, percentiles & window attribution (`ADR-002`) | **PARTIALLY RESOLVED** *(math & worked examples verified exact; conflict-aggregate output & SQL/JSON guardrails needed)* | [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L32-L50), [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L41-L44): interval deltas + nullable `latency_us` probe sample, `[start, end)` end-attribution without interval splitting, exact nearest-rank `ceil(p*n)`, weighted `sum(lost)/sum(sent)`, `null` zero denominators, checked `i128`/widened sums, worked examples (`18446744073709551614`, `[1..20] -> 19, 20`) | (1) Aggregate return behavior when a dataset/window has a conflict (`withhold/null` vs. `exclude all records of conflicted IDs`) and separation of `conflicted` from `incomplete` coverage status are not pinned (`R2-F02`). (2) Engine traps: ClickHouse `quantileExact(0.95)` gives `20` (not `19`) on `[1..20]`; `f32` `0.99` gives `100` (not `99`) on `[1..100]`; ClickHouse `sum(Int64)` wraps to `-2`; JSON `float64`/`int64` corrupts `18446744073709551614` (`R2-F03`) | Define deterministic conflicted-window output rule & `conflicted` status in M1 spec (`R2-F02`); mandate integer rank `(p_num*n + 99)/100`, ClickHouse `sum(toInt128(...))`, and exact `i128` decimal/JSON encoding in M1–M4 specs (`R2-F03`) |
| **C03:** Synthetic time, fixture manifests, independent test oracles & reconciliation (`ADR-003`) | **RESOLVED IN DESIGN** | [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L52-L57), [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L43-L44): fixed-base vs. now-relative modes; separated `observed_at`, broker-append transport time, and `ingested_at`; manifest per-ID expected hash/bucket/validity + transport ledger; bidirectional ID+content reconciliation; clean-room reference oracle + mutation tests defeating count-only checks | Design-level resolution only; clean-room isolation discipline must be enforced during M1 execution so AI agents do not share production Rust code when generating oracle outputs; JSON schema of manifest needs freezing in M1 spec | Freeze manifest & reconciliation report schema in M1 spec; execute mutation tests (`V-01`, `V-02`) in M1 CI |
| **C07:** Progressive architecture sequencing & 6-week learning roadmap (`ADR-004`) | **RESOLVED IN DESIGN** | [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L59-L64), [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L10-L31): flexible ~6-week (`25–33` day) horizon; `M1 -> M2a (direct sink) -> M2b (two-topic) -> M3 -> M4a (1M raw) -> M4b (optional rollups/10M/Timescale sink) -> M5`; basic instrumentation in M2; Prometheus first; one active DB per benchmark; mandatory hands-on owner Rust exercise per milestone | Actual available weekly hours and local Docker VM CPU/RAM/disk ceiling on the 24 GiB Mac remain unmeasured until pre-M2a/M4a environment check | Record owner weekly hour budget in M0/M1 plan and inspect Docker VM resource allocation prior to M2a (`ADR-004` L61) |
| **C04–C06, C08–C12:** Downstream M2–M7 gates (`ADR-005`–`ADR-010`) | **RESOLVED IN DESIGN** *(properly gated at target milestones)* | [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L46-L51) & [L83–L86](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L83-L86): explicit M2 delivery/backpressure/offset/retention rules (`ADR-005`), M2 ClickHouse canonical/conflict DDL (`ADR-006`), M3 historical event dimensions vs. current Postgres metadata + freshness (`ADR-007`), M4 isolated fair benchmarks (`ADR-008`), M5 operations (`ADR-009`), M7 typed read-only MCP & held-out evals (`ADR-010`) | Deferred by design; risks remain active until each milestone ADR and spec are approved and tested | Enforce milestone entry gates (`ADR-005/006` before M2a, `ADR-007` before M3, `ADR-008` before M4a, `ADR-009` before M5, `ADR-010` before M7) |

### 4.2 Traceability to Antigravity Round 1 Findings (`NP-F01`–`NP-F13`)

| Round 1 ID (Severity) | Round 2 Status | Evidence in v0.2 / ADRs | Notes / Next Gate |
|---|---|---|---|
| `NP-F01` (**BLOCKING** — Stateful vs. stateless counter-delta & conservation) | **RESOLVED IN DESIGN** | `ADR-002` [L34](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L34), Master Plan v0.2 [L41](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L41), [L44](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L44) | Core v1 uses stateless interval deltas + end-attribution; cumulative counters deferred to extension ADR |
| `NP-F02` (**BLOCKING** — Event ID, key immutability & storage dedup) | **PARTIALLY RESOLVED** | `ADR-001` [L8–L29](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L8-L29), Master Plan v0.2 [L49](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L49) | Source ID + immutable v1 + conflict policy defined; pin `R2-F01`/`R2-F02` in M1 spec and ClickHouse DDL in pre-M2 `ADR-006` |
| `NP-F03` (**BLOCKING** — Availability, percentiles & `i64` precision) | **PARTIALLY RESOLVED** | `ADR-002` [L36–L48](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L36-L48) | Availability/histograms deferred; exact nearest-rank & `i128` sums specified; apply `R2-F02`/`R2-F03` in M1–M4 specs |
| `NP-F04` (**HIGH** — `rdkafka` auto-offset-store, watermarks, bounded DLQ) | **RESOLVED IN DESIGN** *(gated pre-M2)* | Master Plan v0.2 [L47](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L47), [L51](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L51), [L84](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L84) | Manual offset policy, one in-flight batch/partition first, bounded quarantine; concrete `rdkafka` settings gated by `ADR-005` pre-M2a |
| `NP-F05` (**HIGH** — Backpressure `pause/resume` & rebalance lifecycle) | **RESOLVED IN DESIGN** *(gated pre-M2)* | Master Plan v0.2 [L47](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L47), [L61](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L61) | Controlled backpressure preserving consumer lifecycle, shutdown & rebalance tests scheduled in `ADR-005` (M2a/M2b) |
| `NP-F06` (**HIGH** — `region`/`network_domain` ownership vs. Postgres metadata) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L26](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L26), `ADR-001` [L14](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L14) | Event `region`/`network_domain` frozen as historical observation facts; Postgres owns current registry (`ADR-007` pre-M3) |
| `NP-F07` (**HIGH** — 24 GiB Mac VM isolation, page cache & durability fairness) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L63–L64](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L63-L64), [L76](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L76), `ADR-004` [L61](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L61) | Single active DB engine, actual Docker VM budget check, 1M baseline (`100M` dropped from plan), host/VM cache limits documented (`ADR-008`) |
| `NP-F08` (**HIGH** — Multi-clock freshness vs. synthetic event time & retention gaps) | **RESOLVED IN DESIGN** | `ADR-003` [L54](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L54), Master Plan v0.2 [L47](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L47), [L62](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L62) | Three clocks separated; broker-append retention policy noted; visible retention gap & stalled-partition vs. idle-source gate in M2/M3 |
| `NP-F09` (**MEDIUM** — 4-week scope density & late instrumentation) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L10](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L10), [L28](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L28), [L54–L65](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L54-L65) | Flexible 6-week horizon, M2a/M2b & M4a/M4b split, basic logs/metrics pulled into M2a, optional live Timescale sink |
| `NP-F10` (**MEDIUM** — Drop mandatory Kafka-to-VictoriaMetrics KPI exporter) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L28](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L28), `ADR-004` [L61](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L61) | Prometheus initial backend; VictoriaMetrics optional monitoring backend only; no mandatory Kafka KPI exporter; no raw telemetry in monitoring |
| `NP-F11` (**MEDIUM** — Independent test oracle & MCP prompt-injection guardrails) | **RESOLVED IN DESIGN** | `ADR-001` [L8](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L8), `ADR-003` [L55–L57](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L55-L57), Master Plan v0.2 [L67](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L67), [L79](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L79) | Restricted ASCII identifiers, independent clean-room oracle + mutation tests, zero arbitrary SQL, held-out adversarial M7 evals (`ADR-010`) |
| `NP-F12` (**LOW** — Localhost port binds, read-only DB quotas, Git/`AGENTS.md` gate) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L58](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L58), [L79–L81](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L79-L81) | Private local binds, least-privilege query roles/timeouts, and owner-authorized Git/`AGENTS.md` setup explicitly scheduled |
| `NP-F13` (**LOW** — TimescaleDB edition & feature licensing check) | **RESOLVED IN DESIGN** | Master Plan v0.2 [L35](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L35), [L63–L64](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L63-L64) | Pinned versions, feature availability, and licensing checks explicitly gated before M4 (`ADR-008`) |

---

## 5. New Severity-Ranked Findings

### `R2-F01` — Canonical Payload Hash Format, RFC 3339 Lexical/Leap-Second Edge Cases, Identifier Case Rule, and `latency_us` Upper Bound Lack Exact Wire Test Vectors
- **Severity:** **MEDIUM** (must pin in `ADR-001` or M1 Specification before M1 coding)
- **Affected Document / Section:** [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L8-L26) (`ADR-001`, lines 8–26)
- **Affected Milestone:** M0 / M1 Specification Gate
- **Description:** `ADR-001` establishes strong conceptual identity and business-equality rules, but four micro-level lexical ambiguities prevent two strictly independent clean-room implementers (e.g., Go manifest generator vs. Rust `pulse-core` validator vs. Python reference oracle) from being guaranteed to compute identical validation verdicts and SHA-256 `payload_hash` digests:
  1. **Domain-separation prefix ambiguity in `payload_hash` ([L26](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L26)):** [L8](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L8) defines `event_id` over `"np-id-v1|dataset_id|node_id|stream_id|source_seq"`, whereas [L26](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L26) defines *"Versioned canonical payload hash: SHA-256 of UTF-8 ASCII string with fields joined by `|` in ordered list `schema_version, dataset_id, ...`"*. Without a literal pre-image string + 64-hex digest example, Implementer A starts the pre-image with `"1|<dataset_id>|..."` while Implementer B prepends `"np-payload-v1|1|<dataset_id>|..."`.
  2. **Identifier case sensitivity ([L8](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L8), [L14](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L14)):** *"1–64 ASCII alphanumeric, underscore or hyphen"* does not state whether uppercase `A–Z` is allowed (case-sensitive `^[A-Za-z0-9_-]{1,64}$`, never case-folded) or rejected (`^[a-z0-9_-]{1,64}$`).
  3. **RFC 3339 lexical & leap-second divergence ([L18](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L18), [L24](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L24)):** RFC 3339 §5.6–5.7 permits lowercase `"2026-01-15t12:00:10.000000z"` and leap seconds `"2026-12-31T23:59:60.000000Z"`. Standard Go `time.Parse(time.RFC3339Nano, ...)` **rejects** `:60`, whereas Rust `chrono::DateTime::parse_from_rfc3339` **accepts** `:60` and lowercase `t`/`z`, formatting back with uppercase `T`/`Z`—causing Go-vs-Rust validation mismatches and raw-string vs. re-formatted timestamp hash mismatches! In addition, exact inclusive microsecond range bounds (`2000-01-01T00:00:00.000000Z` through `2099-12-31T23:59:59.999999Z`) should be stated explicitly for both `observed_at` and `interval_start = observed_at - interval_us`.
  4. **`latency_us` upper bound ([L21](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L21)):** [L20](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L20) specifies *"Nonnegative signed-64-bit-safe integer"* (`0..=9223372036854775807`) for `bytes_delta, packets_sent, packets_lost`, while [L21](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L21) omits `signed-64-bit-safe` on `latency_us` (`u64` values in `(i64::MAX, u64::MAX]` would pass a `u64` parser and violate `ADR-002` [L45](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L45) signed 64-bit input arithmetic).
- **Potential Impact:** Clean-room oracle and Rust/Go implementations produce 100% mismatched `payload_hash` manifests or disagree on boundary negative tests in M1.
- **Recommended Remediation:** Pin the following four rules in `ADR-001` (or mandatory M1 spec section 1):
  1. `payload_hash` pre-image uses explicit prefix `"np-payload-v1|"` (symmetric with `"np-id-v1|"`) **or** explicitly starts with `"1|"`—and publish **two concrete ASCII pre-image + 64-hex SHA-256 test vectors** (one with `latency_us` integer, one with `latency_us = null`).
  2. Identifier strings match `^[A-Za-z0-9_-]{1,64}$` (case-sensitive exact byte comparison, zero case-folding)—or `^[a-z0-9_-]{1,64}$` if lowercase-only is preferred.
  3. Timestamps match strict canonical uppercase grammar `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$` with valid Gregorian date and non-leap second `SS` in `00..=59`, satisfying `2000-01-01T00:00:00.000000Z <= (observed_at - interval_us) < observed_at <= 2099-12-31T23:59:59.999999Z`.
  4. Non-null `latency_us` is constrained to `0..=9223372036854775807` (`i64::MAX`).

---

### `R2-F02` — Conflicted-Dataset Aggregate Output Contract and ClickHouse Equal-Key Merge Preservation Need Explicit Deterministic Rule
- **Severity:** **MEDIUM** (output rule required in M1 Spec; physical DDL rule required in pre-M2 `ADR-006`)
- **Affected Document / Section:** [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L26-L29) (`ADR-001` L26–29), [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L42-L48) (`ADR-002` L42, L48), [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L49) (§5 L49)
- **Affected Milestone:** M1 Specification & M2 `ADR-006`
- **Description:**
  1. **M1/Oracle Aggregate Output Ambiguity on Conflict:** `ADR-001` [L26](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L26) mandates *"No arbitrary winner"* and *"Do not certify a conflicted dataset"*, while `ADR-002` [L42](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L42) folds `absent/conflicted/invalid` into `coverage = incomplete` and [L48](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L48) permits returning observed aggregates under `incomplete` status when expected IDs are missing.
     - *Counterexample:* Suppose window `[12:00, 12:01)` receives `A` (`bytes=100`), `B` (`bytes=200`), and conflicting `B'` (`same event_id as B`, `bytes=500`). Summing `A+B+B' = 800` double-counts logical ID `B`; picking `B` (`300`) or `B'` (`600`) violates permutation invariance (`[B, B']` vs. `[B', B]`) and *"No arbitrary winner"*. Two valid permutation-invariant choices exist—**(Option 1)** return `status = conflicted` and **withhold/fail canonical aggregate numbers (`aggregates = null` / `Err(Conflict)`)** for the conflicted dataset/window, or **(Option 2)** return `status = conflicted` while **excluding all records of every conflicted `event_id` (`{B, B'}` excluded -> `bytes = 100`)**—but `ADR-001`/`ADR-002` does not specify which one the M1 aggregator and clean-room oracle must emit!
  2. **M2 ClickHouse Equal-Key Merge Hazard (Design Guardrail for `ADR-006`):** Master Plan v0.2 §5 [L49](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L49) rightly warns that *"equal-key conflicting payloads cannot be silently merged away"*. Specifically, if M2's ClickHouse `ReplacingMergeTree` table orders by `(dataset_id, node_id, observed_at, event_id)` *without* `payload_hash` (and without an immutable raw append table), an asynchronous background merge running milliseconds after insert will silently drop `B` and retain `B'`, erasing conflict evidence from disk before reconciliation runs! Including `payload_hash` as the final column of `ORDER BY (dataset_id, node_id, observed_at, event_id, payload_hash)` collapses 100% of equivalent duplicates (`same event_id, same payload_hash`) during merges/`FINAL` while guaranteeing **both** `B` and `B'` survive background merges forever so `GROUP BY dataset_id, event_id HAVING uniqExact(payload_hash) > 1` deterministically catches both equal-timestamp and changed-timestamp conflicts!
- **Potential Impact:** Disagreement between M1 Rust aggregator and independent reference oracle on conflict test fixtures; race-condition loss of conflict evidence during ClickHouse background merges if `ADR-006` omits `payload_hash` from `ORDER BY` (or omits an append-only audit table).
- **Recommended Remediation:**
  1. In M1 spec (and optional 2-line `ADR-002` clarification): separate `conflicted` from `incomplete` in the coverage/certification status enum (`complete | incomplete | conflicted | unknown`), and mandate **Option 1** (withhold/fail certified aggregate emission for any conflicted dataset run, reporting the deterministic set of conflicted `event_id`s and observed `payload_hash`es).
  2. Record `ORDER BY (..., event_id, payload_hash)` (or immutable raw staging table) as a candidate check in `ADR-006` prior to M2a.

---

### `R2-F03` — Cross-Engine Traps on `ADR-002` Exact Nearest-Rank (`quantileExact` Off-by-One & `f32` `0.99`) and Widened `i128` Sums (`sum(Int64)` Wraparound & JSON `> 2^53`)
- **Severity:** **LOW** (implementation/spec guardrails for M1–M4; `ADR-002` math itself is sound)
- **Affected Document / Section:** [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L41-L48) (`ADR-002` L41, L45, L48)
- **Affected Milestone:** M1, M2a, M3, M4a Specifications
- **Description:** `ADR-002` correctly specifies exact nearest-rank `1-based ceil(p*n)` (`p = 95/100, 99/100`) and checked wider sums (`18446744073709551614`), and wisely warns: *"Never assume equal rank behavior of engine-specific quantile functions; test against exact reference"* ([L45](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md#L45)). Four concrete engine/runtime behaviors verified against documentation and IEEE-754 arithmetic will break naive implementations if not noted in milestone specs:
  1. **ClickHouse `quantileExact(0.95)` disagrees with `ADR-002` on `[1..20]`:** ClickHouse `quantileExact(level)` selects 0-based index `floor(level * n)` (`floor(0.95 * 20) = 19` -> **20th element = `20`**), whereas `ADR-002` L48's 1-based `ceil(95 * 20 / 100)` requires the **19th element = `19`**! (In ClickHouse, exact nearest-rank matching `ADR-002` requires 1-based sorted array indexing `arraySort(groupArray(latency_us))[intDiv(95 * count(latency_us) + 99, 100)]` or window `row_number()`).
  2. **IEEE-754 `float32` `0.99` fails at `n = 100`:** `0.99_f32` equals `0.9900000095367432 > 99/100`, causing `ceil(0.99_f32 * 100) = 100` instead of `99` on `[1..100]`. Computing 1-based rank strictly via integer arithmetic `(p_num * n + 99) / 100` (`p_num` in `{95, 99}`) in Rust, Go, Python, and SQL avoids all floating-point representation bugs.
  3. **ClickHouse `sum(Int64)` wraps `i64::MAX + i64::MAX` silently to `-2`:** Unlike PostgreSQL (`SUM(bigint) -> numeric`), ClickHouse `sum(Int64)` returns `Int64` with silent two's-complement wraparound unless explicitly widened in SQL via `sum(toInt128(col))`.
  4. **JSON `> 2^53` / `> i64::MAX` corruption on `ADR-002`'s `18446744073709551614` vector:** Standard Go `int64` cannot decode `18446744073709551614` (`2^64 - 2 > i64::MAX`), three `i64::MAX` rows (`27670116110564327421`) exceed `u64::MAX`, and any `float64`-backed JSON tool (`jq`, JS, default `serde_json::Value` without `arbitrary_precision`) silently rounds `18446744073709551614` to `18446744073709551616`.
- **Potential Impact:** Avoidable M1–M4 test failures on edge-rank and overflow golden vectors.
- **Recommended Remediation:** Include `[1..100] -> p95=95, p99=99` alongside `[1..20] -> p95=19, p99=20` in M1 fixtures; mandate integer rank formula `(p_num * n + 99) / 100`; use `sum(toInt128(...))` in M2/M4 ClickHouse canonical queries; and represent widened `i128` sums in JSON golden fixtures / M3 OpenAPI responses as canonical base-10 integer strings (or require `i128` / `math/big.Int` decimal parsers without float coercion).

---

## 6. Remaining M0 Blockers

**None require a Round 3 M0 design review.**

There are **zero remaining architectural blockers**. The two `MEDIUM` contract precision items (`R2-F01` and `R2-F02`) do not alter any architectural decision in [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md) or [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md); they simply finish pinning the wire-level hash test vector, lexical bounds, and conflicted-aggregate output rule before M1 code is written. They can either be folded into `M0_ADRs_v0.2.md` during owner M0 sign-off or treated as mandatory acceptance clauses of the M1 specification gate ([NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L58), [L86](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L86)).

---

## 7. Decisions That Can Safely Remain Deferred

All downstream technical decisions scheduled in [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md#L83-L86) are **properly scoped and safely deferred** to their respective milestone gates:

1. **Before M2a / M2b (`ADR-005` — Delivery, Backpressure & Recovery; `ADR-006` — Canonical ClickHouse Storage & Conflict Ledger):**
   - Exact `rdkafka` client settings (`enable.auto.commit = false`, `enable.auto.offset.store = false`), per-partition contiguous offset tracking, `pause()/resume()` queue thresholds, rebalance revocation handling, broker `LogAppendTime` retention configuration, and bounded quarantine schema (`telemetry.invalid.v1` vs. quarantine table).
   - Pinned ClickHouse container version, concrete `ReplacingMergeTree` `ORDER BY` / `PARTITION BY` DDL (incorporating equal-key conflict preservation per `R2-F02`), `non_replicated_deduplication_window`, and exact canonical SQL queries (`sum(toInt128(...))` and exact nearest-rank SQL per `R2-F03`).
   - Inspection of actual local Docker VM CPU/RAM/disk allocation on the 24 GiB Mac.
2. **Before M3 (`ADR-007` — API, Metadata & Freshness Envelope):**
   - PostgreSQL device registry DDL, read-only database user roles/timeouts, OpenAPI pagination/time-range limits, `i128` JSON wire formatting, and multi-clock freshness/completeness/conflict metadata fields distinguishing stalled partitions from idle sources.
3. **Before M4a / M4b (`ADR-008` — Isolated Storage Benchmarks & Optional Rollups):**
   - Per-engine memory/index/partition tuning parameters, declared durability classes (`synchronous_commit` settings vs. ClickHouse OS-cache durability), bulk binary load parity (`COPY BINARY` vs. `RowBinary`), TimescaleDB container edition/licensing verification, and empirical go/no-go gate for M4b (`10M` scale, continuous aggregates/`drop_chunks`, optional live Timescale sink, or optional approximate percentile accuracy vs. latency comparison).
4. **Before M5 (`ADR-009` — Operational Observability & Fault Suite):**
   - Baseline-derived alert thresholds, Grafana dashboard panels, soak/fault scripts, and whether optional VictoriaMetrics comparative scraping is worth adding alongside Prometheus.
5. **Before M6 / M7 Stretch (`ADR-010` — Read-Only MCP Tools & Held-Out Evals) & Future Extensions:**
   - Typed read-only MCP tool contracts, anomaly definition (only if formally specified), held-out adversarial/stale-data evaluation fixtures, and any separate v2 telemetry extension ADRs (cumulative counters + `boot_id`, availability expected-slot model, or mergeable histograms).

---

## 8. M1 Specification Prerequisites

Before writing any Go generator, Rust `pulse-core`, or clean-room oracle code, `docs/specs/m1-telemetry-core.md` must freeze the following testable contracts:

1. **Exact Wire & Lexical Rules (`R2-F01`):**
   - Exact identifier regex (`^[A-Za-z0-9_-]{1,64}$` case-sensitive without folding, or `^[a-z0-9_-]{1,64}$`).
   - Strict timestamp regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z$` rejecting lowercase `t`/`z`, non-`Z` offsets, and `:60` leap seconds, with exact inclusive microsecond bounds `2000-01-01T00:00:00.000000Z <= (observed_at - interval_us) < observed_at <= 2099-12-31T23:59:59.999999Z`.
   - Explicit integer domains: `schema_version == 1`, `source_seq in 0..=9223372036854775807`, `interval_us in 1..=86400000000`, `bytes_delta, packets_sent, packets_lost in 0..=9223372036854775807` with `packets_lost <= packets_sent`, and `latency_us` either `null` or `0..=9223372036854775807`.
   - Strict JSON parser rules: 64 KiB max line bytes (excluding `\n` / `\r\n`—specify LF `\n` vs. CRLF handling explicitly!), reject duplicate JSON object keys, unknown fields, trailing garbage, and fractional/exponential integer tokens (`1e3`, `10.0`).
2. **Concrete Cryptographic Test Vectors (`R2-F01`):**
   - At least two complete sample records showing exact UTF-8 pre-image strings and resulting 64-char lowercase SHA-256 hex digests for **both** `event_id` and `payload_hash` (one with integer `latency_us`, one with `latency_us: null`).
3. **Deterministic Conflict & Coverage Output Contract (`R2-F02`):**
   - Explicit status taxonomy (`complete | incomplete | conflicted | unknown`) and exact aggregator return rule when a dataset contains same-ID conflicting records (recommended: fail certification with `status = conflicted`, report all conflicted `event_id`s and distinct `payload_hash` digests, and withhold certified numerical aggregates rather than picking any winner).
4. **Exact Arithmetic & Golden Serialization Format (`R2-F03`):**
   - Integer nearest-rank index formula: 1-based `rank = (p_num * n + 99) / 100` for `p_num in {95, 99}` over ascending non-null `latency_us` samples (tested on both `[1..20] -> (19, 20)` and `[1..100] -> (95, 99)`).
   - Checked `i128` summation (tested on `[i64::MAX, i64::MAX] -> 18446744073709551614` and `[i64::MAX, i64::MAX, i64::MAX] -> 27670116110564327421`) and lossless representation of widened sums and exact rational ratios (`numerator`/`denominator` + formatted decimal/float) in golden output JSON so no `float64`/`int64` truncation occurs.
5. **Manifest Schema, Negative Fixture Matrix & Clean-Room Oracle Protocol (`ADR-003`):**
   - Exact JSON schema for the generator manifest (`dataset_id`, `generator_version`, `seed`, `base_time`, planned logical IDs, expected `payload_hash`, expected window bucket, planned duplicate/conflict/invalid counts).
   - Authoring isolation rule: hand-worked micro-fixtures and the independent reference oracle must be produced strictly from `docs/specs/m1-telemetry-core.md` without importing or inspecting `engine/` Rust implementation code, verified via intentional mutation tests (e.g., flipping `< end` to `<= end`, replacing weighted loss with mean-of-ratios, and disabling content-hash check on equal counts).

---

## 9. Final M0 Exit Recommendation

1. **Approve M0 Conditionally (`APPROVED WITH CHANGES`) Without a Round 3 Re-review:** Adopt [NetworkPulse_Master_Plan_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan_v0.2.md) and [M0_ADRs_v0.2.md](file:///Users/bxl/workspace/network-pulse/docs/M0_ADRs_v0.2.md) as the authoritative M0 baseline once `R2-F01` (canonical `payload_hash` pre-image + test vectors, identifier case rule, non-leap uppercase RFC 3339 bounds, `latency_us <= i64::MAX`) and `R2-F02` (deterministic conflicted-dataset aggregate/status behavior) are incorporated—either via a brief final edit to `M0_ADRs_v0.2.md` at owner sign-off or as mandatory binding clauses in the M1 specification.
2. **Initialize Repository Baseline Upon Owner Authorization:** Initialize Git, `.gitignore`, and `AGENTS.md`, committing the historical v0.1 baseline, Round 1 & Round 2 independent reviews, and approved v0.2 Master Plan + ADRs.
3. **Draft and Approve `docs/specs/m1-telemetry-core.md` Before Coding:** Freeze all M1 prerequisites (§8 above) including concrete SHA-256 test vectors and hand-calculated golden fixtures, obtain owner sign-off on the M1 spec, and only then begin M1 implementation.
