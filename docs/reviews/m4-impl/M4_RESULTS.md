# M4 results, generated from the raw measurements

Made by `np-bench report` from `benchmarks/results/*.jsonl`. Do not edit by hand. The reading of these numbers, and their limits, are in [the evidence](GATE_4_EVIDENCE.md).

Times are in milliseconds unless the header says otherwise. Percentiles are nearest ranks. A value like `1.2 (1.1–1.4)` is the median of the three rounds with the lowest and the highest round.

## Where the numbers come from

| Service | Version | Image |
|---|---|---|
| postgres | 18.7 | `timescale/timescaledb:2.32.3-pg18@sha256:4deb92527e98…` |
| timescaledb | 18.7, TimescaleDB 2.32.3 | `timescale/timescaledb:2.32.3-pg18@sha256:4deb92527e98…` |
| clickhouse | 26.8.82.12 | `clickhouse/clickhouse-server:26.8.82.12@sha256:1cf438021046…` |

Each container: 4 CPUs, 3 GiB, no swap (memory and swap limits are equal: true). Host: Apple M3, macOS 27.2.1, Docker 29.8.2, virtual machine: 8 CPUs, 12599861248 bytes, 7.2.12-orbstack-00394-gbecdd6130068. Client: go1.27.5.

All effective settings are in the `environment` lines of the raw files, and the commit is in every line.

## 100,000 records

### Query time, track A, raw data, warm

| Query | Configuration | Median | Round medians | p95 | Min | Max | Samples |
|---|---|---|---|---|---|---|---|
| Q1 | PostgreSQL | 0.33 | 0.32–0.34 | 0.41 | 0.28 | 0.55 | 90 |
| Q1 | TimescaleDB rowstore | 0.41 | 0.40–0.42 | 0.48 | 0.36 | 0.53 | 90 |
| Q1 | TimescaleDB columnstore | 0.70 | 0.67–0.72 | 0.84 | 0.64 | 0.91 | 90 |
| Q1 | ClickHouse | 4.42 | 4.38–4.46 | 4.76 | 4.10 | 4.94 | 90 |
| Q2 | PostgreSQL | 0.46 | 0.45–0.47 | 0.50 | 0.29 | 0.55 | 90 |
| Q2 | TimescaleDB rowstore | 0.56 | 0.55–0.56 | 0.60 | 0.39 | 0.67 | 90 |
| Q2 | TimescaleDB columnstore | 0.60 | 0.57–0.62 | 0.68 | 0.33 | 0.72 | 90 |
| Q2 | ClickHouse | 2.52 | 2.49–2.55 | 2.71 | 2.22 | 2.84 | 90 |
| Q3 | PostgreSQL | 16.3 | 16.3–16.4 | 18.6 | 14.5 | 19.2 | 90 |
| Q3 | TimescaleDB rowstore | 17.9 | 17.8–17.9 | 18.2 | 16.4 | 18.8 | 90 |
| Q3 | TimescaleDB columnstore | 16.8 | 16.4–17.6 | 17.9 | 16.1 | 18.2 | 90 |
| Q3 | ClickHouse | 10.2 | 10.1–10.4 | 11.4 | 8.21 | 11.7 | 90 |
| Q4 | PostgreSQL | 42.1 | 41.5–42.3 | 43.3 | 40.9 | 51.2 | 90 |
| Q4 | TimescaleDB rowstore | 43.3 | 43.1–43.5 | 43.8 | 42.5 | 45.1 | 90 |
| Q4 | TimescaleDB columnstore | 30.8 | 30.6–30.9 | 32.1 | 30.3 | 32.7 | 90 |
| Q4 | ClickHouse | 13.3 | 13.1–13.5 | 14.6 | 11.7 | 14.8 | 90 |

Fixed cost, `SELECT 1`: PostgreSQL 0.11, TimescaleDB rowstore 0.11, TimescaleDB columnstore 0.08, ClickHouse 0.44 ms.

### What the rule allows to say

The factor is stated only if the round medians do not overlap and it is at least 1.2. Otherwise: no difference shown.

| Pair | Q1 | Q2 | Q3 | Q4 |
|---|---|---|---|---|
| PostgreSQL and TimescaleDB rowstore | PostgreSQL 1.2× faster | PostgreSQL 1.2× faster | no difference shown | no difference shown |
| PostgreSQL and TimescaleDB columnstore | PostgreSQL 2.1× faster | PostgreSQL 1.3× faster | no difference shown | TimescaleDB columnstore 1.4× faster |
| PostgreSQL and ClickHouse | PostgreSQL 13.3× faster | PostgreSQL 5.5× faster | ClickHouse 1.6× faster | ClickHouse 3.2× faster |
| TimescaleDB rowstore and TimescaleDB columnstore | TimescaleDB rowstore 1.7× faster | no difference shown | no difference shown | TimescaleDB columnstore 1.4× faster |
| TimescaleDB rowstore and ClickHouse | TimescaleDB rowstore 10.8× faster | TimescaleDB rowstore 4.5× faster | ClickHouse 1.7× faster | ClickHouse 3.3× faster |
| TimescaleDB columnstore and ClickHouse | TimescaleDB columnstore 6.3× faster | TimescaleDB columnstore 4.2× faster | ClickHouse 1.6× faster | ClickHouse 2.3× faster |

