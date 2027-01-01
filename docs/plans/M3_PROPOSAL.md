# M3 Proposal and Specification — Go API and PostgreSQL Registry

**Status:** APPROVED as the M3 specification, revision 0.2, by the owner on 2027-01-01, with clarifications C1 and C2 (section 9.1) and C3 (section 10, AC20). Phases 1 to 4 are authorized, up to Gate 3. The owner accepted M3 at Gate 3 on 2027-01-01, with additions A1 and A2 (section 7.4).
**Date:** 2027-01-01 | **Baseline:** `main` at `b9da359` | **Author:** Claude Code
**Builds on:** Master Plan v0.4, ADR-001 to ADR-004, threat model v0.4, M1 specification v0.4 with its Errata, M2 specification (`M2_PROPOSAL.md`) revision 0.3
**History:** draft 0.1 was reviewed once by Antigravity. On 2027-01-01 the owner accepted all findings, approved D1 to D5 and added clarifications. See [the consolidated review](../reviews/m3-proposal/M3_PROPOSAL_CONSOLIDATED_REVIEW.md) and [the resolution of each finding](../reviews/m3-proposal/M3_FINDINGS_RESOLUTION.md).

This file is the M3 specification. Sections 5 to 9 serve as ADR-007 (API, metadata and freshness). It was written before anything was run; section 14 lists what needed proof, and the Gate 3 evidence says what was found.

## 1. Architecture and data flow

```text
np-gen -> np-produce -> Kafka -> np-ingest -> ClickHouse        (M1 and M2 programs, unchanged)
                          |                       |
          offsets only,   |                       |  SELECT only,
          read requests   |                       |  user np_api
                          v                       v
client -- HTTP, token --> np-api (new, Go) <------+
                          ^
                          |  SELECT only, role np_api
                          |
devices.json -> np-registry (new, Go) -> PostgreSQL: devices
                role np_owner
```

| Component | Responsibility | Not responsible for |
|---|---|---|
| `np-api` | Answer bounded, read-only questions, and say what is known about the data behind each answer | Writing anything; certifying a dataset |
| `np-registry` | Apply migrations; import device records from a file | Serving requests |
| PostgreSQL | The **current** description of each device | History, telemetry |
| ClickHouse | Telemetry, including the region and domain **as observed** | Current device facts |
| Kafka | Tells the API how far the consumer has come | Serving data to the API |

Both Go programs run natively on the Mac. PostgreSQL is one more container, and M2 does not need it.

## 2. Scope

**Mandatory**

1. Window metrics over HTTP that equal M1's numbers exactly.
2. A device registry with migrations and two database roles.
3. One endpoint that shows observed and current metadata side by side.
4. A status block that keeps three things apart: consumer catch-up, event freshness and dataset completeness.
5. Limits on every query, and an OpenAPI contract that tests check against real responses.

**Not in M3:** writes over HTTP, device deletion, alerts, users and roles in the API, TLS, caching, rate limits per client, code generation from OpenAPI, GraphQL or gRPC, metadata history, TimescaleDB, rollups (M4), Prometheus and Grafana (M5), a user interface, changes to `np-ingest`, `np-produce`, `np-gen`, `engine/` or the M2 tables.

## 3. Amendments to approved documents

The fingerprinted documents keep their exact bytes. For M3 only:

| # | Approved text | M3 rule |
|---|---|---|
| A1 | One owner exercise per milestone (Master Plan section 6) | Prepared but deferred, as the owner decided in M2. Holds up no gate |
| A2 | Basic Prometheus-compatible instrumentation from M2 (Master Plan sections 2 and 7) | Structured request logs in M3; Prometheus in M5. This continues M2's A4 |
| A3 | Independent oracle and mutation tests (Master Plan section 7) | Reuse the approved M1 results, and try the deliberate faults in section 10 |

## 4. Technology, resources and local setup

### 4.1 Pins

