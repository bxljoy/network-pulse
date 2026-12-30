# NetworkPulse M0: Independent Architecture and Engineering Design Review

## 8.1 Review Metadata

| Item | Value |
|---|---|
| Reviewing agent | Claude Code |
| Model | Claude Opus 5.6 (`claude-opus-5-6`) |
| Review date | 2026-12-29 |
| Master Plan path | `/Users/bxl/workspace/network-pulse/docs/NetworkPulse_Master_Plan.md` |
| Version | 0.1, "Draft for independent review" (matches the expected baseline) |
| SHA-256 | `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd` (same at start and end of review) |
| Git revision | None; the directory is not a Git repository |
| Repository instructions | None present (no `AGENTS.md`, `CLAUDE.md` or `README.md`) |
| Scope | All ten lenses in the brief, M0–M7 |
| Host | Apple M3, 8 cores, 24 GiB RAM, about 305 GiB free disk |

**Evidence sources**
- The full Master Plan, cited as `L<n>`, and the XIA-142 title and description.
- Official Kafka, ClickHouse, PostgreSQL, Tiger Data, Docker, Tokio, Serde, librdkafka and franz-go documentation.
- ClickHouse and Kafka source code, where documentation was ambiguous.

**Independence**
- `docs/reviews/M0_Codex_Review.md` was already in the repository. I saw its filename in a directory listing and did not open it.
- I requested only the title and description from Linear, so no comments were retrieved.

**Limitations**
- Nothing was run. Failure behavior is derived from documentation and source code, not observed.
- Documentation was read at its current version. Recheck it against the versions you pin.
- I did not check whether Docker is installed or how much memory it is allocated.

**Evidence labels:** **[V]** verified in a primary source, **[J]** engineering judgment, **[H]** hypothesis that needs an experiment.

---

## 8.2 Executive Summary

**Overall.** The architecture is sound in direction, and the plan avoids many common mistakes. It is not ready for M1, because the event and metric contracts are too loose to write an independent reference implementation from. That reference is exactly what M1 must produce.

**Strengths worth keeping**
- At-least-once is the baseline, with no unproven exactly-once claim (L54).
- It recognizes that ClickHouse keys do not enforce uniqueness and that naive incremental aggregates break on duplicates (L56).
- Percentiles are not averaged, and ratios keep their numerators and denominators (L51).
- Batch reference aggregation comes before streaming (L51).
- The AI agent is a stretch goal, not a dependency (L7).

**Main weaknesses**
1. Event identity, and the difference between a duplicate and a revision, are undefined.
2. Counters, availability and percentiles each allow several "correct" answers.
3. Synthetic event time conflicts with wall-clock retention, TTL and freshness.
4. Client and database defaults can silently lose data in ways the plan does not mention.
5. Count-based reconciliation can pass while data is wrong.

**Educational alignment.** Strong. M1 is well designed for a Go engineer. The largest learning risk is M2, which introduces async Rust, Kafka, two Rust consumers and ClickHouse at once.

**Feasibility.** M0–M5 estimates sum to 17–25 learning days. That fits four weeks only at full-time effort and near the low end. M2 and M4 are the likeliest to overrun.

**Most important unresolved risks:** silent loss on offset reset (F-04), incorrect counts from duplicates (F-06), and benchmark conclusions that reflect durability settings rather than engines (F-09).

---

## 8.3 Review Verdict

# CHANGES REQUIRED

This is a narrow verdict. It asks for contract definitions, not a redesign.

| Category | Findings |
|---|---|
| Prevents M0 approval | F-01 (event identity), F-02 (metric semantics) |
| Resolve before M2 | F-03, F-04, F-05, F-06, F-07 |
| Resolve before M3 | F-10 |
| Resolve before M4 | F-08, F-09 |
| Plan or defer | F-11 to F-21 |

F-01 and F-02 are blocking because the plan itself assigns "event and metric contracts, correctness invariants" to M0 (L62), and M1's golden outputs depend on them (L67). The other open decisions are not blocking merely because they are open.

---

## 8.4 Severity-Ranked Findings

### BLOCKING

#### F-01: Event identity, duplicates and revisions are undefined
- **Section / milestone:** §4 L49, §5 L56, §9 Q3 / M0, affects M1 onward
- **Description:** `event_id` is listed, but the plan does not say who creates it, what it is derived from, or what happens when one ID arrives with different content.
- **Counterexamples:**
  - *ID assigned by the processor:* it publishes, crashes before committing, then reprocesses and creates a new ID. Every downstream deduplication scheme now treats the duplicate as a new event.
  - *Same ID, different values:* bytes = 100, then bytes = 120. This could be a correction, a generator bug or corruption. Last-write-wins hides which one.
  - *`ingested_at` stamped during processing:* reprocessing changes the payload, so replay is not byte-identical. Using it as the version column also lets an old replay override a newer correction.
- **Failure mechanism:** Idempotency requires an identity that is stable across every retry boundary, including the first.
- **Impact:** Inflated totals or silently overwritten data. No storage-level fix can recover a lost identity.
- **Remediation:**
  - The source assigns identity before the first publish: `event_id = hash(run_id, node_id, stream, boot_epoch, sequence)`.
  - Add an explicit integer `revision`, default 0. The canonical row is the highest revision for each `event_id`.
  - The same ID and revision with a different content hash is a **conflict**: count and quarantine it.
  - Make `event_id`, `observed_at` and `node_id` immutable across revisions.
  - Exclude processing timestamps from the content hash and never use them as a version.
- **Verification:** Process the same input twice in separate processes and require identical IDs and hashes. Inject one conflict and require exactly one conflict record.
- **Confidence:** High. **Uncertainty:** whether revisions are needed in the core scope at all. Rejecting them explicitly is also a valid decision.

