# M5 Gate 5 Evidence

**Date:** 2027-01-02 | **Tested commit:** `cd5e248`, and the review fixes after it (section 8) | **Specification:** `docs/plans/M5_PROPOSAL.md`, revision 0.2
**Decision:** ACCEPTED by the owner on 2027-01-02, on the condition that `make m2-test` passes as one command. It did, on `5f36d3c` (section 4). The limits in section 7 are accepted. M6 and M7 are not started.

One laptop, synthetic data. Nothing here shows high availability or durability in production.

Repeat with `make m5-test-unit`, `m5-test-rules`, `m5-test-metrics`, `m5-test-dashboards`, `m5-experiments` (about 50 minutes) and `m5-xia163`. All but the first two reset the local topic, tables and devices.

## 1. Acceptance criteria

| ID | Result | Evidence |
|---|---|---|
| AC1 | Pass | [xia163/README.md](xia163/README.md): 53 runs before the change, cause explained, all four conditions checked. The setting that reproduced the defect was **added** to the specified ones (section 5) |
| AC2 | Pass | 30 runs with the changed program: 12 cancelled inserts were retried, no run ended by itself, all equal `np-eval`. M2's tests are unchanged and passed three times in a row, `test_ac11_sigterm_during_an_outage` included. Those three suites ran in three parts; a fourth ran as one command and passed (section 4) |
| AC3 | Pass | A file of 211 lines with eight reject reasons, sent twice, and one message without headers, the ninth: each counter equals the number known from the input, the tables and the offsets. Requests: `TestTheMeterSeesEachRequest` covers all seven routes, 200, 404, 409, 422, 500 and 503, and each store error; the live test covers 200, 400, 401 and 404. 405 and 414 are not checked at the counter |
| AC4 | Pass | Dead programs, Kafka stopped and frozen, two known partitions out of three, a hanging consumer, no traffic (rule test), a gap in Prometheus |
| AC5 | Pass | `TestFreshness` has a case for each rule. In E1, E2a and E2b all 6,000 records from before the reported time were in ClickHouse |
| AC6 | Pass | 258 series (limit 400); every label value is in the fixed list |
| AC7 | Pass | 58 scrapes contain no secret from `.env`, and no dataset, run, event or device |
| AC8 | Pass | Off by default, loopback only. Silent, slow, large and wrong requests do no harm. With a frozen store a scrape takes 2.0 to 3.0 s (limit 4) |
| AC9 | Pass | Three targets up. `promtool` accepts configuration, rules and rule tests |
| AC10 | Pass | 49 queries accepted, 48 have data in E0. The other one lists firing alerts, and there were none. Both dashboards also appear without a network |
| AC11 | Pass | Section 2 |
| AC12 | Pass | Section 3 |
| AC13 | Pass | Section 6 |
| AC14 | Pass | Section 4. `make m2-test` passed as one command on the reviewed and corrected code |
| AC15 | Pass | All eight alerts have an entry. [runbook-walk.txt](runbook-walk.txt) shows the steps for E1, E2a, E2b, E3 and E8, typed as written. The first walk found a defect (section 5, 6) |

## 2. Experiments

Times are in seconds after the fault, or after the repair. Prometheus looks every 5 seconds. Every experiment ended equal to `np-eval`, and every committed record was in ClickHouse. Records: [experiments/](experiments/).

| | Fault | First signal | Alerts | Behavior | Fresh again | Records proven |
|---|---|---|---|---|---|---|
| E0 | None, 5 min, of which 4 are measured | | None | Age 2.7 s; 61 runs | | 61,000 |
| E1 | `kill -9`, 30 s | `up` = 0: 2.3 | IngestDown 14.1 | Lag rose to 6,000, measured by `np-api` | 4.9 | 14,000 |
| E2a | ClickHouse stopped, 56 s | 3.7 | DependencyDown and SinkRetrying 19.2, DataStale 49.2 | 12 retries in all, queue 5,000 of 5,000, paused; the consumer stayed alive | 13.5 | 21,000 |
| E2b | ClickHouse frozen, 89 s | 4.2 | DependencyDown 24.0, SinkRetrying and DataStale 49.0 | Only 2 attempts, because each has to time out | 6.2 | 26,000 |
| E3 | Kafka stopped, 67 s | Lag **absent** 10.0 | DependencyDown 24.2, LagUnknown 44.3, DataStale 49.4 | Both programs reconnected. Two files were refused and sent again | 13.1 | 13,000 |
| E4 | Inserts 1 s late for 100 s, 100,000 records at once | Queue over 80% and paused: 1.3 | DataStale 50.1 | Queue bounded, pauses counted, memory flat at 62 MiB | 15.4 | 100,000 |
| E5 | Same file three times | `stored` is 3 × | None | API answers are the same text, 47,786 bytes | | 3,000 |
| E6 | PostgreSQL, ClickHouse, Kafka in turn | 1.0 / 3.2 / 4.5 | DependencyDown | 60 of 120, 62 of 120 and **0 of 66** requests failed, as M3 defines; each store error is counted | 6.0 | 1,000 |
| E7 | SIGTERM under load, and in an outage | `up` = 0: 4.4 / 10.8 | | Exit 0 after 0.3 s, exit 4 after 8.2 s | 8.6 | 14,000 |
| E8 | Kafka deletes unread records | | RetentionGap 2.2 | Consumer stops and says what to do | 4.7 | 1,000, sent again |
| E9 | Nobody reads the log | `up` **stays 1** | ConsumerStuck 48.4, of which the log pipe needed the first part to fill | No commit while stuck; the tile says STUCK | 12.1 | 16,000 |
| E10 | 20 min load, two bursts of 100,000 | Lag over 10,000: 6.0 | None | Highest sampled lag 59,500, age 12.7 s; memory the same after both bursts | 10.0 | 440,000 |

