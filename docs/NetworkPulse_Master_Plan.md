# NetworkPulse — Project Master Plan
**Version:** 0.1 | **Status:** Draft for independent review | **Date:** 2026-12-29

## 1. Purpose and scope
NetworkPulse is a personal, synthetic-data learning platform for high-throughput network telemetry processing and performance analytics. The owner is an experienced backend engineer learning Rust through AI-assisted implementation, with emphasis on Go, event-driven architecture, distributed systems, analytical storage, reliability and engineering verification. The plan is informed by the public requirements of telecom performance-management roles, but is not a reconstruction of any employer's architecture. Do not use proprietary network data, documents, credentials, topology or internal requirements. No production deployment or real network access is in scope.

**Core outcomes:** build and explain a reproducible Go/Rust pipeline; understand ownership, borrowing, traits, error handling, async and concurrency; investigate Kafka delivery and recovery; compare PostgreSQL, TimescaleDB and ClickHouse fairly; operate and troubleshoot the system using metrics, logs, tests and documented failure experiments. An AI operations agent is a stretch goal, not a dependency of the core system.

**Schedule:** approximately four learning weeks for M0–M5, with a working vertical slice prioritized over feature completeness. M6–M7 are stretch goals. Time estimates are planning assumptions, not commitments.

## 2. Target architecture and design principles
~~~text
Go synthetic telemetry simulator
    |
Kafka: telemetry.raw.v1
    |
Rust processing engine (validate, normalize, transform, provenance)
    |---- invalid events -> telemetry.invalid.v1 (sanitized, bounded)
    |
Kafka: telemetry.processed.v1
    |---- independent ClickHouse sink -> ClickHouse (primary event analytics)
    |---- independent Timescale sink -> TimescaleDB (optional recent rollups)
    +---- optional metric exporter -> VictoriaMetrics (selected bounded series)

Go query API -> ClickHouse / TimescaleDB (as appropriate)
Go management API -> PostgreSQL (device registry, config, alert definitions)
Prometheus-compatible scrape -> VictoriaMetrics or Prometheus
Grafana -> analytic stores and monitoring store
Read-only MCP/AI operations agent -> controlled query tools (stretch)
~~~

The processed topic is a proposed replayable interface, not a requirement to duplicate all records to all stores. Independent consumer groups isolate sink failures and permit independent scaling; Kafka retention and downstream lag are finite and must be monitored. The simulator, processor, and sinks may be separate commands within a monorepo. Start with one broker, one processor and one ClickHouse sink on Docker Compose; add components in later milestones. Do not add a service merely to demonstrate a technology.

### Storage responsibilities
| Store | Responsibility | Scope |
|---|---|---|
| ClickHouse | Append-oriented normalized telemetry, large-scale historical and multidimensional analytics | Core; first sink |
| PostgreSQL | Relational device metadata, configuration, alert definitions; baseline storage benchmark | Core |
| TimescaleDB | Recent time-series rollups, time-bucket queries, retention/continuous aggregates; comparative experiments | Explicit later milestone; based on PostgreSQL, not an independent DB family |
| VictoriaMetrics | Bounded-cardinality operational metrics and selected network KPIs, PromQL-compatible queries | Monitoring milestone; not a raw event archive |
| Kafka | Durably buffered/replayable event streams within configured retention | Core |
 
TimescaleDB may run as a separate instance for benchmark isolation; whether it also hosts the relational schema is an ADR. Do not make synchronous cross-database writes or distributed transactions a default requirement. ClickHouse is authoritative for normalized telemetry in the core demo. The relational store owns device metadata. Derived stores are rebuildable within available event retention or exported synthetic fixtures. A missing or stale derived view must not be silently presented as current.

## 3. Technology choices
Go: simulator, query/management API (net/http or a minimal router, pgx); Rust: parser, processor, sink commands (Serde, Tokio, rdkafka, idiomatic error types; Rayon only if profiling supports CPU parallelism); SQLx for PostgreSQL/TimescaleDB, a supported ClickHouse client for ClickHouse. Pin validated dependency and container versions; use stable Rust and Go. Kafka, PostgreSQL, ClickHouse, TimescaleDB, Prometheus-compatible metrics, Grafana; VictoriaMetrics when required. Docker Compose, GitHub Actions, rustfmt, Clippy, cargo test, Go fmt/vet/test, dependency/security scanning. OpenAPI and versioned event schemas. Exact versions, license terms, client semantics and feature availability must be verified before implementation. Kubernetes is not needed for the initial local demo.

