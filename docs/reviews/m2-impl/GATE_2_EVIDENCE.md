# M2 Gate 2 Evidence

**Date:** 2027-01-01 | **Tested commit:** `c118e0f49eaa6088e5439b5bbf29e76662d96bb3` | **Specification:** `docs/plans/M2_PROPOSAL.md`, revision 0.3
**Result:** the tests for AC1 to AC19 and the new regression tests pass on this commit. The independent review of the earlier version found two blocking defects, in the exit code and in the shutdown limit. Neither lost data, and both are fixed: see section 3 and [GATE_2_REVIEW_CONSOLIDATED.md](GATE_2_REVIEW_CONSOLIDATED.md). The fixes themselves had no second independent review; the owner decided that.

**Decision:** the owner approved Gate 2 and accepted M2 on 2027-01-01; see section 10. M3 is not started.

Only documents changed after the tested commit. Repeat with `make m2-test` (16 min 49 s here; it resets the local topic and tables). Gate 1: [GATE_1_EVIDENCE.md](GATE_1_EVIDENCE.md).

## 1. One deviation from the specification, accepted

The specification expected the result of a commit through a callback. **`rdkafka` 0.40.0 never calls that callback for a manual commit:** librdkafka reports the result only if a C callback is registered, and the Rust wrapper registers none. The first version therefore waited for ever after its first commit.

A small helper thread now makes a synchronous commit and passes the answer to the consumer thread over a channel. The consumer thread still makes every decision and never waits, at most one commit is outstanding, and a failure is retried after one second with the newest offset.

The owner accepted this on 2027-01-01. It is change C3 in section 6.4 of the specification.

## 2. Criteria

| ID | Result | Evidence |
|---|---|---|
| AC1, AC3 to AC6, AC12, AC14, AC15 | Pass | The Gate 1 tests again, on the new consumer. AC1: 93 fixtures equal M1 |
| AC2 | Pass | 100,000 generated records equal `np-eval` |
| AC7 | Pass | Unit tests, and 2,000 random stories with partial rebalances, late answers, failed commits and a queue that overflows |
| AC8 | Pass | Unit test: the commit is repeated without any new record |
| AC9 | Pass | One consumer joins and leaves cleanly, another joins and is killed. 3 rebalances, 1,200 rows stored twice, result unchanged |
| AC10 | Pass | 25 seconds without ClickHouse, with `max.poll.interval.ms` at 10 seconds. No consumer left its group. With a queue of 300, up to 695 records waited in the overflow list; a partition assigned meanwhile stayed paused |
| AC11 | Pass | Under load: exit 0 after 1.5 s, 10,000 received and 10,000 committed. During an outage: exit 4 after 8.2 s, 13,500 committed. Before the restart, the tests compare the exit code with Kafka's committed offsets and the rows in ClickHouse. Everything below a committed offset was stored. A restart completes the run each time |
| AC13 | Pass | "partition 1: committed offset 186062, but Kafka has 217057 to 217062". A group without offsets does not start. `init-group` refuses a group that has some |
| AC16 | Pass | 10 of 10 starts under 0.1 s. Broker restart while consuming, and while producing: both runs complete |
| AC17 | Pass | See section 4 |
| AC18 | Pass | Lag 0, then 6 and 12 during an outage, then 0. Freshness grows while the source is idle |
| AC19 | Pass | `verify-approved` (885 files, root equal to the one in `M1_EVIDENCE.md`), 58 Rust tests, Go tests and `lint`. No change in `engine/`, the fixtures or np-gen since `749e101` |

**Tests:** 19 Rust unit tests, 5 Go unit tests for the producer, 5 storage, 4 producer, 11 end-to-end, 13 fault tests and 1 load test.

**Who ran them:** I, the author of the code, ran all container tests, including the fault tests. The independent reviewer read the code and did not use the containers.

## 3. Problems that the tests found

| Problem | Effect | Fix |
|---|---|---|
| The commit callback is never called | The consumer commits once, then never again | The helper thread in section 1 |
| librdkafka remembers a pause after a partition is revoked | A partition that comes back receives nothing, for ever, and looks healthy. No data is lost | Resume partitions before giving them back |
| Partitions lost during a shutdown | Exit code 0 although the last commit had failed. No data is lost | The first fix was incomplete: see B1 |

