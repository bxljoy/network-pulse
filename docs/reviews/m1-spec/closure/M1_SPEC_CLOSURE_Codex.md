# NetworkPulse — M1 v0.4 specification closure review

**Verdict — APPROVED WITH CHANGES**  
**Readiness — Ready for owner disposition and conditional sign-off. Hold M1 planning until the owner completes the sign-off gates.**  
**Closure — 9 RESOLVED, 1 PARTIALLY RESOLVED, 0 UNRESOLVED. No P0 blocker.**

## 1. Review record

| Item | Value |
|---|---|
| Reviewer | OpenAI Codex (GPT-6) |
| Date | 2026-12-29 |
| Scope | [XIA-143](https://linear.app/xiaoleibao/issue/XIA-143), S01–S10 and contradictions introduced by the amendments |
| Baseline | [XIA-142](https://linear.app/xiaoleibao/issue/XIA-142), current v0.4 local file table |
| Root | `/Users/bxl/workspace/network-pulse` |
| Git revision | Unavailable. The local directory is not a Git working tree. |
| Historical evidence | [My original M1 review](../M1_SPEC_REVIEW_Codex.md) and the approved consolidated dispositions in XIA-142 and XIA-143. No separate consolidated report was supplied in the review inputs. |
| Independence | Read the issue descriptions, current local inputs and my own prior report. No peer reports or shared review comments were consulted. |

The three earlier P0 concerns are closed. The manifest now has internal validity rules, the harness checks known namespace bindings against prior evidence, and certification explicitly applies to the supplied snapshot. The remaining change concerns which assertions apply to subcases in the test matrix. The evaluator's behavior is already specified. No architecture decision needs to be reopened.

## 2. Baseline integrity

All nine local files matched the XIA-142 table before substantive review. References below use the aliases and one-based file lines shown here. The nine local files are the review baseline. The distribution ZIP is outside that table.

| Alias | Repository path | Actual SHA-256 | XIA-142 |
|---|---|---|---|
| MP | [docs/NetworkPulse_Master_Plan_v0.4.md](../../../../docs/NetworkPulse_Master_Plan_v0.4.md) | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | Match |
| ADR | [docs/M0_ADRs_v0.4.md](../../../../docs/M0_ADRs_v0.4.md) | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | Match |
| TM | [docs/M0_THREAT_MODEL_v0.4.md](../../../../docs/M0_THREAT_MODEL_v0.4.md) | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | Match |
| SPEC | [docs/specs/m1-telemetry-core-v0.4.md](../../../../docs/specs/m1-telemetry-core-v0.4.md) | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | Match |
| VP | [docs/specs/m1-verification-plan-v0.4.md](../../../../docs/specs/m1-verification-plan-v0.4.md) | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | Match |
| Guidance | [AGENTS.md](../../../../AGENTS.md) | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | Match |
| Input | [tests/fixtures/golden/golden-gen-v1.jsonl](../../../../tests/fixtures/golden/golden-gen-v1.jsonl) | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Match |
| Manifest | [tests/fixtures/golden/golden-gen-v1.manifest.json](../../../../tests/fixtures/golden/golden-gen-v1.manifest.json) | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Match |
| Result | [tests/fixtures/golden/golden-gen-v1.expected.json](../../../../tests/fixtures/golden/golden-gen-v1.expected.json) | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | Match |

## 3. S01–S10 closure

RESOLVED refers to the written contract. The verification scenarios below remain requirements for the future implementation unless explicitly identified as calculations performed in §4.

| ID | Disposition | Evidence and decision | Minimal correction and verification scenario |
|---|---|---|---|
| S01 | **RESOLVED** | SPEC §4 L46–76, ADR-003 L55, VP V18 L28. Exact field types, profiles, grid, embedded identity and payload validation, unique indices, earliest VALID, later DUPLICATE and conflict-only groups are defined. A structurally valid but inaccurate expectation is distinguishable from an internally impossible one. | No change. Reject an embedded hash mismatch or DUPLICATE without VALID as MANIFEST_INVALID before input. For curated data, change expected content and recompute its hash while retaining a valid manifest. The same actual ID with different content and no actual conflict gives incomplete. |
| S02 | **RESOLVED** | SPEC §5 L81–83 and §6 L88–110, VP L47–59. Complete/0, conflicted/2, incomplete/3 and run_error/4 are explicit. Only complete has aggregates. Only run_error suppresses reconciliation. Numeric strings, ratios, missing sides, sorting, nulls and write failure are specified. | No change. Compare expected-only and actual-only indices including 2 and 10 in numeric order. Check sorted conflict hashes, null unavailable file hashes, exit 4 on write failure and rejection of truncated output. |
| S03 | **RESOLVED** | SPEC §1 L9–12, ADR-003 L55, VP V01 L11. A prior approved normal manifest or catalog supplies the exact typed binding. The harness owns historical comparison. Resolved time is fixed, delivery order and analytical windows are excluded. | No change. Replaying a recorded base preserves the binding. Changing only the window requires the appropriate snapshot fingerprint but preserves business identity. Changing a known seed or base fails the binding. No claim is made for unknown history. |
| S04 | **RESOLVED** | MP L32,43, SPEC L79–83, TM L7, VP L6,11,63. Snapshot certification, external fixture acceptance and passing a deliberate negative test have separate meanings. | No change. Supply an internally consistent replacement pair under a frozen original reference. Internal complete/0 can coexist with external rejection. Separately mutate units in both producer output and expectations and require the independent calculation to fail. |
| S05 | **RESOLVED** | SPEC L9–11,44,64–68, VP L69–186 and all three golden files. All four generator rows, the original vectors, raw hashes, canonical bytes and one-record output match independent calculations in §4. | No fixture change. Require exact generated bytes in V01, including numeric node order across 9999/10000, and exact parsed result types in V02. |
| S06 | **RESOLVED** | SPEC §2 L15–41, VP L13–15,30–45. Binary framing, CR at EOF, Unicode, duplicate decoded keys, root depth, large canonical integers and full-record category precedence are explicit. | No change. An invalid escape plus duplicate yields INVALID_JSON. A nested decoded duplicate in an unknown field yields DUPLICATE_KEY. A 400-digit positive magnitude with wrong ID yields DOMAIN_RANGE. Verify identical reasons after key reordering. |
| S07 | **RESOLVED** | SPEC L69–74,79–86, ADR-002 L34, VP L16–18,23,47–59. Expanded analytical bounds, start attribution, planned invalids, inclusion of all valid versions before range checks and global conflict priority agree. | No semantic change. A start in the last minute of 2099 can have an exclusive end in 2100. Expected out-of-range logical content is a manifest error. Actual out-of-range alone gives incomplete. X/X/Y with Y outside gives three CONFLICT attempts, a range diagnostic, null aggregates and exit 2. |
| S08 | **PARTIALLY RESOLVED** | VP V01–V18 L8–28 and L47–67. V14 correctly pools samples and sufficient statistics. V15 maps mutants to detectors. V16 separates injected overflow from reachable limits. V06 still places one aggregate assertion against subcases with different outcomes. | Scope V06 as in §5.1. Make V16's row-level exception explicit as in §5.2. Verify paired positive and negative controls with exact result and exit. |
| S09 | **RESOLVED** | SPEC L15,32–41,76,79,101, TM L9,14, VP L14,26,59,64,190. Limits cover raw input including terminators (256 MiB), raw manifest including whitespace (128 MiB), 100,000 actual attempts, each manifest list and windows, 65,536 content bytes, depth 32, and combined 4 GiB working RSS / 2 GiB scratch. | No limit change. Exercise exact and one-over cases. Depth 33 is INVALID_JSON for an event and RESOURCE_LIMIT for the manifest. Crossing the raw cap while draining aborts without partial certification. Confirm host capacity before runtime tests. |
| S10 | **RESOLVED** | MP L54–59,69–71, ADR-004 L61–64, SPEC L112–113, VP L6,27,189–190. Four internal checkpoints cover independent expectations, generation/parsing, logical analytics and final evidence. Re-estimation follows M1-B. | No change. Retain owner-approved independent expectations at A, actual effort and resources at B, exact reconciliation at C, and mutant evidence, clean rerun, independent review, Go/Rust notes and owner defect correction at D. No future infrastructure is needed. |

## 4. Independent evidence

### Generator arithmetic

I recomputed all 20 SHA-256 field preimages for `node-0001` using the SPEC L10 ASCII pattern without a newline. I checked the first eight bytes with OpenSSL and shasum and applied the unsigned big-endian remainders with exact integer arithmetic, cross-checked with bc. Every cell agrees with VP L89–96.

| Seed | Sequence | Bytes | Sent | Lost | Presence mod 5 | Value mod 1000001 | Emitted latency (µs) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 633407 | 344 | 278 | 4 | 537697 | 537697 |
| 42 | 0 | 71924 | 957 | 693 | 0 | 534224 | `null` |
| 42 | 1 | 730614 | 643 | 507 | 0 | 511982 | `null` |
| 42 | 2 | 672766 | 806 | 433 | 3 | 901333 | 901333 |

For seed 42, sequence 0, the loss prefix `5d10a93316035933` modulo 958 gives **693**. The presence prefix `421b3a957e690ab8` modulo 5 gives **0**. The value prefix `73ac74840c7317ec` modulo 1,000,001 gives **534224**. Only the null sample enters the observation. The unused value does not enter the payload hash or latency totals.

### Identity, payload and canonical bytes

I recomputed each ID first and used the computed ID in the payload preimage. I reconstructed the normal fixture from the declared one-node configuration and the independently calculated measurements. I serialized the ordered compact ASCII business object, hashed the line with and without its terminal LF, and rebuilt the manifest using the derived hashes. The reconstructed JSONL and manifest matched both the local files and VP L104 and L110 byte for byte with the specified terminal LF.

| Computation | Independent SHA-256 | Comparison |
|---|---|---|
| VP L74–77 identity | `16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87` | Match |
| VP L74–77 payload | `3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1` | Match |
| VP L83–86 identity | `b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500` | Match |
| VP L83–86 payload | `4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60` | Match |
| Golden event ID | `c70439bb60e1ff90009752a5ed302cfbca7bdba3816b245aa699abc11612b863` | Match |
| Golden business payload | `91fb4d114d9eae211ae95a04c0b6bee0d52a698d14442f8e70b2cb4571c59517` | Match |
| Raw line excluding LF | `ecdce89d885133e6977eea914d226b7aabe8f54ca3ae630e9b6e4c104a9b2a90` | Match |
| JSONL including LF | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Match |
| Manifest including LF | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Match |
| Expected result at supplied formatting | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | Match |

### Expected evaluation

I independently assembled the expected one-record result and compared the full parsed object with the supplied expected JSON and VP L123–186. All keys, leaf types, nulls and array positions agreed. The file fingerprint freezes this artifact. Evaluator conformance depends on parsed semantics and process exit.

- Result version is numeric 1. Dataset is `golden-gen-v1`. Both snapshot hashes match. Expected status is `complete`, certified is boolean true, error reason is null, expected exit is **0**.
- Index `"0"` matches on all four attempt fields. One VALID, zero DUPLICATE, CONFLICT and INVALID. Every discrepancy and conflict array is empty.
- On 2026-01-01 UTC, 12:00:10 minus ten seconds gives 12:00:00. The single complete bucket is [12:00,12:01). Its one observation contributes 71,924 bytes, 957 sent and 693 lost. The exact unreduced pair is `"693"/"957"`.
- Sample count and latency sum are both `"0"`. Mean, P95 and P99 are null. The absent sample contributes no zero-valued measurement.

### Amended verification predicates

For VP L62 the combined loss is 1/100. The pooled population [1,2,3,4,100] has sum 110, count 5, mean 110/5 and nearest-rank P95 and P99 both 100. Averaging the two fine percentiles would give 52. Repeated [1,1,100] has count 3, not 2. The worked fixture at L67 conserves 330 bytes, loss 10/100 and mean 50/2. D starts at 12:00:50 and E starts at 12:01:00, in consecutive buckets.

VP L64's maximum sum is 100,000 × (2⁶³ − 1) = 922337203685477580700000, an 80-bit positive value. A valid capped snapshot cannot produce signed 128-bit sum overflow. The prescribed near-limit unit injection exercises that failure independently.

## 5. Residual closure notes

### 5.1 P1 — Scope the null-aggregate assertion to actual conflicts

**S08, VP V06 L16 against SPEC L41,69–71,80–83 and VP L50–55.** V06 lists equivalent duplicates and a valid observation plus a malformed apparent version alongside X/X/Y. Its final blanket `aggregates=null` can give a wrong oracle if applied separately to each subcase.

**Counterexample.** Use a curated snapshot with one expected logical A. Line 0 is valid A. Line 1 carries the same apparent ID but lost exceeds sent. Plan line 1 as INVALID with DOMAIN_RANGE and null ID, and match both raw hashes and all other expectations. No valid competing version exists. SPEC requires complete/0 with one observation in the aggregate. A blanket null assertion would reject the correct evaluator.

**Minimal amendment and evidence.** Qualify the last clause of V06 with “when any actual valid group conflicts.” Require three separate controls. Planned X/X gives VALID and DUPLICATE, one canonical event and exit 0. The exact planned invalid case above gives VALID and INVALID, one canonical event and exit 0. X/X/Y gives three CONFLICT attempts, two distinct hashes, null aggregates and exit 2 in either order. If only the planned rejection reason is wrong, expect incomplete/3. No change to the evaluator rules or golden files is needed.

### 5.2 P2 — Label row limits separately in V16

**S08/S09, VP L14,26,34,51,64 and SPEC L15,33,76,82.** V16 groups record and run caps under an exit-4 assertion. V04, V08 and the specification already determine the right outcomes. To prevent a misleading test, explicitly limit exit 4 to run-level failures.

**Control.** A fully drained 65,537-byte content line within the physical budget is LINE_TOO_LARGE. If exactly planned in a curated snapshot with all other requirements met, it permits complete/0. If the physical input exceeds 268,435,456 bytes during the same drain, abort with RESOURCE_LIMIT/4, no completed input hash, null reconciliation and null aggregates. An exact-limit legal line plus CRLF remains valid.

## 6. Verdict and human gate

**APPROVED WITH CHANGES.** The previous P0 issues are resolved. No new material contradiction in the normative evaluator or golden fixture blocks the design. Record the V06 qualification before freezing mandatory test expectations and carry the V16 clarification with it. If the owner edits a fingerprinted document, refresh that document's baseline hash. No additional full review is warranted.

This is specification evidence only. No generator, evaluator, clean-room implementation, fault test, resource trial or owner learning exercise ran. No host capacity or Git baseline is claimed. Only this report and its new parent directory were written. Specifications, fixtures, Git and Linear were left unchanged.

**Recommendation.** The specification is ready for human sign-off subject to the narrow test wording above. The owner should consolidate closure decisions, confirm the local Git baseline and resource assumptions, and explicitly approve M0 exit and the M1 specification. Authorize M1 implementation planning only after those gates. This report grants no implementation authorization.
