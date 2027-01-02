# M5 Proposal and Specification — Reliability and Observability

**Status:** APPROVED as the M5 specification, revision 0.2, by the owner on 2027-01-01, with decisions D1 to D10. Phases 1 to 5 are authorized, up to Gate 5.
**Date:** 2027-01-01 | **Baseline:** `main` at `0d9dae4` | **Author:** Claude Code
**Builds on:** Master Plan v0.4, ADR-001 to ADR-004, threat model v0.4, the M2, M3 and M4 specifications

**History:** draft 0.1 was reviewed once by Antigravity. The owner accepted the findings with the author's recommended resolutions. See [the consolidated review](../reviews/m5-proposal/M5_PROPOSAL_CONSOLIDATED_REVIEW.md). Revision 0.2 was checked by its author only, as the owner decided.

This file is the M5 specification, and sections 3 to 7 serve as ADR-009 (operations). It was written without running anything. Section 16 lists what is assumed and must be proven first.

## 1. Learning objectives

After M5 the owner can explain, with evidence from this machine:

1. What a counter, a gauge and a histogram each promise, and what Prometheus does when a value is missing.
2. Why "zero", "unknown" and "old" are three different answers, and how a dashboard can confuse them.
3. Why the consumer is the wrong witness for its own lag.
4. How a fault travels: cause, metric, behavior, recovery, proof that no data was lost.
5. How to write an SLI and an SLO, and what an error budget says after an outage.
6. How to instrument Go and Rust without changing what the programs do.

## 2. Scope and non-goals

**In M5:** the XIA-163 investigation; metrics in `np-ingest` and `np-api`; Prometheus and Grafana from versioned files; eleven small experiments; three SLOs; one runbook.

**Not in M5:** OpenTelemetry, tracing, Loki, Elasticsearch, VictoriaMetrics, Alertmanager or any notification, Kubernetes, external services; exporters for Kafka, PostgreSQL, ClickHouse or containers; a push gateway; a process supervisor; changes to `engine/`, `np-gen`, `np-produce`, the schemas, `contracts/openapi-v1.yaml` or offset handling; M4 benchmarks; M6 and M7.

Nothing here shows high availability or production durability. Everything runs on one machine.

### Amendments to approved documents

The fingerprinted documents keep their bytes. For M5 only:

| # | Approved text | M5 rule |
|---|---|---|
| A1 | One owner exercise per milestone | Prepared but deferred, as in M2 to M4 |
| A2 | VictoriaMetrics as an optional comparison (Master Plan section 2) | Not done |
| A3 | M2 section 6.6: the list of temporary errors | **Only if** the investigation meets the conditions in section 8.4, two answers are added |
| A4 | M3: every path except `/healthz` needs the token | Still true on port 8080. Metrics get a listener of their own, outside the OpenAPI contract |
| A5 | Threat model: authentication for local services | Metrics, Prometheus and Grafana have no login. They listen on loopback only and show counts, offsets and durations of synthetic data |

## 3. Decisions of ADR-009

| # | Decision | Reason |
|---|---|---|
| 1 | Prometheus pulls from two programs, `np-ingest` and `np-api` | Two scrape targets cover every question in section 5 |
| 2 | **`np-api` reports lag and freshness, not `np-ingest`** | A paused consumer fetches nothing, so its own lag stands still (known limit of M2). A dead consumer reports nothing. `np-api` already reads the offsets from Kafka, in the order that gives `caught_up` its meaning |
| 3 | Values from Kafka and the stores are read **at the moment of the scrape**. What cannot be read is left out, never repeated or set to 0 | Prometheus then marks the series as ended, and "unknown" stays visible |
| 4 | Freshness is a point in time: "every record that reached Kafka before T is stored" | It is true for an idle source, a busy one and during an outage (section 5.3) |
| 5 | Metrics are off by default. A flag turns them on, for a loopback address only | M2's tests run up to three consumers at once and stay as they are |
| 6 | `np-produce` gets no metrics. The production rate comes from the end of the Kafka log | It runs for seconds, often shorter than a scrape interval, and the broker's count is the acknowledged one |
| 7 | A Compose project of its own, `networkpulse-obs` | No M2 or M3 container, volume or command changes, as in M4 |
| 8 | Alert rules are evaluated and shown, but nobody is notified | They teach detection without Alertmanager |
| 9 | Metrics are never canonical. Correctness is always proven by comparison with `np-eval` | ADR-004 |

## 4. Architecture

```text
np-gen -> np-produce -> Kafka -> np-ingest -> ClickHouse         (unchanged)
                          |         |             |
                          |         | :9464       |     PostgreSQL
                  offsets |         | /metrics    | ping   | ping
                          v         v             v        v
                        np-api :8080 (unchanged) + :9465 /metrics
                                    |
             pull every 5 s         v
             Prometheus 127.0.0.1:9090  ->  Grafana 127.0.0.1:3300
             (rules, 7 days)                (read-only, from files)
```

