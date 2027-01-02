# M5 Runbook: is the pipeline healthy, and what to do if not

Synthetic data, one machine, no notifications. Messages and exit codes of `np-ingest` are in the [M2 runbook](m2-local.md).

## 1. Start, check, stop

| Step | Command |
|---|---|
| Containers, tables, Prometheus, Grafana | `make m5-up` |
| A new topic only: start offsets | `build/np-ingest init-group` |
| Consumer, in a terminal of its own | `make m5-ingest` |
| API, in a terminal of its own | `make m5-api` |
| Dashboards | <http://127.0.0.1:3300> |
| Alerts, and a place to try PromQL | <http://127.0.0.1:9090/alerts> |
| Stop | Ctrl-C twice (consumer, API), then `make m5-down`. All data stays |

**It works if** <http://127.0.0.1:9090/targets> shows three targets as UP. The freshness age appears after the second scrape, so after about 10 seconds.

## 2. "Is it healthy?" in four looks

Look in this order. Each answer is only worth something if the one before it is good.

1. **Programs.** Are `np-ingest` and `np-api` up? Without `np-api`, lag and freshness are unknown.
2. **Dependencies.** Do Kafka, ClickHouse and PostgreSQL answer?
3. **Freshness.** "Everything is stored up to … ago" should be under 10 seconds, also when nothing is sent.
4. **Lag.** Falling or near 0?

The word "unknown" on gray means that nobody can say. It does not mean 0. A healthy dashboard is also **not** a proof that the data is right. Only the comparison with `np-eval` is:

```bash
python3.14 infra/reconcile.py --report REPORT --manifest MANIFEST --expected EXPECTED
```

## 3. Alerts

### IngestDown

**Means:** Prometheus cannot reach port 9464. **Does not mean** that data is lost: what is not committed stays in Kafka.
**Look:** the last log line of `np-ingest`, then the table in the M2 runbook. Lag still comes from `np-api` and grows.
**Do:** start it again with `make m5-ingest`. If that says the address is in use, the old process is still there but frozen: `pkill -KILL -x np-ingest`, then start again. After `kill -9` or a crash, Kafka waits up to 10 seconds before it hands over the partitions.
**Recovered when:** lag falls and the freshness age is under 10 seconds.

### ApiDown

**Means:** nobody measures lag and freshness now, and clients get no answers. **Does not mean** that storing has stopped: look at "stored" in "Records per second".
**Do:** read its last log line, then `make m5-api`.
**Recovered when:** the age is back. That needs one moment in which the commits have reached an end of the log that was seen after the start.

### LagUnknown

**Means:** the offsets of at least one partition cannot be read. **Look:** `np_kafka_catch_up_state` and the Kafka tile.
**Do:** `np-api` down (ApiDown fires too): start it first. Kafka down: section 4. Kafka up, and the state is "unknown": the group has no start offsets, so run `build/np-ingest init-group`.

### DataStale

**Means:** something that reached Kafka more than 30 seconds ago may be missing in ClickHouse, **or nobody knows**. **Does not mean** that events are old, and it can come from a large burst that is still being stored.
**Look:** another alert usually names the cause. If there is none, compare "received" and "stored".
**Do:** nothing, if the lag falls. Otherwise follow the other alert.

### SinkRetrying

**Means:** ClickHouse refuses inserts or does not answer, and the same batch is sent again, for as long as it takes. Nothing is committed in that time. **Look:** `np_ingest_insert_retries_total` by cause. `network` and `timeout`: ClickHouse is away or frozen. `server`: it answers and refuses; the log line `insert_retry` has the text.
**Do:** start ClickHouse. The consumer goes on by itself after at most 10 seconds.
**Does not catch** an outage while nothing is being sent: then nobody inserts, and only the ClickHouse tile turns red.

### ConsumerStuck

**Means:** `np-ingest` answers Prometheus, but its loop has stood still for 15 seconds. All its other numbers are old. Known cause: nobody reads its log, so a full pipe blocks it.
**Do:** stop it. Send SIGTERM first; it ends within 10 seconds in any case. Start it with a log that somebody reads, or with `2> file`.

### DependencyDown

**Means:** the service did not answer `np-api`. The answer of ClickHouse is only a ping, so it can be "up" and refuse inserts.

| Service | What fails |
|---|---|
| Kafka | Sending, storing and lag. API answers still work, and say `unknown` for catch-up |
| ClickHouse | Storing, and the two `/v1/datasets` requests (503) |
| PostgreSQL | `/v1/devices` and `.../nodes` (503). Storing goes on |

**Do:** `make m5-up` starts whatever is stopped. A frozen container needs `docker compose -p networkpulse unpause SERVICE`.

### RetentionGap

**Means:** Kafka has deleted records that were never stored. **This is the only alert that means lost data.** The consumer stops by itself with "records were deleted before they were read".
**Do:** the records must be sent again. The simplest way is a new topic, which also empties the tables:

1. Stop the consumer.
2. `make m2-reset`
3. `build/np-ingest init-group`
4. `make m5-ingest`
5. Send the files again with `build/np-produce`.
6. Compare with `reconcile.py`, as in section 2.

## 4. Incidents

| Incident | What you see | Way back | What you need not do |
|---|---|---|---|
| Consumer dead | IngestDown, then DataStale | `make m5-ingest` | Change any offset |
| ClickHouse away | DependencyDown, SinkRetrying, DataStale; queue full and paused. If it is frozen, SinkRetrying needs up to a minute, because the insert first has to time out | `make m5-up`. If the consumer has ended, also `make m5-ingest` | Send files again |
| Kafka away | DependencyDown, LagUnknown, DataStale | `make m5-up`. Consumer and API reconnect by themselves. Send again what `np-produce` reported as failed | Restart the consumer |
| Consumer stuck | ConsumerStuck, DataStale | Stop it, `make m5-ingest` | Reset the topic |
| Deleted records | RetentionGap | Section 3, RetentionGap | |
| Everything "unknown" | ApiDown, or Prometheus is stopped | `make m5-api`, or `make m5-up` | |

Every recovery ends the same way: no alert, lag near 0, freshness age under 10 seconds, and for certainty `reconcile.py`.

## 5. What the numbers do not say

- After a restart of `np-ingest`, all its counters start at 0. What happened after the last scrape of the old process, at most 5 seconds, is never seen. The log has it.
- An error that ends `np-ingest` at once is never in a metric. `up` and the last log line show it.
- While Prometheus is stopped there is a gap. Nobody fills it, and the service levels do not count that time at all.
- While `np-api` is down, the API service levels say "unknown" on the dashboard. The rules behind them still have the number from before, for up to 30 minutes.
- Percentiles are estimates within a bucket.
- A single missed scrape is not visible. Prometheus repeats a value for up to 15 seconds.
