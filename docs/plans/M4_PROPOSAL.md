# M4 Proposal and Specification — TimescaleDB and Storage Benchmarks

**Status:** APPROVED as the M4 specification, revision 0.2, by the owner on 2027-01-01, with decisions D1 to D9. Phases 1 to 4 are authorized, up to Gate 4.
**Date:** 2027-01-01 | **Baseline:** `main` at `6e0b62b` | **Author:** Claude Code
**Builds on:** Master Plan v0.4, ADR-001 to ADR-004, threat model v0.4, M1 specification v0.4 with its Errata, M2 and M3 specifications

**History:** draft 0.1 was reviewed once by Antigravity. The owner accepted all findings, with the author's corrections to I1 and I2. See [the consolidated review](../reviews/m4-proposal/M4_PROPOSAL_CONSOLIDATED_REVIEW.md) and [the resolution of each finding](../reviews/m4-proposal/M4_FINDINGS_RESOLUTION.md).

This file is the M4 specification. Sections 3 to 9 serve as ADR-008 (benchmark, uniqueness, rollup and retention contracts). It was written before anything was run. Section 15 lists what is assumed and must be proven first.

## 1. Learning objectives

After M4 the owner can explain, with measurements from this machine:

1. Why a row store, a partitioned row store, and two column stores behave differently on the same telemetry.
2. What an index, a sorting key, a chunk and a segment each make cheap, and what they cost.
3. What "the database said OK" promises, and what it does not.
4. Where duplicates are removed: at write time (PostgreSQL, TimescaleDB) or at read time (ClickHouse).
5. Why a rollup is fast, which metrics can be rolled up again, and how late data and retention can silently damage one.
6. Which differences in a benchmark are real, and which are noise or configuration.

M4 does not look for a winner.

## 2. Scope and non-goals

**M4a, core comparison:** one dataset, four storage configurations, four queries, batch ingestion, size, CPU and memory, up to 1,000,000 records.

**M4b, small core:** five TimescaleDB experiments (section 9): chunk size, late rows in the columnstore, a continuous aggregate, late arrival with refresh, and retention.

**Not in M4:** any change to `np-gen`, `np-produce`, `np-ingest`, `np-api`, `engine/`, the M1 contracts or the M2 and M3 schemas; migration of any store; a Kafka-to-TimescaleDB sink; 10,000,000 records; approximate percentiles; clusters, replicas, compression tuning beyond section 4; updates and deletes of single rows; a general benchmark framework; dashboards (M5).

ClickHouse stays the canonical store for history, and PostgreSQL the registry, whatever M4 finds.

### Amendments to approved documents

The fingerprinted documents keep their bytes. For M4 only:

| # | Approved text | M4 rule |
|---|---|---|
| A1 | One owner exercise per milestone | Prepared but deferred, as in M2 and M3 |
| A2 | Report p50, p95 and p99 of query time (Master Plan section 7) | p99 only where at least 1,000 samples exist (section 8.4). A p99 from 90 samples would be one value |
| A3 | Cold cache "where feasible" | Only "after restart", with its limits named (section 8.5) |
| A4 | A Rust client for TimescaleDB is possible (section 3) | One Go client for all engines, so that the client is not a variable |

## 3. Proposed decisions (ADR-008)

| # | Decision | Main reason |
|---|---|---|
| 1 | **Four configurations:** PostgreSQL; TimescaleDB rowstore; TimescaleDB columnstore; ClickHouse | The two TimescaleDB states are different storage engines. One number for "TimescaleDB" would hide that |
| 2 | **PostgreSQL and TimescaleDB run from the same image**, `timescale/timescaledb:2.32.3-pg18`. For PostgreSQL, the extension is neither preloaded nor installed | Both are then PostgreSQL 18.7 with the same build and C library. The extension is the only difference. The official `postgres:18.7` used in M3 is built on Debian, this one on Alpine |
| 3 | **Equal input, equal columns, equal answers**, checked before any timing (section 7) | A fast wrong answer is worthless |
| 4 | **Exact metrics only**, with M1's definitions | Exact and approximate percentiles are different workloads |
| 5 | **Two named durability classes** (section 6.3), never one word "durable" | The defaults of the engines promise different things |
| 6 | **Two storage tracks:** A, append-only with clean input, for the main comparison; B, retry-safe, as a small experiment (section 4.3) | Mixing them would charge one engine for a guarantee that another does not give |
| 7 | **One tuning step with the same budget for each engine**, then frozen (section 4.4) | Prevents both an untuned opponent and endless tuning |
| 8 | **Raw and rollup results are never in one table** | They answer from different data |
| 9 | **Results are statements about this machine and these settings** | No SLA, no ranking |

