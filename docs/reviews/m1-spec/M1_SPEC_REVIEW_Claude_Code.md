# NetworkPulse M1: Independent Specification and Verification Plan Review

## 1. Review metadata

| Item | Value |
|---|---|
| Reviewer / model | Claude Code / Claude Opus 5.6 (`claude-opus-5-6`) |
| Date | 2026-12-29 |
| Governing issue | XIA-143 |
| Scope | Pre-implementation review of the M1 contract and its verification plan |
| Git revision | None; not yet a Git repository |

**Fingerprints:** all six files match XIA-142.

| File | Cited as | SHA-256 |
|---|---|---|
| `docs/specs/m1-telemetry-core.md` | S | `6b0fcad9a24f514b1941331737bb82298ace533e6ba793dc13ef01a860f33dbd` |
| `docs/specs/m1-verification-plan.md` | V | `e385a6caf761b6b031938d44bd7d4955950af9c53b85ccb708247569c01710ef` |
| `docs/M0_ADRs_v0.3.md` | A | `00b6be3a20406739d532df92c5e026e477770ed60374e1beec2ee98010b9db85` |
| `docs/NetworkPulse_Master_Plan_v0.3.md` | P | `8c6811b22af3fdcb5b829ecb0ea5e006906288c0060d12583ef45fe4a52209d9` |
| `docs/M0_THREAT_MODEL.md` | T | `e93aff93abef3a80e7273427ffba503dd8ecb72eed3f503d74555b1514042169` |
| `AGENTS.md` | G | `f29fc580858bdea6eaa2a8321e3b29959dc21892a2d08ddbe110b43943bfbdb8` |

Citations are letter plus line number, such as S27. Test IDs keep their own form, such as "test V05".

**Severity used here:** XIA-143 does not define its levels, so I applied these.
- **P0:** the approved semantics are wrong or contradictory.
- **P1:** two compliant implementers would disagree, or a mandatory test cannot be run. Fix before freezing the spec.
- **P2:** a clarification or small correction.

**Independence and limits:** I saw peer report filenames in a listing but opened none, and I read no Linear comments. I ran small Go 1.27.5 and Python probes outside the repository. Rust behavior comes from `serde_json` source and was not executed.

---

## 2. Executive verdict

# APPROVED WITH CHANGES

**No P0 findings.** The core semantics are correct and testable: identity, hashing, conflict handling, window attribution, arithmetic and percentiles.

**Six P1 findings** should be fixed before the spec is frozen. They concern the edges: the exact shape of the manifest and output, a few classification rules, generator inputs, and missing tests. All can be fixed by editing text, without reopening any approved decision.

**Is the spec ready to authorize implementation planning?** Yes, once the P1 amendments are made. Without them, the Rust core and the Python oracle could both follow the spec and still be unable to read the same manifest or compare results.

---

## 3. Specification correctness and completeness

The core semantics are correct. The gaps are in the exact interfaces around them.

I recomputed the supplied vectors and arithmetic first, then assessed each XIA-143 area.

### Hash vectors
I computed each digest from the exact text in the plan with Python and with OpenSSL.

| Vector | Result |
|---|---|
| Vector 1 ID `16c692ae…61bb87` | Match in both |
| Vector 1 payload `3a6153c3…df44b1` | Match in both |
| Vector 2 ID `b67bdbfa…9a6500` | Match in both |
| Vector 2 payload `4c6ed7fc…6e43d60` | Match in both |

Field order and count agree with S30.

### Arithmetic

| Check | Result |
|---|---|
| Worked fixture: 330 bytes, 100 sent, 10 lost, latency sum 50 | Correct |
| 2 × and 3 × `i64::MAX` | 18446744073709551614 and 27670116110564327421: correct |
| D ending 12:01:00 in the 12:00 bucket, E in the 12:01 bucket | Correct |
| B with zero loss gives 1/100 | Correct |

**Ranks from `(p*n+99)//100`:**

| n | 1 | 19 | 20 | 21 | 99 | 100 | 101 |
|---|---|---|---|---|---|---|---|
| p95 rank | 1 | 19 | 19 | 20 | 95 | 95 | 96 |
| p99 rank | 1 | 19 | 20 | 21 | 99 | 99 | 100 |

### Completeness by review area

