# M2 Proposal — Consolidated Review

**Date:** 2027-01-01 | **Status:** For owner decision. No fix has been applied, and no second round has been started.
**Reviewed:** `docs/plans/M2_PROPOSAL.md` draft 0.2, SHA-256 `f842adeb61a938709232753e8a5f814795ac7e59b38bfe55dd114ca9518e8e4b`

| Reviewer | Model | Verdict | Raw findings |
|---|---|---|---|
| Codex | `gpt-6.2-sol`, medium | CHANGES REQUIRED | 7 blocking, 2 important |
| Antigravity | `gemini-4-neon`, high | CHANGES REQUIRED | 4 blocking, 4 important, 1 optional |

Both worked from the same brief in separate threads. The repository fingerprint was identical before and after. Claude Code, who wrote the proposal, consolidated the reports and checked the findings; where I lowered a severity, section 5 says why. In the tables, CX means Codex and AG means Antigravity.

**Overall result:** both reviewers support the architecture, the single topic, M1 reuse and the dependency versions. The problems are rules that the proposal leaves out or states too loosely. Every fix is a change to the specification. None needs a new service, topic or component.

## 1. Blocking issues

These could cause wrong results or data loss if implemented from the text as written.

### B1 — The offset commit rule is incomplete (CX B1, AG B-03)

The principle "store first, then commit" is right, but the text omits what makes it safe:

- **A partition lost and then regained.** Old records can still be queued when new ones arrive. If some queued records are dropped and a later offset is committed, the dropped ones are skipped for good. The text does not say whether queued records are kept or dropped.
- **Two tables.** A batch may hold valid and rejected records. Both inserts must succeed before any offset in it is committed.
- **Failed commits.** "The next commit covers it" is wrong if the next batch has no records from that partition.
- **Off by one.** Kafka expects the last stored offset **plus one**.

**Fix:** give each partition assignment a number and tag every record with it. Discard records from an old assignment. After both inserts succeed, record the next offset for each partition. Commit everything stored but not yet committed, including earlier failed commits. Commits and rebalances must be handled by one owner so that they cannot overlap (see I4).

### B2 — The metrics SQL differs from M1 when there are no latency samples (CX B6, AG B-01)

- With no samples, the percentile formula asks for array element 0. ClickHouse then returns 0 for a computed index, or an error for a constant one. M1 requires null, because "no sample" is not "0 µs".
- `n` is not defined. It must count samples, not observations.
- A sum over only null values gives null, but M1 requires 0.

**Fix:** define `samples` and `n = length(samples)`, return null when `n = 0`, and turn missing sums and counts into 0. Ratios stay unreduced and are null when the denominator is 0. Compute window positions with integer microseconds, not calendar functions.

### B3 — A conflict or out-of-range record could be filtered out before it is checked (AG B-02, CX B5 and B6)

The conflicting versions of one event can fall in different windows, or outside all of them. If the query filters by window first, it sees only one version and reports metrics for a conflicted dataset. In the same way, a join on windows silently drops a valid record outside the range, although M1 then withholds all metrics.

**Fix:** group the whole dataset first. Fail on any conflict or out-of-range record, and only then assign windows. Fixtures `v06-xxy-across-windows`, `v13-out-of-range-conflict` and `v13-actual-out-of-range` test this.

### B4 — Nothing defines when a run is fully loaded (CX B5)

Metrics queried during loading look plausible but are partial. Waiting for the manifest's record count does not work either: fixture `v13-actual-out-of-range` plans 0 attempts but contains 1, so the check could finish before that record arrives.

**Fix:** `np-produce` writes a small report with the next offset per partition, and an explicit zero for an empty input. Reconciliation waits until the group's committed offsets reach those values, and only then reads.

### B5 — Redelivery is not harmless for rejects or attempt counts (CX B4, AG B-04)

- Canonical queries tolerate repeated rows, but the per-attempt check and every query on `rejects` would see a redelivered message twice until ClickHouse merges the copies.
- The `rejects` table has no full definition. A message with a missing index would be stored as index 0, and a null value would look like a blank line.
- Malformed headers can be large, which breaks the claim that queued records are small.