## 4. Schemas and configuration

### 4.1 Columns

All engines store the same 14 typed columns. Left out everywhere: `schema_version` and `stream_id` (constants), and M2's transport columns (run, delivery index, Kafka position, broker time, raw line hash), because no Kafka is involved.

| Column | PostgreSQL and TimescaleDB | ClickHouse |
|---|---|---|
| `interval_start`, `observed_at` | `timestamptz` | `DateTime64(6, 'UTC')` |
| `source_seq`, `interval_us`, `bytes_delta`, `packets_sent`, `packets_lost` | `bigint` | `Int64` |
| `latency_us` | `bigint`, nullable | `Nullable(Int64)` |
| `event_id`, `payload_hash` | `bytea`, 32 bytes | `FixedString(32)` |
| `dataset_id`, `node_id`, `region`, `network_domain` | `text COLLATE "C"` | `LowCardinality(String)` |

- M2 stores the two hashes as 64 hexadecimal characters. Here they are 32 raw bytes in every engine, so ClickHouse sizes in M4 are **not** the sizes of M2's table.
- Hashes cannot be compressed. They add 64 bytes to every row in ClickHouse, and 66 in PostgreSQL (one length byte each), and will dominate the compressed size. Sizes are therefore reported in total **and** without these two columns. For the row stores, the second number is **calculated** and marked so, because they cannot measure a column; for the column stores it is measured.
- In the PostgreSQL tables, 8-byte columns come first, so that no space is lost to alignment.

### 4.2 Track A: append-only

The input has no duplicates (checked, section 7), and no engine enforces uniqueness.

```sql
-- PostgreSQL
CREATE TABLE observations ( /* columns of 4.1 */ );
CREATE INDEX ON observations (interval_start);
CREATE INDEX ON observations (dataset_id, node_id, interval_start);

-- TimescaleDB: same columns and the same two indexes
CREATE TABLE observations ( /* columns of 4.1 */ ) WITH (
  tsdb.hypertable, tsdb.partition_column = 'interval_start', tsdb.chunk_interval = '1 day',
  tsdb.create_default_indexes = false,
  tsdb.segmentby = 'dataset_id, node_id, region, network_domain', tsdb.orderby = 'interval_start');
CALL remove_columnstore_policy('observations');

-- ClickHouse
CREATE TABLE observations ( /* columns of 4.1; Delta and ZSTD(1) on times and source_seq, NONE on the two hashes, ZSTD(1) elsewhere */ )
ENGINE = MergeTree ORDER BY (dataset_id, node_id, interval_start);
```

**`remove_columnstore_policy` matters.** Since version 2.23, this form of `CREATE TABLE` also creates a background job that converts old chunks. Our event times are a year old, so the job could convert chunks in the middle of a rowstore measurement. The harness checks that no such job exists.

**Order of TimescaleDB measurements:** load into the rowstore, settle, measure, convert every chunk with `convert_to_columnstore`, **settle again** (statistics and checkpoint), check all answers again, measure again. The conversion time is reported separately and is part of the cost of the columnstore.

### 4.3 Track B: retry-safe

This is the contract for uniqueness that the Master Plan asks of M4.

A unique index on a hypertable must contain the partitioning column. `UNIQUE (event_id, interval_start)` would miss a conflict in which the time changed. `ON CONFLICT (event_id) DO NOTHING` would hide every conflict, because the first version wins silently. So the key contains the payload hash:

| Engine | Rule |
|---|---|
| PostgreSQL | `PRIMARY KEY (event_id, payload_hash)` |
| TimescaleDB | `UNIQUE (event_id, payload_hash, interval_start)`. The hash covers `observed_at` and `interval_us`, so `interval_start` adds nothing: both keys mean the same |
| ClickHouse | `ReplacingMergeTree ORDER BY (dataset_id, node_id, interval_start, event_id, payload_hash)`. No uniqueness; copies disappear at some later merge |

An equal copy is dropped, and a conflicting version is **kept as evidence**, as in M2. Writing in PostgreSQL and TimescaleDB: `COPY` into a temporary table, then `INSERT ... SELECT ... ON CONFLICT DO NOTHING`, in one transaction. Reading in ClickHouse: one row per event with `GROUP BY event_id`, as M2 does; never trust the merge. Track B keeps the two secondary indexes of track A in PostgreSQL and TimescaleDB, and it is measured in three configurations: PostgreSQL, TimescaleDB rowstore, ClickHouse.

**Conflict check, the same in all engines:** events with more than one `payload_hash`, over the whole dataset, before any metric. If there is one, no metrics are given.

### 4.4 Settings

Each container gets **4 CPUs, 3 GiB, no swap**, and the same disk. One file per engine holds every setting that differs from the default. The harness saves the effective values that the server reports.

