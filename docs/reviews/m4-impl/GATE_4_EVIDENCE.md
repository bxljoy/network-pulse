# M4 Gate 4 Evidence

**Date:** 2027-01-01 | **Specification:** `docs/plans/M4_PROPOSAL.md`, revision 0.2
**Measured commits:** `1b37549` (100,000 records), `abae0bb` (1,000,000 records, E1 to E5, crash test), the final code in the commit of this document (correctness, final code)
**Decision:** M4 accepted by the owner at Gate 4 on 2027-01-01, with the limitations in section 13. Merged with PR 19. M5 is not authorized.
**Result:** 15 of 16 criteria pass, AC9 with a small gap (V6). **AC15 is not met:** one fault test of M2 fails inside the full suite. M4 did not change any code of M2; see section 8.

All tables are in [M4_RESULTS.md](M4_RESULTS.md), which `make m4-report` makes from the raw lines in `benchmarks/results/`. This document says what they mean.

## 1. Findings

Everything below is true for **this Mac, these versions, these settings, this regular synthetic dataset with 100 devices, and data that fits into memory**. It is not a ranking.

"Faster" follows the rule of the specification: the medians of the three rounds do not overlap, and the factor is at least 1.2.

| # | Finding | 100,000 | 1,000,000 |
|---|---|---|---|
| 1 | **Short ranges (Q1, one hour of all devices):** PostgreSQL is faster than ClickHouse | 0.33 and 4.4 ms, 13× | 0.90 and 15.5 ms, 17× |
| 2 | **One device (Q2):** PostgreSQL is faster than ClickHouse | 0.46 and 2.5 ms, 5.5× | 2.2 and 5.3 ms, 2.4× |
| 3 | **Full scan with sums (Q3):** ClickHouse is faster than the three others, as configured. **Read section 2 with this** | 10.2 and 16 to 18 ms, 1.6× | 44.5 and 134 to 139 ms, 3.0× |
| 4 | **Exact percentiles (Q4):** ClickHouse is fastest, the TimescaleDB columnstore second | 13, 31, 42 ms | 58, 294, 475 ms |
| 5 | **Rowstore of TimescaleDB and PostgreSQL:** no difference shown for Q3 and Q4; PostgreSQL 1.2 to 1.3× faster for Q2, and 1.2× for Q1 only in the small tier | | |
| 6 | **Size:** both column stores are about 4 to 5 times smaller than PostgreSQL with its indexes | 7, 9 and 29 MiB | 71, 75 and 361 MiB |
| 7 | **Loading, track A, class F:** ClickHouse has the highest rate with batches of 10,000 and the lowest with batches of 1,000 | 522 and 384; 138 and 222 thousand rows/s | 545 and 334 |
| 8 | **Retry-safe loading, track B:** ClickHouse loads 3.7× more rows per second than PostgreSQL; PostgreSQL then answers Q3b 1.4× faster | 499 and 133; 21.7 and 15.9 ms | not measured |

No engine is best at everything, and the order changes with the question. At 100 devices and a million rows, every configuration answers every query in less than half a second.

## 2. What limits these findings

1. **Finding 3 is partly about a wrong estimate.** PostgreSQL guesses 100,000 groups instead of 1,670 and therefore uses one CPU, while ClickHouse used 1.7. With extended statistics, a one-line change outside our tuning budget, PostgreSQL's Q3 took 44.6 ms instead of 134, close to ClickHouse's 44.5. It pays with CPU: 3.7 CPUs and 166 ms of CPU time for each query, ClickHouse 1.7 CPUs and 78 ms. Q4 did not improve (479 and 471 ms). This side check was made once, after the rounds. TimescaleDB makes the same kind of wrong guess; whether it can be corrected there was not tested.
2. **Q2 in the TimescaleDB columnstore is unstable** at 1,000,000 records: the round medians go from 1.39 to 2.41 ms. That is inside the stop rule (factor 2). The rule allows "1.4× faster than the rowstore", but the single pass in E1 shows the opposite (2.23 and 1.93 ms). Treat this pair as undecided.
3. **PostgreSQL has a covering index for Q2 at 1,000,000 records,** because the tuning rule accepted it. TimescaleDB was offered other alternatives and has none. So finding 5 for Q2 at this size is not only about the extension.
4. **ClickHouse could win Q1's race differently.** With a sorting key that starts with the hour, Q1 took 4.8 instead of 15.5 ms, but Q2 2.3 times longer. The rule refused it. A projection was not tried.
5. **Hashes dominate the sizes.** 64 random bytes in each row cannot be compressed. Without them, ClickHouse needs 10 bytes per row at 1,000,000 records, the TimescaleDB columnstore 13, and the row stores 227 and 312. Random values in the other columns also compress worse than real telemetry would; regular times compress better.
6. **Small differences cost more than they look.** ClickHouse's fixed cost over HTTP is 0.45 ms, PostgreSQL's 0.1 ms.
7. **Loading 100,000 rows takes 0.2 to 1.3 seconds,** so each number comes from three short runs. In one round, ClickHouse needed 1.33 instead of 0.71 s for the small batches. Memory has only one or two samples there, and none in two blocks of less than 0.1 s.
8. **Throughput** comes from four clients that wait for their answers, on the same Mac. It says nothing about overload.
9. **Nothing was cold.** "After restart" means that only the database's own cache was empty. One thing did go to disk: Q4 in PostgreSQL and in TimescaleDB's rowstore sorts 63 MB in temporary files, because `work_mem` is 64 MB. The columnstore reads rows that are already partly sorted, and needs no such file. How much of finding 4 comes from this was not measured.

