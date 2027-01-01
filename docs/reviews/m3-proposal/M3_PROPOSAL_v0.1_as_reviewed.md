# M3 Proposal and Specification — Go API and PostgreSQL Registry

**Status:** DRAFT 0.1 for independent review. Not approved. No M3 code, installation or container run is authorized.
**Date:** 2027-01-01 | **Baseline:** `main` at `b9da359` | **Author:** Claude Code
**Builds on:** Master Plan v0.4, ADR-001 to ADR-004, threat model v0.4, M1 specification v0.4 with its Errata, M2 specification (`M2_PROPOSAL.md`) revision 0.3

If approved, this file is the M3 specification. Sections 5 to 8 then serve as ADR-007 (API, metadata and freshness). Nothing here has been run; claims about library and server behavior that still need proof are listed in section 14.

## 1. Architecture and data flow

```text
np-gen -> np-produce -> Kafka -> np-ingest -> ClickHouse        (M1 and M2, unchanged)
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
| `np-api` | Answer bounded, read-only questions, and say how current each answer is | Writing anything; certifying a dataset |
| `np-registry` | Apply migrations; import device records from a file | Serving requests |
| PostgreSQL | The **current** description of each device | History, telemetry |
| ClickHouse | Telemetry, including the region and domain **as observed** | Current device facts |
| Kafka | Tells the API how far the consumer has come | Serving data to the API |

Both Go programs run natively on the Mac. PostgreSQL is one more container.

## 2. Scope

**Mandatory**

1. Window metrics over HTTP that equal M1's numbers exactly.
2. A device registry with migrations and two database roles.
3. One endpoint that shows observed and current metadata side by side.
4. A freshness block that separates "the source is idle" from "the consumer is behind".
5. Limits on every query, and an OpenAPI contract that tests check against real responses.

**Not in M3:** writes over HTTP, device deletion, alerts, users and roles in the API, TLS, caching, rate limits per client, code generation from OpenAPI, GraphQL or gRPC, metadata history, TimescaleDB, rollups (M4), Prometheus and Grafana (M5), a user interface, changes to `np-ingest`, `np-produce`, `np-gen` or `engine/`.

## 3. Amendments to approved documents

The fingerprinted documents keep their exact bytes. For M3 only:

| # | Approved text | M3 rule |
|---|---|---|
| A1 | One owner exercise per milestone (Master Plan section 6) | Prepared but deferred, as the owner decided in M2. Holds up no gate |
| A2 | Basic Prometheus-compatible instrumentation from M2 (Master Plan sections 2 and 7) | Structured request logs in M3; Prometheus in M5. This continues M2's A4 |
| A3 | Independent oracle and mutation tests (Master Plan section 7) | Reuse the approved M1 results, and try the deliberate faults in section 10 |

## 4. Technology, pins and resources

Versions were the latest or current stable ones on 2027-01-01.

| Need | Pin | Reason |
|---|---|---|
| Database | `postgres:18.7` | Supported until November 2030. 19.0 is six weeks old. The image digest is recorded when it is pulled |
| PostgreSQL client | `pgx` 5.14.1, with its `pgxpool` | Named in the Master Plan |
| Kafka client | `franz-go` 1.22.5 and `franz-go/pkg/kadm` 1.20.1 | `franz-go` is M2's pin; `kadm` is its admin package |
| ClickHouse client | Go's `net/http`, about 100 lines | See below |
| HTTP server | Go's `net/http` | Its router handles methods and path values |
| Contract check | `kin-openapi` 0.154.0, **tests only** | Checks real requests and responses against the contract |
| Go | 1.27.5 | Already pinned |

- **A new module, `api/`,** holds both programs. The `simulator/` module and its lock file stay unchanged.
- **No ClickHouse driver.** `clickhouse-go` brings a long list of indirect modules. The API needs one kind of request: a fixed SELECT with typed parameters and JSON rows. `infra/clickhouse_http.py` already does this. With `wait_end_of_query=1`, the server finishes the query before it sends the status, so an error cannot hide behind HTTP 200.
- **No migration tool.** `goose` lists drivers for many databases in its module file. M3 needs about 60 lines: numbered SQL files embedded in the program, one transaction per file, an advisory lock, and a table with the name and SHA-256 of each applied file. A changed or missing old file is an error. There are no down migrations.

**Resources.** The Docker VM has 8 CPUs and 11.7 GiB.

| | Memory limit | CPU limit |
|---|---|---|
| Kafka, ClickHouse | 1 GiB and 3 GiB, as in M2 | 2 and 4 |
| PostgreSQL | 512 MiB | 1 |
| `np-api` | Target under 128 MiB, measured | none |

The check that stops tests above 5 GiB of volumes now includes PostgreSQL's volume.

**Changes to M2's local setup,** and nothing else from M2:

1. `infra/compose.yaml`: the PostgreSQL service in a Compose profile, so that M2's commands do not start it; and one read-only settings file mounted into ClickHouse, which defines the user `np_api`. From version 18, the PostgreSQL image expects its volume at `/var/lib/postgresql`.
2. `infra/np.py`: create `.env` entries that are missing, without changing existing ones, and count the new volume.
3. The runbook and the M2 notes read the password with `cut -d= -f2 .env`. That breaks once `.env` has more than one line, so both get a command that selects the variable by name.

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
```

