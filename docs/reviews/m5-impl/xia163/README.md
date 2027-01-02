# XIA-163: what happens when ClickHouse is stopped during inserts

**Date:** 2027-01-01. Script: `tests/m5/xia163.py`. One JSON line per run in this folder.

## Before the change

The accepted `np-ingest` was built from unchanged source (SHA-256 `7f6663f2…`). Each run follows M2's `test_ac11_sigterm_during_an_outage`: 100,000 records, batches of 500, `docker compose stop` as soon as more than 2,000 records are stored.

| Setting | Runs | Network error, retried | Code 394, program ends | `503` without a code, program ends | Stored at the end | Consumer paused at the stop |
|---|---|---|---|---|---|---|
| Alone (`before-alone`) | 20 | 20 | 0 | 0 | 18,000 to 19,000 | Not recorded |
| Alone again (`before-alone-paused`) | 3 | 3 | 0 | 0 | 18,000 to 19,000 | **Always** |
| After AC9 and AC10 (`before-suite`) | 10 | 10 | 0 | 0 | Run 1: 10,500. Runs 2 to 10: 18,000 to 19,000 | Not recorded |
| After a killed consumer (`before-killed`) | 20 | 12 | **6** | **2** | 5,500 to 14,500 | **Never** |

Median duration of the last inserts: 2 ms in every setting. After all 53 restarts the result was equal to `np-eval`, and no committed position was missing in ClickHouse.

**The last setting was not in the specification.** The two approved ones did not reproduce the defect. But run 1 of "suite" looked different from runs 2 to 10, and that led to the cause. The setting only repeats what M2's tests do before each case.

## Why the full suite failed and single tests did not

1. M2's tests end a consumer with `kill -9`. Kafka keeps the dead member for up to 10 seconds (`session.timeout.ms`).
2. In the full suite the next test starts within that time, so its consumer gets its partitions **after** all 100,000 records were sent. The stop then comes in its first, busy phase: it is not paused and sends one insert after the other.
3. Alone, the consumer works while the records are being sent. When the sending ends, its queue is already 90% full, and it is paused. A paused consumer polls for up to 100 ms per turn and sees an acknowledgement only then, so few inserts run.
4. An insert that runs at the moment of the stop gets 394. One that just arrives gets the empty 503. Otherwise there is a network error.

Points 1 to 3 are measured through the numbers in the table. The size of the 100 ms effect in point 3 is read from `consume.rs`, not measured on its own.

| Hypothesis of section 8.2 | Result |
|---|---|
| H1, only a race | Right about the three answers, wrong that the setting does not matter |
| H2, inserts are slower after AC9 and AC10 | **Refuted.** They take the same 2 ms |
| H3, something else | No unknown answer was seen |

So it is a real gap in `np-ingest` and not a weakness of the test: **a planned stop of ClickHouse under load ended the consumer in 8 of 20 cases.** No data was lost, but somebody had to start it again.

## Decision (section 8.4)

| Condition | Result |
|---|---|
| 1. A 394 or an empty 503 was reproduced and stopped the unchanged program | Yes, 6 and 2 times |
| 2. Every answer is 394, the empty 503 or already temporary | Yes |
| 3. Every run ends equal to `np-eval` | Yes, 53 of 53 |
| 4. A missing table and wrong credentials still stop the program | Checked with the changed program, below |

C1 was therefore applied, as the owner had approved it in D2.

## After the change

The change is in `ingest/src/store.rs` only: code 394 in the list, and the exact text `503 Service Unavailable`. The binary (`ed230c6b…`) contains no M5 metrics yet, so only this change is measured.

| | Before | After |
|---|---|---|
| Runs after a killed consumer | 20 | 30 (`after-killed`) |
| First answer: 394 / `503` / network error | 6 / 2 / 12 | 12 / 0 / 18 |
| The consumer ended by itself | **8** | **0** |
| Equal to `np-eval`, no gap in the committed positions | 20 | 30 |

`tests/m5/test_permanent.py` shows condition 4: with a missing table (code 60) and with a wrong password (code 516) the program ends at once, without a second attempt and without a commit. After the repair, everything arrives.

**Limit:** the empty `503` did not occur in the 30 runs after the change. For this answer there are the two reproductions before the change and a unit test with the recorded text, but no run in which it was retried for real.

**What stays as it was:** the waiting time between attempts grows from 0.1 to 10 seconds, the number of attempts has no limit, and a SIGTERM ends the attempts after 8 seconds. That is M2's rule and was not changed.