### Loading, track A, class F (flush requested), batches of 10,000

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 384 (369–387) | 258 (248–258) | 26.5 | 28.1 | 0.26 (0.25–0.27) | 56.4 (40.9–57.4) | 35.9 (35.9–35.9) | 13 (12–13) |
| TimescaleDB rowstore | 390 (382–398) | 124 (123–126) | 25.5 | 27.3 | 0.24 (0.24–0.25) | 45.2 (34.6–51.3) | 35.8 (35.8–35.8) | 13 (13–15) |
| ClickHouse | 522 (470–525) | 516 (465–518) | 19.8 | 25.2 | 0.16 (0.16–0.17) | 11.9 (11.9–11.9) | – | 153 (153–153) |

"Settled" includes `VACUUM (ANALYZE)` and `CHECKPOINT`, or the end of ClickHouse's merges. Flushes are WAL flushes, or flushed files and folders. "Disk written" counts what the container sent to the disk device; the WAL is part of it once it is flushed. ClickHouse has no WAL.

The columnstore starts as a rowstore. This is the additional cost of converting it:

| Round | Convert | Settle | CPU, s | Chunks |
|---|---|---|---|---|
| 1 | 308 | 111 | 0.30 | 7 |
| 2 | 307 | 106 | 0.30 | 7 |
| 3 | 307 | 110 | 0.30 | 7 |

### Loading, track A, class F, batches of 1,000

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 222 (220–228) | 167 (167–169) | 4.56 | 5.46 | 0.33 (0.33–0.33) | 70.8 (69.6–71.3) | 35.8 (35.8–35.9) | 102 (102–104) |
| TimescaleDB rowstore | 283 (263–284) | 110 (108–110) | 3.63 | 4.72 | 0.25 (0.25–0.26) | 68.1 (62.8–69.6) | 35.6 (35.5–35.7) | 103 (103–105) |
| ClickHouse | 138 (75–142) | 138 (75–141) | 7.73 | 19.7 | 0.60 (0.60–0.65) | 40.3 (39.9–41.1) | – | 1634 (1634–1634) |

### Loading, track A, class W (written, no flush requested), batches of 10,000

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 415 (415–418) | 316 (313–318) | 23.7 | 27.3 | 0.25 (0.25–0.26) | 0.0 (0.0–0.0) | 35.9 (35.8–35.9) | 0 (0–0) |
| TimescaleDB rowstore | 447 (443–455) | 156 (155–157) | 22.2 | 23.7 | 0.24 (0.24–0.24) | 0.0 (0.0–0.0) | 35.8 (35.8–35.8) | 0 (0–0) |
| ClickHouse | 1182 (1156–1195) | 1148 (1127–1162) | 8.41 | 9.01 | 0.12 (0.12–0.12) | 0.0 (0.0–0.0) | – | 0 (0–0) |

For PostgreSQL and TimescaleDB this is `fsync=off`, which is acceptable only in a database that may be thrown away. 0.0 MiB written does not mean that nothing was written: the data, and the WAL in the next column, were still in the memory of the operating system.

### Size after settling, track A

| Configuration | Table, MiB | Indexes, MiB | Total, MiB | Bytes per row | The two hash columns, MiB | Bytes per row without them | JSON input is larger by |  |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 20.0 | 8.7 | 28.7 | 300 | 6.3, calculated | 234 | 1.3× |  |
| TimescaleDB rowstore | 19.8 | 6.4 | 26.2 | 275 | 6.3, calculated | 209 | 1.4× | 7 chunks |
| TimescaleDB columnstore | 9.1 | 0.2 | 9.3 | 98 | 6.3, measured | 31 | 3.9× | 7 chunks |
| ClickHouse | 7.2 | 0.0 | 7.2 | 75 | 6.1, calculated | 11 | 5.1× | 5 parts |

The JSON input has 36.6 MiB. ClickHouse's own columns without compression: 12.7 MiB. TimescaleDB's rowstore is the uncompressed form of its columnstore.

### CPU and memory of the queries, track A

