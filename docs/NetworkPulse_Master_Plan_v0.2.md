# NetworkPulse — Project Master Plan
**Version:** 0.2 | **Status:** Candidate for independent M0 re-review; NOT approved for implementation | **Date:** 2026-12-29
**Tracking:** XIA-142 | **Supersedes:** v0.1 only after human approval

## 1. Purpose, scope and learning outcomes
NetworkPulse is a personal, synthetic-data platform for learning Rust, Go, event-driven architecture, distributed systems, network telemetry processing, analytical storage, observability and engineering verification. The owner is a senior backend engineer experienced in Go, Java and Python, learning Rust with AI-assisted implementation. This is not a reconstruction of any employer’s systems. No proprietary data, credentials, topology, real subscriber identifiers, real network access or production deployment is allowed.

Maintain the learning objectives of v0.1: explain ownership, borrowing, traits, errors, async and concurrency; build and troubleshoot a demonstrable Go/Rust pipeline; investigate Kafka delivery and recovery; compare PostgreSQL, TimescaleDB and ClickHouse fairly; document reliability experiments. M6 distributed operations and M7 AI operations/evals remain stretch goals.

**Planning horizon:** approximately six learning weeks for M0–M5, assuming availability, with a working correct vertical slice prioritized. This is not an employment-date deadline, guaranteed duration or requirement to finish all experiments. Estimate in learning days after checking available hours. If overloaded, extend the schedule or defer optional experiments, never reduce correctness or independent learning gates.

## 2. Progressive architecture

### M1: deterministic, offline foundations
Go seeded JSONL generator + immutable manifest -> pure synchronous Rust validation and reference aggregation -> independent expected results. No Kafka or database dependencies in core Rust domain logic.

### M2a: first distributed vertical slice
Go simulator -> Kafka telemetry.raw.v1 -> Rust consumer (pure normalization library + ClickHouse writer) -> physical ClickHouse observations -> canonical analytics -> independent reconciliation.
Permanent invalid inputs go to a bounded, sanitized quarantine path; transient infrastructure faults never silently discard otherwise valid inputs.

### M2b: target core pipeline
Go simulator -> Kafka telemetry.raw.v1 -> stateless Rust processor -> Kafka telemetry.processed.v1 -> independent Rust ClickHouse sink -> canonical ClickHouse analytics.
Separate consumer groups and replayable processed contract isolate sinks within finite retention. Preserve two-topic architecture as a deliberate learning experiment, not as a prerequisite for the first slice. Add permanent invalid/rejected paths and fault tests at both boundaries. Partition using stable device key where order matters; never assume global or event-time order.

### Subsequent phases
- M3: Go bounded analytics API querying canonical ClickHouse; PostgreSQL owns current relational device registry/configuration. Event-carried region/domain are historical facts, not implicitly reclassified by metadata updates. Defer broad CRUD/alerts.
- M4: compare isolated PostgreSQL, TimescaleDB and ClickHouse on equivalent workloads. TimescaleDB is a separate benchmark/rollup experiment; live Kafka-to-Timescale sink optional only after evidence and resource review.
- M5: Prometheus-compatible metrics (basic instrumentation starts M2), Prometheus and Grafana initially; VictoriaMetrics optional comparative monitoring backend. No mandatory Kafka KPI exporter. No raw telemetry in monitoring store.
- M6: narrowly scoped replicated/cluster failure experiments, Kubernetes only with explicit budget and objectives.
- M7: typed read-only MCP operations tools and held-out agent Evals. No automated infrastructure mutations.

Authority hierarchy: fixture manifest and independent golden outputs define expected synthetic truth; raw and processed Kafka topics are finite replay interfaces; ClickHouse canonical representation owns verified historical analytics; PostgreSQL owns current metadata; monitoring is operational evidence, not canonical event truth. Derived rollups are rebuildable within retained input or exported fixtures. Do not silently serve stale, incomplete or conflicted datasets as current.

