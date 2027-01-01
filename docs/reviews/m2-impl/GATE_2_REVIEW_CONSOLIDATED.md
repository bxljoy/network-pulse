# M2 Gate 2: Consolidated Code Review

**Date:** 2027-01-01 | **Reviewer:** Codex (`gpt-6.3-astra`, high effort), one round, read-only | **Commit:** `21447a9` | **Brief:** `docs/plans/M2_GATE_2_REVIEW_BRIEF.md`
**Codex verdict:** CHANGES REQUIRED. **Claude Code agreed.**

**Status:** the owner approved fixes 1 to 4 and accepted I1 and I2 as known limits. The fixes are in `c118e0f`; see [Resolution](#resolution). The sections before it show the state at the time of the review.

Claude Code, the author, checked every finding afterwards, on the real servers or in scratch copies.

**What holds:** Codex found no way for the queue, the generations or the commit order to pass an unstored record. Neither blocking defect loses data.

## Findings

| ID | Codex class | Finding | Check by the author | Proposed class |
|---|---|---|---|---|
| B1 | Blocking | SIGTERM and a revocation in the same poll: exit code 0 although work was open | **Confirmed.** With the timing forced, the real program said `complete: true` and exit 0 with half the run uncommitted. The next consumer finished the run | Blocking |
| B2 | Blocking | If nobody reads stderr (a full pipe), logging blocks and the program ignores SIGTERM | **Confirmed** on the unchanged program: alive 20 s after SIGTERM. `kill -9` works and is safe | Blocking |
| I1 | Important | The ClickHouse client can miss an error that arrives in pieces after HTTP 200 | The client behavior is real, but this server does not answer that way with our settings. A constraint error late in an insert of 3 million rows gave HTTP 500. Other late errors were not tried | Optional |
| I2 | Important | A permanent error during a large upload can look like a network error, and is retried for ever | **Not seen** on the real server: 9 of 9 dropped tables stopped the program with exit 4. If it happened, it would be visible and lose nothing | Optional |
| I3 | Important | Pause and resume report errors per partition, and the code ignores them | Confirmed in the library source. It needs a partition that the client does not know; no normal case is known | Important, small |
| I4 | Important | A consumer error is reported only after the helper's open commit has ended | Confirmed by reading. A stop signal still ends the process after 10 s | Important |
| I5 | Important | Tests: AC11 trusts the program's own `complete`; the model checks a commit only when it is answered, and never lets it succeed in part; AC10 can miss early records | Right for AC11, which is why B1 was missed. The stricter model was tried in a copy and **passes**. Order within a partition is checked by the program itself in `Batch::push` | Important |

## Proposed fixes

1. **B1:** read the stop flag again directly after each poll, before acting on events. Add the sequence as a test.
2. **B2 and I4:** let a separate small thread enforce the 10 seconds, so that a blocked log or an open commit cannot stop the exit. It only needs to end the process, which is as safe as a crash. Report a consumer error before waiting for the helper. Codex proposes a logging thread instead; that is more code, and it would drop log lines. Add a test with a full pipe.
3. **I3:** check the result of each partition after pause and resume, and stop with an error.
4. **I5:** AC11 compares stored rows and committed offsets itself, before the restart. Take over the stricter model. Count received records from the moment of assignment in AC10.
5. **I1 and I2:** no change now. Look again if the client or server version changes.

Then run `make m2-test` once on the final code. A second review round is not needed for changes of this size.

## Remaining risks after the fixes

- I1 and I2 depend on how this server version answers.
- The known limits in section 7 of `GATE_2_EVIDENCE.md` stay, above all the lag that stands still while paused.
- Codex did not use the containers, so it did not repeat the fault tests.

## Recommendation

**Do not accept Gate 2 on `21447a9`.** Approve the fixes above, then accept if the full suite and the new tests pass.

## Resolution

Decided by the owner and done on 2027-01-01. Tested commit: `c118e0f`.

| ID | Outcome |
|---|---|
| B1 | **Fixed, differently from the proposal.** The owner asked for the actual state instead of another look at the stop flag. The program remembers up to which offset it received records of a lost partition. Before it reports success, it asks Kafka whether the group has committed that far. No answer means exit code 4 |
| B2 | **Fixed.** One thread waits for the signal, sleeps 10 seconds and ends the process with code 4. It writes no log line |
| I1, I2 | **Accepted risks** for the pinned ClickHouse version. Known risks, not resolved defects: not seen, but not proven absent. Assess them again if the client or server version changes, or if the system moves toward production |
| I3 | **Fixed.** Any partition that cannot be paused or resumed stops the program |
| I4 | **Fixed.** The same 10-second limit starts before the program waits for an open commit. The defect needs a stuck commit and a ClickHouse outage together. Checked once with an injected fault |
| I5 | **Fixed.** The AC11 tests compare the exit code with Kafka and ClickHouse before the restart. Only the number of received records comes from the program, because nobody else knows it. The model is stricter, and AC10 counts from the moment of assignment |

The new tests for B1 and B2 fail on the old program. Results: [GATE_2_EVIDENCE.md](GATE_2_EVIDENCE.md).

**Not reviewed independently:** the fixes, by decision of the owner. The author ran all container tests; the reviewer ran none.

**Recommendation after the fixes:** accept Gate 2 on `c118e0f`. The owner did so on 2027-01-01.