| Query | Configuration | CPU per query, ms | CPUs used | Processes' own memory, MiB | Page cache, MiB |
|---|---|---|---|---|---|
| Q1 | PostgreSQL | 0.09 (0.09–0.09) | 0.6 (0.6–0.6) | 91.6 (91.6–91.7) | 89.9 (11.1–121.7) |
| Q1 | TimescaleDB rowstore | 0.14 (0.13–0.14) | 0.6 (0.6–0.7) | 96.8 (94.2–97.3) | 109.1 (85.4–130.1) |
| Q1 | TimescaleDB columnstore | 0.46 (0.46–0.46) | 0.7 (0.7–0.7) | 96.5 (96.5–96.6) | 101.6 (62.0–122.7) |
| Q1 | ClickHouse | 4.11 (4.08–4.13) | 1.0 (1.0–1.0) | 158.0 (157.3–161.9) | 586.5 (136.5–587.1) |
| Q2 | PostgreSQL | 0.09 (0.09–0.10) | 0.5 (0.5–0.5) | 91.6 (91.5–91.7) | 89.9 (11.1–121.7) |
| Q2 | TimescaleDB rowstore | 0.18 (0.17–0.18) | 0.6 (0.5–0.6) | 94.2 (94.2–94.2) | 109.1 (85.4–130.1) |
| Q2 | TimescaleDB columnstore | 0.24 (0.24–0.24) | 0.5 (0.5–0.5) | 96.5 (96.5–99.4) | 101.6 (62.0–122.7) |
| Q2 | ClickHouse | 2.06 (2.04–2.07) | 0.9 (0.9–0.9) | 166.0 (163.7–171.9) | 592.2 (142.1–592.6) |
| Q3 | PostgreSQL | 14.3 (14.3–14.8) | 0.9 (0.9–1.0) | 92.6 (92.4–92.8) | 89.9 (11.1–121.7) |
| Q3 | TimescaleDB rowstore | 15.8 (15.7–15.9) | 0.9 (0.9–1.0) | 96.6 (96.6–96.6) | 109.1 (85.4–130.1) |
| Q3 | TimescaleDB columnstore | 16.3 (16.1–16.3) | 1.0 (1.0–1.0) | 99.3 (99.2–101.0) | 101.6 (62.0–122.7) |
| Q3 | ClickHouse | 11.0 (10.9–11.3) | 1.1 (1.1–1.1) | 175.2 (171.3–176.1) | 593.6 (143.5–593.9) |
| Q4 | PostgreSQL | 42.9 (42.6–42.9) | 1.0 (1.0–1.0) | 100.7 (100.6–100.7) | 89.9 (11.1–121.7) |
| Q4 | TimescaleDB rowstore | 44.4 (44.2–44.4) | 1.0 (1.0–1.0) | 103.3 (103.3–103.3) | 109.1 (85.4–130.1) |
| Q4 | TimescaleDB columnstore | 31.9 (31.7–32.3) | 1.0 (1.0–1.0) | 99.6 (99.4–100.3) | 102.4 (62.8–123.5) |
| Q4 | ClickHouse | 14.0 (13.8–14.1) | 1.1 (1.1–1.1) | 180.4 (176.1–182.4) | 594.7 (144.7–595.1) |

Memory is the highest of the samples, one every 0.2 s, for the whole container. It contains what the server keeps from earlier work, so it is not the need of one query.

Highest own memory of any container in any block: 265.3 MiB of 3,072. Largest volume: 211.1 MiB of 5,120.

### Query time, track B (retry-safe), warm. Q3 here is Q3b

| Query | Configuration | Median | Round medians | p95 | Min | Max | Samples |
|---|---|---|---|---|---|---|---|
| Q3 | PostgreSQL | 15.9 | 15.2–16.2 | 16.6 | 14.6 | 21.0 | 90 |
| Q3 | TimescaleDB rowstore | 17.9 | 17.8–18.0 | 18.4 | 16.5 | 24.2 | 90 |
| Q3 | ClickHouse | 21.7 | 21.6–21.8 | 23.9 | 19.8 | 24.5 | 90 |
| Q5 | PostgreSQL | 12.8 | 12.7–12.8 | 13.4 | 12.2 | 15.4 | 90 |
| Q5 | TimescaleDB rowstore | 27.4 | 26.9–27.7 | 28.2 | 26.2 | 32.9 | 90 |
| Q5 | ClickHouse | 12.4 | 12.4–12.5 | 14.4 | 10.8 | 15.2 | 90 |

Fixed cost, `SELECT 1`: PostgreSQL 0.07, TimescaleDB rowstore 0.08, ClickHouse 0.45 ms.

### Loading, track B, class F

First load, batches of 10,000:

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 133 (126–133) | 110 (105–110) | 75.7 | 83.8 | 0.72 (0.72–0.76) | 177.2 (143.7–177.7) | 63.0 (63.0–63.0) | 18 (17–19) |
| TimescaleDB rowstore | 136 (131–138) | 76 (74–76) | 73.3 | 81.3 | 0.71 (0.70–0.74) | 168.7 (135.0–173.6) | 63.9 (63.9–64.0) | 18 (18–19) |
| ClickHouse | 499 (495–514) | 493 (488–508) | 20.2 | 21.5 | 0.16 (0.15–0.17) | 11.9 (11.9–13.2) | – | 153 (153–153) |