## 3. Technology and engineering constraints
Stable Go, Rust, Serde, Tokio only from async milestones, rdkafka, idiomatic error types; pgx for Go/PostgreSQL and supported clients for Rust/ClickHouse and optional Timescale learning experiments. Pin tested dependency/container versions, feature availability and licensing; document configuration and effective client defaults. Use Cargo, rustfmt, Clippy, Go fmt/vet/test, CI, security/dependency scanning, Docker Compose, versioned data contracts and OpenAPI. Rayon, unsafe, custom allocators and advanced concurrency only after profiling and review. Monorepo structure: simulator/, engine/, api/, contracts/, infra/, tests/, benchmarks/, docs/specs/, docs/adr/, docs/learning/, docs/runbooks/, docs/reviews/, AGENTS.md, README. Keep large generated datasets and secrets out of Git.

## 4. M0 decisions and minimal telemetry contract
Four M0 decision records are bundled in [M0_ADRs_v0.2.md](M0_ADRs_v0.2.md). They resolve the design questions C01–C03 and set C07 scope. They are candidate contracts for re-review, not approved by virtue of being written.

- Source assigns stable dataset-scoped logical identity before publishing. Replay preserves IDs, immutable key and normalized business content; equivalent duplicate is one logical observation; same ID/different business content is a conflict, not a revision. Mark affected dataset unverified; never allow last-write-wins to certify it. Corrections/revisions deferred.
- Core v1 uses interval counts (bytes, packets sent/lost) and optional single latency sample per observation, integer microseconds. Cumulative counter-to-delta, counter reset/wrap, availability and histogram/sketch experiments are deferred, not discarded.
- UTC microsecond precision, aligned half-open windows and explicit interval-end attribution. Weighted loss uses total lost / total sent; latency mean uses sum / sample count; p95/p99 use exact nearest-rank on individual samples; no averaged percentiles. Zero denominators and empty observations are unavailable. Checked integer arithmetic and declared bounds; no floating serialization coercion.
- Fixed-time fixtures versus now-relative demos; separate event time, transport time and processing time. Versioned deterministic semantic encoding and manifest, independent hand-worked oracle, set-and-content reconciliation, explicit physical versus logical outcomes and coverage. The detailed v1 candidate field/range/identity/metric rules and examples are in ADR-001–003.
- Core processing is stateless normalization, not stateful counter differentiation. Dataset-global conflicts require independent detection, and the M2 canonical read contract must preserve evidence of conflicts before hiding physical duplicates.

## 5. Delivery, consistency and storage gates (M2–M4)
Baseline at-least-once. Source offsets may advance only across contiguous confirmed terminal outcomes: durable output/persistence or confirmed bounded rejection of a permanent record error. Configure manual/explicit offset policy, one in-flight batch per partition first, confirmed publish/persist before commit, controlled backpressure while maintaining consumer lifecycle, bounded queues by bytes and records, deadline/cancellation and task supervision. Unknown write outcome is retried idempotently; transient outages pause/retry with capped backoff and unhealthy status; never drop valid events after a retry limit. Specify rebalance, shutdown, partial batch and commit failure. A new group requires explicit initialization; unexpected offset loss/out-of-range requires visible gap and operator-directed recovery. Do not claim exactly-once or host-crash/HA from single-node process-restart tests.

ClickHouse does not enforce uniqueness through primary keys; candidate canonical design is ReplacingMergeTree with immutable sorting keys and FINAL or equivalent query logic. Preserve raw conflict evidence or separate verified conflict ledger before certification; equal-key conflicting payloads cannot be silently merged away. Insert tokens are a finite retry optimization, not general event-ID correctness. No naive incremental aggregate views over duplicate-bearing inserts. Choose and test DDL, partitioning and immediate canonical reads against pinned versions in ADR-006 prior to M2 implementation. Test replay with changed batch boundaries and merges stopped, and same-ID conflicts with differing physical keys. PostgreSQL/Timescale partition uniqueness and rollup refresh/retention require explicit M4 contracts. No synchronous multi-database writes.

