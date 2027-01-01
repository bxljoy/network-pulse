# M2 Proposal — Findings Resolution and Self-Review

**Date:** 2027-01-01 | **Applies to:** `docs/plans/M2_PROPOSAL.md` draft 0.3
**Source:** `M2_PROPOSAL_CONSOLIDATED_REVIEW.md`. The reviewed text is kept as `M2_PROPOSAL_v0.2_as_reviewed.md` (SHA-256 `f842adeb61a938709232753e8a5f814795ac7e59b38bfe55dd114ca9518e8e4b`).
**Owner decisions, 2027-01-01:** accept B1–B5 and I1–I8; one consumer thread with an async writer; defer exercises until the project implementation is complete; apply the `AGENTS.md` change. No further review round.

"Resolved" means resolved in the specification. Nothing has been built or run. This self-review was done by the author of the proposal and is not an independent check.

## Blocking findings

| ID | Resolution in 0.3 | Section | Criterion |
|---|---|---|---|
| B1 | Assignment generations; stale acknowledgements ignored; both inserts before acknowledgement; last offset plus one; failed commits stay due; one thread owns commits and rebalances | 6.1–6.4 | AC6, AC7, AC8, AC9 |
| B2 | Sample count defined, null when there are no samples, zero sums, unreduced pairs, integer window positions | 7.2, 7.3 | AC1, AC2 |
| B3 | Conflict and range checks over the whole dataset, before windows; the query fails instead of returning values | 7.2 | AC1, AC5 |
| B4 | Producer run report and four completeness conditions; an empty run is explicit | 5.3, 8 | AC14 |
| B5 | Full `rejects` table with nullable fields; deduplication by Kafka position in every attempt query; integrity check across both tables | 5.2, 5.4, 7.1 | AC4, AC15 |

## Important findings

| ID | Resolution in 0.3 | Section | Criterion |
|---|---|---|---|
| I1 | `async_insert=0`, explicit timeouts, listed temporary errors, shutdown limits | 6.6, 6.7 | AC11, AC12 |
| I2 | Claim limited to retention; `init-group` refuses a used group; reset covers the group; a lost offset is reported with its range | 5.4, 6.7 | AC13 |
| I3 | Healthy broker first, 5-second metadata refresh, IPv4 address, named fallback pin | 4 | AC16 |
| I4 | Consumer thread and writer task; pause at 90%, keep polling, resume below 50% | 6.1, 6.5 | AC10 |
| I5 | Whole file checked before sending, 900,000-byte line limit; the consumer checks 65,536 bytes itself | 5.2, 5.3 | AC15 |
| I6 | Status, reconciliation and aggregates compared for all 91 fixtures | 8 | AC1 |
| I7 | Exact patch version and digests; disk limit described as a check; internal topic set to one replica | 4, 5.1 | AC17 |
| I8 | Amendments A1 to A6; lag and freshness defined | 3, 6.8 | AC18 |

Adopted optional items: O3 (simple key parsing, 5.2), O4 (no date library, 4) and O5 (shared batch code, 11). Not adopted: O1 and O2, for the reasons in the consolidated review.

## Where 0.3 differs from the accepted wording

| ID | Accepted wording | In 0.3 | Reason |
|---|---|---|---|
| B1 | Discard records from an old assignment | The writer skips them, but safety rests on ignoring stale acknowledgements | A batch already being inserted cannot be recalled |
| I4 | Reserve queue space before receiving | Pause at 90%; a record that does not fit goes to an ordered overflow list while polling continues | See C2 below |
| I6 | Exclude the input file hash | Take the hash from the producer's report | All 91 fixtures can then be compared with no exceptions |

## Owner clarifications at approval, 2027-01-01

- **C1, section 6.2.** The first text of 0.3 used one generation for the whole assignment. In a partial rebalance, that would have discarded the progress of retained partitions. Generations now belong to single partitions, which is also what finding B1 originally asked for.
- **C2, section 6.5.** The first text stopped the program when the queue was completely full. Now nothing stops: the record is kept in order, and polling continues.

## Your eight required definitions

| Requested | Section |
|---|---|
| Assignment generations and stale acknowledgements | 6.2 |
| Contiguous durable offsets per partition | 6.3 |
| Failed commits and partition revocation | 6.2, 6.4 |
| Backpressure with continued polling | 6.5 |
| Run boundaries and completeness | 5.3, 8 |
| Deduplication of accepted and rejected records | 5.4, 7.1 |
| Whole-dataset conflict detection before windows | 7.2 |
| Exact M1 metric semantics | 7.3 |

## Self-review results

- Every accepted finding has a section and at least one acceptance criterion, and every criterion is assigned to a phase.
- No service, topic or framework was added compared with 0.2. The additions are a small report file and two subcommands, `init-group` and `wait-for`.
- Callback behavior was checked in the `rdkafka` 0.40.0 source: rebalance and commit callbacks run inside `poll()`, and a poll with a time limit returns after a rebalance without delivering a record.
- Problems found and corrected during this review: column names in the metrics query that could be read as circular; whether a commit may overlap a generation change; how the reset command detects a running consumer.
- **Open until implementation:** R1 to R6 and R8 in section 14 of the proposal. R7 is an accepted limit.
