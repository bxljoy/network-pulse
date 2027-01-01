# M2 Gate 1 Evidence

**Date:** 2027-01-01 | **Tested commit:** `9c3a2731da6eab6273d1595e0181571890370140` | **Specification:** `docs/plans/M2_PROPOSAL.md`, revision 0.3
**Result:** every criterion due at Gate 1 passes. The decision is the owner's. Phases 4 and 5 are not started.

Repeat everything with `make m2-test` (about 7 minutes; it resets the local topic and tables).

## 1. Criteria due at Gate 1

| ID | Result | Evidence |
|---|---|---|
| AC1 | Pass | 93 fixtures went through Kafka and ClickHouse and equal the approved result: 67 complete, 15 incomplete, 11 conflicted |
| AC3 | Pass | The same file again, with a new run ID and batches of 3 instead of 10,000. More rows stored; events and metrics unchanged |
| AC4 | Pass | All 93 fixtures: stored once, stored twice with merges stopped, and merged |
| AC5 | Pass | Conflicts in both orders, in the same window, before and after the range, across two runs and a consumer restart. The metrics query fails each time |
| AC6 | Pass | `kill -9` at two exact points, 60 records on 3 partitions. Afterwards the result equals `np-eval`, and the repeated rows are visible (40 observations became 80) |
| AC12 | Pass | The query log shows `async_insert=0`. A paused server led to a retry after 31 seconds. A missing table stopped the program with exit code 4 and no commit |
| AC14 | Pass | A run that is not stored is refused by `wait-for` and `reconcile.py`. The empty run and the run with more records than planned are in AC1 |
| AC15 | Pass | 11 handmade messages: null, empty, 65,536 and 65,537 bytes, and missing, repeated, illegal and 200,000-byte headers. An oversized last line sends nothing |
| AC16, startup part | Pass | 10 of 10 consumers had their partitions in under 0.1 seconds |
| AC19 | Pass | `verify-approved` (885 files), `test-rust` (58 tests), `test-go` and `lint` pass. `engine/`, the fixtures and np-gen are unchanged since `749e101` |

The specification counts 91 fixtures. That left out the two golden datasets; with them there are 93, and all are used.

**Tests:** 11 Rust unit tests, 5 Go unit tests for the producer, 5 storage tests, 4 producer tests and 11 end-to-end tests. All pass.

## 2. Three deliberate faults

Each was put into the code by hand, seen to fail, and removed.

| Fault | Caught by |
|---|---|
| Commit before the insert | Both AC6 tests and the missing-table test. One crash lost 20 of 60 records: "stored 22 and 18, reported 29, 11 and 20" |
| Filter by window before the conflict check | 5 failures in the conflict and range tests |
| `quantileExact` instead of M1's rank | 3 fixtures: `v11-ranks-20`, `v11-ranks-100`, `v11-repeated-samples` |

## 3. Toolchain and dependencies

| Item | Version |
|---|---|
| Go, Rust, Python | 1.27.5, 1.101.0 (aarch64), 3.14.11; the same as M1 |
| Docker server, Compose, macOS | 29.8.2, 5.5.0, 27.2.1 |
| Go modules | franz-go 1.22.5; indirect: kmsg 1.15.3, compress 1.20.5, lz4 4.1.34 |
| Rust crates | rdkafka 0.40.0, rdkafka-sys 4.11.1+2.16.0, clickhouse 0.15.3, tokio 1.55.1, serde 1.0.230, serde_json 1.0.157 |

| Image (arm64) | Index digest | Platform digest |
|---|---|---|
| `apache/kafka:4.3.2` | `852a0d49fc4e656b022e7f23785411802c9a088c78a7c5e39f33969de9c227a7` | `46381c24a695b004d4f0a3a1ca7e5f5de20b3e406b95ab31c05d33327f21339e` |
| `clickhouse/clickhouse-server:26.8.82.12` | `1cf4380210465e50a15a8d1be981f4e2e218565e26969b16adac0f93e15c5dc0` | `44c98186708bc6cfbc4c817d7d2fe304838827a50619b77d55fd3b6213840c99` |

| Lock file | SHA-256 |
|---|---|
| `ingest/Cargo.lock` | `bc0e0078a30137006aa68fd42022bdffbc77339cf7dcad22137973e0fca9c649` |
| `simulator/go.sum` | `17d032632f33388f302405b0daccbdb8d01db1c2ad67ea6f2c00a0a4b60d68c9` |
| `engine/Cargo.lock`, unchanged | `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3` |

- Every pin is the approved one; no fallback was needed. librdkafka builds without `cmake` or `pkg-config` (R2).
- **Advisories (R8):** the OSV database lists none for the 121 locked Go and Rust packages. It was asked by package name, so C code inside `rdkafka-sys` is covered only if an advisory names that crate.

## 4. Resource use

Sampled about every two seconds during the whole suite. These are **small inputs**, so they say little about the targets in AC17.

| | Highest seen | Limit |
|---|---|---|
| Kafka memory | 647 MiB | 1 GiB |
| ClickHouse memory | 536 MiB | 3 GiB |
| `np-ingest` memory | 7 MiB | 256 MiB target |
| Kafka volume, at the end | 1 MiB | 5 GiB together |
| ClickHouse volume, at the end | 246 MiB, mostly its own system logs | |

Both ports listen on 127.0.0.1 only. Containers of other projects were not started, stopped or changed.

## 5. Choices made during implementation

Nothing here changes a rule of the specification.

1. **The metrics SQL needed no correction** (R1).
2. **A third time limit.** The ClickHouse client first asks the server for the table's columns, and its two timeouts do not cover that question. It now has 10 seconds as well.
3. **The producer gives up after 30 seconds** without an acknowledgement. franz-go would otherwise retry for ever. A cancelled record may still arrive, which is the "duplicates at most" case in section 6.7.
4. **Session timeout of 10 seconds,** so that a killed consumer's partitions are free again sooner than after the default 45.
5. **R4 is confirmed:** Kafka refuses `init-group` and the reset command while the group has a member.

## 6. Known limits at this gate

- **A ClickHouse outage longer than 5 minutes** gets the consumer removed from its group. By design it then rejoins and repeats work. This path was not tested.
- **Ctrl-C is a crash.** It is safe, but there is no clean shutdown, and the next consumer waits up to 10 seconds.
- **No health log yet:** only events such as "assigned", "stored" and "insert_retry".
- **Partial rebalances** are covered by unit tests only. No test runs two consumers.
- **The limit in the M1 validator stays (R7):** both sides of each comparison use it, so M2 cannot find a fault in it.

**Not tested, by plan:** AC2, AC7 to AC11, AC13, the restart part of AC16, AC17 and AC18. That covers 100,000-record runs, memory under load, backpressure, rebalances, shutdown, lost offsets and broker restarts.

## 7. Records

- Pull requests: #12 (specification) and #13 (Phases 1 to 3, built on #12). Both are drafts.
- Linear: M2-A XIA-149, M2-B XIA-151, M2-C XIA-152, M2-D XIA-153, M2-E XIA-154; processed topic XIA-150.
- Learning notes: `docs/learning/m2-notes.md`.