| PostgreSQL and TimescaleDB, identical | Value |
|---|---|
| `shared_buffers`, `effective_cache_size` | 768MB, 2GB |
| `work_mem`, `maintenance_work_mem` | 64MB, 256MB |
| `max_parallel_workers`, `max_parallel_workers_per_gather` | 4, 3 |
| `max_worker_processes` | 16 |
| `max_wal_size`, `checkpoint_timeout` | 2GB, 15min |
| `random_page_cost`, `jit` | 1.1, off |
| `plan_cache_mode` | `force_custom_plan`, so that every query is planned, as in ClickHouse |
| `timezone`, autovacuum | UTC, on |
| Container `shm_size` | 1 GiB; Docker's 64 MiB is too small for parallel queries |

TimescaleDB adds only `shared_preload_libraries = 'timescaledb'`, `timescaledb.telemetry_level=off` and `timescaledb.max_background_workers = 0`. With no workers, no background job can run during a measurement, while `run_job` still works in our own session. The image normally runs a tuning program on first start and reports usage to its maker. Both are switched off (`NO_TS_TUNE`, `TIMESCALEDB_TELEMETRY=off`), and the effective values are checked. For PostgreSQL, two things are needed: the image's start scripts are replaced by an empty folder, because they would install the extension, and `shared_preload_libraries = ''` is set explicitly, because the image writes the library into its configuration template.

