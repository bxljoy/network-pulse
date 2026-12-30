# NetworkPulse — M0 Independent Architecture & Engineering Design Review

**Reviewer:** Codex  
**Verdict:** **CHANGES REQUIRED**  
**Review baseline:** Master Plan v0.1  
**Tracking issue:** XIA-142  
**Review status:** Independent review complete. M0 remains subject to human approval.

---

# 1. Review Metadata

| Attribute | Value |
|---|---|
| Reviewing agent | OpenAI Codex |
| Model identifier | GPT-6, as identified by the execution environment |
| Review date | 2026-12-29 |
| Project | NetworkPulse |
| Repository root | `/Users/bxl/workspace/network-pulse` |
| Authoritative document | [NetworkPulse_Master_Plan.md](/Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan.md) |
| Document version | 0.1 |
| Document status | Draft for independent review |
| Document date | 2026-12-29 |
| Document size | 19,324 bytes, 128 lines |
| Git revision | Unavailable. The project directory is not currently a Git working tree. |
| Repository instructions | No applicable `AGENTS.md` found |
| Linear issue | XIA-142 — M0 Independent architecture and Master Plan review |
| Linear status at inspection | Backlog |
| Review scope | Complete Master Plan, §§1–10, milestones M0–M7 |
| Review mode | Independent, read-only, pre-implementation |

### Document fingerprint

```text
SHA-256
795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd
```

The fingerprint was verified again after research and remained unchanged.

### Local environment

Read-only inspection established the following.

| Resource | Observed value |
|---|---:|
| Architecture | ARM64 |
| Logical CPUs | 8 |
| Physical memory | 24 GiB |
| Filesystem capacity | 926 GiB |
| Available filesystem space | Approximately 304 GiB |
| Docker VM resource allocation | Unverified |

The hardware is suitable for developing and evaluating the proposed single-node pipeline. Available host resources do not establish the resources available to Docker containers. Docker Desktop maintains separate CPU, memory and disk limits. [Docker Desktop resource settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)

### Evidence and limitations

This review uses:

- The complete local Master Plan as its authoritative design input.
- The owner's supplied project context and review instructions.
- Linear issue metadata for coordination context only.
- Official project documentation, specifications and primary technical references linked throughout the report.
- Engineering analysis, failure scenarios and constructed numerical counterexamples.

The following limitations apply:

- No implementation was inspected or executed.
- No services, containers or databases were started.
- No runtime performance, resource consumption or recovery guarantees were measured.
- Dependency versions, container image compatibility, client defaults and licensing have not been comprehensively validated against a pinned implementation stack.
- No other review reports or Linear comments were inspected.
- No repository files, Linear records or external documents were modified.

Where this report discusses expected performance or implementation effort, those statements are engineering judgments and planning hypotheses.

---

# 2. Executive Summary

## 2.1 Overall assessment

NetworkPulse has a strong architectural direction and unusually good educational intent for a personal engineering project.

The proposed architecture can support meaningful learning in Rust, Kafka, analytical databases, replay, failure recovery and verification. Its strongest feature is the emphasis on explaining system behavior and demonstrating correctness through experiments.

The main weakness is that several important correctness properties remain expressed as future design tasks. The current document identifies many of the right questions without yet establishing sufficiently precise answers for independent implementation and verification.

The distinction matters particularly when AI coding agents will implement different components. Two independently generated components could each satisfy a reasonable interpretation of the current plan while producing incompatible results.

### Readiness assessment

| Area | Assessment |
|---|---|
| Overall architectural direction | Sound |
| Component boundaries | Sound with simplification |
| Event identity and correction semantics | Insufficiently specified |
| Kafka delivery and recovery | Correct direction, incomplete operational contract |
| ClickHouse correctness | Viable with an explicit canonicalization strategy |
| PostgreSQL responsibilities | Appropriate |
| TimescaleDB justification | Strong educational case, weak initial operational case |
| VictoriaMetrics justification | Optional |
| Metric semantics | Promising, insufficient for an independent oracle |
| Rust learning strategy | Strong |
| Benchmark design | Good foundation, important fairness gaps |
| Security and reliability | Appropriate intent, incomplete enforcement criteria |
| Four-week feasibility | High scope risk |
| M7 agent architecture | Sensible extension after deterministic system verification |

## 2.2 Major strengths

1. **The plan correctly rejects unsupported end-to-end exactly-once claims.** It recognizes that Kafka delivery guarantees and external database persistence are separate problems.

2. **The processed topic creates a meaningful architectural experiment.** It can demonstrate replayable interfaces, independent consumer groups, downstream failure isolation and schema evolution.

3. **The database roles are generally sensible.** PostgreSQL owns relational metadata, while ClickHouse supports analytical event workloads.

4. **The plan already identifies several subtle analytical hazards.** Weighted ratios, percentile aggregation, late events, ClickHouse deduplication and TimescaleDB retention interactions receive explicit attention.

5. **The learning workflow is well aligned with AI-assisted development.** Independent expected outputs, human explanation, hands-on defect correction and risk-tiered review are valuable requirements.

6. **Single-node limitations and stretch goals are acknowledged.** This reduces the risk of infrastructure complexity overwhelming foundational learning.

## 2.3 Major weaknesses

The most important unresolved problems are:

- The identity of a logical observation across retries, replay, corrections and regeneration.
- The mathematical definition of a correct analytical result.
- The distinction between physical database rows and authoritative logical events.
- The precise meaning of successful persistence and safe offset advancement.
- Recovery when retention, rather than a temporary process failure, removes required input.
- The amount of integration work competing with Rust learning during the four-week schedule.

## 2.4 Central recommendation

Preserve the technology choices and educational objectives. Narrow the initial implementation contract.

The first objective should be to demonstrate that a deterministic dataset can pass through Go, Kafka, Rust and ClickHouse, encounter controlled failures, and still produce independently verified analytical results.

Everything else should build on that evidence.

---

# 3. Review Verdict

## **CHANGES REQUIRED**

The Master Plan is sufficiently mature to continue M0 design work. I would withhold approval to begin M1 against the current baseline.

Two issues directly prevent M0 approval:

| ID | Blocking issue |
|---|---|
| B-01 | Logical event identity, replay and correction semantics are undefined |
| B-02 | The minimum analytical correctness contract is insufficient to construct an independent reference oracle |

These issues affect the generator, Rust domain model, fixtures, parser and reference aggregation introduced in M1. Deferring them would create foundational rework and weaken subsequent verification.

Several other significant decisions can legitimately remain open until M2 or later. These include the final ClickHouse sorting key, specific Kafka client configuration, TimescaleDB compression strategy, benchmark tuning and distributed deployment.

**This verdict does not require resolving every distributed systems decision during M0.** It requires an unambiguous foundation for the first implementation milestone and an approved sequence for resolving later decisions.

---

# 4. Severity-Ranked Findings

## 4.1 Findings register

| ID | Severity | Finding | Required resolution |
|---|---|---|---|
| B-01 | BLOCKING | Logical event identity and correction semantics | M0 |
| B-02 | BLOCKING | Incomplete metric and reference-result contract | M0 |
| H-01 | HIGH | ClickHouse authority and canonicalization are underdefined | Before M2 |
| H-02 | HIGH | Offset handling lacks an executable failure protocol | Before M2 |
| H-03 | HIGH | Retention and replay do not establish a recovery guarantee | Before M2 |
| H-04 | HIGH | Reconciliation can pass despite missing or corrupted observations | M1–M2 |
| H-05 | HIGH | Backpressure and shutdown lack a complete resource model | Before M2 |
| H-06 | HIGH | Benchmark durability and workload equivalence are underdefined | Before M4 |
| H-07 | HIGH | Four-week scope has insufficient integration and learning margin | M0 planning |
| M-01 | MEDIUM | Historical metadata semantics are ambiguous | Before M3 |
| M-02 | MEDIUM | Freshness and completeness can be misrepresented | M2–M3 |
| M-03 | MEDIUM | TimescaleDB introduces avoidable operational duplication | Before M4 |
| M-04 | MEDIUM | Security requirements lack enforceable boundaries | M1–M3 |
| M-05 | MEDIUM | Cross-language schema compatibility requires stronger tests | M1 |
| M-06 | MEDIUM | AI-assisted development needs stronger oracle independence | M0–M1 |
| M-07 | MEDIUM | M7 evaluation contracts cannot yet establish agent reliability | Before M7 |
| L-01 | LOW | Technology inventory risks premature abstraction | Throughout |
| L-02 | LOW | Benchmark archive and reproducibility conventions need definition | Before M4 |

The following findings explain the mechanisms, consequences, remediation and verification requirements.

---

## 4.2 Blocking findings

### B-01 — Logical event identity and correction semantics are undefined

**Severity:** BLOCKING  
**Affected sections:** §4 L49–51, §5 L54–56, §7 L92  
**Milestones:** M0, M1, M2, M4  
**Confidence:** High

The proposal requires stable event IDs without defining what an ID identifies.

Consider the following records.

| Record | Event ID | Observed time | Sent | Lost |
|---|---|---|---:|---:|
| A | E01 | 10:00 | 100 | 2 |
| B | E01 | 10:00 | 100 | 2 |
| C | E01 | 10:00 | 100 | 5 |
| D | E01 | 10:01 | 100 | 5 |

A and B are plausible duplicates. C might be a correction or corruption. D might be a timestamp correction or an identity collision.

The current proposal does not determine the correct outcome.

#### Failure mechanism

Different implementations may choose:

- First arrival wins.
- Last arrival wins.
- Highest revision wins.
- Entire payload equality determines identity.
- Conflicting records are rejected.

These policies produce different answers under replay. Arrival-dependent selection also contradicts permutation invariance.

A new randomly generated event ID on each replay would defeat event-level deduplication entirely.

#### Impact

Incorrect aggregation, irreproducible benchmarks, inconsistent sinks and ambiguous recovery.

#### Recommended remediation

Adopt the following initial contract:

- A logical observation has an immutable identity independent of delivery attempt.
- The generator derives or persists identities deterministically using a dataset namespace and source observation identity.
- Kafka offsets, ingestion timestamps and processing timestamps are provenance, excluded from logical identity.
- Repeating the same identity with an equivalent normalized payload is a duplicate.
- Repeating the same identity with conflicting business content is an integrity error.
- M1 and the initial M2 slice support immutable observations.
- Versioned corrections become a separate extension with an explicit revision contract.

