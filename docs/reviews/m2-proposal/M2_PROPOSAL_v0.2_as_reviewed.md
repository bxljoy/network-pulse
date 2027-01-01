# M2 Proposal — Kafka and ClickHouse Vertical Slice

**Status:** DRAFT 0.2. The owner approved D1–D5 for independent review on 2027-01-01. Implementation is not approved. Nothing here has been run.
**Date:** 2027-01-01 | **Baseline:** `main` at `749e101` | **Author:** Claude Code
**Builds on:** Master Plan v0.4 (sections 2, 5, 6), ADR-001 to ADR-004, threat model v0.4, M1 specification v0.4 with its Errata

If approved, this becomes the M2 specification, with ADR-005 (delivery and recovery) and ADR-006 (canonical storage) split out of sections 5 and 4.4. The Master Plan requires both ADRs before M2 code.

## 1. Architecture and data flow

```text
np-gen (M1, unchanged)
  |  input.jsonl + manifest.json
  v
np-produce (new, Go) ----> Kafka topic telemetry.raw.v1 (3 partitions)
  one message per line,        |
  key = node_id                v
                         np-ingest (new, Rust)
                           reader task:  receive -> validate with np-engine (M1, unchanged)
                               |  bounded channel
                           writer task:  batch -> insert -> commit offsets
                               |
                 +-------------+--------------+
                 v                            v
        ClickHouse observations       ClickHouse rejects
                 |                            |
                 v                            |
        canonical, conflicts and              |
        window metrics (SQL)                  |
                 +-------------+--------------+
                               v
            reconcile.py (new) compares stored facts and SQL metrics with
            the M1 expected results and np-eval output for the same files
```

| Component | Responsibility | Deliberately not responsible for |
|---|---|---|
| `np-produce` | Split lines by the M1 framing rule, send the bytes unchanged, wait for all acknowledgements | Validating or repairing records |
| Kafka | Ordered log per partition, replay within retention | Uniqueness, long-term storage |
| `np-ingest` | Validate, batch, store, then commit | Detecting conflicts, computing metrics |
| ClickHouse | Keep every attempt; derive canonical rows, conflicts and metrics | Enforcing uniqueness |
| `reconcile.py` | Say whether the pipeline kept every fact | Re-implementing M1 certification |

The producer and consumer run natively on the Mac. Only Kafka and ClickHouse run in containers.

### What is reused from M1

- `np_engine::record::validate` runs unchanged on each message, so M1 and M2 cannot disagree about what is valid.
- `np-gen` is unchanged. `np-engine` stays synchronous, with no new dependencies and no code changes.
- 91 curated fixtures have a result other than `run_error` (65 complete, 15 incomplete, 11 conflicted). Each one is a ready-made end-to-end test with an approved answer.
- `np-eval` gives the reference answer for generated datasets, including 100,000 records.

## 2. Scope and non-goals

**Mandatory**

1. One topic, one consumer group, two tables, and SQL metrics that equal M1's exactly.
2. At-least-once delivery, with results that do not change under redelivery or replay.
3. Bounded memory, backpressure, rebalance handling, outage recovery and clean shutdown.
4. Structured log lines with counts, lag, retries, queue depth and freshness (required by Master Plan section 7).

**Optional, only on a separate request:** Kafka's newer group protocol (KIP-848), a second storage layout for comparison.

**Later milestones:** API and PostgreSQL (M3), benchmarks and rollups (M4), Prometheus and Grafana (M5), replication (M6).

**Not in M2:** exactly-once claims, high availability, schema registry, Avro or Protobuf, TLS, Kafka Connect, ClickHouse's Kafka engine, materialized views, throughput targets, CI with containers.

### Change to the Master Plan (D1, approved for review)

The Master Plan splits M2 into M2a (direct sink) and M2b (a second topic, `telemetry.processed.v1`, with a separate sink). M2b also holds the async work: channels, rebalance, shutdown.

The async work moves into the core of M2, and the second topic is deferred. With only one sink, that topic adds a contract, a second consumer and a second failure boundary, but nothing reads it independently. It becomes useful when a second consumer exists, possibly in M4. The cost is losing, for now, the "publish downstream, then commit upstream" exercise.

**Future learning enhancement: `telemetry.processed.v1`.** Deferred, not dropped.