## 3. Durability

| | Class F: flush requested | Class W: written |
|---|---|---|
| Flushes while loading 100,000 rows in 10 batches | PostgreSQL 13, TimescaleDB 13, ClickHouse 153 (files and folders) | 0 in all three |
| 100,000 confirmed rows after SIGKILL, 0.15 to 0.2 s after the last confirmation | all there | all there |

**Shown:** a dead database process loses no confirmed row in either class, and the servers ask for flushes in class F and not in class W.
**Not shown:** that class F survives a power cut, or a crash of the virtual machine or the Mac. Nobody tested whether a flush inside the container reaches the disk. The classes are comparable by configuration, not proven equal.

M2 and M3 run ClickHouse in class W. M4 changes nothing there.

## 4. Lifecycle experiments

| ID | Expected | Seen |
|---|---|---|
| E1 | Very small chunks plan more slowly and compress worse; one chunk may be best | Yes. 167 chunks: planning Q3 in the columnstore 7.5 instead of 0.4 ms, size 116 instead of 75 MiB. One chunk and seven chunks are close. Small chunks did make Q1 faster in the columnstore (0.76 and 2.07 ms) |
| E2 | Same answers, no duplicates, a price for late rows | Yes. 1,000 late rows: 16 ms into the rowstore, 368 ms into the columnstore. Replay of 10,000 rows: 48 and 1,855 ms |
| E3 | Hourly rollup equals `np-eval`; the day from sums equals raw; percentiles cannot be rolled up | Yes. In all 70 region-days both the average and the maximum of hourly p95 are wrong. The rollup answers in 2.3 ms, raw data in 33 ms |
| E4 | Late rows make the rollup old, also with real-time aggregation; a refresh repairs it | Yes. 99,034 of 100,000 observations before the refresh, equal to `np-eval` after it |
| E5 | The contract protects the rollup; a refresh over dropped data destroys it | Yes. After both policies all 1,670 windows were right, although 28,800 raw rows were gone. A refresh of everything then removed 480 windows |

Two things were **not** expected. After one very late row had brought a chunk back, the same wrong refresh removed 300 windows instead of all 480, because a refresh without a start works in batches from the oldest existing chunk (my reading of the source of 2.32.3). And refreshing the hour of that row replaced 60 observations by 1, and removed that hour for the nine other regions (1,670 windows became 1,661). The contract prevents all of this. It does not repair it.

Every experiment ran once in its recorded form. The times are single values, except where a median is named.

## 5. Recommendations by workload (outcome of ADR-008)

| Workload | Recommendation for this project | Based on |
|---|---|---|
| History of telemetry, analysis over many devices | **Keep ClickHouse.** Smallest together with the columnstore, fastest for exact percentiles, fast retry-safe loading | Findings 3, 4, 6, 8 |
| Device registry and other small data with rules and transactions | **Keep PostgreSQL** | ADR-001; not measured here |
| Dashboards that ask for short ranges or one device, many times a second | At this size every engine is fast enough. If it became the main load, PostgreSQL or TimescaleDB, or a second sorting order in ClickHouse | Findings 1, 2, throughput |
| Telemetry next to relational data, in one PostgreSQL, with little operation | TimescaleDB is reasonable: columnstore for old chunks, rowstore while late data still arrives | Finding 6, E2 |
| Repeated region and hour reports | A rollup, in any engine, with a written contract for lateness, refresh and retention. Never roll up percentiles | E3 to E5 |
| Exact percentiles over much raw data | A column store | Finding 4 |
| Many small inserts | Collect them into larger batches first, above all for ClickHouse | Finding 7 |

**Nothing found here requires a change of the architecture.** ClickHouse stays the canonical history, PostgreSQL the registry, and TimescaleDB an isolated experiment.