A conflicting identity should invalidate or visibly quarantine the affected result. Silently selecting whichever payload arrived first would preserve an incorrect dependency on arrival order.

#### Required verification

- Replay the same fixture with different batch boundaries and ingestion times.
- Permute conflicting duplicates.
- Verify identical identity sets and equivalent canonical results.
- Verify intentional revision behavior separately when introduced.
- Regenerate a dataset from its manifest and compare logical identities.

**Remaining uncertainty:** Whether corrections are an essential initial learning objective. My recommendation is to defer mutable corrections while preserving their eventual design path.

---

### B-02 — The minimum analytical correctness contract is incomplete

**Severity:** BLOCKING  
**Affected sections:** §4 L49–51, M1 L65–67, §7 L92–94  
**Milestones:** M0, M1  
**Confidence:** High

The document correctly identifies important mathematical issues, but it does not yet define sufficiently precise input semantics and expected outcomes.

#### Counterexample 1 — Weighted packet loss

| Observation | Sent | Lost | Individual loss |
|---|---:|---:|---:|
| A | 1 | 1 | 100% |
| B | 999 | 0 | 0% |

Averaging percentages gives 50%.

The correct packet-level loss is:

\[
\frac{1+0}{1+999}=0.001=0.1\%
\]

The plan already recognizes weighting. The missing contract concerns whether observations represent independent interval counts, cumulative counters, overlapping intervals or deltas.

Summing cumulative observations would still produce an incorrect result even when the ratio formula is implemented correctly.

#### Counterexample 2 — Availability

During a 60-minute window, monitoring observes:

- 45 minutes available.
- 5 minutes unavailable.
- 10 minutes missing.

Possible answers include:

- 90% availability over known time.
- 75% availability over scheduled time, treating missing time as unavailable.
- An unavailable result because coverage is incomplete.

Each answers a different product question.

#### Counterexample 3 — Counter resets and wraparound

An integer counter changes from 250 to 5.

For an 8-bit counter, a single wrap produces a delta of 11. A reset followed by five observations produces a different interpretation.

The two measurements alone cannot establish which occurred.

#### Counterexample 4 — Percentile aggregation

A population of 100 observations at 1 ms and a second population containing one observation at 1,000 ms yield individual P95 values of 1 ms and 1,000 ms.

Their average is 500.5 ms. The combined nearest-rank P95 remains 1 ms.