- **What:** a stateless Rust processor publishes validated observations to a second topic, and a separate sink with its own consumer group loads ClickHouse.
- **What it teaches:** committing an input offset only after the output is published, versioning a contract between services, and replaying one consumer without the other.
- **When to reconsider:** when a second independent consumer exists (possibly M4), or whenever you want the exercise. It needs its own approval.

## 3. Technology and dependencies

Versions were looked up on 2027-01-01. Exact pins and image digests are fixed at install time.

| Need | Choice | Why | Alternative not chosen |
|---|---|---|---|
| Broker | `apache/kafka` 4.3.2, single node, KRaft | Official, no ZooKeeper; a patched release rather than the newest line | Redpanda: lighter, but not Kafka itself |
| Storage | `clickhouse/clickhouse-server` 26.8 (LTS) | Long support window | 26.12: newer, shorter support |
| Go client | `franz-go` 1.22.5 | Pure Go, idempotent producer by default | `confluent-kafka-go`: needs cgo |
| Rust client | `rdkafka` 0.40.0 | Named in the Master Plan; mature consumer groups | `confluent-kafka` 1.1.0: pure Rust, but first published in September 2026 |
| ClickHouse client | `clickhouse` 0.15.3 | Official; checks row types against the table | Hand-written HTTP |
| Async runtime | `tokio` 1.55.1 | Named in the Master Plan | None |
| Reconciler | Python standard library | Already used by the M1 harness | A third Rust or Go program |

- `rdkafka` compiles the C library librdkafka. Its build script uses `./configure` and `make` by default, so `cmake`, which is missing on this Mac, should not be needed. Phase 2 confirms this.
- The consumer is a new crate, `ingest/`, with its own `Cargo.lock` and a path dependency on `engine/`. A Cargo workspace would move `engine/Cargo.lock` and disturb the M1 build. The crate must set `overflow-checks = true` itself, because that setting is not inherited.
- `np-produce` goes in the existing `simulator/` module, as its first external dependency.

**Resources.** The Docker VM has 8 CPUs and 11.7 GiB. Proposed hard limits: Kafka 1 GiB (512 MiB heap), ClickHouse 3 GiB, both volumes together 5 GiB. Containers therefore use at most 4 GiB of the 24 GiB host. Ports bind to `127.0.0.1` only. The ClickHouse password comes from an untracked `.env` file.

## 4. Functional specification

### 4.1 Topic

`telemetry.raw.v1`: 3 partitions, replication factor 1, broker append time, 7-day and 1 GiB-per-partition retention, automatic topic creation off.

- **Three partitions** allow one, two or three consumers, which is enough to see assignment and rebalance.
- **Key = `node_id`**, so records from one node stay in order within a partition. Nothing in the results depends on order; section 4.5 explains why.
- **Broker append time** matters because event times are fixed in the past. Retention based on them could delete test data at once (ADR-003).

### 4.2 Message contract

- **Value:** the exact content bytes of one M1 line, without its line ending. JSON schema v1 is unchanged.
- **Key:** `node_id` if the line yields a legal one, otherwise empty. The key only chooses a partition; the consumer never trusts it.
- **Headers:** `np-dataset-id`, `np-run-id` (new for every send) and `np-delivery-index` (line number from 0).

The headers carry what a Kafka message would otherwise lose. M1 needs the expected dataset to detect `DATASET_MISMATCH`, and the delivery index to tell `VALID` from `DUPLICATE`.

**Edge cases**

- A blank line becomes an empty value, not a null one. Go and Kafka treat these differently, and fixture `v04-blank-line` covers it.
- A line over 64 KiB is sent and then rejected by the consumer as `LINE_TOO_LARGE`. A line over the broker's 1 MiB limit makes the producer fail before sending anything.
- A null value, or missing or malformed headers, gives the new reason `TRANSPORT_INVALID`. It exists only in M2's table and does not extend the M1 enum.

### 4.3 Producer

`np-produce --input FILE --dataset-id ID --run-id ID --brokers HOST:PORT`

It uses `acks=all` and idempotence, with a bounded in-flight buffer. It exits 0 only if every record was acknowledged, and prints the count per partition. After a failure, run it again with a new run ID; the repeated observations are harmless duplicates.

