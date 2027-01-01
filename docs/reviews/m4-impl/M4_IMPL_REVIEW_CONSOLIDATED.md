# M4 Implementation Review — Consolidated

**Date:** 2027-01-01 | **Reviewed commit:** `63e6b02` | **Specification:** `docs/plans/M4_PROPOSAL.md`, revision 0.2
**Reviewer:** Antigravity, Gemini Neon High (`gemini-4-neon-high`), one fresh read-only T3 Code thread, brief in [M4_IMPL_REVIEW_BRIEF.md](M4_IMPL_REVIEW_BRIEF.md)
**Verdict of the reviewer:** changes required: 1 blocking, 4 important, 3 optional
**Result:** all eight confirmed, all resolved. No second review was made, as agreed, so the fixes were checked only by their author.

The repository was the same before and after the review (commit, status and hash of all files). The reviewer started no containers.

## Findings

| ID | Finding | Checked | Resolution |
|---|---|---|---|
| **B1** blocking | ClickHouse's hash columns are too small at 1,000,000 records (58.6 MiB; 64 bytes × 1,000,000 are 61.0), so "13 bytes per row without hashes" is wrong | Confirmed: `hash_bytes` is 61,446,100 in all three rounds. Compact parts report 0 for each column. That these parts are compact is a conclusion; their type was not recorded | The report always calculates the value for ClickHouse: 61.0 MiB and **10 bytes**. Evidence and learning notes corrected, new unit test |
| **I1** | The report reads file sizes from `data/bench/`, which may be deleted | Confirmed by accident: an old binary wrote "0.0 MiB" without the folder | Sizes are now in `benchmarks/dataset.json`, next to the unchanged hashes. A missing size is an error. The report was made with `data/bench/` moved away, and is complete |
| **I2** | Three ClickHouse settings are missing in the `environment` lines | Confirmed, with a correction: `wait_end_of_query` belongs to the HTTP interface and is not in `system.settings`, so the proposed query would not have found it | The code now records all of them, and `autovacuum` for PostgreSQL. The recorded rounds keep the gap (evidence, V6): the measured code sent the settings with every request |
| **I3** | Evidence section 7 mixes rounds and all runs; `memory.peak` is never read | Confirmed: 622 MiB and 871 MiB over all runs, not 489 and 854 | Section 7 corrected, with both scopes named. `memory.peak` is recorded as a difference (V7): it contains the page cache and cannot pass the limit |
| **I4** | The amount of WAL is recorded but not reported | Confirmed | New column in all loading tables, and a note why class W shows 0.0 MiB written |
| **O1** | The CPU price of PostgreSQL's faster Q3, and the sort on disk in Q4, are not mentioned | Confirmed: 3.7 CPUs and 166 ms against 1.7 and 78; 63,016 kB in temporary files | Added to the evidence, section 2; the CPU price also to the learning notes. That the sort explains the advantage of the columnstore is likely, but not measured |
| **O2** | Two E5 steps are recorded twice; the refresh by hand also removed the hour of nine other regions | Confirmed: 1,670 windows became 1,661 | The repeated steps are silent now, and the report shows equal lines once. The raw file is unchanged. Evidence corrected |
| **O3** | `check.jsonl` and `probe-statistics.jsonl` carry `+changes`; the order of two small loads was random | Confirmed | The order is fixed in the code. The correctness check was run again on the clean commit `ae9da9a` and passed, and its `environment` lines show the settings of I2. `probe-statistics.jsonl` stays as it is: a side check, made once |

## What the fixes touch

Only the report, what is recorded, and the order of two loads. Schemas, queries, server settings, loading and timing are unchanged, so no benchmark was repeated. All other numbers in `M4_RESULTS.md` are the same as before.

## What the reviewer confirmed

- The reviewer calculated all latency, throughput, loading, tuning and E1 tables again from the raw lines. They match, except for B1.
- Fairness, query semantics, the separation of durability classes, isolation from M2 and M3, and E1 to E5 follow the specification.
- Section 8 of the evidence (the failing M2 test) is honest and accurate.

Three small remarks need no change, because the M4 datasets cannot trigger them: Q2 has no second sorting key, PostgreSQL's Q1 would return `NULL` for an empty range, and ClickHouse's Q3 and Q4 assume times after 1970.

## What the reviewer could not check

Everything that needs containers: the live runs, the regression suites and the failure in `make m2-test`.