`COLLATE "C"` sorts by bytes, as ClickHouse does, so both stores page in the same order.

**`np-registry migrate`** applies missing migrations.

**`np-registry import --file devices.json`** reads at most 10,000 devices and 4 MiB, checks the whole file first (unknown fields and repeated `node_id` are errors), and then inserts or updates all of them in one transaction. `updated_at` changes only if a value changed. Devices that are not in the file stay as they are; a device leaves service by becoming `retired`.

| Role | Rights |
|---|---|
| `np_owner` | Owns the schema. Used only by `np-registry` |
| `np_api` | `SELECT` on `devices`. Read-only transactions, `statement_timeout` 2 s |

An initialization script creates both roles when the volume is new. Passwords come from `.env`.

## 6. Who owns which fact

1. **Region and domain in telemetry are history.** They describe the device when it was observed. A registry change never alters, regroups or relabels them.
2. **Region and domain in PostgreSQL are current.** They are never used to filter or group telemetry.
3. **Names keep the two apart.** In responses, event facts are under `observed` and registry facts under `registry`. There is no plain `region` field that could mean either.
4. **A device may be in one store only.** A node with telemetry but no registry entry has `registry: null`. That is not an error.
5. **The registry keeps no history.** Nobody can ask what it said last week. That needs a new decision.

The API combines the stores in Go, with one query to each. The two reads are not one snapshot.

## 7. API

`np-api` listens on `127.0.0.1:8080` and refuses to start on an address that is not loopback. Every path except `/healthz` needs `Authorization: Bearer <token>`. The token comes from `.env` and is compared in constant time. There are no CORS headers.

| Endpoint | Answer | Stores |
|---|---|---|
| `GET /healthz` | The process is alive | none |
| `GET /readyz` | Each dependency: `ok` or `unavailable`; 503 if ClickHouse or PostgreSQL is unavailable | all |
| `GET /v1/devices?limit&after` | Devices in `node_id` order | PostgreSQL |
| `GET /v1/devices/{node_id}` | One device | PostgreSQL |
| `GET /v1/datasets/{dataset_id}/metrics?start&end&window_us&region&network_domain&node_id` | Window metrics; the last three are optional filters on **observed** values | ClickHouse, Kafka |
| `GET /v1/datasets/{dataset_id}/nodes?limit&after` | Nodes of a dataset: observed labels, and the registry entry | all |

### 7.1 Metrics

Each window has the fields and the text format of an M1 aggregate: integers as decimal strings, ratios as unreduced pairs, `null` for unavailable values, and empty windows present with zeros. One field differs: **`coverage` is always `"unknown"`**, because the API has no manifest and cannot know which records were expected (ADR-002).