The same rows again, batches of 7,000:

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 225 (212–230) | 189 (180–192) | 30.4 | 33.5 | 0.42 (0.41–0.45) | 0.6 (0.6–0.6) | 0.1 (0.1–0.1) | 16 (16–16) |
| TimescaleDB rowstore | 215 (206–220) | 105 (102–107) | 32.3 | 34.6 | 0.45 (0.44–0.46) | 1.7 (1.7–1.7) | 0.5 (0.5–0.5) | 16 (16–16) |
| ClickHouse | 395 (376–413) | 392 (372–409) | 17.0 | 23.2 | 0.14 (0.14–0.15) | 7.9 (7.9–9.4) | – | 210 (210–210) |

Stored rows and events after the second load. Q3, Q4 and Q5 gave the same answers each time:

| Round | Configuration | Moment | Stored rows | Distinct events |
|---|---|---|---|---|
| 1 | ClickHouse | replayed and settled | 200,000 | 100,000 |
| 2 | ClickHouse | replayed and settled | 200,000 | 100,000 |
| 3 | ClickHouse | replayed and settled | 200,000 | 100,000 |
| 1 | ClickHouse | replayed, merges stopped | 200,000 | 100,000 |
| 2 | ClickHouse | replayed, merges stopped | 200,000 | 100,000 |
| 3 | ClickHouse | replayed, merges stopped | 200,000 | 100,000 |
| 1 | PostgreSQL | replayed and settled | 100,000 | 100,000 |
| 2 | PostgreSQL | replayed and settled | 100,000 | 100,000 |
| 3 | PostgreSQL | replayed and settled | 100,000 | 100,000 |
| 1 | TimescaleDB rowstore | replayed and settled | 100,000 | 100,000 |
| 2 | TimescaleDB rowstore | replayed and settled | 100,000 | 100,000 |
| 3 | TimescaleDB rowstore | replayed and settled | 100,000 | 100,000 |

In 9 of 9 runs the conflict check found both conflicting versions: one with another value, one in which only the time differs.

**Stability:** the largest factor between the round medians of one query is 1.09 (timescale-col, track a, q2). The stop rule is 2.

## 1,000,000 records

### Query time, track A, raw data, warm

| Query | Configuration | Median | Round medians | p95 | Min | Max | Samples |
|---|---|---|---|---|---|---|---|
| Q1 | PostgreSQL | 0.90 | 0.88–0.91 | 1.08 | 0.81 | 2.48 | 90 |
| Q1 | TimescaleDB rowstore | 1.05 | 1.03–1.06 | 1.22 | 0.90 | 1.40 | 90 |
| Q1 | TimescaleDB columnstore | 2.25 | 2.19–2.35 | 3.50 | 1.80 | 3.75 | 90 |
| Q1 | ClickHouse | 15.5 | 15.1–15.9 | 17.5 | 14.1 | 18.3 | 90 |
| Q2 | PostgreSQL | 2.17 | 1.90–2.22 | 2.31 | 0.88 | 2.52 | 90 |
| Q2 | TimescaleDB rowstore | 2.71 | 2.53–2.88 | 3.16 | 1.38 | 3.79 | 90 |
| Q2 | TimescaleDB columnstore | 1.92 | 1.39–2.41 | 2.52 | 0.88 | 2.84 | 90 |
| Q2 | ClickHouse | 5.26 | 5.06–5.53 | 6.38 | 4.04 | 6.84 | 90 |
| Q3 | PostgreSQL | 134 | 133–135 | 138 | 131 | 143 | 90 |
| Q3 | TimescaleDB rowstore | 139 | 138–140 | 146 | 136 | 166 | 90 |
| Q3 | TimescaleDB columnstore | 137 | 131–140 | 145 | 129 | 161 | 90 |
| Q3 | ClickHouse | 44.5 | 44.3–44.8 | 48.0 | 41.1 | 48.5 | 90 |
| Q4 | PostgreSQL | 475 | 472–482 | 488 | 467 | 497 | 90 |
| Q4 | TimescaleDB rowstore | 489 | 486–492 | 504 | 480 | 538 | 90 |
| Q4 | TimescaleDB columnstore | 294 | 287–301 | 320 | 281 | 375 | 90 |
| Q4 | ClickHouse | 57.6 | 57.1–58.8 | 61.2 | 54.5 | 63.0 | 90 |

Fixed cost, `SELECT 1`: PostgreSQL 0.11, TimescaleDB rowstore 0.11, TimescaleDB columnstore 0.12, ClickHouse 0.47 ms.

### What the rule allows to say

The factor is stated only if the round medians do not overlap and it is at least 1.2. Otherwise: no difference shown.