| XIA-143 area | Result | Open items |
|---|---|---|
| Wire grammar, limits and precedence | Mostly sufficient | M1-03 |
| Identity and hash vectors | **Sufficient** | M1-08 (examples only) |
| Manifest grammar and reproducibility | Not yet sufficient | M1-01, M1-04, M1-05 |
| Reconciliation and EOF closure | **Sufficient** | Output shape in M1-02 |
| Global conflict, fail closed | **Sufficient** | Extra tests in M1-06 |
| Buckets, weighted math, nulls, percentiles | **Sufficient** | Null encoding in M1-02; M1-07 |
| Independent oracle and mutation tests | Sound design | M1-04 vectors; Python warning in M1-03 |
| Resource and security assumptions | Sufficient for M1 | M1-09, manifest limit in M1-11 |
| Consistency with ADRs | Good | M1-10 |
| Learning scope | Feasible, tight | M1-12 |

**My Round 2 findings:** conflict handling and interval attribution are now fully resolved in design. Parser strictness and classification order are largely resolved, with the remaining cases in M1-03.

**Keep unchanged:** interval-start attribution, null aggregates for uncertified data, two-phase conflict detection, raw line hashes, the separate oracle session, and the ban on Kafka, databases and async in M1.

---

## 4. Verification plan assessment

**Overall:** the approach is sound, but the P0 matrix is not yet complete.

**Strengths**
- The oracle author works in a separate session and never sees production code (V4).
- Expected outputs are hand-derived and frozen before the implementation is evaluated (V4).
- Mutation tests target the likeliest mistakes: averaged ratios, rank errors, last-write-wins and count-only checks (V22).
- Passing a negative test is kept separate from certifying its data (V15).

**Weaknesses**

| Area | Assessment | Finding |
|---|---|---|
| Coverage of spec rules | Dataset mismatch, manifest validation and several boundary cases have no test | M1-06 |
| Test V01 | Requires a rejection that no component can perform | M1-05 |
| Test V16 | Arithmetic overflow cannot be reached through valid input | M1-09 |
| Generator checking | No approved vectors, so the generator could end up defining its own golden output | M1-04 |
| Comparing Rust with the oracle | No shared result format | M1-02 |
| Oracle reliability | Python's default JSON parser is more permissive than the contract | M1-03 |
| Worked examples | Vector 2 and fixture event B can collide | M1-08 |

**Could the plan catch a wrong implementation?** For metric arithmetic, conflicts and window attribution, yes. For dataset and manifest checks, not yet: an implementation that skipped both would pass the current matrix.

---

## 5. Findings

### P1: Fix before freezing the spec

#### M1-01: The manifest schema is not exact enough to share
- **References:** S33, S37
- **Evidence:** S33 says "exact field schemas approved in this spec", but gives names without complete types or allowed values. Decoding is strict, and any failure is a `run_error`, so a small difference rejects the whole run.

| Unclear point | Two valid readings |
|---|---|
| Integers in `business_content` | JSON numbers ("same as wire") or decimal strings |
| `manifest_version` | Number `1` or string `"1"` |
| `profile`, `mode`, `generator_version` | No allowed values given |
| `window_end` | Exclusive or inclusive |
| `window_start == window_end` | Zero windows or an error |

- **Counterexample 1:** the window range is 12:00–12:01, and a valid record's interval starts exactly at 12:01. If the end is inclusive, the record is in range but no enumerated bucket contains it.
- **Counterexample 2:** `business_content` says 100 bytes, but its `payload_hash` was computed for 120. This could be a manifest error (`run_error`) or a content mismatch (`incomplete`).
- **Minimal correction:** add a field table and these rules:
  > `business_content` integers are JSON numbers as on the wire. `manifest_version` is the number 1. All other manifest integers are canonical decimal strings. The range is `[window_start, window_end)` with `window_start < window_end`.
  >
  > Before reading input, verify that every `event_id` and `payload_hash` matches its content, every `dataset_id` matches, indices are contiguous, expected intervals are in range, and there is exactly one planned VALID attempt per logical entry. Any failure is `run_error`.
- **Verification:** one valid manifest, plus one negative fixture per rule.

#### M1-02: The output contract is undefined
- **References:** S35, S37, S41; V4
- **Evidence:** the oracle and Rust output must be compared exactly, but the spec defines no field names, no diagnostic structure and no process exit behavior.
- **Counterexample:** with zero packets sent, "null if denominator zero" could mean `"loss": null` or `"loss": {"num":"0","den":"0"}`. Both follow S41.
- **Also undefined:** whether `run_error` produces JSON, what the snapshot pair contains if the manifest cannot be read, and whether a deliberate conflict test exits with zero.
- **Minimal correction:** define one result object. For the worked fixture:

```json
{
  "result_version": 1,
  "status": "complete",
  "certified": true,
  "input_sha256": "<hex>",
  "manifest_sha256": "<hex>",
  "error": null,
  "diagnostics": {
    "attempts": {"valid": "3", "duplicate": "1", "conflict": "0", "invalid": "0"},
    "attempt_mismatches": [], "missing_ids": [], "unexpected_ids": [],
    "content_mismatches": [], "conflicts": [], "out_of_range_ids": []
  },
  "aggregates": [{
    "window_start": "2026-01-01T12:00:00.000000Z",
    "observation_count": "3", "bytes_sum": "330",
    "packets_sent_sum": "100", "packets_lost_sum": "10",
    "loss": {"num": "10", "den": "100"},
    "latency_mean_us": {"num": "50", "den": "2"},
    "sample_count": "2", "p95_us": "40", "p99_us": "40"
  }]
}
```

  Whole ratio objects are null when the denominator is zero. Suggested exit codes: 0 for complete, 2 for conflicted, 3 for incomplete, 4 for run error. The test runner, not the CLI, decides whether a negative fixture passed.
- **Verification:** compare parsed Rust and oracle results field by field for every status.

#### M1-03: Some inputs fit two rejection reasons
- **References:** S12, S27; test V03
- **Evidence:** the precedence order is good, but the categories overlap, and common parsers behave differently.

| Input | Possible reasons | Observed behavior | Recommended |
|---|---|---|---|
| `"schema_version": 1.0` or `"1"` | SCHEMA_VERSION or FIELD_SHAPE | Not parser-dependent | SCHEMA_VERSION for anything except the token `1` |
| `9223372036854775808` | DOMAIN_RANGE or FIELD_SHAPE | A typed `i64` parse fails as a type error | DOMAIN_RANGE |
| A 400-digit integer | DOMAIN_RANGE or INVALID_JSON | `serde_json` can report "number out of range" as a **syntax** error | DOMAIN_RANGE |
| `"region": "\ud800"` | INVALID_JSON or DOMAIN_RANGE | Go replaces it, Python keeps it, `serde_json` can reject it | INVALID_JSON |
| 200 nested arrays as a value | FIELD_SHAPE or INVALID_JSON | Go and Python accept; `serde_json` stops at 128 levels | INVALID_JSON above a stated depth |
| Duplicate key inside a nested object | DUPLICATE_KEY or FIELD_SHAPE | Not specified | DUPLICATE_KEY at any depth |

