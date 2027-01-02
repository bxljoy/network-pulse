# M5 Implementation Review — Consolidated

**Date:** 2027-01-02 | **Reviewed commit:** `7f3c51a` | **Specification:** `docs/plans/M5_PROPOSAL.md`, revision 0.2
**Reviewer:** Antigravity, Gemini Neon High (`gemini-4-neon-high`), one fresh read-only T3 Code thread, brief in [M5_IMPL_REVIEW_BRIEF.md](M5_IMPL_REVIEW_BRIEF.md)
**Verdict of the reviewer:** approve with changes: 0 blocking, 4 important, 3 optional
**Result:** all seven confirmed and settled. No second review was made, as agreed, so the fixes were checked only by their author.

The repository had the same commit and a clean status after the review.

## Findings

| ID | Finding | Checked | Resolution |
|---|---|---|---|
| **I1** | An experiment could begin while Prometheus still had the values of the one before. In E4 the age was therefore unknown, and DataStale fired after 21 s for the wrong reason | Confirmed in `E4.json` and `E8.json`: `ingest_up` was 0 before the fault | The start now waits for a stored-through time after the reset, for `up` and for no alerts. E4 and E8 repeated: DataStale after **50.1 s**, with a real age |
| **I2** | The tile of `np-ingest` stays green when the consumer hangs. The specification (5.4) asks for "Stuck" | Confirmed, a gap against the specification | The tile shows STUCK in red. Checked for real in E9 |
| **I3** | Wrong median (11.06, not 11.05). "Each route and status" was not true. Nothing noticed a missing count of store errors | Confirmed | Numbers and text corrected. New `TestTheMeterSeesEachRequest`; it fails if either count is removed. E6 also checks the live counters |
| **I4** | With `np-api` dead, its service levels stay at 100% for up to 30 minutes. Not stated anywhere | Confirmed: the rules follow the specification, and the limit was missing | The six dashboard queries show "unknown" while `np-api` is down, with a live test. Limit stated in the evidence, SLO.md and the runbook. The rules are unchanged |
| **O1** | The cost comparison does not contain the counters inside the program | Confirmed | Stated in the evidence. Not measured |
| **O2** | The runbook entry for LagUnknown does not mention a dead `np-api`. A frozen `np-ingest` keeps its port, so the runbook's step fails | Confirmed | Both added to the runbook. The frozen process is no longer one of the faults in `mystery.py` |
| **O3** | Queue capacity is 0 for about 0.1 s after a start. Pauses, failed commits and two retry causes have no test | Confirmed | Unit tests added, and E4 requires counted pauses. The 0.1 s stays, as a stated limit: changing the consumer for it would mean repeating its whole regression |

The reviewer also named a dashboard setting that no test checked ("unknown" without data). `test_bad_states_do_not_look_good` now checks it.

## What the reviewer confirmed

- **XIA-163:** all counts in the README match the raw records. The change is exactly code 394 and one exact text. Repeating a cancelled insert is safe, because the commit follows the acknowledgement and repeated rows are removed by their Kafka position.
- **Offset safety:** no decision, limit or time at shutdown reads a metric. A slow client or a failure in the metrics thread cannot reach the consumer.
- **Freshness:** no sequence was found in which it claims more than is stored, apart from M2's known risk I1 and jumps of the clock.
- All experiment tables were calculated again from the records and match, except for I1 and I3.

One remark to keep in mind: somebody who cancels the inserts again and again by hand (`KILL QUERY`) would now cause endless retries. They are visible in SinkRetrying and DataStale.

## What the reviewer could not check

Everything that needs to run: tests, containers and the regression. Also the secrets check, the memory of Grafana and ClickHouse in the overwritten first E0 run, and a real retry of the empty `503`.
