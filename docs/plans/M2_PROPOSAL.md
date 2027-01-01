# M2 Proposal and Specification — Kafka and ClickHouse Vertical Slice

**Status:** APPROVED as the M2 specification, revision 0.3, by the owner on 2027-01-01, with clarifications C1 (section 6.2) and C2 (section 6.5) that the owner requested at approval. Phases 1 to 3 were authorized first. The owner approved Gate 1 and authorized Phases 4 and 5 on 2027-01-01, and accepted change C3 (section 6.4) the same day. The owner approved Gate 2 and accepted M2 on 2027-01-01.
**Date:** 2027-01-01 | **Baseline:** `main` at `749e101` | **Author:** Claude Code
**Builds on:** Master Plan v0.4, ADR-001 to ADR-004, threat model v0.4, M1 specification v0.4 with its Errata
**History:** draft 0.2 was reviewed once by Codex and Antigravity. The owner accepted findings B1–B5 and I1–I8 on 2027-01-01. See [the consolidated review](../reviews/m2-proposal/M2_PROPOSAL_CONSOLIDATED_REVIEW.md) and [the resolution of each finding](../reviews/m2-proposal/M2_FINDINGS_RESOLUTION.md).

This file is the M2 specification. Section 6 serves as ADR-005 (delivery and recovery), and sections 5.4 and 7 as ADR-006 (canonical storage). There are no separate ADR files.

## 1. Architecture and data flow

```text
np-gen (M1, unchanged)
  |  input.jsonl + manifest.json
  v
np-produce (new, Go) ----> Kafka topic telemetry.raw.v1 (3 partitions)
  |  one message per line        |
  |                              v
  |                      np-ingest (new, Rust)
  |                        consumer thread: poll -> validate with np-engine -> commit
  |                            | records (bounded)        ^ acknowledgements
  |                            v                          |
  |                        writer task (async): batch -> insert
  |                              |
  | run report          +--------+---------+
  |                     v                  v
  |              observations           rejects        (ClickHouse)
  |                     +--------+---------+
  v                              v
reconcile.py (new): waits until the run is complete, builds an M1-style result
from ClickHouse, and compares it with the approved M1 result
```

| Component | Responsibility | Not responsible for |
|---|---|---|
| `np-produce` | Check the whole file, send each line unchanged, report what was acknowledged | Validating or repairing records |
| Kafka | Ordered log per partition, replay within retention | Uniqueness, long-term storage |
| `np-ingest` | Validate, batch, store, then commit | Detecting conflicts, computing metrics |
| ClickHouse | Keep every attempt; derive canonical rows, conflicts and metrics | Enforcing uniqueness |
| `reconcile.py` | Say whether the pipeline kept every fact | Certifying a dataset |

The producer and consumer run natively on the Mac. Only Kafka and ClickHouse run in containers.

**Reused from M1, unchanged:** the validator in `np-engine`, `np-gen`, `np-eval` as the reference for generated data, and 91 curated fixtures with approved results (65 complete, 15 incomplete, 11 conflicted).

## 2. Scope

**Mandatory**

1. One topic, one consumer group, two tables, and SQL metrics that equal M1's exactly.
2. At-least-once delivery, with results that do not change under redelivery or replay.
3. Bounded memory, backpressure, rebalance handling, outage recovery and clean shutdown.
4. Log lines with counts, retries, queue depth, lag and freshness.

**Future learning enhancement: `telemetry.processed.v1`.** Deferred, not dropped.

- **What:** a stateless Rust processor publishes validated observations to a second topic, and a separate sink with its own consumer group loads ClickHouse.
- **What it teaches:** committing an input offset only after the output is published, versioning a contract between services, and replaying one consumer without the other.
- **When to reconsider:** when a second independent consumer exists (possibly M4), or whenever you want the exercise. It needs its own approval.

**Later milestones:** API and PostgreSQL (M3), benchmarks and rollups (M4), Prometheus and Grafana (M5), replication (M6).

**Not in M2:** exactly-once claims, high availability, schema registry, Avro or Protobuf, TLS, Kafka Connect, ClickHouse's Kafka engine, materialized views, Kafka's newer group protocol (KIP-848), throughput targets, CI with containers.

## 3. Amendments to approved documents

The fingerprinted v0.4 documents keep their exact bytes. For M2 only, this section takes precedence over the passages it names.