Both programs run natively on the Mac and listen on 127.0.0.1. The containers reach them through `host.docker.internal` (P1).

### Changes to accepted code

| File | Change | Why it is needed | What it cannot affect |
|---|---|---|---|
| `ingest/src/metrics.rs` (new) | The metrics, and a thread that answers `GET /metrics` | M2's amendment A4 moved this to M5 | It reads atomics, and asks the system for CPU and memory at a scrape |
| `ingest/src/run.rs`, `main.rs` | Flag `--metrics-listen`, default `off`; start the thread | As above | Without the flag, no thread and no port |
| `ingest/src/consume.rs`, `writer.rs` | Update a metric next to the counts that the health log already keeps; time each insert | As above | No branch, wait or error depends on a metric |
| `ingest/src/store.rs` | At most the change of section 8.4 | XIA-163 | Decided separately |
| `api/` | Count requests in `observe`; a collector; a second listener behind `--metrics-listen`, default `off` | M5 | Answers, statuses and log lines on port 8080 stay the same |
| `infra/np.py` | Repeat a failed volume measurement, at most three times | Section 8.5 | The 5 GiB limit stays |

**The Rust endpoint.** It is a plain thread with `std::net::TcpListener`, about 60 lines. It serves one connection at a time and reads at most 4 KiB. One limit of 2 seconds covers the whole connection, so a client that sends single bytes cannot hold it. Every answer has `Content-Length` and `Connection: close`; everything but `GET /metrics` gets 404. Only a loopback address is accepted. It is not part of the async runtime, so a blocked writer cannot hide the metrics. The port is opened before Kafka is contacted; if it is taken, the program stops there. If the thread dies later, ingestion goes on and `up` becomes 0. A Rust web framework would be a large dependency for one fixed answer.

**The Go collector.** One scrape asks Kafka, ClickHouse (`/ping`) and PostgreSQL in parallel, with one deadline of 3 seconds. The scrape timeout is 4 seconds. A frozen store therefore costs its own series only, not the whole scrape. The checks never take one of the two ClickHouse query places. One lock covers a whole collection, so two scrapes at once cannot mix.

## 5. Metrics

### 5.1 `np-ingest` (port 9464)

All counters start at 0 when the process starts. Use them only through `rate()` or `increase()`.

| Name | Type | Unit | Labels | Meaning | Limits |
|---|---|---|---|---|---|
| `np_ingest_records_total` | Counter | records | `outcome`: accepted, rejected | Records received and validated | Redelivered records count again |
| `np_ingest_rejects_total` | Counter | records | `reason`: the 9 fixed codes | Why records were rejected | As above. Never a part of the record |
| `np_ingest_stored_records_total` | Counter | records | none | Records confirmed in both tables | Physical rows, with repeats. Not the number of events |
| `np_ingest_insert_seconds` | Histogram | seconds | `outcome`: ok, failed | One attempt to store one batch | A hanging attempt appears only when it ends, after up to 40 s for one table, 50 s for the first insert |
| `np_ingest_insert_retries_total` | Counter | attempts | `cause`: network, timeout, server | Temporary failures | A permanent error ends the process, so **no scrape can show it**. Look at `up` and the last log line |
| `np_ingest_sink_retrying` | Gauge | 0 or 1 | none | The last attempt failed and is being repeated | 0 does not mean "up": with nothing to store, nobody notices an outage |
| `np_ingest_queue_records` | Gauge | records | none | Records waiting for the writer | Read at the scrape; short peaks are missed |
| `np_ingest_queue_capacity_records` | Gauge | records | none | Size of the queue | Constant |
| `np_ingest_overflow_records` | Gauge | records | none | Records that did not fit | As for the queue |
| `np_ingest_paused` | Gauge | 0 or 1 | none | Kafka partitions are paused | Short pauses are missed; the next metric counts them |
| `np_ingest_pauses_total` | Counter | pauses | none | How often backpressure began | The pause at shutdown does not count |
| `np_ingest_commits_total` | Counter | commits | `result`: ok, failed | Answers to offset commits | A failed commit is repeated after 1 s. It loses nothing |
| `np_ingest_assigned_partitions` | Gauge | partitions | none | Partitions owned now | |
| `np_ingest_loop_timestamp_seconds` | Gauge | Unix time | none | Last turn of the consumer loop | If it stands still, the other values of this table are old although `up` is 1 |
| `np_ingest_cpu_seconds_total` | Counter | seconds | none | CPU time of the process | From `getrusage` |
| `np_ingest_max_resident_bytes` | Gauge | bytes | none | Highest memory use so far | A peak: it never falls. Not the same as M2's `footprint` |

### 5.2 `np-api` (port 9465)

