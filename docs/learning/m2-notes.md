# M2 Learning Notes, Part 1: Kafka to ClickHouse

**Scope:** Phases 1 to 3, up to Gate 1. Part 2 (backpressure, rebalances, shutdown) comes with Phase 4.

## Try it yourself

```bash
make m2-up m2-build
export CLICKHOUSE_PASSWORD=$(cut -d= -f2 .env)
build/np-ingest init-group                       # once per new group
build/np-ingest run                              # leave it running, use a second terminal

F=tests/fixtures/golden/golden-gen-v2; mkdir -p scratch
build/np-produce --input $F.jsonl --dataset-id $(jq -r .dataset_id $F.manifest.json) \
  --run-id first --brokers 127.0.0.1:9092 --report scratch/first.json
build/np-ingest wait-for --report scratch/first.json --timeout 30
python3.14 infra/reconcile.py --report scratch/first.json --manifest $F.manifest.json \
  --expected $F.expected.json                    # "equals M1"
```

Stop `run` with Ctrl-C. In this phase that is the same as a crash, and the design allows it. `make m2-reset` starts from zero.

## The shape of the work

```text
np-produce    file -> Kafka          simulator/internal/produce/{input,send}.go
np-ingest     Kafka -> ClickHouse    ingest/src/
  message.rs    one message -> exactly one row
  batch.rs      rows that are inserted together
  progress.rs   which offsets may be committed
  store.rs      inserts, timeouts, retries
  consume.rs    the loop that connects them
metrics.sql   rows -> M1's numbers   infra/clickhouse/
reconcile.py  is it equal to M1?     infra/
```

Start with `progress.rs` and `consume.rs`.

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

**Async inside a normal loop.** `runtime.block_on(...)` runs one future to its end on the current thread. There are no other tasks yet, so nothing runs in parallel. Phase 4 changes that.

**Time limits.** An `await` without a timeout can wait for ever. The ClickHouse client has none by default, and its own two settings do not cover the first question about the table's columns. `store.rs` adds the third.

## 7. What is still weak, and why Phase 4 exists

While the loop waits for ClickHouse, it does not call `poll`. After five minutes, Kafka decides the consumer is dead and gives its partitions away. Nothing is lost, but work is repeated. The cure is one thread that always polls and a separate task that writes, with a bounded queue between them.