| Need | Pin | Note |
|---|---|---|
| Database | `postgres:18.7` | Supported until November 2030; 19.0 is only weeks old. The digest is recorded when the image is pulled |
| PostgreSQL client | `pgx` 5.14.1, with its `pgxpool` | Named in the Master Plan |
| Kafka client | `franz-go` 1.22.5 and `franz-go/pkg/kadm` 1.20.1 | `franz-go` is M2's pin; `kadm` is its admin package |
| ClickHouse client | Go's `net/http` | Section 9.2 |
| HTTP server | Go's `net/http` | Its router handles methods and path values |
| Contract check | `kin-openapi` 0.154.0, **tests only** | Checks real requests and responses against the contract |
| Go | 1.27.5 | Already pinned |

A new module, `api/`, holds both programs. The `simulator/` module and its lock file stay unchanged. The contract is `contracts/openapi-v1.yaml`, written by hand.

### 4.2 Resources

The Docker VM has 8 CPUs and 11.7 GiB.

| | Memory limit | CPU limit |
|---|---|---|
| Kafka, ClickHouse | 1 GiB and 3 GiB, as in M2 | 2 and 4 |
| PostgreSQL | 512 MiB | 1 |
| `np-api` | Target under 128 MiB, measured | none |

All three volumes together stay below 5 GiB.

### 4.3 Changes to M2's local setup

**Rule: every M2 command keeps working when PostgreSQL has never been started, is stopped, or is running.**

| File | Change |
|---|---|
| `infra/compose.yaml` | PostgreSQL in the profile `m3`, on `127.0.0.1:5432` only. ClickHouse gets one read-only file that defines the user `np_api`, and that user's password as a variable |
| `infra/np.py`, secrets | Before **every** Compose command, add the `.env` entries that are missing. Existing lines keep their bytes. The new file is written beside the old one with mode 0600 and then renamed over it |
| `infra/np.py`, `usage` | Kafka and ClickHouse are measured as before. PostgreSQL's volume size comes from `docker system df -v`, which needs no running container. No volume counts as 0; a size that cannot be read is an error |
| `infra/np.py`, `down` | Includes the profile `m3`, so that no container stays behind. Volumes stay |
| `Makefile` | New: `m3-up`, `m3-build`, `m3-test` and its parts. `m2-up` and `m2-reset` never touch PostgreSQL |
| Runbook and M2 notes | `cut -d= -f2 .env` breaks once `.env` has several lines. Both get `sed -n 's/^CLICKHOUSE_PASSWORD=//p' .env` |

The secrets in `.env` are random hexadecimal text. Compose checks variables even for services in an inactive profile, which is why the entries must exist before any command.

**Consequences:** the first `m2-up` after this change creates the ClickHouse container again, with the same volume. PostgreSQL takes its passwords only when its volume is new, so a lost `.env` means creating that volume again and importing the file. The runbook will say so.

## 5. Registry

```sql
CREATE TABLE devices (
  node_id         text COLLATE "C" PRIMARY KEY CHECK (node_id ~ '^[A-Za-z0-9_-]{1,64}$'),
  display_name    text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 100),
  region          text NOT NULL CHECK (region ~ '^[A-Za-z0-9_-]{1,64}$'),
  network_domain  text NOT NULL CHECK (network_domain ~ '^[A-Za-z0-9_-]{1,64}$'),
  status          text NOT NULL CHECK (status IN ('active', 'maintenance', 'retired')),
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT ON devices TO np_api;
```

`COLLATE "C"` sorts by bytes, as ClickHouse does, so both stores page in the same order.

### 5.1 Migrations

`np-registry migrate` stays small: numbered SQL files inside the program, and one table with the number, name and SHA-256 of each applied file.

1. Each file runs in **one transaction**, together with its own record. It is applied completely or not at all.
2. The transaction first takes `pg_advisory_xact_lock` and then checks again what is applied. Two runs at once are therefore safe, and the lock ends with the transaction.
3. A changed, missing or out-of-order old file is an error, before anything is applied.
4. There are no down migrations. Statements that PostgreSQL refuses inside a transaction, such as `CREATE INDEX CONCURRENTLY`, are not supported. M3 needs none.

### 5.2 Import

`np-registry import --file devices.json` reads at most 10,000 devices and 4 MiB. It checks the whole file first; unknown fields and repeated `node_id` values are errors. It then inserts or updates everything in one transaction. `updated_at` changes only if a value changed. Devices that are not in the file stay as they are; a device leaves service by becoming `retired`.