| Name | Type | Unit | Labels | Meaning | Limits |
|---|---|---|---|---|---|
| `np_api_requests_total` | Counter | requests | `route`: the 6 patterns or `none`; `code`: status | Answered requests | 401 has the route `none`. The four `/v1` routes have all nine documented codes (200, 400, 404, 405, 409, 414, 422, 500, 503) from the start with 0, because `rate()` does not count the first appearance of a series |
| `np_api_request_seconds` | Histogram | seconds | `route` | Duration until the answer is written | Percentiles are estimates within a bucket |
| `np_api_store_errors_total` | Counter | errors | `store`: clickhouse, postgresql; `kind`: busy, too_large, unavailable | Why a store gave no answer | A dataset conflict is not an error |
| `np_dependency_up` | Gauge | 0 or 1 | `dependency`: kafka, clickhouse, postgresql | It answered this scrape's check | ClickHouse's `/ping` can succeed while inserts fail |
| `np_kafka_log_end_offset` | Gauge | offset | `partition`: 0 to 2 | End of the log | **Absent** if Kafka does not answer |
| `np_kafka_committed_offset` | Gauge | offset | `partition` | Committed by the group | Absent if unknown or never committed |
| `np_kafka_lag_records` | Gauge | records | `partition` | Difference of the two, from one sample | Absent if unknown. For the whole topic, not for one dataset |
| `np_kafka_catch_up_state` | Gauge | 0 or 1 | `state`: caught_up, behind, gap, unknown | M3's overall status; exactly one is 1 | `gap`: Kafka deleted records that were never read |
| `np_kafka_stored_through_timestamp_seconds` | Gauge | Unix time | none | Every record that reached Kafka before this time is stored | Section 5.3 |
| `go_*`, `process_*` | | | | Standard collectors of the Go client | Memory on macOS: P5 |

`up` comes from Prometheus itself. Production rate: `sum(rate(np_kafka_log_end_offset[1m]))`. The offset only rises within one topic, and a new topic starts at 0, so `rate()` treats it as a counter that was reset. Prometheus adds a notice, because the metric is a gauge. A new topic that overtakes the old offset within one scrape is undercounted.

**Buckets.** `np_ingest_insert_seconds`: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60. `np_api_request_seconds`: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10.

**Names.** The tables show the exported names. The Rust library adds `_total` to counters itself, so the code registers them without it.

**Cardinality.** All label values come from fixed lists in the code. Never labels: event, dataset, run, request and device identifiers, error texts, URLs. Together the two programs give fewer than 400 series.

**Containers.** Kafka, ClickHouse and PostgreSQL get no exporter. The experiment script records their memory and CPU with `docker stats`. ClickHouse has a Prometheus endpoint of its own, but it means changing the accepted container and adds thousands of series. It can be added later.

### 5.3 Freshness

"Now minus the newest stored record" misleads twice: an idle source looks stale, and after a long pause the first new record looks hours late. M5 uses a point in time instead.

On every scrape, `np-api` takes M3's sample: the time, then the log ends, then the committed offsets. It then asks for the topic's ID.

1. If the topic ID is not the remembered one, or a log end went backwards, history and value are deleted and this sample is not used. If the ID cannot be read, the sample is not used either.
2. Only a sample with the status `caught_up` or `behind` counts, so all three partitions are known.
3. It remembers the pair (time, log ends). If the ends are the same as in the newest pair, that pair gets the newer time.
4. It looks for the newest remembered pair whose ends are all reached by the committed offsets. Commits follow storage, so everything that reached Kafka before that time is stored. That time is the value. It never goes back, except by step 1.
5. Pairs up to that one are dropped. At most 720 are kept, about one hour; then the oldest goes, which can only make the value too old, never too new.

| Situation | `time() - stored_through` |
|---|---|
| Idle source, all stored | Under about 10 s |
| Constant load, lag never 0 | About one batch plus one scrape |
| ClickHouse or the consumer is down | Grows by 1 s per second |
| Kafka is down | Grows. The old statement is still true, but nothing newer is known |
| State `gap` or `unknown` | Not moved forward |
| The topic is new (`make m2-reset`) | History and value are deleted; absent until the next success |
| `np-api` restarted | Absent until the commits reach the log ends of a scrape after the restart |

The value says nothing about event time, as in M3. It inherits risk I1 of M2.

### 5.4 Unknown, old, zero

| What is broken | What Prometheus has | What the dashboard must show |
|---|---|---|
| `np-ingest` is dead | `up` = 0; its series end at once | "Down". Lag still comes from `np-api` and grows |
| `np-api` is dead | `up` = 0; no lag, no freshness | "Unknown", never 0 |
| Kafka is down | `np_dependency_up` = 0; offsets and lag absent | Lag "unknown"; freshness age grows |
| One partition cannot be read | Two of three lag series | "Unknown". A sum over two would look better than the truth |
| The consumer hangs | `up` = 1; loop time stands still | "Stuck" |
| Prometheus is down | A gap | A gap, not a line |

## 6. Prometheus

`prom/prometheus:v3.13.7`, the current long-term release, supported until 2027-07-31.

```yaml
global: {scrape_interval: 5s, scrape_timeout: 4s, evaluation_interval: 5s}
rule_files: [/etc/prometheus/rules.yml]
scrape_configs:
  - job_name: np-ingest
    static_configs: [{targets: ["host.docker.internal:9464"]}]
  - job_name: np-api
    static_configs: [{targets: ["host.docker.internal:9465"]}]
  - job_name: prometheus
    static_configs: [{targets: ["127.0.0.1:9090"]}]
```

