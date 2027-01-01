# M3 Gate 3 Evidence

**Date:** 2027-01-01 | **Tested commit:** `a453e9a` | **Specification:** `docs/plans/M3_PROPOSAL.md`, revision 0.2
**Decision:** the owner approved Gate 3 and accepted M3 on 2027-01-01; see section 10. M4 is not started.
**Result:** 21 of 22 criteria pass. AC18 was only partially verified: one state of PostgreSQL was not fully tested (section 1), and the owner accepted that as a limitation.

After the tested commit, only documents changed, and the description text at the top of the contract (A2). Repeat with `make m3-test` (about 4 minutes), `make m3-test-setup` and `make m2-test`. All three reset local data.

## 1. Acceptance criteria

| ID | Result | Evidence |
|---|---|---|
| AC1 | Pass | 60 complete fixtures equal M1 in every field except `coverage`; 7 without observations give 404. The 15 incomplete ones were run too |
| AC2 | Pass | All 11 conflicted fixtures give 409 on both endpoints, also with a filter or range that leaves the conflict out. A handmade dataset with 120 conflicts lists the first 100 |
| AC3 | Pass | 100,000 records equal `np-eval`, in two requests for 1,440 windows |
| AC4 | Pass | Handmade events at `start - 1 µs`, `start`, `end - 1 µs` and `end`; six filter combinations; window widths of 1 µs, 7 µs and 1 s |
| AC5 | Pass | A device moved to another region: metrics are the same, nodes show the old region as observed and the new one as registry |
| AC6 | Pass | After a finished run: `caught_up`, event times a year old, completeness `unknown` |
| AC7 | Pass | 30 records to one partition with the consumer stopped: only that one is `behind`, with lag 30. After a restart `caught_up`, and all 30 are in the metrics |
| AC8 | Pass | 21 unit cases. Real Kafka: `gap`, `no_offset`, and `unavailable` with 200 for a stopped and a frozen broker |
| AC9 | Pass | `TestOrderOfReads`, `TestOrderOfStores` |
| AC10 | Pass | PostgreSQL: 11 refused statements with read-only mode switched off, and the real database separately. ClickHouse: 8 refused statements, 10 attempts to change a limit |
| AC11 | Pass | Rows, memory, time and a third query refused by ClickHouse. Through the API: 422 with 2,000,001 real rows, 503 at the deadline with a store that ignores cancellation, at most 2 queries with 60 requests at once |
| AC12 | Pass | ClickHouse and PostgreSQL, each stopped and frozen. Slowest answer 6.0 s and 3.0 s. Recovery without a restart |
| AC13, AC14 | Pass | `make m3-test-registry` against real PostgreSQL |
| AC15 | Pass | Every path and status of the contract occurs in a Go test. About 1,100 recorded answers of the real program also fit |
| AC16 | Pass | Nodes with limits 1 to 9 and devices with limits 1 to 200, each once and in the same order; 11 label pairs; a node that is not registered |
| AC17 | Pass | 401 on all paths but `/healthz`, also on unknown ones. Logs and answers of all runs contain no secret from `.env` and no SQL |
| AC18 | **Partially verified; accepted by the owner as a limitation** | M1 and M2 pass (section 3). The four M2 commands work with PostgreSQL stopped, running and without a container, and with a one-line `.env`. **Not verified:** "never started" in the strict sense, without a volume. `m2-up` and `m2-usage` worked in that state before PostgreSQL's first start, but `m2-reset` and `m2-down` were not tried. Testing it again needs PostgreSQL's volume deleted, and the safety check of the coding tool refused that command. Those two commands never touch the volume |
| AC19 | Pass | 24 wrong answers from a fake server. Real server: 5 of 5 queries were cancelled when the client left |
| AC20 | Pass | Four addresses and six missing or empty secrets refused. SIGTERM with a running request: 200, then exit code 0. Ports are read from the effective Compose configuration. Unfinished headers are cut off after 5 s |
| AC21 | Pass | All 93 fixtures stored once, twice with merges stopped, and merged: the same answers |
| AC22 | Pass | Section 4 |

**Deliberate faults.** Each was put in by hand, seen to fail, and removed:

| Fault | Caught by |
|---|---|
| Filter before the conflict check | Conflicted fixtures |
| Window computed before the time filter | 3 tests with handmade boundaries |
| Commits read before the log ends | `TestOrderOfReads` |
| Registry region as the filter | AC5 |
| HTTP 200 without the other checks | `TestOnlyACompleteAnswerCounts` |

## 2. Contract and examples

`contracts/openapi-v1.yaml` describes 6 paths. Shortened answers of the real program:

`GET /v1/datasets/m3-small/metrics?start=...&end=...&window_us=60000000`

```json
{"dataset_id": "m3-small", "observed_filters": {"region": null, "network_domain": null, "node_id": null},
 "dataset_observations": "1000", "outside_range": "0",
 "windows": [{"window_start": "2026-01-01T00:00:00.000000Z", "window_end": "2026-01-01T00:01:00.000000Z",
   "coverage": "unknown", "observation_count": "30", "bytes_sum": "17024277", "packets_sent_sum": "16746",
   "packets_lost_sum": "8670", "packet_loss": {"numerator": "8670", "denominator": "16746"},
   "sample_count": "24", "latency_sum_us": "13866546", "latency_mean_us": {"numerator": "13866546", "denominator": "24"},
   "latency_p95_us": "952703", "latency_p99_us": "975392"}],
 "data_status": {
   "catch_up": {"status": "caught_up", "sampled_from": "2027-01-01T12:42:54.255852Z",
     "sampled_to": "2027-01-01T12:42:54.257770Z", "consumer_group": "Empty",
     "partitions": [{"partition": 0, "state": "caught_up", "log_start": "0", "committed": "600", "log_end": "600", "lag": "0"}]},
   "event_freshness": {"newest_observed_at": "2026-01-01T00:33:20.000000Z", "newest_broker_time": "2027-01-01T12:42:52.474Z"},
   "completeness": {"status": "unknown", "rejected_records": "0"}}}
```

`GET /v1/datasets/m3-small/nodes`, one node, after its device moved:

```json
{"node_id": "node-0001",
 "observed": {"observation_count": "200", "first_interval_start": "2026-01-01T00:00:00.000000Z",
   "last_interval_start": "2026-01-01T00:33:10.000000Z", "labels_truncated": false,
   "labels": [{"region": "region-1", "network_domain": "core",
     "first_interval_start": "2026-01-01T00:00:00.000000Z", "last_interval_start": "2026-01-01T00:33:10.000000Z"}]},
 "registry": {"display_name": "Device node-0001", "region": "region-9", "network_domain": "edge",
   "status": "active", "updated_at": "..."}}
```

A conflict, 409:

```json
{"type": "about:blank", "title": "Conflict", "status": 409, "code": "dataset_conflicted", "request_id": "da54cf805f9a74f8",
 "conflicting_events": "1", "event_ids": ["360784da322e8f2e0ca38cc18a9f4ef6cfd27fdc41503a8ca4d1e8d54f6fe502"], "data_status": {}}
```

## 3. Regression

All on `a453e9a`:

| Command | Result |
|---|---|
| `make m3-test` | Pass, 3 min 19 s: 31 Go test functions (8 of them against real PostgreSQL), 27 Python tests, contract check |
| `make m3-test-setup` | Pass, 67 s: 5 tests |
| `make verify-approved` | Pass: 885 files |
| `make test-rust`, `test-go`, `lint` | Pass: 58 Rust tests, all Go packages |
| `make m2-test` | Pass, 15 min 31 s: unit tests, 5 storage, 4 producer, 11 end-to-end, 13 fault tests and 1 load test |

`engine/`, `ingest/`, `simulator/`, `tests/fixtures`, `tests/approved`, `tests/m2` and the M1 specifications are unchanged since `b9da359`. In M2's files, only the changes of section 4.3 of the specification were made.

**One regression was found and fixed.** M1's commands refuse to run when `build/` is over 2 GiB. M3's Go cache pushed it over that limit, so `verify-approved` and the M1 tests would not start. M3 now uses Go's usual cache.

## 4. Measurements

100,000 records stored three times (300,000 rows), with four clients asking while the consumer inserted:

| Process | Peak | Limit |
|---|---|---|
| `np-api` | 15 MiB | 128 MiB (target) |
| `np-ingest` | 85 MiB | 256 MiB |
| PostgreSQL | 26 MiB | 512 MiB |
| Kafka | 540 MiB | 1 GiB |
| ClickHouse | 607 MiB | 3 GiB |
| Three volumes together | 816 MiB | 5 GiB |