### 5.3 Roles

| Role | Rights |
|---|---|
| `np_owner` | Owns the database and the tables. Not a superuser. Used only by `np-registry` |
| `np_api` | `CONNECT`, and `SELECT` on `devices` only |
| `PUBLIC` | `CREATE` and `TEMPORARY` on the database, and `CREATE` on the schema, are revoked |

An initialization script creates the database and both roles when the volume is new. The rights on `devices` come from the migration, because the table does not exist earlier.

**What PostgreSQL enforces and what it does not.** The missing rights prevent every write. `statement_timeout` (2 s) and read-only transactions are only defaults that a role can change for itself. They guard against mistakes; the deadline in `np-api` is the second guard.

## 6. Who owns which fact

1. **Region and domain in telemetry are history.** They describe the device when it was observed. A registry change never alters, regroups or relabels them.
2. **Region and domain in PostgreSQL are current.** They are never used to filter or group telemetry.
3. **Names keep the two apart.** Where a response has both, event facts are under `observed` and registry facts under `registry`. `/v1/devices` has its fields at the top level, because it never carries telemetry.
4. **A device may be in one store only.** A node with telemetry but no registry entry has `registry: null`. That is not an error. If PostgreSQL does not answer, the response is 503, never `registry: null`.
5. **The registry keeps no history.** Nobody can ask what it said last week. That needs a new decision.

The API combines the stores in Go. The two reads are not one snapshot.

## 7. API

`np-api` listens on `127.0.0.1:8080`. It refuses to start on an address that is not loopback, or if a secret is missing or empty. Secrets come only from the environment. Every path except `/healthz` needs `Authorization: Bearer <token>`, compared in constant time. There are no CORS headers.

| Endpoint | Answer | Stores |
|---|---|---|
| `GET /healthz` | The process is alive | none |
| `GET /readyz` | Each store: `ok` or `unavailable`. 503 if ClickHouse or PostgreSQL is unavailable. ClickHouse is asked through `/ping`, which takes no query place | all |
| `GET /v1/devices?limit&after` | Devices in `node_id` order | PostgreSQL |
| `GET /v1/devices/{node_id}` | One device | PostgreSQL |
| `GET /v1/datasets/{dataset_id}/metrics?start&end&window_us&region&network_domain&node_id` | Window metrics. The last three are optional filters on **observed** values | ClickHouse, Kafka |
| `GET /v1/datasets/{dataset_id}/nodes?limit&after` | Nodes of a dataset: observed labels, and the registry entry | all |

Requests are checked in this order: token, path and method, request size, parameters. Only then is a store asked.

### 7.1 Metrics

Each window has the fields and the text format of an M1 aggregate: integers as decimal strings, ratios as unreduced pairs, `null` for unavailable values, and empty windows present with zeros. One field differs: **`coverage` is always `"unknown"`** (section 8.3).

The SQL is a new file based on `infra/clickhouse/metrics.sql`, which stays unchanged. Its order is fixed:

1. Group the **whole dataset** by `event_id`, without any filter.
2. If any event has two payload hashes, fail with `throwIf`. No filter can hide a conflict, not even one in another region.
3. Apply the filters, and keep only rows with `start <= interval_start < end`.
4. **Only then** compute the window number. `intDiv` rounds toward zero, so an event just before `start` would otherwise land in the first window.
5. Build all windows with `numbers()`, as M2 does.

| | M2 query | API query |
|---|---|---|
| Event outside the range | Error, because M2 judges a whole manifest | Left out. `outside_range` counts the events that match the filters but not the range |
| Conflict | Error | 409, without any metrics |

Times use the exact M1 format and M1's supported range. `window_us` is 1 to 86,400,000,000. `start` and `end` are multiples of `window_us` since the epoch, and `start` is before `end`.

### 7.2 Nodes

For each node, in `node_id` order: the number of canonical observations, the first and last `interval_start`, and the distinct observed pairs of region and domain, each with its first and last `interval_start`. The conflict check comes first here too. The registry entries of a page come from one PostgreSQL query.

### 7.3 Exact rules