Storage: 7 days or 400 MB, whichever comes first, in a volume of its own. The admin and lifecycle interfaces stay off, which is the default.

**Recording rules**

```text
np:lag_records:sum       sum(np_kafka_lag_records) and on() (count(np_kafka_lag_records) == 3)
np:stored_age_seconds    time() - max(np_kafka_stored_through_timestamp_seconds)
np:fresh:bool            (np:stored_age_seconds <= bool 30) or vector(0)
np:api_availability:30m  1 - (sum(rate(np_api_requests_total{route=~"GET /v1/.*",code=~"5.."}[30m])) or vector(0))
                             / (sum(rate(np_api_requests_total{route=~"GET /v1/.*"}[30m])) > 0)
```

`max` removes the labels, so that good, bad and unknown seconds are one series. With labels, "unknown" would be a second series, and the average over the first would hide every downtime.

Without requests, the last rule gives no number. It does not give 100%.

**Alert rules:** `IngestDown`, `ApiDown`, `LagUnknown` (30 s), `DataStale` (older than 30 s, for 15 s), `SinkRetrying` (15 s), `ConsumerStuck` (loop older than 15 s), `DependencyDown` (15 s), `RetentionGap`. Each has a link to its section in the runbook.

`promtool test rules` checks them with invented series, among them every row of section 5.4, and 20 good followed by 10 unknown minutes, which must give 66.7%.

### SLOs for learning

| SLI | Target | Window |
|---|---|---|
| Share of time with `np:fresh:bool` = 1. Unknown counts as bad | 99% | 30 min |
| Share of `/v1` requests without 5xx | 99% | 30 min |
| Share of `/v1` requests under 0.5 s | 95% | 30 min |

The numbers are starting values. The baseline E0 runs **before** any fault, the owner's thresholds are then written down once, and they do not change to make an experiment look better. `busy` (503) counts as an error, because the client got no answer. A 60-second outage is expected to use up the freshness budget of 18 seconds; showing that is part of the exercise, not a failure of M5.

## 7. Grafana

`grafana/grafana:13.4.1`, the full image. The `slim` image leaves out the bundled plugins, and this setup must not download any.

- Data source and two dashboards come from files in Git, with fixed identifiers. There is **no volume**: a new container shows the same thing.
- Anonymous, read-only access. No login form, no basic authentication, no admin account, so there is no password to keep.
- Usage reports, update checks, the news feed, Gravatar, key retrieval and plugin installation are off.
- To try PromQL, use the Prometheus page on port 9090. Read-only Grafana users have no query editor.

| Dashboard | Panels |
|---|---|
| **Pipeline** | Status of both programs and of the three dependencies, catch-up state, active alerts. Freshness age with its 30 s line. Lag per partition and in total. Records per second: produced, received, stored. Rejects by reason. Queue fill and pauses. Insert duration p50, p95, p99. Retries and failed commits |
| **API and resources** | Requests per second by status. Error share. Duration p50, p95, p99. Store errors by kind. Dependencies. CPU and memory of both programs. The three SLOs and what is left of their budgets |

"No value" is shown as the word "unknown" in gray, and lines are not connected across gaps. Each dashboard has one text line: "Operational view. Not a proof of correctness."

## 8. XIA-163: investigation

### 8.1 What the evidence says now

**The direct cause is established.** `is_temporary` in `ingest/src/store.rs` accepts network errors, timeouts and six codes. The text `503 Service Unavailable` has no code, and 394 is not in the list. So both count as permanent, and `np-ingest` stops with exit code 4, as M2's specification says.

**Where the answers come from**, in the source of ClickHouse 26.8.82.12, `programs/server/Server.cpp` and `src/Server/HTTP/HTTPServerConnection.cpp`. On a stop signal the server closes its listening sockets, then cancels all running queries, then waits for connections:

| The insert is | The client gets | M2 today |
|---|---|---|
| running when queries are cancelled | 394, `QUERY_WAS_CANCELLED` | Permanent |
| just arriving on an open connection | `503` with an empty body | Permanent |
| not yet sent, or its connection is closed | A network error | Temporary |

One event therefore has three answers, depending on milliseconds. The status 503 was found at one place in these files; the whole server was not searched.

**Why only this test.** AC10 and AC18 stop ClickHouse while the consumer has nothing to insert. Only `test_ac11_sigterm_during_an_outage` stops it in the middle of inserts.

**What is not established:** why the full suite fails more often. Two observations:

- Records committed at the end (isolated and passing runs) or stored (failed runs): 19,000 to 19,500 in all six isolated runs, but 10,000 to 14,000 in all full runs, **also in those that passed** (11,500 and, at Gate 2, 13,500). So in the full suite, inserts are slower or the stop comes earlier.
- The full suite does not always fail. At least two full runs passed. With 3 failures in 5 or 6 full runs and 0 in 6 isolated ones, chance alone would put all failures into the full runs in about 6 to 9% of cases. That is a hint, not a proof.