## 6. Acceptance criteria

| ID | Result | Evidence |
|---|---|---|
| AC1 | Pass | `make m4-dataset` makes all 30 files again with the SHA-256 in `benchmarks/dataset.json`; `np-eval`: all `complete`. For M4b, commands, base time and hashes are in `lifecycle.jsonl` |
| AC2 | Pass | All rows read back and their M1 hash rebuilt from the stored columns: 10,000 tier in `check.jsonl`, the other tiers in every round before measuring and again after the conversion |
| AC3 | Pass | Q1 to Q4 with all parameter sets, all tiers and configurations. Every timed answer was compared too |
| AC4 | Pass | 60 complete fixtures on tracks A and B, 11 conflicted ones refused, in all four configurations |
| AC5 | Pass | 5 errors, seen by 8 checks in each engine. Wrong rows are noticed by the read-back and by the answers |
| AC6 | Pass | Same answers after the replay in all nine runs. ClickHouse held 200,000 rows for 100,000 events with merges stopped **and** after settling: no merge came in that time. Both conflicting versions were found every time |
| AC7 | Pass | Section 3 |
| AC8 | Pass | Checked at every start from the server's own settings and the container's port bindings. A start was refused while another container ran, by a test and several times for real |
| AC9 | Pass, with a gap | `environment` lines, and the commit in every line. The recorded rounds do not list three settings that were sent with every ClickHouse request; see V6. The report needs only files that are in Git |
| AC10 | Pass | Three rounds in the planned order, 90 samples for each query, all kept (throughput as counts in steps of 10 µs) |
| AC11 | Pass | Section 7, and V7 |
| AC12 to AC14 | Pass | Section 4 |
| AC15 | **Not met**, accepted by the owner as a regression limitation | Section 8 |
| AC16 | Pass | `M4_RESULTS.md` has separate tables for raw and rollup, for tracks A and B, and for classes F and W |

The assumptions of section 15 hold: P1 (`environment`), P2 (E3), P3 (E2), P4 (AC3, AC4), P5 (all resource tables), P6 (flush counters, `SHOW CREATE TABLE`), P7 (chunks start at midnight UTC).

## 7. Resources

The highest values of **all** recorded runs, including tuning and side checks. In the rounds alone: 489 MiB of memory, 854 MiB for a volume, 4.6 s for a load.

| | Highest | Limit |
|---|---|---|
| Own memory of a container | 622 MiB, while converting to the columnstore | 3 GiB |
| `np-bench` | 1,177 MiB | 1.5 GiB |
| One benchmark volume | 871 MiB | 5 GiB |
| All three volumes, sum of the highest values of each | 1.7 GiB | 10 GiB |
| `data/bench/` | 444 MiB | 2 GiB |
| Slowest single query | 0.54 s | 60 s |
| Slowest load with settling | 8.2 s | 10 min |

No container was killed for memory. CPU, memory and disk for every configuration are in `M4_RESULTS.md`.

## 8. Regression

| Command | Result |
|---|---|
| `make verify-approved` | Pass: 885 files |
| `make test-rust`, `test-go`, `lint` | Pass: 58 Rust tests, all Go packages |
| `make m3-test` | Pass, 3 min 57 s |
| `make m2-test` | **Fails, 3 of 3 runs,** always in `test_ac11_sigterm_during_an_outage`. Storage, producer and end-to-end tests pass. The suite stops at the failure, so the load test did not run |
| That test alone | Passes, 6 of 6 |
| `make m2-test-load` alone | Pass: 100,000 records equal `np-eval` |

**What happens in the failing test.** It stops ClickHouse while `np-ingest` is inserting, and waits for the log line `insert_retry`. In the failed runs ClickHouse, while shutting down, answered the open insert with `503` (once) or with code 394, `QUERY_WAS_CANCELLED` (twice). M2 retries only network errors and six known codes. For any other error `np-ingest` stops without a commit, exit code 4. Specification M2, section 6.6, says so: "An error that is wrongly treated as permanent costs a restart, not data."

**What is known:** `git diff 6e0b62b -- engine simulator ingest api contracts infra tests` is empty, and images and Docker version are the same. The same suite passed at 14:35 on this day, before M4. The answer depends on the moment at which ClickHouse stops.
**What is not known:** why it now fails in every full run and never alone. Load from another project was suspected; the third run had no other container and failed too. In the second run, two more tests failed in their setup because `docker system df` and `du` returned an error; that did not come back.