| Case | Rule |
|---|---|
| Dataset without any observation | 404 on both dataset endpoints, with the status block: the data may still be on its way |
| Dataset exists, but nothing matches the filters or range | 200 with empty windows. The query always returns `dataset_observations`, which tells the two cases apart |
| `after` beyond the last node or device | 200 with an empty list |
| Paging | `next_after` is the last ID of the page, or `null` at the end. One extra row is read to know which |
| Label pairs of a node | Sorted by first `interval_start`, region, domain. At most 10, with `labels_truncated` |
| Conflicting events in a 409 | The total, and the first 100 event IDs in ascending order |
| Status block | On both dataset endpoints, with 200, 404 and 409 |
| IDs in paths, filters and `after` | M1's identifier rule |
| Unknown, repeated or empty parameter | 400 |

### 7.4 Errors

Errors use `application/problem+json` (RFC 9457) with a stable `code` and a request ID.

| Status | Code | When |
|---|---|---|
| 400 | `invalid_parameter`, `body_not_allowed` | Also for a body of unknown length |
| 401 | `unauthorized` | Token missing or wrong, on any path except `/healthz` |
| 404 | `not_found`, `dataset_not_found`, `device_not_found` | |
| 405 | `method_not_allowed` | |
| 409 | `dataset_conflicted` | |
| 414 | `uri_too_long` | Over 8 KiB |
| 422 | `query_too_large` | A ClickHouse limit on rows or memory was reached. Memory can also run out for the whole server; the error number is the same |
| 503 | `store_unavailable`, `busy` | A store is down, too slow or gave an unusable answer; or too many queries are running |

**Additions, approved by the owner at Gate 3 on 2027-01-01:**

- **A1:** 500 `internal_error` for a bug in `np-api`. Neither the answer nor the log contains details of the error.
- **A2, the one exception to the JSON format:** above about 20 KiB of URL and headers together, Go's HTTP server answers 431 in plain text, before `np-api` sees the request. Between 8 KiB and that size, the answer is 414 as above.

### 7.5 What is never logged

`np-api` and `np-registry` never write SQL, passwords, tokens or connection strings, neither to their logs nor to responses. Library errors can contain such text, so they are never written as they are. A log line has the request ID, route name, query name, status, duration, and an error class with the store's numeric code.

**The servers' own logs.** PostgreSQL writes the text of a failed statement by default; `log_min_error_statement=panic` turns that off. ClickHouse keeps query texts in its internal `system.query_log`, which M2's tests need. Secrets travel in headers and never in SQL, and `np_api` cannot read that table.

## 8. Status block: three separate questions

| Question | Field | Answered by |
|---|---|---|
| Has the consumer stored what Kafka has? | `catch_up` | Kafka offsets |
| How recent are the stored events? | `event_freshness` | Times in the dataset's rows |
| Are all expected records there? | `completeness` | **Not answerable by the API** |

None of them implies another. A consumer can be caught up while the newest event is a year old, because the source stopped or sends old data. It can be caught up while records are missing that were never sent.

```json
"data_status": {
  "catch_up": {
    "status": "behind",
    "sampled_from": "2027-01-01T12:00:00.000000Z",
    "sampled_to":   "2027-01-01T12:00:00.004100Z",
    "consumer_group": "Stable",
    "partitions": [
      {"partition": 0, "state": "caught_up", "log_start": "0", "committed": "512", "log_end": "512", "lag": "0"},
      {"partition": 1, "state": "behind",    "log_start": "0", "committed": "400", "log_end": "530", "lag": "130"},
      {"partition": 2, "state": "caught_up", "log_start": "0", "committed": "498", "log_end": "498", "lag": "0"}
    ]
  },
  "event_freshness": {
    "newest_observed_at": "2026-01-01T12:59:50.000000Z",
    "newest_broker_time": "2027-01-01T11:59:58.120Z"
  },
  "completeness": {"status": "unknown", "rejected_records": "3"}
}
```

### 8.1 Catch-up

**The order of reads gives the meaning.** For each request:

1. Take `sampled_from`.
2. Read the log start, then the log end, of all three partitions.
3. Read the committed offsets of the group `np-ingest`.
4. If a committed offset is above its log end, read the log ends once more.
5. Take `sampled_to`. Then query ClickHouse.