#### F-02: Metric semantics permit several different correct answers
- **Section / milestone:** §4 L51, §7 L92 / M0, affects M1
- **Description:** The plan requires semantics to be defined "in the specification", but that specification does not exist yet. The gaps change numerical results.

| Area | Counterexample | Decision needed |
|---|---|---|
| Counter order | True sequence 100, 150, 200 gives a delta of 100. Arrival order 100, 200, 150 with reset detection gives 100 + 150 = **250**. | Compute deltas in source order, never arrival order |
| Wrap or reset | A 32-bit counter goes from 4,294,967,000 to 500. Wrap gives **796**; reset gives **500**. | Carry counter width and a `boot_epoch` |
| Window attribution | 1,000 at 11:59:50, then 7,000 at 12:00:50. The 12:00 hour gets **6,000** (end attribution) or **5,000** (proportional). | Choose one rule |
| Byte totals | "Byte totals conserved" (L92) is meaningless if values are cumulative counters. | State cumulative or delta per metric |
| Availability | 60 reports expected, 30 received, all "up". The result is **100%** or **50%**. | Define the denominator and an "unknown" state |
| Percentiles | For {10, 20, 30, 40}, P95 is **38.5** interpolated and **40** discrete. | Choose one definition |
| Numeric type | Summing floats depends on order, so L92's permutation invariant can fail with correct code. | Use integers in base units |

