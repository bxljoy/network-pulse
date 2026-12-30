# NetworkPulse M1: v0.4 Specification Closure Review (S01–S10)

| | |
|---|---|
| Reviewer | Claude Code (Claude Opus 5.6) |
| Date | 2026-12-29 |
| Tracking | XIA-143 (instructions), XIA-142 (fingerprints) |
| Scope | Closure of S01–S10 and new contradictions introduced by v0.4 only |
| Verdict | **APPROVED WITH CHANGES** |

Short names: **Spec** = `docs/specs/m1-telemetry-core-v0.4.md`; **Plan** = `docs/specs/m1-verification-plan-v0.4.md`.

## 1. Summary

- Nine findings are RESOLVED. **S09 is PARTIALLY RESOLVED**.
- There is no P0. There is one P1 (CL-01) and two P2 items (CL-02, CL-03).
- Every generator vector, golden fingerprint and the expected evaluation output reproduced exactly.
- CL-01 is a wording conflict about which error and which hash to report when a cap is exceeded. It never permits a false certification: status is `run_error` and exit is 4 under every reading. It does let two conforming implementations produce different output for a mandatory P0 test, so it should be fixed before the spec is frozen.

## 2. Baseline fingerprints

All nine files match the current v0.4 table in XIA-142.

| Path | Actual SHA-256 | Match |
|---|---|---|
| docs/NetworkPulse_Master_Plan_v0.4.md | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | Yes |
| docs/M0_ADRs_v0.4.md | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | Yes |
| docs/M0_THREAT_MODEL_v0.4.md | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | Yes |
| docs/specs/m1-telemetry-core-v0.4.md | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | Yes |
| docs/specs/m1-verification-plan-v0.4.md | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | Yes |
| AGENTS.md | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | Yes |
| tests/fixtures/golden/golden-gen-v1.jsonl | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Yes |
| tests/fixtures/golden/golden-gen-v1.manifest.json | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Yes |
| tests/fixtures/golden/golden-gen-v1.expected.json | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | Yes |

Root `AGENTS.md` refers to v0.4 throughout; I found no conflicting older rule. I did not check the ZIP bundle hash. No consolidated S01–S10 report was visible in `docs/reviews/` or `docs/reviews/m1-spec/`, so I took each finding's definition from the XIA-143 checklist.

## 3. Closure table

| ID | Disposition | Where resolved | Basis and verification scenario |
|---|---|---|---|
| S01 | **RESOLVED** | Spec §4 | Every key has a type, bound and null rule. Planned-attempt cross-field rules are explicit (one planned VALID per logical ID, lowest index, at least two CONFLICT attempts with no logical entry). Normal and curated profiles are separated. An internally inconsistent manifest is `run_error`; a consistent but inaccurate one is evaluated. Tests: V18, V07. |
| S02 | **RESOLVED** | Spec §6; Plan V08 table | Exact keys, string or number types, null rules, array ordering, four statuses and exit codes 0/2/3/4. The diagnostic sets are defined by set formulas, so overlaps are determinate (section 5). Tests: V02, V08. |
| S03 | **RESOLVED** | Spec §1 last bullet; Plan §1, V01 | The compared tuple is exact. Delivery order and window parameters are excluded. The harness owns the check, and the limit on detecting unknown historical reuse is stated. Test: V01 altered binding. |
| S04 | **RESOLVED** | Spec §5.5; ADR-003; Master Plan §2; Threat Model | Certification is relative to the supplied manifest; acceptance needs external approved fingerprints. I built a consistent replacement pair: it certifies internally, and both of its hashes differ from the approved ones. Test: V01 replaced pair. |
| S05 | **RESOLVED** | Spec §1, §4; Plan §4 | Hash preimage, moduli, key order, sort order and terminators are enough to rebuild both golden files byte for byte. Coverage improvement: CL-02 (P2). Tests: V01 and golden. |
| S06 | **RESOLVED** | Spec §2; Plan V03–V05 | Lexical grammar, decoded duplicates, surrogates, depth 32 and "first applicable reason" are fixed. `1.0` as `schema_version` is SCHEMA_VERSION, `-0` in a count is FIELD_SHAPE, a 400-digit count is DOMAIN_RANGE. Compound examples agree with the ordered list. |
| S07 | **RESOLVED** | Spec §4 boundaries, §5.3–5.4, §6; ADR-002 | The analytical range covers aligned buckets at both event-domain ends (checked, section 4). Start attribution is consistent in Spec, Plan V09, worked events D/E and ADR-002. Planned INVALID can certify; conflict outranks incomplete. Tests: V08, V09, V13. |
| S08 | **RESOLVED** | Plan §2, V14–V16 assertions | V01–V18 are present, nested-window predicates are mathematical, each mutant has a named detector, and overflow is unit-injected with a correct 80-bit reachability bound. |
| S09 | **PARTIALLY RESOLVED** | Spec §4 resource paragraph, §5.1–5.2, §6; Plan V16 | All caps are stated and agree across Spec, Plan and Threat Model; no path certifies a partial result. The cap/error precedence and the hash reported after a cap abort are not determinate: **CL-01 (P1)**. |
| S10 | **RESOLVED** | Spec §7; Plan §5; ADR-004; Master Plan §6 | M1-A to M1-D are internal checkpoints with evidence, owner exercise and re-estimate after M1-B. No future infrastructure was added. |