| ClickHouse | Value |
|---|---|
| `max_threads` | 4 |
| `async_insert` | 0. It is on by default in this version and would merge our batches |
| `use_query_cache`, `use_query_condition_cache` | 0, 0. The second is on by default and remembers filter results of earlier runs |
| `wait_end_of_query` | 1, so that an error cannot hide behind status 200 (M2's I1) |
| Metric, trace and text logs of the server | Off; they write in the background. The query log stays on |
| Everything else | Default, recorded |

**Tuning step.** Before any recorded round, each engine may try **two alternatives** to the schema of 4.2, **on each tier separately**, because the best chunk size depends on the number of rows per device and chunk. Rules:

1. Each query's median is divided by the baseline's. The score is the geometric mean of these ratios over Q1 to Q4, so a slow query does not outweigh a fast one. For TimescaleDB, rowstore and columnstore count together, because they are one table.
2. An alternative replaces the baseline only if its score is better, at least one query is 1.2 times faster, and no query is more than 1.2 times slower.
3. All attempts are kept. The choices are written to a file in Git **before** the first recorded round and do not change afterwards.

| Engine | Alternatives |
|---|---|
| PostgreSQL | BRIN instead of B-tree on time; a covering index for Q2 |
| TimescaleDB | Chunks of 7 days; no `segmentby` |
| ClickHouse | A sorting key that starts with the hour; a skip index on time |

### 4.5 Versions

| What | Pin | Checked on 2027-01-01 |
|---|---|---|
| PostgreSQL and TimescaleDB | `timescale/timescaledb:2.32.3-pg18@sha256:4deb92527e98e7d694a5726f8a667d9ab40f04f8e38c3dc7f8c778f5cad430e9` | Newest release, 2026-12-10. Image metadata for arm64 says PostgreSQL 18.7. Versions before 2.32.1 cannot run background jobs on 18.7 |
| ClickHouse | `26.8.82.12`, M2's pin and digest | Already present. 26.8.83.3 is newer; changing it would reopen M2's I1 and I2 |
| Client | Go 1.27.5, `pgx` 5.14.1, `net/http` | All approved in M3. No new library |

**License.** Columnstore, continuous aggregates and retention policies are in the TimescaleDB Community edition under the Timescale License: source-available, free to use, not open source. The image tagged `-oss` lacks them. Private local use is allowed; the owner accepts the license by approving D2.

The new image is a download of about 430 MB. It is the only one.

## 5. Workloads

Windows are one hour, aligned to the UNIX epoch, with M1's interval-start attribution and half-open ranges. Q1 and Q2 have 10 parameter sets, chosen once and used in the same order everywhere. Q3, Q4 and Q5 always read the whole dataset and have none.

| ID | Question | What it should show |
|---|---|---|
| Q1 | **Time range:** counts and sums over one hour, all devices | Chunk exclusion and a time index against a sorting key that starts with the device |
| Q2 | **Device:** all rows of one device in 24 hours, ordered by time, six columns | The home ground of a B-tree; row by row output |
| Q3 | **Region and window:** counts, sums, loss and mean per region and hour, whole dataset | Full scan with cheap aggregates |
| Q4 | **Q3 with exact p95 and p99** | Sorting inside groups. The difference to Q3 is the price of exactness |
| Q5 | **Conflict check**, track B only | The price of looking for conflicts |
| Q3b | **Q3 on track B** | In ClickHouse, **every** read must first remove duplicates; the other two did that when writing |

| Ingestion | Track | Records | Batch | Class (6.3) |
|---|---|---|---|---|
| I1, main | A | 100,000 and 1,000,000 | 10,000 | F |
| I2, small batches | A | 100,000 | 1,000 | F |
| I3, other class | A | 100,000 | 10,000 | W |
| I4, retry | B | 100,000, then the same data again in batches of 7,000 | 10,000 | F |

One batch is one transaction in PostgreSQL and TimescaleDB, and one `INSERT` in ClickHouse. One connection writes. Single-row inserts are not measured.

**Exactness of the SQL**

- Sums of `bigint` are `numeric` in PostgreSQL. ClickHouse uses `sum(toInt128(...))`, because its `Int64` sum wraps around silently.
- Ratios are returned as numerator and denominator, never as a float.
- Percentiles are M1's nearest rank, `(p*n + 99) / 100`. PostgreSQL uses `percentile_disc(ARRAY[0.95, 0.99])`, which takes `ceil(p * n)` with a float. I compared both formulas for every `n` from 1 to 1,000,000: no difference for p95 and p99. ClickHouse uses M2's sorted array. `percentile_cont` and `quantileExact` follow other definitions and are not used.
- Plain PostgreSQL uses `date_bin` and TimescaleDB `time_bucket`, which counts from 2000-01-03 by default. Both always get the origin 1970-01-01, otherwise unusual window sizes would not match M1.

## 6. Three distinctions that must stay visible

### 6.1 Logical and physical

Every report names both: distinct events, and stored rows. For track B, the answers are checked twice after the replay: with ClickHouse's merges stopped, when it holds 200,000 rows for 100,000 events, and after settling, when an unpredictable number of copies is gone.

### 6.2 Acknowledged, settled, durable

| Time reported | Ends when |
|---|---|
| Acknowledged | The last batch is confirmed |
| Settled | The engine has finished the work it postponed: `VACUUM (ANALYZE)` and `CHECKPOINT`; no running merge. ClickHouse must stay quiet for 10 s, but the time counts only up to the end of its last merge. For the columnstore: all chunks converted, then `ANALYZE` and `CHECKPOINT` |

Queries are measured only in the settled state. ClickHouse is **not** forced into one part with `OPTIMIZE FINAL`; the number of parts is recorded.

### 6.3 Durability classes

| Class | Meaning | PostgreSQL, TimescaleDB | ClickHouse |
|---|---|---|---|
| **F**, flush requested | The server asked the operating system to flush to disk before it confirmed | `fsync=on`, `synchronous_commit=on` (defaults) | `fsync_after_insert=1`, `fsync_part_directory=1`, `min_rows_to_fsync_after_merge=1` (not defaults) |
| **W**, written | Handed to the operating system, without a flush | `fsync=off`, **only** in this throwaway database | Defaults |

- M2 and M3 run ClickHouse in class W. Class F here is an experiment, not a recommendation to change them.
- `synchronous_commit=off` is not the partner of ClickHouse's default: PostgreSQL then keeps confirmed data in its own memory and can lose it when only its process dies.
- `min_rows_to_fsync_after_merge` closes a gap: otherwise a merge could replace flushed parts with one that was never flushed.

**What is tested:** (1) Right after the last confirmation, before settling, the database process is killed with SIGKILL and started again; every confirmed row must be there, in both classes. (2) Linux keeps written data when only a process dies, so this test cannot tell the classes apart. The servers' own counters do: flushes in `pg_stat_io`, and `FileSync` and `DirectorySync` events in ClickHouse, must be present in class F and absent for the inserts of class W. **What is not claimed:** survival of a power loss or a crash of the virtual machine or the Mac. Whether a flush inside the container reaches the SSD of the Mac is unknown. Class F therefore means "flush requested", and the classes are "comparable by configuration", not "equal".

## 7. Dataset and correctness

### 7.1 Dataset

`np-gen` stays unchanged. One run makes at most 100,000 records for one region, so a dataset consists of **ten parts**, each with its own `dataset_id`, region and seed. Different seeds are needed, because the values do not depend on the dataset or region.

| Tier | Parts × nodes × records per node | One record per | Time covered | Use |
|---|---|---|---|---|
| 10,000 | 10 × 10 × 100 | hour | 4 days 4 h | Smoke and correctness. No performance numbers |
| 100,000 | 10 × 10 × 1,000 | 10 minutes | 6 days 22 h 40 min | Primary comparison, tracks A and B |
| 1,000,000 | 10 × 10 × 10,000 | minute | 6 days 22 h 40 min | Comparison at scale |

Every tier has the same 100 devices, identified by `dataset_id` and `node_id` together, and covers several days; only the sampling gets denser. So the same hours and days can be asked everywhere, and every tier has several daily chunks. Base time is 2026-01-01T00:00:00Z. The Go client merges the parts into one stream ordered by time, as telemetry would arrive, and holds it in memory before the clock starts.

Files go to `data/bench/`, which Git ignores, and not to `build/`. Parts are made one at a time, and each manifest is deleted after `np-eval` has used it. Git keeps the exact commands and the SHA-256 of every input.

### 7.2 Checks before timing

The expected answers come from programs that are already accepted. **No new oracle is needed.**

1. **Input:** `np-eval` must report `complete` for each part. Its aggregates per hour are the expected result of Q3 and Q4 for that region. Regions and parts are the same thing, so nothing has to be combined.
2. **Q1** equals the sum of those hours over the ten parts. **Q2** is compared with the records of the input file.
3. **Stored content:** all rows are read back from each engine. The client rebuilds M1's payload hash from the **stored columns** and compares it with the input. The stored hash must equal the rebuilt one, `interval_start` must equal `observed_at - interval_us` (M1's hash does not cover it), and the number of rows must equal the number of distinct events. Equal sets of `(event_id, payload_hash)` in both directions then mean equal datasets, in every field.
4. **Approved fixtures:** the 60 complete fixtures with observations give the approved aggregates in all configurations, and the 11 conflicted ones are refused by the conflict check. They cover what generated data does not: nulls, extreme values, boundaries, duplicates, conflicts. All run on track B. The complete ones also run **without their duplicates on track A**, in all four configurations, because that is the SQL that gets timed.
5. **Every timed answer** is compared with the checked one, outside the timed section. A difference stops the run and discards its numbers.

