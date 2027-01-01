# M3 Proposal — Findings Resolution and Self-Review

**Date:** 2027-01-01 | **Applies to:** `docs/plans/M3_PROPOSAL.md` draft 0.2
**Source:** [the consolidated review](M3_PROPOSAL_CONSOLIDATED_REVIEW.md). The reviewed text is kept as `M3_PROPOSAL_v0.1_as_reviewed.md` (SHA-256 `6151a93f929b7f63e6deabe15714afea7256278b78485a4c5d5ecfbe2729343d`).
**Owner decisions, 2027-01-01:** accept all findings; approve D1 to D5; the clarifications below; no further review; one final gate.

"Resolved" means resolved in the specification. Nothing has been built or run. I wrote the proposal, so this self-review is not an independent check.

## Findings

| ID | Resolution in 0.2 | Section | Criterion |
|---|---|---|---|
| B1 | Missing rights prevent writes, including temporary tables. The timeout is described as a default, with the API's deadline behind it. The migration grants `SELECT` | 5, 5.3 | AC10, AC11 |
| B2 | Missing `.env` entries are added before every Compose command. Volume size without a running container. `down` includes the profile. M2 commands are tested with PostgreSQL never started, stopped and running | 4.3 | AC18 |
| B3 | Time taken before the first read; fixed order of states; second read of the log end; all three partitions needed for `caught_up` | 8.1 | AC7, AC8, AC9 |
| I0 | No SQL or secrets in our logs or responses; library errors are never written as they are | 7.5 | AC17 |
| I1 | One 10 s deadline; one ClickHouse query at a time per request; the `rejects` scan is a known cost | 9.1 | AC11, AC22 |
| I2 | Time filter before the window number; `dataset_observations` separates 404 from empty; table of exact rules | 7.1, 7.3 | AC4, AC12, AC16 |
| I3 | Exact rights and settings; no `SETTINGS` in the SQL | 9.3 | AC10, AC11 |
| I4 | New criteria for client answers, start and stop, redelivery and resources; more cases in existing ones | 10 | AC4, AC11, AC12, AC16, AC19 to AC22 |
| O1 | `/v1/devices` has top-level fields | 6 | AC15 |
| O2 | `numbers()`, as in M2 | 7.1 | AC1 |
| O3 | Loopback port, owner without superuser rights, lock inside the transaction, header timeout, 4 MiB answer limit, secrets from the environment, path of the contract | 4, 5, 7, 9 | AC13, AC17, AC19, AC20 |

## Owner's clarifications

| Clarification | Where | Criterion |
|---|---|---|
| Keep catch-up, event freshness and completeness apart | 8: three fields, and none implies another. `completeness` is always `unknown` | AC6, AC7 |
| Explicit states for missing, invalid or unavailable offsets | 8.1: `no_offset`, `invalid_offset`, `unavailable`, and `null` instead of 0 | AC8 |
| Observation time and limits of non-atomic sampling | 8.1: `sampled_from`, `sampled_to`, and the list of limits | AC9 |
| M2 works without PostgreSQL | 4.3: stated as a rule | AC18 |
| ClickHouse client narrow, bounded, cancellable | 9.2 | AC11, AC19 |
| HTTP 200 alone is no proof | 9.2: five conditions | AC19 |
| Migration runner small and transactional where supported | 5.1: one transaction per file; other statements are not supported | AC13 |
| No SQL, credentials or tokens in logs | 7.5 | AC17 |

## Where 0.2 differs from the accepted wording

| ID | Accepted wording | In 0.2 | Reason |
|---|---|---|---|
| B3 | An offset above the second log end gives `gap`; an error or a missing offset gives `unknown` | Own states: `invalid_offset`, `unavailable`, `no_offset`. The overall status is then `unknown` | The owner asked for explicit states |
| I1 | One of 4 places for ClickHouse queries | One of 2 places | Four queries at 512 MiB could leave too little memory for `np-ingest` on the 3 GiB server |
| I4 | Two additional criteria | Four (AC19 to AC22) | Client answers and redelivery are clearer on their own |
| O3 | One connection for the migration lock | A lock that belongs to the transaction | Simpler, and it cannot be left behind |

## Problems the self-review found in my own draft of 0.2

- `/readyz` would have used one of the two query places. It now uses ClickHouse's `/ping`.
- The memory error has one number for two causes: the query is too large, or the whole server is short of memory. A 422 can therefore be misleading. This is now stated.
- Our programs can keep SQL out of their logs, but the servers have logs of their own. Section 7.5 turns PostgreSQL's off for failed statements. ClickHouse's internal query log stays, because M2's tests need it. It contains no secrets.

## At approval

The owner approved revision 0.2 on 2027-01-01 with three clarifications, all in the specification: C1, one active ClickHouse query per request and two in total (9.1); C2, the deadline is enforced (9.1); C3, tests for the database ports and the header timeout (AC20).