## 4. Data contracts and metric semantics
Use deterministic synthetic JSONL and a seeded generator with configurable node count, regions, vendors, duration, event rate, duplicate rate, out-of-order rate, missing fields and simulated faults. Model observations rather than real subscriber data. Fields include schema_version, event_id, observed_at (UTC), ingested_at, node_id, region, network_domain, metric values and units, source sequence where relevant. Version event schemas and document compatibility. Reject malformed records and unknown required schema versions; explicitly define optional-field and unknown-field policies. Validate size, finite numeric values, ranges and timestamp policy. Never use real subscriber identifiers.

Define per-metric semantics in the specification: counters (resets, wraparound policy), gauges, latency samples/histograms, rates, packet loss and availability. Store counts and sums sufficient for correct rollups. Packet loss = lost / sent; use weighted totals and represent zero denominators as unavailable. Average latency uses total latency / count. Do not average percentiles: use raw samples or mergeable distribution states with an explicitly documented approximation and tolerance. Define timestamp basis (event time), UTC aligned half-open windows [start, end), late-arrival handling, partial windows, empty windows, and correction/rebuild policy. Start with batch/reference aggregation before adding streaming windows. Partition Kafka by a stable device key where per-device order matters; do not assume global event order or that arrival order equals event-time order.

## 5. Delivery, consistency and storage design
Use an at-least-once delivery baseline; never claim end-to-end exactly-once without proof. Raw-to-processed handoff must acknowledge durable output before committing the source offset; distinguish Kafka transactions (optional experiment) from cross-system transactions. Each sink commits offsets only after confirmed successful persistence, with explicit policy for asynchronous inserts, batching, retries, partial batches, rebalances and shutdown. Advance offsets only past contiguous safely handled records. Test commit failure after persistence and processor crashes after publishing but before commit.

Define stable event IDs and an explicit, testable deduplication strategy for each sink; duplicates can still arise after retries. ClickHouse primary/index keys do not enforce uniqueness; merging/deduplication behavior must not be mistaken for immediate exactly-once correctness. Evaluate concrete alternatives (stable insert batches/tokens within their guarantees, query-time deduplication, or a staged canonicalization approach) in M0/M2; verify duplicate replay and aggregates before committing to one. In particular, do not attach naive incremental aggregates to a duplicate-bearing event stream. PostgreSQL/TimescaleDB unique keys and UPSERT semantics depend on partition constraints; document conflicts, revisions and atomicity. Use replayable fixtures and reconciliation counts to verify results.

Use bounded queues, batch sizes, timeouts, retry limits with backoff, pause/resume consumption, sanitized quarantine/DLQ, and observable failure state. Do not discard valid inputs merely to improve throughput. Define retention relative to replay/recovery objectives. Keep all local services private by default, avoid embedding secrets or exposing anonymous public endpoints; never deploy synthetic insecure development settings to production.

## 6. Milestones and acceptance gates
**M0 — Design and independent review (1–2 learning days)**
Deliver architecture, scope, threat model, event and metric contracts, correctness invariants, verification matrix and initial ADRs. Identify unknowns: raw vs rollup storage, partitioning, deduplication semantics, delivery contract, sink boundaries and resource budget. Obtain human approval after independent review before implementing.
Gate: reviewer findings triaged, blocking issues resolved, accepted ADRs and milestone-level specs recorded; no code implementation as part of review.

**M1 — Rust fundamentals and telemetry contracts (3–5 days)**
Deliver seeded generator/fixtures and Rust file parser, validator, typed domain model, error policy and sequential reference aggregation. Study ownership, borrowing, lifetimes, Result/Option, enums, traits, modules, iterators and Cargo. Explain why references, allocations and clones are used. Build property tests for malformed data, window boundaries and weighted aggregation.
Gate: deterministic fixtures, expected outputs maintained independently of implementation, no crashes on invalid inputs, reproducible tests; owner can explain critical Rust code and independently fix a small defect.