Steps 1 to 3 run on every tier, and again after the conversion to the columnstore. Step 4 runs once per configuration.

**Engine behavior or harness error?** If one engine differs, the query runs against the smallest fixture that shows it, and the plan is saved. If all differ in the same way, the harness is suspect.

## 8. Fairness and measurement

### 8.1 One at a time

Only one benchmark container runs. The harness refuses to start if **any** other container is running, if the Mac is on battery, or if the limits of section 10 are not met. It never stops containers of others. The M2 and M3 containers must be stopped first with `make m2-down`, which keeps their volumes.

### 8.2 Client

One Go program, `np-bench`, runs on the Mac and uses the binary protocol of PostgreSQL (`COPY` for loading) and ClickHouse's HTTP interface with `RowBinary`. Parsing the input is never timed. Decoding the answer is. For each engine, the time of `SELECT 1` is reported next to the results as the fixed cost of client, protocol and port forwarding. Differences below that cost mean nothing.

### 8.3 Rounds

Three rounds per tier. Each round loads into a new database, settles, checks and measures. The engine order changes: P-T-C, T-C-P, C-P-T. Slow drift of the machine then does not always hit the same engine.

### 8.4 Query time

- **Latency:** after one unrecorded pass over all ten parameter sets, each query runs 30 times per round, alternating Q1, Q2, Q3, Q4. Track B's queries are timed in the same way. With three rounds that makes 90 samples. Reported: median, p95, minimum, maximum, and the median of each round.
- **Throughput:** Q1 and Q2 with 4 clients on the 1,000,000 tier, 15 s each. Reported: queries per second, p50 and p95, and p99 if there are at least 1,000 samples. Each client waits for its answer before it asks again, so waiting time under overload is **not** visible.
- **Rule for conclusions:** a difference is stated only if the ranges of the three round medians do not overlap **and** the ratio of the medians of all samples is at least 1.2. Otherwise the report says "no difference shown".

### 8.5 Cache

| Name | Meaning |
|---|---|
| Warm | After the unrecorded pass. All main numbers |
| After restart | First run of Q1, and after another restart first run of Q3, once per round on the 1,000,000 tier. The database's own cache is empty; the cache of Linux may not be, and that of macOS is unknown |

This is not "cold". Emptying the cache of Linux would need a privileged container and would affect the whole virtual machine. At 1,000,000 records everything fits into memory, so **M4 says nothing about data larger than memory**.

### 8.6 Resources

| What | Source |
|---|---|
| CPU seconds | `cpu.stat` of the container, before and after each block of queries or load |
| Memory | `memory.stat`, sampled during each block: highest value of the process's own memory (including shared memory), and of file cache, separately. `memory.peak` covers the container's whole life and is only a check against the limit |
| Disk written | `io.stat` after settling, and the amount of WAL |
| Size | Tables, indexes and totals from each engine's own functions, after settling; ClickHouse: active parts only. Per column where available. WAL, system logs and parts waiting for deletion separately |
| Compression | Size against the JSONL file, **and** against the same engine without compression where that exists |
| Plans | `EXPLAIN (ANALYZE, BUFFERS)` or `EXPLAIN indexes = 1`, once per query, outside the timing |

