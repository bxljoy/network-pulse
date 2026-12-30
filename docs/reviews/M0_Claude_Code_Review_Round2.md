# NetworkPulse M0: Round 2 Independent Design Re-review

## 1. Review metadata and fingerprints

| Item | Value |
|---|---|
| Reviewer / model | Claude Code / Claude Opus 5.6 (`claude-opus-5-6`) |
| Date | 2026-12-29 |
| Scope | Delta review of v0.2 and ADR-001 to ADR-004, per the updated XIA-142 |
| Git revision | None; not a Git repository. No `AGENTS.md`. |

| Document | SHA-256 | Match |
|---|---|---|
| `NetworkPulse_Master_Plan.md` (v0.1) | `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd` | Yes |
| `NetworkPulse_Master_Plan_v0.2.md` | `0dbe0b7cef629bca8ce5eeaadddf6e937dc60ee59aaf885d37b27df2137e75d6` | Yes |
| `M0_ADRs_v0.2.md` | `c28b5f4b3251a5e7255516945e657e62654a6edd4ead221f68ba778b9683049f` | Yes |

Citations: `P` = Master Plan v0.2 line, `A` = ADR document line.

**What I checked**
- I recomputed every worked example, and a sample ID hash with two separate tools.
- I ran small throwaway parsing probes with Go 1.27.5, outside the repository.
- I read the relevant Serde, ClickHouse and PostgreSQL sources or documentation.

**Limitations**
- Rust parser behavior comes from reading source, not from running it.
- No pipeline exists, so "resolved" below means **resolved in design**, never experimentally verified.
- Filenames of the peer reports were visible in a directory listing. I did not open them or read any Linear comments.

## 2. Executive summary

v0.2 is a substantial improvement. Event identity is precise enough to reproduce, the first metrics are well chosen, and reconciliation now compares IDs and content. All of the arithmetic in ADR-002 is correct.

Two decisions still need a small amendment, because M1's golden outputs would encode them:

1. **Conflicts:** the ADRs say a conflict blocks certification, but not what the aggregates return or how far the failure spreads.
2. **Window attribution:** the rule is unambiguous, but it puts intervals that align exactly with a bucket into the *next* bucket.

Neither affects the architecture. The remaining points belong in the M1 specification.

## 3. Verdict

# APPROVED WITH CHANGES

M0 can be approved once R2-01 and R2-02 are decided in the ADRs and the M0 deliverables named in the plan itself exist (§6). I see no need for a third full review round; checking those edits should be enough.

## 4. Finding resolution matrix

| Finding | Resolution Status | Evidence | Remaining Risk | Required Action |
|---|---|---|---|---|
| **C01** Identity and conflicts | PARTIALLY RESOLVED | Source-assigned ID, exact preimage and restricted alphabet (A8). Business equality and content hash (A26). FINAL cannot detect conflicts (A29). | Aggregate output and certification scope under conflict are undefined | R2-01 |
| **C02** Metric semantics | PARTIALLY RESOLVED | Integer bounds (A19–21), weighted ratios, nearest-rank (A41), widened sums (A45). All examples recomputed correctly. | Aligned intervals land one bucket late | R2-02 |
| **C03** Time, oracle, reconciliation | RESOLVED IN DESIGN | Two time modes, two-way ID and value comparison, separate reference, mutation tests (A54–57) | Manifest cannot yet key a malformed line that has no ID | R2-04, in the M1 spec |
| **C07** Sequencing and schedule | RESOLVED IN DESIGN | M2a/M2b split, M4a/M4b split, correctness protected over schedule (P10, P54) | Upper estimate exceeds six five-day weeks | R2-05, planning note |

**ADR and plan consistency:** good overall. Two wording mismatches are listed in R2-06.

## 5. New severity-ranked findings

There are no BLOCKING findings. The HIGH findings are conditions of approval.

