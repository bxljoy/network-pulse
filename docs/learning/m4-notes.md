# M4 Learning Notes: four ways to store the same telemetry

To operate it, see `docs/runbooks/m4-benchmarks.md`. All numbers: `docs/reviews/m4-impl/M4_RESULTS.md`. What they allow us to conclude: `docs/reviews/m4-impl/GATE_4_EVIDENCE.md`.

## The shape of the work

```text
np-gen, np-eval     the same programs as in M1: input and right answers
benchmarks/
  dataset.go        ten parts, the questions, the expected answers
  schemas.go        every table that was tried        sql/   every query
  postgres.go       PostgreSQL and TimescaleDB       clickhouse.go
  check.go          read everything back, fixtures, deliberate errors
  docker.go         one container at a time, and what it costs
  measure.go        rounds, tuning, retry, crash     lifecycle.go   E1 to E5
  report.go         raw lines -> tables
```

Start with `schemas.go` and `sql/`. Then read `check.go` before `measure.go`: that is also the order in which the program works.

## 1. What each layout makes cheap

One million rows. Q1 wants one hour of all 100 devices (6,000 rows), Q2 one day of one device (1,440 rows).

| | Finds Q1 by | Time | Finds Q2 by | Time |
|---|---|---|---|---|
| PostgreSQL | index on time | 0.9 ms | index on device and time | 2.2 ms |
| ClickHouse | reading one part completely | 15.5 ms | sorting key starts with the device | 5.3 ms |

ClickHouse's table is sorted by device first. One hour is then spread over the whole part, in small pieces, so it reads everything. Its sorting key is its only real index, and there is only one. With a key that starts with the hour, Q1 became 3 times faster, and Q2 2 times slower. Nothing was gained; the price moved.

PostgreSQL can have both orders, because an index is a second copy of some columns. That copy costs something too: 170 MiB of indexes next to 191 MiB of table.

For Q3 and Q4, which read everything, the picture turns around. A row store must read whole rows, hashes included, to add up four numbers. A column store reads only the columns it needs.

## 2. A percentile is not a sum

Q4 is Q3 plus exact p95 and p99. The difference between them is the price of exactness: every value of a group must be kept and ranked.

| | Q3 | Q4 |
|---|---|---|
| PostgreSQL | 134 ms | 475 ms |
| ClickHouse | 44 ms | 58 ms |

PostgreSQL sorts the one million rows by region, hour and latency. ClickHouse collects one small array for each group and sorts 600 values at a time.

The same property breaks rollups. Sums of hours give the sum of the day. But in all 70 region-days of experiment E3, both the average and the maximum of the hourly p95 differed from the true p95 of the day. For region-01 on the first day: 953,817 µs is right, the average gives 941,047, the maximum 986,567. All three look plausible, and that is the danger.

## 3. The planner can be wrong, and then a benchmark measures its mistake

PostgreSQL was allowed to use four CPUs for Q3 and used one. The plan shows why:

```text
HashAggregate  (cost=... rows=100000 ...) (actual time=... rows=1670 ...)
```

It cannot know how many different hours `date_bin` will produce, and guessed 100,000 groups. Combining that many groups from several workers looked expensive, so it worked alone. This corrects the guess:

```sql
CREATE STATISTICS windows ON region, (date_bin(...)) FROM observations;
ANALYZE observations;
```

In a side check, Q3 then took 45 instead of 133 ms and was level with ClickHouse. It did so with 3.7 CPUs; ClickHouse needed 1.7, and half of the CPU time. Equal waiting time is not equal work. So "ClickHouse is 3 times faster at Q3" is true for the tested configuration, and is **not** a law about row stores and column stores. Q4 did not change: `percentile_disc` cannot be split between workers.

The lesson is the method. The times alone looked convincing. Only the question "why one CPU?" and the plan showed what had really been measured. Always compare estimated and actual rows.

## 4. "OK" promises different things

| Class | The server says OK when the data is ... | Survives a killed process | Survives a power cut |
|---|---|---|---|
| F | handed to the disk, with a request to flush | yes, tested | intended, not tested |
| W | handed to the operating system | yes, tested | no promise |

ClickHouse's default is W, PostgreSQL's is F. A comparison of the defaults compares two promises: ClickHouse then loads 100,000 rows 3.1 times faster than PostgreSQL. With the same promise it is 1.4 times in class F and 2.8 times in class W.

SIGKILL cannot tell the classes apart, because Linux keeps written data when a process dies. The flush counters can: 0 in class W, at least one for each batch in class F. A test that passes in both cases proves less than it seems to.

Batch size matters as much. With batches of 1,000 rows, ClickHouse in class F needed 1,634 flushes instead of 153, and became the slowest. Every insert creates a part with many files. PostgreSQL appends to one log.

## 5. Removing duplicates: pay now or pay later