The passing runs kept no consumer log, so nobody knows which error they saw.

### 8.2 Hypotheses

| # | Hypothesis | Prediction |
|---|---|---|
| H1 | It is only a race: the moment of the stop decides | All three answers occur in both settings |
| H2 | The state left by AC9 and AC10 (many small parts, merges, a cold server) makes inserts slower, so one is more often open at the stop | After AC10, longer inserts and more 394 than alone |
| H3 | Something else, for example a different error or the host | An answer that is not in the table above |

### 8.3 Experiment, at most 60 minutes of machine time

The accepted `np-ingest` is used unchanged, with a new script in `tests/m5/`. Nothing is changed before the result is written down.

1. **Alone:** 20 times, stop ClickHouse during inserts, each time after a full reset of topic and tables.
2. **As in the full suite:** 10 times the same, without a reset, after AC9 and both AC10 cases have left their state behind.
3. For each run, record the client's first error, the number of stored records, the duration of the last 20 inserts (from ClickHouse's `system.query_log`, because the consumer's log has no times), the number of parts, the exit code, and ClickHouse's log lines from the stop signal to the end.
4. After each run: start ClickHouse and the consumer, and compare the result with `np-eval`. This shows that the cancelled batch is stored in the end and nothing is missing.

The result is a table of answers per setting. It decides between H1 and H2, or says that the difference stays unexplained.

### 8.4 Decision rule

| Option | Judgement |
|---|---|
| **C1: treat code 394, and a 503 without a ClickHouse code, as temporary** | **Recommended if the conditions hold** |
| C2: let the test accept exit code 4 | Honest to today's specification, but each planned stop of ClickHouse under load can still end the consumer |
| C3: let ClickHouse finish running queries (`shutdown_wait_unfinished_queries`) | Helps only for 394 and only for a polite stop |
| C4: treat every unknown server error as temporary | **Rejected.** A missing table would be retried for ever |

C1 is allowed only if **all** conditions hold:

1. At least one 394 or empty 503 was reproduced in section 8.3 and stopped the unchanged consumer.
2. Every answer seen during a stop is 394, the empty 503, or already temporary.
3. Every run ends equal to `np-eval` after the restart.
4. A missing table and wrong credentials still stop the program.

**Why C1 is safe for offsets.** The batch is not acknowledged, so nothing is committed. The same batch is sent again, as after a timeout today. If the cancelled insert did store rows, they are repeats, which every query already handles. The price: if somebody cancels every insert for ever, the consumer retries for ever, visibly (`SinkRetrying`, `DataStale`).

C1 changes `store.rs` only: one number in the list, one exact comparison, and unit tests for both, for `503` with other text, and for codes that must stay permanent. The exact text belongs to the pinned client version 0.15.3, like I1 and I2.

If a condition fails, work on this point stops, and the owner decides with the evidence.

### 8.5 The two other errors of run 2

`du` failed because a temporary file of an insert disappeared while it was counting, and `docker system df` because a layer of another project's container disappeared. Both are measurements in `infra/np.py`, not in the product. The fix is to repeat a failed measurement, at most three times, and then to stop as today.

### 8.6 Proof afterwards

- 30 runs with the changed program, in the setting that failed most: no exit before the stop signal, at least one `insert_retry` line with 394 or 503, and each result equal to `np-eval`. If the 30 runs catch neither answer, the fix is not proven.
- `test_ac11_sigterm_during_an_outage` **unchanged**, and `make m2-test` passes three times in a row.

Three passes alone would prove little: with a failure rate of one half, they happen by luck in one of eight cases. The 30 direct runs carry the proof.

AC15 of M4 stays recorded as not met. M5 has a criterion of its own.

## 9. Reliability experiments

One script, `tests/m5/experiments.py`, built on `Pipeline` and `Consumer` from `tests/m2` and the helpers from `tests/m3`. Each experiment asks Prometheus over HTTP before, during and after the fault, and writes one JSON record: times of fault, first signal, recovery and proof, and the values seen.

**Load.** *Sustained:* a file of 1,000 records every 5 seconds, each with a new run ID, from ten prepared datasets in turn. *Burst:* 100,000 records at once.

