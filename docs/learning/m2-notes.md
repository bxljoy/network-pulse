# M2 Learning Notes: Kafka to ClickHouse

**Part 1** (sections 1 to 7) is about storing data correctly. **Part 2** (sections 8 to 14) is about staying correct while things break. To operate the system, see `docs/runbooks/m2-local.md`.

## Try it yourself

```bash
make m2-up m2-build
export CLICKHOUSE_PASSWORD=$(sed -n 's/^CLICKHOUSE_PASSWORD=//p' .env)
build/np-ingest init-group                       # once per new group
build/np-ingest run                              # leave it running, use a second terminal

F=tests/fixtures/golden/golden-gen-v2; mkdir -p scratch
build/np-produce --input $F.jsonl --dataset-id $(jq -r .dataset_id $F.manifest.json) \
  --run-id first --brokers 127.0.0.1:9092 --report scratch/first.json
build/np-ingest wait-for --report scratch/first.json --timeout 30
python3.14 infra/reconcile.py --report scratch/first.json --manifest $F.manifest.json \
  --expected $F.expected.json                    # "equals M1"
```

Stop `run` with Ctrl-C. It stores and commits what it has, then leaves. `make m2-reset` starts from zero.

## The shape of the work

```text
np-produce    file -> Kafka          simulator/internal/produce/{input,send}.go
np-ingest     Kafka -> ClickHouse    ingest/src/
  message.rs    one message -> exactly one row
  progress.rs   which offsets may be committed
  queue.rs      what happens when ClickHouse is slower than Kafka
  consume.rs    the consumer thread: owns Kafka
  writer.rs     the writer task: batches and retries
  store.rs      one insert into both tables
  run.rs        starts both, stops both
metrics.sql   rows -> M1's numbers   infra/clickhouse/
reconcile.py  is it equal to M1?     infra/
```

Start with `progress.rs`, then `queue.rs` and `consume.rs`. `model_test.rs` shows what must always be true.

## 1. Store first, commit after

A committed offset is a promise: "I am finished with everything before this." If you commit and then crash before the insert, Kafka never sends those records again.

I tried it. With the two lines swapped and a `kill -9` between the two inserts, 60 records went in and 40 were stored. Nothing printed an error. Only the count check noticed.

In the correct order, the same crash stores 40 rows **twice** and loses none. That is at-least-once delivery: you choose repeats, because repeats can be repaired and losses cannot.

**Why not exactly-once?** Kafka transactions cover Kafka topics. ClickHouse is outside them, so no setting could make the two steps one.

## 2. Repeats are harmless only if the reads allow for them

`ReplacingMergeTree` removes equal keys "at some point", during a merge. Until then both copies are visible to `count()`. So each query does its own work:

| Question | How it ignores copies |
|---|---|
| What is this event? | `GROUP BY event_id` |
| What did this run send? | `GROUP BY` topic, partition and offset |

The sorting key contains the Kafka position. Without it, a merge could drop one of two *different* versions of an event, and the conflict would disappear with it.

## 3. The order of questions in SQL

Two versions of one event can lie in different windows. Filter by time first, and each window sees one innocent version. `metrics.sql` therefore looks for conflicts over the whole dataset before it thinks about windows, and `throwIf` makes the query fail. An error is better than a number that only looks right.

Three more traps, each covered by a fixture:

- `sum(Int64)` wraps around silently, so sums use `Int128`.
- `quantileExact` picks another position than M1: with 20 samples, p95 is the 20th value instead of the 19th.
- `groupArray` skips nulls. That is right here, because null means "no sample", not zero.

## 4. Partitions and order

Kafka keeps order inside a partition, never between partitions. The key (`node_id`) only chooses the partition. That is why `progress.rs` has one entry per partition, and why results must not depend on arrival order.

`next_offset` is the last offset **plus one**. Kafka commits the position to read next, not the last one read. Mixing these up loses or repeats one record per restart.

## 5. Null is not empty

A blank line is a value of length 0. A null value has no value at all. In Go both look like an empty `[]byte`, but franz-go sends `nil` as null. In Rust they are different types of answer, `Some(&[])` and `None`, so the compiler makes you decide. `input.go` has one `if` and one test just for this.

## 6. Rust ideas in this code