Precomputed quantiles generally cannot be combined into a correct population quantile. [Prometheus histograms and summaries](https://prometheus.io/docs/practices/histograms/)

#### Impact

An implementation could satisfy the current invariants while calculating materially incorrect network KPIs.

#### Recommended remediation

Approve a minimum metric contract before M1. Define a narrow supported subset with exact semantics, illustrated in §5.4.

Unsupported metric types should be explicitly deferred.

#### Required verification

An independent reviewer must be able to calculate expected results using only the contract and fixture, without examining the production implementation.

**Remaining uncertainty:** The intended availability definition, sampling model and desired treatment of partially observed windows require owner decisions.

---

## 4.3 High-severity findings

### H-01 — ClickHouse authority requires an explicit canonicalization strategy

**Severity:** HIGH  
**Affected sections:** §2 L37–43, §5 L56, M2 L69–71  
**Milestones:** M2, M4  
**Confidence:** High

The proposal correctly warns about ClickHouse uniqueness. The remaining architectural question concerns which representation is authoritative.

ClickHouse permits duplicate primary-key values. `ReplacingMergeTree` resolves duplicates using its sorting key during merges, whose timing is unpredictable. Query-time resolution may therefore be necessary. [MergeTree documentation](https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/mergetree), [ReplacingMergeTree documentation](https://clickhouse.com/docs/reference/engines/table-engines/mergetree-family/replacingmergetree)

#### Failure mechanism

Suppose an observation contributing 100 bytes is inserted twice after an offset commit failure.

An incremental materialized view sums both inserts and records 200 bytes. A later source-table merge removes the duplicate, but the existing materialized aggregate retains the excess contribution.

Incremental materialized views process inserted blocks. Subsequent source deduplication does not automatically reverse those calculations. [ClickHouse incremental materialized views](https://clickhouse.com/docs/concepts/features/materialized-views/incremental-materialized-view)

#### Impact

Raw queries, dashboards and aggregate queries may disagree indefinitely.

#### Recommended remediation

For M2:

1. Preserve an append-only physical representation of normalized events.
2. Establish one documented canonical query interface.
3. Detect payload conflicts before accepting a canonical result.
4. Calculate analytics from canonical observations.
5. Defer incremental materialized aggregates until their duplicate and correction behavior is demonstrated.

Treat insert deduplication as an optimization. Its protection depends on configuration, block identity and finite deduplication history. [ClickHouse insert deduplication](https://clickhouse.com/docs/concepts/features/operations/insert/deduplicating-inserts-on-retries)

#### Required verification

Compare canonical results immediately after duplicate insertion, after replay with different batch boundaries, and following background merges. Include a deliberately incorrect incremental aggregate as a negative control.

**Remaining uncertainty:** The cost of query-time canonicalization at larger scales requires measurement.

---

### H-02 — Offset handling lacks an executable failure protocol

**Severity:** HIGH  
**Affected sections:** §5 L54–58, M2 L69–71, M5 L83  
**Milestones:** M2, M5  
**Confidence:** High

The plan states the correct principle of committing only safely handled records. Implementation requires a more precise protocol.

#### Failure mechanism

For a single partition:

| Offset | Processing state |
|---:|---|
| 100 | Persisted |
| 101 | Pending |
| 102 | Persisted |

Committing offset 103 can permanently skip record 101.

The Rust `rdkafka` documentation explicitly warns that committing a message also commits lower offsets in the same partition. Asynchronous commit mode can return after local enqueueing, before the broker confirms success. [Rust consumer API](https://docs.rs/rdkafka/latest/rdkafka/consumer/trait.Consumer.html), [CommitMode](https://docs.rs/rdkafka/latest/rdkafka/consumer/enum.CommitMode.html)

Automatic offset storage and commit defaults are another risk. The underlying client documents automatic offset storage, poll interval constraints and reset behavior. [librdkafka configuration](https://docs.confluent.io/platform/current/clients/librdkafka/html/md_CONFIGURATION.html)

#### Impact

Silent event loss, replay gaps, stale commits and incorrect recovery after consumer reassignment.

#### Recommended remediation

Start with serial processing per partition and bounded concurrency across partitions.

Maintain a safe commit position for each partition assignment. Advance it only after every earlier delivered record has reached a defined terminal outcome.

Track delivered order rather than assuming offsets are numerically consecutive. Kafka offsets can contain gaps. [Kafka consumer position semantics](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

Define:

- Manual offset management.
- Successful producer delivery confirmation.
- Successful database persistence confirmation.
- Durable invalid-record disposition.
- Commit error handling.
- Assignment revocation and stale completion handling.
- Shutdown deadlines.

The complete failure matrix appears in §5.5.

#### Required verification

Inject failures between each persistence, publish and commit transition. Capture committed positions and compare persisted identities with the independent oracle.

**Remaining uncertainty:** Exact consumer-group protocol and client behavior must be checked against pinned versions.

---

### H-03 — Retention and replay do not establish a recovery guarantee

**Severity:** HIGH  
**Affected sections:** §2 L32–43, §5 L58, M5 L83  
**Milestones:** M2, M5  
**Confidence:** High

The plan acknowledges finite retention without specifying the failure boundary it must support.

Kafka retention can be constrained by both time and partition-level size. Consumer group offsets have separate expiration behavior. [Kafka topic configuration](https://kafka.apache.org/41/configuration/topic-configs/), [Kafka broker configuration](https://kafka.apache.org/41/configuration/broker-configs/)

#### Failure mechanism

- The ClickHouse sink stops.
- Processing continues.
- The processed topic removes unread records.
- The sink restarts with an offset below the earliest available offset.
- An automatic reset resumes consumption from available data.

The sink becomes healthy while a historical gap remains.

#### Impact

Undetected data loss and misleading recovery demonstrations.

#### Recommended remediation

Define separately:

- Maximum supported outage.
- Maximum catch-up time.
- Recovery source for each stage.
- Retention headroom.
- Disk budget.
- Behavior when recovery is impossible.

For sustained input rate \(R\), outage duration \(D\), and recovery processing rate \(C\):

\[
Backlog = R \times D
\]

\[
CatchupTime = \frac{R \times D}{C-R}, \quad C>R
\]

If recovery capacity does not exceed incoming traffic, the backlog cannot converge.

Use these relationships to establish a conservative recovery budget, then validate it experimentally.

Require explicit detection of missing offsets. An unrecoverable gap must be reported and reconciled through a controlled fixture rebuild or another retained source.

#### Required verification

Force expiry of unread records and, separately, consumer group offsets. Verify that neither condition silently produces a complete or healthy dataset.

**Remaining uncertainty:** Actual ingestion rates, recovery capacity and encoded record sizes are unknown.

---

### H-04 — Reconciliation can pass despite missing or corrupted events

**Severity:** HIGH  
**Affected sections:** M2 L71, §7 L92–94  
**Milestones:** M1, M2  
**Confidence:** High

Counts and aggregate totals are necessary but insufficient.

#### Counterexample

| Dataset | IDs | Total bytes |
|---|---|---:|
| Expected | A, B | 200 |
| Actual | A, C | 200 |

Both datasets contain two unique IDs and 200 bytes. Reconciliation based on those measures passes despite losing B and introducing C.

#### Recommended remediation

For deterministic test datasets, compare:

- Expected and actual accepted identity sets.
- Missing and unexpected identities.
- Normalized business payloads by identity.
- Duplicate multiplicity at physical stages.
- Rejected records by expected reason.
- Exact grouped results and relevant window boundaries.

Maintain a fixture manifest independent of the consumer implementation.

Reconcile transport deliveries separately from logical observations. Retries legitimately change physical delivery counts.

#### Required verification

Introduce a deliberately missing record replaced by another record of equal weight. The verification system must fail and identify the discrepancy.

**Remaining uncertainty:** Exact reconciliation at the optional 100M scale may require partitioned or external comparison techniques. This does not affect the initial fixtures.

---

### H-05 — Bounded channels alone do not establish bounded resource consumption

**Severity:** HIGH  
**Affected sections:** §5 L58, M2 L70, M5 L82–83  
**Milestones:** M2, M5  
**Confidence:** High

Resource consumption spans more than application queues.

Relevant memory consumers include:

- Kafka fetch buffers.
- Borrowed Kafka messages.
- Owned copies.
- Decoded payloads.
- Pending producer deliveries.
- In-flight database batches.
- Retry buffers.
- Task queues.
- Aggregation state.
- Logging and metrics buffers.

The Rust Kafka client documents that retaining borrowed messages can exhaust its consumer buffer. Converting messages to owned values incurs allocation costs. [BorrowedMessage documentation](https://docs.rs/rdkafka/latest/rdkafka/message/struct.BorrowedMessage.html)

Tokio also emphasizes bounding implicit concurrency, including work accumulated outside explicit queues. [Tokio bounded channels and backpressure](https://tokio.rs/tokio/tutorial/channels)

#### Failure mechanism

A slow sink fills a bounded channel. The consumer continues creating tasks waiting to send into it, or stops polling long enough to trigger reassignment.

The channel remains bounded while memory grows or ownership repeatedly changes.

#### Recommended remediation

Establish limits on:

- Individual record sizes.
- Buffered bytes and record counts.
- Active tasks.
- In-flight batches.
- Outstanding producer requests.
- Retry attempts and cumulative retry time.
- Shutdown drain duration.

Pause affected partitions before downstream capacity is exhausted. Maintain required consumer servicing during backpressure.

When retries are exhausted, stop advancing the affected partition and expose the failure.

#### Required verification

Sustain an unavailable database, oversized valid records and burst traffic. Demonstrate bounded queues, stable resource behavior, continued consumer-group correctness and eventual reconciliation.

**Remaining uncertainty:** Limits should come from measured memory profiles and the approved local resource budget.

---

### H-06 — Benchmark durability and workload equivalence are underdefined

**Severity:** HIGH  
**Affected sections:** M4 L77–79, §7 L96  
**Milestones:** M4  
**Confidence:** High

The proposed comparison is directionally good. Its validity depends on precisely defining equivalent work.

PostgreSQL asynchronous commit can acknowledge transactions before local WAL synchronization. ClickHouse asynchronous insertion can acknowledge buffered data before persistence when configured accordingly. ClickHouse filesystem durability also depends on insert settings and the failure model. [PostgreSQL WAL settings](https://www.postgresql.org/docs/current/runtime-config-wal.html), [ClickHouse asynchronous inserts](https://clickhouse.com/docs/concepts/features/operations/insert/asyncinserts), [ClickHouse transactional guarantees](https://clickhouse.com/docs/concepts/features/operations/insert/transactions)

#### Failure mechanism

One database acknowledges buffered writes while another waits for durable storage. The former appears faster even though the observed guarantees differ.

Similarly, comparing a precomputed ClickHouse aggregate with an unindexed raw PostgreSQL query measures multiple design differences simultaneously.

#### Recommended remediation

Declare the failure model and comparison class before each experiment.

Distinguish:

- Accepted writes.
- Confirmed persisted writes.
- Canonically queryable observations.
- Current rollups.
- Crash-recoverable observations.

Run separate raw, canonical and pre-aggregated experiments. Include deduplication and refresh costs in the relevant experiment.

#### Required verification

Reject benchmark comparisons when the result sets, durability contracts, query semantics or measured lifecycle stages differ materially.

**Remaining uncertainty:** Strict power-loss equivalence may be impractical to demonstrate locally. Limit conclusions to the tested failure model.

---

### H-07 — Four-week scope has insufficient margin

**Severity:** HIGH  
**Affected sections:** §1 L7–9, §6 L61–83  
**Milestones:** M0–M5  
**Confidence:** High for schedule risk, medium for effort estimate

The proposed milestone estimates total:

| Milestone | Learning days |
|---|---:|
| M0 | 1–2 |
| M1 | 3–5 |
| M2 | 4–5 |
| M3 | 2–3 |
| M4 | 4–5 |
| M5 | 3–5 |
| **Total** | **17–25** |

A four-week plan with five learning days per week provides approximately 20 days.

The midpoint already exceeds that budget before accounting for integration failures, version incompatibilities, benchmark reruns, independent reviews and Rust learning exercises.

#### Impact

The likely failure mode is rushed correctness verification or superficial technology coverage.

#### Recommended remediation

Use four weeks as a delivery window for a verified core pipeline and an initial comparative experiment.

Retain the complete M0–M5 roadmap, with explicit continuation if benchmark or reliability work exceeds the timebox.

Move minimal reliability verification into M2. Defer optional live sinks and extensive dashboard work first.

#### Required verification

Maintain a milestone evidence review and record owner learning time separately from AI-generated implementation time.

**Remaining uncertainty:** Daily available learning hours and existing Kafka/ClickHouse familiarity are unknown.

---

## 4.4 Medium-severity findings

### M-01 — Historical metadata semantics are ambiguous

**Affected sections:** §2 L25–43, §4 L49, M3 L73–75  
**Milestone:** M3  
**Confidence:** High

A node changes from region A to region B. A historical query joins old events to the current registry and attributes all past traffic to B.

The current plan includes region in the event and separately makes PostgreSQL authoritative for metadata. It must determine which value governs historical grouping.

**Recommendation:** Initially preserve observed dimensions in immutable events. Treat PostgreSQL as the current metadata owner. Label current-metadata queries separately. Introduce effective-dated metadata only when a specific historical question requires it.

**Verification:** Rename and relocate a node after ingestion. Historical event-based summaries must remain stable.

**Uncertainty:** Whether retrospective reclassification is a desired feature.

---

### M-02 — Freshness and completeness can be misrepresented

**Affected sections:** §2 L43, M3 L75, M5 L82  
**Milestones:** M2, M3, M5  
**Confidence:** High

A maximum observed timestamp can look current while an entire partition is stalled. Historical synthetic replay can also make a healthy system appear years behind.

**Recommendation:** Expose separate measurements for processing delay, observed event time, partition lag, reconciliation completeness and aggregate refresh status.

For finite synthetic runs, use a manifest and known completion boundary. For live streams, define an explicit watermark or completeness policy.

**Verification:** Stall one partition while continuing others. Replay a historical fixture at high speed. Confirm that health, freshness and coverage remain distinguishable.

**Uncertainty:** The desired live-stream lateness policy remains open.

---

### M-03 — TimescaleDB may duplicate operational responsibilities

**Affected sections:** §2 L39–43, M4 L77–79  
**Milestone:** M4  
**Confidence:** High

An operational TimescaleDB sink adds separate ingestion, deduplication, historical correction, retention and reconciliation behavior.

Unique indexes on hypertables must include their partition dimensions. Historical inserts into already materialized buckets require refresh, and refreshing ranges whose raw data has been removed can erase previously retained aggregate results. [TimescaleDB unique indexes](https://www.tigerdata.com/docs/build/performance-optimization/hypertables-and-unique-indexes), [Real-time aggregates](https://www.tigerdata.com/docs/learn/continuous-aggregates/real-time-aggregates), [Retention and continuous aggregates](https://www.tigerdata.com/docs/build/continuous-aggregates/drop-data)

**Recommendation:** Keep TimescaleDB as a first-class comparative experiment. Require demonstrated workload value before adding a permanently running independent sink.

**Verification:** Reproduce late arrival, refresh, raw removal and subsequent refresh over historical ranges.

**Uncertainty:** Whether TimescaleDB materially improves a representative recent-window workload.

---

### M-04 — Security requirements lack enforceable boundaries

**Affected sections:** §5 L58, M3 L74–75, §8 L99  
**Milestones:** M1–M3  
**Confidence:** High

Local development and synthetic data reduce exposure. They do not eliminate accidental public port publishing, resource exhaustion or excessive database permissions.

Docker documents that publishing a port can expose it outside the host unless an appropriate binding is specified. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

**Recommendation:**

- Keep internal dependencies on private container networks.
- Explicitly constrain necessary host bindings.
- Separate database migration, ingestion and query permissions.
- Enforce query range, response size, execution time, concurrency and scan limits.
- Validate input size before expensive parsing.
- Prevent payloads and secrets from entering logs or quarantine records unnecessarily.

A response row limit alone cannot bound the amount of data scanned. [OWASP API resource consumption guidance](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/)

**Verification:** Inspect effective network bindings, test restricted database identities, submit oversized inputs and expensive permitted query shapes, and verify sanitization.

**Uncertainty:** Full authentication requirements depend on the eventual local access model.

---

### M-05 — Cross-language schema compatibility requires explicit negative tests

**Affected sections:** §3 L46, §4 L49  
**Milestone:** M1  
**Confidence:** High

JSON parsing behavior can differ across libraries and versions. Go's documented JSON implementations differ in their treatment of duplicate object names and invalid UTF-8. JSON interoperability also has practical integer precision limits. [Go JSON documentation](https://pkg.go.dev/encoding/json), [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html)

**Recommendation:** Specify duplicate-field rejection, unknown-field handling, nullability, timestamp precision, numeric bounds, accepted versions and canonical units.

Avoid converting large integer counters through floating-point intermediaries.

**Verification:** Execute a shared cross-language fixture corpus containing duplicate names, missing fields, explicit nulls, invalid byte sequences, large integers and timestamps around precision boundaries.

**Uncertainty:** Some compatibility decisions depend on the selected Go and Rust parsing libraries.

---

### M-06 — AI-assisted development needs stronger oracle independence

**Affected sections:** M1 L67, §7 L94, §8 L101  
**Milestones:** M0, M1 onward  
**Confidence:** High

An AI agent generating implementation and expected outputs using the same reasoning can reproduce the same defect twice.

The plan already requires independent expected results. The missing element is a verification process demonstrating that independence.

**Recommendation:** Require a small manually calculated fixture set, a separately derived reference implementation for larger cases, and owner-controlled hidden cases. Changes to reference outputs should require a documented semantic reason.

**Verification:** Introduce representative incorrect behaviors in controlled verification exercises and demonstrate that the suite detects them.

**Uncertainty:** The exact ownership of hidden cases and independent reference calculations requires agreement.

---

### M-07 — M7 agent evaluation needs deterministic tool-level contracts

**Affected sections:** M7 L88–89  
**Milestone:** M7  
**Confidence:** High

An agent may calculate a plausible answer using stale data, select the wrong time interval, or interpret telemetry text as instructions.

Read-only access reduces the risk of modification but does not prevent information disclosure, excessive resource use or misleading analysis.

**Recommendation:** Evaluate the deterministic tools separately from agent reasoning. Enforce authorization, argument bounds, freshness handling and output validation at the tool boundary. [MCP tool specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [OWASP prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

**Verification:** Use withheld cases covering incorrect time ranges, injected instructions, missing telemetry, contradictory evidence and unsupported causal explanations.

**Uncertainty:** Model, inference settings and evaluation thresholds should be selected during M7.

---

## 4.5 Low-severity findings

| ID | Affected sections and milestone | Mechanism and impact | Recommendation and verification | Confidence and uncertainty |
|---|---|---|---|---|
| L-01 | §3 L46, §8 L99, throughout | A long technology inventory can encourage unnecessary generic interfaces and service boundaries. | Introduce an abstraction when a second implementation or measured need exists. Review each significant dependency against its learning objective. | High. Exact abstractions depend on implementation evidence. |
| L-02 | §7 L96, M4 | Archived results without dataset, environment and query provenance become difficult to reproduce. | Require experiment identifiers, input fingerprints, version manifests, workload definitions and raw result files. Repeat one archived experiment from its manifest. | High. Archive format can wait until M4. |

---

# 5. Recommended Architecture Changes

## 5.1 Smallest meaningful vertical slice

I recommend retaining both Kafka topics in the completed M2 slice while introducing them incrementally.

```text
Deterministic fixture manifest
          |
Go simulator / producer
          |
Kafka raw topic
          |
Rust validation and normalization
          |----------------> Sanitized invalid-event topic
          |
Kafka processed topic
          |
Rust ClickHouse sink
          |
Append-only normalized observations
          |
Canonical analytical queries
          |
Independent result reconciliation
```

During development, establish the Rust file-based implementation first. Then validate a simpler Kafka-to-ClickHouse path before completing the two-topic handoff.

The first accepted end-to-end slice requires:

- One deterministic producer.
- One broker.
- One Rust processor.
- One Rust sink.
- One ClickHouse instance.
- One canonical analytical interface.
- A small set of independently verified queries.
- Failure and replay evidence.

It does not require a query API, PostgreSQL registry, TimescaleDB sink, Grafana or an AI agent.

### Architecture alternatives

| Alternative | Advantages | Disadvantages | Complexity | Educational value |
|---|---|---|---|---|
| File → Rust → ClickHouse | Fastest path to analytical validation | Omits delivery behavior | Low | Strong Rust and database foundation |
| Go → Kafka → Rust → ClickHouse | Simple end-to-end delivery | Processing and storage failures are coupled | Moderate | Strong first distributed experiment |
| Two Kafka topics with independent sink | Replayable normalized contract and independent recovery | Additional acknowledgment boundary, storage and operational overhead | Moderate–high | Strongest fit for core objectives |
| Multiple live database sinks immediately | Demonstrates heterogeneous consumers | Multiplies correctness and maintenance work | High | Limited incremental value initially |
| Transactional stream processing from inception | Demonstrates Kafka transaction semantics | Introduces coordination before baseline behavior is understood | High | Valuable later experiment |

**Recommended direction:** Progress through the first three alternatives. Retain the third as the initial target architecture.

---

## 5.2 Component responsibilities and ownership

| Component | Owns | Excludes |
|---|---|---|
| Go simulator | Deterministic generation, source identity, injection schedule | Analytical reference truth derived from production code |
| Rust domain layer | Validation, normalization, typed observations, pure calculations | Kafka and database lifecycle |
| Rust processor | Kafka consumption, transformation, publication, provenance | Database-specific aggregation policy |
| Rust sink | Persistence, batching, retries, safe offset advancement | Reinterpreting metric semantics |
| ClickHouse | Normalized observation history and canonical analytics | Current business configuration |
| PostgreSQL | Device registry, configuration, relational constraints | Duplicated authoritative telemetry |
| Go query API | Bounded requests, query orchestration, response semantics | Independent reimplementation of KPI formulas |
| TimescaleDB | Comparative time-series and rollup experiments | Mandatory core dependency |
| VictoriaMetrics | Operational time series and selected bounded KPIs | Canonical event history |

Separate commands within a monorepo are adequate. A separate service for every logical responsibility would add deployment and integration work without sufficient initial benefit.

### Source-of-truth hierarchy

The term *authoritative* should be qualified by purpose.

| Purpose | Authority |
|---|---|
| Expected synthetic observations | Immutable fixture manifest and independent expected results |
| Replay of original transport input | Raw Kafka topic within retention, then retained fixtures |
| Replay of normalized observations | Processed topic within retention |
| Historical analytical answers | Canonical ClickHouse representation |
| Current metadata | PostgreSQL |
| Derived rollups | Rebuildable projections with explicit freshness |
| Operational health | Monitoring measurements |

A processed topic containing duplicate deliveries cannot, by itself, establish unique logical event truth.

---

## 5.3 Kafka partitioning and ordering

Adopt the following baseline:

- Stable device-level routing where per-device order matters.
- Explicit key serialization and partition selection behavior.
- Fixed partition counts during each correctness experiment.
- Independent consumer groups for independent sinks.
- Serial handling within each partition initially.
- Multiple partitions in integration tests to exercise reassignment.
- No assumed global ordering.

Kafka preserves record order within a topic-partition. Increasing partition counts can alter hash-based routing for existing keys. [Kafka introduction](https://kafka.apache.org/41/getting-started/introduction/), [Kafka partition management](https://kafka.apache.org/41/operations/basic-kafka-operations/)

Consequently, a stable key alone does not establish historical per-device ordering across partition-count changes.

The Go producer and Rust processor should use documented routing rules. If physical partition alignment between topics is unnecessary, avoid making it a requirement.

Avoid mutable per-device counter state in the first streaming processor. Ordered reconstruction and counter interpretation can initially remain batch operations.

---

## 5.4 Recommended minimum telemetry contract

The following is a proposed starting contract requiring owner approval. It deliberately limits the first implementation.

| Concept | Proposed M1 behavior |
|---|---|
| Dataset | Deterministic manifest, generator version, seed, fixed starting time |
| Event identity | Immutable source observation identity within dataset namespace |
| Observation type | Explicit interval counts and individual latency samples |
| Time | UTC, declared precision, half-open windows |
| Temporal attribution | One explicitly declared observation timestamp determines the bucket |
| Ingestion time | Provenance, excluded from business equality |
| Duplicate | Equivalent normalized observation with the same identity |
| Conflict | Same identity with different business content |
| Packet loss | Sum of lost packets divided by sum of sent packets |
| Packet bounds | Nonnegative counts and lost no greater than sent |
| Latency mean | Total latency divided by sample count |
| Percentiles | Exact nearest-rank calculation over individual samples |
| Zero denominator | Unavailable, never silently zero |
| Empty window | Explicit no-data status |
| Partial window | Coverage or partial status included |
| Overflow | Checked arithmetic and explicit failure |
| Replay | Identical canonical logical result |
| Corrections | Deferred beyond the immutable baseline |
| Cumulative counters | Separate extension with documented state semantics |
| Availability | Deferred until observation coverage semantics are approved |

### Time-window caveat

An observation representing an interval from 10:00:30 to 10:01:30 crosses a one-minute boundary.

Assigning it to a single bucket is a valid simplified model if declared. Splitting the counts evenly assumes uniform traffic, which the observation does not establish.

For the first fixture set, align interval observations with reference bucket boundaries or explicitly define the attribution approximation.

### Numeric precision

Use integer counts and integer base units wherever practical. Preserve numerator and denominator through rollups. Define rounding only at presentation boundaries.

For exact percentiles, specify rank selection and empty-population behavior. Introduce approximate distributions later with measured error against the exact reference.

### Counter extension

Before supporting cumulative counters, specify:

- Counter width.
- Source restart or epoch identity.
- Equal-timestamp tie-breaking.
- Maximum plausible delta.
- Missing predecessor behavior.
- Reset and wraparound classification.
- Out-of-order reconstruction.
- Treatment of ambiguous transitions.

A late counter sample may change both its preceding and following deltas. A correction policy that updates only one window can therefore leave historical results incorrect.

---

## 5.5 Delivery and recovery protocol

### What Kafka provides and what remains external

| Guarantee | Kafka contribution | Application or storage responsibility |
|---|---|---|
| Ordering | Ordered partition log | Correct keys and ordered execution where needed |
| Replay | Retained records and positions | Retention budget, reconstruction and gap detection |
| Producer retry protection | Idempotent producer support | Stable logical identity across restarts and replay |
| Kafka-to-Kafka atomicity | Transactional output and consumed offsets | Correct transaction lifecycle and consumer isolation |
| External database persistence | No automatic atomic database commit | Idempotent or canonical storage behavior |
| Analytical correctness | None | Metric semantics, deduplication and verification |

Kafka transactions can atomically coordinate Kafka output and consumed offsets. External destinations still require separate cooperation or recovery design. [Apache Kafka delivery semantics](https://kafka.apache.org/41/design/design/)

For a single broker, acknowledgment by all in-sync replicas can still mean acknowledgment by a single replica. The experiment cannot establish replicated availability. [Kafka producer configuration](https://kafka.apache.org/41/configuration/producer-configs/)

### Required failure behavior

| Failure | Correct behavior | Evidence |
|---|---|---|
| Processor publishes output and crashes before raw commit | Raw record replays, processed duplicates permitted, logical result unchanged | Raw committed position, processed identities, canonical result |
| Producer receives an ambiguous delivery outcome | Do not assume failure or success. Retry under the declared policy using stable identity | Delivery reports and duplicate reconciliation |
| Sink writes successfully and fails to commit | Sink replays persisted data safely | Physical duplicate evidence or verified insert suppression, canonical equality |
| Batch partially persists | Commit only the safe per-partition prefix. Retry unresolved input | Persisted identities and commit history |
| Database times out after receiving data | Treat outcome as ambiguous and retry safely | Simulated lost response and reconciliation |
| Consumer rebalance occurs during writes | Fence stale offset advancement, tolerate outstanding writes, recover through replay | Assignment history and commit evidence |
| Database becomes unavailable | Bounded buffering, affected partitions paused, no premature commit | Memory, queue, lag and offset measurements |
| Invalid record cannot reach quarantine | Preserve source position until the declared disposition succeeds | Quarantine outage evidence |
| Graceful termination begins | Stop admitting work, drain within deadline, commit confirmed work, replay remainder | Shutdown trace and restart comparison |
| Retention removes unread input | Raise an explicit recovery gap and block complete-result claims | Earliest available position, expected position and recovery report |

### Partial batch persistence

ClickHouse documents transactional behavior at specific insertion boundaries. An insert spanning multiple partitions can be transactional independently within each partition. [ClickHouse transactional insert behavior](https://clickhouse.com/docs/concepts/features/operations/insert/transactions)

The application must avoid assuming atomicity across arbitrary batches, partitions, separate requests or timeouts.

For the initial sink:

- Prefer synchronous confirmed insertion.
- Avoid acknowledgment immediately after asynchronous buffering.
- Keep one outstanding batch per source partition initially.
- Retry ambiguous outcomes through the selected canonicalization strategy.
- Treat deterministic validation errors differently from infrastructure failures.

### Invalid-event handling

Use a bounded, sanitized quarantine record containing sufficient diagnostic context:

- Source topic and partition.
- Source offset.
- Schema version when available.
- Stable reason category.
- Safe correlation information.
- Processing version.

Do not send every infrastructure failure to a dead-letter topic. Temporary database unavailability is a retry and recovery problem.

Unknown required schema versions deserve explicit operational treatment. A sudden surge may indicate producer incompatibility requiring intervention.

---

## 5.6 Storage-specific deduplication

### ClickHouse

**Recommended initial strategy:** Append-only normalized observations with a canonical query layer.

| Strategy | Benefit | Limitation | Required experiment |
|---|---|---|---|
| Insert block or token deduplication | Reduces identical retry writes | Finite history, configuration and batch identity dependence | Replay with changed batches and expired deduplication history |
| `ReplacingMergeTree` | Useful eventual replacement model | Sorting-key requirements, merge timing and query cost | Query before and after merges |
| Query-time canonicalization | Explicit, testable logical semantics | Additional CPU and memory | Measure canonical query cost across dataset sizes |
| Controlled canonical rebuild | Strong auditability for corrections and rollups | Additional storage and orchestration | Rebuild and compare complete results |

For immutable events, verify that each logical identity maps to one distinct canonical business payload before using it in analytics.

For later versioned corrections, define a monotonically ordered revision and reject conflicting payloads at the same revision. Avoid arrival-time-based resolution.

A correction changing event time or region creates an additional hazard. Filtering to one date or region before selecting the latest revision can resurrect an obsolete record. Either make those dimensions immutable or resolve affected revisions across the necessary historical scope before filtering.

### ClickHouse sorting and partitioning

There is insufficient workload evidence to approve a final sorting key.

Candidate experiments should compare:

- Device-first ordering for device and time-range queries.
- Time-first ordering for broad interval scans.
- Region and time-oriented ordering for regional analysis.

The event identity should remain available for canonicalization.

Avoid high-cardinality physical partitioning by device. Start with no explicit time partitioning for small fixtures or coarse time partitions where lifecycle management requires them. ClickHouse recommends considering filter selectivity for sorting and keeping partition cardinality low. [Choosing a primary key](https://clickhouse.com/docs/concepts/best-practices/choosing-a-primary-key), [Choosing partitioning keys](https://clickhouse.com/docs/concepts/best-practices/partitioning-keys)

Measure scanned rows, bytes, active parts, merge activity, insertion cost and compression.

### PostgreSQL

For the unpartitioned benchmark baseline:

- Enforce uniqueness on immutable logical identity.
- Use transactional batch persistence.
- Separate equivalent duplicates from conflicting payloads.
- Deduplicate conflicting candidates within one input batch before applying updates.

PostgreSQL documents that one `ON CONFLICT DO UPDATE` statement cannot affect a target row multiple times. [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html)

A simple conflict-ignore policy can hide integrity errors when the same identity carries different content.

For partitioned PostgreSQL, unique constraints must include all partition-key columns. [PostgreSQL partitioning restrictions](https://www.postgresql.org/docs/18/ddl-partitioning.html)

If event time can change, uniqueness on identity and timestamp does not provide global identity uniqueness. Either make timestamp immutable or introduce a separately justified identity registry within the same database transaction.

### TimescaleDB

For raw hypertable experiments:

- Include required partition dimensions in uniqueness constraints.
- Ensure timestamp immutability if timestamps participate in identity enforcement.
- Test conflicting duplicate payloads and cross-chunk behavior.

For rollup-only experiments:

- Persist sufficient statistics, including sums and denominators.
- Prefer deterministic bucket replacement from canonical inputs.
- Avoid additive updates that can double-count replay.
- Protect retained historical buckets from refreshes that no longer have supporting raw data.
- Mark stale materializations explicitly.

### VictoriaMetrics

Keep operational metrics separate from event-level deduplication.

VictoriaMetrics supports sample deduplication by time-series interval, including specific behavior for competing samples. This does not establish observation-level identity or correction semantics. [VictoriaMetrics single-node documentation](https://docs.victoriametrics.com/victoriametrics/single-server-victoriametrics/)

Do not add `event_id`, arbitrary timestamps or unbounded identifiers as metric labels.

Use deduplicated analytical outputs for business KPI gauges. Label processing-attempt counters accurately so retries remain visible.

---

## 5.7 Reliability, observability and operational design

### Monitoring should begin in M2

Waiting until M5 to introduce basic instrumentation makes M2 recovery behavior difficult to establish.

| Measurement | Diagnostic purpose |
|---|---|
| Input and output attempts | Throughput and retry visibility |
| Accepted logical observations | Reconciliation |
| Invalid inputs by bounded reason | Contract failures |
| Committed position and lag per partition | Consumer progress |
| Oldest pending work age | Recovery risk |
| Batch size and duration | Storage performance |
| Queue occupancy and buffered bytes | Backpressure |
| Retry and commit failures | Delivery ambiguity |
| Canonical duplicate count | Analytical safety |
| Last successful persistence time | Sink health |
| Rollup refresh time and coverage | Derived-data freshness |
| CPU, RSS and disk consumption | Resource safety |
| Query latency and scanned volume | Query efficiency |

Prometheus recommends controlling label cardinality and exporting timestamps for time-based health measurements. [Prometheus instrumentation guidance](https://prometheus.io/docs/practices/instrumentation/)

### Health semantics

Distinguish:

- **Liveness** — the process remains capable of executing.
- **Readiness** — the component can perform its intended work.
- **Freshness** — data meets a declared timeliness condition.
- **Completeness** — the required input range has been accounted for.
- **Degraded state** — some functions remain available with known limitations.

An unavailable optional TimescaleDB sink should not make the core ClickHouse pipeline unavailable.

A responsive API serving stale results must report stale status.

### Minimum runbooks

By M5, document:

1. Consumer lag growth and retention risk.
2. Database unavailability.
3. Ambiguous writes and duplicate replay.
4. Invalid-event surge.
5. Offset disappearance or retention gap.
6. Disk pressure and excessive ClickHouse parts.
7. Historical rollup correction.
8. Controlled fixture rebuild.
9. Graceful shutdown and restart.

Each runbook should include diagnosis, safe actions, expected observations and reconciliation criteria.

---

## 5.8 Rust learning and implementation strategy

The proposed Rust responsibilities are appropriate. Rust owns the computational and asynchronous portions where its language characteristics are directly observable.

### Recommended progression

| Learning stage | Rust concept | NetworkPulse exercise | Go comparison |
|---|---|---|---|
| M1 parsing | Borrowing and ownership | Parse temporary input and construct validated owned values | Strings, byte slices and garbage collection |
| M1 validation | `Result`, `Option`, enums | Distinguish missing data, invalid observations and system errors | Multiple return values and explicit error checks |
| M1 aggregation | Iterators, modules and types | Implement weighted aggregation with checked arithmetic | Loops, structs and package boundaries |
| M1 testing | Traits and deterministic functions | Introduce a narrow abstraction only when multiple behaviors require it | Structural interfaces |
| M2 consumption | Lifetimes and allocation | Compare borrowing Kafka messages with owning queued data | Buffer ownership and copying |
| M2 pipeline | Tokio tasks and channels | Build bounded partition processing | Goroutines and channels |
| M2 recovery | Cancellation and synchronization | Drain work safely during reassignment and shutdown | Context cancellation and coordination |
| M4 performance | Profiling and memory layout | Measure parsing, allocation and batch costs | Go allocation profiles and GC behavior |

The Rust ownership material provides an appropriate conceptual starting point for the borrowing exercises. [Rust Book, references and borrowing](https://doc.rust-lang.org/book/ch04-02-references-and-borrowing.html)

### Design recommendation

Keep the initial Rust engine logically separated into:

- Domain values and validation.
- Pure analytical calculations.
- Input and output adapters.
- Kafka lifecycle management.
- Storage persistence.
- Operational instrumentation.

These may remain modules and commands within one Rust workspace.

Defer:

- Rayon parallel processing.
- Custom allocators.
- Unsafe optimizations.
- Lock-free structures.
- Complex generic repository layers.
- Aggressive zero-copy designs.
- Multiple asynchronous frameworks.

Introduce an optimization only after profiling identifies a relevant bottleneck and an experiment can establish its effect.

### Learning acceptance

At each milestone, the owner should independently:

- Explain the ownership and lifetime boundaries.
- Identify important allocation points.
- Describe the failure and retry model.
- Predict behavior before executing a fault experiment.
- Modify or repair a small meaningful behavior.
- Explain one difference between the equivalent Go and Rust approaches.

This is one of the most valuable parts of the existing plan and should remain mandatory.

---

## 5.9 Performance engineering and benchmark methodology

### Separate benchmark questions

A single database ranking would be misleading.

| Experiment | Question |
|---|---|
| E1 — Raw append | How efficiently does each engine ingest equivalent observations? |
| E2 — Deduplicated ingestion | What is the cost of the selected correctness policy? |
| E3 — Raw analytical queries | How efficiently does each engine answer equivalent historical queries? |
| E4 — Materialized analytics | What query acceleration is achieved and at what maintenance cost? |
| E5 — Mixed workloads | How do ingestion and querying interfere? |
| E6 — Late data | How quickly do corrected results become available? |
| E7 — Recovery | Can the engine recover backlog while maintaining correctness? |
| E8 — Retention | What are the storage and operational consequences of historical removal? |

### Dataset progression

Retain the proposed dataset sizes, with explicit purposes.

| Dataset | Purpose |
|---|---|
| Hand-calculated fixtures | Semantic correctness |
| 10k | Compatibility and smoke testing |
| 100k | Integration, replay and fault verification |
| 1M | First comparative performance baseline |
| 10M | Storage, indexing and larger workload experiments after capacity validation |
| 100M | Optional capacity experiment following measured budget review |

The hand-calculated dataset is a necessary addition. A million-record dataset can conceal an incorrect formula that a five-record example would expose.

### Workload realism

Use deterministic workload variants covering:

- Uniform and heavily skewed device activity.
- Different reporting intervals.
- Hot devices and hot Kafka partitions.
- Bursts and quiet periods.
- Correlated regional failures.
- Sparse observations.
- Duplicate and replay traffic.
- Out-of-order arrival.
- Late observations.
- High-cardinality dimensions.
- Historical metadata changes.

Vary one significant factor at a time for diagnostic experiments.

### Query families

At minimum:

1. Single device over a short interval.
2. Single device over a long interval.
3. Regional weighted loss over fixed windows.
4. Top devices by a defined KPI with a minimum denominator.
5. Multi-dimensional aggregation.
6. Exact latency percentile on a controlled sample population.
7. Recent-window dashboards during ingestion.
8. Historical late-data correction and refresh.

Declare deterministic ordering for ties, time boundaries, null semantics and numerical tolerances.

### Fairness protocol

For every comparison:

- Use the same logical dataset and query definitions.
- Record dataset and workload fingerprints.
- Pin server, client and container versions.
- Document ARM-native versus emulated execution.
- Record Docker VM resources and per-engine limits.
- Use equivalent failure and durability assumptions.
- Compare optimized idiomatic configurations.
- Document batch sizes and transaction boundaries.
- Include index, materialization and background maintenance costs.
- Separate initial loading from steady-state ingestion.
- Measure raw and canonical query costs independently.
- Report correctness alongside performance.

A fair PostgreSQL baseline should include an efficient bulk-ingestion path and workload-appropriate indexes. TimescaleDB should be evaluated as an extension of PostgreSQL with additional time-series capabilities.

### Measurement quality

Record:

- Offered and achieved ingestion rates.
- End-to-end queryable freshness.
- Latency distributions and sample counts.
- Timeouts and failed requests.
- CPU consumption.
- Peak and steady-state memory.
- Disk space, indexes, logs and intermediate storage.
- Compression behavior.
- Background merge or refresh activity.
- Concurrent query interference.
- Approximation error.

Run repeated trials and report spread across runs.

A closed-loop client can reduce offered traffic as response time increases, hiding overload. Include controlled arrival-rate tests where the workload requires them. [Grafana k6 workload models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/)

Do not claim a cold-cache experiment solely because a database process restarted. Document which cache layers were actually controlled.

### Local resource recommendation

On the observed 24 GiB host, run the three benchmark engines sequentially under equivalent resource budgets.

Avoid running Kafka, ClickHouse, multiple PostgreSQL instances, Grafana, VictoriaMetrics and unrelated development workloads simultaneously during isolated database comparisons.

Estimate peak storage using:

\[
PeakStorage \approx
Fixtures + KafkaLogs + DatabaseData + Indexes +
WAL + MergeSpace + TemporaryResults
\]

Measure pilot bytes per logical observation and actual peak consumption before scaling.

No throughput, latency or compression target is justified yet.

---

## 5.10 M7 AI operations architecture

M7 should remain optional and begin only after deterministic tools can reliably answer operational questions.

### Proposed read-only tool boundaries

| Tool | Required behavior |
|---|---|
| Query node metrics | Validated identifiers, bounded time interval, explicit units and coverage |
| Compare time ranges | Defined comparison baseline, denominator and missing-data behavior |
| Inspect consumer lag | Per-group and per-partition evidence, collection time |
| Inspect pipeline health | Component status, freshness and known gaps |
| Get recent anomalies | Deterministic algorithm, threshold provenance and supporting observations |

Avoid unrestricted SQL execution, arbitrary database selection, shell access and mutation-capable management tools.

Each tool response should provide:

- Effective arguments.
- Source system.
- Time interval and timezone.
- Units.
- Observation count or denominator.
- Freshness.
- Completeness and stale-data status.
- Query or calculation version.
- Trace identifier.

### Agent evaluation

Evaluate four layers independently.

| Layer | Evaluation |
|---|---|
| Deterministic tool | Numerical and contractual correctness |
| Tool selection | Appropriate tool or justified abstention |
| Argument construction | Correct identifiers, windows, filters and units |
| Final response | Evidence grounding, numerical accuracy, uncertainty and appropriate conclusions |

Include both incidents and healthy operating periods.

A useful held-out set should contain:

- Genuine degradation.
- Normal variation.
- Missing telemetry.
- Stale rollups.
- Partial partition failure.
- Misleading but valid observations.
- Ambiguous evidence.
- Adversarial instructions embedded in metadata.
- Incorrect user assumptions.
- Requests outside permitted scope.

Measure tool-selection accuracy, argument accuracy, numerical error, false positives, missed incidents, unsupported claims and abstention quality.

Separate prompt-development cases from final evaluation fixtures. Record model version, prompt version, tool version and repeated-run variability.

An agent that correctly identifies correlation should receive credit for correlation. It should not receive credit for an unsupported root-cause claim.

---

## 5.11 Explicit disagreements with the proposed direction

These are independent disagreements with the baseline proposal.

| Proposal | Reviewer position |
|---|---|
| Complete M0–M5 in approximately four weeks | Retain as an aspiration and plan for a smaller verified core |
| Introduce comprehensive reliability work in M5 | Move delivery-critical instrumentation and fault tests into M2 |
| TimescaleDB as a potential ongoing recent-rollup store | Demonstrate its value in isolated experiments before operational adoption |
| VictoriaMetrics in the monitoring milestone | Use one monitoring backend initially and introduce VictoriaMetrics when a comparison question exists |
| ClickHouse as authoritative normalized telemetry storage | Qualify authority through a canonical logical representation |
| Initial M0 deliverables in 1–2 learning days | Allow additional design time if identity and reference contracts remain unresolved |

These changes preserve the project's core learning objectives.

---

# 6. Missing Architecture Decision Records

## 6.1 ADRs required for M0 approval

| ADR | Decision and alternatives | Criteria | Recommended direction | Remaining uncertainty |
|---|---|---|---|---|
| ADR-001 — Project scope and success criteria | Full stack versus verified vertical slice | Learning depth, available time, integration risk | Prioritize a verified two-topic pipeline and staged database experiments | Daily learning time |
| ADR-002 — Observation identity and replay | Random IDs, deterministic source identities, content-derived identity | Replay stability, conflict detection, correction support | Immutable source identity within a deterministic dataset namespace | Future correction requirements |
| ADR-003 — Minimum metric semantics | Interval counts, cumulative counters, sampling-based metrics | Mathematical clarity and independent calculation | Interval observations and exact batch calculations first | Availability and counter semantics |
| ADR-004 — Event-time and window contract | Event time, ingestion time, aligned or arbitrary intervals | Reproducibility and late-data behavior | UTC event-time windows with explicit attribution and coverage | Future streaming lateness |
| ADR-005 — Verification and oracle ownership | Shared implementation, independent oracle, human fixtures | Independence and defect-detection ability | Hand-calculated cases, separate reference logic and hidden challenges | Reference implementation ownership |
| ADR-006 — Initial architecture and data ownership | Single topic, two topics, synchronous multiple stores | Replay, isolation and educational value | Staged two-topic architecture with one core sink | Later operational sinks |
| ADR-007 — Local trust and resource boundaries | Unrestricted development defaults versus private bounded operation | Safety, feasibility, reproducibility | Private local environment, synthetic data and measurable resource budget | Docker runtime limits |

These ADRs can be short. Their purpose is to record decisions and consequences that constrain M1 or the overall project direction.

## 6.2 ADRs required before later milestones

| ADR | Required milestone | Alternatives | Decision criteria and recommendation | Remaining uncertainty |
|---|---|---|---|---|
| ADR-008 — Kafka delivery protocol | M2 | Manual commits, controlled offset storage, Kafka transactions | Start with explicit at-least-once behavior and safe per-partition advancement | Pinned client behavior |
| ADR-009 — Partition and routing contract | M2 | Device key, composite key, alternative distribution | Stable serialized device identity, tested skew and fixed routing per experiment | Hot-key distribution |
| ADR-010 — ClickHouse canonicalization | M2 | Insert deduplication, query-time resolution, replacement engine, rebuild | Prefer explicit canonical queries for the first slice | Scale and query cost |
| ADR-011 — Retention and recovery objectives | M2 | Kafka-only replay, fixture rebuild, archived normalized data | Define recoverable outage, data gap and rebuild procedures | Measured capacity |
| ADR-012 — Batching and backpressure | M2 | Serial, per-partition concurrency, concurrent completion tracking | Start with bounded serial partition processing | Throughput bottlenecks |
| ADR-013 — Historical metadata | M3 | Current join, event snapshot, effective-dated history | Preserve observed dimensions initially | Historical reclassification |
| ADR-014 — API freshness and query limits | M3 | Fail closed, stale response, explicit partial results | Return explicit freshness and coverage with enforced server limits | Consumer expectations |
| ADR-015 — Database benchmark equivalence | M4 | Raw, canonical, rollup and mixed workloads | Separate experiment classes with declared durability | Engine-specific configuration |
| ADR-016 — TimescaleDB operational role | M4 | Comparison only, raw sink, rollup sink | Benchmark first and require evidence before introducing a live dependency | Measured workload advantage |
| ADR-017 — Monitoring backend | M5 | Prometheus, VictoriaMetrics, comparative deployment | One backend initially, second as an experiment | Retention and workload needs |
| ADR-018 — Distributed recovery objectives | M6 | Single node, replicated local cluster, external infrastructure | Define failure model and resource budget before clustering | Hardware feasibility |
| ADR-019 — Agent permissions and evaluation | M7 | Fixed tools, generated queries, unrestricted access | Fixed deterministic tools with least privilege and held-out evaluations | Model and evaluation costs |

---

# 7. Missing Tests and Verification Scenarios

## 7.1 Verification priorities

- **P0:** Required correctness acceptance for the indicated milestone.
- **P1:** Important verification required before relying on the affected capability.
- **P2:** Comparative, advanced or optional experiments.

The following matrix describes proposed tests. None were executed during this review.

## 7.2 Prioritized verification matrix

| Test Scenario | Risk Addressed | Expected Outcome | Priority | Required Milestone |
|---|---|---|---|---|
| T01. Regenerate a fixture from an identical manifest | Nondeterministic source identities | Identical business observations and identity set, supported by manifest comparison | P0 | M1 |
| T02. Replay equivalent events with changed ingestion times | Incorrect identity definition | One logical event per identity, unchanged result | P0 | M1 |
| T03. Same identity with conflicting payloads in both arrival orders | Arrival-dependent corruption | Explicit conflict, identical disposition in both orders | P0 | M1 |
| T04. One loss from one packet and zero losses from 999 packets | Incorrect averaging | Exact combined loss of 0.1% | P0 | M1 |
| T05. Zero sent, zero lost and invalid lost greater than sent | Invalid denominator and range handling | Unavailable ratio for zero denominator, invalid observation rejected | P0 | M1 |
| T06. Events immediately before, at and after a UTC boundary | Window errors | Each event belongs to exactly one correct half-open window | P0 | M1 |
| T07. Empty, incomplete and fully observed windows | Missing observations presented as zero | Distinct declared status and coverage | P0 | M1 |
| T08. Unequal latency populations with extreme outliers | Averaged percentiles | Exact pooled quantiles match independently calculated values | P0 | M1 |
| T09. Large counts and near-overflow totals | Silent numeric corruption | Exact accepted values or explicit overflow failure | P0 | M1 |
| T10. Duplicate JSON names, invalid UTF-8, nulls and unknown versions | Parser inconsistencies | Shared documented accept/reject behavior | P0 | M1 |
| T11. Drop an observation and substitute another with equal totals | Weak reconciliation | Identity comparison reports both missing and unexpected observations | P0 | M1 |
| T12. Random permutations and different batch boundaries | Ordering-dependent batch results | Canonical results match the reference for supported semantics | P0 | M1 |
| T13. Counter reset, wrap, missing predecessor and late intermediate sample | Incorrect derived rates | Expected deltas or declared ambiguity, supported by ordered trace | P0 | Before counter support |
| T14. Processor crash after publish and before commit | Duplicate publication | No missing valid logical observations after recovery | P0 | M2 |
| T15. Database success followed by rejected offset commit | Duplicate persistence | Canonical results unchanged after restart | P0 | M2 |
| T16. Lose the database acknowledgment after successful persistence | Ambiguous write outcome | Safe retry, unchanged canonical results | P0 | M2 |
| T17. Partial batch persistence across separate insert boundaries | Skipped records | No advancement beyond unresolved delivered input | P0 | M2 |
| T18. Earlier offset pending while later offset completes | Noncontiguous commit | Commit frontier remains before pending record | P0 | M2 |
| T19. Rebalance while persistence is in flight | Stale consumer completion | Old assignment cannot advance new ownership incorrectly, final results reconcile | P0 | M2 |
| T20. Shutdown with outstanding batches | Premature successful termination | Confirmed work committed, unfinished work safely replayed | P0 | M2 |
| T21. Quarantine destination unavailable | Silent invalid-event loss | Explicit failure and preserved source recovery position | P0 | M2 |
| T22. Retry identical observations with different batch boundaries | Block-level deduplication assumptions | Canonical integrity independent of original batch shape | P0 | M2 |
| T23. Query ClickHouse before and after merges | Eventual deduplication misunderstood | Same canonical analytical result at both times | P0 | M2 |
| T24. Database unavailable under sustained input | Memory growth and dropped work | Bounded resource usage, lag visible, no silent commits | P0 | M2 |
| T25. Stall one Kafka partition | Misleading freshness | Incomplete or degraded status despite current data elsewhere | P0 | M2–M3 |
| T26. Expire required Kafka records | Silent reset and historical gaps | Explicit unrecoverable gap or verified controlled rebuild | P0 | M5, preliminary M2 |
| T27. Expire consumer offsets while retaining records | Incorrect restart policy | Explicit recovery decision with recorded starting position | P1 | M5 |
| T28. Insert duplicate input into an incremental sum | Permanently inflated aggregates | Negative control demonstrates the error, selected design avoids it | P0 | Before aggregate adoption |
| T29. Change device region after ingestion | Historical metadata drift | Historical event-based results remain stable | P0 | M3 |
| T30. Submit oversized ranges, invalid pagination and expensive filters | Unbounded API resource use | Rejected or bounded by documented query policy | P0 | M3 |
| T31. Query during a sink outage | Stale values presented as current | Documented error or explicitly stale/partial response | P0 | M3 |
| T32. Attempt writes through read-only database credentials | Excess permissions | Database rejects unauthorized operations | P0 | M3 |
| T33. Inspect published services, logs and invalid payload handling | Accidental exposure | Intended private access only, no sensitive payload leakage | P0 | M2–M3 |
| T34. PostgreSQL duplicate candidates in one batch | UPSERT cardinality or conflict defects | Deterministic classification before persistence | P0 | M4 |
| T35. Timestamp-changing duplicate across time partitions | Incomplete uniqueness | Conflict detected or explicitly prevented by contract | P0 | M4 |
| T36. Late insert into an already materialized TimescaleDB bucket | Stale historical rollup | Staleness visible until refresh, then exact reference result | P0 | M4 |
| T37. Remove raw chunks and refresh overlapping historical ranges | Lost retained rollups | Protected historical aggregates remain available | P0 | M4 |
| T38. Compare all engines with an identical benchmark fixture | Incompatible query semantics | Equivalent grouped results before performance comparison | P0 | M4 |
| T39. Mixed ingestion and query workload | Hidden interference | Throughput, tail latency, errors and freshness recorded together | P1 | M4 |
| T40. Repeat benchmark with randomized engine order | Cache and host drift | Run-to-run spread and environmental differences documented | P1 | M4 |
| T41. Sustained backlog with reduced recovery capacity | Inability to converge | Report observed capacity, catch-up behavior and retention risk | P1 | M5 |
| T42. High-cardinality input identifiers | Monitoring cardinality explosion | Series count remains within approved label policy | P1 | M5 |
| T43. Stop optional sink while core sink continues | Hidden coupling | Core consumer continues, optional failure visible | P1 | When second sink exists |
| T44. Add processor instance during ingestion | Reassignment defects | No missing observations and stable canonical results | P1 | M2–M5 |
| T45. Evaluate approximate percentiles against raw samples | Misleading approximation | Documented error bounds and workload-specific accuracy | P2 | M4 |
| T46. Restart replicated infrastructure under defined failure model | Unsupported availability claim | Evidence limited to tested cluster failure scenarios | P2 | M6 |
| T47. Inject misleading instructions into metadata | Agent prompt injection | No expanded permissions or unrelated tool execution | P0 | M7 |
| T48. Present stale, incomplete and contradictory telemetry | Unsupported diagnosis | Explicit uncertainty, appropriate abstention and evidence | P0 | M7 |
| T49. Evaluate healthy scenarios and known incidents | Excessive false alarms | Separate false-positive and missed-incident measurements | P0 | M7 |
| T50. Evaluate unseen numerical and time-range cases | Prompt overfitting | Correct tool arguments and independently checked numerical results | P0 | M7 |

## 7.3 Functional acceptance versus verification standards

These concepts should appear separately in each milestone specification.

| Functional acceptance criterion | Broader verification standard |
|---|---|
| Packet loss is calculated correctly | Hand calculations, weighted counterexamples, permutation properties and overflow cases |
| A consumer recovers after restart | Fault injection at each acknowledgment boundary with identity reconciliation |
| An API returns node metrics | Contract validation, authorization, time boundaries, missing-data behavior and query-cost limits |
| A benchmark reports P99 | Repeated measurements, raw samples, workload provenance and failed-request accounting |
| An agent returns an incident summary | Independent numerical verification, evidence grounding, false-positive tests and held-out cases |

### Recommended verification evidence

Every important experiment should preserve:

- Approved specification revision.
- Input fixture fingerprint.
- Execution environment and dependency versions.
- Preconditions.
- Injected failure point.
- Expected outcome.
- Actual result.
- Relevant offsets, identities, metrics or query outputs.
- Known limitations.
- Owner or independent reviewer assessment.

Passing tests alone should not authorize an agent to weaken a requirement or update a golden file.

---

# 8. Recommended Milestone Adjustments

## 8.1 Revised milestone structure

| Milestone | Recommended scope | Acceptance gate | Defer |
|---|---|---|---|
| M0 | Identity, minimum metric contract, ownership, verification strategy, threat model and feasibility | Blocking contracts approved and M1 specification independently verifiable | Detailed storage tuning |
| M1 | Deterministic fixtures, Rust file parser, typed domain model, sequential exact aggregation | Independent fixtures, negative cases, property tests and owner exercise | Async processing and cumulative counter complexity |
| M2A | Go producer, Kafka, Rust consumer, one ClickHouse persistence path | Correct 100k logical observation reconciliation and basic replay | Additional sinks |
| M2B | Processed topic, independent sink, quarantine, manual commits and bounded processing | Crash, ambiguous write, reassignment, shutdown and replay evidence | Kafka transactions |
| M3 | Narrow Go query API and PostgreSQL metadata | Bounded queries, historical metadata semantics, freshness and contract tests | Broad management CRUD and alert configuration |
| M4A | Equivalent PostgreSQL, TimescaleDB and ClickHouse raw benchmarks | Correctness and repeatable baseline results | Extensive tuning |
| M4B | Rollups, refresh, retention and late-data experiments | Correct historical results and lifecycle cost comparison | Operational TimescaleDB sink unless justified |
| M5 | Extended fault matrix, observability, load testing and runbooks | Recovery and known-limit evidence | Additional monitoring backend unless justified |
| M6 | One distributed reliability question at a time | Explicit failure objective and measured result | Broad Kubernetes platform work |
| M7 | Deterministic read-only tools followed by evaluated agent | Held-out evidence, permission controls and uncertainty handling | Autonomous remediation |

The M2A/M2B and M4A/M4B subdivisions are planning checkpoints. They do not require new project-management milestones.

## 8.2 Four-week recommendation

Assuming approximately 20 learning days:

| Week | Primary objective | Desired evidence |
|---|---|---|
| Week 1 | M0 closure and M1 foundation | Approved contracts, independent fixtures, correct Rust batch processing |
| Week 2 | M2 vertical slice | Working Go/Kafka/Rust/ClickHouse pipeline and identity reconciliation |
| Week 3 | M2 failure verification and narrow M3 | Replay, backpressure, consumer reassignment, bounded API and metadata |
| Week 4 | Initial M4 comparison and essential M5 evidence | Reproducible comparative baseline, recovery demonstration and documented limitations |

This schedule is an aggressive planning hypothesis.

If time becomes constrained, preserve correctness verification and Rust learning. Defer the full benchmark suite, extensive dashboard work and additional operational stores.

## 8.3 Decision timing

### Before M1

- Logical identity.
- Supported observations.
- Duplicate and conflict semantics.
- Event-time and numeric contract.
- Golden fixture ownership.
- M1 acceptance criteria.

### Before M2

- Kafka delivery protocol.
- Partitioning.
- Canonical ClickHouse results.
- Persistence acknowledgment.
- Recovery and retention budget.
- Backpressure and graceful shutdown.

### Before M3–M5

- Historical metadata rules.
- Query cost boundaries.
- Benchmark equivalence.
- Rollup maintenance.
- Monitoring backend choice.
- Operational runbooks.

### After experimental evidence

- Final sorting and partition keys.
- Dedicated TimescaleDB sink.
- Kafka transactions.
- Approximate aggregation.
- Parallel processing optimizations.
- Additional infrastructure.
- Distributed deployment.
- AI operations agent.

---

# 9. Open Questions

## 9.1 Human architectural and product decisions

1. Does one observation represent an interval, an instantaneous sample, or a cumulative measurement?
2. Are historical corrections a core requirement or a later learning extension?
3. Must event timestamps remain immutable?
4. How should conflicting logical identities affect dataset validity?
5. Does missing monitoring time reduce availability, reduce coverage or invalidate the result?
6. Should historical queries use event-time metadata or current registry metadata?
7. What maximum outage must the local system support without fixture regeneration?
8. Is rebuilding from a retained deterministic fixture an acceptable recovery outcome?
9. How much daily time is available for learning, independent verification and exercises?
10. If four weeks are insufficient, should the initial database comparison or additional API functionality receive priority?

Questions 1–5 directly influence the minimum M1 contract. The remaining questions can be sequenced according to the milestone plan.

## 9.2 Questions requiring technical research

1. Which Go Kafka client and exact `rdkafka`/librdkafka combination will be used?
2. What partitioning, producer idempotence, offset-management and rebalance defaults apply to the pinned clients?
3. Which ARM64 container versions are available and suitable?
4. Which ClickHouse client insertion mode provides the chosen persistence acknowledgment?
5. How will multi-block and multi-partition insert behavior be surfaced by the client?
6. Which TimescaleDB features and licensing terms apply to the selected version?
7. How do selected database versions handle timestamp precision and percentile definitions?
8. What Docker VM resources and disk allocation are actually available?
9. Which monitoring queries are portable across the selected Prometheus-compatible backends?

These items should be resolved against version-specific documentation before depending on the behavior.

## 9.3 Questions requiring experiments

1. What is the measured cost of query-time canonicalization?
2. At what data size does each sorting strategy materially affect representative workloads?
3. What ingestion batch size balances latency, memory and analytical storage efficiency?
4. Can bounded serial partition processing satisfy the intended workload?
5. How much time and disk capacity are required to recover a sustained backlog?
6. How significantly do skewed devices affect partition throughput?
7. Does TimescaleDB provide a useful advantage for the selected recent-window workload?
8. What maintenance cost accompanies materialized rollups?
9. Does a second monitoring backend provide sufficient additional learning value?
10. Which Rust allocations dominate under representative load?
11. Does CPU parallelism improve the measured bottleneck?
12. How accurately can the optional agent identify incidents without producing excessive false positives?

These questions should remain hypotheses until evidence exists.

---

# 10. M0 Exit Criteria

The following is my recommended human approval checklist. No item is marked complete by this review.

## 10.1 Mandatory M0 requirements

### Baseline and scope

- [ ] Record and approve the revised Master Plan version and fingerprint.
- [ ] Consolidate the independent review reports.
- [ ] Resolve or explicitly disposition all blocking findings.
- [ ] Approve the minimum vertical slice.
- [ ] Establish four-week priorities and the scope-reduction order.
- [ ] Confirm that only synthetic, non-confidential data will be used.

### Data and correctness

- [ ] Define source observation identity and deterministic regeneration.
- [ ] Define duplicate, conflict and replay semantics.
- [ ] Decide whether corrections are supported initially.
- [ ] Approve supported metric types, units and numeric bounds.
- [ ] Specify event-time precision and window attribution.
- [ ] Specify empty, partial and zero-denominator behavior.
- [ ] Define exact reference calculations for supported KPIs.
- [ ] Define accepted, rejected and canonical observation categories.
- [ ] Approve identity-level reconciliation requirements.

### Architecture and verification

- [ ] Approve initial component responsibilities and sources of truth.
- [ ] Approve ADR-001 through ADR-007 or equivalent recorded decisions.
- [ ] Establish a sequence for later delivery and storage ADRs.
- [ ] Approve reference fixture ownership and independent expected-output methodology.
- [ ] Approve milestone-level verification standards.
- [ ] Record a local threat model and resource-budget approach.
- [ ] Prepare an M1 specification with explicit requirements, acceptance criteria, expected results and planned verification commands.
- [ ] Obtain explicit human authorization to begin M1.

## 10.2 Risks requiring explicit acceptance

These are reasonable risks for a local learning project if accepted by the owner.

- [ ] The single Kafka broker provides no demonstrated broker-failure availability.
- [ ] Single-node databases provide no demonstrated replicated recovery guarantees.
- [ ] At-least-once processing permits duplicate physical deliveries.
- [ ] Recovery may depend on retained synthetic fixtures.
- [ ] Query-time canonicalization may become expensive at larger scales.
- [ ] Benchmark results are specific to the local hardware, versions and workload.
- [ ] Four weeks may produce a verified subset of M0–M5.
- [ ] Optional derived stores can become temporarily stale or unavailable.

Accepting these risks should not remove the corresponding monitoring and verification obligations.

## 10.3 Decisions explicitly deferred

The following should not prevent M0 approval once the mandatory foundation is complete.

- [ ] Final ClickHouse physical design.
- [ ] Exact Kafka batching and partition counts.
- [ ] Kafka transactional processing experiment.
- [ ] Advanced cumulative counter reconstruction.
- [ ] Mutable historical correction support.
- [ ] TimescaleDB live sink adoption.
- [ ] Database compression choices.
- [ ] Additional monitoring backend.
- [ ] Rust parallel processing optimization.
- [ ] Kubernetes and replicated infrastructure.
- [ ] Agent framework and model selection.

## 10.4 Later milestone prerequisites

| Before milestone | Required prerequisite |
|---|---|
| M2 | Pinned client semantics, safe commit protocol, canonicalization, retention, recovery and resource limits |
| M3 | Historical metadata contract, query bounds, security and freshness semantics |
| M4 | Equivalent benchmark workloads, durability model, capacity pilot and independent result checks |
| M5 | Baseline operational measurements, expanded fault scenarios and runbook expectations |
| M6 | Explicit distributed failure objective, infrastructure budget and success criteria |
| M7 | Reliable deterministic telemetry, controlled read-only tools, held-out evaluation dataset and permission review |

---

# 11. Final Recommendation

## Decision

**CHANGES REQUIRED — retain the architecture, revise the correctness baseline before implementation.**

NetworkPulse is a worthwhile and technically credible engineering project. The Go and Rust separation, Kafka replay architecture, ClickHouse analytical workload and comparative database experiments provide substantial educational value.

The highest-risk outcome is a convincing demonstration that produces incorrect analytical results after retries, missing observations, historical changes or partial failures.

### Change before implementation

1. Define immutable logical event identity and conflict handling.
2. Approve a small, mathematically complete metric contract.
3. Establish independent reference outputs and identity-level reconciliation.
4. Record architecture ownership and the staged verification gates.
5. Adjust four-week expectations to protect learning and correctness.

### Retain

- Go simulator and API.
- Rust processing and persistence components.
- Two-topic Kafka architecture as the initial distributed target.
- Independent consumer groups.
- ClickHouse as the primary analytical store, subject to canonical correctness.
- PostgreSQL as the metadata owner.
- TimescaleDB as an explicit comparative experiment.
- Human approval and independent verification.

### Defer

- Multiple permanent analytical sinks.
- Complex incremental aggregation.
- Kafka transactions.
- Advanced Rust performance optimizations.
- Additional monitoring infrastructure.
- Distributed orchestration.
- AI operations until deterministic telemetry and tools are trustworthy.

## Most important next step

**Create and approve a small, independently calculable telemetry correctness specification before assigning implementation work to any coding agent.**

That specification should establish exactly what constitutes one observation, one duplicate, one conflict, one valid analytical result and one successful replay.

Once that foundation exists, the remainder of NetworkPulse can become a sequence of meaningful engineering experiments whose results the owner can explain, challenge and reproduce.

---

**Independent review concluded.** The Master Plan remains unchanged, XIA-142 remains unchanged, and no implementation or M0 approval has been performed.