**Fix:** write out the `rejects` table as a ReplacingMergeTree, with nullable index, hash and size. Keep only legal identifiers from headers. Every attempt or reject query must deduplicate by topic, partition and offset. Test redelivery of the same position for both tables, before and after merges.

## 2. Important improvements

Settle these in the specification before implementation.

| ID | Issue | Fix | Source |
|---|---|---|---|
| I1 | **Insert settings.** ClickHouse 26.8 turns asynchronous inserts on by default. It still waits for the flush, so this is safe today, but the safety rests on a default. The Rust client has no insert timeout by default, so a stalled connection would hang. "Retry without limit" also contradicts "exit within 10 seconds" | Set `async_insert=0` and explicit timeouts. Shutdown cancels retries and leaves unfinished work uncommitted. List which ClickHouse errors are temporary; the client returns HTTP errors as plain text | CX B2, AG I-02 |
| I2 | **Retention and group setup.** "Nothing is dropped" holds only within Kafka's retention. `--init-group` on an existing group whose offsets expired could skip history. A reset that forgets the consumer group could start at an old offset in a new topic | Limit the claim to retained data. Refuse `--init-group` if the group has any offsets or members. Reset topic, tables and group together. On a lost offset, look up and print the partition and range, because the Rust client's error does not contain them | CX B3 and B4, AG I-03 |
| I3 | **librdkafka 2.16.0 startup stall.** An open upstream issue reports consumers waiting about 300 seconds if they start while the broker is starting, including on macOS arm64. This would look like a failure of our own tests | Wait for a healthy broker, set `topic.metadata.refresh.interval.ms` to 5 seconds, and use `127.0.0.1` everywhere. If Phase 2 still shows the stall, use `rdkafka` 0.39.0 with librdkafka 2.12.1 | CX pin table |
| I4 | **Backpressure details.** "Pause and keep polling" is confirmed in the library source. But the reader must reserve queue space *before* receiving, or it holds a record with nowhere to put it. Pause, resume, commit and close all block | One dedicated thread owns the consumer: polling, pausing, rebalances and commits. An async Tokio task writes to ClickHouse. Bounded channels connect them | CX I1, AG I-03 and O-01 |
| I5 | **Length checks.** A line just under 1 MiB can still fail to send, because keys and headers count too. Separately, M1's validator does not check length itself; M1's line reader does, and M2 does not use that reader | Check the whole file before sending, with a limit safely below 1 MiB. The consumer must check 64 KiB before calling the validator, with a test at 65,536 and 65,537 bytes | CX B7 |
| I6 | **Fixture comparison is too narrow.** In `v07-logical-content-only` every attempt matches, and only the content comparison fails. The proposal would skip that comparison, because the fixture is not `complete` | Compare missing, unexpected, mismatched, out-of-range and conflicting IDs for all 91 fixtures. State that the input file hash is excluded; it is the only cause of failure in two fixtures | AG I-01 |
| I7 | **Pins and limits.** `26.8` is a moving tag. Docker does not enforce the 5 GiB volume limit. Custom Kafka settings can replace the image's single-node defaults | See section 4. Describe 5 GiB as retention settings plus a check, and set the replication factor of Kafka's internal topics to 1 | CX I1, AG I-04 |
| I8 | **Undeclared differences from approved documents.** D1 also changes ADR-004. Deferring your M2 exercise differs from the Master Plan and ADR-004. Logs replace "Prometheus-compatible" metrics. Lag and freshness are not defined or tested | List these as amendments. Define lag as the log end minus the committed offset, and freshness as the age of the newest stored record. Add an acceptance check for both | CX I2, AG I-04 |

## 3. Optional recommendations

| ID | Recommendation | My advice |
|---|---|---|
| O1 | Detect conflicts by comparing all typed fields instead of payload hashes (CX B6) | Skip. See section 5 |
| O2 | Group fixtures into four batches to avoid resets (AG O-01) | Skip. Emptying two small tables is cheap, and one case at a time is easier to debug |
| O3 | Extract the Kafka key with plain `json.Unmarshal` (AG O-01) | Adopt. The key is never trusted, so Go needs no copy of M1's strict parser |
| O4 | Add no date library to `ingest/`; `np-engine` already returns microseconds (AG O-01) | Adopt |
| O5 | Reuse the Phase 3 batch code in Phase 4 (CX) | Adopt |