The SQL is a new file based on `infra/clickhouse/metrics.sql`, which stays unchanged. Its order is fixed:

1. Group the **whole dataset** by `event_id`, without any filter.
2. If any event has two payload hashes, fail with `throwIf`. No filter can hide a conflict, not even one on another region.
3. Only then apply the filters and the time range to the canonical rows.
4. Build the windows. They come from `arrayJoin(range(n))`, because a table function such as `numbers()` may need an extra right.

| | M2 query | API query |
|---|---|---|
| Event outside the range | Error, because M2 judges a whole manifest | Left out. `outside_range` in the response counts them, after the filters |
| Dataset without observations | Zeros | 404 |
| Conflict | Error | 409, without any metrics |

Parameters follow M1: times in the exact M1 format, `window_us` positive and within M1's limits, `start` and `end` aligned to it, `start` before `end`. All values travel as typed parameters, never as SQL text. The API returns an answer only if the number of rows equals the number of requested windows.

### 7.2 Nodes

For each node, in `node_id` order: the number of canonical observations, the first and last `interval_start`, and the distinct observed pairs of region and domain with their own first and last `interval_start`. At most 10 pairs are listed, with `labels_truncated` if there are more. A conflicted dataset gives 409 here too. The API then fetches the registry entries of that page with one query.

### 7.3 Errors

Errors use `application/problem+json` (RFC 9457) with a stable `code`. SQL, host names and driver messages appear only in the log.

| Status | Code | When |
|---|---|---|
| 400 | `invalid_parameter` | Unknown, repeated, malformed or out-of-range parameter |
| 401 | `unauthorized` | Token missing or wrong |
| 404 | `dataset_not_found`, `device_not_found` | For a dataset, the freshness block is included: it may still be on its way |
| 409 | `dataset_conflicted` | Includes the number of conflicting events and the first 100 event IDs |
| 422 | `query_too_large` | A ClickHouse limit on rows or memory was reached |
| 503 | `store_unavailable`, `busy` | A store is down or too slow, or too many queries are running |

## 8. Freshness

Event time says nothing about freshness: the test data is from a fixed past date. The block uses Kafka's offsets and broker time instead.

```json
"freshness": {
  "pipeline": "behind",
  "checked_at": "2027-01-01T12:00:00.000000Z",
  "consumer_group": "Stable",
  "partitions": [
    {"partition": 0, "state": "caught_up", "log_start": "0", "committed": "512", "log_end": "512", "lag": "0"},
    {"partition": 1, "state": "behind",    "log_start": "0", "committed": "400", "log_end": "530", "lag": "130"},
    {"partition": 2, "state": "caught_up", "log_start": "0", "committed": "498", "log_end": "498", "lag": "0"}
  ],
  "newest_stored_at": "2027-01-01T11:59:58.120Z",
  "rejected_records": "3"
}
```

**The order of reads gives the meaning.** For each request:

1. Read the log start and end of every partition.
2. Then read the committed offsets of the group `np-ingest`.
3. Then query ClickHouse.

M2 commits an offset only after everything before it is stored. If `committed >= log_end` for a partition, every record that Kafka had at step 1 was stored before step 3, so the answer includes it. In another order, this conclusion would be wrong.

| State of a partition | Rule | Meaning |
|---|---|---|
| `caught_up` | `committed >= log_end` | The answer includes everything Kafka had at `checked_at` |
| `behind` | `committed < log_end` | Records that Kafka already has may be missing from the answer |
| `gap` | `committed < log_start` | Kafka deleted records that were never read. Needs an operator |
| `unknown` | Kafka did not answer within 2 s, or there is no committed offset | No statement is possible |

`gap` is checked before `behind`. `pipeline` is the worst state of all partitions, in the order `gap`, `unknown`, `behind`, `caught_up`.