- **Clearest counterexample:** `{"\ud800":1,"\ud801":2}` has two different keys, but Go turned both into the same replacement character. A Go checker would report a duplicate where Rust reports invalid JSON.
- **Sources:** [`serde_json` parser](https://github.com/serde-rs/json/blob/master/src/de.rs), [its error categories](https://github.com/serde-rs/json/blob/master/src/error.rs), and [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.txt), which calls unpaired-surrogate behavior unpredictable and allows depth limits.
- **Minimal correction:** add the last column to S27. Set maximum nesting depth to 32, counting the record object as 1.
- **Oracle warning:** in my probes, Python's `json.loads` accepted `NaN`, and accepted a BOM and UTF-16 when given bytes. The oracle must decode strict UTF-8 first and reject non-standard constants.
- **Verification:** every row above becomes a shared negative fixture.

#### M1-04: The generator contract is missing inputs and checkable values
- **References:** S9, S33; V4, test V01
- **Evidence:**
  - S9 requires byte-identical replay, but does not define JSON field order, spacing, line ending, final newline or whether `ingested_at` is written.
  - The manifest needs `window_us`, `window_start` and `window_end`, but the generator inputs do not include them.
  - V4 calls for checking the generator against approved examples, but none are supplied for `np-gen-v1`.
- **Failure mechanism:** if the first generator run creates its own golden file, the test proves only that the generator repeats itself.
- **Minimal correction:**
  > Generated records are compact JSON in the wire-table field order, omit `ingested_at`, and end with LF, including the last. Window duration, start and end are explicit generator inputs, recorded in the manifest. Nodes are ordered by numeric index.
- **Numeric ordering matters:** as text, `node-10000` sorts before `node-2000`.
- **Candidate vectors** for seed 42, `node-0001`. I computed these with Python only, taking the S9 field names literally:

| source_seq | bytes_delta | packets_sent | packets_lost | latency_us |
|---|---|---|---|---|
| 0 | 71924 | 957 | 693 | null |
| 1 | 730614 | 643 | 507 | null |
| 2 | 672766 | 806 | 433 | 901333 |

- **Verification:** the generator must reproduce approved vectors that were computed outside Go, plus one complete golden line with its hash.

#### M1-05: Test V01 requires a check that nothing can perform
- **References:** S9; test V01
- **Evidence:** V01 expects reuse of a dataset ID with a changed configuration to be "rejected by manifest discipline". Each run is offline and sees one manifest, so no component knows about earlier datasets.
- **Counterexample:** run `ds-001` with seed 1, then with seed 2 in another directory. Each snapshot is internally correct and certifies.
- **Options:**

| Option | Trade-off |
|---|---|
| **Small committed registry** mapping dataset ID to configuration hash (recommended) | Simple and testable; covers registered datasets only |
| Configuration hash inside `dataset_id` | Strongest; makes IDs less readable and changes current examples |
| Documented convention only | Simplest; V01 must drop the claim |

- **Minimal correction:** the generator refuses a registered ID whose configuration hash differs. State that unregistered reuse is not detected.
- **Verification:** the second run above exits with an error and writes no files.

#### M1-06: The P0 matrix misses required behavior
- **References:** V5–24
- **Evidence:** I compared each rule in the spec with the matrix.

| Missing scenario | Rule | Expected result |
|---|---|---|
| Fully valid record from another dataset | S27 | `DATASET_MISMATCH`; no test mentions this reason |
| Malformed or self-contradictory manifest | S33 | `run_error`, no aggregates |
| Valid A plus a copy of A with `lost > sent` | S27, S35 | Copy is INVALID, not a conflict; complete if planned |
| Attempts A, A and changed A′ | S35 | All three CONFLICT |
| One record breaking two rules, for each adjacent pair of reasons | S27 | The earlier reason only |
| 65,536 content bytes followed by CRLF | S12 | Accepted; the CR does not count |
| Unterminated last record ending in CR | S12 | CR stays in the raw hash; record is valid |
| LF file converted to CRLF, same manifest | S33, S37 | Line hashes match, file hash differs, so incomplete |
| Same key order, different `ingested_at` | S30 | Different raw hashes, equivalent duplicate |

- **Why these matter:** an implementation that never checks the dataset, or that ignores manifest errors, would pass the current matrix.
- **Minimal correction:** extend tests V03, V04, V06 and V08, and add **V18: manifest validation**.
- **Verification:** remove each check in turn as a mutant and confirm that a test fails.

### P2: Clarifications and small corrections

#### M1-07: The last supported minute cannot be certified with one-minute windows
- **References:** S12, S33; test V05
- **Counterexample:** a record ending at the allowed maximum, `2099-12-31T23:59:59.999999Z`, needs a one-minute window ending at `2100-01-01T00:00:00.000000Z`. That is outside the timestamp range.
- **Correction:** allow that single value for `window_end` only. Also state that windows cannot start before 2000. With a 7-second window, the first aligned start would be 1999-12-31T23:59:55Z, so a few early records are unsupported at that size.
- **Verification:** certify a one-minute window ending at `2100-01-01T00:00:00.000000Z`. Reject any later `window_end`, and any `window_start` before 2000.

#### M1-08: Published examples can conflict with each other
- **References:** V27, V42–44
- **Counterexample:** vector 2 is sequence 1, ending 12:00:20, with 100 bytes. Fixture event B also ends 12:00:20 and would naturally be sequence 1, with 200 bytes. If the fixture uses `ds-001` and `node-A`, they share an ID with different content: a conflict.
- **Correction:** give the worked fixture an explicit `dataset_id`, node and sequence numbers. Give the "B lost = 0" variant its own dataset ID, as S9 requires.
- **Verification:** load all published examples together and confirm that no two share an `event_id` with different content.

#### M1-09: The arithmetic overflow test cannot be reached through input
- **References:** S37, S41; test V16
- **Evidence:** 100,000 records of `i64::MAX` need 80 bits. An `i128` holds 127.
- **Correction:** keep checked arithmetic, but test the accumulator directly as a unit starting near `i128::MAX`. Test limits end to end through the attempt, byte and window caps.
- **Verification:** the accumulator unit test returns an error at the limit, and each input cap returns `run_error` with no aggregates.

#### M1-10: ADR-003 and the spec describe different manifests
- **References:** A55; S3, S33
- **Evidence:** A55 lists expected validity, expected bucket and duplicate/conflict/invalid counts. S33 has none of these and rejects unknown fields. S3 says to stop on any inconsistency.
- **Correction:** state in ADR-003 that these values are derived from `expected_attempts` and the window definition, not stored.
- **Verification:** validate the approved example manifest against the final field list, then derive each ADR-003 value from it.

#### M1-11: Smaller ambiguities
- **S33:** a deliberate conflict fixture "may" omit the conflicted ID. Use **must**, so diagnostics are predictable.
- **S9:** say whether the 256 MiB cap includes the manifest. I estimate about 76 MiB of manifest at 100,000 attempts, so it needs its own limit.
- **S9:** state how a now-relative run is replayed, for example by passing its recorded base as a fixed base.
- **Verification:** a conflict fixture that lists the conflicted ID as expected is rejected; an oversized manifest is rejected; replaying a now-relative run from its recorded base gives identical input bytes.

#### M1-12: M1 effort looks underestimated
- **References:** P54, P59
- **Assessment (judgment):** M1 includes strict parsing across three languages, a manifest reconciler, an oracle, mutation tests and first contact with Rust in 4–5 learning days.
- **Correction:** keep the scope but set two internal checkpoints. **M1a** covers parsing, classification and identity. **M1b** covers snapshots, conflicts and aggregates. Re-estimate after M1a.
- **Verification:** M1a has its own passing tests before M1b starts, and actual learning days are recorded at that point.

---

## 6. Required verification evidence

**Before the spec is frozen**
- [ ] P1 amendments applied and new fingerprints recorded.
- [ ] A complete example manifest and matching result file for the worked fixture.
- [ ] Generator vectors confirmed by a second, non-Go tool.
- [ ] Owner decision on the dataset registry (M1-05).

**Before M1 is accepted**
- [ ] Shared negative fixtures give identical reasons in Rust and the oracle.
- [ ] Rust and oracle results match for all four statuses.
- [ ] Every mutant is caught, including the removed checks from M1-06.
- [ ] The same event set in shuffled order, with a remapped manifest, gives the same aggregates.
- [ ] Peak memory recorded at 100,000 attempts and compared with the 4 GiB guard.
- [ ] The oracle author's session shows no access to Go or Rust code.
- [ ] Owner exercise completed and explained.

**Still empirical, not settled by this review**
- Whether the chosen Rust JSON approach can report every reason in the required order. Default typed decoding probably cannot, so test this first.
- Actual memory use and run time at the caps.
- Real effort for M1.

---

## 7. Implementation readiness recommendation

**Approve the M1 specification after the six P1 amendments.** I recommend checking only the changed text afterwards, not running another full review.

1. Add the manifest and result schemas (M1-01, M1-02).
2. Add the classification rows (M1-03).
3. Complete the generator contract and decide on the registry (M1-04, M1-05).
4. Extend the P0 matrix (M1-06), and fix the P2 wording in the same edit.
5. Record new fingerprints and the Git baseline, then authorize implementation planning.

This review finds the *specification* nearly sufficient. No implementation exists, so nothing here is evidence that any M1 behavior works.

---

## 8. Verification limitations and remaining risks

**Limitations**
- No M1 code exists. This review assesses the documents, not behavior.
- Rust behavior was read from the current `serde_json` source, not run. Recheck it against the pinned version.
- Go and Python behavior was tested only on the small cases described here.
- The generator vectors in M1-04 were computed with Python only and need a second tool.
- The manifest size of about 76 MiB is an estimate from representative records.
- I did not measure local free memory, disk or run time.

**Remaining risks after the amendments**

| Risk | Why it remains | Mitigation |
|---|---|---|
| Shared misreading of the spec | The oracle and the Rust core start from the same text | Hand-worked goldens reviewed by the owner |
| Strict parsing proves harder than expected | Ordered reasons need more than default typed decoding | Try this first, in M1a |
| Goldens edited to match the code | Files can be changed without a trace until Git exists | Git baseline before implementation |
| Dataset ID reuse outside the registry | Offline runs cannot see each other | Document the limit |
| Schedule overrun | New language and strict contract together | Re-estimate after M1a |

---

*Read-only review. No specification, source, Git or Linear data was changed, and no project code was written. This report and its folder were created at the project owner's request. It adds sections 4 and 8 and the P2 verification steps to the version returned in chat; the verdict and findings are unchanged. Temporary probes stayed in a scratch folder outside the repository.*