### R2-01 (HIGH): Conflict results and certification scope are undefined
- **Affected:** ADR-001 A26, A29; ADR-002 A42, A47; ADR-003 A55; P40 / M0, M1
- **Problem 1, aggregates.** ADR-001 says "no arbitrary winner" but not what is returned instead.
  - *Counterexample:* event A arrives with 100 bytes and again with 120. B has 200 and C has 30. Compliant implementations could return **230** (exclude A), **330**, **350**, **450** (count both) or null.
- **Problem 2, scope.** A26 and P40 fail the whole *dataset*. A55 certifies a "closed dataset/window".
  - *Counterexample:* a conflict occurs in window 1. Is window 9 certifiable? A26 suggests no; A55 can be read as yes.
- **Problem 3, moved timestamps.** The same ID arrives with `observed_at` in window 1 and then in window 2. Storage sorted by `observed_at` keeps both rows, so both windows are affected. Every ID expected in window 2 is still present, so an ID-only coverage check would wrongly pass it.
- **Impact:** M1 must test conflicts (P59), but the expected output cannot be written.
- **Recommended amendment:**
  > All versions of a conflicted ID are excluded from observed aggregates and reported in `conflicted_id_count`. Every window touched by any version is `incomplete`. Any unresolved conflict makes the entire dataset uncertified. A detected conflict takes precedence over `unknown` coverage.
- **Verification:** the first example returns 230 bytes, one conflicted ID and no certification, in either arrival order. The moved-timestamp case marks both windows incomplete.
- **Confidence:** High.

### R2-02 (HIGH): Aligned intervals are attributed to the wrong-looking bucket
- **Affected:** ADR-002 A34, A47; P42 / M0, M1
- **Problem:** records cover `(start, observed_at]`, while buckets are `[start, end)`. The two boundary conventions oppose each other.
- **Counterexample:** a record covering 12:00:00–12:01:00 has `observed_at = 12:01:00`. All of its traffic goes to the 12:01 bucket, with which it shares no positive duration.
- **Computed effect:** for 24 clock-aligned hourly records in one day, **0 of 24** land in the hour they describe, and only 23 land on the correct day.
- **Why it matters:** the current text describes only intervals that *cross* a boundary. Round-minute reporting is the most natural generator setting, so dashboards and the M3 API would be consistently one bucket late. Totals would still reconcile, so no test would flag it.
- **Options:**

| Option | Effect |
|---|---|
| **Attribute by interval start**, with records covering `[observed_at − interval_us, observed_at)` (recommended) | Aligned records land correctly; standard buckets stay |
| Use `(start, end]` buckets | Also correct, but unusual and awkward with SQL time functions |
| Keep the current rule | Valid if accepted explicitly and documented in the API |

- **Consequences of the recommended option:**
  - It still does not split intervals that cross a boundary.
  - The latency sample would follow the same rule as its record.
  - With 10-second intervals, A, B and C stay in their current window.
  - Event D at 12:01:00 would move into the 12:00 bucket, so that example must change.
- **Verification:** add a golden case where the interval equals the bucket.
- **Confidence:** High on the behavior. The choice is the owner's.

### R2-03 (MEDIUM): Go and Rust defaults disagree about valid input
- **Affected:** ADR-001 A10–24 / M1 specification
- **Problem:** the contract is mostly strict enough, but default parsers do not enforce it, and some cases are not specified.