| Pair | Q1 | Q2 | Q3 | Q4 |
|---|---|---|---|---|
| PostgreSQL and TimescaleDB rowstore | no difference shown | PostgreSQL 1.3× faster | no difference shown | no difference shown |
| PostgreSQL and TimescaleDB columnstore | PostgreSQL 2.5× faster | no difference shown | no difference shown | TimescaleDB columnstore 1.6× faster |
| PostgreSQL and ClickHouse | PostgreSQL 17.3× faster | PostgreSQL 2.4× faster | ClickHouse 3.0× faster | ClickHouse 8.3× faster |
| TimescaleDB rowstore and TimescaleDB columnstore | TimescaleDB rowstore 2.2× faster | TimescaleDB columnstore 1.4× faster | no difference shown | TimescaleDB columnstore 1.7× faster |
| TimescaleDB rowstore and ClickHouse | TimescaleDB rowstore 14.8× faster | TimescaleDB rowstore 1.9× faster | ClickHouse 3.1× faster | ClickHouse 8.5× faster |
| TimescaleDB columnstore and ClickHouse | TimescaleDB columnstore 6.9× faster | TimescaleDB columnstore 2.7× faster | ClickHouse 3.1× faster | ClickHouse 5.1× faster |

### Throughput with 4 clients, 15 s each, track A

| Query | Configuration | Answers per second | p50 | p95 | p99 | CPUs used |
|---|---|---|---|---|---|---|
| Q1 | PostgreSQL | 5750 (5737–5820) | 0.63 | 1.05 | 1.32 | 2.8 (2.8–2.8) |
| Q1 | TimescaleDB rowstore | 4560 (4399–4738) | 0.74 | 1.43 | 1.86 | 2.7 (2.6–2.8) |
| Q1 | TimescaleDB columnstore | 1671 (1660–1692) | 2.07 | 3.77 | 4.87 | 3.3 (3.3–3.3) |
| Q1 | ClickHouse | 118 (116–120) | 25.2 | 60.0 | 64.4 | 4.0 (4.0–4.0) |
| Q2 | PostgreSQL | 4310 (4239–4345) | 0.87 | 1.36 | 1.71 | 1.6 (1.6–1.6) |
| Q2 | TimescaleDB rowstore | 2432 (2314–2507) | 1.54 | 2.53 | 3.16 | 2.2 (2.2–2.3) |
| Q2 | TimescaleDB columnstore | 3090 (3017–3091) | 1.22 | 2.02 | 2.47 | 1.9 (1.9–2.0) |
| Q2 | ClickHouse | 916 (835–919) | 4.31 | 5.81 | 7.12 | 3.3 (3.3–3.4) |

Each client waits for its answer before it asks again, so this does not show how long requests would wait under overload. The client shares the Mac with the database.

### First query after a restart, track A

The database's own cache is empty. The caches of Linux and macOS may not be, so this is **not** a cold start from disk.

| Configuration | First Q1 | Warm Q1 | First Q3 | Warm Q3 |
|---|---|---|---|---|
| PostgreSQL | 4.13 (3.71–4.33) | 0.90 | 162 (156–165) | 134 |
| TimescaleDB rowstore | 5.22 (5.12–5.45) | 1.05 | 169 (168–175) | 139 |
| TimescaleDB columnstore | 8.31 (7.62–10.4) | 2.25 | 171 (169–171) | 137 |
| ClickHouse | 18.7 (18.2–21.6) | 15.5 | 59.0 (57.2–61.4) | 44.5 |

### Loading, track A, class F (flush requested), batches of 10,000

| Configuration | Thousand rows per second, acknowledged | … and settled | Batch, median | Batch, p95 | CPU, s | Disk written, MiB | WAL, MiB | Flushes while loading |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 334 (327–337) | 267 (267–267) | 29.6 | 32.2 | 2.70 (2.65–2.73) | 651.2 (581.7–658.7) | 436.7 (436.7–436.7) | 138 (136–139) |
| TimescaleDB rowstore | 350 (341–355) | 224 (219–227) | 28.2 | 32.3 | 2.56 (2.54–2.65) | 516.5 (369.4–631.1) | 357.9 (357.7–357.9) | 136 (134–140) |
| ClickHouse | 545 (464–545) | 545 (463–545) | 17.9 | 23.7 | 2.06 (1.95–2.09) | 228.1 (228.1–228.2) | – | 1837 (1837–1837) |

"Settled" includes `VACUUM (ANALYZE)` and `CHECKPOINT`, or the end of ClickHouse's merges. Flushes are WAL flushes, or flushed files and folders. "Disk written" counts what the container sent to the disk device; the WAL is part of it once it is flushed. ClickHouse has no WAL.

The columnstore starts as a rowstore. This is the additional cost of converting it:

| Round | Convert | Settle | CPU, s | Chunks |
|---|---|---|---|---|
| 1 | 3480 | 188 | 3.51 | 7 |
| 2 | 3498 | 203 | 3.53 | 7 |
| 3 | 3503 | 183 | 3.53 | 7 |

### Size after settling, track A