Use bounded quarantine with stable source transport provenance, sanitized reason/hash/excerpt, and distinct handling of sink rejection vs processor validation. Acknowledgment only after confirmed terminal action; quarantine delivery may duplicate. Record source log/offset positions, gap/recovery objectives and regenerate from retained versioned synthetic fixtures. Separate test profile retention/TTL from live demos.

## 6. Milestones, acceptance criteria and learning
Planning assumptions (six weeks, days are flexible, not commitments): M0 2–3; M1 4–5; M2a 3–4; M2b 4–5; M3 3–4; M4a/b 5–7; M5 4–5. Total 25–33 learning days; if six weeks has fewer available days, target M0–M5 core subset and continue later. M4b extensive rollups, larger datasets and M6–M7 are expendable before correctness. Each milestone must have an approved spec including AC, verification commands, expected outputs, evidence, constraints, failure cases and limitations.

| Milestone | Deliverable and learning | Acceptance gate |
|---|---|---|
| M0 | Revised design; ADR-001–004; M1 contract/spec and oracle; threat model, time/resource plan; Git/AGENTS baseline | Re-review material changes; resolve blockers; owner approves M0 and M1 spec before code |
| M1 | Go seeded generator; synchronous Rust parser, validation, types, sequential exact aggregation, independent fixtures; ownership/borrowing/lifetimes/Result/Option/traits/iterators | Hand-calculated examples and independent reference agree; malformed/negative, identity/duplicate/conflict, overflow and permutation tests; no crash; owner explains and fixes a small Rust defect |
| M2a | One-broker Compose; Go Kafka producer; Rust consumer/writer; ClickHouse canonical reads; basic logs/metrics | 10k smoke then 100k integration subject to budget; ID-level reconciliation, changed-batch replay, persist/commit crash and retention gap; evidence of bounded resources and declared process-restart scope |
| M2b | Raw->processed interface and independent sink, Tokio tasks, bounded channels and consumer lifecycle | M2a regression + publish-before-commit failure, outage/rebalance, partial/unknown writes, shutdown, reject handling and 100k logical observation reconciliation |
| M3 | Narrow Go API, PostgreSQL registry, migrations, parameterized bounded queries, OpenAPI; historical metadata and freshness envelope | Integration/contract tests; no unbounded queries; stalled partition vs idle source and metadata change do not mislead |
| M4a | Isolated tuned PostgreSQL/TimescaleDB/ClickHouse raw comparisons, actual versions/settings and budget | Equivalent results before timing; declared durability classes, repeated workload and evidence up to 1M initially |
| M4b | Rollup/retention, late arrival, optional 10M and optional live Timescale sink | Correct lifecycle and rollup results; raw-drop/refresh tests; compare raw vs rollup separately; defer if insufficient evidence |
| M5 | Prometheus metrics, Grafana dashboards, extended reliability/load/soak scripts and runbooks | Recovery/bounded usage under burst, unavailable/slowed sink, duplicates, offset failures, task crash, retention expiry; thresholds from baselines; no HA claim |
| M6 stretch | Local replication/failure experiments; Kubernetes only if justified | Specific failure objectives and explicit resource budget |
| M7 stretch | Typed least-privilege read-only tools querying deterministic analytics, lag/health and anomalies only if actually defined | Held-out evidence, numerical accuracy, stale data and adversarial content; no autonomous remediation |

Every milestone includes a hands-on owner exercise and learning notes comparing Rust with Go. For M2–M5, resolve milestone-specific ADRs before coding; no need to invent future tuning decisions at M0.

## 7. Verification and benchmarking
Correctness invariants: identity and normalized content reconcile in both directions; duplicates do not inflate logical metrics; conflicts fail certification; checked sums conserve interval values over equivalent grouped windows; permutation and replay preserve canonical results; P99 >= P95 for same sample set; late/out-of-order finite datasets converge according to explicit coverage policy. Physical attempts and terminal outcome counts are distinct from logical IDs. Prove these with independent oracle and mutation tests, not only count equality.