M2 commits an offset only after everything before it is stored. If the offset read in step 3 has reached the end read in step 2, every record that Kafka had at `sampled_from` was stored before the query in step 5. In another order, this conclusion would be wrong.

**State of a partition.** The first matching row wins:

| State | Rule | Meaning |
|---|---|---|
| `unavailable` | An offset could not be read: timeout, error, or the partition is missing in the answer | No statement is possible |
| `no_offset` | The group has no committed offset (Kafka reports -1) | The consumer was never initialized here |
| `gap` | `committed < log_start` | Kafka deleted records that were never read. Needs an operator |
| `behind` | `committed < log_end` | Records that Kafka already has may be missing from the answer |
| `invalid_offset` | `committed` is also above the **second** log end | The offset does not fit this log. Needs an operator |
| `caught_up` | Otherwise | Everything Kafka had at `sampled_from` is included |

An offset above only the first end is normal: the consumer stored new records between two reads. Its lag is shown as 0. Values that are not known are `null`, never 0.

**Overall status.** `gap` if any partition has a gap. Otherwise `unknown` if any partition is `unavailable`, `no_offset` or `invalid_offset`. Otherwise `behind` if any is behind. **`caught_up` needs all three partitions to be `caught_up`.** A topic that does not have exactly three partitions gives `unknown`.

**How to read it**

- **Idle source:** all partitions are `caught_up`, and `event_freshness` shows old times.
- **Stalled partition:** that partition is `behind`, even if the other two move on and the newest times are recent.
- **Stalled or only slow?** One request cannot tell. `consumer_group` shows whether anybody is consuming (`null` if that could not be read), and a second request shows whether `committed` moves.
- **Kafka down:** every partition is `unavailable`. Metrics and nodes still answer with 200, because stored data stays useful if its state is honestly marked.

**Limits of this sample.** The offsets do not form one snapshot:

- The values come from separate requests, a few milliseconds apart, and partitions may be read at slightly different moments. The result describes the time from `sampled_from` to `sampled_to`, not the time at which the client reads it.
- `caught_up` promises only records that Kafka had at `sampled_from`. Later ones may or may not be included.
- M2 permits a commit to move backwards. A partition can then look `behind` although its records are stored. The error is on the safe side.
- The lag belongs to the whole topic. The waiting records may belong to another dataset.
- Kafka can delete records right after the sample. The next request shows it.
- If an operator deletes only the consumer group and initializes it again, an earlier gap is no longer visible. `make m2-reset`, the documented way, resets the tables too.
- A reset during a request can mix old and new values. This is not supported.
- `caught_up` inherits M2's known risk I1.

### 8.2 Event freshness

`newest_observed_at` is the newest event time, and `newest_broker_time` the newest arrival in Kafka, over all rows of the dataset. Both are facts without a judgement: M3 defines no "fresh" or "stale" and no threshold, because fixtures use fixed times in the past. Both are `null` if there are no observations.

### 8.3 Completeness

Always `unknown`, because the API has no manifest and cannot know which records were expected (ADR-002). M2's `reconcile.py` is the tool that checks a run against its manifest. No response uses the words "complete" or "certified" for a dataset.

`rejected_records` counts the distinct Kafka positions in `rejects` that name this dataset. Rejects without a legal dataset header cannot be assigned and are not counted.

## 9. Limits

### 9.1 Budgets

| Where | Limit |
|---|---|
| Request | **One deadline of 10 s** for everything, passed to every store call. 1,000 windows; `limit` 1 to 200, default 50; URL 8 KiB; no body |
| Kafka step | 2 s within that deadline |
| ClickHouse, in `np-api` | C1: **at most one active query per request, and at most two in the whole program.** A request that finds no free place gets `busy` at once |
| ClickHouse, user `np_api` | 5 s, 2,000,000 rows read, 512 MiB, 2 queries at a time |
| PostgreSQL | 4 connections, 2 s per statement |
| HTTP server | 5 s to receive the headers, 15 s to write a response |

Two ClickHouse queries instead of the four in draft 0.1 keep the API's share at 1 GiB at most, so that `np-ingest` can still insert.