| Configuration | Table, MiB | Indexes, MiB | Total, MiB | Bytes per row | The two hash columns, MiB | Bytes per row without them | JSON input is larger by |  |
|---|---|---|---|---|---|---|---|---|
| PostgreSQL | 190.8 | 169.8 | 360.7 | 378 | 62.9, calculated | 312 | 1.0× |  |
| TimescaleDB rowstore | 190.9 | 88.7 | 279.6 | 293 | 62.9, calculated | 227 | 1.3× | 7 chunks |
| TimescaleDB columnstore | 75.1 | 0.3 | 75.5 | 79 | 63.0, measured | 13 | 4.8× | 7 chunks |
| ClickHouse | 70.9 | 0.0 | 70.9 | 74 | 61.0, calculated | 10 | 5.1× | 7 parts |

The JSON input has 364.1 MiB. ClickHouse's own columns without compression: 126.9 MiB. TimescaleDB's rowstore is the uncompressed form of its columnstore.

### CPU and memory of the queries, track A

| Query | Configuration | CPU per query, ms | CPUs used | Processes' own memory, MiB | Page cache, MiB |
|---|---|---|---|---|---|
| Q1 | PostgreSQL | 0.49 (0.48–0.49) | 0.7 (0.7–0.8) | 424.5 (424.5–427.1) | 23.7 (4.4–859.1) |
| Q1 | TimescaleDB rowstore | 0.57 (0.57–0.58) | 0.8 (0.8–0.8) | 349.0 (349.0–349.0) | 26.1 (2.6–681.0) |
| Q1 | TimescaleDB columnstore | 1.85 (1.69–1.95) | 0.9 (0.9–0.9) | 256.8 (255.6–258.4) | 80.6 (3.1–81.3) |
| Q1 | ClickHouse | 26.9 (26.7–26.9) | 1.8 (1.8–1.8) | 169.9 (169.5–170.7) | 808.9 (501.7–816.1) |
| Q2 | PostgreSQL | 0.33 (0.33–0.34) | 0.7 (0.6–0.7) | 424.5 (424.5–424.6) | 23.9 (4.5–859.3) |
| Q2 | TimescaleDB rowstore | 0.77 (0.73–0.79) | 0.9 (0.6–0.9) | 349.1 (349.0–351.2) | 26.1 (2.6–681.1) |
| Q2 | TimescaleDB columnstore | 0.64 (0.61–0.75) | 0.6 (0.6–0.7) | 255.6 (255.6–258.1) | 80.6 (3.1–81.3) |
| Q2 | ClickHouse | 3.51 (3.47–3.53) | 0.7 (0.7–0.7) | 169.1 (168.8–173.7) | 811.4 (504.4–818.6) |
| Q3 | PostgreSQL | 136 (134–139) | 1.0 (1.0–1.0) | 427.2 (427.0–427.4) | 23.9 (4.5–859.3) |
| Q3 | TimescaleDB rowstore | 143 (140–145) | 1.0 (1.0–1.0) | 354.3 (354.3–354.3) | 26.1 (2.6–681.1) |
| Q3 | TimescaleDB columnstore | 140 (137–142) | 1.0 (1.0–1.0) | 263.1 (260.9–264.3) | 80.6 (3.1–81.3) |
| Q3 | ClickHouse | 78.2 (77.1–81.1) | 1.7 (1.7–1.7) | 177.2 (176.9–181.3) | 811.7 (504.7–818.9) |
| Q4 | PostgreSQL | 485 (482–489) | 1.0 (1.0–1.0) | 488.6 (488.5–488.6) | 85.4 (66.1–920.8) |
| Q4 | TimescaleDB rowstore | 503 (501–505) | 1.0 (1.0–1.0) | 413.1 (413.1–413.1) | 68.2 (64.1–87.6) |
| Q4 | TimescaleDB columnstore | 294 (291–296) | 1.0 (1.0–1.0) | 259.5 (259.5–262.4) | 81.6 (4.2–82.3) |
| Q4 | ClickHouse | 96.4 (93.4–97.1) | 1.6 (1.6–1.6) | 200.2 (192.8–201.5) | 811.9 (505.0–819.2) |

Memory is the highest of the samples, one every 0.2 s, for the whole container. It contains what the server keeps from earlier work, so it is not the need of one query.

Highest own memory of any container in any block: 488.6 MiB of 3,072. Largest volume: 854.4 MiB of 5,120.

**Stability:** the largest factor between the round medians of one query is 1.73 (timescale-col, track a, q2). The stop rule is 2.

## SIGKILL right after the last confirmation

| Configuration | Class | Confirmed rows | Found rows | Killed after, ms |
|---|---|---|---|---|
| PostgreSQL | F | 100,000 | 100,000 | 147 |
| PostgreSQL | W | 100,000 | 100,000 | 152 |
| TimescaleDB rowstore | F | 100,000 | 100,000 | 198 |
| TimescaleDB rowstore | W | 100,000 | 100,000 | 188 |
| ClickHouse | F | 100,000 | 100,000 | 165 |
| ClickHouse | W | 100,000 | 100,000 | 182 |