### 4.4 Storage

```sql
CREATE TABLE observations (
  dataset_id       LowCardinality(String),
  event_id         String,                  -- 64 hex characters, as in the manifest
  payload_hash     String,
  node_id          LowCardinality(String),
  source_seq       Int64,
  observed_at      DateTime64(6, 'UTC'),
  interval_us      Int64,
  interval_start   DateTime64(6, 'UTC'),    -- computed by np-engine
  region           LowCardinality(String),
  network_domain   LowCardinality(String),
  bytes_delta      Int64,
  packets_sent     Int64,
  packets_lost     Int64,
  latency_us       Nullable(Int64),
  run_id           LowCardinality(String),
  delivery_index   UInt32,
  raw_line_sha256  String,
  kafka_topic      LowCardinality(String),
  kafka_partition  Int32,
  kafka_offset     Int64,
  broker_time      DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree
ORDER BY (dataset_id, event_id, payload_hash, kafka_topic, kafka_partition, kafka_offset);
```

`rejects` has the same transport columns plus `reason`, `raw_line_sha256` and `raw_size`, ordered by `(dataset_id, kafka_topic, kafka_partition, kafka_offset)`.

- **The Kafka position is in the sorting key.** Redelivery of one message creates an identical key, so copies collapse on merge. Two different messages never collapse, so conflict evidence survives.
- **No `PARTITION BY` and no TTL.** ReplacingMergeTree does not merge across partitions, and the data is small.
- **Rejects store no payload excerpt**, only its hash, size and Kafka position. The Master Plan allows an excerpt, but M1 forbids echoing payloads. The original can be read from Kafka within retention.
- **Hashes are stored as text.** This costs space, but needs no change to `np-engine` and can be compared directly with the manifest.
- **Known cost:** ordering by a hash gives no time locality, so a window query reads the whole dataset. That is fine at 100,000 rows; M4 should revisit it.
- **Reset rule:** recreating the topic restarts offsets at 0, so topic and tables are always reset together, by one command.

### 4.5 Canonical reads, conflicts and metrics

Canonical rows come from grouping, not from `FINAL`:

```sql
SELECT dataset_id, event_id, uniqExact(payload_hash) AS versions, any(bytes_delta) AS bytes_delta /* ... */
FROM observations GROUP BY dataset_id, event_id
HAVING versions = 1                         -- versions > 1 is a conflict
```

The result is the same whether ClickHouse has merged the copies or not, and whatever order they arrived in. That makes correctness independent of background merges. `FINAL` is used only to count physical attempts.

**Metrics traps.** Each has an approved M1 fixture that should expose it:

| Trap | Rule |
|---|---|
| `sum(Int64)` wraps silently on overflow | `sum(toInt128(x))`; fixture `v12-two-max` |
| `quantileExact` picks index `level * n`, not the nearest rank. For 20 samples, p95 would be the 20th value instead of the 19th | `arraySort(groupArray(latency_us))[intDiv(95 * n + 99, 100)]`; fixture `v11-ranks-20` |
| `GROUP BY` omits empty windows | Generate all windows, then join; fixtures with empty windows |
| Averages as floats | Return numerator and denominator |

A conflicted dataset must not produce metrics (ADR-001). The metrics query uses `throwIf`, so it fails loudly instead of returning zeros.

### 4.6 Consumer

| Setting | Value | Reason |
|---|---|---|
| Automatic commit and offset store | off | Commit only after storage |
| `auto.offset.reset` | `error` | A missing offset must be visible, never skipped |
| Flush | 10,000 rows or 1 second | Lower end of ClickHouse's advice of 10,000 to 100,000 rows, about once a second |
| Channel | 20,000 records | Bounds memory: records are validated first, so each one has a small, capped size |
| librdkafka prefetch | 16 MiB | The default is 64 MiB |
| Batches in flight | 1 | Keeps the commit rule simple |

- A new group needs an explicit `--init-group`, which commits the earliest offsets once. After that, a missing or expired offset always stops the consumer.
- **Backpressure:** when the channel is full, the reader pauses its partitions but keeps polling. If it only waited, Kafka would remove it from the group after `max.poll.interval.ms`. Newly assigned partitions must be paused too.
- Blocking calls, such as a synchronous commit, must not run on the async worker threads.