**Known cost.** Each dataset request reads the whole dataset, and all of `rejects`, whose sorting key does not contain the dataset. That is accepted at M2's sizes. If a limit is reached, the answer is 422, never a partial result.

**C2, the deadline is enforced, not only passed on.** When the 10 seconds are over, the client gets a 503, even if a store call ignores its cancellation. The place of such a query becomes free only when the call has really ended, so the limit of two holds.

On SIGTERM, the API stops accepting requests, lets running ones finish for at most 10 seconds, and exits.

### 9.2 The ClickHouse client

It does one thing: run one of the SELECT files built into the program, with typed parameters, and return its rows. It has no function that accepts SQL text, and it does not insert, retry, follow redirects, compress or stream.

**HTTP status 200 is not proof of success.** ClickHouse can report an error after it has sent the status. A result is used only if all of these hold:

1. The status is 200, and there is no `X-ClickHouse-Exception-Code` header.
2. The body was read to its end without an error, and is at most 4 MiB.
3. The body is one valid JSON object and nothing else, without an `exception` field. The format `JSON` closes its object at the very end, so a shortened answer is not valid.
4. Its own row count equals the number of rows received.
5. For metrics, there is exactly one row for each requested window, in order.

Anything else is `store_unavailable`, without partial numbers. The server is also asked to finish the query before it answers (`wait_end_of_query=1`).

**Cancellation.** When the client leaves or the deadline passes, Go closes the connection, and ClickHouse cancels the query (`cancel_http_readonly_queries_on_client_close`). The 5 s limit on the server is the second guard.

### 9.3 The ClickHouse user

Defined in one file, which takes the password from the environment. Rights: `GRANT SELECT ON networkpulse.observations` and the same for `rejects`, nothing else.

| Setting | Value |
|---|---|
| `readonly` | 1, so that the user cannot change any limit |
| `max_execution_time`, `max_rows_to_read` | 5, 2000000 |
| `max_memory_usage`, `max_concurrent_queries_for_user` | 536870912, 2 |
| `http_wait_end_of_query`, `cancel_http_readonly_queries_on_client_close` | 1, 1 |
| `http_write_exception_in_output_format`, `join_use_nulls` | 0, 0 |

The API's SQL files have no `SETTINGS` clause.

### 9.4 Kafka

The local Kafka has no access control, so only the code keeps the API from writing there. It uses a small interface with exactly the read calls of section 8.1, and its client joins no group. This is an accepted limit.

## 10. Verification

No new oracle. The approved M1 results are the independent answers.

