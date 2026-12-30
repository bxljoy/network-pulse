# NetworkPulse — M0 Consolidated Design Review & Proposed Decisions

**Date:** 2026-12-29 | **Tracking:** XIA-142 | **Status:** Proposed for owner approval; M0 not approved.
**Verdict:** CHANGES REQUIRED — narrow contract amendments, not architectural redesign.

## 1. Review baseline and limitations
All three uploaded reports identify Master Plan v0.1 and SHA-256 `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd`. This is agreement among reported fingerprints, not an independently computed hash of the owner's Mac file. They report the same host class (8 cores, 24 GiB RAM, ~304 GiB available storage); Docker budget remains unverified. No runtime tests or benchmarks were performed. Reviewers report no reading of peers' findings (Claude saw a filename only). Model labels are self-reported. The original 52 findings are overlapping, not 52 distinct defects.

| Reviewer | Blocking | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| Claude Code (CC) | 2 | 8 | 9 | 2 | 21 |
| Codex (CX) | 2 | 7 | 7 | 2 | 18 |
| Antigravity (AG) | 3 | 5 | 3 | 2 | 13 |

All three accept the general architecture and reject beginning M1 against an ambiguous contract. Keep Go/Rust, Kafka, ClickHouse, PostgreSQL, fair TimescaleDB comparison, at-least-once, independent verification, optional AI agent.

## 2. Consolidated decisions (proposed, not approved)
Crosswalk uses each reviewer's original IDs. Severity is tied to the milestone where the decision is needed, not reviewer vote count.

| ID | Severity / gate | Source finding IDs | Proposed disposition |
|---|---|---|---|
| C01 | BLOCKING M0 | CC F-01; CX B-01; AG NP-F02 | Accept stable source identity, immutable business payload and immutable node/time/key; distinguish equivalent duplicate from conflicting same-ID payload. Defer revisions in immutable core. |
| C02 | BLOCKING M0 | CC F-02; CX B-02; AG NP-F01/03 | Accept precise interval-count and individual latency-sample mathematics, checked integer arithmetic, UTC half-open windows, missing/partial/empty policy. Defer cumulative counters, availability and histogram rollups to separate extensions rather than require all in M1. |
| C03 | BLOCKING M0 contract; tests M1/M2 | CC F-05/07/20; CX H-04/M-06; AG NP-F08/11 | Accept explicit time modes, independent golden oracle, identity-level manifest, canonical hash/version and reconciliation. Pin semantics now; implement progressively. |
| C04 | HIGH before M2 | CC F-06; CX H-01; AG NP-F02 | Accept immediate query correctness independent of background merges. Candidate ReplacingMergeTree + canonical FINAL view on immutable key, no incremental MV over duplicates; validate pinned DDL in M2. Tokens optimization only. |
| C05 | HIGH before M2 | CC F-03/12/13/14/17; CX H-02/H-05/M-05; AG NP-F04/05 | Accept manual offset protocol, safe contiguous progress, bounded polling and queues, error taxonomy, supervised tasks, quarantine, explicit versions and partition settings. Start sequential/one batch per partition. |
| C06 | HIGH before M2 | CC F-04/05/17; CX H-03; AG NP-F08 | Accept explicit new-group initialization and fail-closed unexpected offset reset, retention-gap reporting, fixture recovery and limited process-restart durability claims. |
| C07 | HIGH planning M0; execute M2/M4 | CC F-11/16; CX H-07/L-01; AG NP-F09 | Accept incremental M2a/M2b and M4a/M4b. Four weeks is a timebox, not completion promise. Minimal logs/metrics in M2. |
| C08 | HIGH before M3 | CC F-10/15; CX M-01/M-02; AG NP-F06/08 | Accept event-carried historical dimensions, PostgreSQL current metadata, API explicit freshness/completeness and per-partition progress; no misleading max-event-time-only freshness. |
| C09 | HIGH before M4 | CC F-08/09; CX H-06/M-03/L-02; AG NP-F07/13 | Accept isolated TimescaleDB and fair PostgreSQL baseline, same query semantics and declared durability classes, resource budgets, pinned edition/version. Test raw retention/rollup refresh. Live sink is optional. |
| C10 | MEDIUM before M1/M2/M3 | CC F-14/19/21; CX M-04/M-05; AG NP-F12 | Accept Git baseline, shared schema/negative fixtures, local-only binding, least privilege and bounded query budgets; precise configs at affected milestone. |
| C11 | MEDIUM before M5 | CC F-16/21; CX L-01; AG NP-F10 | Accept Prometheus-compatible metrics first, Grafana later, VictoriaMetrics optional comparative experiment; no mandatory Kafka KPI exporter. |
| C12 | HIGH before M7 only | CC F-18; CX M-07; AG NP-F11 | Accept typed read-only MCP tools, evidence/freshness, held-out golden evals, deterministic calculations, untrusted-data handling, no infrastructure actions. No core dependency. |