**M2 — Kafka + ClickHouse vertical slice (4–5 days)**
Deliver Go producer, Rust consumer/normalizer, processed topic, independent ClickHouse sink, batch ingestion and SQL analytics. Study partition keys, consumer groups, offsets, rebalance, backpressure, Tokio tasks, bounded channels and ClickHouse MergeTree, ORDER BY, partitioning, batch inserts and query plans. Start with one node and document scaling limits.
Gate: local Compose demo; input-to-query reconciliation for at least 100k seeded events; duplicate/replay and out-of-order scenarios match reference semantics; process crash/restart does not lose acknowledged valid events within defined retention. Query results correct before tuning.

**M3 — Go API and PostgreSQL metadata (2–3 days)**
Deliver device metadata/config database, migrations, pgx-backed API and OpenAPI contract. Read-only bounded analytics queries: nodes, node metrics, summary and health/readiness endpoints. Explicit pagination/time bounds, parameterization, UTC semantics, query timeout and error handling. Separate business metadata writes from analytical event ingestion.
Gate: contract and integration tests against real local stores; data access boundaries documented, no unconstrained expensive queries; API reflects freshness/errors accurately.

**M4 — TimescaleDB and comparative storage benchmarks (4–5 days)**
Deliver separate reproducible benchmark configurations for optimized PostgreSQL, TimescaleDB, ClickHouse. Evaluate native partitioning/indexes, hypertables, time buckets, continuous aggregates, retention, columnstore/compression where supported; evaluate equivalent ClickHouse sorting, partitions, TTL and aggregate design. Implement optional independent Timescale sink with documented rollup contract.
Gate: correctness checked against reference fixtures; equal durability and logically equivalent query outputs; documented per-store tuning and latency/freshness assumptions. Retention and late-event corrections tested; refresh policies must not erase required historical rollups when raw chunks are removed. Write results/ADR, including negative findings and trade-offs, not just fastest engine.

**M5 — Reliability, observability and operational testing (3–5 days)**
Deliver Prometheus-compatible metrics, Grafana dashboards, structured logs, load tests, fault-injection scripts and runbook. Add VictoriaMetrics as a monitoring backend and optional bounded KPI exporter if useful. Measure ingest rate, end-to-end freshness, invalid events, consumer lag, retries, queue saturation, sink failures, CPU/RSS and query latency. Avoid unbounded labels (event IDs, timestamps, arbitrary IDs). Define alert thresholds from observed baselines.
Gate: stop/restart processor, unavailable sink, slowed sink, burst traffic, duplicate delivery, offset/persist failure and retention expiry; demonstrate recovery behavior, bounded resource usage and known limitations. No false claim of production HA from single-node tests.

**M6 — Distributed operations (stretch)**
Introduce Kubernetes locally, probes, resource requests/limits, graceful termination, scaling and rolling updates. Investigate replicated storage, partitions, cluster recovery and infra automation as separate experiments. Single-broker/single-node baseline is not HA. Require explicit budget and reliability criteria before adding clustered dependencies.

**M7 — AI Operations & Evals (stretch)**
Read-only MCP tools: query node metrics, compare time ranges, inspect consumer lag, get recent anomalies and pipeline health. Tools use bounded time ranges, parameterized queries, least privilege and deterministic calculations. Agent returns evidence, limitations and uncertainty; no automatic infrastructure changes. Build golden scenarios for correct tool/argument selection, numbers, false-positive control, stale data and adversarial content; separate evaluation fixtures from prompt tuning. Review privacy, permissions, and injection risk before implementation.

## 7. Verification and benchmarking
Correctness invariants: accepted unique events reconcile with persisted canonical records (within agreed freshness/recovery horizon); byte totals and event counts conserved under chosen grouping; duplicates do not inflate canonical counts; replay and permutation produce equivalent batch outcomes; error rate bounded, zero denominator unavailable; P99 >= P95 for the same sample set; timestamp/window edge cases and counter resets behave as documented. Streaming results converge according to late-data policy. Test overflow and precision, malformed inputs, high-cardinality data and metadata changes.

Test pyramid: Rust/Go unit tests, property tests, deterministic independent golden fixtures, integration tests against real Kafka and databases, OpenAPI contract tests, end-to-end compose smoke test, fault injection, load/soak and security checks. Every milestone spec must declare acceptance criteria, verification commands, expected outputs, evidence and known gaps before implementation. Hidden or independently generated cases are useful for reviewing AI-written code. Do not equate passing tests with complete correctness.