Test pyramid: Rust/Go unit and property tests, deterministic hand-worked fixtures and independent reference, real local integration, API contracts, end-to-end and targeted fault injection, load/soak and security checks. Verify invalid schema, unknown fields, numeric bounds, timestamp boundaries, duplicate/replay and data corruption. M2 must expose pipeline counts, lag, retries, queues, invalid/rejected and freshness evidence before M5 dashboards.

Benchmark tiers 10k smoke, 100k repeatability, 1M baseline; 10M only after resource/variance check, 100M not planned unless a specific experiment justifies it. Run one active DB engine at a time; measure effective Docker CPU/RAM/disk limits (reported host 8 cores, 24 GiB RAM and ~304 GiB available are not measured container capacity). Preserve equivalent logical results, exact versus approximation semantics, ingestion and query workloads, raw vs rollup, declared process/host-crash durability intent and actual settings. Warm/cold cache where feasible; explain host/VM cache limitations. Repeat and report distributions, throughput, p50/p95/p99, wall time, CPU/RSS, disk footprint, lag/freshness, versions, configs and commands. No arbitrary SLA or unsupported durability parity. Stop stress tests at approved resource budgets; do not compare a tuned engine against deliberately untuned PostgreSQL.

## 8. Safety, threat model and workflow
Local-only private services, restrict port binds and credentials, least-privilege read API/MCP query roles, parameterized bounded queries and timeouts, no raw secret source data, CI and reviewed dependencies, bounded sanitized DLQ/logs. Exact settings and memory/disk caps are milestone spec requirements; inspect Docker VM allocation before running services. Public documentation only. No automatic agent modifications to live infrastructure or arbitrary SQL. Scope includes local synthetic reliability experiments only.

Research -> spec -> independent review -> human-approved plan -> implementation -> tests/benchmarks -> risk-tiered code review -> human sign-off -> learning notes. Never silently change specs or weaken tests. Review independently and read-only; do not post findings to shared issue until collection is complete. Pin baseline with SHA-256 and Git revision when available; preserve original review reports; initial Git/AGENTS setup requires owner authorization and is not part of this review. No implementation until explicit approval.

## 9. Decision register and re-review gate
Consolidated findings from v0.1: C01 identity, C02 metrics, C03 time/oracle (M0 blockers); C07 schedule/phasing (M0 planning). Proposed amendments recorded by ADR-001–004. C04–C06 M2 correctness/recovery; C08 M3 metadata/freshness; C09 M4 benchmark; C10 cross-language/security/Git; C11 monitoring M2–M5; C12 M7 tools/evals. Later ADR-005 delivery/recovery, ADR-006 canonical storage, ADR-007 API/metadata, ADR-008 benchmark, ADR-009 operations, ADR-010 tool/evals remain scheduled, not resolved by assertion.

M0 exit: compare v0.1 and v0.2, verify both documents and their fingerprints; evaluate candidate ADRs and M1 contract examples/oracle; resolve all remaining M0 blockers; approve scope, explicit deferred decisions, risk boundaries and budget/time plan; owner signs off M0 and approves M1 spec separately before implementation. Do not demand empirical results for future milestones prematurely.

## 10. References and evidence
Official Rust Book https://doc.rust-lang.org/book/ ; Tokio https://tokio.rs/tokio/tutorial ; Kafka https://kafka.apache.org/documentation/ ; librdkafka https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md ; ClickHouse https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/replacingmergetree ; PostgreSQL https://www.postgresql.org/docs/ ; TimescaleDB https://www.tigerdata.com/docs/build/continuous-aggregates/drop-data ; VictoriaMetrics https://docs.victoriametrics.com/ ; Prometheus https://prometheus.io/docs/ ; Grafana https://grafana.com/docs/ ; Go https://go.dev/doc/ . Recheck pinned versions before affected milestone implementation. No benchmark or runtime guarantee claimed.