Track B must survive a retry.

| | Pays when | The price, 100,000 rows |
|---|---|---|
| PostgreSQL, TimescaleDB | writing: a unique index on two hashes | loading is 3 times slower; indexes grow from 9 to 21 MiB |
| ClickHouse | reading: every query groups by event first | Q3 is 2 times slower |

After the whole dataset was sent twice, ClickHouse held 200,000 rows, also after it was left alone to merge. `ReplacingMergeTree` removes copies **at some later merge**, and no merge came. So the query must always remove them itself.

And what is a duplicate? `UNIQUE (event_id)` with `DO NOTHING` would silently keep the first of two contradicting versions. With the payload hash in the key, a copy disappears and a contradiction stays visible.

## 6. The columnstore inside PostgreSQL

Converted chunks need 75 instead of 280 MiB. Without the two hash columns, which nobody can compress, it is 13 bytes per row instead of 227. ClickHouse reaches 10.

A trap here: ClickHouse's own statistics say 58.6 MiB for the two hash columns, but 1,000,000 × 64 bytes are 61.0. Small parts are stored in a compact format, with all columns in one file, and report 0 for each column. The first version of the report believed the number and printed 13. Check a measured value against what you can calculate.

The price shows when old data changes (E2, 100,000 rows):

| | Rowstore | Columnstore |
|---|---|---|
| 1,000 late rows | 16 ms | 368 ms |
| Replay of 10,000 known rows | 48 ms | 1,855 ms |

To check the unique key, TimescaleDB must look into the compressed batches. The results stay right; only the time changes. So: convert a chunk when late data has become rare, not when the chunk ends.

Chunk size (E1): 167 chunks of one hour were worse than 7 of one day. Planning Q3 took 7.5 instead of 0.4 ms, and the size grew from 75 to 116 MiB, because a compressed batch of 60 rows compresses worse than one of 1,000. One hour did help Q1, where the chunk is exactly the question.

## 7. A rollup is a cache, and caches become wrong

The hourly rollup answers in 2.3 ms what takes 33 ms from raw data. What keeps it right:

- **Late rows** make it old. Real-time aggregation does not help: it only adds hours that are *newer* than the last refresh. The 1,000 late rows were spread over all 167 hours, and only the newest hours, which still came from raw data, were right before the next refresh.
- **Retention** deletes raw data, and that counts as a change. A refresh over that time recalculates it from nothing, and the history disappears: 480 of 1,670 windows were lost with one harmless-looking command.
- **One very late row** is worse than none. It arrived after its chunk was dropped. A refresh of its hour replaced a complete result of 60 observations by 1.

The rule that prevents all three:

```text
accepted lateness  <=  how far back the refresh looks  <  how long raw data lives (minus one chunk)
```

How much is lost depended on details: whether an old chunk existed, and whether the refresh worked in batches. Do not learn those details. Learn the rule.

## 8. Small things that were surprising

- With `tsdb.hypertable`, TimescaleDB also creates a background job that converts old chunks. Our data is a year old, so it could have run in the middle of a rowstore measurement.
- ClickHouse combines small inserts and remembers filter results by default. Both are good ideas and both make a benchmark measure something else.
- A benchmark needs a guard against its surroundings. In this one the Mac was unplugged once, and containers of another project started several times. Without the checks, those numbers would be in the report.
- The first version of the memory check counted `np-bench`'s own data against it.
- `percentile_disc` is the nearest rank, M1's definition. `percentile_cont` interpolates. They differ by a few values in every group, and no error message tells you.

## 9. Exercises, for later

Use a database of your own, as described in the runbook.

1. **Predict, then look.** New question: which devices lost more than 5% of their packets in any hour? From `schemas.go` alone, write down which of the four configurations reads the least data, and why. Write the query for all of them, and compare your prediction with `EXPLAIN (ANALYZE, BUFFERS)` and `EXPLAIN indexes = 1`.
2. **Repair a rollup.** Run the steps of `policies` and `wrongRefresh` in `lifecycle.go` by hand, until hours are missing. What can still be repaired, and from where? What would you need to have kept?
3. **Change the winner.** Find a schema for ClickHouse in which Q1 takes less than 5 ms and Q2 less than 6 ms. Hint: a projection is a second copy. What does it cost in space and in loading time?
4. **Fix the estimate.** Repeat section 3 by hand. Then try the same on a hypertable. Does TimescaleDB use the statistics?
5. **Break the harness.** Change one comparison in `sql/pg_q1.sql` and run `make m4-check`. Which check finds it first? Then find a mistake that it would not notice.
6. **Rust.** Write `rank(values: &[i64], percent: u64) -> Option<i64>` with checked arithmetic, and compare it with `percentile_disc` for 1,000 random groups. Why `Option`, and why a slice and not a `Vec`?