| # | Document | Approved text | M2 rule |
|---|---|---|---|
| A1 | Master Plan sections 2 and 6, ADR-004 | M2a direct sink, then M2b with a second topic | One topic. M2b's channels, rebalance and shutdown work move into core M2. Gates 1 and 2 replace the M2a and M2b gates |
| A2 | Master Plan section 6, ADR-004 | One owner exercise per milestone | Exercises are prepared but deferred until the project implementation is complete. They hold up no M2 gate |
| A3 | Master Plan section 5 | Quarantine keeps a sanitized reason, hash and excerpt | Rejects keep the reason, hash, size and Kafka position, but no excerpt |
| A4 | Master Plan sections 2 and 7 | Basic Prometheus-compatible instrumentation from M2 | Structured log lines in M2; Prometheus format in M5 |
| A5 | Master Plan section 7, ADR-003 | Independent oracle, mutation tests, transport ledger | Reuse the M1 results, try three deliberate faults, and use the producer's run report as the ledger |

**A6, `AGENTS.md`.** This file is part of the approved M0 baseline. The owner authorized a change on 2027-01-01, after seeing its exact text. It records that M0 and M1 are complete, names the M1 Errata, and reflects A2.

- Baseline SHA-256, commit `6f8dace`: `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b`
- From 2027-01-01, at the approval of this specification: `5a8aff80b8f3179966260a4215fe4f5a5b51d088fb5fef9df69f4aa0a4d3bbc6`
- Status line only, authorized by the owner before the Gate 2 review: `ad6e96674e30d62f7ae803cc136a80d0d208b75a79c7a6671decaf5ff1310381`
- Current, status line only, authorized by the owner with the acceptance of M2: `0237be7e487b1e41957b159bb5dbc60f09fcaabc71e88bb6c6dd0dffc3fc05e5`

Older records that quote the baseline hash stay as they are; they were true when written. The other ten baseline files are unchanged, and no tool enforces the `AGENTS.md` hash.

## 4. Technology, pins and resources

| Need | Pin | Conditions |
|---|---|---|
| Broker | `apache/kafka:4.3.2` | arm64 image digest `sha256:46381c24a695…`; never under x86 emulation |
| Storage | `clickhouse/clickhouse-server:26.8.82.12` | LTS; arm64 image digest `sha256:44c98186708b…` |
| Go client | `franz-go` 1.22.5 | `acks=all` and idempotence are its defaults |
| Rust client | `rdkafka` 0.40.0 with `rdkafka-sys` 4.11.1+2.16.0 | Default features off, only `tokio` on |
| ClickHouse client | `clickhouse` 0.15.3 | Row types checked against the table |
| Async runtime | `tokio` 1.55.1 | Only the features used |
| Reconciler | Python 3.14.11, standard library only | The interpreter M1 already pins |

Full digests are recorded when the images are pulled.

- `ingest/` is a new crate with its own `Cargo.lock` and a path dependency on `engine/`. A Cargo workspace would move M1's lock file. The crate sets `overflow-checks = true` itself and adds no date library.
- `np-produce` is a second command in the existing `simulator/` module.
- **librdkafka 2.16.0 has an open startup problem:** a consumer can wait about 300 seconds if it starts while the broker is starting. M2 waits for a healthy broker, sets `topic.metadata.refresh.interval.ms=5000` and uses `127.0.0.1` everywhere. If the stall still appears in Phase 2, the fallback is `rdkafka` 0.39.0 with `rdkafka-sys` 4.10.0+2.12.1. I would report that change before making it.

**Resources.** The Docker VM has 8 CPUs and 11.7 GiB.

| | Memory limit | CPU limit | Disk |
|---|---|---|---|
| Kafka | 1 GiB, heap 512 MiB | 2 | About 2 GiB through retention settings |
| ClickHouse | 3 GiB | 4 | Checked |
| `np-ingest` | Target under 256 MiB, measured | none | none |

Docker does not enforce volume sizes. The fault and load scripts therefore check both volumes first and stop above 5 GiB in total.

**Safety.** Ports bind to `127.0.0.1` only. The ClickHouse password comes from an untracked `.env` file. The Compose project is named `networkpulse`; containers of other projects are never touched.

## 5. Functional specification

### 5.1 Topic

`telemetry.raw.v1`: 3 partitions, replication factor 1, broker append time, 7-day retention, 512 MiB per partition in 128 MiB segments, automatic topic creation off. Kafka's internal offsets topic has 1 partition and replication factor 1, set explicitly.