| # | Fault | Expected signal | Expected behavior | Recovery | Proof |
|---|---|---|---|---|---|
| E0 | None: 5 min sustained | Baseline of all values | Keeps up | None | Equals `np-eval` |
| E1 | `kill -9` of the consumer under load, for 30 s | `IngestDown`; lag grows, from `np-api` | Others go on | Start it | No gap: every committed position is stored; equals `np-eval` |
| E2a | ClickHouse stopped for 60 s under load, with `--queue-records 5000` | `SinkRetrying`, `DataStale`, lag grows | Retries, pauses when full. Without C1 it may stop with exit code 4 | Start ClickHouse, and the consumer if it stopped | As E1 |
| E2b | ClickHouse **frozen** for 90 s (`docker compose pause`), same queue | `np_dependency_up` at once; `SinkRetrying` only after a timeout | As E2a | Unfreeze | As E1; compare the time to detection with E2a |
| E3 | Kafka stopped for 60 s | Lag **absent**, `LagUnknown`, freshness age grows | Producer and consumer reconnect | Start Kafka | As E1. A failed producer run is sent again |
| E4 | Slow sink: a small TCP proxy delays each answer by 1 s, with a burst and batches of 500 | Insert duration, queue full, `paused`, pauses counted | Received stays bounded, memory flat | Remove the delay | As E1; queue returns to 0 |
| E5 | The same file sent again | `stored_records_total` rises | API metrics unchanged | None | Canonical result is byte for byte the same |
| E6 | PostgreSQL, then ClickHouse, then Kafka stopped, with API requests | Error share and `np_dependency_up`; for Kafka no errors | As specified in M3 | Start them | Answers equal those from before |
| E7 | SIGTERM under load and during an outage | `up` = 0; the last counts are **not** visible | Exit 0 and exit 4, within 10 s | Start it | As E1 |
| E8 | Kafka deletes unread records | `gap` and `RetentionGap` | Consumer stops with a clear message | Runbook: reset, send again | As E1 after the reset |
| E9 | Nobody reads the consumer's log, so it blocks | `up` stays 1; `ConsumerStuck` | Nothing is stored or committed | Restart | As E1 |
| E10 | 20 min sustained with two bursts, `--batch-rows 500` | Freshness recovers after each burst | Memory and queue bounded | None | Equals `np-eval` |

E4 needs no change to a container: `np-ingest` already has `--clickhouse`. E2b, E3, E6, E8 and E9 use steps that exist in the M2 and M3 tests. A rebalance is covered by AC9 of M2 and is not repeated.

If the observed signal differs from the expected one, that is a **result**. It is recorded and explained. Only wrong data or a broken limit is a failure.

## 10. Acceptance criteria