## 3. M0 contract choices requiring owner approval

### D1 — Logical identity and conflict
Generate stable source IDs before any publish. Namespace by immutable dataset/run ID and source observation identity (node, stream, sequence; epoch if relevant), with deterministic encoding and versioned hash. Replaying a dataset preserves IDs; a distinct dataset has a different namespace. Freeze node, observed timestamp, and identity fields. Exclude ingestion/transport provenance from business equality. Revisions/corrections are disallowed in v1; future revisions require an explicit policy and never use processing time as version. Same-ID/same-business-content is a duplicate; different content is a conflict, not a last-writer-wins update. Quarantine/report conflicts, mark affected dataset non-reconcilable until resolved. A stateless processor cannot globally detect conflicts: enforce dataset-wide validation in oracle/reconciler and specify M2 sink/canonical checks before coding. Do not equate quarantine delivery with exactly-once records.

### D2 — Minimal metric math
Begin with interval delta bytes, packets sent/lost, individual latency samples in integer microseconds. No stateful counter-to-delta transformation in the core Rust processor. Define integer bounds, checked sums (wider intermediates or explicit failure), lost <= sent, exact count/sum, ratio from aggregated numerator/denominator, denominator zero -> unavailable. Define observation precision and interval-to-window attribution (end timestamp in UTC half-open bucket, or aligned intervals explicitly), incomplete coverage and empty window. Exact nearest-rank p95/p99 on raw samples, rank ceil(p*n), with n>0; verify each engine against oracle rather than assuming function equivalence. Rounding only on presentation. No averaging percentiles. Add availability, cumulative counters/reset/wrap, histograms/sketches as separately specified learning extensions; keep them on roadmap. Availability cannot infer down from collector silence without an explicit coverage/status model.

### D3 — Time, provenance and oracle
Record generator version, seed, dataset namespace, base time, schema and manifest. Separate fixed synthetic event time, broker timestamp and processing/ingest time; use fixed correctness fixtures and now-relative live demos. Verify broker timestamp and retention config; disable destructive TTL in fixed-time profiles except explicit expiry experiments. Define dataset-scoped replay and reconciliation: distinguish transport attempts/offsets from logical canonical IDs and terminal reject/conflict outcomes. Compare expected/actual sets in both directions plus normalized business-value hashes and independently computed aggregates; report duplicates, conflicts, missing, unexpected and in-flight separately. Do not rely on equal counts or hashes computed by shared implementation alone. Reconciler must detect cancelling loss/duplicate and field corruption mutations.

### D4 — Topology and sequencing
M1: pure synchronous Rust file parser, fixtures, typed validation, reference aggregation; Go seeded generator re-used later. M2a: Go -> raw Kafka -> one Rust binary (pure library + writer) -> ClickHouse -> canonical query -> manifest reconciliation, first 10k then 100k once capacity permits. M2b: split processor/sink with processed topic; independent group; sanitized invalid/rejected paths and fault tests. Retain two-topic final M2 topology for educational replay contracts and sink isolation. M3: small read API, current metadata PostgreSQL. M4a: isolated raw-engine benchmarks up to 1M initially; M4b: rollups/retention, higher datasets or live Timescale sink only after budget check. M5: dashboards and extended fault tests. Four-week success target M0–M2 plus narrow M3 if capacity allows; extend remaining phases instead of cutting correctness or learning tasks. M6–M7 stretch.

## 4. Technical checks and reviewer corrections
- ClickHouse ReplacingMergeTree removes same sorting-key duplicates during background merges, not immediately; canonical FINAL or equivalent required. Validate immutable sort/partition key, equal-revision conflict behavior and replay with changed batches and merges stopped. Official: https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/replacingmergetree
- librdkafka offset store and offset reset behavior must be explicit, including intentional first startup (not a blanket reset failure). Official: https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md ; https://docs.confluent.io/platform/7.7/clients/librdkafka/html/classRdKafka_1_1KafkaConsumer.html . Disable auto offset store; use explicit commits or proven post-persist store semantics; never commit over unresolved offsets. Exact settings depend on pinned versions.
- Timescale refresh can remove retained aggregates if corresponding raw chunks have been removed; verify retention/refresh boundaries. Official: https://www.tigerdata.com/docs/build/continuous-aggregates/drop-data
- AG NP-F03 arithmetic error: 10^13 * 10^8 = 10^21, above signed 64-bit max (~9.22e18), not below. At 10^8 rows a worst-case per-row bound is floor((2^63-1)/10^8)=92,233,720,368; use checked/wider accumulation and realistic bounds instead of relying solely on caps.
- AG's completely silent-node availability is undefined if denominator is zero; 100% occurs if only prior UP records are observed and absent slots excluded. Distinguish target outage from missing collector observations.
- Do not assume ClickHouse quantileExact and PostgreSQL percentile_disc share identical ranks for all sample sizes; specify rank and test fixed pinned implementations. Fixed histogram is useful for rollups but is an approximation of underlying raw latency; not mandatory for M1.
- AG's exact settings (partition per day, 1000 dedup window, 64 KiB DLQ, fixed memory or throughput caps) are candidates, not proven optimal. Do not promote speculative estimates to requirements. No live benchmarks performed.
- CC/CX simpler immutable baseline is adopted provisionally over AG's richer dual counter/histogram model, preserving those topics as later experiments.