## 4. Independent recomputation

I wrote a scratch Python script from the contract text, outside the repository. Hashes and generator integers were repeated with OpenSSL and `bc`. No NetworkPulse Go, Rust or oracle code exists, so none was run.

**Generator integers** (`node-0001`; Python and OpenSSL/`bc` agree, and match the Plan):

| Seed | Seq | Bytes | Sent | Lost | Presence mod 5 | Latency value | Output |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | 633407 | 344 | 278 | 4 | 537697 | 537697 |
| 42 | 0 | 71924 | 957 | **693** | 0 | **534224** | null |
| 42 | 1 | 730614 | 643 | 507 | 0 | 511982 | null |
| 42 | 2 | 672766 | 806 | 433 | 3 | 901333 | 901333 |

The corrected seed 42, seq 0 values (lost 693, unused latency 534224) are right.

**Golden digests** (Python and OpenSSL agree):

| Item | SHA-256 | Match |
|---|---|---|
| Raw line, no LF | `ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90` | Yes |
| Input, with LF | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Yes |
| Manifest, with LF | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Yes |
| Event ID | `c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863` | Yes |
| Business payload | `91fb4d114d9eae211ae95a04c0b6bee0d52a698d14442f8e70b2cb4571c59517` | Yes |

**Other checks, all passed:**

- The input and manifest, rebuilt from configuration alone, are byte-identical to the fixtures. Both are ASCII with one final LF.
- The three JSON blocks in Plan §4 are byte-identical to the fixture files.
- My evaluation of the golden pair equals `golden-gen-v1.expected.json`, including leaf types and nulls.
- Both `ds-001` ID and payload vectors reproduce.
- Rank examples for n = 20 and 100, the nested-window example, the two and three i64-maximum sums, and 100000 × (2^63−1) = 922337203685477580700000 (80 bits) are correct.
- For about 100,000 window sizes, including 1 µs and one day, the aligned buckets at both event-domain ends fit the analytical range.
- A 100,000-record normal dataset fits both file caps even with 64-character identifiers: the largest input was 55,378,941 bytes and the largest manifest 97,868,569 bytes, across three grid shapes.

## 5. New-contradiction check

I tested the interactions most likely to conflict. These are determinate and need no change:

- A same-ID conflict plus a wrong input hash gives `conflicted`. By the set formulas, that ID also appears in `missing_logical_ids` if it was expected.
- An actual out-of-range record gives `incomplete`, and its ID appears in both `unexpected_logical_ids` and `out_of_range_logical_ids`.
- Changing only line whitespace gives `incomplete` with no logical difference.
- A permuted normal dataset is still a legal normal manifest, because §4 does not require attempts to follow grid order.

The only material contradiction I found is CL-01.

## 6. Residual findings

### CL-01 (P1, S09): cap handling allows different normative output

**Location:** Spec §4 "Resource ceilings", §5.1–5.2 and §6; Plan V16 and the paragraph after the V08 table.

**Counterexample A: which reason?** A manifest under 128 MiB is valid JSON, has 100,001 `expected_attempts`, and item 0 lacks `raw_line_sha256`.

- §4 says wrong nested structure is `MANIFEST_INVALID`, and that array lengths are checked "for a structurally readable manifest". Result: `MANIFEST_INVALID`.
- §4 also says a count violation is `RESOURCE_LIMIT`, with `MANIFEST_INVALID` reserved for faults "inside limits", and that limits are checked during streaming. Result: `RESOURCE_LIMIT`.

**Counterexample B: which hash?** The manifest is valid, and the input has 100,001 short valid records (about 36 MB, well under the raw cap).