| ID | Criterion | Check |
|---|---|---|
| AC1 | **XIA-163:** the table of section 8.3 exists; the cause is explained, or the unexplained part is named; the decision rule was followed | `make m5-xia163` |
| AC2 | **After the decision:** if C1 was applied, section 8.6 passes, with M2's tests unchanged | `make m5-xia163`, 3 × `make m2-test` |
| AC3 | **Metrics are right:** for a fixed input with known rejects and repeats, every counter equals the number known from the input, the tables and the offsets | `make m5-test-metrics` |
| AC4 | **Unknown, old, zero:** each row of section 5.4 is produced for real and gives the listed result. A sum over two partitions never appears. The state with one unknown partition is made with Kafka's own tool, which commits offsets for two partitions only | `make m5-test-metrics` |
| AC5 | **Freshness:** unit tests for each row of section 5.3. In E1 and E2, no record that arrived before the reported time is missing in ClickHouse | `make m5-test-unit`, experiments |
| AC6 | **Cardinality:** after all experiments, under 400 series from both programs, and each label value is in the fixed list | `make m5-test-metrics` |
| AC7 | **No leaks:** the metrics text contains no secret from `.env`, no dataset, run, event or device identifier, and no record content | `make m5-test-metrics` |
| AC8 | **Endpoints:** loopback only, off by default; a slow, a large and a wrong request do no harm; port 8080 answers as before, `/metrics` included; a scrape with a frozen store ends within 4 s | `make m5-test-metrics` |
| AC9 | **Prometheus:** all targets are up, and `promtool` accepts configuration, rules and rule tests | `make m5-test-rules` |
| AC10 | **Grafana:** a new container has both dashboards; every query in them is accepted by Prometheus and has data during E0. It also starts and shows both dashboards on a network without outside access | `make m5-test-dashboards` |
| AC11 | **Experiments:** E0 to E10 each have a record with fault, signal, behavior, recovery and proof. Every proof of correctness passes | `make m5-experiments` |
| AC12 | **Deliberate faults** are noticed by the tests: lag kept after Kafka is gone; freshness moved on `gap` or `unknown`, or set to the present time on `behind`; "unknown" turned into 0; a device ID as a label | By hand, recorded |
| AC13 | **Resources:** no limit of section 11 was exceeded; real values are reported, also the cost of the metrics (throughput of E4's burst without delay, with and without the flag) | Experiment records |
| AC14 | **Regression:** `verify-approved`, `test-rust`, `test-go`, `lint`, `m2-test`, `m3-test`, `m4-test-unit` pass. `engine/`, `simulator/`, the contract, the schemas, fixtures and M1 to M3 tests are unchanged. All existing volumes still exist | Commands, `git diff` |
| AC15 | **Runbook:** each alert has an entry, and the steps of E1 to E3 and E8 were followed exactly as written | Evidence |

M4's benchmarks are not repeated: M5 does not touch their code or containers.

## 11. Resources, safety and stopping

Measured on 2027-01-01: OrbStack with 8 CPUs and 11.7 GiB. `build/` has 25 MiB left below M1's limit of 2 GiB.

| | Memory | CPU | Disk |
|---|---|---|---|
| Prometheus | 256 MiB | 0.5 | 400 MB, checked at 1 GiB |
| Grafana | 512 MiB | 0.5 | None kept |
| Kafka, ClickHouse, PostgreSQL | Unchanged, 4.5 GiB together | Unchanged | 5 GiB together, as before |
| `np-ingest`, `np-api` | Targets 256 and 128 MiB, as before | | |

| Pin | Version | Notes |
|---|---|---|
| Prometheus | 3.13.7 | `sha256:51c6c8c4b786…`, arm64, 98 MB |
| Grafana | 13.4.1 | `sha256:5733544633c2…`, arm64, 475 MB, supported until 2028-03-08 |
| `client_golang` | 1.25.0 | Needs Go 1.26; the project has 1.27.5 |
| `prometheus-client` (Rust) | 0.26.0 | The first version with the plain Prometheus text format |
| `nix` (Rust) | 0.32.0, feature `resource` | Safe `getrusage`; `unsafe` stays forbidden |

**Safety.** All ports are on 127.0.0.1. Metrics need no token: they hold offsets, counts and durations. Experiments touch only the Compose projects `networkpulse` and `networkpulse-obs`. They reset the **contents** of the topic and tables, as `m2-test` does, and delete no volume. Images and packages are downloaded once, in phases 1 and 2.

**Stop and report:** wrong or missing data in any comparison; an offset committed past a record that is not stored; a limit reached or a container killed for memory; an unknown error in section 8.3; an assumption of section 16 that fails without a listed way out; more than 2 hours for XIA-163 or 3 hours for section 9, both with reruns.

## 12. Phases and Linear issues

One final gate, Gate 5. The Linear milestone "M5 — Reliability and observability" exists.

| Phase | Issue | Result |
|---|---|---|
| 1 | XIA-163 (exists) | Sections 8.3 to 8.6, **before** any instrumentation, so that the accepted program is what is measured |
| 2 | M5-A — Metrics in `np-ingest` and `np-api` | Section 5; AC3 to AC8 |
| 3 | M5-B — Prometheus, Grafana and rules | Sections 6 and 7; AC9, AC10 |
| 4 | M5-C — Experiments, SLOs and runbook | Section 9; AC11 to AC13, AC15 |
| 5 | M5-D — Evidence, regression and acceptance (Gate 5) | AC14, evidence, learning notes, prepared exercise, one independent review of the code |

Files: `ingest/src/metrics.rs`, `api/internal/metrics/`, `infra/observability/` (Compose file, Prometheus and Grafana files), `tests/m5/`, `docs/runbooks/m5-operations.md`, `docs/learning/m5-notes.md`, `docs/reviews/m5-impl/`, and `m5-*` targets in the `Makefile`.

## 13. Runbook

`docs/runbooks/m5-operations.md`, at most about three pages:

1. Start and stop everything, and check that it works.
2. "Is it healthy?" in four looks, in this order: programs, dependencies, freshness, lag.
3. One entry per alert: what it means, what it does **not** mean, the next query, the action, and how to prove the recovery.
4. Incidents: consumer dead, ClickHouse away, Kafka away, consumer stuck, retention gap, everything "unknown".
5. Exit codes and last log lines stay in the M2 runbook, which is linked.
6. Which values are lost at a restart.

## 14. Effort

| | Estimate | Basis |
|---|---|---|
| Agent, writing code, tests, configuration and documents | 20 to 35 minutes of generation | About 150,000 to 280,000 tokens with corrections; M4 was estimated at up to 200,000 |
| Agent, waiting for machines | 4 to 5 hours | XIA-163 up to 1 h before and about 0.5 h after the change; three `m2-test` runs 50 min (17 min each, measured); experiments about 75 min; M1 and M3 regression about 15 min; the rest for reruns |
| Owner, reading and deciding | Half a day | Proposal, evidence, Gate 5 |
| Owner, learning | 2 to 3 days | Notes, PromQL, repeating two or three experiments by hand |
| Owner, exercise | Half a day, **deferred** | Below |

The Master Plan assumed 4 to 5 learning days for M5. These are estimates, not commitments.

**Deferred exercise**, prepared in phase 5: the script injects one unknown fault out of E1 to E9. Find it with the dashboards and PromQL alone, name the cause, recover with the runbook, prove the data, and write a half-page incident report. Then add one metric to the Rust program and explain why an atomic is enough and a `Mutex` is not needed.

## 15. Decisions of the owner

The owner approved all ten as recommended on 2027-01-01. For D2 the owner added: preserve offset safety, idempotency, retry and shutdown semantics; stop if the defect cannot be reproduced or a broader change is needed.

| # | Decision | Recommendation |
|---|---|---|
| D1 | Approve this specification with amendments A1 to A4, and phases 1 to 5 up to Gate 5 | Yes, after the review findings are settled |
| D2 | Allow change C1 in M2's `store.rs` without another stop, **only** if all four conditions of section 8.4 hold | Yes. Otherwise I stop and report |
| D3 | Allow the instrumentation of `np-ingest` and `np-api` as listed in section 4, off by default | Yes |
| D4 | Lag and freshness come from `np-api`; a metrics port without a token, on loopback | Yes |
| D5 | Download the two images (about 575 MB) and add the three libraries | Yes |
| D6 | Anonymous read-only Grafana without any account | Yes |
| D7 | Experiments and regression reset the contents of topic, tables and registry. No volume is deleted | Yes |
| D8 | Delete `build/gocache` and `build/cargo-crash` (about 500 MiB, built again when needed) when M1's 2 GiB limit would be exceeded | Yes |
| D9 | Create a branch and the four Linear issues, and move XIA-163 to "In Progress" at the start | Yes |
| D10 | One final gate; a stop before it only under section 11 | Yes |

### 15.1 Clarification approved at Gate 5

On 2027-01-02 the owner approved this clarification. It describes what the program already does; no code changed for it. "Bounded retries" means:

| Property | Rule |
|---|---|
| Number of attempts for errors classified as temporary | **No limit** |
| Wait between two attempts | Bounded, at most 10 s |
| Queue and memory | Bounded; the consumer pauses when the queue is full |
| Shutdown | Bounded: attempts end 8 s after a stop signal, without a commit for what was not stored |
| Permanent errors | The program stops at once |

## 16. To be proven first

| # | Assumption | Evidence so far | If it is wrong |
|---|---|---|---|
| P1 | A container reaches a port that is open only on the Mac's 127.0.0.1, through `host.docker.internal` | OrbStack's documentation shows the name, but does not mention loopback | `network_mode: host` with Prometheus and Grafana listening on 127.0.0.1 |
| P2 | Grafana 13.4.1 starts without network access, and the Prometheus data source is in the image | Build file: the full image has the bundled plugins | 12.4.18, supported until 2027-05-24 |
| P3 | Prometheus 3.13 accepts the Rust library's text format | Its change log names format 0.0.4 | The OpenMetrics format of the same library |
| P4 | `getrusage` gives the memory peak in bytes on macOS | Apple's manual; the `nix` wrapper was not checked | Convert, or leave this metric out and use M2's `footprint` |
| P5 | `client_golang` reports memory on macOS with our build | Its source: only with cgo | Go's own memory metrics |
| P6 | Three checks in parallel end within 3 s when a store is frozen | M3's tests with frozen stores | Shorter deadlines |

P1 to P3 are checked at the start of phase 3, and P4 to P6 in phase 2.

## 17. Risks

| Risk | Answer |
|---|---|
| Instrumentation changes the program it measures | Off by default, atomics only, throughput compared (AC13), M2's tests unchanged |
| `np-api` is down and lag is unknown | Shown as unknown, with an alert. The health log of `np-ingest` still has its own numbers |
| The fix hides a real defect | Exact match on two answers, conditions in 8.4, retries stay visible |
| The race cannot be reproduced | Then it is written down as such. C1 is not applied |
| Thresholds from one laptop mean little elsewhere | Said next to every number |
| Clocks of the Mac and the virtual machine differ | Freshness uses only the clock of `np-api`, never the broker's time |
| The two images were not scanned for vulnerabilities | Loopback only, synthetic data, stopped after use. Same accepted limit as in M3 and M4 |

## 18. Sources

- ClickHouse 26.8.82.12: [`Server.cpp`](https://github.com/ClickHouse/ClickHouse/blob/v26.8.82.12-lts/programs/server/Server.cpp), [`HTTPServerConnection.cpp`](https://github.com/ClickHouse/ClickHouse/blob/v26.8.82.12-lts/src/Server/HTTP/HTTPServerConnection.cpp), [`ErrorCodes.cpp`](https://github.com/ClickHouse/ClickHouse/blob/v26.8.82.12-lts/src/Common/ErrorCodes.cpp)
- `clickhouse` 0.15.3 for Rust: `response.rs` and `insert_formatted.rs`, read locally
- Prometheus: [releases](https://github.com/prometheus/prometheus/releases), [support dates](https://endoflife.date/prometheus), [`client_golang`](https://github.com/prometheus/client_golang/releases/tag/v1.25.0), [`client_rust`](https://github.com/prometheus/client_rust/blob/v0.26.0/CHANGELOG.md)
- Grafana 13.4.1: [`Dockerfile`](https://github.com/grafana/grafana/blob/v13.4.1/Dockerfile), [`defaults.ini`](https://github.com/grafana/grafana/blob/v13.4.1/conf/defaults.ini), [support dates](https://endoflife.date/grafana)
- OrbStack: [container networking](https://docs.orbstack.dev/docker/network)
- This project: M2 sections 6.4 to 6.8, M3 section 8, `GATE_2_EVIDENCE.md` to `GATE_4_EVIDENCE.md`, `docs/reviews/m4-impl/m2-regression/`