## 5. Proposed ADRs and timing
| ADR | Gate | Decision |
|---|---|---|
| ADR-001 | M0 | Identity, duplicate/conflict, immutable core, canonical key invariant |
| ADR-002 | M0 | Minimal metrics, time/window attribution, exact reference math, numeric bounds; defer extensions |
| ADR-003 | M0 | Synthetic time, fixture/manifest and independent oracle, reconciliation invariants |
| ADR-004 | M0 | Phased architecture, ownership, milestone scope, acceptance gates, synthetic-data/local-only risk boundary |
| ADR-005 | M2 | Delivery and offset state machine, retention and recovery, rejection handling, backpressure and durability scope |
| ADR-006 | M2 | Canonical ClickHouse query/storage design and replay tests (key/partition/version/insert settings) |
| ADR-007 | M3 | Metadata attribution and API freshness/completeness/security |
| ADR-008 | M4 | Benchmark isolation, durability classes, raw/rollup and Timescale lifecycle |
| ADR-009 | M5 | Monitoring backend and resource/operational policies |
| ADR-010 | M7 | Typed read-only tools, held-out evals and permissions |

## 6. Prioritized verification matrix
| Scenario | Expected evidence | Gate |
|---|---|---|
| Same seeded dataset replayed, distinct datasets | Stable IDs for same baseline, no namespace collision for different runs | M1 |
| Same ID and identical vs conflicting payload | Dedup equivalent record, classify conflict; no silent overwrite | M1/M2 |
| UTC boundaries, zero denominators, missing/partial windows | Hand-worked expected results, no fabricated zero | M1 |
| Weighted packet loss, p95/p99 rank, overflow | Independent exact expected results; reject or safely accumulate overflow | M1/M4 |
| Shared Go/Rust malformed/unknown schema/large integer fixtures | Contract adherence, no crash or silent coercion | M1 |
| Delete one, duplicate another, mutate third | Manifest verifier reports IDs and altered business content, not just counts | M1/M2 |
| Fixed historical timestamp vs live mode | Fixtures survive intended retention; wall-clock and observation time distinct | M2 |
| Crash after receive, persist/publish, before offset commit; partial/unknown outcome | No silent loss within declared recovery scope; canonical final result converges | M2a/b |
| Replay changed batch boundaries with merges stopped | Canonical unique result before background merges | M2 |
| One permanent invalid record, transient sink outage | Bounded reject envelope; confirmed reject or retry; no silent discard | M2 |
| Long outage, revocation, shutdown, critical task crash | Bounded queues; no unsupported offset progression; visible unhealthy state | M2 |
| Offset expiry/new group/retention gap | Explicit initialization, unexpected gap surfaced; recover from manifest fixtures | M2 |
| Stalled partition vs idle source, node region edit | Correct completeness and historical attribution | M3 |
| Same dataset/query + declared durability class, isolated budget | Correctness before timing; repeated measurements and effective configs | M4 |
| Drop raw chunks then refresh retained history | Required historical result preserved; late-data policy explicit | M4 |
| Adversarial/stale telemetry and invalid tool arguments | No unauthorized actions; evidence and uncertainty reported | M7 |

## 7. M0 exit checklist — none marked complete by this report
- [ ] Owner accepts/amends D1–D4 and records disposition for C01–C12.
- [ ] Revise Master Plan v0.2 with explicit core/deferred scope; retain v0.1 and report fingerprints.
- [ ] Approve ADR-001–004 and M1 specification with event schema, metric examples and independent oracle strategy.
- [ ] Define local-only/synthetic-data threat boundary and initial resource/time budget; initialize Git/AGENTS.md with explicit review discipline if owner approves.
- [ ] Schedule ADR-005–010 at the corresponding gates. Do not require empirical results before their implementation milestones.
- [ ] Re-review materially changed contracts and resolve blocking issues.
- [ ] Human owner approves M0; only then authorize M1 and update XIA-142.

No Master Plan, project repo or Linear state was changed in this consolidation. The decisions are proposed, not accepted.