Raw results are JSON lines with version, settings, image digest, commit, round and time. The report is made from them by a script.

## 9. M4b: TimescaleDB lifecycle

Only TimescaleDB, and no comparison with the other engines. Policies act relative to the current time. So E2 to E5 use a second dataset whose base time is set explicitly to seven days before the day of the run, and recorded: the shape of the 100,000 tier. The base time is midnight UTC. All of them use track B's unique key. No background worker exists; each policy is started by hand with `run_job`, so that the result does not depend on a scheduler.

| ID | Experiment | Expected, to be confirmed |
|---|---|---|
| E1 | **Chunk size:** 1,000,000 records with chunks of 1 hour, 1 day and 7 days. Planning time, Q1 to Q3, size, in both states | About 167 chunks plan more slowly and compress worse. At this size, one chunk may well be best |
| E2 | **Columnstore and late rows:** hold back 1% of the records, convert, insert them, replay a full batch with `ON CONFLICT DO NOTHING`, convert again | Same answers as `np-eval` at the end, no duplicates, and a measurable price for the late rows |
| E3 | **Continuous aggregate:** per region and hour: counts, sums, and exact p95 and p99 of that hour. A daily one on top, **from the sums only** | Hourly values equal `np-eval`. Daily sums equal the raw data. An average or maximum of hourly p95 values does **not** equal the daily p95; the test shows a counterexample |
| E4 | **Late arrival:** insert the held back rows into hours that are already materialized | Before the refresh the rollup is old, **even with real-time aggregation on**, which only adds newer hours. That mode is off by default, so the test sets `materialized_only = false` and leaves the newest hours unrefreshed to see it work. After a refresh it equals `np-eval` |
| E5 | **Retention:** drop old raw chunks. Then, on purpose, refresh over the dropped range | After the drop the rollup still has all hours. The wrong refresh removes them. This is the failure the Master Plan asks to test |

**Contract for lateness, refresh and retention**

```text
accepted lateness  <=  start_offset of the refresh policy  <  drop_after - one chunk
       2 days                       3 days                          5 days - 1 day
```

The refresh policy has an `end_offset` of 1 hour. A row later than `start_offset` is stored but never reaches the rollup. If its chunk was already dropped, a refresh there would replace a complete hour with this one row. E5 tests that case too. The policies must keep the contract by themselves: after running both with `run_job`, every hour that was complete is still correct.

Rollup and raw times are reported in a table of their own, with the age of the rollup beside them.

**Optional and deferred:** a Kafka-to-TimescaleDB sink, compressed rollups, direct compression on insert, 10,000,000 records.

## 10. Resources and stopping

Measured on 2027-01-01: the Docker machine (OrbStack) has 8 CPUs and 11.7 GiB, with a container of another project running. 278 GiB of disk are free.

| | Limit |
|---|---|
| Benchmark container | 4 CPUs, 3 GiB, one at a time |
| `np-bench` | 1.5 GiB |
| `data/bench/` | 2 GiB |
| Each benchmark volume | 5 GiB; all three together 10 GiB |
| One query, one load | 60 s, 10 min |
| Before a start | 8 GiB of available memory and 20 GiB of free disk on the Mac, no other container running |

**Stop and report, do not work around:** a limit is reached; a container is killed for memory; an answer is wrong; the medians of the three rounds of one query differ by more than a factor of 2. After the 100,000 tier, the size of its tables and indexes and its load and query times are multiplied by ten. The 1,000,000 tier starts only if that stays within the limits.

**Isolation.** A Compose project of its own, `networkpulse-bench`, in `benchmarks/compose.yaml`, with its own volumes, its own password file and the ports 15432 and 18123 on 127.0.0.1. The harness refuses any other project name. New rounds create a new **database** in the same volume, so no volume has to be deleted. A finished round's database is dropped after its results are saved; only databases whose name starts with `bench_` are ever dropped. Whether the benchmark volumes are removed at the end is decision D7. The volumes of M2 and M3 are never mounted, reset or deleted.

## 11. Phases and Linear issues

One final gate, Gate 4. The milestone "M4 — TimescaleDB and storage benchmarks" exists in Linear.

