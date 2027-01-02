# M5 Learning Notes: seeing what a pipeline does

To operate it, see `docs/runbooks/m5-operations.md`. The specification is `docs/plans/M5_PROPOSAL.md`.

## The shape of the work

```text
np-ingest  :9464/metrics   what the consumer does      ingest/src/metrics.rs
np-api     :9465/metrics   requests, lag, freshness    api/internal/metrics/
Prometheus :9090           asks both every 5 s         infra/observability/prometheus.yml, rules.yml
Grafana    :3300           draws what Prometheus has   infra/observability/dashboards/
experiments                break something on purpose   tests/m5/experiments.py
```

Start with `api/internal/metrics/freshness.go`. It is the most interesting 100 lines of this milestone. Then `rules.yml`, whose comments explain each trap, and `metrics.rs`.

## 1. Three kinds of numbers

| Kind | Promise | Useful question |
|---|---|---|
| Counter | Only grows, until the program restarts | `rate(...)`: how fast? |
| Gauge | The value at the moment of asking | What is it now? |
| Histogram | Counters, one for each limit | Which share was faster than 0.5 s? |

A gauge can miss everything between two looks. In the baseline, files were sent every 5 seconds and Prometheus also looked every 5 seconds. So each look saw the same moment of the cycle, and the lag was "always 0". A counter would not have lost anything. That is why pauses are a counter (`np_ingest_pauses_total`) in addition to a gauge.

A percentile from a histogram is an estimate inside one bucket. When ClickHouse was frozen, the p95 of the insert time was "58.5 s". An attempt is ended after about 40 s, so none took that long. The attempts fell into the bucket from 30 to 60 s, and Prometheus assumes an even spread inside it. The share under a limit that **is** a bucket is exact. So the service level asks for the share under 0.5 s, not for a p95.

## 2. Zero, unknown and old

| State | What the program does | What Prometheus stores |
|---|---|---|
| The lag is 0 | Sends 0 | 0 |
| Nobody can know the lag | Leaves the line out | Nothing |
| The program is dead | Cannot send | `up` = 0, all other series end |

"Unknown" turns into "good" very easily. Each of these happened here, or was planted to see whether a test notices:

- **A sum over what is left.** `sum(lag)` over two of three partitions is a smaller number, and it looks better. Hence `count(...) == 3`.
- **A comparison with nothing.** `age > 30` with no age gives no result, so no alert. Hence `or vector(0)`, and the alert on `fresh == 0`.
- **Labels.** `(x with labels) or vector(0)` are two series. An average over the first one skips each outage.
- **No traffic.** `1 - errors / requests` with 0 requests must give nothing, not 100%.
- **Prometheus itself.** It repeats the last value for up to 5 minutes in a graph. We set 15 seconds.
- **A library cache.** The Kafka client answered "which topics exist?" from memory for 5 seconds, so `np-api` reported Kafka as up after it was gone. A health check must really ask.
- **The dashboard.** Grafana joined the two sides of a gap with a line. Only a screenshot showed that. All queries were right.

## 3. Who can measure the lag?

The consumer knows its position, and it could subtract. But if it dies, its own lag disappears, at the moment when it starts to grow. So `np-api` measures from outside, with the same code that answers `catch_up` in M3.

Experiment E1 shows it: for 30 seconds `np-ingest` was dead and sent nothing, while the lag in `np-api` rose to 6,000.

## 4. Freshness without trusting a clock in the data

"Lag 6,000" does not say how bad that is. Better: *everything that reached Kafka before time T is stored.*

`np-api` notes at each scrape where the logs end:

```text
10:00:00  ends are 500, 500, 500
10:00:05  ends are 600, 600, 600
10:00:10  commits are 550, 510, 500   -> all of 10:00:00 is stored, 10:00:05 is not
```

T = 10:00:00. No timestamp of a record is used, so a wrong clock in a device does not matter. And because the consumer commits only what is stored, this is a proof and not an estimate.

Three rules keep it honest: an unknown commit moves nothing, a new topic forgets everything, and a restart of `np-api` starts with "unknown".

## 5. XIA-163: a test that fails only in company

One M2 test failed in the full suite and never alone. It was tempting to call it flaky. The way to the cause:

1. **Count before explaining.** 20 runs alone: nothing. 10 runs after the two heavy tests: nothing. My own hypothesis, slower inserts, was wrong: 2 ms everywhere.
2. **Look at the odd one.** In one of those 10 runs only 10,500 records had been stored, not 18,000.
3. **Ask what is different just before it.** An earlier test had killed a consumer. Kafka keeps a dead member for 10 seconds, so the next consumer starts late and is busy at the moment of the stop. Otherwise it is paused.
4. **Turn that into an experiment.** After a killed consumer, 8 of 20 runs failed.

So the test was right and the program was wrong: a planned stop of ClickHouse could end the consumer.

The fix is one number and one exact text, and the interesting part is what it does **not** contain. "Retry everything that is a 5xx" would also have been green, and then a missing table would be retried for ever. `test_permanent.py` guards that border.

Why is repeating safe at all? An insert that got "cancelled" may have been stored in part. The retry sends the same rows again, and the views remove repeats by identity. The commit comes only after an OK. Without these two, this fix would lose or double data.

## 6. Service levels and budgets

99% of 30 minutes leaves a budget of 18 seconds. One ClickHouse stop of 60 seconds makes the data old for about 40 seconds, and that is twice the budget. This is the use of a budget: not "red or green", but "how much of this can we afford?".

Two limits belong to it:

- A window remembers. The first baseline showed 87.6% availability, because of a rehearsal a few minutes earlier.
- While Prometheus is off, nobody counts. That time is not in the 99% at all.

## 7. Rust in this milestone

- **`&'static str` as a label.** Label values must come from a fixed list, or the number of series explodes. In Go a test checks that. In Rust the compiler helps too: text from a record does not live for `'static`, so it does not fit the type.
- **`clone()` can mean "share".** A metric holds an `Arc`. The registry and the program each have a clone, and both point to one number.
- **Atomics instead of a lock.** The writer adds, the metrics thread reads. `Relaxed` is enough, because no decision depends on the order of two metrics.
- **`Option` for "off".** `listen` returns `Ok(None)` for `off`, `Ok(Some(listener))`, or an error. The caller cannot forget the first case.
- **A plain thread outside the async runtime.** When the writer hangs, `/metrics` still answers. This made `ConsumerStuck` possible.

## 8. Small things that were surprising

- A counter must exist with 0 before the first event. Prometheus sees no increase in the first value of a series, so the first error would be invisible.
- `up` = 1 says only that the program answers. In experiment E9 it answers, and its loop stands still.
- The last numbers of a program are never seen, if it ends between two scrapes.
- The fastest alert is not the best one. `DependencyDown` needs 15 seconds and names the cause. `DataStale` needs 45 and names the damage.

## 9. Exercises, for later

Prepared, and deferred until the whole project is built. Use `make m5-up`, `make m5-ingest` and `make m5-api`.

**The main one: a mystery.** About half a day.

1. Start everything as in the runbook, then `python3.14 tests/m5/mystery.py`. Within two minutes it breaks one of eight things and does not say which.
2. Find the cause with the dashboards and PromQL only. No `docker ps`, no logs.
3. Repair it with the runbook.
4. Prove the data: run `reconcile.py` for a file sent before the fault, one sent during it and one sent after it. Their reports are in `build/mystery/`. Was every file accepted by Kafka?
5. Write half a page: what happened, when it was visible, what was *not* known, what you did, how you know that no data is missing. Then `--reveal`.
6. Add one metric to the Rust program (number 5 below is a suggestion), and explain why an atomic is enough and a `Mutex` is not needed.

**Smaller ones, in any order:**

1. **Predict, then break.** Before you stop ClickHouse for 60 seconds under load, write down which alerts fire, in which order, and after how many seconds. Then do it. Compare with `E2a.json`.
2. **Plant a lie.** Remove `and on() (count(...) == 3)` from `rules.yml` and run `make m5-test-rules`. Which test notices? Now invent a mistake of this kind that no test notices, and write the test.
3. **Freshness on paper.** Three partitions, five scrapes, your own numbers, one scrape with an unknown commit. Work out T by hand, then write it as a case in `freshness_test.go`.
4. **Spend a budget.** In PromQL: how many seconds of the 30-minute budget are left? What should your query say while `np-api` is down?
5. **Rust.** Add the gauge `np_ingest_batch_rows` with the size of the last batch. Where must it be set, who owns the number, and why does no function need `&mut self`? Is a gauge the right kind at all?
6. **Rust.** Write `fn cause(error: &Error) -> Cause` with an `enum` in place of the three texts in `retry`. What does the compiler now check for you that it did not before?
7. **Explain without notes.** Why may the consumer repeat an insert that was cancelled half way? Name the two properties that make it safe, and what would happen without each.