Append time matters because event times are fixed in the past, and retention based on them could delete test data at once.

### 5.2 Message

- **Value:** the exact content bytes of one M1 line, without its line ending.
- **Key:** `node_id` if ordinary JSON parsing finds a text value, otherwise empty. The key only chooses a partition, and the consumer never uses it.
- **Headers:** `np-dataset-id`, `np-run-id` and `np-delivery-index` (line number from 0), each exactly once. Other headers are ignored.

A blank line is an empty value, not a null one.

The consumer checks each message in this order:

1. A null value, or a missing, repeated or illegal required header: reject as `TRANSPORT_INVALID`. Dataset and run must be M1 identifiers, and the index a canonical integer from 0 to 99,999.
2. A value over 65,536 bytes: reject as `LINE_TOO_LARGE`. The consumer checks this itself, because M1's validator relies on M1's line reader to do it.
3. Otherwise, call `np_engine::record::validate` with the dataset from the header.

`TRANSPORT_INVALID` exists only in M2 and does not extend the M1 reasons.

### 5.3 Producer

`np-produce --input FILE --dataset-id ID --run-id ID --brokers HOST:PORT --report FILE`

1. **Check everything before sending.** Read the whole file within M1's limits (256 MiB, 100,000 lines), split it by the M1 line rule, and fail if any line exceeds 900,000 bytes. That leaves room below the 1 MiB message limit for the key, headers and framing. On failure, nothing is sent.
2. **Send** with `acks=all`, idempotence and a buffer limited by records and bytes.
3. **Report.** Only after every record is acknowledged, write the run report and exit 0:

```json
{"run_id": "r1", "dataset_id": "ds", "topic": "telemetry.raw.v1", "input_sha256": "…", "records": 100000,
 "partitions": {"0": {"records": 33211, "next_offset": 33211}}}
```

`next_offset` is the last acknowledged offset plus one. An empty input gives `records: 0` and no partitions. A failed run writes no report; send again with a new run ID.

One producer runs at a time. Concurrent producers are outside M2.

### 5.4 Storage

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