| Phase | Issue | Result |
|---|---|---|
| 1 | M4-A — Isolated setup, dataset and correctness | Compose file, `np-bench` load and check, section 15 settled, fixtures and the 10,000 tier pass in all configurations |
| 2 | M4-B — Storage comparison (M4a) | Tuning step, tiers of 100,000 and 1,000,000, track B, crash test |
| 3 | M4-C — TimescaleDB lifecycle (M4b) | E1 to E5 |
| 4 | M4-D — Evidence, regression and notes (Gate 4) | Report, ADR-008 outcome, runbook, learning notes, prepared exercise |

If section 15 shows that a central assumption is wrong, phase 1 ends with a report to the owner instead of a silent change.

Files: `benchmarks/` (Go module, SQL files, Compose file, settings), `tests/m4/`, `docs/runbooks/m4-benchmarks.md`, `docs/reviews/m4-impl/`, and new `m4-*` targets in the `Makefile`.

## 12. Acceptance criteria

| ID | Criterion |
|---|---|
| AC1 | **Input:** running the commands again gives files with the recorded SHA-256 (for M4b, with its recorded base time), and `np-eval` reports `complete` for all ten parts of each tier |
| AC2 | **Stored content:** in all four configurations and every tier, the rows read back give exactly the expected events and payload hashes |
| AC3 | **Answers:** Q1 to Q4 equal the expected results exactly in all configurations and tiers, for all parameter sets |
| AC4 | **Fixtures:** 60 complete fixtures equal M1's aggregates on track B, and without duplicates on track A in all four configurations; 11 conflicted ones are refused |
| AC5 | **The harness notices errors.** Each of these is put in by hand and stops the run: `<=` instead of `<` at the end of a range; `percentile_cont`; one row missing; one row twice; one changed value |
| AC6 | **Retry:** after I4, all engines give the same answers as before, in ClickHouse with merges stopped and after settling. Physical and logical counts are reported. A conflicting version is found in every engine, also if only its time differs |
| AC7 | **Durability:** in both classes, all confirmed rows are there after SIGKILL right after the last confirmation. The flush counters show the difference between the classes. The report claims nothing more |
| AC8 | **Isolation:** PostgreSQL has an empty `shared_preload_libraries` and no extension; TimescaleDB has no workers and no columnstore policy; telemetry is off; ports are on 127.0.0.1 only; a start is refused while another container runs |
| AC9 | **Record:** each result has versions, digests, effective settings, batch size, class, tier, round and commit. The report can be made again from the raw files |
| AC10 | **Measurement:** three rounds in the planned order, all samples kept, and every conclusion follows the rule in 8.4 |
| AC11 | **Resources:** CPU, memory, disk and size are reported for every configuration, and no limit of section 10 was exceeded |
| AC12 | **Chunks and columnstore:** E1 and E2 give correct answers in all variants |
| AC13 | **Rollups:** E3 and E4 as described, including the rollup that is old before the refresh and the percentile counterexample |
| AC14 | **Retention:** E5 as described: correct with the contract, the loss shown when it is broken, and the single late row |
| AC15 | **Regression:** `verify-approved`, `test-rust`, `test-go`, `m2-test` and `m3-test` pass. No file changed in `engine/`, `simulator/`, `ingest/`, `api/`, `contracts/`, `infra/`, the fixtures or the approved tests. The volumes of M2 and M3 still exist |
| AC16 | **Report:** raw and rollup, tracks A and B, and both durability classes are never mixed in one table. Limits are stated next to the results |

An experiment that contradicts an expectation in section 9 is a **result**, not a failure. It is recorded, and the learning notes explain it.

`m2-test` and `m3-test` reset the local topic and tables, as they always do. They run only if the owner agrees at that point (D8).

## 13. Effort

| | Estimate | Basis |
|---|---|---|
| Agent, writing code, SQL, tests and documents | 15 to 30 minutes of generation | About 100,000 to 200,000 tokens, including corrections |
| Agent, waiting for machines | 3 to 5 hours | About 2.5 h for three rounds of both tiers, 30 to 45 min for E1 to E5, about 25 min for the M1 to M3 regression (19 min measured for M2 and M3), the rest for reruns |
| Owner, reading and deciding | Half a day | Proposal, evidence, Gate 4 |
| Owner, learning | 2 to 3 days | Notes, query plans, repeating two or three experiments by hand |
| Owner, exercise | Half a day, deferred | Section 14 |

The Master Plan assumed 5 to 7 learning days for M4. These are estimates, not commitments; the machine times have not been measured.

## 14. Deferred exercise

Prepared in phase 4, done after the project is built: predict from the schema alone which configuration reads the least data for a new query ("devices with more than 5% loss in any hour"), write it for all engines, and check the prediction with the query plans. Then break the retention contract and repair the rollup.

## 15. To be proven first in phase 1

