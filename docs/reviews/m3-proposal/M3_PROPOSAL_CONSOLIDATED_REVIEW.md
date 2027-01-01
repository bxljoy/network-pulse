# M3 Proposal — Consolidated Review

**Date:** 2027-01-01 | **Reviewed:** `docs/plans/M3_PROPOSAL.md` draft 0.1, SHA-256 `6151a93f929b7f63e6deabe15714afea7256278b78485a4c5d5ecfbe2729343d`
**Reviewer:** Antigravity, `gemini-4-neon` at high effort, one fresh read-only thread. No second reviewer.
**Reviewer's verdict:** CHANGES REQUIRED: targeted corrections, no redesign
**Consolidated by:** Claude Code, the author of the proposal
**Status:** the owner accepted all findings and approved D1 to D5 on 2027-01-01. Revision 0.2 applies them: see [the resolution](M3_FINDINGS_RESOLUTION.md). The reviewed text is kept in [M3_PROPOSAL_v0.1_as_reviewed.md](M3_PROPOSAL_v0.1_as_reviewed.md).

The repository was identical before and after the review (SHA-256 of every file that Git does not ignore, and `HEAD`).

"Checked" means that I confirmed the claim in M2's code, the fixtures or published source. No container or project program was run.

## Blocking

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| B1 | **PostgreSQL cannot stop a role from raising its own timeout.** `statement_timeout` and `default_transaction_read_only` can be changed by any role, so AC10 cannot pass. Every role may also create temporary tables by default. The role script cannot grant rights on `devices` before the table exists | Both settings are `PGC_USERSET` in the PostgreSQL 18 source. Temporary tables: reviewer's reading of the documentation | Take `CREATE` and `TEMPORARY` away from `PUBLIC`. Grant `SELECT` on `devices` in the migration that creates it. Rights enforce "no writes"; the 2 s timeout is a default, backed by a deadline in Go. AC10 asks for unraisable limits only in ClickHouse |
| B2 | **The setup changes break M2 commands.** `np.py` measures volumes with `compose exec`, which fails for a PostgreSQL container that is not running. That stops `m2-usage`, `m2-test-faults` and `m2-test-load`. A new required variable also breaks every Compose command until `.env` has it, even for a service in an inactive profile. `down` would leave PostgreSQL running | `np.py`, both tests, and a `docker compose config` trial with a dummy file. `down`: not tried | Add missing `.env` entries before **every** Compose command, keeping existing values and mode 0600. Measure PostgreSQL's volume in a way that works while it is stopped. `m2-down` includes the M3 profile |
| B3 | **The freshness rules have gaps.** (a) A committed offset beyond the end of the log counts as `caught_up`. (b) The text does not say when `checked_at` is taken; after step 1, the promise is false. (c) A missing offset arrives as -1, which the rules would call `gap` instead of `unknown` | (b) and (c) yes. (a) is real but rarer than reported: Kafka 4.3.2 has code that removes a topic's committed offsets when the topic is deleted, and `m2-reset` deletes the group first | Take `checked_at` before step 1. Fixed order per partition: error or no offset gives `unknown`; below the log start gives `gap`; below the end gives `behind`; above it, read the end again, and if the offset is still above it, give `gap`; otherwise `caught_up` with lag 0. No partitions at all gives `unknown` |

## Important

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| I0 (reviewer's B4) | Section 7.3 allows SQL in the log, AC17 forbids it. I rank it lower: it is a contradiction in the text with an easy answer | Yes | No SQL, token, password or connection string in logs or responses. The log has a query name, an error code and a request ID |
| I1 | **Limits do not add up.** Store timeouts can sum to 14 s against a 10 s request. Two parallel queries per request would exceed the 4 allowed. Counting rejects reads the whole `rejects` table | Table order and limits: yes | One 10 s deadline for the whole request. One ClickHouse query at a time per request, under one of the 4 places. Accept the `rejects` scan as a known limit, and leave the M2 schema alone. Measure rows read in Phase 2 |
| I2 | **Details that would give wrong answers.** `intDiv` rounds toward zero, so an event just before `start` would land in the first window. "Dataset unknown" (404) and "nothing matches the filter" (200 with empty windows) look alike in the SQL. Behavior of the nodes endpoint is incomplete | `intDiv` is used that way in `metrics.sql`; its rounding is the reviewer's claim | Filter by time **before** computing the window. Return the dataset's total count to tell the two cases apart. Add a table of rules: freshness on nodes, 503 (never `registry: null`) without PostgreSQL, sorted lists, `max(broker_time)`, null rules, paging fields, input checks |
| I3 | The ClickHouse user's settings need exact values, or queries may be refused under `readonly=1` | Rights cannot be combined with other access settings, and the named settings exist: yes | List the exact profile in the specification. No `SETTINGS` clause in the API's SQL |
| I4 | **Missing tests:** shutdown, refusal of a non-loopback address or empty token, memory and disk, redelivered rows with merges stopped, an event 1 µs before `start`, an empty filter result, and the nodes endpoint's special cases. The memory limit can hardly be reached through the API | By reading the criteria | Add them to existing criteria, plus one for start and stop and one for resources. Test ClickHouse's limits directly as user `np_api` |

## Optional

| ID | Finding | Recommendation |
|---|---|---|
| O1 | Say whether `/v1/devices` also nests its fields under `registry` | Accept: top-level fields there, because it never carries telemetry |
| O2 | `numbers()` needs no extra right, contrary to section 7.1. The source marks it as allowed for read-only users | Accept: use `numbers()`, as M2 does |
| O3 | Smaller notes: PostgreSQL port on 127.0.0.1 only, `np_owner` not a superuser, one connection for the migration lock, header timeout, maximum size of a ClickHouse answer, secrets only from the environment, path of the OpenAPI file | Accept all, one line each |

## Dependencies

The reviewer confirmed that every pin exists, is a current stable release, fits Go 1.27.5 on Apple Silicon, and has no OSV advisory (direct Go modules). `kin-openapi` is still at version 0.x, which is acceptable for tests. Indirect modules and the packages inside the PostgreSQL image can be checked only after download.

## Decisions D1 to D5

The reviewer agrees with the recommendation on all five.

## Not verified by anyone yet

Memory and rows read by the real queries, cancellation when a client leaves, the PostgreSQL image's start behavior, and all indirect dependencies. Phases 1 to 4 would check them.

## Recommendation

Accept all findings, and revise the proposal to 0.2 with the resolutions above. No second opinion is needed: the reviewer found no fault in the architecture, and the corrections are local.