This shows that a dead database process loses nothing in either class. It says nothing about a power loss, or a crash of the virtual machine or the Mac.

## Tuning attempts

Score: geometric mean of the ratios to the baseline, below 1 is faster. Accepted: score below 1, one query at least 1.2 times faster, none more than 1.2 times slower.

ClickHouse appears twice for 1m. The Mac was unplugged while the first skip index attempt ran, so all three were repeated on mains power, before the first recorded round.

| Tier | Engine | Alternative | Score | Ratio for each query | Accepted |
|---|---|---|---|---|---|
| 100k | postgres | brin | 1.213 | q1 2.34, q2 0.94, q3 0.99, q4 1.00 | false |
| 100k | postgres | covering | 0.957 | q1 0.97, q2 0.87, q3 0.99, q4 1.01 | false |
| 100k | timescaledb | week | 1.037 | col q1 2.67, col q2 0.87, col q3 0.88, col q4 0.82, row q1 0.95, row q2 0.91, row q3 0.95, row q4 0.97 | false |
| 100k | timescaledb | nosegment | 1.087 | col q1 1.01, col q2 1.21, col q3 0.98, col q4 1.58, row q1 0.99, row q2 1.02, row q3 1.03, row q4 1.00 | false |
| 100k | clickhouse | hourkey | 0.983 | q1 0.63, q2 1.53, q3 0.98, q4 0.99 | false |
| 100k | clickhouse | skipindex | 0.975 | q1 0.96, q2 0.99, q3 0.99, q4 0.96 | false |
| 1m | postgres | brin | 1.302 | q1 3.11, q2 0.97, q3 0.96, q4 0.99 | false |
| 1m | postgres | covering | 0.906 | q1 0.92, q2 0.76, q3 0.97, q4 0.99 | true |
| 1m | timescaledb | week | 0.952 | col q1 1.05, col q2 0.96, col q3 0.95, col q4 0.86, row q1 0.93, row q2 0.96, row q3 0.94, row q4 0.97 | false |
| 1m | timescaledb | nosegment | 1.065 | col q1 1.15, col q2 1.01, col q3 0.99, col q4 1.75, row q1 0.95, row q2 0.91, row q3 0.96, row q4 0.99 | false |
| 1m | clickhouse | hourkey | 0.894 | q1 0.31, q2 2.17, q3 0.97, q4 0.98 | false |
| 1m | clickhouse | skipindex | 1.001 | q1 0.99, q2 1.00, q3 1.00, q4 1.01 | false |
| 1m | clickhouse | hourkey | 0.902 | q1 0.31, q2 2.30, q3 0.97, q4 0.97 | false |
| 1m | clickhouse | skipindex | 1.005 | q1 0.99, q2 1.03, q3 1.00, q4 1.00 | false |

## Side check: a better estimate for PostgreSQL, 1,000,000 records

Made after the recorded rounds, in one pass, and **not** part of the comparison above. PostgreSQL guesses 100,000 groups instead of 1,670, so it does not use parallel workers for Q3. Extended statistics (`CREATE STATISTICS`) correct the guess.

| Query | With extended statistics | Median | CPUs used |
|---|---|---|---|
| Q3 | false | 133 | 1.0 |
| Q4 | false | 471 | 1.0 |
| Q3 | true | 44.6 | 3.7 |
| Q4 | true | 479 | 1.0 |

## E1: chunk size, 1,000,000 records, TimescaleDB only, one pass

| State | Chunk | Chunks | Size, MiB | Q1 | Q2 | Q3 |
|---|---|---|---|---|---|---|
| TimescaleDB rowstore | 1 hour | 167 | 270.9 | 0.88, planning 0.06 | 2.97, planning 0.36 | 147, planning 2.14 |
| TimescaleDB rowstore | 1 day | 7 | 279.6 | 0.91, planning 0.07 | 1.93, planning 0.10 | 138, planning 0.17 |
| TimescaleDB rowstore | 7 days | 1 | 282.0 | 0.90, planning 0.07 | 2.14, planning 0.07 | 135, planning 0.09 |
| TimescaleDB columnstore | 1 hour | 167 | 115.9 | 0.76, planning 0.10 | 3.88, planning 1.00 | 173, planning 7.51 |
| TimescaleDB columnstore | 1 day | 7 | 75.5 | 2.07, planning 0.12 | 2.23, planning 0.16 | 137, planning 0.37 |
| TimescaleDB columnstore | 7 days | 1 | 74.9 | 2.19, planning 0.09 | 2.01, planning 0.10 | 131, planning 0.13 |

## E2 to E5: TimescaleDB lifecycle, 100,000 records, base time 2026-12-25T00:00:00.000000Z