Benchmark datasets: 10k smoke, 100k integration, 1M baseline, 10M scale; 100M optional only after budget check. Fixed seeds, workload mix (single node, regional aggregation, high cardinality, time range, concurrent queries while writing), identical units/semantics and durability expectations. Compare raw/rollup scenarios separately, query freshness and approximation error explicitly. Run warmed and cold-cache cases where feasible; repeat runs and report distributions, environment/version/configuration, CPU/RAM limits, data sizes/indexes/compression, wall time, throughput, p50/p95/p99 latency, peak RSS, disk footprint and ingestion lag. Do not prescribe a throughput SLA until a baseline is measured; use documented relative targets and practical resource ceilings. Stop stress tests if disk/memory budget is exceeded. Archive commands, configs and machine-readable results with a report. Prefer a fair PostgreSQL baseline over deliberately untuned comparisons.

## 8. Repository and engineering workflow
Proposed monorepo: simulator/ (Go); engine/ (Rust core, processor, sinks, benches); api/ (Go); contracts/ (versioned event schemas, OpenAPI); infra/ (compose, DB migrations and dashboards); tests/ (fixtures, e2e, fault scenarios); benchmarks/ (drivers/results); docs/specs/, docs/adr/, docs/learning/, docs/runbooks/; AGENTS.md; CI; README. Keep generated datasets and secrets out of Git. Use only synthetic data and non-confidential examples. Confirm name/licensing before any public publication.

Workflow: research -> specification (requirements, constraints, acceptance criteria, invariants, verification plan) -> independent plan review -> approved implementation -> tests/benchmarks -> risk-tiered independent review -> human sign-off -> learning notes. Implementation agent may propose changes but must not silently change spec or weaken tests. Review agents should not modify files during review; provide evidence, severity, impact and proposed remediation. High-risk changes include data correctness, offset handling, retention, authorization, schema migration and concurrency. Keep review and implementation independent where practical. The human owner approves final decisions. For each milestone, include learning notes explaining Rust concepts and comparison with Go; require a small hands-on exercise.

## 9. M0 review questions and decision gate
1. Is the two-topic architecture justified, or should the first slice be simpler? Which responsibilities belong in Rust vs database vs sink?
2. Are source/sink contracts, offset commit rules and duplicate handling sufficient and testable? Propose concrete storage-specific dedup designs and failure tests.
3. Is the ClickHouse ordering/partition/aggregation strategy appropriate for the workload, and how should late revisions be represented?
4. Is TimescaleDB justified as a separate store or only as a benchmark? Is PostgreSQL the appropriate metadata owner? Can we avoid duplicate operational logic?
5. Are metric semantics, time-window rules, retention, DLQ and freshness definitions unambiguous?
6. Is the benchmark fair, reproducible and feasible locally? What additional baseline/constraints are needed?
7. Are security, observability, backpressure, recovery and local infrastructure risks covered? What should be deferred?
8. Are milestones realistic for a senior engineer learning Rust with AI assistance? Identify the smallest valuable vertical slice.
 
Reviewer output: verdict (approve / approve with changes / changes required), severity-ranked findings (blocking/high/medium/low), evidence and assumptions, concrete amendments, missing tests, and proposed ADRs. Report disagreements separately. Review read-only; do not implement, deploy, publish, or modify unrelated projects. No implementation until the owner approves the revised M0 design.

## 10. References for implementation verification
- Rust Book: https://doc.rust-lang.org/book/
- Tokio: https://tokio.rs/tokio/tutorial
- Kafka: https://kafka.apache.org/documentation/
- ClickHouse: https://clickhouse.com/docs/
- PostgreSQL: https://www.postgresql.org/docs/
- TimescaleDB / Tiger Data: https://www.tigerdata.com/docs/
- VictoriaMetrics: https://docs.victoriametrics.com/
- Prometheus: https://prometheus.io/docs/
- Grafana: https://grafana.com/docs/
- Go: https://go.dev/doc/

These are starting points; verify exact versions, supported features, licenses and guarantees when drafting each implementation spec.

