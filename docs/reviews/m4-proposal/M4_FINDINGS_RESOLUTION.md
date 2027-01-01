# M4 Proposal — Findings Resolution and Self-Review

**Date:** 2027-01-01 | **Applies to:** `docs/plans/M4_PROPOSAL.md` revision 0.2
**Source:** [the consolidated review](M4_PROPOSAL_CONSOLIDATED_REVIEW.md). The reviewed text is kept as `M4_PROPOSAL_v0.1_as_reviewed.md`.
**Owner decisions, 2027-01-01:** accept all findings with the corrections to I1 and I2; approve D1 to D9; no further design review; one final gate.

"Resolved" means resolved in the specification. I wrote the proposal, so this self-review is not an independent check.

| ID | Resolution in 0.2 | Section | Criterion |
|---|---|---|---|
| B1 | Every tier has the same 100 devices over several days; only the sampling differs | 7.1 | AC3 |
| B2 | Geometric mean of ratios, a 1.2 rule in both directions, each tier tuned separately, choices in Git before the first round | 4.4 | AC9, AC10 |
| B3 | `shared_preload_libraries = ''` is set explicitly and checked | 4.4 | AC8 |
| B4 | Complete fixtures also on track A in all four configurations; stored hash, `interval_start` and row count checked | 7.2 | AC2, AC4 |
| B5 | Track B: indexes named, three configurations, Q3b and Q5 timed, answers checked with merges stopped and after settling | 4.3, 5, 6.1, 8.4 | AC6 |
| I1 | Array form of `percentile_disc`; `date_bin` with the epoch as origin. (PostgreSQL would not have sorted twice) | 5 | AC3 |
| I2 | SIGKILL right after the last confirmation; flush counters from `pg_stat_io` and ClickHouse events tell the classes apart | 6.3 | AC7 |
| I3 | All seven rules written down | 4.1, 4.2, 6.2, 8.4 to 8.6 | AC10, AC11 |
| I4 | `materialized_only = false` in E4, track B's key in E2 to E5, no background workers, `end_offset` and midnight UTC | 4.4, 9 | AC12 to AC14 |
| I5 | Finished databases are dropped; scaling uses table size and time; `wait_end_of_query`; no codec on hashes; noisy logs off; "available" memory. The Go cache stays outside `build/`, as in M3 | 4.2, 4.4, 10 | AC8, AC11 |
| O1 | Fixtures once per configuration; throughput with 4 clients on the largest tier; one restart per round and query | 7.2, 8.4, 8.5 | AC10 |
| O2 | Three phrases corrected | 4.4, 5, 12 | AC1 |

**Self-review:** I compared each row with the text of 0.2. Two consequences of B1 were checked as well: the hours and days that Q1 and Q2 ask for exist in every tier, and the dataset of M4b now has the same shape as the 100,000 tier, so one shape less is needed.