**Found by the review, now fixed.** The tests for B1 and B2 fail on the old program (`c7fd94b`) and pass now.

| Finding | Old program | Now |
|---|---|---|
| B1: SIGTERM just after the partitions were lost | Exit 0 with 3,400 of 15,004 received records committed | Exit 4 with 4,400 of 15,031 committed; a new consumer completes the run. For exit 0, the program asks Kafka for the committed offset of every partition on which it ever had open work |
| B2: SIGTERM while nobody reads the log | Still alive after 20 s | Exit 4 after 10.0 s; everything committed is stored, and a new consumer completes the run |
| I3: a partition that cannot be paused or resumed | Ignored | The program stops. Unit test |
| I4: a consumer error while a commit is stuck and ClickHouse is down | Still alive after 30 s | Exit 4 after 10.0 s. **Checked once by hand** with an injected fault in a copy; no permanent test |

**Deliberate faults.** Nine were put in by hand and removed again, on the version before the review (`596d36e`). All are caught now.

- **Seven by unit tests:** ignore generations; commit received offsets; let a record overtake the overflow list; drop a record when full; keep revoked records in the list; reset kept partitions; forget a failed commit.
- **Two by container tests:** wait instead of polling when the queue is full; keep the pause on revocation. The second was **not** caught by my first version of its test, which hid the mistake by pausing again. The test was corrected.

## 4. Measurements

| | Peak | Limit |
|---|---|---|
| `np-ingest`, clean run of 100,000 | 75 MiB | 256 MiB target |
| `np-ingest`, with an outage and 200,000 to catch up | 94 MiB | 256 MiB target |
| Kafka, sampled about every two seconds | 461 MiB | 1 GiB |
| ClickHouse, the same | 458 MiB | 3 GiB |
| Both volumes, highest value seen | 816 MiB | 5 GiB |

| Time on this machine, one run each | |
|---|---|
| Send 100,000 records | 0.4 s |
| Until all are stored and committed | 1.7 s |
| Catch up 200,000 after the outage | 3.8 s |
| Metrics query over the dataset | 133 ms |

These times are observations, not benchmarks.

## 5. Toolchain and settings

- All pins are the approved ones; the images and their digests are those of Gate 1. Docker 29.8.2, macOS 27.2.1.
- **Two new locked packages:** `signal-hook-registry` 1.4.9 and `errno` 0.3.15. Tokio's own `signal` feature needs them to receive SIGTERM. No direct dependency was added. The owner accepted both. `test-util` is used in tests only.
- The OSV database lists no advisory for the 123 locked Go and Rust packages. C code inside `rdkafka-sys` is covered only if an advisory names that crate.
- `ingest/Cargo.lock` SHA-256: `85349ff92881ebe478a7efc7986498be88556617183bd4b7860634300f6e2284`

| Effective setting, read from the running servers | Value |
|---|---|
| Topic | append time, `delete`, 7 days, 512 MiB per partition, 128 MiB segments |
| Broker | no automatic topics, offsets topic 1 partition and 1 replica, `message.max.bytes` 1,048,588 |
| ClickHouse | `max_server_memory_usage` 2,899,102,924; `async_insert` is 1 by default, and 0 on every insert (AC12) |
| Containers | 1 GiB and 2 CPUs; 3 GiB and 4 CPUs; ports on 127.0.0.1 only |

## 6. Choices within the specification

1. **Up to 1,000 records per turn.** The consumer looks at the queue after each turn. A full queue is therefore noticed after at most 1,000 records, which wait in the overflow list.
2. **Exit code after a rebalance.** If a partition with open work is lost, its next owner finishes that work. At shutdown, Kafka's committed offsets decide: the code is 0 if they cover the work, whoever committed it, and 4 if they do not or if Kafka does not answer.
3. **The health line follows librdkafka's statistics,** every five seconds.
4. **Two more options** for `run`: `--queue-records` and `--max-poll-interval-ms`. The tests need them.