| ID | Criterion | Kind |
|---|---|---|
| AC1 | Every approved fixture with status `complete` and at least one observation (60) gives windows equal to the M1 aggregates in every field except `coverage`. The 7 without observations give 404 | Storage |
| AC2 | All 11 conflicted fixtures give 409 and no metrics on both dataset endpoints, also with a filter or range that leaves out the conflict. Count and order of the event IDs are right | Storage |
| AC3 | A 100,000-record dataset equals `np-eval`, at most 1,000 windows per request | End to end |
| AC4 | Filters and ranges equal hand-written expected values, including events at `start - 1 µs`, `start`, `end - 1 µs` and `end`. `outside_range` is right. A filter without matches gives 200 with empty windows | Storage |
| AC5 | **Metadata change:** after a device moves to another region in the registry, all metrics responses have the same windows as before. The nodes endpoint shows the old region as observed and the new one as registry | End to end |
| AC6 | **Idle source:** after a finished run, all partitions are `caught_up`, event times are far in the past, and `completeness` is `unknown` | End to end |
| AC7 | **Stalled partition:** with the consumer stopped, new records go to one partition. Only that one is `behind`. After a restart it is `caught_up`, and the new records are in the metrics | Fault |
| AC8 | Each state in 8.1 has a unit test, including -1, an offset above the first end only, above both, a failed second read, a missing partition and no partitions. None gives a false `caught_up`. Against real Kafka: deleted unread records give `gap`, a new group gives `no_offset`, a stopped broker gives `unavailable` with 200 | Unit, fault |
| AC9 | A test with fake stores fails if the order of reads in 8.1 changes, or if `sampled_from` is taken later | Unit |
| AC10 | **Rights:** the PostgreSQL role cannot write, create a table or a temporary table, or read another table, **even after it switches off read-only mode**. The ClickHouse user cannot write, read another table, or raise a limit | Storage |
| AC11 | **Limits:** rows, memory and time are tested directly as the ClickHouse user, with queries made for that. Each limit in 9.1 gives the specified error through the API, where needed with a fake store. A store that ignores cancellation cannot extend a request beyond 10 s. Many requests at once never run more than two queries, and no request runs two | Storage, unit |
| AC12 | **Stores down:** ClickHouse or PostgreSQL stopped gives 503 within the deadline, and recovery needs no restart. Devices work without ClickHouse, metrics without PostgreSQL. Nodes never show `registry: null` because of an outage | Fault |
| AC13 | **Migrations:** an empty database works, and a second run changes nothing. A changed old file is refused. A file that fails halfway leaves nothing behind. Two runs at once apply each file once | Integration |
| AC14 | An import with one bad device changes nothing. A repeated import does not change `updated_at` | Integration |
| AC15 | Every response in the tests, including errors, matches the OpenAPI contract. Every path and status in the contract occurs in a test | Contract |
| AC16 | Paging returns every device and node exactly once. Beyond the end, the list is empty. A node with 11 label pairs shows the first 10 and says so. A node without a registry entry shows `null` | Integration |
| AC17 | **Access and logs:** no token or a wrong one gives 401 on every path except `/healthz`, also on unknown ones. After all tests, including failures, the programs' logs and responses contain no secret from `.env` and no SQL text | Integration |
| AC18 | **M1 and M2 still pass:** `verify-approved`, `test-rust`, `test-go`, `m2-test`. `m2-up`, `m2-usage`, `m2-reset` and `m2-down` work with PostgreSQL never started, stopped and running, and with an old one-line `.env`. Existing entries in `.env` and its mode stay as they are | Regression |
| AC19 | **ClickHouse answers:** with a fake server, status 200 with an exception in the header or the body, a shortened body, extra text, a wrong row count, a missing window and an oversized body each give 503 and no numbers. Against the real server, a client that leaves ends its query | Unit, integration |
| AC20 | **Start and stop:** a non-loopback address, and a missing or empty secret, are refused. SIGTERM lets a running request finish and exits within 10 s. C3: a test reads the effective Compose configuration and fails if a database port is not bound to 127.0.0.1. Another opens a connection, never finishes its headers, and expects it to be closed after about 5 s | Integration |
| AC21 | **Redelivery:** rows stored twice with merges stopped give the same responses on both dataset endpoints as rows stored once, and the same again after merging | Storage |
| AC22 | **Resources:** `np-api` under 128 MiB; containers within their limits; three volumes under 5 GiB; rows read and memory of both queries at 100,000 records are recorded | Measurement |

128 MiB is a target to check. If it is missed, I report the measurement instead of changing the limit.

**Deliberate faults,** each tried once by hand and recorded. A test must catch each: filter before the conflict check; compute the window before the time filter; read committed offsets before the log end; use registry regions as the filter; accept HTTP 200 without the other checks.

**Limit:** the API query is a second version of M2's metrics SQL. AC1 to AC4 and AC21 are what keeps the two equal.

## 11. Phases

| Phase | Work | Done when |
|---|---|---|
| 1 | Setup changes, PostgreSQL, roles, `np-registry` | AC13, AC14, the PostgreSQL part of AC10 and the command part of AC18 pass |
| 2 | ClickHouse user, client and both queries | AC1, AC2, AC4, AC19, AC21, the rest of AC10 and the ClickHouse part of AC11 pass |
| 3 | `np-api`, status block, OpenAPI contract | AC5 to AC9, AC12, AC15 to AC17, AC20 and the rest of AC11 pass |
| 4 | 100,000-record run, measurements, full regression, learning notes, runbook | **Gate 3:** all criteria pass on the final code |

There is one acceptance gate, at the end. I stop earlier only if a check in section 14 fails or something outside this specification is needed. Merging stays a separate decision.

## 12. Learning objectives and deferred exercises