| # | Assumption | Evidence so far | If it is wrong |
|---|---|---|---|
| P1 | The image runs as plain PostgreSQL without preload and without its start scripts | Its Dockerfile is based on the official image | Use `postgres:18.7-alpine`, and report the difference |
| P2 | `percentile_disc` is allowed in a continuous aggregate | TimescaleDB's own tests use `MODE() WITHIN GROUP` there | E3 uses sums only, and says so |
| P3 | `ON CONFLICT DO NOTHING` works on converted chunks with the three-column key | Documentation | E2 reports it; M4a is not affected |
| P4 | `percentile_disc` and sums are exact on the columnstore path | To be shown by AC3 | The path is excluded and documented |
| P5 | The container can read its own `cpu.stat`, `memory.peak` and `io.stat` | Cgroup v2 is in use | `docker stats`, with its lower precision |
| P6 | ClickHouse accepts the three flush settings per table | They exist in the source of this version | Set them in the server configuration |
| P7 | Chunks of one day start at midnight UTC | To be seen in `timescaledb_information.chunks` | Record the real limits |

## 16. Risks

| Risk | Answer |
|---|---|
| **`build/` is full:** 38 MiB below M1's 2 GiB limit today. `verify-approved` will probably refuse to start | D6. M4 itself writes nothing large there |
| Other projects use the same virtual machine | Preflight check; the owner decides what to stop |
| The Mac has fast and slow cores, and the client competes with the database | 4 of 8 CPUs for the container, three rounds, the rule in 8.4 |
| The dataset is regular and its values are random, so compression differs from real telemetry | Said next to every size |
| 100 devices are few | Said in the report. More devices would favor other keys |
| The author tunes the engine they know best | The same budget for each, all attempts recorded, independent review |
| The TimescaleDB image was not scanned for vulnerabilities | Loopback only, synthetic data, stopped after use. Same accepted limit as in M3 |

## 17. Decisions of the owner

The owner approved all nine as recommended on 2027-01-01.

| # | Decision | Recommendation |
|---|---|---|
| D1 | Approve this specification with amendments A1 to A4, and phases 1 to 4 up to Gate 4 | Yes, after the review findings are settled |
| D2 | Download `timescale/timescaledb:2.32.3-pg18` (about 430 MB) and accept the Timescale License for private use | Yes |
| D3 | Same image for PostgreSQL and TimescaleDB, instead of M3's `postgres:18.7` | Yes |
| D4 | 1,000,000 records as the largest tier; no 10,000,000, no approximate percentiles, no live sink | Yes |
| D5 | One final gate | Yes. The stop after phase 1 applies only if an assumption fails |
| D6 | Delete `build/gocache` (181 MiB, built again when needed) before the M1 regression | Yes, once, at that point |
| D7 | Benchmark volumes after Gate 4 | Keep until acceptance, then the owner removes them with a documented command |
| D8 | Run `m2-test` and `m3-test` at the end, which reset the **contents** of the local topic, tables and registry, but delete no volume | Yes |
| D9 | Create the Linear milestone and four issues, and a branch for the work | Yes, at the start of phase 1 |

## 18. Sources

- TimescaleDB 2.32.3: [changelog](https://github.com/timescale/timescaledb/blob/2.32.3/CHANGELOG.md), source of that tag, [image build files](https://github.com/timescale/timescaledb-docker)
- TimescaleDB documentation: [chunk size](https://www.tigerdata.com/docs/learn/hypertables/sizing-hypertable-chunks), [real-time aggregates](https://www.tigerdata.com/docs/learn/continuous-aggregates/real-time-aggregates), [refresh policies](https://www.tigerdata.com/docs/build/continuous-aggregates/refresh-policies), [retention with aggregates](https://www.tigerdata.com/docs/learn/data-lifecycle/data-retention/data-retention-with-continuous-aggregates), [dropping data](https://www.tigerdata.com/docs/build/continuous-aggregates/drop-data)
- PostgreSQL 18.7: [`orderedsetaggs.c`](https://github.com/postgres/postgres/blob/REL_18_7/src/backend/utils/adt/orderedsetaggs.c), [WAL settings](https://www.postgresql.org/docs/18/runtime-config-wal.html)
- ClickHouse 26.8.82.12: [`MergeTreeSettings.cpp`](https://github.com/ClickHouse/ClickHouse/blob/v26.8.82.12-lts/src/Storages/MergeTree/MergeTreeSettings.cpp), [`Settings.cpp`](https://github.com/ClickHouse/ClickHouse/blob/v26.8.82.12-lts/src/Core/Settings.cpp)
- This project: Master Plan v0.4 sections 5 to 7; `docs/reviews/M0_CONSOLIDATED_REVIEW.md`, C09; `docs/reviews/m3-impl/GATE_3_EVIDENCE.md`