### 4.7 Reconciliation

For one run, `reconcile.py` compares:

1. Every delivery index: line hash, disposition, reason and event ID.
2. Conflicts and their payload hashes.
3. When M1's result is `complete`: canonical content against the manifest, and every SQL window metric against M1's result.

It reports missing, extra and different items by ID. Equal counts alone never pass. It calls a result "matches M1", never "certified", because M1's certification covers file hashes that Kafka does not carry.

Some fixtures deliberately reuse a dataset ID with different content. Loaded together they would create false conflicts, so the tables are emptied between cases.

## 5. Failure and recovery

**Delivery:** at-least-once. Kafka transactions do not cover ClickHouse, so exactly-once is not claimed. Stored copies may repeat; canonical results may not.

**The one rule that prevents loss:** commit an offset only after every earlier record of that partition is stored in `observations` or `rejects`. A mistake on the safe side costs repeats, never gaps.

| Failure | Behavior | Result |
|---|---|---|
| Invalid record | Store in `rejects`, continue | Accounted for, never blocks |
| Crash before insert | Not committed, so delivered again | No loss |
| Crash after insert, before commit | Inserted again, perhaps in different batches | Copies collapse in canonical reads |
| Crash between the two table inserts | Both repeated | Same |
| Insert times out, outcome unknown | Retry the same batch | Same |
| ClickHouse down or overloaded | Retry without limit, backoff from 100 ms to 10 s; pause; log as unhealthy | Lag grows, nothing is dropped |
| Permanent ClickHouse error (schema, login) | Stop with an error, no commit | Fix, then restart |
| Commit fails | Log it; the next commit covers it | Repeats at most |
| Rebalance | Records from a lost partition may still be stored, but their offsets are not committed | Repeats at most |
| SIGINT or SIGTERM | Stop reading, flush, commit, exit within 10 seconds | Clean restart |
| Kafka down | Client reconnects; log as unhealthy | Resumes |
| Committed offset already deleted | Stop and name the partition and offsets | Operator replays from the source file |
| Producer dies halfway | Rerun with a new run ID | Duplicates, no gaps |

Insert deduplication tokens are not used. They depend on identical batches and a limited history, and batches change after a restart.

**Claims are limited to process restarts on one machine.** Power loss, disk loss and broker replication are not tested.

## 6. Acceptance criteria

| ID | Criterion |
|---|---|
| AC1 | All 91 reusable fixtures match their approved M1 results end to end |
| AC2 | A generated 100,000-record dataset matches `np-eval` in every ID, value and window metric |
| AC3 | Replaying the dataset with a new run ID and different batch sizes leaves canonical rows and metrics unchanged |
| AC4 | AC3 holds with ClickHouse merges stopped, and again after they finish |
| AC5 | A conflict is found in either arrival order, and across a consumer restart; metrics then fail loudly |
| AC6 | `kill -9` between insert and commit loses nothing and changes no canonical result |
| AC7 | ClickHouse is stopped for longer than `max.poll.interval.ms` (shortened for the test): the consumer stays in the group, memory stays bounded, and it catches up |
| AC8 | A second consumer joins and leaves during a run: no loss, and canonical results are unchanged |
| AC9 | SIGTERM under load exits within 10 seconds, and a restart continues correctly |
| AC10 | A deleted offset range stops the consumer with a clear message |
| AC11 | Consumer memory stays under 256 MiB at 100,000 records; containers stay within their limits |
| AC12 | M1 is untouched: approved fingerprints verify, and the M1 Rust and Go tests pass |

256 MiB is a proposed limit, not a measurement. Phase 3 shows whether it is realistic.

## 7. Verification strategy

Proportionate to a learning project: no clean-room oracle, no mutation suite and no fingerprint root for M2. The M1 fixtures and `np-eval` already provide answers that were written independently of this pipeline.

1. **Unit tests, no containers.** The batch and commit logic sits behind two small traits, as M1 does with `Source`. Fakes and Tokio's paused clock test flush timing, retries and commit order.
2. **Storage experiment (Phase 1).** Real ClickHouse, no Kafka. Checks AC4, the conflict query and the four metrics traps, before the consumer depends on them.
3. **End-to-end run.** All 91 fixtures, then 10,000 and 100,000 records.
4. **Fault scripts.** One short script each for AC6 to AC10. The crash in AC6 uses a test-only build feature, so its timing is exact.

