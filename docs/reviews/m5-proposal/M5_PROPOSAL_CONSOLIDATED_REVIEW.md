# M5 Proposal — Consolidated Review

**Date:** 2027-01-01 | **Reviewed:** `docs/plans/M5_PROPOSAL.md` draft 0.1, SHA-256 `e34ab7b8f79c7ff8958795475dc0b6e8cd713b4cfec2653b6de6dbadce4bad5a`
**Reviewer:** Antigravity, `gemini-4-neon` at high effort, one fresh read-only thread. No second reviewer.
**Reviewer's verdict:** CHANGES REQUIRED
**Consolidated by:** Claude Code, the author of the proposal
**Status:** the owner accepted the findings with the recommended resolutions on 2027-01-01. They are in revision 0.2; see the self-review at the end.

The reviewer confirmed the reading of ClickHouse's shutdown code and of the logs, and found no danger to offsets, shutdown limits or memory in the instrumentation or in change C1. All five pins exist and fit together.

"Checked" means that I compared the claim with the proposal, the code or published source. Nothing was run.

## Blocking

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| F1 | **The freshness SLO would hide downtime.** `np:fresh:bool` has the labels of `np-api` while data exists, and no labels when it is missing. These are two series, so an average over the first one leaves out every "unknown" minute | Yes, my mistake | `np:stored_age_seconds` becomes `time() - max(np_kafka_stored_through_timestamp_seconds)`, and `np:fresh:bool` becomes `(np:stored_age_seconds <= bool 30) or vector(0)`. Both then have no labels. A rule test covers 20 good and 10 unknown minutes: 66.7% |
| F2 | **API availability is wrong at the edges.** Without traffic the rule gives `NaN`. A status code that first appears with the value 1 is not counted by `rate()`, so one 503 followed by one 200 gives 0% | Mostly. The second example is **wrong**: Prometheus divides by the whole window, not by the time a series exists, so 98% is not reported as 99.7% | Create all documented codes of the four `/v1` routes with 0 at the start, 36 series. Divide by `(... > 0)`, so that no traffic gives no value |
| F3 | **Freshness can claim too much after a fast reset.** If the topic is deleted, created and filled again between two scrapes, no log end goes backwards, and old pairs match the new topic. Two scrapes at once can also look like a reset. Incomplete samples and late commits are not described | Yes. The window is small, but the claim would be false | After each sample, read the topic's ID, which `kadm` provides. If it changed, or a log end fell, delete history and value and skip the sample. One lock around the whole collection. Remember only samples with the status `caught_up` or `behind`. Equal log ends: keep one pair with the newer time. The value never goes back except at a reset |
| F4 | **The proposal contradicts itself.** Section 5.3 moves freshness forward while the consumer is `behind`, as it must under constant load. AC12 calls exactly that a fault. The row about a restart of `np-api` is wrong in the same way | Yes, my mistake | Restart row: "absent until the commits reach the log ends of a scrape after the restart". AC12: "freshness moved on `gap` or `unknown`, or set to the present time on `behind`" |

## Important