**A borrowed message.** `Incoming<'a>` points into librdkafka's own buffer. The lifetime `'a` stops you from keeping it after the message is gone. `classify` returns an owned row, so the copy happens exactly once, at a place you can see.

**`let ... else`** in `message.rs` takes four `Option`s and leaves early unless all are present. After it, the values are plain.

**Callbacks and ownership.** librdkafka calls `pre_rebalance` from inside `poll`, and the context only gets `&self`. It cannot change the loop's state, so it writes down what happened, and the loop acts on it. The `Mutex` is never contended, but `rdkafka` requires the context to be `Sync`, and the compiler holds us to it.

**Time limits.** An `await` without a timeout can wait for ever. The ClickHouse client has none by default, and its own two settings do not cover the first question about the table's columns. `store.rs` adds the third.

## 7. Why one loop was not enough

The first version was a single loop: poll, insert, commit. It was correct, but while it waited for ClickHouse it did not call `poll`. After five minutes Kafka decides that such a consumer is dead and gives its partitions away. Part 2 is the cure.

---

# Part 2: staying correct while things break

## 8. Two owners and two channels

```text
consumer thread                          writer task (Tokio)
  poll, validate, pause, commit            batch, insert, retry
        |------ records, up to 20,000 ------->|
        |<----- acknowledgements, 1 ----------|
```

The consumer thread never waits for ClickHouse. The writer never touches Kafka. Everything that decides about offsets happens on one thread, so no lock protects a decision.

**Why a plain thread and not a task?** `poll` blocks. Inside the async runtime it would also stop the writer.

**Who owns a batch?** `Batch::into_ack(self)` takes the batch *by value*. After that line the rows are gone, and the compiler stops you from inserting them again. In Go this would be a comment.

## 9. Backpressure: full is not an error

| Queue | What happens |
|---|---|
| 90% full | Pause the partitions, **keep polling** |
| Below 50% | Resume |
| A record does not fit | Keep it in a local list, in order |

The numbers only affect speed. Safety comes from the last row: never wait, never drop. `try_send` helps here, because when it fails it hands the record *back* inside the error. You cannot lose it by accident.

I replaced "keep polling" with a plain wait. The outage test failed at once.

## 10. Generations: which acknowledgement still counts?

Partition 0 is taken away and comes back while its old records are still in the queue. Kafka restarts at the committed offset. Then an acknowledgement arrives for the *old* records. Trust it, and you may commit past records of the new round that are not stored yet.

So every assignment of a partition gets a number that is never used again. An acknowledgement with an old number is ignored, **for that partition only**. Partitions that were never lost keep their progress.

`model_test.rs` plays 2,000 random stories with losses, late answers and failed commits. After each commit it checks one sentence: *everything before a committed offset is stored.* I broke the code in seven ways; every one was caught.

## 11. Three surprises from the libraries

These cost the most time, and none was visible in the code.

**A callback that is never called.** `rdkafka` has a `commit_callback`. In version 0.40.0 it never fires for a manual asynchronous commit. The first commit worked, its answer never came, and the consumer waited for ever. Now a small thread makes a synchronous commit and passes the answer on.

**A pause that outlives the partition.** librdkafka remembers that you paused a partition, even after the partition is taken away. When it came back, it stayed silent: assigned, healthy, and no records. The cure is to resume partitions just before giving them back.

**My first test for that did not catch it.** The test sent so many records that the queue filled again. The next pause and resume repaired the flag and hid the mistake. I only noticed because I removed the fix to see the test fail. A test that has never failed has not proved anything.

## 12. Shutdown in order

1. Take no new records.
2. Let the writer finish the queue. It gets 8 seconds.
3. Commit, then leave the group, so that the next consumer starts at once.
4. After 10 seconds, end anyway. That is safe, because it is the same as a crash.

Exit code 0 means "everything received is stored and committed". It was wrong twice, for the same reason: the partitions were taken away, and with no partitions left, "everything" was trivially complete. The first fix only looked at partitions lost *after* the stop signal. The review found the case just before it. **The lesson:** an empty list of open work is not proof that the work is done. The program now remembers what it received from lost partitions and asks Kafka how far the group has committed.

**Who ends a program that is stuck?** Not the stuck part. If nobody reads the log, writing a log line blocks, and a timer on the same thread never fires. So the 10-second limit has a thread of its own that only sleeps and then ends the process. It does not even log.

## 13. Lag and freshness belong together

| Lag | Freshness | Meaning |
|---|---|---|
| 0 | small | All is well |
| 0 | growing | Nobody is sending |
| growing | growing | The consumer is behind |
| stuck above 0 | growing, and no errors | Look closer: this was the pause bug |

**A limit:** the end of the log comes with fetched data. A paused consumer fetches nothing, so during a long outage the lag in the log line stands still while the real one grows.

## 14. When Kafka has deleted what you need

If a committed offset is no longer in the log, a consumer can jump to the start, jump to the end, or stop. The first two hide a hole in the data. This one stops, and names the partition, the offset and what Kafka still has. The source file is the way back.

## Exercises

They wait until the project is built. The ideas are in section 12 of the specification.