| Topic | Section | Prepared exercise |
|---|---|---|
| Who owns a fact | 6 | Group metrics by the registry region, move a device, and explain why history changed |
| Consistency across stores | 8.1 | Swap the reads and find the moment when `caught_up` is false |
| PostgreSQL: roles, constraints, migrations | 5 | Add a column in a new migration, then edit an old file and read the error |
| Go services: context, deadlines, interfaces | 7, 9 | Follow one cancelled request into ClickHouse; compare with cancellation in Tokio |
| API contracts | 7 | Rename a field and see which test fails |
| Paging | 7.3 | Replace `after` with an offset, insert a device between two pages, and find the repeated row |

## 13. Estimated effort

- **My working time:** roughly 1 to 2 hours over the four phases. Much of it is waiting for containers, fault tests and the 17-minute M2 regression. This is a rough estimate.
- **Your time:** this approval and one gate.
- **Learning:** the Master Plan's 3 to 4 learning days apply when you take up the exercises.

## 14. Risks and assumptions

| # | Assumption or risk | Checked in | If it fails |
|---|---|---|---|
| R1 | A `readonly=1` user can run the queries with typed parameters, and `throwIf` gives error 395. Supported by the source, not run | Phase 2 | Adjust the request, keep the limits |
| R2 | The user file can take its password from the environment and limit rights to two tables. Supported by the source, not run | Phase 2 | Create the user with SQL instead |
| R3 | 2,000,000 rows and 512 MiB are enough for 100,000 events stored three times | Phases 2, 4 | Report measurements before changing a limit |
| R4 | ClickHouse notices quickly that a client has left | Phase 2 | Its 5 s limit ends the query; record the delay |
| R5 | `docker system df -v` shows the volume of a stopped container. Seen for the two M2 volumes on this machine | Phase 1 | Measure it another way |
| R6 | Indirect dependencies and the PostgreSQL image have no known serious vulnerability | When they are downloaded | Report before continuing |
| R7 | M2's I1: a hidden insert error could make `caught_up` too optimistic | Not checked in M3 | Accepted in M2. M3 changes neither the client nor the server version |
| R8 | The API shares M2's stored data and M1's validator, so it cannot find a fault in them | Not checked in M3 | Accepted limit |

## 15. Decisions

**Approved by the owner on 2027-01-01:**

| # | Decision |
|---|---|
| D1 | The API reads Kafka offsets to judge catch-up |
| D2 | The registry changes only through a file import; the HTTP API is read-only |
| D3 | One static token is enough for a loopback service |
| D4 | A small ClickHouse client and a small migration runner of our own, instead of two large dependencies |
| D5 | One acceptance gate, at the end |

## 16. Proposed Linear issues

All under the existing milestone "M3 — Go API and PostgreSQL metadata". The issue numbers are recorded in the Gate 3 evidence.

| Issue | Content | Depends on |
|---|---|---|
| M3-A — PostgreSQL registry and local setup | Phase 1 | Approval of this specification |
| M3-B — ClickHouse reader, client and dataset queries | Phase 2 | M3-A |
| M3-C — Go API, status block and OpenAPI contract | Phase 3 | M3-B |
| M3-D — Full verification, notes and M3 acceptance (Gate 3) | Phase 4 | M3-C |

## 17. Authorization

**Granted by the owner on 2027-01-01:** Phases 1 to 4. Work stops at Gate 3. It covers:

1. Downloading the PostgreSQL image and the pinned Go modules in section 4.1, with their locked dependencies.
2. Running the three containers locally within the limits in section 4.2. The M2 regression resets the local topic and tables.
3. Writing code and tests in `api/`, `contracts/`, `infra/`, `tests/m3/` and `docs/`, and new Makefile targets. In M2's files, only the changes in section 4.3. Nothing in `engine/`, `ingest/`, `simulator/`, the M1 contracts or the approved fixtures changes.
4. Committing the planning documents, working on a branch, pushing it and opening a draft pull request.
5. Creating the Linear issues in section 16 and keeping their status current.

6. One focused, read-only review by Antigravity (Gemini Neon, high effort) after the implementation and the first verification, and fixes for confirmed blocking defects. Codex only if a second opinion is genuinely necessary. No repeated rounds.

It does not cover merging, accepting Gate 3, other dependencies, services, frameworks or versions, changes to `AGENTS.md`, or M4.