- An evaluator that aborts at record 100,001 never reaches EOF, so `snapshot.input_sha256` is null.
- An evaluator that keeps hashing to EOF without storing records reports the real hash.
- §6 permits both ("input hash only after EOF"), but Plan V16 requires limit+1 attempts and the Plan compares the available hashes exactly.

**Impact:** a correct Rust evaluator and a correct Python oracle can disagree on a mandatory P0 test. Certification safety is not affected.

**Minimal correction** (add to Spec §4; the owner may choose the opposite rule, provided one is stated):

> Manifest checks run in this order, and the first failure is reported: (1) raw byte cap; (2) syntax, UTF-8 and depth in byte order, where depth above 32 is RESOURCE_LIMIT and any other fault is MANIFEST_INVALID; (3) decoded duplicate keys; (4) if the root is an object, the length of `expected_logical` and `expected_attempts` where each is an array, above 100000 being RESOURCE_LIMIT; (5) all remaining shape and domain checks; (6) window alignment, then window count above 100000 being RESOURCE_LIMIT; (7) remaining semantic checks. `manifest_sha256` is reported for every failure except I/O failure or raw-cap excess. When the input raw cap or attempt cap is exceeded, stop reading immediately; `input_sha256` is null.

**Verification scenario:** add to V16/V18 (a) counterexample A, expecting `RESOURCE_LIMIT` with a non-null manifest hash; (b) counterexample B, expecting `RESOURCE_LIMIT` with a null input hash; (c) a manifest with depth 33 followed by a later syntax error, expecting `RESOURCE_LIMIT`; (d) the same faults in reverse byte order, expecting `MANIFEST_INVALID`.

### CL-02 (P2, S05/S08): the only full golden has one record

**Location:** Plan §4.

The golden's ID order and generation order are trivially the same, its latency is null, and it has one node and one bucket. A generator that leaves `expected_logical` in generation order would pass it. Mandatory test V01 does require exact bytes, so this is a coverage gap in the frozen evidence, not a contract gap.

**Minimal correction:** in M1-A, freeze one small multi-record normal golden before implementation. A suitable candidate is `golden-gen-v2`, seed 42, 2 nodes × 3 observations, 10-second interval, base `2026-01-01T12:00:00.000000Z`, region-1/core, 20-second windows over [12:00:00, 12:00:40). My scratch calculation gives input `e12be06446000746d5371677240abf3aa01611a7001e292551bd4a70b9f443e8` and manifest `d5ea43d8b77d3b4939bd33d89d174f1cd9e92f1ed9e58434d6629cadef59f8bc`. Its sorted ID order differs from its generation order, and both buckets have latency samples. These values come from **one implementation only** (mine); they need independent recomputation before anyone adopts them.

**Verification scenario:** a mutant that skips the `event_id` sort must fail this golden.

### CL-03 (P2, S02): usage errors can collide with exit code 2

**Location:** Spec §6 exit codes; carry into the implementation plan.

Exit 2 means `conflicted`, but common Rust argument parsers, including `clap`, exit 2 by default on a usage error. The Spec already implies exit 4 ("inability to produce valid result"), and the harness also checks the JSON, so this would be caught there.

**Minimal correction:** have the implementation plan state that usage errors exit 4 with no accepted result.

**Verification scenario:** run the CLI with a missing or unknown argument and expect exit 4.

## 7. Limitations

- This review judges whether the specification is sufficient. It is **not runtime evidence**: no generator, evaluator, oracle or harness exists yet.
- My scratch evaluator handles well-formed records only. I checked the lexical and precedence rules by reading and tracing examples, not by running a parser.
- Memory, scratch space and host capacity were not measured, and the Threat Model says they still need local confirmation.
- `clap`'s default exit code is from general knowledge and was not run here.
- I did not open any other reviewer's report. The `closure/` folder was created by someone else during my review; I wrote only this file.

## 8. Final verdict and recommendation

**Verdict: APPROVED WITH CHANGES.** S01–S08 and S10 are RESOLVED. S09 is PARTIALLY RESOLVED.

**Readiness:**

- **Human sign-off:** ready once the CL-01 wording is added, or once the owner explicitly records a choice for both counterexamples. The fix is a short paragraph plus test cases. It does not affect the architecture, the schemas or the existing golden files.
- **M1 implementation planning:** can follow that sign-off and the remaining XIA-142 gates (local Git baseline, resource assumptions, recorded M0 exit). CL-02 and CL-03 can be handled in the plan and M1-A.
- **Further review:** another full round is not needed. Checking the CL-01 text and the new fingerprints is enough.