| ID | Finding | Checked | Recommended resolution |
|---|---|---|---|
| F5 | **A store can be down with everything green.** An idle consumer does not notice that ClickHouse is away, and no alert covers PostgreSQL. The Pipeline dashboard does not show dependencies | Yes | Add the alert `DependencyDown` (15 s) with a runbook entry, and a dependency row at the top of the Pipeline dashboard |
| F6 | **XIA-163, four gaps.** (1) The conditions for C1 would also hold if the error never came back. (2) Insert durations cannot be read from the unchanged log, which has no times. (3) The two settings would mix, because the isolated runs started from a reset and my 20 runs would not. (4) "No exit" does not show that C1 caught anything | Yes | (1) New condition: at least one 394 or empty 503 is reproduced; otherwise stop and ask. (2) Use `system.query_log`. (3) Reset before each run "alone"; repeat the state of the full suite, with AC9 and both AC10 cases, before the others. (4) In the 30 runs after the change, use the setting that failed most. The log must show the 394 or 503 as `insert_retry`, and the result must equal `np-eval`. If the 30 runs catch none, the fix is not proven |
| F6b | The reviewer wants `make m2-test` once instead of three times, which saves 34 minutes | | **Not recommended.** XIA-163 itself asks for several full runs in a row, and this suite failed three times. The time needs no attention |
| F7 | **Three experiments would not show what they promise.** E2a and E2b collect 12,000 records, but the pause starts at 18,000. A frozen ClickHouse is noticed after about 30 s, and with the alert's delay 60 s are too short. A burst of 100,000 takes 1.7 s and can hide between two scrapes | Yes, with M2's measured times | E2a and E2b use `--queue-records 5000`; E2b freezes for 90 s; the bursts in E10 use `--batch-rows 500`. **My addition:** if C1 is not applied, E2a expects that the consumer may stop with exit code 4, and recovery includes starting it |
| F8 | **Details of the libraries.** Buckets are missing. The Rust library adds `_total` itself and stops a debug build if the name already has it. `rate()` on a gauge gives a notice in Prometheus | Yes, in its source | Insert buckets: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60 s. API buckets: 0.005 to 10 s, including exactly 0.5. Write down the naming rule, the system call at a scrape, and the notice |
| F9 | **Endpoint, tests and wording.** (1) A client that sends one byte at a time can hold the Rust endpoint. (2) It is not said how one unreadable partition is produced. (3) Grafana has two more outside connections that are on by default, and "no attempt" cannot be proven. (4) The 4-hour stop rule and the estimate of 4 to 5 hours are easy to confuse | Yes | (1) One limit of 2 s for the whole connection, `Connection: close`, `Content-Length`, loopback check, port opened before Kafka is joined. (2) Kafka's own tool commits offsets for two partitions only; the third is `no_offset`. (3) Switch off Gravatar and key retrieval. AC10 becomes: starts and shows data on a network **without** outside access. (4) Limits: XIA-163 2 h, experiments 3 h, both with reruns |

## Optional

| ID | Finding | Recommendation |
|---|---|---|
| F10a | Corrections: an insert can hang up to 50 s the first time, 40 s later, for each table; shutdown also pauses, which must not count as backpressure; the isolated logs print "committed", not "stored"; with a third passing full run, the chance figure is about 9%, not 6% | Accept. Gate 3's run may be the same as the preserved one, so the text will say "6 to 9%, a hint only" |
| F10b | Shorter runs: E0 5 instead of 10 minutes, E10 10 instead of 20 | Accept for E0. Keep 20 minutes for E10, the only run close to the 30-minute SLO window |
| F10c | Remove the `nix` library and two gauges | Remove `np_dependency_check_seconds`. Keep the queue capacity, which the fill level needs, and `nix`, because you asked for process resources as metrics |
| F10d | The threat model asks for "auth" on local services. Amendment A4 mentions only M3's token | Accept: a new amendment A5 says that metrics, Prometheus and Grafana have no login, on loopback, with counts of synthetic data |
| F10e | `build/` will pass 2 GiB with the new crates | Already D8. It will be needed in phase 2, not only as a precaution |

## Decisions D1 to D10

The reviewer agrees with D3, D5, D7, D8 and D9 as they are; with D2, D4, D6 and D10 after F6, F3 and F9; and holds D1 until F1 to F9 are settled.

## Not verified by anyone yet

P1 to P6 of section 16, and whether ClickHouse sends an empty 503 from another place in its code.

## Recommendation

The findings change rules, tests and details, not the design. Accept them with the corrections above (F2, F6b, F10a to F10c). I then write revision 0.2, and its changes are checked by me only. A second review round is not needed.

## Self-review of revision 0.2

Done by the author on 2027-01-01, by comparing each accepted resolution with the text. No second independent review, by decision of the owner.

| ID | Where in revision 0.2 |
|---|---|
| F1 | Section 6: rules with `max`, the reason, and a rule test for 66.7% |
| F2 | Section 5.2: nine codes from the start. Section 6: `> 0` |
| F3, F4 | Section 5.3: five steps, table rows for reset and restart; section 4: one lock; AC12 |
| F5 | Section 6: `DependencyDown`; section 7: first row of the Pipeline dashboard |
| F6 | Section 8.3 settings and `query_log`; 8.4 condition 1; 8.6. Three full runs are kept |
| F7 | Section 9: E2a, E2b, E10 |
| F8 | Section 5.2: buckets, names, notice; section 4: system call at a scrape |
| F9 | Section 4: endpoint; AC4 mechanism; section 7 and AC10; section 11 limits |
| F10 | Sections 5.1, 8.1, 9 and A5; `np_dependency_check_seconds` removed |