| Query | Most rows read | Most memory | Slowest |
|---|---|---|---|
| Metrics | 901,000 | 90 MiB | 132 ms |
| Nodes | 600,000 | 84 MiB | 107 ms |
| Limit | 2,000,000 | 512 MiB | 5 s |

Under load, 74 requests were answered and 168 got `busy`. None failed in another way.

- **R3:** each metrics query reads the stored rows three times, because ClickHouse runs the shared first step once for each place that uses it. The limit of 2,000,000 is therefore reached at about 660,000 stored rows, redelivered copies included. Above that the answer is 422.
- **R4:** ClickHouse ended abandoned queries after 4 to 350 ms.

## 5. PostgreSQL schema and migrations

| Number | File | SHA-256 |
|---|---|---|
| 1 | `0001_devices.sql` | `80d691b435f40494064956291daf5ee93b1a56d6d7192c37a22cd7acbe011178` |

One table, `devices`, as in section 5 of the specification, and `schema_migrations` for the records. Roles and database come from `infra/postgres/init.sh`.

## 6. Dependencies

- Every pin is the approved one: pgx 5.14.1, franz-go 1.22.5, kadm 1.20.1, kin-openapi 0.154.0 (tests only), Go 1.27.5.
- `postgres:18.7` is `sha256:6ffe8a1f493d046f17c6ba72238347d9b9c63bf90d1dd385ecee394942eaf8bc`.
- **R6, Go modules:** the OSV database was asked about 29 modules and Go 1.27.5. It lists two advisories, GO-2026-6179 and GO-2026-6180, both for `golang.org/x/mod` 0.38.0. No package of ours imports that module; it is only mentioned by a dependency.
- **R6, image:** the PostgreSQL image was not scanned. No scanner is part of this project.

## 7. Review

[M3_IMPL_REVIEW_CONSOLIDATED.md](M3_IMPL_REVIEW_CONSOLIDATED.md): no blocking finding; all seven others are fixed.

## 8. Additions to the specification, accepted by the owner

| # | What | Why |
|---|---|---|
| A1 | 500 `internal_error` | A bug must also give a documented answer without details. The specification lists no such code |
| A2 | 431 in plain text above about 20 KiB of headers and URL | Go's HTTP server refuses such a request before our code runs. Between 8 and 20 KiB the answer is 414, as specified |

## 9. Remaining risks and limits

1. **Dataset size:** see R3. Larger datasets need a new decision, for example a higher limit.
2. **`build/` is nearly full:** M1's guard allows 2 GiB, and Rust output from M1 and M2 takes most of it. If M1's commands refuse to start, delete `build/gocache` or `build/cargo`; both are built again.
3. **M2's I1 and I2 stay.** I1 could make `caught_up` too optimistic.
4. **`caught_up` is a statement about a moment.** The offsets are not one snapshot, and the lag belongs to the whole topic (section 8.1 of the specification).
5. **Kafka has no access control.** Only the code keeps the API from writing.
6. **One static token, no TLS.** Enough for loopback only.
7. **AC18 is only partially verified:** `m2-reset` and `m2-down` were not tried before PostgreSQL's first start.
8. **The PostgreSQL image was not scanned** for known vulnerabilities.

## 10. Acceptance

The owner approved Gate 3 and accepted M3 on 2027-01-01, within the scope of a personal learning project. The decision includes:

- AC18 as a documented limitation, **not** as a passed criterion. No database volume is to be deleted only to complete it.
- Additions A1 and A2.
- The limits in section 9, among them the size limit for queries, the image that was not scanned, and the nearly full `build/` folder.

| Code | Independent review | Tests |
|---|---|---|
| The implementation (`3f87f95`) | Yes, by Antigravity: approve with changes | By the author |
| The fixes for F1 to F7 and four test gaps (`a453e9a`) | **No.** The owner decided that no further review is needed | By the author, full regression |

Pull request [#17](https://github.com/bxljoy/network-pulse/pull/17) was merged as `7cbf8f0`. Its code is that of the tested commit `a453e9a`; only documents and the contract's description text changed in between. Issues: XIA-155 to XIA-158. Notes and exercises: `docs/learning/m3-notes.md`. Operation: `docs/runbooks/m3-local.md`.