**One prediction did not come true.** E7 expected that the last counts before a stop are not visible. Here the last scrape already had them all, because nothing was stored after it. The limit itself remains: what happens after the last scrape is never seen.

E4, E6, E8 and E9 were repeated after the review (section 8). Their first records are in Git, commit `7f3c51a`.

Service levels and how they were fixed before the faults: [SLO.md](SLO.md).

## 3. Deliberate faults

Each was put in by hand, seen to fail, and removed.

| Fault | Caught by |
|---|---|
| The last known lag is kept when Kafka is gone | `TestUnknownIsAbsent`, `test_ac04_kafka_is_down` |
| Freshness moves on `gap` or `unknown` | `TestFreshness` |
| Freshness is set to the present time on `behind` | `TestFreshness`, 5 cases, and `TestFreshnessForgetsTheOldest` |
| Unknown offsets and lag become 0; unknown freshness becomes 0 | `TestUnknownIsAbsent` |
| The path with the device ID is the route label | `test_ac03_requests`, `test_zz_ac06_ac07…` |
| A store error is not counted (ClickHouse, PostgreSQL) | `TestTheMeterSeesEachRequest` |
| Kafka's existence is answered from the library's cache | `test_ac04_kafka_is_down` |
| Rules: labels left in the fresh rule; lag over two partitions; unknown counts as fresh; 100% without traffic | `make m5-test-rules`, all four |

## 4. Regression

On `cd5e248`, on a clean working copy. During the M2 suites Prometheus and Grafana were stopped.

| Command | Result |
|---|---|
| `verify-approved`, `lint`, `test-go`, `test-rust` | Pass |
| `m4-test-unit` | Pass |
| `m5-test-unit` (contains M2's and M3's lint and unit tests), `m5-test-rules`, `m5-test-metrics`, `m5-test-dashboards` | Pass |
| `m3-test` | Pass: 27 live tests |
| M2, all targets of `m2-test`, three times in a row | Pass: 34 live tests each time, 13 of them fault tests. 16 minutes each |
| `make m2-test` as **one** command, old `build/cargo` present | **Stopped** before the fault tests, at M1's limit of 2 GiB for `build/` |
| `make m2-test` as **one** command on `5f36d3c`, after `build/cargo` was deleted | **Pass**, exit 0: 25 unit tests and 34 live tests, 13 of them fault tests, in 16 min 52 s |

**The deviation, now closed.** `build/cargo` alone held 1.75 GB from all milestones. The two approved cache folders are built again during the suite, and together they pass the limit. Six attempts ended this way; no test failed in them, but the fault tests did not run. The three complete suites ran the same targets in the same order, and the two approved folders were deleted before the fault tests and before the load test. On 2027-01-02 the owner allowed deleting `build/cargo` once. Only that folder was deleted, and the limit was not changed. Then the single command ran from start to end: [regression/m2-test-one-command.txt](regression/m2-test-one-command.txt), with the path of the repository shortened to `<repo>`. Sampled every 20 s, `build/` held at most 1,445 MiB. The `np-ingest` built from nothing is again the same file, byte for byte. The folder grows with each milestone's builds, so the limit can be reached again one day. Test names and times: [regression/summary.txt](regression/summary.txt).