- **Idle source:** every partition is `caught_up`, and `newest_stored_at` may be old. The data is current.
- **Stalled partition:** that partition is `behind`, even if the other two move on and `newest_stored_at` is recent.
- **`newest_stored_at`** is the newest broker time among the dataset's observations. It is information and never decides a state.
- **Stalled or only slow?** One request cannot tell. `consumer_group` shows if nobody is consuming, and a second request shows if `committed` moves.
- **The lag belongs to the whole topic.** The waiting records may belong to other datasets. `behind` means "may be incomplete".
- **`rejected_records`** counts distinct Kafka positions in `rejects` that name this dataset. Rejects without a legal dataset header cannot be assigned and are not counted.
- **Kafka down:** metrics still answer with 200, and `pipeline` is `unknown`. Stored data stays useful if its age is honestly marked.

`caught_up` is never called complete or certified. It inherits M2's known risk I1.

## 9. Limits

| Where | Limit |
|---|---|
| Request | 1,000 windows; `limit` 1 to 200, default 50; URL 8 KiB; no request body; 10 s in total |
| `np-api` | 4 ClickHouse queries at a time, others get `busy`; a pool of 4 PostgreSQL connections |
| ClickHouse user `np_api` | `readonly=1`, 5 s, 2,000,000 rows read, 512 MiB, 4 queries, query cancelled when the client leaves; `SELECT` on `observations` and `rejects` only |
| PostgreSQL role `np_api` | 2 s per statement, read-only |

With `readonly=1`, the user cannot raise its own limits. Reading a whole dataset for one window is M2's known cost. At 100,000 records it took 133 ms.

On SIGTERM, the API stops accepting requests, finishes running ones for at most 10 seconds, and exits.

**Accepted limit:** the local Kafka has no access control, so only the code keeps the API from writing there. It uses `kadm` read calls only, behind an interface with exactly those calls.

## 10. Verification

No new oracle. The approved M1 results are the independent answers.

| ID | Criterion | Kind |
|---|---|---|
| AC1 | Every approved fixture with status `complete` and at least one observation gives windows equal to the M1 aggregates in every field except `coverage`. A fixture without observations gives 404 | Storage |
| AC2 | All 11 conflicted fixtures give 409 and no metrics, also with a filter or range that leaves out the conflict | Storage |
| AC3 | A 100,000-record dataset equals `np-eval`, at most 1,000 windows per request | End to end |
| AC4 | Filters for region, domain and node, and ranges that leave out events, equal hand-written expected values. `outside_range` is right | Storage |
| AC5 | **Metadata change:** after a device moves to another region in the registry, all metrics responses have the same windows as before. The nodes endpoint shows the old region as observed and the new one as registry | End to end |
| AC6 | **Idle source:** after a finished run, every partition is `caught_up`, although event times are far in the past | End to end |
| AC7 | **Stalled partition:** with the consumer stopped, new records go to one partition. Only that one is `behind`. After a restart it is `caught_up`, and the new records are in the metrics | Fault |
| AC8 | Deleted unread records give `gap`. A group without offsets, and Kafka stopped, give `unknown` with status 200 | Fault |
| AC9 | A test with fake stores fails if the reads in section 8 change their order | Unit |
| AC10 | The API's ClickHouse user and PostgreSQL role cannot write, create, read other tables or raise their limits | Storage |
| AC11 | Each limit in section 9 is reached once and gives the specified error. A client that leaves cancels its query | Integration |
| AC12 | ClickHouse or PostgreSQL stopped gives 503 within the time limit, and recovery needs no restart. Devices work without ClickHouse, metrics without PostgreSQL | Fault |
| AC13 | Migrations work on an empty database, and a second run changes nothing. A changed old file and a failing migration are refused without partial changes | Integration |
| AC14 | An import with one bad device changes nothing. A repeated import does not change `updated_at` | Integration |
| AC15 | Every response in the tests, including errors, matches the OpenAPI contract. Every path and status in the contract occurs in a test | Contract |
| AC16 | Paging returns every device and node exactly once | Integration |
| AC17 | No token or a wrong token gives 401 on every path except `/healthz`. Logs and errors contain no token, password or SQL | Integration |
| AC18 | M1 and M2 still pass: `verify-approved`, `test-rust`, `test-go`, `m2-test` | Regression |

