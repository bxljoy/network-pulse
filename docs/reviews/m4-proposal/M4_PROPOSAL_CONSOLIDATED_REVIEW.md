# M4 Proposal — Consolidated Review

**Date:** 2027-01-01 | **Reviewed:** `docs/plans/M4_PROPOSAL.md` draft 0.1, SHA-256 `c0641c2c2816f94b9f0634435a27676ca2f1c10c8f9168c52aa9245c0a2e3ebb`
**Reviewer:** Antigravity, `gemini-4-neon` at high effort, one fresh read-only thread. No second reviewer.
**Reviewer's verdict:** CHANGES REQUIRED: the design is sound in scope and isolation, but five points need correction
**Consolidated by:** Claude Code, the author of the proposal
**Status:** the owner accepted all findings on 2027-01-01, with the corrections to I1 and I2. They are in revision 0.2; see [the resolutions](M4_FINDINGS_RESOLUTION.md).

The repository was identical before and after the review (SHA-256 of every file that Git does not ignore, and `HEAD`).

"Checked" means that I confirmed the claim in the proposal's own text or in the published source of the pinned version. No container or project program was run.

## Blocking

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| B1 | **Q2 asks for 24 hours, but the 100,000 tier covers only 16 h 40 min**, and the 10,000 tier 1 h 40 min. Q2 would read a device's whole history, and ten different hours for Q1 do not exist in the small tier | Yes, my mistake | Every tier keeps 100 devices and covers several days; only the sampling changes: 100 records per device, one per hour (10,000); 1,000, one per 10 minutes (100,000); 10,000, one per minute (1,000,000). The 100,000 tier then has seven daily chunks, and has the same shape as the dataset of M4b |
| B2 | **The tuning rule is wrong.** In a sum of four medians, the slow Q4 outweighs the others, so noise could choose the indexes. Tuning on one small tier can also freeze a bad choice for the large one | Yes | Compare each query with the baseline as a ratio and use the geometric mean. An alternative wins only with at least 1.2 times gain on one query and no loss above 1.2 times on another. **My addition:** tune each tier separately, because the best chunk size depends on rows per device and chunk. TimescaleDB's two alternatives become 7-day chunks and no `segmentby`, for both of its states together |
| B3 | **Plain PostgreSQL would still load the TimescaleDB library.** The image writes `shared_preload_libraries = 'timescaledb'` into its configuration template, so an empty start folder is not enough | Yes, in the image's Dockerfile. AC8 should have caught it, but the configuration as written is wrong | Set `shared_preload_libraries = ''` explicitly for PostgreSQL. AC8 checks the setting and the list of extensions |
| B4 | **Checks have gaps.** Fixtures with extreme sums, nulls and boundaries run only on track B, so the SQL that is timed is not tested with them. The read-back misses a wrong `interval_start`, a damaged stored hash, and duplicate rows in track A | Yes: M1's hash does not cover `interval_start`, and a comparison of sets ignores copies | Run the 60 complete fixtures, without their duplicates, through track A in all four configurations, including the columnstore. Also check: stored hash equals rebuilt hash; `interval_start = observed_at - interval_us`; stored rows equal distinct events |
| B5 | **Track B is not fully defined.** ClickHouse may merge an unknown share of the copies before the check. It is not said which indexes exist, how Q5 is timed, or that ClickHouse pays for removing duplicates on **every** read | Yes | Same secondary indexes as track A. Check the answers twice: with merges stopped (200,000 rows, 100,000 events) and after settling. Time Q5 **and** Q3 on track B, with the same repetitions as track A, in rowstore PostgreSQL, rowstore TimescaleDB and ClickHouse |

## Important

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| I1 | Two calls of `percentile_disc` sort each group twice in PostgreSQL. Plain PostgreSQL has no `time_bucket` | **The first part is wrong:** PostgreSQL 18.7 marks this aggregate as shareable and reads the finished sort again. The second is right | Use the array form anyway; it is clearer and does no harm. Name `date_bin` with origin 1970-01-01 for plain PostgreSQL |
| I2 | **The SIGKILL test cannot show that class F flushed anything,** because Linux keeps written data when only a process dies. It is not said when the kill happens | Yes. One detail is outdated: in version 18, `pg_stat_wal` has no column for flushes; they are in `pg_stat_io` | Kill right after the last confirmation, before settling. Show the difference between the classes with the servers' own flush counters: `pg_stat_io` and ClickHouse's `FileSync` events |
| I3 | **Seven measurement rules are missing** | By reading | (1) "Settled" ends at the last merge, not after the 10 s of waiting. (2) Settle again after the conversion. (3) Warm up with all ten parameter sets. (4) Restart separately for Q1 and Q3. (5) Sample `memory.stat` during each block; `memory.peak` covers the container's whole life. (6) For row stores, the size without hashes is calculated (66 bytes per row), not measured, and marked so. (7) The ratio of 1.2 uses the medians of all samples |
| I4 | **M4b leaves settings open.** Real-time aggregation is off by default, so E4 would not test it. E2 needs track B's unique key. Background jobs could run between steps. E5 has no `end_offset`, and the base time is not at midnight | Yes, the first, third and fourth in the source of 2.32.3 | E4 sets `materialized_only = false` and leaves the newest hours unrefreshed. E2 to E5 use track B's key. `timescaledb.max_background_workers = 0` everywhere; `run_job` runs in our own session. `end_offset` is 1 hour; base time is midnight UTC |
| I5 | **Resources and client.** Databases of finished rounds would pile up in one volume. Multiplying the whole volume by ten could stop the run for no reason. ClickHouse may report an error after status 200. ZSTD on hashes wastes CPU. The Go cache must stay out of `build/` | ClickHouse default: yes. The rest by reading | `DROP DATABASE` after each recorded round: this touches only databases that the benchmark created. Multiply only table size and load time. `wait_end_of_query=1`. `CODEC(NONE)` for hashes. Metric and trace logs of ClickHouse off. Go cache as in M3. Ask for "available", not "free", memory |

## Optional

| ID | Finding | Recommendation |
|---|---|---|
| O1 | Less work for the same insight: fixtures once per configuration instead of on every tier; throughput only with 4 clients, on the 1,000,000 tier, 15 s each; one restart per round and query | Accept. The reviewer estimates 45 to 60 minutes less machine time |
| O2 | Three unclear phrases: Q3 and Q4 have no parameter sets; region is not a constant but depends on the dataset; the SHA-256 of M4b's input holds for its recorded base time | Accept |

## Decisions D1 to D9

The reviewer agrees with the recommendation on all nine, D1 only after the corrections, and D3 only with B3.

One open point of the reviewer is settled: the published metadata of the arm64 image names PostgreSQL 18.7.

## Not verified by anyone yet

How the columnstore computes percentiles and extreme sums; `ON CONFLICT` on converted chunks in this form; whether the container can read its own resource files; all durations and sizes. Phase 1 checks these first.

## Recommendation

Accept all findings with the two corrections in I1 and I2 and the addition in B2, and revise the proposal to 0.2. No second opinion is needed: the architecture was not questioned, the corrections are local, and the risky assumptions are tested in phase 1 before any number is recorded.