CREATE TABLE rejects (
  kafka_topic      LowCardinality(String),
  kafka_partition  Int32,
  kafka_offset     Int64,
  reason           LowCardinality(String),
  dataset_id       LowCardinality(String),  -- '' if the header was not legal
  run_id           LowCardinality(String),  -- '' if the header was not legal
  delivery_index   Nullable(UInt32),        -- null if the header was not legal
  raw_line_sha256  Nullable(String),        -- null only for a null value
  raw_size         Nullable(UInt32),        -- null only for a null value
  broker_time      DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree
ORDER BY (kafka_topic, kafka_partition, kafka_offset);
```

- **Each Kafka position goes to exactly one table.** Validation always gives the same answer for the same message, so a redelivered message produces an identical row.
- **Two different messages never collapse,** because their positions differ. Conflict evidence therefore survives merges.
- Illegal header text is never stored or queued, which keeps every queued record small.
- There is no `PARTITION BY` and no TTL. ReplacingMergeTree does not merge across partitions, and the data is small.
- **Known cost:** ordering by a hash gives no time locality, so a window query reads the whole dataset. That is acceptable at 100,000 rows and is a question for M4.

**Reset.** Recreating the topic restarts offsets at 0. One command therefore resets the consumer group, the topic and both tables together. It deletes the group first, which Kafka refuses while a consumer is active, and then stops without changing anything else.

## 6. Delivery and recovery

**Guarantee:** at-least-once within Kafka's retention, for process restarts on one machine. Stored copies may repeat; results may not. Exactly-once is not claimed, because Kafka transactions do not cover ClickHouse.

### 6.1 Ownership

| Owner | Does | Never does |
|---|---|---|
| **Consumer thread**, a plain OS thread | Poll, validate, pause and resume, handle rebalances, commit | Wait for ClickHouse, or block on a full channel |
| **Writer task**, async on Tokio | Build batches, insert, retry, acknowledge | Touch Kafka |

Two bounded channels connect them: records to the writer, and acknowledgements back. `rdkafka` runs rebalance and commit callbacks inside `poll()`, so everything that changes offset state happens on one thread. Every decision about offsets is made there, and no lock protects one. (C3: a small helper thread waits for the answers to commits; see 6.4.)

### 6.2 Assignment generations

*Clarification C1 (2027-01-01): generations belong to partitions, not to the whole assignment.*

- Each assigned partition has its own **generation**: a number given to it when it is assigned. Numbers come from a counter that only increases, so a partition that is lost and regained gets a new one.
- Every record carries the generation of its partition at the time it was received.
- **On assignment:** only the partitions named in the event get a new generation and fresh offset state.
- **On revocation:** only the partitions named in the event lose their state. Do not wait for the writer.
- **Retained partitions are not touched.** They keep their generation, their queued records and their progress, and acknowledgements already on the way still count. This holds for full and partial rebalances, so safety does not depend on the assignment strategy.
- **Stale records:** the writer skips queued records whose generation is no longer current. This only saves work. A record already being inserted may still be stored, and that is a harmless repeat.
- **Stale acknowledgements:** an acknowledgement names the generation of each partition in it. Entries that are not current are ignored; the other entries in the same acknowledgement are applied.

M2 uses the `range` strategy, which revokes and assigns everything at each rebalance. Partial rebalances are covered by unit tests.

### 6.3 Contiguous durable offsets

For each assigned partition, the consumer thread tracks `stored_next`, the offset after the last stored record, and `committed_next`, the last confirmed commit.

1. Within one generation of a partition, Kafka delivers its records in increasing offset order, starting at the committed offset. An offset that does not increase stops the program.
2. Records pass through one first-in, first-out channel to one writer, with **one batch in flight**.
3. A batch is acknowledged only after the inserts into **both** tables succeed. An empty part is not inserted. The acknowledgement holds, per partition, the last offset in the batch **plus one**.
4. For each partition whose generation is current, `stored_next` moves to that value.
5. Only `stored_next` is ever committed.

**Why this cannot lose a record.** The starting offset is a committed one, so everything before it is already stored. Every later record is stored in order before `stored_next` passes it. Each committed offset therefore has only stored records before it, and that stays true for whichever consumer starts there next. Offsets may have numeric gaps, so the rule is "every delivered record", not "every number".

### 6.4 Commits

*Change C3 (accepted 2027-01-01): a helper thread replaces the commit callback.*

- A commit is due when `stored_next` is greater than `committed_next` for any partition. This is checked on every loop, even when no new records arrive.
- The consumer thread never waits for a commit, and at most one is outstanding, even across generations. It sends the offsets to a helper thread over a channel. The helper makes a synchronous commit and sends the answer back over a second channel. The consumer thread reads it on its next turn and applies it there.
- **Why not a callback, as first specified:** `rdkafka` 0.40.0 never calls `commit_callback` for a manual asynchronous commit. librdkafka reports that result only if a C callback is registered, and the Rust wrapper registers none. A failed commit would stay unknown.
- The helper only carries requests and answers. It decides nothing, and it ends when the consumer loop ends.
- **Success:** `committed_next` moves forward for each partition whose generation is still current.
- **Failure:** nothing moves, so the commit is still due. It is retried after one second, with the newest `stored_next`.
- A commit that arrives late can move an offset backwards, never past unstored data. The result is repeats.

### 6.5 Backpressure

*Clarification C2 (2027-01-01): the thresholds are policy. Safety comes from the full-queue rule.*

The record channel holds 20,000 records.

**Policy.** At 90% full, pause all assigned partitions. Below 50%, resume them. **Keep calling `poll()` every 100 ms while paused.** That keeps the consumer in its group and serves rebalances. Partitions assigned while paused are paused inside the assignment callback. These numbers only affect speed; any values are safe.

**Full-queue rule.** The consumer thread never waits for space, never drops a record and never stops because the queue is full:

1. If a record does not fit, keep it in a local overflow list, in arrival order, and pause all partitions.
2. Keep polling. If a record still arrives, append it to the list.
3. When space appears, send the list first. Poll results go behind it, so order within each partition is kept.
4. Resume only when the list is empty and the queue is below 50%.
5. On revocation, remove the revoked partitions' records from the list. Their offsets were never committed, so the next owner receives them.

The list cannot grow without limit: a paused partition fetches nothing new, so it can only hold what librdkafka had already fetched. That is limited by the 16 MiB prefetch threshold. In the normal case the list stays empty.

Records are validated before they are queued, so each has a small, fixed maximum size. Total memory is measured (AC17).

### 6.6 Inserts and retries

- A batch closes at 10,000 rows or one second after its first record.
- Every insert sets `async_insert=0`, a 10-second send timeout and a 30-second response timeout. ClickHouse 26.8 enables asynchronous inserts by default, and the client has no timeouts by default.
- **Temporary errors** are retried without limit, with the same batch and a wait growing from 100 ms to 10 s. They are network errors, timeouts and ClickHouse codes 159, 202, 209, 210, 241 and 252.
- **Any other error stops the program** without committing. An error that is wrongly treated as permanent costs a restart, not data.
- Insert deduplication tokens are not used. They need identical batches, and batches change after a restart.

### 6.7 Failures

| Failure | Behavior | Effect on data |
|---|---|---|
| Invalid record | Stored in `rejects` | Accounted for |
| Crash at any point | Resume from the last committed offset | Repeats at most |
| Insert outcome unknown | Retry the same batch | Repeats at most |
| ClickHouse down or overloaded | Retry, pause, log as unhealthy | Lag grows |
| Commit fails | Retry (6.4) | Repeats at most |
| Partition lost, or lost and regained | New generation for that partition only (6.2) | Repeats at most |
| Kafka down | Keep polling, log as unhealthy, reconnect | None |
| Other Kafka consumer error | Stop with an error | None; not committed |
| Committed offset no longer in Kafka | Stop, and print the topic, partition, committed offset and available range | A visible gap; replay the file |
| Producer fails midway | No report; send again with a new run ID | Duplicates at most |

`auto.offset.reset` is `error`, and automatic commit and offset store are off. Kafka can delete records that were never read, if an outage outlasts retention. The program then stops visibly, and the source file is the recovery path.

**Starting a new group** needs `np-ingest init-group`, which commits the earliest offset of every partition in one request. It refuses if the group has any committed offset for the topic. Kafka itself should refuse if the group has active members. After a partial failure, use the reset command.

**Shutdown.** On SIGINT or SIGTERM, pause and take no new records, let the writer finish what is queued, commit, and leave the group. Retries stop after 8 seconds. After 10 seconds the process exits regardless. The exit code is 0 only if everything received was stored and committed; anything else is redelivered at the next start.

**Not covered:** power loss, disk loss and broker replication.

### 6.8 Health log

Every five seconds, one JSON line gives records received, valid, rejected and stored; batches, retries, queue depth, paused state and generation; and two measures:

- **Lag:** log end offset minus committed offset, summed over assigned partitions, from librdkafka's statistics.
- **Freshness:** the current time minus the broker time of the newest stored record. It is meaningful only together with lag: a high value with zero lag means an idle source, not a stalled consumer.

## 7. Canonical reads and metrics

### 7.1 Deduplication

Every query gives the same answer before and after merges. None depends on `FINAL`.

| Question | Rule |
|---|---|
| Canonical observations | Group by `event_id` across the whole dataset |
| Attempts of a run, accepted or rejected | Keep one row per (topic, partition, offset), from both tables |
| Integrity check | A position that appears in both tables, or with two different contents, is an error |

### 7.2 Conflicts come first

Conflicts are found across the whole dataset, over all runs, **before** any window is considered. An event has a conflict when it has more than one distinct `payload_hash`. That hash covers every business field, and ADR-001 accepts SHA-256 collision resistance as a practical assumption.

If any event conflicts, or any version of any event starts outside the requested range, the metrics query fails with an error. It never returns partial or zero values.

```sql
WITH
canonical AS (                              -- whole dataset, no window filter
  SELECT event_id,
         uniqExact(payload_hash) AS versions,
         min(toUnixTimestamp64Micro(interval_start)) AS lo,
         max(toUnixTimestamp64Micro(interval_start)) AS hi,
         any(bytes_delta) AS bytes, any(packets_sent) AS sent,
         any(packets_lost) AS lost, any(latency_us) AS latency
  FROM observations
  WHERE dataset_id = {dataset:String}
  GROUP BY event_id),
guard AS (
  SELECT throwIf(countIf(versions > 1) > 0, 'dataset is conflicted')
       + throwIf(countIf(lo < {start_us:Int64} OR hi >= {end_us:Int64}) > 0, 'observation out of range') AS failed
  FROM canonical),
buckets AS (
  SELECT intDiv(lo - {start_us:Int64}, {window_us:Int64}) AS bucket,
         count() AS n_observations,
         sum(toInt128(bytes)) AS bytes_sum,
         sum(toInt128(sent)) AS sent_sum,
         sum(toInt128(lost)) AS lost_sum,
         sum(toInt128(ifNull(latency, 0))) AS latency_sum,
         arraySort(groupArray(latency)) AS samples        -- groupArray skips nulls
  FROM canonical GROUP BY bucket)
SELECT {start_us:Int64} + toInt64(n.number) * {window_us:Int64} AS window_start_us,
       n_observations AS observation_count, length(samples) AS sample_count,
       toString(buckets.bytes_sum) AS bytes_text, toString(buckets.sent_sum) AS sent_text,
       toString(buckets.lost_sum) AS lost_text, toString(buckets.latency_sum) AS latency_text,
       if(empty(samples), NULL, samples[intDiv(95 * length(samples) + 99, 100)]) AS p95,
       if(empty(samples), NULL, samples[intDiv(99 * length(samples) + 99, 100)]) AS p99
FROM numbers({windows:UInt64}) AS n
LEFT JOIN buckets ON buckets.bucket = toInt64(n.number)
WHERE (SELECT failed FROM guard) = 0
ORDER BY window_start_us
SETTINGS join_use_nulls = 0;                -- empty windows become zeros and empty arrays
```

This query is a design and has not been run. Phase 1 must prove it against the fixtures; a correction that keeps the rules in 7.3 is allowed and recorded.

### 7.3 Exact M1 semantics

| Metric | Rule |
|---|---|
| Window of an observation | `floor((interval_start - start) / window)`, in integer microseconds. `interval_start = observed_at - interval_us`. Start included, end excluded. Intervals are never split |
| Counts and sums | Each canonical event counts once. Sums use `Int128`, because `sum(Int64)` wraps silently |
| Packet loss | The pair (sum lost, sum sent), not reduced. Null when sum sent is 0 |
| Mean latency | The pair (sum, sample count), not reduced. Null when there are no samples |
| Samples | Non-null latencies only; repeated values stay |
| p95 and p99 | The sorted sample at position `floor((p × n + 99) / 100)`, counted from 1. Null when `n = 0`. Not `quantileExact`, which uses a different position |
| Empty window | Present, with counts and sums 0, and ratios and percentiles null |
| Output | Integers as decimal strings, windows in ascending order, no floating point anywhere |

`reconcile.py` forms the ratio pairs and null rules from these columns, so they exist in one place.

## 8. Run boundaries and completeness

- A **run** is one execution of `np-produce`, identified by its run ID. Its boundary is its report.
- A **dataset** may have several runs. Attempts are judged within one run; canonical rows, conflicts and metrics cover the whole dataset.

**A run is complete when all of these hold:**

1. Its report exists, so every record was acknowledged.
2. For every partition in the report, the group's committed offset is at least `next_offset`. By section 6.3, every record of the run is then stored.
3. In both tables together, the run has exactly the reported number of distinct positions per partition.
4. Each delivery index from 0 to `records - 1` appears at exactly one position.

`np-ingest wait-for --report FILE --timeout SECONDS` checks condition 2, and `reconcile.py` checks the others. Counts come from the report, never from the manifest, because a manifest can be deliberately wrong. An empty run is complete as soon as its report exists.

Records of a failed earlier run need no report. They come before the new run in each partition it writes to, so condition 2 covers them too. The same file must be sent again in full.

**Reconciliation.** Once the run is complete, `reconcile.py` builds the `status`, `reconciliation` and `aggregates` parts of an M1 result from ClickHouse and the manifest. It then compares them with the approved result for exact equality. That includes every attempt, and the missing, unexpected, mismatched, out-of-range and conflicting IDs.

The input file hash comes from the producer's report, because Kafka does not carry it. The output never claims `certified`; it says "equals M1" or lists the differences.

Some fixtures reuse a dataset ID with different content, so the tables are emptied between cases, after the previous run is complete.

## 9. Acceptance criteria

"Unit" tests need no containers.

| ID | Criterion | Kind | Phase |
|---|---|---|---|
| AC1 | All 91 fixtures give a status, reconciliation and aggregates equal to the approved M1 result | End to end | 3 |
| AC2 | A generated 100,000-record dataset equals `np-eval` in the same way | End to end | 5 |
| AC3 | Sending a dataset again with a new run ID and different batch sizes changes no canonical row or metric | End to end | 3 |
| AC4 | The same valid and rejected positions, stored twice with merges stopped, change no query result. The same holds after merging | Storage | 1 |
| AC5 | A conflict is found in either order, across windows, outside the range, across runs and across a consumer restart. The metrics query then fails | Storage, end to end | 1, 3 |
| AC6 | `kill -9` between the two inserts, and between insert and commit, loses nothing and changes no result | Fault | 3 |
| AC7 | A partition is lost and regained with records still queued and an acknowledgement arriving late. The stale acknowledgement changes nothing, and no commit passes an unstored record. In a partial rebalance, a retained partition keeps its progress. A property test repeats this over random event orders | Unit | 4 |
| AC8 | A failed commit is retried although its partition gets no new records | Unit | 4 |
| AC9 | A second consumer joins and leaves during a run without changing the result | Fault | 4 |
| AC10 | ClickHouse stops for longer than `max.poll.interval.ms` (shortened for the test). The same test runs with a queue small enough to overflow. The consumer stays in its group, memory stays bounded, no record is lost or reordered within a partition, a partition assigned meanwhile stays paused, and the run completes | Fault | 4 |
| AC11 | SIGTERM under load, and during a ClickHouse outage, exits within 10 seconds. A restart completes the run | Fault | 4 |
| AC12 | ClickHouse's query log shows `async_insert=0` on inserts. A server that stops responding triggers a timeout and a retry. A missing table stops the program | Fault | 3 |
| AC13 | A deleted offset range stops the consumer and names the partition and range. `init-group` refuses a group that has offsets | Fault | 4 |
| AC14 | Reconciliation refuses a run that is still loading. An empty run completes. A fixture with more records than its manifest plans is compared in full | End to end | 3 |
| AC15 | Lines of 65,536 and 65,537 bytes, null and empty values, and missing, repeated, illegal and very long headers each give the specified result. A file with an oversized last line sends nothing | Unit, end to end | 2, 3 |
| AC16 | With a healthy broker, a consumer gets its partitions within 30 seconds, 10 times out of 10. After a broker restart during a run, the run completes | Fault | 2, 4 |
| AC17 | `np-ingest` stays under 256 MiB at 100,000 records, including an outage and catch-up. Containers stay within their limits, and volumes under 5 GiB. Image digests and effective settings are recorded | Measurement | 5 |
| AC18 | Lag grows during an outage and returns to 0 after a run. Freshness is logged | Fault | 4 |
| AC19 | M1 is untouched: `make verify-approved`, `make test-rust` and `make test-go` pass | Regression | 3, 5 |

256 MiB is a target to check, not a known value. If it is missed, I report the measurement instead of changing the limit.

## 10. Verification strategy

There is no clean-room oracle, mutation suite or approval root for M2. The M1 results already give independent answers.

1. **Unit tests.** Offset tracking (6.2 to 6.4) is a plain data structure without Kafka, so AC7 and AC8 need no fakes. The writer uses one small trait for ClickHouse, with a fake and Tokio's paused clock.
2. **Storage experiment.** Real ClickHouse, no Kafka, with rows loaded from fixtures.
3. **End to end.** One script runs the fixtures one at a time.
4. **Fault scripts.** One short script per fault. The exact crash points of AC6 use a test-only build feature.

**Three deliberate faults** are tried once by hand and recorded. Each must be caught: committing before the insert, filtering by window before the conflict check, and using `quantileExact`.

**Limit:** the consumer and `np-eval` share the M1 validator, so M2 cannot find a bug in it.

## 11. Implementation phases

| Phase | Work | Done when |
|---|---|---|
| 1 | Compose file with ClickHouse, both tables, queries, storage experiment | AC4 and the storage part of AC5 pass |
| 2 | Kafka, topic and reset commands, `np-produce`, `rdkafka` build and startup check | Producer part of AC15 and startup part of AC16 pass |
| 3 | `np-ingest` as one simple loop, `wait-for`, `reconcile.py` | **Gate 1:** AC1, AC3 to AC6, AC12, AC14, AC15 and AC19 pass |
| 4 | Consumer thread and writer task, generations, pausing, shutdown, health log | AC7 to AC11, AC13, AC16 and AC18 pass |
| 5 | 100,000-record runs, measurements, learning notes, short runbook | **Gate 2:** all criteria pass again on the final code |

Phase 3 uses the same batch, insert and offset-tracking code in a single loop that waits for each insert. It is correct, but a long outage gets it removed from its group. Phase 4 then solves exactly that problem.

Each gate is an owner decision, based on a written evidence record.

## 12. Learning objectives and deferred exercises

Exercises are deferred until the project implementation is complete (A2). Learning notes are written in Phase 5.

| Topic | Section | Prepared exercise |
|---|---|---|
| Partitions, keys, ordering | 5.1 | Send with no key and observe what changes, and what does not |
| Groups and offsets | 6.3 | Run four consumers on three partitions and explain the idle one |
| Delivery semantics | 6 | Commit before inserting, then find the lost rows |
| Threads and async Rust, ownership | 6.1 | Explain which side owns a batch at each step; compare with Go channels |
| Backpressure | 6.5 | Replace "pause and keep polling" with a plain wait, and observe the rebalance |
| ClickHouse storage | 5.4 | Stop merges, replay, and compare `count()`, `FINAL` and the canonical query |
| Analytical SQL | 7 | Write a loss query per region without averaging ratios |

## 13. Estimated effort

- **My working time:** roughly 1 to 3 hours over the five phases, mostly image downloads, the librdkafka build and fault tests that wait on timers. This is a rough estimate; Phase 4 is the least certain.
- **Your time:** this approval and two gates.
- **Learning:** the Master Plan's 3 to 4 days for M2a and 4 to 5 for M2b were learning days. They apply when you take up the exercises, and should be fewer without the second topic.

## 14. Risks and assumptions

| # | Risk or assumption | Checked in | If it fails |
|---|---|---|---|
| R1 | The metrics query behaves as designed in ClickHouse 26.8 | Phase 1 | Correct the SQL, keep the rules in 7.3 |
| R2 | librdkafka builds here without `cmake` or `pkg-config` | Phase 2 | Report; any extra tool needs your approval |
| R3 | The mitigations avoid the librdkafka startup stall | Phase 2 | Use the older pin in section 4 |
| R4 | Kafka refuses `init-group` and group deletion while the group has members | Phase 3 | Add an explicit check |
| R5 | Pausing in the assignment callback prevents every early record | Phase 4 | The full-queue rule in 6.5 handles them |
| R6 | Memory and disk targets are realistic | Phase 5 | Report measurements for a decision |
| R7 | A bug in the M1 validator would affect both sides of every comparison | Not checked in M2 | Accepted limit |
| R8 | Transitive dependencies have no known serious vulnerability | Phases 2 and 3, when the lock files exist | Report before continuing |

## 15. Proposed Linear issues

All under the existing milestone "M2 — Kafka and ClickHouse vertical slice". The issue numbers are recorded in the Gate 1 evidence.

| Issue | Content | Depends on |
|---|---|---|
| M2-A — ClickHouse storage and metrics experiment | Phase 1 | Approval of this specification |
| M2-B — Kafka topic and Go producer | Phase 2 | M2-A |
| M2-C — Rust consumer and reconciliation (Gate 1) | Phase 3 | M2-B |
| M2-D — Backpressure, rebalance and recovery (Gate 2 scope) | Phase 4 | Gate 1 |
| M2-E — Full verification, notes and M2 acceptance (Gate 2) | Phase 5 | M2-D |
| Backlog, no milestone — Processed topic learning enhancement | Section 2 | Its own approval |

## 16. Authorization

**Granted by the owner on 2027-01-01:** Phases 1 to 3 only. Work stops at Gate 1. Phases 4 and 5 need a separate go-ahead.

The authorization covers:

1. Downloading the two images and the pinned Go and Rust packages in section 4, with their locked dependencies.
2. Running the two containers locally, within the limits in section 4.
3. Writing code and tests in `ingest/`, `simulator/`, `infra/`, `tests/m2/` and `docs/`, plus new Makefile targets. Nothing in `engine/`, the M1 contracts or the approved fixtures changes.
4. Committing the planning documents and `AGENTS.md`, working on a branch, pushing it and opening a draft pull request.
5. Creating the Linear issues in section 15 and keeping their status current.

It does not cover merging, extra dependencies or tools, or another review round.

**Added by the owner on 2027-01-01:**

- At Gate 1: Phases 4 and 5, stopping at Gate 2.
- At Gate 2: change C3, and two transitive packages for SIGTERM, `signal-hook-registry` 1.4.9 and `errno` 0.3.15, which Tokio's `signal` feature needs. Also one focused review by Codex. Accepting Gate 2, merging and M3 are still open.