## 7. Known limits

- **Lag may be stale during a long outage.** The end of the log comes with fetched data, and a paused consumer fetches nothing. The real lag can then be larger than the logged one.
- **Two accepted risks in the ClickHouse client.** The owner accepted them on 2027-01-01 for the pinned version, 26.8.82.12. They were not seen here, but they are **not proven absent**. They are known risks, not resolved defects. Assess them again if the client or the server version changes, or if the system moves toward production.
  - **I1:** an error that arrives in pieces after HTTP 200 could be missed. Then rows could be missing although their offsets are committed.
  - **I2:** a permanent error during a large upload could look like a network error, and be retried for ever. This would be visible and lose nothing.
- **Kafka down during shutdown:** exit 4 after 9.0 s. What is not committed is repeated.
- **No last log line after a forced exit.** If the 10-second limit ends the process, it writes nothing, because a blocked log may be the cause. The exit code is 4.
- **B1 and B2 have one test each,** with one timing. The model test covers many more orders of events, but without the real libraries.
- **A very small queue is slow:** about 1,000 records per second with 300 places. The default is 20,000.
- **Record size:** the memory was measured with generated records, not with the longest legal ones.
- **The M1 validator** is used on both sides of every comparison, so M2 cannot find a fault in it (R7).
- **Not covered, by specification:** power loss, disk loss, broker replication, concurrent producers.

**An accidental exposure.** On 2027-01-01, during Phase 4, I searched `tests/harness/*.py` for the number 100000 to find a fitting generator command. `tests/harness/recipes.py` was not excluded, although I keep it unread so that the M1 oracle stays independent of the production author.

- **What was printed:** eight lines: 53, 192, 227, 355, 385, 396, 407 and 452. They hold one size limit, templates for a manifest entry and for the head of an expected result, the head of a loop, and options for np-gen. I did not open the file.
- **What M2 has in common with them:** `tests/m2/pipeline.py`, written afterwards, passes the same interval, region and network domain to np-gen. About 300 approved fixtures contain the same values. They are inputs; the expected results come from `np-eval`.
- **M1 is not affected.** Its code, oracle and fixtures were accepted before this and have not changed.

## 8. The independent review

One focused, read-only review by someone who did not write this code. **Done on 2027-01-01 by Codex**, on the version before the fixes; the brief is `docs/plans/M2_GATE_2_REVIEW_BRIEF.md`. These six files have about 1,450 lines, including their tests:

| File | Question |
|---|---|
| `ingest/src/progress.rs` | Can any order of events commit past a record that is not stored? |
| `ingest/src/consume.rs` | Rebalance callbacks, pause and resume, the helper thread, errors that should stop and do not |
| `ingest/src/queue.rs` | Can a record be lost, doubled or overtaken? |
| `ingest/src/writer.rs`, `run.rs` | Acknowledge before both inserts? Hang or wrong exit code at shutdown? |
| `ingest/src/model_test.rs` | Is the model of Kafka honest, or does it hide a case? |

Out of scope: style, SQL, the producer, M1, and new features. The three problems in section 3 were all about what the libraries really do, so the reviewer should read library source and not only this code.

## 9. Records

- Linear: M2-D XIA-153, M2-E XIA-154.
- Learning notes: `docs/learning/m2-notes.md`. Runbook: `docs/runbooks/m2-local.md`.
- `AGENTS.md`: the owner authorized a new status line. Section 3 (A6) of the specification lists all its hashes; older records keep theirs.

## 10. Acceptance

The owner approved Gate 2 and accepted M2 on 2027-01-01, with the limits in section 7, within the scope of a personal learning project. PR #15 was merged as `039bf1b`. Its code is that of the tested commit `c118e0f`; only documents changed in between.

**Who checked what:**

| Code | Independent review | Container tests |
|---|---|---|
| Phases 4 and 5 before the fixes (`21447a9`) | Yes, by Codex: changes required | By the author |
| The fixes for B1, B2, I3, I4 and I5 (`c118e0f`) | **No.** Checked by the author only | By the author |

The owner decided that no further review round is needed.