To show that the checks can fail, two deliberate faults are tried once by hand and recorded: committing before the insert, and using `quantileExact`. Both must be caught.

**Limit of this approach:** the consumer and `np-eval` share the M1 validator, so M2 cannot find a validator bug. That was M1's job.

## 8. Implementation phases

| Phase | Work | Result |
|---|---|---|
| 0 | Owner decisions, one review round, final specification, ADR-005 and ADR-006 | Approved specification |
| 1 | Compose file, ClickHouse tables, queries, storage experiment | Storage design proven or corrected |
| 2 | Kafka, topic setup, `np-produce`; confirm that `rdkafka` builds | Records visible in Kafka |
| 3 | `np-ingest` as one sequential loop, plus `reconcile.py` | **Gate 1:** AC1 to AC6 and AC12 |
| 4 | Two tasks, bounded channel, pause and resume, rebalance, shutdown | AC7 to AC10 |
| 5 | 100,000-record runs, evidence, learning notes, a short runbook | **Gate 2:** all criteria, M2 complete |

Phase 3 is deliberately simple: one loop that receives, inserts and commits. Backpressure is automatic there, but a long outage gets the consumer removed from the group. Phase 4 then solves a problem you have already seen.

## 9. Learning objectives and exercises

You deferred hands-on exercises until the project is built, so none of these holds up a gate. Notes are written along the way.

| Topic | Where it appears | Exercise for later |
|---|---|---|
| Partitions, keys, ordering | 4.1 | Send with no key and observe what changes, and what does not |
| Groups and offsets | 4.6 | Run four consumers on three partitions and explain the idle one |
| Delivery semantics | 5 | Swap commit and insert, then find the lost rows |
| Async Rust, ownership across tasks | 4.6, Phase 4 | Explain why the writer owns the batch; compare with a Go channel |
| Backpressure | 4.6 | Replace "pause and keep polling" with a plain wait, and observe the rebalance |
| ClickHouse storage | 4.4 | Stop merges, replay, and compare `count()`, `FINAL` and the canonical query |
| Analytical SQL | 4.5 | Write a per-region loss query without averaging ratios |

## 10. Estimated effort

- **My working time:** roughly 1 to 3 hours over Phases 1 to 5. Most of it is image downloads, the librdkafka build and fault tests that wait on timers. This is a rough estimate; Phase 4 is the least certain.
- **Your time:** decisions now, the specification approval and two gates.
- **Learning:** the Master Plan allows 3 to 4 learning days for M2a and 4 to 5 for M2b. Without the second topic, expect less than that total, whenever you choose to do it.

## 11. Owner decisions

The owner approved all five recommendations for independent review on 2027-01-01. Approval to implement is separate and has not been given.

| # | Question | Recommendation |
|---|---|---|
| D1 | Defer the processed topic, and move the async work into core M2? | Yes. This changes Master Plan v0.4 |
| D2 | Store rejects in a ClickHouse table without payload excerpts, rather than in a Kafka dead-letter topic? | Yes |
| D3 | Accept the lighter verification in section 7? | Yes |
| D4 | Accept the dependencies, images and 4 GiB container limit in section 3? | Yes. Installation still waits for your start approval |
| D5 | Launch the two independent reviews in section 12? | Yes, one round |

Housekeeping that also needs your approval: `AGENTS.md` still describes M0 as pending and M1 code as forbidden, and Linear has an M2 milestone but no M2 issue.

## 12. Independent review

**Reviewers:** Codex (`gpt-6.2-sol`, medium, as in the M1-D audit) and Antigravity with a Gemini model. Antigravity can also run Claude, but this proposal was written by Claude, so a different model family gives a more independent view.

**Setup:** two new T3 Code threads, started together, without this planning history. Both get this file and the same brief, stay read-only, start no services, and return their report as their reply. Neither sees the other's report.

**Brief:** [M2_REVIEW_BRIEF.md](M2_REVIEW_BRIEF.md)

**Afterwards:** I check each finding, merge both reports into one prioritized list and bring it to you. There is no second round unless you ask for one.