Rollup times are never mixed with the raw query times above. Times here are single runs, except where a median is named.

|  | Step | Result |
|---|---|---|
| E2 | late rows into the rowstore | index: 21.3 MiB<br>insert: 15.7 ms<br>late rows: 1,000<br>rows: 100,000<br>table: 19.8 MiB |
| E2 | replay of 10,000 rows into the rowstore | insert: 48.2 ms<br>rows: 100,000 |
| E2 | converted | convert: 322 ms<br>index: 0.3 MiB<br>rows: 99,000<br>table: 9.4 MiB |
| E2 | late rows into the columnstore | index: 0.6 MiB<br>insert: 368 ms<br>late rows: 1,000<br>rows: 100,000<br>table: 9.8 MiB |
| E2 | replay of 10,000 rows into the columnstore | insert: 1855 ms<br>rows: 100,000 |
| E2 | converted again | convert: 17.9 ms<br>index: 0.8 MiB<br>q3 after: 20.1 ms<br>q3 before: 19.6 ms<br>rows: 100,000<br>table: 9.6 MiB |
| E3 | hourly and daily rollups are right | daily windows: 70<br>hourly windows: 1,670<br>q4 raw, median of 30: 32.9 ms<br>q4 rollup, median of 30: 2.30 ms<br>refresh daily: 7.72 ms<br>refresh hourly: 145 ms<br>rollup: 0.4 MiB |
| E3 | a percentile of percentiles | average is wrong: 70<br>days: 70<br>example (region / day / true p95 / average of p95 / highest p95): region-01 / 2026-12-25 / 953817 / 941047 / 986567<br>maximum is wrong: 70 |
| E4 | materialized only, newest hours not refreshed | observations: 95,634<br>windows: 1,610 |
| E4 | real-time, newest hours come from raw data | observations: 99,000<br>windows: 1,670 |
| E4 | late rows arrived, before the refresh | compared with np-eval: row 501: got region-04 / 1798156800000000 / 54 / 28252891 / 27153 / 12728 / 43 / 20540736 / 876269 / 991603, want region-04 / 1798156800000000 / 60 / 31494622 / 29871 / 14133 / 49 / 23150487 / 876269 / 991603<br>hours with late rows: 167<br>late rows: 1,000<br>observations: 99,034<br>raw rows: 100,000 |
| E4 | after the refresh | compared with np-eval: equal<br>refresh: 133 ms |
| E4 | refresh without any change | refresh: 5.87 ms |
| E5 | a row 47 hours late reaches the rollup through the policy | observations after: 61<br>observations before: 60 |
| E5 | both policies ran, the contract holds | compared with np-eval: equal<br>oldest chunk after: 2026-12-27 00:00:00+00<br>oldest chunk before: 2026-12-25 00:00:00+00<br>raw after: 71,200<br>raw before: 100,000<br>windows: 1,670 |
| E5 | one row, seven days late | after a refresh by hand: 1<br>after the policy: 60<br>rollup hour: 60 |
| E5 | wrong: refresh of everything after that row, default batches | compared with np-eval: row 0: got region-01 / 1798156800000000 / 1 / 625888 / 92 / 57 / 1 / 872186 / 872186 / 872186, want region-01 / 1798156800000000 / 60 / 30187468 / 29456 / 14704 / 45 / 22437196 / 876873 / 935961<br>oldest raw chunk: 2026-12-25 00:00:00+00<br>windows after: 1,361<br>windows before: 1,661<br>windows per day: 2026-12-25 1, 2026-12-26 170, 2026-12-27 240, 2026-12-28 240, 2026-12-29 240, 2026-12-30 240, 2026-12-31 230 |
| E5 | wrong: the same in one pass | compared with np-eval: row 0: got region-01 / 1798156800000000 / 1 / 625888 / 92 / 57 / 1 / 872186 / 872186 / 872186, want region-01 / 1798156800000000 / 60 / 30187468 / 29456 / 14704 / 45 / 22437196 / 876873 / 935961<br>oldest raw chunk: 2026-12-25 00:00:00+00<br>windows after: 1,191<br>windows before: 1,361<br>windows per day: 2026-12-25 1, 2026-12-27 240, 2026-12-28 240, 2026-12-29 240, 2026-12-30 240, 2026-12-31 230 |
| E5 | wrong: refresh of everything after the drop | compared with np-eval: row 0: got region-01 / 1798329600000000 / 60 / 31621370 / 26422 / 13029 / 45 / 23503439 / 974776 / 997068, want region-01 / 1798156800000000 / 60 / 30187468 / 29456 / 14704 / 45 / 22437196 / 876873 / 935961<br>oldest raw chunk: 2026-12-27 00:00:00+00<br>windows after: 1,190<br>windows before: 1,670<br>windows per day: 2026-12-27 240, 2026-12-28 240, 2026-12-29 240, 2026-12-30 240, 2026-12-31 230 |