**Decided by the owner on 2027-01-01:** accepted as a limitation, and still **not met**. The investigation and any fix belong to M5, issue XIA-163; until then no M2 code changes. The raw logs are in [m2-regression/](m2-regression/README.md). The question was whether this is accepted as a limitation of M2, or `np-ingest` should treat these two answers as temporary. That would be a small change of M2 (`ingest/src/store.rs`, `is_temporary`), which the mandate for M4 does not allow. It means that stopping ClickHouse can also stop the consumer, which then has to be started again. Nothing is committed that was not stored.

`build/gocache` was deleted once before the regression, as approved in D6. `m2-test` and `m3-test` reset their topic, tables and registry, as approved in D8. All six volumes still exist.

## 9. What went wrong, and what was done

| Event | Effect |
|---|---|
| The Mac was unplugged at 16:28:01, during the last ClickHouse tuning attempt | No recorded round was affected. ClickHouse's tuning was repeated on mains power with the same result; both are kept. The harness now also checks the power at the end of each engine |
| Containers of another project started during runs | The harness noticed each time and discarded the run. Those containers were never touched |
| The first rounds stopped at a wrong catalog name and at a memory check that counted `np-bench`'s own data against the limit | Fixed before the recorded rounds. A rehearsal on the small tier was added |
| The tuning of 100,000 records ran before the blocks for CPU and memory were made longer | Times and choices are not affected; the CPU and memory lines in `tuning-100k.jsonl` are poor and are not used |

## 10. Differences from the specification

| # | What | Why |
|---|---|---|
| V1 | No folder `tests/m4/` | The tests need no second language: unit tests are in `benchmarks/bench_test.go`, tests with databases are `np-bench check` |
| V2 | An additional side check with `CREATE STATISTICS` | A reader would otherwise misread finding 3. It is kept apart from the comparison |
| V3 | ClickHouse's tuning for 1,000,000 records was repeated | See section 9. No round of that tier had been recorded |
| V4 | The size of the hash columns is calculated for ClickHouse | Its compact parts keep all columns in one file and report 0 for each. The value is exact, because the columns are not compressed. Until the review, the report used ClickHouse's own, too low number at 1,000,000 records (B1) |
| V5 | The memory reserve of 8 GiB covers `np-bench` and the container together | Otherwise the data that `np-bench` has loaded would count against its own reserve |
| V6 | The `environment` lines of ClickHouse do not show `max_threads`, `use_query_cache` and `wait_end_of_query` | Found by the review (I2). The harness asked only for changed settings. The code of the measured commits sends all three with every request (`chSettings`), so the numbers stay. The code now records them, for later runs |
| V7 | `memory.peak` was not read | It includes the page cache, and the kernel never lets it pass the limit, so it proves little. The harness checks instead that the kernel killed no process (`oom_kill 0`) |

## 11. Review

One independent, read-only review by Antigravity with Gemini Neon High: **changes required**, with 1 blocking, 4 important and 3 optional findings. All were checked against code and raw data, all were confirmed, one with a correction, and all are resolved: [M4_IMPL_REVIEW_CONSOLIDATED.md](M4_IMPL_REVIEW_CONSOLIDATED.md). No measurement had to be repeated. One number changed: ClickHouse needs 10, not 13, bytes per row without the hashes. As agreed, there was no second review, so nobody else has checked the fixes.

## 12. Accepted or remaining risks

1. Everything in section 2.
2. The TimescaleDB image was not scanned for known vulnerabilities. It ran on loopback with synthetic data, and is stopped.
3. TimescaleDB's columnstore, rollups and policies are under the Timescale License, not open source. The owner accepted it for private use. Nothing of it is in this repository.
4. The three benchmark volumes stay until M4 is accepted. The runbook has the command that removes them, and only them.
5. `build/` stays close to M1's limit of 2 GiB.
6. **New, in M2:** stopping ClickHouse can stop the consumer (section 8). M2's known risks I1 and I2 and M3's limits are unchanged.
7. The exercises are prepared in `docs/learning/m4-notes.md` and deferred, as agreed.

## 13. Owner's decision, 2027-01-01

The owner approved M4 and the merge of PR 19, and accepted these limitations:

1. **AC15 stays recorded as NOT MET.** It is an accepted regression limitation, not a pass. Follow-up: XIA-163, in M5.
2. **AC9:** the measurement records are incomplete (V6), a documented limitation of the evidence.
3. Durability after a power loss was not tested.
4. Nothing was measured with a cold cache.
5. Each lifecycle experiment was recorded once.
6. Results depend on the query planner and its statistics (section 2, item 1).
7. Queries for one device in the TimescaleDB columnstore were unstable (section 2, item 2).
8. The fixes after the review were checked only by their author.

Benchmarks are not repeated only to remove these limitations. The database volumes stay.