## 4. Dependency pins

All six versions exist, are stable and have not been withdrawn. Their declared requirements fit Rust 1.101.0, Go 1.27.5 and Apple Silicon. Nothing was built or run.

| Pin | Result | Action |
|---|---|---|
| `apache/kafka` 4.3.2 | Valid, has an arm64 image. Its Java has a published vulnerability (CVE-2026-114938) that affects x86-64 only | Pin the arm64 image digest; never run it under x86 emulation |
| `clickhouse/clickhouse-server` 26.8 | Valid LTS line, but a moving tag. A critical vulnerability (CVE-2026-116366) is fixed from 26.8.36.3 | Pin `26.8.82.12` and its digest |
| `franz-go` 1.22.5 | Valid. Declares Go 1.26 | Keep |
| `rdkafka` 0.40.0 | Valid, but bundles librdkafka 2.16.0 (see I3). Builds without `cmake` according to its build script. Its default gzip feature may look for `pkg-config`, which is missing here | Keep. Turn default features off, enable only `tokio`, and confirm the build in Phase 2 |
| `clickhouse` 0.15.3 | Valid. Needs Rust 1.89 | Keep |
| `tokio` 1.55.1 | Valid. Needs Rust 1.85 | Keep, with only the features used |

**Resources:** the memory limits look realistic to both reviewers, but remain unmeasured.

## 5. Where I changed a severity or disagree

| Finding | Reviewer | Here | Reason |
|---|---|---|---|
| CX B2, insert acknowledgement | Blocking | Important (I1) | The described loss needs `wait_for_async_insert=0`. The 26.8 source sets it to 1 by default |
| CX B3, retention | Blocking | Important (I2) | The proposal already stops at a gap and replays from the source file. The wording and `--init-group` still need fixing |
| CX B6, hash equality | Part of a blocking finding | Optional (O1) | The payload hash covers every business field without ambiguity, and ADR-001 accepts SHA-256 collision resistance. The rest of CX B6 is in B2 and B3 |
| CX B7, producer check | Blocking | Important (I5) | It fails visibly and loses nothing. The missing 64 KiB check is the more serious half |
| AG B-03, loss on a regained partition | Blocking | Blocking (B1) | Agreed, with one qualification: if nothing is ever dropped from the queue, I find no loss. The proposal never states that condition |
| CX I2, keep one owner exercise at M2 sign-off | Important | Your decision | You have already deferred exercises until the project is built. Only the amendment needs recording |

## 6. Your eight focus areas

| Focus | Answer |
|---|---|
| 1. Offset commits | Right principle, incomplete rule: B1 |
| 2. Crash recovery | Sound for process restarts within retention, once B1, I1 and I2 are fixed |
| 3. Replay of one position | Safe for canonical results; not for rejects or attempt counts: B5 |
| 4. Duplicates and conflicts | The table keeps every conflicting version; the query could hide one: B3 |
| 5. Rejected records | Durable once both inserts precede the commit: B1. The table needs a full definition: B5 |
| 6. Equivalence with M1 metrics | Not yet: B2, B3, B4 |
| 7. Dependencies and resources | Versions valid, with conditions: I3, I7, section 4 |
| 8. Unnecessary complexity | Neither reviewer asked to remove a component. I4 makes concurrency simpler |

## 7. Not verified

- **Nothing was compiled or run.** ClickHouse query results, rebalance behavior and memory use come from source code and documentation.
- **Checked by me against source or data:** the async insert default, client timeouts and error types, array indexing, pause and poll behavior, the librdkafka issue, all version metadata, both CVEs, and the named fixtures.
- **Not checked independently:** transitive dependencies for known vulnerabilities.

## 8. Decisions for the owner

1. Accept B1 to B5 and I1 to I8 as proposed?
2. Accept the single consumer thread plus an async writer (I4)? It replaces the two async tasks in the proposal.
3. Record the exercise deferral for M2 as an amendment (I8)?

If accepted, the next step is draft 0.3 of the proposal with these fixes. No further review round is planned.