Unchanged against `main`: `engine/`, `simulator/`, `contracts/`, all schemas, `tests/fixtures`, `tests/approved` and the tests of M1 to M4 (`git diff` is empty). All seven `networkpulse` volumes exist, the new one of Prometheus included.

AC15 of M4 stays recorded as **not met** for M4. The cause is now known and removed.

## 5. Differences from the specification

| # | What | Why |
|---|---|---|
| 1 | XIA-163 has a fourth setting, "after a killed consumer" | The approved settings did not reproduce the defect. It repeats only what M2's own tests do before each case |
| 2 | Prometheus runs with `--query.lookback-delta=15s` | Otherwise a dead series is drawn as a flat line for 5 minutes |
| 3 | One more recording rule, `np:api_fast:30m` | The 95% service level needs it |
| 4 | `np-api` asks the broker directly for the topic ID | The library answers from memory for 5 seconds, so a stopped Kafka looked healthy |
| 5 | `IngestDown` and `ApiDown` wait for 10 seconds | One missed scrape is not an outage |
| 6 | M2's build step in the `Makefile` now replaces `build/np-ingest` instead of writing over it | Found in the runbook walk: `make m5-up` with a running consumer made macOS kill every later start of `np-ingest` (exit 137). Shown before and after |

Libraries, as approved: `client_golang` 1.25.0, `prometheus-client` 0.26.0, `nix` 0.32.0. Go raised two indirect packages with them (`x/sync` 0.23.0, `x/text` 0.42.0).

## 6. Resources

The values of Grafana and ClickHouse come from the first run of E0, whose file was overwritten by the repetition.

| | Highest sampled value | Limit |
|---|---|---|
| `np-ingest` | 78 MiB (80 MiB resident) | 256 MiB |
| `np-api` | 17 MiB | 128 MiB |
| Prometheus | 49 MiB; 10 MB on disk | 256 MiB; 400 MB |
| Grafana | 268 MiB | 512 MiB |
| Kafka, ClickHouse, PostgreSQL | 582, 650 and 41 MiB | 4.5 GiB together |

**Cost of the metrics.** 100,000 records in batches of 500, five times each in turn: 10.9 to 11.2 s without and 10.4 to 11.1 s with metrics. Medians 11.05 and 10.98 s: no measurable cost of the port and the scrapes. The counters inside the program also run with the flag off, so their own cost is **not** in this comparison.

Time: XIA-163 took under one hour from the first to the last run (limit 2), the experiments with the repeated E0 about one hour (limit 3). `build/` passed M1's 2 GiB limit once more, and the two approved cache folders were deleted again.

## 7. Limits that remain

- **The empty `503` was never retried for real after the change.** There are two reproductions from before it and a unit test with the recorded text.
- **The number of retries has no limit.** The wait is capped at 10 s, memory is bounded by the queue, and a stop signal ends the attempts after 8 s. That is M2's accepted rule, and M5 did not change it. The owner approved it on 2027-01-02 as a clarification of the specification (`M5_PROPOSAL.md`, section 15.1).
- **The API's service levels do not see a dead `np-api`.** It counts nothing while it is down, so the rules keep the good number from before for up to 30 minutes. The dashboard shows "unknown" in that time, and `ApiDown` fires.
- `np_ingest_queue_capacity_records` is 0 for about the first 0.1 s after a start. That no failed commit is counted would be noticed in the unit test of the counter only, not in the consumer loop.
- The baseline is always sampled at the same moment of its 5-second cycle. "Lag 0" there says little.
- Nobody is notified by an alert. While Prometheus is off, nobody counts that time.
- An outage of ClickHouse without traffic shows only in DependencyDown, not in SinkRetrying.
- The start of a consumer after `kill -9` can take up to 10 s. That is Kafka's session timeout, unchanged.
- The two images were not scanned for vulnerabilities. They listen on loopback only.
- I1 and I2 of M2 and the open part of AC18 of M3 are unchanged.

## 8. Independent review

One review of `7f3c51a`, by Gemini Neon High through Antigravity: **approve with changes**, 0 blocking, 4 important, 3 optional. All were confirmed and settled: [M5_IMPL_REVIEW_CONSOLIDATED.md](M5_IMPL_REVIEW_CONSOLIDATED.md). No second review was made.

After the fixes `m2-lint`, `m2-test-unit`, `m3-lint`, `m3-test-unit`, `m5-test-rules` and `m5-test-dashboards` (9 tests) passed, and E4, E6, E8 and E9 were repeated. The live M3 and `m5-test-metrics` suites were **not** repeated, and M2's was repeated at acceptance (section 4): the fixes touch tests, dashboards and documents only, and the rebuilt `np-ingest` is the same file, byte for byte.