**Deliberate faults,** each tried once by hand and recorded. A test must catch each: filter before the conflict check; read offsets after the query; use registry regions as the filter; treat `behind` as `caught_up`.

**Limit:** the API query is a second version of M2's metrics SQL. AC1 to AC4 are what keeps the two equal.

## 11. Phases

| Phase | Work | Done when |
|---|---|---|
| 1 | PostgreSQL, roles, migrations, `np-registry` | AC13, AC14 and the PostgreSQL part of AC10 pass |
| 2 | ClickHouse user, both queries, their tests | AC1, AC2, AC4 and the rest of AC10 pass |
| 3 | `np-api`, OpenAPI contract, freshness | AC5 to AC9, AC11, AC12 and AC15 to AC17 pass |
| 4 | 100,000-record run, regression, learning notes, runbook | **Gate 3:** all criteria pass on the final code |

There is one gate, at the end. M3 is smaller than M2 and cannot lose data, because it only reads telemetry. Merging stays a separate decision.

## 12. Learning objectives and deferred exercises

| Topic | Section | Prepared exercise |
|---|---|---|
| Who owns a fact | 6 | Group metrics by the registry region, move a device, and explain why history changed |
| Consistency across stores | 8 | Swap the reads and find the moment when `caught_up` is false |
| PostgreSQL: roles, constraints, migrations | 5 | Add a column in a new migration, then edit an old file and read the error |
| Go services: context, timeouts, interfaces | 7, 9 | Follow one cancelled request into ClickHouse; compare with cancellation in Tokio |
| API contracts | 7 | Rename a field and see which test fails |
| Paging | 7 | Replace `after` with an offset, insert a device between two pages, and find the repeated row |

## 13. Estimated effort

- **My working time:** roughly 1 to 1.5 hours over the four phases, without reviews. About a third is waiting for containers and the 17-minute M2 regression. This is a rough estimate.
- **Your time:** this approval and one gate.
- **Learning:** the Master Plan's 3 to 4 learning days apply when you take up the exercises.

## 14. Risks and assumptions

| # | Assumption | Checked in | If it fails |
|---|---|---|---|
| R1 | A `readonly=1` user can run the queries with typed parameters over HTTP POST, and `throwIf` gives error 395 | Phase 2 | Adjust the request, keep the limits |
| R2 | A user file can take its password from an environment variable and limit rights to two tables | Phase 2 | Create the user with SQL instead |
| R3 | The row and memory limits leave room for 100,000 events with redelivered copies | Phases 2, 4 | Report measurements before changing a limit |
| R4 | `kadm` reads offsets without joining or changing the group | Phase 3 | Use the lower-level requests in `kmsg` |
| R5 | No Kafka transactions are used, so `committed` can reach `log_end` | Follows from M2 | Redefine `caught_up` |
| R6 | New dependencies have no known serious vulnerability | When the lock file exists | Report before continuing |

## 15. Decisions for the owner

| # | Question | Recommendation |
|---|---|---|
| D1 | May the API read Kafka offsets for freshness? | Yes. Only Kafka knows what has not arrived. The alternative is a progress table written by `np-ingest`, which would change accepted M2 code |
| D2 | Is the registry changed only through a file import, with a read-only API? | Yes. It fits "defer broad CRUD" and the threat model's read-only API |
| D3 | Is a single static token enough? | Yes, for a loopback service with synthetic data. The threat model asks for authentication |
| D4 | Write the small ClickHouse client and migration runner ourselves? | Yes. Together they are about 160 lines and avoid two large dependency trees |
| D5 | One gate instead of two? | Yes |

## 16. Authorization needed later

Approval of this specification would have to say whether it covers: downloading the image and packages in section 4; running the containers; the changes to M2's setup in section 4; a branch, commits, a push and a draft pull request; and Linear issues. Until then, none of these is allowed.