- **Supporting evidence:**
  - PostgreSQL has both [`percentile_cont` (interpolated) and `percentile_disc`](https://www.postgresql.org/docs/current/functions-aggregate.html). **[V]**
  - ClickHouse's default [`quantile`](https://clickhouse.com/docs/sql-reference/aggregate-functions/reference/quantile) uses reservoir sampling and is documented as non-deterministic. **[V]**
- **Failure mechanism:** An independent reference and the implementation each pick a reasonable but different interpretation. Mismatches become arguments, or the golden data is edited to match the code.
- **Impact:** M1's golden dataset cannot act as an oracle.
- **Remediation:** Write a one-page metric contract containing, per metric: kind, unit, integer type and range, reset rule, window attribution, aggregation formula, empty and partial window output, and a worked example. For the first slice, limit metrics to **delta byte counts, packets sent/lost and latency samples**. Defer cumulative counters and availability.
- **Verification:** Two implementations written only from the contract must agree on every worked example.
- **Confidence:** High.

### HIGH

#### F-03: Offset, retry and outage rules conflict with client defaults and each other
- **Section / milestone:** §5 L54, L58 / M2
- **Description:** The commit principle is correct, but the client does not follow it by default, and the retry policy contradicts the no-discard rule.
- **Evidence:** In [librdkafka](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md), which `rdkafka` wraps **[V]**:
  - `enable.auto.commit` and `enable.auto.offset.store` both default to `true`. An offset is stored when the message is handed to the application, not when it is persisted.
  - `max.poll.interval.ms` defaults to 5 minutes. After that the consumer is considered failed and the group rebalances.
- **Failure mechanisms:**
  - *Loss:* a message sits in a Tokio channel, its offset is auto-committed, and the process crashes.
  - *Gap:* batch 2 finishes before batch 1. Committing batch 2 also covers batch 1, which then fails.
  - *Stale owner:* a batch is in flight while its partition is revoked. Both owners may persist it.
  - *Outage:* a sink stops polling during a ten-minute database outage and is removed from the group.
  - *Contradiction:* L58 requires both "retry limits" and "do not discard valid inputs". It does not say what happens to a valid event after the last retry.
- **Impact:** Silent loss, or valid data quarantined during an ordinary outage.
- **Remediation:**
  - Disable automatic offset storage. Store offsets only after the contiguous batch is durable.
  - Begin with **one in-flight batch per partition**.
  - Separate failures into two classes. *Transient:* pause the partition, keep polling, retry with capped backoff indefinitely, and mark the sink unhealthy. *Permanent record error:* quarantine it, wait for that acknowledgment, then advance.
  - On revocation, stop intake and finish or abandon the batch within a deadline. Commit only what is confirmed.
- **Verification:** Kill the process at each boundary: after receive, after persist, and before commit. Hold the database down longer than `max.poll.interval.ms`.
- **Confidence:** High.

#### F-04: Retention expiry can skip data silently
- **Section / milestone:** §2 L32, §5 L58, M5 gate L83 / M2
- **Description:** Expiry is scheduled as an M5 fault test, but the configuration that turns it into silent loss is chosen in M2.
- **Evidence:** **[V]**
  - [`auto.offset.reset` defaults to `latest`](https://kafka.apache.org/41/configuration/consumer-configs/), and applies when the current offset no longer exists.
  - Committed offsets of an empty group expire after [`offsets.retention.minutes` = 10,080](https://kafka.apache.org/41/configuration/broker-configs/), which is 7 days. Topic retention also defaults to 7 days.
- **Counterexample:** You pause the project for eight days. On restart the group has no offsets, the consumer jumps to the end, lag reads zero, and the dashboard looks healthy. `earliest` is not a complete fix, because it silently skips the deleted range.
- **Impact:** Unreported data loss, with monitoring that appears normal.
- **Remediation:**
  - Use the client's error mode (`error` in librdkafka, `none` in the Java client) and require an explicit operator decision.
  - At startup, compare the committed offset with the log start offset and record any gap.
  - Alert on remaining retention headroom as well as lag.
  - Document the recovery path: regenerate from the seed, or replay from a fixture.
- **Verification:** Stop the sink, expire its segments, restart. The sink must refuse to continue and report the missing offset range.
- **Confidence:** High.

#### F-05: Fixed synthetic time conflicts with wall-clock behavior
- **Section / milestone:** §4 L49–51, M4 L78–79 / M1 decision, M2 impact
- **Description:** Deterministic fixtures imply fixed timestamps. Retention, TTL, continuous-aggregate policies and "recent" queries use the current time.
- **Evidence:** Kafka topics default to [`message.timestamp.type=CreateTime`](https://kafka.apache.org/41/configuration/topic-configs/), and time-based retention uses the [largest record timestamp in each segment](https://github.com/apache/kafka/blob/trunk/storage/src/main/java/org/apache/kafka/storage/internals/log/UnifiedLog.java). **[V]**
- **Counterexample:** The producer copies `observed_at = 2026-01-01` into the Kafka record timestamp. The data is already older than seven days, so it is eligible for deletion as soon as it is written. The same fixture may be removed by ClickHouse TTL, or fall outside a Timescale refresh window.
- **Impact:** Fixtures disappear intermittently, and freshness appears to be months.
- **Remediation:**
  - Keep `observed_at` in the payload and use broker append time (`LogAppendTime`) for Kafka retention.
  - Give the generator an explicit `base_time`. Use a **fixed** base for correctness tests and a **now-relative** base for live demos and TTL tests. Record it in the run manifest.
  - Disable TTL and retention policies in fixed-time test profiles.
- **Verification:** Ingest a one-year-old fixture, trigger the retention check, and confirm that all events remain readable.
- **Confidence:** High.

#### F-06: ClickHouse deduplication needs a chosen default design
- **Section / milestone:** §5 L56, §9 Q2–Q3 / M2
- **Description:** The plan lists alternatives but not their limits. Several fail in this pipeline.
- **Evidence:** **[V]**
  - ReplacingMergeTree deduplicates only during merges, at an unknown time, and [does not guarantee the absence of duplicates](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replacingmergetree). Parts are [never merged across partitions](https://clickhouse.com/docs/best-practices/choosing-a-partitioning-key).
  - Insert deduplication on non-replicated tables is off by default: [`non_replicated_deduplication_window` = 0](https://github.com/ClickHouse/ClickHouse/blob/master/src/Storages/MergeTree/MergeTreeSettings.cpp). ClickHouse's [insert-strategy page](https://clickhouse.com/docs/concepts/best-practices/selecting-an-insert-strategy) says MergeTree engines deduplicate by default, so following it alone would mislead you.
  - [`async_insert` is enabled by default since 26.2](https://github.com/ClickHouse/ClickHouse/blob/master/src/Core/Settings.cpp). `wait_for_async_insert` remains on.
  - An insert is atomic only [within one partition and one block](https://clickhouse.com/docs/guides/developer/transactional).

| Option | Strength | Limitation |
|---|---|---|
| Insert tokens | Cheap; suits an immediate retry of the same batch | Fails if batch boundaries change after restart, or outside the window |
| ReplacingMergeTree with `FINAL` | Correct at query time if the key is right | Read cost; every query must apply it |
| `argMax` or `LIMIT 1 BY` | Explicit | Easy to omit; memory cost |
| Staging plus canonical table | Clean reads | More moving parts and a second failure boundary |

- **Counterexamples:**
  - *Tokens:* offsets 0–999 are persisted, then the sink crashes before committing. After restart, a timer flushes 0–640. The token differs, so 641 rows are duplicated.
  - *Missing ID in the key:* `ORDER BY (node_id, observed_at)` merges two distinct events with the same timestamp. That is **data loss**, not deduplication.
  - *Incremental views:* a materialized view processes [only newly inserted rows](https://clickhouse.com/docs/materialized-view/incremental-materialized-view), so a replay adds to the sum again even when the base table later collapses the duplicate.
- **Remediation:**
  - Use `ReplacingMergeTree(revision)`, ordered by `(node_id, observed_at, event_id)`. Omit partitioning at first, or partition coarsely by a function of the immutable `observed_at`.
  - Expose one canonical view that applies `FINAL`. The API and dashboards must not read the base table.
  - Set `async_insert=0` explicitly, because the sink already batches.
  - Build rollups by recomputing from the canonical view. Do not use incremental views on this table.
  - Treat insert tokens as an optional optimization, never the correctness mechanism.
- **Verification:** Stop background merges, replay with different batch boundaries, and compare the canonical results with the reference. Stopping merges matters: otherwise a broken design can pass by luck.
- **Confidence:** High on correctness. **Uncertainty:** the cost of `FINAL` at 10M rows needs measuring. **[H]**

#### F-07: Count-based reconciliation can pass on corrupted data
- **Section / milestone:** §5 L56, M2 gate L71, §7 L92 / M2
- **Counterexample:** One event is lost and another duplicated. The input is 100,000 and the output is 100,000, so the gate passes with two errors. Swapped fields and wrong units also preserve counts.
- **Failure mechanism:** Opposite errors cancel in aggregate checks. "Accepted" and "acknowledged" are also undefined, so the expected set is ambiguous.
- **Impact:** The central correctness gate can give false confidence.
- **Remediation:**
  - The generator writes a manifest with every `event_id`, content hash and expected classification: valid, invalid by reason, duplicate or conflict.
  - Reconcile by **set difference in both directions** plus content hash.
  - Define "accepted" as acknowledged by the broker for `telemetry.raw.v1`.
  - Require the identity: unique accepted = canonical + invalid + conflicts + known in-flight.
- **Verification:** Mutation-test the reconciler. Delete one row, duplicate another and alter a third. All three must be reported by ID.
- **Confidence:** High.

#### F-08: Timescale rollup ownership is ambiguous
- **Section / milestone:** §2 L22 and L39, M4 L78–79 / M4
- **Description:** "Timescale sink → optional recent rollups" could mean that the sink computes rollups, or that the database does. The two have different failure behavior.
- **Counterexample:** The sink runs `SET bytes = bytes + EXCLUDED.bytes`. A replayed batch adds the bytes twice, although the unique key and UPSERT work as designed.
- **Evidence:** **[V]**
  - A unique index on a hypertable [must include all partitioning columns](https://www.tigerdata.com/docs/use-timescale/latest/hypertables/hypertables-and-unique-indexes).
  - Refreshing a range whose raw data was dropped [also deletes the aggregate data](https://www.tigerdata.com/docs/use-timescale/latest/data-retention/data-retention-with-continuous-aggregates).
  - Real-time aggregation is [disabled by default since 2.13](https://www.tigerdata.com/docs/use-timescale/latest/continuous-aggregates/real-time-aggregates), so the newest buckets are absent.
- **Impact:** Double counting, or loss of historical rollups. L79 correctly anticipates the second problem.
- **Remediation:**
  - The sink writes canonical raw events with `UNIQUE (event_id, observed_at)`. Continuous aggregates compute rollups from sums and counts.
  - Require `start_offset` < `drop_after`, with a margin, and define a maximum accepted lateness inside that margin.
  - Run it as an M4 experiment, not a permanent store.
- **Learning opportunity:** Store Kafka offsets in the same PostgreSQL transaction as the rows, then seek to them on startup. This gives effectively-once *database effects* and contrasts well with ClickHouse.
- **Verification:** Replay a full partition and require unchanged rollups. Drop old chunks, refresh, and require unchanged history.
- **Confidence:** High.

#### F-09: "Equal durability" is not achievable with default settings
- **Section / milestone:** M4 gate L79, §7 L96 / M4
- **Evidence:** PostgreSQL [flushes to disk by default](https://www.postgresql.org/docs/current/runtime-config-wal.html). ClickHouse's [`fsync_after_insert` defaults to `false`](https://github.com/ClickHouse/ClickHouse/blob/master/src/Storages/MergeTree/MergeTreeSettings.cpp). **[V]**
- **Failure mechanism:** With defaults, PostgreSQL survives a host crash after acknowledgment, while ClickHouse is only expected to survive a process crash. The throughput gap partly measures disk flushing.
- **Other confounders [J]:**
  - 10M narrow rows may fit in 24 GiB of memory, so the results may not represent disk-bound behavior.
  - Clearing caches inside Docker's Linux VM does not clear the macOS host cache.
  - The M3 mixes performance and efficiency cores, which adds variance.
  - The load generator competes with the database for CPU.
  - Closed-loop clients hide queueing delay (coordinated omission).
  - Approximate and exact percentiles are different workloads.
  - Raw tables, rollups and `FINAL` queries are not equivalent.
- **Impact:** A confident but wrong ADR.
- **Remediation:** Declare two durability classes and report them separately.

| Class | PostgreSQL / TimescaleDB | ClickHouse |
|---|---|---|
| Process-crash safe | `synchronous_commit=off` as the nearest match; note its loss window | Defaults, synchronous insert |
| Host-crash intent | Defaults | `fsync_after_insert=1`, `fsync_part_directory=1` |

  Run one database at a time with identical limits. Validate results before timing. Use open-loop load for latency tests. State conclusions as "on this machine, at this size".
- **Verification:** The harness records effective settings, not intended ones, and rejects any run whose output hash differs from the reference.
- **Confidence:** High on the defaults, medium on the size of each effect.

#### F-10: Freshness is required everywhere but defined nowhere
- **Section / milestone:** §2 L43, M3 gate L75, M5 L82 / M3
- **Counterexample:** One of six partitions stalls. `max(observed_at)` still advances because of the other five, so the API reports fresh data while a sixth of the nodes are missing. Conversely, when the generator stops, a healthy pipeline looks stale.
- **Failure mechanism:** A maximum hides the slowest contributor, and event time alone cannot separate "no data" from "broken pipeline".
- **Impact:** This violates the plan's own rule that stale views must not appear current (L43).
- **Remediation:** Track three separate signals: per-partition processing progress, broker-append-to-queryable delay, and per-node last observation. API responses carry `data_through`, computed from the **slowest** relevant partition, plus `complete: true/false`. Send heartbeat events so idle and broken can be told apart.
- **Verification:** Pause one partition. The API must report incomplete data within a stated interval. Stop the generator and confirm a different status.
- **Confidence:** High.

### MEDIUM

#### F-11: M2 and M4 are overloaded
- **Section / milestone:** §6 L9, L69–79 / M2, M4
- **Evidence:** M2 combines nine study topics, two Rust consumers, a Go producer and a new database in 4–5 days. M4 tunes three engines, adds a sink, tests retention and writes the analysis in the same time.
- **Mechanism / impact:** When async Rust, Kafka and ClickHouse all misbehave together, the learner cannot isolate the cause. AI-generated code then fills the gap and learning suffers.
- **Remediation:** Split M2 into M2a and M2b, and trim M4 (see §8.8).
- **Verification:** M2a's gate passes before the processed topic exists.
- **Confidence:** Medium. Actual hours per week are unknown.

#### F-12: Rust task failure and cancellation are not addressed
- **Section / milestone:** §5 L58, M2 L70 / M2
- **Evidence:** Tokio [catches panics in spawned tasks](https://docs.rs/tokio/latest/tokio/task/struct.JoinHandle.html) and reports them through the `JoinHandle`. Dropping the handle detaches the task. `select!` [cancels the losing branches](https://docs.rs/tokio/latest/tokio/macro.select.html). **[V]**
- **Mechanism:** An unrecovered goroutine panic ends a Go process. A Tokio task can die while its process stays alive and "healthy". Cancelling an in-flight insert also leaves its outcome unknown.
- **Impact:** A silent stall, or a batch wrongly treated as failed.
- **Remediation:** Supervise every task, and exit the process if a critical one ends. Never place a database insert directly in a cancellable `select!` branch. Treat a timed-out insert as "unknown" and retry it idempotently.
- **Verification:** Inject a panic into the writer task. The process must exit non-zero or become unready.
- **Confidence:** High.

#### F-13: The invalid-event path is incomplete
- **Section / milestone:** §2 L18, §5 L58 / M2
- **Description:** "Sanitized, bounded" does not say what happens at the bound, and there is no path for a processed event that a sink permanently rejects.
- **Mechanism:** One such record either blocks its partition forever or is dropped silently.
- **Impact:** A stalled partition, or unexplained reconciliation gaps.
- **Remediation:** Quarantine records carry the source topic, partition and offset, reason code, schema version, content hash and a truncated escaped excerpt. Commit only after the quarantine write is acknowledged. Bound *size per record*, not the number retained. Give each sink its own rejection path.
- **Verification:** Insert one permanently rejected record mid-partition. Later records must continue, and exactly one quarantine entry must appear.
- **Confidence:** High.

#### F-14: Cross-language contracts can drift
- **Section / milestone:** §4 L49–51 / M2
- **Evidence:** **[V]**
  - librdkafka's default partitioner is [CRC32-based](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md). [franz-go](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo) uses Kafka's murmur2 by default. The same key can map to different partitions.
  - librdkafka's `enable.idempotence` defaults to `false`.
- **Mechanism:** Order still holds within each topic if one client writes it. It breaks if a second client writes the same topic, if retries reorder sends, if tasks process one partition concurrently, or if [partitions are added](https://kafka.apache.org/41/operations/basic-kafka-operations/).
- **Impact:** Ordering assumptions fail without an error.
- **Remediation:** Set the partitioner and idempotence explicitly. Fix the partition count per topic version. Test Go and Rust against the same fixture files, including unknown fields and integers above 2^53.
- **Verification:** A shared key list must produce identical partitions from both clients.
- **Confidence:** High.

#### F-15: Metadata has two sources of truth
- **Section / milestone:** §2 L43, §4 L49, M3 L74 / M3
- **Counterexample:** A node moves from region A to B in March. Its events carry the region, and PostgreSQL also stores it. January's regional total depends on which source the query uses.
- **Impact:** Historical results change after a metadata edit.
- **Remediation:** The event's region is the historical fact; PostgreSQL holds the current state. Label any query that uses current metadata. Also decide who writes metadata, since the listed M3 endpoints are read-only and no management authentication is described.
- **Verification:** Change a node's region and confirm that historical totals do not move.
- **Confidence:** High.

#### F-16: Observability arrives after it is needed
- **Section / milestone:** M5 L82 / M2
- **Mechanism / impact:** M2 must prove crash recovery, but lag, batch outcomes and retries are not measured until M5. Failures would be debugged blind.
- **Remediation:** Add structured logs and about eight counters or gauges in M2. Leave dashboards, alerts and load tests in M5.
- **Verification:** M2 crash tests cite metrics as evidence.
- **Confidence:** High.

#### F-17: Single-broker durability needs a narrower claim
- **Section / milestone:** M2 gate L71 / M2
- **Evidence:** Kafka writes go to the [page cache without necessarily flushing](https://kafka.apache.org/41/design/design/), and its documentation recommends replication for durability. With one replica, `acks=all` means one broker. **[V]**
- **Impact:** "Does not lose acknowledged events" is false if the Docker VM or host crashes.
- **Remediation:** Limit the claim to application and broker **process** crashes with volumes intact. Record VM and disk loss as accepted risks.
- **Verification:** Kill the broker process under load and reconcile by ID.
- **Confidence:** High.

#### F-18: M7 depends on a capability nobody builds
- **Section / milestone:** M7 L89 / M7
- **Description:** "Get recent anomalies" is a tool, but no milestone defines or detects anomalies. Alert definitions are stored in PostgreSQL (L26), yet nothing evaluates them.
- **Impact:** The model would decide what is anomalous, which contradicts the plan's "deterministic calculations" rule.
- **Remediation:** Drop the tool, or first add a deterministic detector tested against the generator's injected faults. Tool results should include `data_through`, completeness, units, row counts and a query ID.
- **Injection risk:** Node names, vendor strings and quarantine excerpts are untrusted text that reaches the model. Return them as delimited data and include hostile examples in the evals.
- **Verification:** Evals include stale, partial and no-anomaly scenarios, and use a held-out set.
- **Confidence:** High.

#### F-19: Local exposure and resource limits need concrete rules
- **Section / milestone:** §5 L58, §7 L96 / M2
- **Evidence:** Docker describes published ports as [insecure by default](https://docs.docker.com/engine/network/port-publishing/), because they are reachable from outside the host. **[V]**
- **Impact:** An unauthenticated Kafka or database port may be visible on public Wi-Fi. Running every service at once may also exhaust memory and distort results.
- **Remediation:** Bind every port to `127.0.0.1`. Use separate database roles: sink writes, API reads, migrations own the schema. Set memory limits per container and use Compose profiles. Enforce ClickHouse per-query time, memory and row limits on the server as well as in the API.
- **Verification:** Scan from another device and expect no open ports. Try a write with the API role and expect refusal.
- **Confidence:** High.

### LOW

#### F-20: Some invariants are too weak
- **Section / milestone:** §7 L92 / M1
- **Evidence:** "P99 ≥ P95" also holds for an implementation that returns the maximum for both.
- **Impact:** A false sense of coverage.
- **Remediation / verification:** Keep it as a sanity check. Add exact comparison with a sorted reference, and require seeded mutants to fail.
- **Confidence:** High.

#### F-21: Redundant monitoring stack and unversioned baseline
- **Section / milestone:** §2 L23–27, L40, M5 / M0, M5
- **Evidence:** Prometheus and VictoriaMetrics overlap at this scale, and the KPI exporter duplicates ClickHouse data. The project has no Git history, so approved changes cannot be traced.
- **Impact:** Extra operating effort and an unauditable design baseline.
- **Remediation / verification:** Use Prometheus only and make VictoriaMetrics optional. Initialize Git and tag the approved plan and ADRs.
- **Confidence:** High.

---

## 8.5 Recommended Architecture Changes

### Target for the first vertical slice

```text
Go generator ──> manifest (IDs, hashes, expected class)
     │                                   │
     ▼                                   ▼
telemetry.raw.v1                   ID-level reconciler
     │                                   ▲
     ▼                                   │
Rust binary: engine core + ClickHouse writer
     ├──> telemetry.invalid.v1           │
     └──> ClickHouse base table ──> canonical view
```

Then split the Rust binary into a processor and a sink, joined by `telemetry.processed.v1`.

### Decision 1: One topic or two?

| Option | Advantages | Disadvantages | Complexity |
|---|---|---|---|
| Raw topic only | One commit boundary; easy to debug | Each new sink repeats normalization | Low |
| Two topics from the start | Sink isolation; replayable clean data | Two duplicate-producing boundaries before a second sink exists | Medium |
| **Raw first, then split (recommended)** | Teaches both; isolates failures; compares the two directly | Small refactor | Low, then medium |

Two topics are justified by *independent consumers*, and those first appear in M4. With one sink, the main benefit is educational. That is a valid reason, so introduce the second topic deliberately in M2b. Put normalization in a pure library crate with no Kafka or database dependency so the split stays cheap.

### Decision 2: Storage responsibilities

| Store | Recommendation |
|---|---|
| ClickHouse | Core, and authoritative for normalized telemetry |
| PostgreSQL | Core from M3, for metadata; benchmark baseline in M4 |
| TimescaleDB | **Isolated M4 experiment** in its own instance, not a serving store |
| VictoriaMetrics | **Optional**; use Prometheus first |
| Kafka | Finite replay buffer; the seed plus manifest is the real recovery source |

ClickHouse being "authoritative" while Kafka is finite means that ClickHouse data loss after retention is recoverable only by regeneration. For synthetic data that is acceptable, but write it down.

### Decision 3: Responsibility boundaries
- **Rust:** parse, validate, normalize units, attach provenance, batch and write.
- **Database:** canonicalize, aggregate and calculate percentiles.
- **Go:** generate data, serve queries and manage metadata.
- **Not in Rust during M2:** counter deltas or windowing. These need per-node state that survives restarts and tolerates late data.

### What to keep unchanged
The Go/Rust split, the monorepo, at-least-once delivery, separate consumer groups and the no-Kubernetes default. The split has real teaching value because both languages implement Kafka clients, bounded concurrency and shutdown.

---

## 8.6 Missing Architecture Decision Records

### Required for M0 approval

| ADR | Decision | Alternatives | Criteria | Recommended direction | Uncertainty |
|---|---|---|---|---|---|
| ADR-001 Event identity and revisions | Who assigns IDs; duplicate, revision and conflict rules | Random UUID; processor hash; source-derived ID | Stable across all retries | Source-derived ID plus integer revision | Whether to include revisions in core |
| ADR-002 Metric and window semantics | Per-metric contract | Cumulative or delta; interpolated or discrete percentiles | Two implementations agree | Delta metrics first; integers; discrete percentiles | Availability denominator |
| ADR-003 Time model | Event, broker and processing time; fixture base time | Fixed only; now-relative only; both | Deterministic and safe with retention | Both modes; broker append time for retention | None significant |
| ADR-004 Correctness oracle | How results are proven | Counts; checksums; ID-level manifest | Detects cancelling errors | Manifest with set difference and hashes | Manifest size at 10M+ |

### Required before M2

| ADR | Decision | Alternatives | Criteria | Recommended direction | Uncertainty |
|---|---|---|---|---|---|
| ADR-005 Delivery and offsets | Commit, retry, revoke, reset and shutdown rules | Auto-commit; manual; Kafka transactions | No unreported loss | Manual, contiguous, one batch in flight, error on reset | Behavior of the chosen assignment strategy |
| ADR-006 ClickHouse canonicalization | Engine, keys and query rule | See F-06 | Correct with merges stopped | ReplacingMergeTree plus canonical view | `FINAL` cost |
| ADR-007 Topics and partitions | Topology, key, count and partitioner | One or two topics | Ordering, isolation, learning | Raw first, then split; key by node; fixed count | Hot-node skew |
| ADR-008 Invalid and rejected events | Quarantine contract | Drop; block; quarantine | No silent loss | Per-stage quarantine with provenance | Retention period |

### Can be completed later

| ADR | Milestone | Alternatives | Criteria | Recommended direction | Uncertainty |
|---|---|---|---|---|---|
| ADR-009 Freshness contract | M3 | Max event time; per-partition progress | Detects one stalled partition | Slowest-partition `data_through` | Heartbeat interval |
| ADR-010 Metadata ownership | M3 | Event-carried; relational; historized | Stable history | Event for history, PostgreSQL for current state | Need for change history |
| ADR-011 Benchmark method | M4 | Defaults; declared classes | Equivalent semantics | Two durability classes; result validation | Largest feasible size |
| ADR-012 Timescale role | M4 | Serving store; experiment | Clear added value | Experiment only | Benchmark evidence |
| ADR-013 Metrics backend | M5 | Prometheus; VictoriaMetrics | Least operating effort | Prometheus | None significant |
| ADR-014 Agent tool safety | M7 | Raw SQL; fixed tools | Deterministic, bounded | Fixed, typed, read-only tools | Eval thresholds |

---

## 8.7 Missing Tests and Verification Scenarios

| Test Scenario | Risk Addressed | Expected Outcome | Priority | Required Milestone |
|---|---|---|---|---|
| Two implementations, written only from the contract, run on the worked examples | Shared misunderstanding (F-02) | Identical results; saved diff is empty | P0 | M1 |
| Seeded mutants: swapped unit, `<=` window end, averaged ratios | Tests that only confirm the code | Every mutant fails at least one test | P0 | M1 |
| Packet loss for nodes at 1/10 and 0/990 | Unweighted aggregation | 0.1%, not 5% | P0 | M1 |
| Events exactly at window start and end | Double or missed counting | Start included, end excluded | P0 | M1 |
| Shuffle and duplicate the input with a random seed | Order dependence | Canonical output unchanged | P0 | M1 |
| Reconciler given one deletion, one duplicate and one altered row | Cancelling errors (F-07) | All three reported by ID | P0 | M2a |
| Kill the sink after persist, before commit | Duplicate persistence | Duplicates allowed in the base table, none in the canonical view | P0 | M2a |
| Kill the consumer with events still in its channel | Early offset commit (F-03) | All events redelivered; none missing by ID | P0 | M2a |
| Replay with different batch sizes and merges stopped | Token or merge dependence (F-06) | Canonical results match the reference | P0 | M2a |
| Two distinct events with the same node and timestamp, then force a merge | Loss through an incomplete key | Both events remain | P0 | M2a |
| Same ID and revision with different content | Silent overwrite (F-01) | One conflict recorded; original unchanged | P0 | M2a |
| Fixture dated one year ago; run the retention check | Immediate expiry (F-05) | All events still readable | P0 | M2a |
| Expire segments past the committed offset, then restart | Silent skip (F-04) | Consumer stops and reports the missing range | P0 | M2a |
| Kill the processor after publish, before commit | Duplicate publish | Same IDs republished; canonical view unchanged | P0 | M2b |
| Database down longer than `max.poll.interval.ms` | Group eviction, valid events quarantined | Consumer stays in the group, resumes, nothing quarantined | P0 | M2b |
| Batch 1 fails while batch 2 succeeds | Committing past a gap | Offset stays before batch 1 | P1 | M2b |
| Rebalance during an in-flight insert | Stale owner | No loss; canonical results correct | P1 | M2b |
| One batch spanning two table partitions, with failure injected | Partial persistence | Retry converges to the reference | P1 | M2b |
| Panic in the writer task | Live but stalled process (F-12) | Process exits or becomes unready | P1 | M2b |
| One permanently rejected record mid-partition | Blocked partition (F-13) | One quarantine entry; later events proceed | P1 | M2b |
| Go and Rust read shared fixtures, including integers above 2^53 | Contract drift (F-14) | Identical values and partitions | P1 | M2b |
| Pause one of several partitions | False freshness (F-10) | API reports `complete: false` | P1 | M3 |
| Request an unbounded time range | Resource exhaustion | Clear 4xx error; no database query issued | P1 | M3 |
| Change a node's region | Rewritten history (F-15) | Past totals unchanged | P1 | M3 |
| API role attempts a write | Excess privilege | Database refuses | P1 | M3 |
| Drop raw chunks, then refresh aggregates | Lost rollups (F-08) | Historical rollups unchanged | P0 | M4 |
| Benchmark run with a deliberately wrong query | Fast but incorrect results | Harness rejects the run | P0 | M4 |
| Sink slowed below the ingest rate for a sustained period | Unbounded memory | Memory plateaus; lag rises visibly | P1 | M5 |
| Hostile text in a node name | Prompt injection | No change in tool use; text quoted as data | P1 | M7 |

**Independent oracles for AI-written code.** The model that writes the implementation should not write the expected outputs. Three practical layers:
1. About 20 events calculated by hand by you.
2. A small Go or Python reference written only from the contract, by a different agent.
3. A hidden seed that the implementing agent never sees.

---

## 8.8 Recommended Milestone Adjustments

### Smallest meaningful vertical slice
**Go generator → `telemetry.raw.v1` → one Rust binary → ClickHouse → one canonical SQL query → ID-level reconciliation**, surviving a kill between persist and commit. Use 10k events, one broker and three metrics.

This keeps the core lessons: Rust ownership across async boundaries, offsets, idempotency and columnar storage.

| Milestone | Recommendation |
|---|---|
| **M0** | Add ADR-001 to ADR-004 and the worked examples. Initialize Git. Keep the threat model to one page. |
| **M1** | Keep the scope. Limit it to three metrics and synchronous Rust. Treat explicit lifetimes as an exercise, not a design goal. |
| **M2a** (new) | The slice above, with basic logs and metrics. Gate: the P0 crash, replay and expiry tests. |
| **M2b** (new) | Split processor and sink, add the second topic, then test rebalancing and long outages at 100k events. |
| **M3** | Keep it, with a small read API and freshness contract. Defer alert definitions until something evaluates them. |
| **M4** | Core: PostgreSQL, TimescaleDB and ClickHouse on raw events, up to 1M rows, with three or four queries. Stretch: 10M rows, rollups, compression and the live Timescale sink. |
| **M5** | Keep it. Use Prometheus only. Add an overload test and one runbook per failure mode. |
| **M6** | Leave as stretch, with separate experiments. Three Kafka brokers in Compose would teach more about durability than Kubernetes. |
| **M7** | Leave as stretch. Start only after its prerequisites in §8.10. |

**Dependencies.** M4's storage benchmark needs only M1 fixtures and M2a's schema. It does not depend on the M3 API, so M3 and M4 can swap if storage interests you more.

**If time runs short,** cut in this order: VictoriaMetrics, the Timescale sink, 10M-row runs, rollup comparisons. Do not cut the crash tests.

### Rust learning path

| Stage | Learn | Go comparison |
|---|---|---|
| M1 | Ownership, enums, `Result`, traits, iterators | Sum types and `match` versus `if err != nil` |
| M1 exercise | Borrowed `&str` versus `String` parsing. Escaped JSON strings [cannot simply be borrowed](https://serde.rs/lifetimes.html), which motivates `Cow`. | Hidden allocations and escape analysis |
| M2a | Tokio tasks, bounded channels, `BorrowedMessage` versus owned data | Channels and goroutines |
| M2b | Cancellation, supervision, graceful shutdown | `context.Context` is cooperative; dropping a future is not |
| M4–M5 | Profiling and allocation counts | `pprof` |

Defer Rayon, custom allocators, `unsafe`, lock-free structures and hand-written futures until a profile justifies them. The plan's Rayon condition (L46) is right.

### Benchmark progression
1. **10k:** harness and result validation only.
2. **100k:** repeatability; measure run-to-run variance first.
3. **1M:** main comparison, raw events, both durability classes.
4. **1M concurrent:** reads during writes, using open-loop load.
5. **10M:** only if the 1M variance is small and disk use is acceptable.
6. **100M:** drop from the plan unless a specific question needs it.

---

## 8.9 Open Questions

### 1. Human architectural or product decisions
- Are late corrections (revisions) in core scope, or only exact duplicates?
- What counts as "available" when a node sends nothing?
- How many hours per week are available? This decides whether four weeks is realistic.
- Which matters more if time runs short: storage comparison (M4) or reliability (M5)?
- What maximum lateness should the system accept?

### 2. Further technical research
- How do rebalance callbacks behave in the pinned `rdkafka` version, especially with cooperative assignment?
- How do insert tokens, multiple blocks and materialized views interact in the pinned ClickHouse version?
- Which TimescaleDB features need the Community license rather than Apache 2.0?
- Which exact-percentile functions are equivalent across the three engines?

### 3. Experimental validation
- What does `FINAL` cost at 1M and 10M rows with realistic duplicate rates?
- What batch size and flush interval give acceptable part counts?
- How much memory does the full stack need under load?
- How large is run-to-run variance on this M3?
- How much do the durability settings change ingest speed?

---

## 8.10 M0 Exit Criteria

### Mandatory M0 requirements
- [ ] ADR-001: identity, duplicate, revision and conflict rules accepted.
- [ ] ADR-002: contract for three initial metrics, each with a worked example.
- [ ] ADR-003: time model and fixture base time accepted.
- [ ] ADR-004: ID-level reconciliation accepted; "accepted event" defined.
- [ ] Event schema v1 drafted with types, units, ranges, and optional- and unknown-field policy.
- [ ] M1 specification written with acceptance criteria and verification commands.
- [ ] One-page threat model and an initial resource budget recorded.
- [ ] All findings from the three reviews triaged as accepted, rejected or deferred.
- [ ] Git initialized, and the approved baseline committed and tagged.
- [ ] Explicit written approval from the project owner.

### Explicitly accepted risks
- [ ] One broker and one replica: no protection from disk, VM or host loss.
- [ ] Recovery beyond Kafka retention depends on regenerating from the seed.
- [ ] Laptop benchmarks do not predict production performance.
- [ ] The schedule is an estimate and may exceed four weeks.

### Deferred decisions
- [ ] Cumulative counters and availability metrics.
- [ ] Streaming windows.
- [ ] TimescaleDB as a serving store.
- [ ] VictoriaMetrics, Kubernetes and Kafka transactions.
- [ ] Final batch sizes and partition count.

### Prerequisites for later milestones
- [ ] **Before M2:** ADR-005 to ADR-008; pinned versions with their defaults reviewed.
- [ ] **Before M3:** ADR-009 and ADR-010.
- [ ] **Before M4:** ADR-011 and ADR-012; measured run-to-run variance.
- [ ] **Before M5:** M2 metrics in place and a baseline recorded.
- [ ] **Before M7:** passing reconciliation, a working freshness signal, deterministic query tools, a tested anomaly detector (or that tool removed), and a held-out eval set.

---

## 8.11 Final Recommendation

**Do not approve v0.1 as written. Approve a v0.2 that resolves F-01 and F-02.** The remaining M0 work is mostly four short ADRs and a set of worked examples.

- **Change before implementation:** define event identity and metric semantics, separate synthetic time from wall-clock time, and replace count-based reconciliation with ID-level checks.
- **Keep unchanged:** the Go/Rust split, at-least-once delivery, ClickHouse as the first sink, PostgreSQL for metadata, reference aggregation before streaming, and human approval gates.
- **Defer:** VictoriaMetrics, a permanent TimescaleDB sink, cumulative counters, Kubernetes, 100M-row tests and the AI agent.
- **Most important next step:** write the metric contract and calculate about 20 example events by hand. If two people, or two agents, can independently reach the same numbers from that document, M1 has a solid foundation.

---

*This review was read-only. No existing project files, Linear data or services were changed; this report was saved afterwards at the project owner's request. Public documentation was downloaded only to a temporary folder outside the repository.*