| Input | Go (executed) | Rust (from source) | Contract |
|---|---|---|---|
| `"bytes_delta": -0` | Accepted as 0 | [`serde_json` parses `-0` as a float](https://github.com/serde-rs/json/blob/master/src/de.rs), so a derived integer field should reject it | Not explicit |
| `latency_us` missing | Accepted as null | [Serde fills a missing `Option` with `None`](https://github.com/serde-rs/serde/blob/master/serde/src/private/de.rs) | Must be rejected |
| Duplicate key | Last value wins | Derived structs normally reject | Must be rejected |
| `BYTES_DELTA` | Matches the field | Case-sensitive | Must be rejected as unknown |
| Timestamp `...00,000000Z` | Accepted | Depends on the parser | Must be rejected |
| Timestamp `23:59:60` | Rejected | [`chrono` can represent leap seconds](https://docs.rs/chrono/latest/chrono/naive/struct.NaiveTime.html) | Not explicit |

- **Impact:** the Rust engine and a Go reference could classify the same line differently. A missing `latency_us` could silently pass in both.
- **Remediation:** freeze the timestamp as `YYYY-MM-DDTHH:MM:SS.ffffffZ`, uppercase `T` and `Z`, seconds 00–59. Reject `-0`. State whether `ingested_at: null` is allowed. State how blank lines, CRLF and exactly 64 KiB are handled.
- **Verification:** both languages run one shared accept/reject file containing every row above.
- **Confidence:** High for Go, medium-high for Rust until executed.

### R2-04 (MEDIUM): Invalid records need a key and a classification order
- **Affected:** ADR-001 A24–26; ADR-003 A55 / M1 specification
- **Problem 1:** the manifest is organized by logical ID, but a malformed line may have none. M1 is offline, so Kafka offsets do not exist either.
- **Problem 2:** a line can break several rules, and rule order is undefined.
  - *Counterexample:* valid event A is followed by a copy of A with `lost > sent`. It could be classified as **invalid** (A stays certifiable) or as a **conflict** (the dataset fails).
- **Remediation:**
  - Give every planned delivery a `delivery_index`, and list its expected class and reason in the manifest.
  - Fix the order: size → JSON syntax → schema version → fields and types → ranges → identity → duplicate or conflict.
  - Only fully valid records take part in duplicate and conflict checks.
- **Verification:** a line with two faults yields one predetermined reason in both implementations.
- **Confidence:** High.

### R2-05 (LOW): Schedule and Tokio placement need small clarifications
- **Affected:** P35, P54, P60–61; ADR-004 / M1, M2a
- **Evidence:**
  - The 25–33 day sum is correct, but six five-day weeks provide 30 days. The plan does allow extension, so this is a visibility issue.
  - M1 now also carries the manifest, a separate reference, mutation tests and conflict handling. It is the milestone most likely to overrun.
  - Tokio is listed under M2b, yet ClickHouse's [Rust client](https://github.com/ClickHouse/clickhouse-rs) is built on Tokio, so M2a will probably need it.
- **Remediation:** re-estimate after M1 using actual hours. State that M2a uses a minimal, sequential Tokio runtime, while M2b teaches tasks, channels and cancellation.
- **Confidence:** High on the facts, medium on the overrun risk.

### R2-06 (LOW): Wording mismatches
- P41 calls the latency sample "optional"; A21 makes it "required nullable". Use the ADR wording.
- A26 calls the payload hash "versioned", but its preimage has no format tag, unlike `np-id-v1`. Add `np-payload-v1|` and state that output is lower-case hex.
- P58 requires the M1 spec within M0; P86 approves it separately. State whether M0 can close before the M1 spec is approved.
- "Expected bucket" (A55) depends on window duration. Record that duration, or derive the bucket from the timestamp.

### Checks that passed

| Check | Result |
|---|---|
| Bytes, loss, mean for A, B, C | 330, 1/10, 25 µs: correct |
| Loss 1/100 versus a 5% mean of ratios | Correct |
| p95/p99 for two samples, `[10,20,30,40]` and `[1..20]` | 40/40, 40/40, 19/20: correct |
| 2 × `i64::MAX` | 18,446,744,073,709,551,614: correct |
| ID encoding | Unambiguous: the delimiter cannot appear in a field |
| `i128` for sums | Ample: overflow would need about 2^64 maximum-size records |

**Useful evidence for ADR-006.** ClickHouse's [`quantileExact`](https://github.com/ClickHouse/ClickHouse/blob/master/src/AggregateFunctions/QuantileExact.h) selects zero-based index `level × n`. For `[1..20]` at 0.95 that is **20**, while the contract requires **19**. PostgreSQL's [`percentile_disc`](https://www.postgresql.org/docs/current/functions-aggregate.html) definition matches nearest-rank. ADR-002's warning about engine functions (A45) is therefore justified, and M2a needs an explicit rank expression.

## 6. Remaining M0 blockers

**Amendments**
1. Decide R2-01: conflict aggregates and certification scope.
2. Decide R2-02: the attribution rule, or explicitly accept the current one.

**Deliverables the plan assigns to M0 (P58) that I did not find**

3. M1 specification with frozen examples and an oracle plan.
4. A threat model and initial resource budget. §8 gives principles, not a model.
5. A Git baseline and `AGENTS.md`. "Freeze expected outputs" (A55) is hard to enforce without version history.

Items 3–5 are unfinished work, not design defects.

## 7. Decisions that can safely remain deferred

| Decision | Gate |
|---|---|
| ClickHouse DDL, partitioning, conflict storage and `FINAL` cost | ADR-006, before M2 |
| Offset, rebalance, retry and reset configuration | ADR-005, before M2 |
| Processed-topic schema | Before M2b |
| Freshness and live completeness | ADR-007, before M3 |
| Benchmark durability classes | ADR-008, before M4 |
| Counters, availability, histograms, revisions | Separate ADRs, when needed |
| VictoriaMetrics, live Timescale sink, Kubernetes, AI agent | Optional or stretch |

**One hint for ADR-006.** If the sorting key is `(node_id, observed_at, event_id)`, two conflicting rows with the same timestamp will be merged into one and the evidence lost. Including the payload hash in the key, or keeping a separate append-only evidence table, avoids this. The plan already requires the outcome (P49), so the mechanism can wait.

**Keep unchanged:** source-assigned identity, immutable observations, interval deltas, nearest-rank percentiles, two time modes, the M2a/M2b split, and Prometheus first.

## 8. M1 specification prerequisites

- [ ] R2-01 and R2-02 reflected in worked examples, including aligned intervals and conflicts.
- [ ] Exact timestamp grammar, null rules and line handling (R2-03).
- [ ] Classification order, reason codes and `delivery_index` (R2-04).
- [ ] Shared accept/reject file for Go and Rust.
- [ ] Frozen hash vectors, computed by a tool other than either implementation.
- [ ] `dataset_id` tied to seed, base time, generator version and configuration, so changed settings cannot reuse an ID by accident.
- [ ] Generator rule that intervals for one node do not overlap, unless a test does so deliberately. Overlaps count bytes twice under different valid IDs.
- [ ] A named author for the reference who is not the implementing agent. Python is a practical choice, since you know it and it shares no code.
- [ ] Mutants that must fail: averaged ratios, off-by-one rank, inclusive window end, and last-write-wins on conflict.

**Candidate vectors under the current v0.2 rules**

```text
ID preimage:
np-id-v1|ds-001|node-A|interval-v1|0
SHA-256:
16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87

Payload preimage (one line):
1|ds-001|node-A|interval-v1|0|16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87|2026-01-01T12:00:10.000000Z|10000000|region-1|core|100|10|1|10
SHA-256:
5d639248e2d42e5d225d2e0bafa932829b1adbed30d85bd41063f21ab0d98b38

Same payload with latency null (last field "null"):
ba50a65d6d49bec480f16d4d56b7b32ce305556f258e028ffb1e454494393484
```

The ID vector was confirmed with both Python and `shasum`; the payload vectors were computed with Python only. If you adopt the `np-payload-v1|` prefix, the payload hashes will change.

## 9. Final M0 exit recommendation

**Approve M0 after the two amendments and the missing M0 deliverables are complete.** The architecture, phasing and deferrals are sound and should not be reopened.

1. Amend ADR-001 to ADR-003 for R2-01, and ADR-002 for R2-02.
2. Write the M1 specification, including the R2-03 and R2-04 rules.
3. Complete the threat model, resource budget and Git baseline.
4. Confirm the edits against new fingerprints, then record your approval.

This approval would mean the design is ready to build and test. It would not mean that any correctness, recovery or performance behavior has been demonstrated.

---

*Read-only review. No existing project files or Linear data were changed, and nothing was posted; this report was saved afterwards at the project owner's request. Temporary probes and downloaded sources stayed in a scratch folder outside the repository.*
