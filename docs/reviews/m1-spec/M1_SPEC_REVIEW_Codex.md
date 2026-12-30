# NetworkPulse — M1 Independent Specification and Verification Plan Review

**Reviewer:** OpenAI Codex  
**Verdict:** **CHANGES REQUIRED**  
**Tracking issue:** [XIA-143](https://linear.app/xiaoleibao/issue/XIA-143)  
**Architecture baseline:** v0.3  
**Review type:** Targeted pre-implementation specification review  
**Review date:** 2026-12-29

---

# 1. Review Metadata and Baseline Verification

## 1.1 Review information

| Attribute | Value |
|---|---|
| Reviewing agent | OpenAI Codex |
| Model identifier | GPT-6, as identified by the execution environment |
| Repository root | `/Users/bxl/workspace/network-pulse` |
| Specification review issue | XIA-143 |
| Baseline and approval issue | XIA-142 |
| XIA-143 status at inspection | Todo |
| XIA-142 status at inspection | In Progress |
| Git revision | Unavailable. The project directory remains outside a Git working tree. |
| Repository guidance | `AGENTS.md` present and reviewed |
| Architecture decision status | Owner-approved following Round 2 |
| M1 specification status | Candidate for independent review |
| Implementation authorization | Outstanding |
| Review mode | Independent and strictly read-only |

## 1.2 Document fingerprints

All six required local documents were read in their entirety. Their actual SHA-256 fingerprints were compared against the values recorded in XIA-142 before conducting the substantive review.

All six matched.

| Document | Lines | Bytes | Verification |
|---|---:|---:|---|
| [NetworkPulse_Master_Plan_v0.3.md](../../NetworkPulse_Master_Plan_v0.3.md) | 89 | 18,628 | **MATCH** |
| [M0_ADRs_v0.3.md](../../M0_ADRs_v0.3.md) | 71 | 17,153 | **MATCH** |
| [M0_THREAT_MODEL.md](../../M0_THREAT_MODEL.md) | 14 | 2,496 | **MATCH** |
| [m1-telemetry-core.md](../../specs/m1-telemetry-core.md) | 43 | 11,755 | **MATCH** |
| [m1-verification-plan.md](../../specs/m1-verification-plan.md) | 50 | 6,262 | **MATCH** |
| [AGENTS.md](../../../AGENTS.md) | 8 | 2,001 | **MATCH** |

### Master Plan v0.3

```text
8c6811b22af3fdcb5b829ecb0ea5e006906288c0060d12583ef45fe4a52209d9
```

### M0 ADRs v0.3

```text
00b6be3a20406739d532df92c5e026e477770ed60374e1beec2ee98010b9db85
```

### Threat model

```text
e93aff93abef3a80e7273427ffba503dd8ecb72eed3f503d74555b1514042169
```

### M1 telemetry core specification

```text
6b0fcad9a24f514b1941331737bb82298ace533e6ba793dc13ef01a860f33dbd
```

### M1 verification plan

```text
e385a6caf761b6b031938d44bd7d4955950af9c53b85ccb708247569c01710ef
```

### Repository guidance

```text
f29fc580858bdea6eaa2a8321e3b29959dc21892a2d08ddbe110b43943bfbdb8
```

All fingerprints were recomputed after the review and remained unchanged.

## 1.3 Evidence and limitations

The review used:

- The six fingerprinted local documents.
- The current XIA-143 instructions and XIA-142 baseline decision record.
- Independent SHA-256 recomputation using OpenSSL and `shasum`.
- Independent integer arithmetic and hand-worked analytical examples.
- Counterexamples derived from the proposed contract.
- Relevant primary technical documentation.

The review did not involve:

- Application implementation.
- Creation or modification of repository files.
- Execution of Go, Rust or Python project code.
- Installation of dependencies.
- Starting services or containers.
- Reading peer review reports or shared review comments.
- Updating Linear.
- Git initialization, commits or deployment.

**Interpretation of evidence:** Digest and arithmetic recomputation were performed during this review. All proposed implementation tests, mutation tests, resource measurements and cross-language integration tests remain unexecuted.

## 1.4 Reference notation

The remainder of this report uses the following abbreviations.

| Reference | Document |
|---|---|
| MP | Master Plan v0.3 |
| ADR | M0 ADRs v0.3 |
| SPEC | M1 telemetry core specification |
| VP | M1 verification plan |
| TM | M0 threat model |
| AGENTS | Repository guidance |

Line references refer to the fingerprinted files above.

---

# 2. Executive Summary

## 2.1 Overall assessment

The v0.3 baseline is materially stronger than the previous candidate.

The owner-approved architectural decisions have been incorporated appropriately. The specification now defines a coherent M1 system consisting of:

- A deterministic Go synthetic data generator.
- A strict JSONL wire contract.
- Pure synchronous Rust validation and aggregation.
- Immutable source-generated observation identity.
- Dataset-global conflict detection.
- Finite snapshot certification.
- An independent clean-room Python oracle.
- Exact analytical calculations.
- Explicit resource limits and negative verification cases.

The revised architecture is suitable for the project's educational goals.

The main remaining deficiencies concern **the precision of the manifest contract, the meaning of certification, the completeness of independently reproducible generator behavior, and whether every mandatory verification case has a uniquely correct expected outcome.**

These deficiencies are important because M1 is intended to establish the reference foundation against which later distributed-system behavior will be judged.

A reference foundation that permits independently reasonable implementations to disagree would undermine subsequent verification.

## 2.2 Readiness assessment

| Review area | Assessment |
|---|---|
| Architecture consistency | Sound |
| M1 scope and educational value | Sound |
| Canonical event identity | Sound |
| Canonical payload hashing | Sound |
| Published SHA-256 vectors | All independently confirmed |
| Interval-start attribution | Sound |
| Weighted metric mathematics | Sound |
| Exact percentile definition | Sound |
| Signed input and widened arithmetic | Sound with verification refinements |
| Wire grammar | Strong, minor edge cases outstanding |
| Validation precedence | Strong, additional compound cases required |
| Generator determinism | Substantially specified |
| Manifest grammar and validation | Insufficiently precise |
| Dataset-global conflict handling | Sound |
| Snapshot closure | Sound for trusted expectations |
| Certification integrity | Requires clarification |
| Independent oracle methodology | Strong |
| Verification matrix | Strong foundation with several material gaps |
| Resource limits | Reasonable proposed policy, enforcement incomplete |
| Implementation planning readiness | Conditional on focused specification corrections |

## 2.3 Most important findings

Three issues should be resolved before approving the specification for implementation planning.

1. **The manifest is central to certification but lacks a complete and uniquely interpretable semantic validation contract.**
2. **The verification plan requires rejection of changed configuration under an existing dataset namespace without defining access to the prior namespace binding.**
3. **The contract does not distinguish sufficiently between internal snapshot consistency and independent verification of the expected dataset.**

Several additional verification requirements need correction, particularly nested-window comparisons, unreachable overflow scenarios, compound validation precedence and resource-boundary testing.

None of these issues requires reopening the approved architecture.

---

# 3. Review Verdict

## **CHANGES REQUIRED**

The M1 specification is close to approval, but I would withhold final authorization for implementation planning against the current fingerprinted candidate.

The remaining problems concern observable behavior and acceptance criteria. Leaving them to implementation agents would permit incompatible interpretations of what constitutes a successful run.

### Why this verdict differs from the Round 2 architecture verdict

The previous review assessed whether the architecture and ADRs established an appropriate design direction.

This review assesses a stricter question:

> Can independent Go, Rust and Python implementers derive the same valid inputs, classifications, expected data, certification decision and analytical results from the approved specification?

The answer is currently **yes for the core identity and metric mathematics, but not consistently for the complete verification protocol.**

### Severity definitions

| Severity | Meaning |
|---|---|
| **P0** | Specification or verification defect that should be resolved before approving the M1 implementation baseline |
| **P1** | Important correction required before accepting the affected implementation or verification capability |
| **P2** | Improvement that can be handled during implementation planning or subsequent refinement |

The P0 finding classification in this report is separate from the verification plan's mandatory P0 test designation.

---

# 4. Independent Recalculation of Test Vectors

## 4.1 Method

I independently reconstructed the identity inputs from SPEC §3 and ADR-001.

The identity calculation was performed first. The resulting identity digest was then incorporated into the payload preimage using the approved v0.3 field order and the `np-payload-v1|` prefix.

Inputs were hashed as ASCII bytes without a trailing newline.

Both OpenSSL and `shasum` produced identical results.

No application implementation was used.

## 4.2 Vector 1

**Reference:** VP L30–37.

### Identity preimage

```text
np-id-v1|ds-001|node-A|interval-v1|0
```

### Independently calculated event ID

```text
16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87
```

**Result:** MATCH.

### Payload preimage

```text
np-payload-v1|1|ds-001|node-A|interval-v1|0|16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87|2026-01-01T12:00:10.000000Z|10000000|region-1|core|100|10|1|10
```

### Independently calculated payload hash

```text
3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1
```

**Result:** MATCH.

## 4.3 Vector 2

**Reference:** VP L39–46.

### Identity preimage

```text
np-id-v1|ds-001|node-A|interval-v1|1
```

### Independently calculated event ID

```text
b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500
```

**Result:** MATCH.

### Payload preimage

```text
np-payload-v1|1|ds-001|node-A|interval-v1|1|b67bdbfaa7b0d4d0f559fed3b5d8a17e1f8872e0ae460d77d3485b59b69a6500|2026-01-01T12:00:20.000000Z|10000000|region-1|core|100|10|1|null
```

### Independently calculated payload hash

```text
4c6ed7fc06cbf779fcf10e6f541fb4c57f9092ce9ed7b73fb2326546d6e43d60
```

**Result:** MATCH.

## 4.4 Digest verification summary

| Vector | Calculation | OpenSSL | shasum | Published value |
|---|---|---|---|---|
| 1 | Identity | Match | Match | Correct |
| 1 | Payload | Match | Match | Correct |
| 2 | Identity | Match | Match | Correct |
| 2 | Payload | Match | Match | Correct |

**All four supplied digest values are correct.**

The revised payload prefix also resolves the need for explicit business-hash format versioning.

## 4.5 Additional independent generator calculation

**Reference:** SPEC L9.

The verification plan includes identity and payload vectors, but it does not supply a complete independently calculated normal-generator example.

I therefore calculated an additional candidate reference case using:

| Parameter | Value |
|---|---|
| Seed | `0` |
| Node | `node-0001` |
| Source sequence | `0` |
| Generator algorithm | `np-gen-v1` |
| Digest interpretation | First eight bytes, unsigned big-endian |

The field names below are interpreted literally from the proposed generator rules.

| Field | First eight digest bytes, hexadecimal | Operation | Computed result |
|---|---|---|---:|
| `bytes_delta` | `312524bb39108cff` | Modulo 1,000,000 | 633,407 |
| `packets_sent` | `b586a41b30122a00` | Modulo 1,000 | 344 |
| `packets_lost` | `f2c17ab67ca43da5` | Modulo 345 | 278 |
| `latency_presence` | `b18b9853ab6f93d1` | Modulo 5 | 4 |
| `latency_value` | `f18489abd874803e` | Modulo 1,000,001 | 537,697 |

The calculated observation therefore has:

| Business field | Expected value |
|---|---:|
| Bytes | 633,407 |
| Packets sent | 344 |
| Packets lost | 278 |
| Latency | 537,697 µs |

The latency presence result is nonzero, so latency is present.

These calculations used existing digest utilities and independent integer arithmetic. They are candidate review evidence for an additional golden generator case.

**Recommendation:** Independently confirm and incorporate at least one such generator case, plus a case producing null latency, into the approved verification baseline.

---

# 5. Independent Mathematical Verification

## 5.1 Worked fixture

**References:** ADR-002 L47, VP L27.

The fixture contains:

| Observation | Bytes | Sent | Lost | Latency µs |
|---|---:|---:|---:|---:|
| A | 100 | 10 | 1 | 10 |
| B | 200 | 90 | 9 | 40 |
| C | 30 | 0 | 0 | null |
| Duplicate A | 100 | 10 | 1 | 10 |

The duplicate contributes no additional logical observation.

### Independently calculated results

| Metric | Expected result | Published result | Assessment |
|---|---:|---:|---|
| Observation count | 3 | 3 | Correct |
| Sample count | 2 | 2 | Correct |
| Bytes | 330 | 330 | Correct |
| Packets sent | 100 | 100 | Correct |
| Packets lost | 10 | 10 | Correct |
| Packet loss | 10/100 | 10/100 | Correct |
| Latency sum | 50 | 50 | Correct |
| Mean latency | 50/2 | 50/2 | Correct |
| P95 | 40 | 40 | Correct |
| P99 | 40 | 40 | Correct |

The ADR's reduced mathematical value of `1/10` agrees with the specification's exact unreduced representation of `10/100`.

The M1 output contract should continue requiring the unreduced pair.

## 5.2 Weighted packet-loss counterexample

With B changed to zero lost packets in a separate fixture:

\[
Loss = \frac{1+0}{10+90} = \frac{1}{100}
\]

The average of independently calculated event ratios would be:

\[
\frac{10\%+0\%}{2}=5\%
\]

The correct result is 1%.

The verification plan correctly distinguishes these values.

## 5.3 Nullable latency

I recommend explicitly including the following additional population.

```text
[null, 0, 10, null, 20]
```

Expected values:

| Metric | Expected result |
|---|---:|
| Observation count | 5 |
| Latency sample count | 3 |
| Latency sum | 30 |
| Mean latency | 30/3 |
| P95 | 20 |
| P99 | 20 |

The following populations must remain distinct:

| Population | Sample count | Mean |
|---|---:|---|
| `[null]` | 0 | null |
| `[0]` | 1 | 0/1 |
| `[null, 0]` | 1 | 0/1 |

The revised specification supports this distinction correctly.

## 5.4 Exact nearest-rank percentiles

**References:** SPEC L40, VP V11.

For a nonempty population of size \(n\), the rank is:

\[
r_p=\left\lfloor\frac{p n+99}{100}\right\rfloor
\]

Where \(p\) equals 95 or 99.

This is equivalent to:

\[
\left\lceil\frac{p n}{100}\right\rceil
\]

I independently recalculated the proposed population boundaries.

| Sample count | P95 rank | P99 rank |
|---:|---:|---:|
| 0 | Unavailable | Unavailable |
| 1 | 1 | 1 |
| 19 | 19 | 19 |
| 20 | 19 | 20 |
| 21 | 20 | 21 |
| 99 | 95 | 99 |
| 100 | 95 | 99 |
| 101 | 96 | 100 |

The supplied examples are correct.

The population sizes around 20 and 100 are useful for detecting incorrect rank rounding.

An additional population containing repeated values would help detect implementations that incorrectly deduplicate latency samples before percentile calculation.

## 5.5 Widened arithmetic

**References:** SPEC L19–24 and L40, VP V12 and V16.

The maximum permitted signed 64-bit measurement is:

\[
M=9,223,372,036,854,775,807
\]

For two observations:

\[
2M=18,446,744,073,709,551,614
\]

For three observations:

\[
3M=27,670,116,110,564,327,421
\]

Both supplied verification values are correct.

For the maximum M1 attempt count, assuming every observation is unique and carries a maximum field value:

\[
100,000M=922,337,203,685,477,580,700,000
\]

This remains comfortably representable in signed 128-bit arithmetic.

The important consequence is that a valid M1 dataset cannot naturally overflow an `i128` measurement accumulator under the current limits.

That affects the design of V16, discussed in finding M1-07.

## 5.6 Interval-start attribution

The approved v0.3 contract changes the attribution basis from the earlier interval-end proposal to interval-start attribution.

The Master Plan, ADR-002, SPEC and VP consistently describe the new behavior.

For a one-minute bucket:

| Observation end | Interval | Derived start | Attributed bucket |
|---|---:|---|---|
| 12:00:10 | 10 s | 12:00:00 | 12:00 |
| 12:01:00 | 10 s | 12:00:50 | 12:00 |
| 12:01:10 | 10 s | 12:01:00 | 12:01 |
| 12:01:05 | 10 s | 12:00:55 | 12:00 |

The fourth example crosses the analytical boundary. All measurements remain attributed to the 12:00 bucket.

I found no contradiction in the approved attribution rule.

---

# 6. Severity-Ranked Findings

## 6.1 Findings register

| ID | Severity | Finding | Required resolution |
|---|---|---|---|
| M1-01 | P0 | Manifest grammar and semantic consistency are insufficiently specified | Before specification approval |
| M1-02 | P0 | Dataset namespace reuse cannot be verified from an isolated snapshot | Before specification approval |
| M1-03 | P0 | Certification does not clearly establish the trust boundary of expected results | Before specification approval |
| M1-04 | P1 | Generator reproducibility lacks a complete serialization contract and approved golden case | Before generator acceptance |
| M1-05 | P1 | Nested-window verification has an incorrect or ambiguous equivalence predicate | Before verification plan approval |
| M1-06 | P1 | Validation precedence requires compound-failure and parser-limit cases | Before parser acceptance |
| M1-07 | P1 | Arithmetic overflow verification conflates reachable and unreachable conditions | Before verification execution |
| M1-08 | P1 | Manifest and parser resource limits are incomplete | Before processing untrusted fixtures |
| M1-09 | P1 | Output and diagnostic comparison lack an exact observable contract | Before oracle and CLI acceptance |
| M1-10 | P1 | Window range and expected-content validation need explicit edge cases | Before analytical acceptance |
| M1-11 | P2 | Generator profiles and namespace configuration terminology need clarification | During specification refinement |
| M1-12 | P2 | Evidence packaging and mutation independence can be strengthened | During implementation planning |

---

## M1-01 — Manifest grammar and semantic consistency are insufficiently specified

**Severity:** P0  
**References:** SPEC §4 L33–37, ADR-003 L55, VP V01 and V06–V08  
**Confidence:** High

### Description

The manifest is the central contract for determining expected data, attempt disposition and certification.

SPEC L33 describes its contents and states that exact schemas are approved in the specification. Several field and relationship rules remain implicit.

### Missing or ambiguous rules

| Manifest element | Outstanding question |
|---|---|
| `manifest_version` | Is the permitted representation exclusively numeric integer `1`? |
| `generator_version` | What values and compatibility rules are accepted? |
| `profile` | Which literal profile names are permitted, and how do their constraints differ? |
| `generator_config.mode` | What are the exact allowed values? |
| `delivery_index` | Is it always a JSON decimal string, including zero? |
| `expected_disposition` | What is the complete allowed enumeration? |
| `expected_reason` | Which values are valid for each disposition? |
| `expected_logical` | Must every entry be independently revalidated against its embedded business content? |
| `business_content` | Must its dataset, ID, content hash and window binding all be recomputed? |
| Conflict expectations | Should conflicted IDs always be omitted from the expected canonical set, or can both representations be accepted? |
| `expected_attempts` | Must every logical observation correspond to at least one planned valid attempt? |
| `generator_config` | Are zero nodes or zero observations permitted for curated empty fixtures? |

These issues are more consequential than ordinary naming preferences because invalid manifest fields produce `run_error`, while reconciliation differences produce `incomplete`.

### Counterexample A — Incorrect expected payload

Suppose a manifest contains:

- `expected_logical.event_id = E01`.
- Embedded business content whose recomputed ID is E02.
- An outer payload hash that does not match the embedded content.

Two implementations can reasonably behave differently:

1. Reject the internally inconsistent manifest as `run_error`.
2. Accept the manifest structure and later report an `incomplete` comparison.

The specification should determine which outcome is correct.

### Counterexample B — Impossible attempt expectations

A manifest declares:

| Delivery index | Event ID | Expected disposition |
|---:|---|---|
| 0 | E01 | DUPLICATE |
| 1 | E01 | DUPLICATE |

Both attempts contain equivalent valid observations.

SPEC L35 requires the lowest delivery index to be `VALID`.

The manifest is inconsistent with its own expected outcomes.

Should this be considered a malformed manifest or an intentionally incorrect expectation that the reconciliation layer reports?

That distinction matters for negative tests.

### Counterexample C — Deliberate conflict representation

SPEC L33 permits omission of a deliberately conflicted ID from `expected_logical`.

If inclusion is also permitted, one implementation may report a missing expected ID alongside the conflict while another reports only the conflict.

Both can correctly set status to `conflicted` while producing incompatible diagnostic evidence.

### Recommended minimal correction

Add a normative manifest contract table containing:

1. Exact field names and JSON types.
2. Required and optional fields.
3. Allowed enumerations.
4. Numeric and timestamp bounds.
5. Nested-object validation rules.
6. Cross-field invariants.
7. Deterministic handling of deliberate negative and conflict fixtures.
8. The boundary between invalid manifest structure and mismatching expectations.

I recommend:

- Treat invalid syntax, invalid field types and internally inconsistent embedded identity/hash values as `run_error`.
- Treat a structurally valid but deliberately inaccurate expected outcome as an `incomplete` comparison unless a higher-priority status applies.
- Always exclude conflicted identities from the expected canonical logical set.
- Record their expected versions through attempt evidence or an explicitly defined conflict expectation.

The exact policy is an owner decision. The essential requirement is one reproducible answer.

### Required verification

Create independent manifest cases for:

- Duplicate keys at each nesting level.
- Unknown fields.
- Missing fields.
- Wrong types.
- Noncanonical decimal strings.
- Duplicate or noncontiguous delivery indices.
- Duplicate logical identities.
- Invalid embedded business content.
- Incorrect embedded event ID.
- Incorrect embedded payload hash.
- Inconsistent dataset identifiers.
- Invalid disposition and reason combinations.
- Manifest conflict representation.
- Deliberately wrong expected disposition.

Each case must specify one expected run status and certification outcome.

---

## M1-02 — Namespace reuse cannot be verified from an isolated snapshot

**Severity:** P0  
**References:** SPEC L9 and L33, VP V01, ADR-001 L8  
**Confidence:** High

### Description

The specification requires configuration and generator version to be bound to the dataset namespace and prohibits reusing the namespace for a different configuration.

V01 explicitly expects changed configuration reuse to be rejected.

The described CLI receives the current input and manifest. No authoritative prior namespace binding is specified.

### Counterexample

Run A:

| Parameter | Value |
|---|---|
| Dataset | `ds-001` |
| Seed | 1 |
| Node count | 10 |
| Interval | 10 seconds |

Run B:

| Parameter | Value |
|---|---|
| Dataset | `ds-001` |
| Seed | 2 |
| Node count | 10 |
| Interval | 10 seconds |

Each run is independently generated with corresponding valid content hashes and a consistent manifest.

A stateless verifier receiving only Run B cannot determine whether Run A ever existed.

The event IDs can be identical for corresponding source tuples while the business content differs.

### Impact

V01 establishes an acceptance criterion that an isolated verifier cannot demonstrate without additional trusted context.

An implementation agent might introduce a persistent registry, implicit filesystem state or automatic namespace derivation without explicit approval.

### Recommended minimal correction

For M1, distinguish two responsibilities.

| Responsibility | Proposed enforcement |
|---|---|
| Within-snapshot identity and conflict validation | Rust core and independent oracle |
| Cross-run dataset namespace reuse | Verification harness comparing against an approved prior namespace/configuration binding |

A previous manifest, approved fixture catalog or explicitly supplied reference binding is sufficient for the second responsibility.

A permanent database or namespace service is unnecessary.

Define which configuration elements participate in the namespace binding, including resolved base time and generator version.

### Required verification

- Replay an identical configuration with the same namespace and prior binding.
- Change seed while preserving namespace.
- Change resolved base time while preserving namespace.
- Change generator version while preserving namespace.
- Use a new namespace with changed configuration.
- Run the isolated verifier without prior evidence and confirm it makes no unsupported historical uniqueness claim.

### Approval impact

V01 should be amended before specification approval because its current expectation depends on information the described verifier does not possess.

---

## M1-03 — Certification requires an explicit trust boundary

**Severity:** P0  
**References:** SPEC L9, L33–37, VP L4 and L50, TM L3 and L7  
**Confidence:** High

### Description

The revised design correctly introduces:

- Exact input hashes.
- Raw line hashes.
- Expected logical identities.
- Expected content.
- Independent expected calculations.
- Snapshot-specific certification.

However, `certified=true` is determined by comparing the actual snapshot against its supplied manifest.

The manifest is produced by the generator. The specification does not fully establish how the verifier knows that the supplied manifest represents the independently approved expectations.

### Counterexample A — Shared generator defect

A generator incorrectly converts a measurement from milliseconds to microseconds.

The resulting event and generated manifest both contain the same incorrect business value.

The Rust implementation:

- Validates the event.
- Recomputes the expected event ID.
- Recomputes the payload hash.
- Reconciles every attempt.
- Obtains exact logical agreement.
- Returns `certified=true`.

All comparisons succeed even though the generated business data violates the intended generator calculation.

The independent oracle protocol can detect the error, provided that generator verification occurs independently and is required before accepting the result.

The current output contract does not express that distinction clearly.

### Counterexample B — Consistent replacement of input and manifest

Suppose an approved fixture contains observations A, B and C.

A different snapshot is subsequently constructed containing only A and C, accompanied by a newly generated manifest and corresponding hashes.

The new pair can be internally consistent.

Comparing its observed fingerprints with approved fingerprints identifies the substitution. Merely computing and reporting the new fingerprints does not.

### Impact

The meaning of certification can unintentionally expand from:

> This input is internally consistent with the supplied expectations.

To:

> This dataset has independently verified correctness and provenance.

The latter claim requires additional evidence.

### Recommended minimal correction

Define two levels of evidence.

| Evidence level | Meaning |
|---|---|
| Snapshot reconciliation | Actual records conform to the supplied manifest and the immutable observation contract |
| Independent fixture verification | Approved input/manifest fingerprints, independently verified generator behavior and approved analytical outputs all agree |

The project can retain the existing boolean if its meaning is explicitly scoped.

For example, define `certified=true` as certification relative to a supplied manifest, while the independent acceptance harness separately verifies that the manifest and snapshot match the approved baseline.

Alternatively, require trusted expected fingerprints as an explicit verification input.

No additional cryptographic infrastructure or permanent registry is necessary.

### Required verification

- Change only the raw input.
- Change only the manifest.
- Change both consistently while preserving an externally approved fingerprint.
- Change generator units and matching manifest content together.
- Verify that independent generator checks detect the shared error.
- Verify that an internally consistent replacement pair cannot pass the original baseline acceptance test.

### Approval impact

The trust boundary must be specified before M1 approval because certification integrity is an explicit asset in the threat model.

---

## M1-04 — Generator reproducibility needs a complete golden case

**Severity:** P1  
**References:** SPEC L7–9, VP V01–V02 and L28–48  
**Confidence:** High

### Description

The generator design is substantially deterministic. It defines:

- Seed and source sequence.
- Stable node naming.
- SHA-256-based field generation.
- Unsigned big-endian interpretation.
- Modulo arithmetic.
- Observation end times.
- Node and sequence ordering.

The specification also requires byte-identical replay.

It does not completely define the generated JSONL and manifest byte representation.

### Outstanding choices

- Exact JSON property order.
- Leading and trailing whitespace.
- LF versus CRLF for generator output.
- Final newline policy.
- Whether generated records include `ingested_at`.
- Manifest whitespace and ordering.
- Profile and mode literal names.
- Decimal formatting of all configuration fields.
- Node naming and ordering beyond `node-9999`.
- Exact generator field-name literals and range interpretation.

### Counterexample

Two generators produce identical semantic observations.

One emits compact JSON with LF line endings and no provenance.

The other emits the same fields in a different order with CRLF line endings.

Both conform to the accepted input grammar. Their complete file fingerprints differ.

This is acceptable if byte-identical replay is intended only within one generator version and implementation. It is insufficient if independently implemented generators must reproduce approved fixture bytes.

### Recommended minimal correction

Explicitly distinguish:

1. Accepted input grammar.
2. Canonical normal-generator output.
3. Byte-identical replay obligations.
4. Semantic comparison obligations for curated fixtures.

Freeze at least one complete normal-generator example containing:

- Configuration.
- Resolved base time.
- Exact event bytes.
- Expected source identity.
- Expected generated measurements.
- Expected payload hash.
- Exact line digest.
- Expected file digest.
- Manifest representation.
- Reconciliation output.

The additional generator values calculated in §4.5 provide a starting point.

### Required verification

Generate identical configurations in separate processes and compare bytes. Independently validate the measurement generation and confirm that changing generator serialization is observable through the approved fixture fingerprint.

---

## M1-05 — Nested-window equivalence requires correction

**Severity:** P1  
**References:** ADR-002 L34 and L50, SPEC L40, VP V14  
**Confidence:** High

### Description

V14 requires permutation, grouping and nested aligned windows to produce the same logical aggregates and status on equally included event sets.

Permutation invariance is correct.

Direct equality of analytical outputs across different window sizes is generally incorrect.

### Counterexample

Consider two one-minute windows.

| Window | Sent | Lost | Latency population |
|---|---:|---:|---|
| 12:00 | 10 | 1 | `[10]` |
| 12:01 | 90 | 0 | `[20,30,40]` |

The per-minute loss ratios are:

- 1/10.
- 0/90.

The combined two-minute ratio is:

\[
\frac{1+0}{10+90}=\frac{1}{100}
\]

The one-minute results are not directly equal to the combined result.

Similarly, the individual P95 values are 10 and 40, while the combined P95 is 40.

A generic equality check across output windows would be invalid.

### Recommended minimal correction

Divide V14 into independent properties.

| Property | Expected relationship |
|---|---|
| Delivery permutation | Same canonical logical identities and aggregate values after index remapping |
| Batch segmentation | Same final logical result and certification outcome |
| Nested aligned windows | Additive fine-window totals equal coarse-window totals |
| Weighted ratios | Coarse ratio recomputed from combined numerator and denominator |
| Mean latency | Coarse mean recomputed from summed latency and sample count |
| Percentiles | Coarse percentile recomputed from the union of underlying samples |
| Snapshot provenance | Raw fingerprints and physical indices may differ after permutation |

The test should compare equivalent mathematical quantities.

### Required verification

Use unequal denominators, uneven sample populations, null measurements and an empty fine-grained bucket.

Include a deliberately incorrect implementation that averages fine-window ratios or percentiles.

The verification suite must reject it.

---

## M1-06 — Validation precedence needs compound-failure and parser-limit tests

**Severity:** P1  
**References:** SPEC L12–27, VP V03–V05 and V16  
**Confidence:** High

### Description

The explicit ordered rejection categories are a substantial improvement.

The intended precedence is:

1. `LINE_TOO_LARGE`
2. `INVALID_JSON`
3. `DUPLICATE_KEY`
4. `SCHEMA_VERSION`
5. `FIELD_SHAPE`
6. `DOMAIN_RANGE`
7. `IDENTITY_MISMATCH`
8. `DATASET_MISMATCH`

The verification plan primarily lists individual rejection causes.

The most meaningful evidence of precedence comes from records containing several simultaneous violations.

### Required compound cases

| Input defects | Expected reason |
|---|---|
| Oversized line and invalid UTF-8 | `LINE_TOO_LARGE` |
| Broken JSON with an earlier apparent duplicate key | `INVALID_JSON` |
| Valid JSON with duplicate decoded key and unsupported version | `DUPLICATE_KEY` |
| Unsupported version and missing required field | `SCHEMA_VERSION` |
| Unknown field and invalid identifier | `FIELD_SHAPE` |
| Negative token and incorrect event ID | `FIELD_SHAPE` |
| Lost greater than sent and incorrect event ID | `DOMAIN_RANGE` |
| Incorrect event ID and foreign dataset | `IDENTITY_MISMATCH` |
| Fully valid event belonging to another dataset | `DATASET_MISMATCH` |

### Parser-specific concern

The independent Python oracle must avoid silently inheriting default JSON decoder behavior.

Python's standard decoder accepts repeated object names and nonstandard numeric values by default. Its integer conversion behavior can also reject very long integer strings before an application performs domain validation. [Python JSON documentation](https://docs.python.org/3/library/json.html), [Python integer conversion limits](https://docs.python.org/3/library/stdtypes.html#integer-string-conversion-length-limitation)

Consider a valid JSON record containing a 5,000-digit nonnegative integer for `bytes_delta`, while remaining below the line-size limit.

The intended outcome under the current rules is `DOMAIN_RANGE`.

A default decoder may produce an earlier parsing failure.

Similarly, JSON implementations can impose nesting limits. The JSON specification permits implementation limits, and Serde's JSON deserializer contains explicit recursion-limit handling. [RFC 8259 §9](https://www.rfc-editor.org/rfc/rfc8259.html#section-9), [Serde JSON deserializer source](https://docs.rs/serde_json/latest/src/serde_json/de.rs.html)

### Recommended minimal correction

Specify:

- The reason for syntactically valid but numerically unrepresentable integer tokens.
- The maximum approved nesting depth or deterministic handling of excessive nesting.
- Whether schema-version token forms such as `1.0`, `"1"` and `true` always map to `SCHEMA_VERSION`.
- Behavior for invalid Unicode escape sequences and unpaired surrogate values.
- The expected classification for a leading-zero number such as `01`, which is invalid JSON grammar.

The JSON standard explicitly disallows additional leading zeros. [RFC 8259 §6](https://www.rfc-editor.org/rfc/rfc8259.html#section-6)

### Required verification

The Go fixture checks, Rust implementation and independent Python oracle must agree on the approved rejection category for every compound input, regardless of property order.

---

## M1-07 — Arithmetic overflow verification conflates different failure types

**Severity:** P1  
**References:** SPEC L9, L19–24 and L40, VP V12 and V16  
**Confidence:** High

### Description

The checked `i128` arithmetic requirement is appropriate.

However, V16 requires arithmetic overflow behavior without specifying how the condition can be reached.

Under the current valid input and attempt caps, measurement accumulation cannot exceed `i128`.

### Relevant distinction

| Scenario | Reachable from an accepted M1 dataset? |
|---|---|
| Overflow of a signed 64-bit aggregate | Yes, with two maximum values |
| Overflow of a signed 128-bit aggregate | No, under current limits |
| Individual integer exceeding signed 64-bit domain | Yes, rejected as invalid input |
| Generator multiplication or configuration bound failure | Possible during configuration validation |
| Interval-start outside supported timestamp domain | Yes, rejected as invalid observation |
| Timestamp or window arithmetic exceeding internal representation | Depends on implementation and intermediate choices |

### Recommended minimal correction

Partition V16 into distinct tests.

1. Validate rejection of out-of-range individual fields.
2. Demonstrate exact widened accumulation under V12.
3. Verify generator configuration overflow or invalid range handling.
4. Verify timestamp-domain violations.
5. Test checked accumulator failure at the arithmetic unit boundary using synthetic near-limit accumulator state, if that state is exposed to internal tests.
6. Record the analytical bound proving why valid capped M1 datasets cannot overflow `i128`.

Do not relax the attempt or field limits solely to manufacture an end-to-end overflow.

### Required evidence

- Exact output for two and three maximum-valued records.
- An approved maximum-input bound calculation.
- Checked arithmetic unit-level failure evidence.
- Equivalent behavior in debug and release builds.
- Explicit distinction between an invalid measurement and an internal run error.

---

## M1-08 — Resource limits require complete coverage of the manifest and parser

**Severity:** P1  
**References:** TM L6–9 and L14, SPEC L9, L12 and L33–40, VP V04 and V16  
**Confidence:** High

### Description

The proposed resource policy establishes useful initial limits.

| Resource | Proposed ceiling |
|---|---:|
| Record content | 65,536 bytes |
| Attempts | 100,000 |
| Input JSONL | 256 MiB |
| Output windows | 100,000 |
| Working RSS | 4 GiB |
| Scratch space | 2 GiB |

The JSONL size limit does not necessarily constrain the separate manifest.

### Failure mechanism

A small valid input file may be accompanied by a very large manifest containing:

- An excessive number of expected logical entries.
- Excessive attempt entries.
- Deeply nested unknown content.
- Large invalid strings.
- Huge diagnostic lists.

A parser that first materializes the entire manifest and validates limits afterward can consume memory before enforcement.

The Rust runtime, Python oracle and generator can also have different peak memory profiles.

### Recommended minimal correction

Define:

- Maximum manifest byte size.
- Maximum `expected_attempts` length.
- Maximum `expected_logical` length.
- Bounds for all manifest strings and nested structures.
- Whether RSS ceilings apply to each process or the complete concurrent verification run.
- Whether input file length accounting includes LF, CRLF and final unterminated bytes.
- Behavior when run-level resource limits and record-level validation failures overlap.

Run-level exhaustion should fail closed and produce no certified aggregate output.

### Additional line-handling concern

The specification accepts both LF and CRLF, and defines raw line hashes without the terminator.

Python's universal-newline handling can translate carriage returns and line feeds before hashing. Generic buffered line scanners may also impose limits that include delimiter space. [Python file handling](https://docs.python.org/3/library/functions.html#open), [Go buffered scanner documentation](https://pkg.go.dev/bufio)

A verification tool must retain the exact approved byte semantics.

### Required verification

- 65,536 content bytes plus LF.
- 65,536 content bytes plus CRLF.
- 65,537 content bytes followed by a valid record.
- Unterminated final record.
- Bare terminal CR without LF.
- Oversized manifest paired with a small input.
- Exact limit and limit-plus-one cases for attempt count, input bytes and windows.
- Deeply nested malformed content.
- Peak resource evidence for the supported dataset size.

---

## M1-09 — Output and diagnostic comparison need a normative contract

**Severity:** P1  
**References:** SPEC L35–40, VP L4 and L50  
**Confidence:** High

### Description

The specification defines analytical values, decimal string representation, ordering and status semantics.

It does not provide a complete output schema.

### Counterexample

Two implementations return the same mean latency using different JSON representations.

| Representation | Example |
|---|---|
| Pair | `["50","2"]` |
| Named fields | `{"numerator":"50","denominator":"2"}` |
| Separate aggregate fields | `{"latency_sum_us":"50","sample_count":"2"}` |

These representations preserve equivalent mathematics. They require different acceptance logic.

Other unresolved details include:

- Exact required top-level output fields.
- Disposition and status casing.
- Whether `aggregates=null` still permits a separate coverage diagnostic structure.
- Which diagnostics remain available after `run_error`.
- Exact formatting of conflict reports.
- Whether diagnostic counts use decimal strings.
- Whether zero-denominator numerators and denominators are retained separately.
- Exit behavior for expected conflicts and expected invalid records.
- Ordering among otherwise equal diagnostic keys.

### Recommended minimal correction

Freeze a small normative output model with:

- Snapshot identity.
- Dataset and status.
- Certification boolean.
- Physical attempt disposition counts.
- Logical observation reconciliation summary.
- Missing, unexpected, mismatching and conflicting identity evidence.
- Aggregate window results or explicit null.
- Stable reason categories.
- Machine-readable run failure classification.

Separate normative comparison fields from optional diagnostic text.

Allow semantic JSON comparison of typed values unless byte-identical output is an explicit requirement.

### Required verification

Provide exact expected output examples for:

1. Complete valid snapshot.
2. Complete snapshot containing only expected invalid attempts.
3. Incomplete snapshot.
4. Conflicted snapshot.
5. Manifest run error.
6. Resource run error.
7. Complete snapshot with an empty window.

The implementation plan can choose exact command names, but it should not independently invent the meaning of the output.

---

## M1-10 — Window range and expected-content validation need edge cases

**Severity:** P1  
**References:** SPEC L12, L33, L37 and L40, VP V05, V09 and V13  
**Confidence:** High

### Description

The interval-start attribution rule is mathematically correct.

The relationship between timestamp input bounds and manifest window boundaries needs additional specification.

### Counterexample A — Final supported minute

Consider a valid observation:

```text
observed_at = 2099-12-31T23:59:59.999999Z
interval_us = 1
```

The interval start is:

```text
2099-12-31T23:59:59.999998Z
```

For one-minute windows, the containing bucket is:

```text
[2099-12-31T23:59:00Z, 2100-01-01T00:00:00Z)
```

The exclusive window end lies outside the supported observation timestamp range.

If manifest boundaries use the same upper bound as event timestamps, this valid observation cannot be represented in a normal one-minute analytical window.

### Counterexample B — Empty or reversed ranges

The manifest requires aligned times and a duration dividing the selected range.

It should also explicitly establish whether:

- `window_start = window_end` is permitted.
- Reversed ranges are rejected.
- A zero-length range can certify an empty dataset.
- An oversized range is rejected before materializing buckets.

### Counterexample C — Expected versus unexpected out-of-range records

A manifest may contain an expected logical observation whose interval start falls outside its own window range.

This differs from an otherwise valid manifest receiving an unexpected out-of-range record.

The natural distinction is:

| Condition | Recommended result |
|---|---|
| Internally invalid manifest window binding | `run_error` |
| Valid manifest with unexpected out-of-range actual input | `incomplete` |
| Conflict involving different buckets | `conflicted`, aggregates null |

### Recommended minimal correction

Define manifest boundaries as analytical boundaries with an explicitly supported representable range.

Allow an exclusive terminal boundary beyond the maximum supported observation timestamp where required by valid bucket alignment, or document the narrower supported queryable measurement domain.

Require a positive ordered range and check the number of windows before allocation.

### Required verification

- Earliest and latest supported interval starts.
- Last supported minute and day.
- Range ending exactly at an interval start.
- Empty and reversed ranges.
- Non-divisible ranges.
- Epoch alignment failures.
- Valid observation crossing a boundary.
- Out-of-range expected and actual observations.

---

## M1-11 — Generator profiles and namespace terminology

**Severity:** P2  
**References:** SPEC L9 and L33, ADR-002 L34  
**Confidence:** High

The project correctly separates ordinary generator behavior from curated negative and overlap cases.

The specification should explicitly identify:

- The ordinary generator profile.
- Curated valid fixtures.
- Deliberate invalid fixtures.
- Deliberate conflicts.
- Reordered snapshots.
- Overlap experiments.

A useful distinction is between changes to logical source-generation configuration and changes to physical delivery ordering.

Reordering deliveries with a remapped manifest should preserve logical identity. It creates a new physical snapshot without necessarily changing the logical dataset namespace.

A changed seed or base time changes the source-generation configuration and should require the approved namespace policy.

**Required evidence:** A compact profile table and examples demonstrating the permitted replay relationship between each profile.

---

## M1-12 — Evidence packaging and mutation independence

**Severity:** P2  
**References:** VP L4, V15, V17 and L50. AGENTS L6.  
**Confidence:** High

The independent oracle protocol is well designed.

It would benefit from an explicit evidence bundle that separates reference authorship from implementation after the fixtures are frozen.

Recommended contents:

- Approved specification and verification-plan hashes.
- Human-derived calculations.
- Input and manifest fingerprints.
- Oracle source revision and dependency versions.
- Expected output fingerprints.
- Implementation revision.
- Actual result artifacts.
- Mutation description and expected detection.
- Final restoration of the unmodified baseline.
- Owner learning exercise evidence.

A mutation exercise should demonstrate that the expected detector fails for the intended reason.

A mutant causing a crash or unrelated formatting error is weaker evidence for an analytical correctness assertion.

---

# 7. Specification and Verification Plan Consistency Matrix

The following assesses each mandatory verification item against the current specification.

| ID | Assessment | Remaining amendment or evidence |
|---|---|---|
| V01 | **Requires correction** | Define previous namespace binding, configuration identity and generator byte-replay scope |
| V02 | **Sound** | All supplied identity and payload digests independently confirmed. Add maximum sequence and null-versus-zero cases |
| V03 | **Sound with additions** | Introduce compound failures, excessive integer lengths, nested structure and explicit lexical edge classifications |
| V04 | **Sound with additions** | Include exact-size CRLF cases, bare terminal CR, invalid UTF-8 hashing and recovery after oversized records |
| V05 | **Sound with additions** | Clarify maximum analytical window boundary and include exact adjacent numeric values |
| V06 | **Sound** | Add three-attempt conflict groups, multiple conflicted identities and combined conflict/incomplete status |
| V07 | **Sound with additions** | Distinguish invalid manifest structure from incorrect expectations and isolate each reconciliation detector |
| V08 | **Sound with additions** | Freeze the complete certification status table and trusted snapshot verification boundary |
| V09 | **Sound** | Independently confirmed interval-start attribution. Add one-microsecond edges |
| V10 | **Sound** | Add nonreduced output pair checks and zero sent/zero lost combinations |
| V11 | **Sound** | All proposed ranks independently confirmed. Add repeated sample values |
| V12 | **Sound** | Both widened totals independently confirmed |
| V13 | **Requires clarification** | Distinguish valid-empty dataset, expected-empty window, malformed expected range and actual unexpected range |
| V14 | **Requires correction** | Define additive conservation and metric-specific recomputation across different window sizes |
| V15 | **Sound with additions** | Specify individual mutants, their intended detector and detection evidence |
| V16 | **Requires correction** | Separate valid-domain accumulation bounds, invalid field inputs, resource exhaustion and internal arithmetic unit tests |
| V17 | **Sound** | Exact commands, tool versions and owner exercise evidence can be finalized during approved planning |

Overall, the verification plan has good coverage of the critical M1 responsibilities.

The principal weakness is that several tests describe the desired intent without fully defining the expected outcome or the information required to demonstrate it.

---

# 8. Certification and Reconciliation Review

## 8.1 Existing design strengths

The following v0.3 changes adequately address earlier architectural concerns:

- Certification is scoped to an immutable finite snapshot.
- EOF is a necessary completion condition.
- Missing and unexpected attempts are detected independently.
- Malformed attempts have out-of-payload references.
- Logical identity and physical transport are separate.
- Conflict grouping occurs before window certification.
- All valid competing versions participate in conflict detection.
- No arbitrary winning payload is selected.
- A conflict suppresses certified aggregate output globally.
- A negative test can pass while the affected dataset remains uncertified.
- Additional input creates a new snapshot.

These decisions should remain unchanged.

## 8.2 Recommended status truth table

The following should be frozen as normative examples. It includes the proposed clarifications from §6.

| Condition | Status | Certified | Aggregates |
|---|---|---|---|
| Valid manifest, exact expected observations and attempts, EOF | `complete` | true | Present |
| Exact planned equivalent duplicates | `complete` | true | Deduplicated |
| All deliberate invalid attempts rejected exactly as expected, logical expectations satisfied | `complete` | true | Present |
| Valid closed snapshot with no expected observations and a valid nonempty analytical range | `complete` | true | Empty-window results |
| Missing planned attempt | `incomplete` | false | null |
| Unexpected equivalent duplicate with no corresponding planned attempt | `incomplete` | false | null |
| Wrong raw input hash, no higher-priority condition | `incomplete` | false | null |
| Expected rejection category differs from actual | `incomplete` | false | null |
| Logical membership or business content differs | `incomplete` | false | null |
| Valid actual observation outside declared range | `incomplete` | false | null |
| Intentional same-ID content conflict | `conflicted` | false | null |
| Unexpected conflict plus missing attempt | `conflicted` | false | null |
| Conflict plus incorrect input hash | `conflicted` | false | null |
| Invalid manifest schema | `run_error` | false | null |
| Invalid embedded manifest identity binding | `run_error` | false | null |
| Resource or I/O failure | `run_error` | false | null |
| Conflict discovered before subsequent run-level failure | `run_error` | false | null |

The status ordering already established in SPEC L37 is appropriate:

```text
run_error > conflicted > incomplete > complete
```

The main requirement is to classify each underlying condition consistently.

## 8.3 Conflict-group verification

A particularly important missing fixture is:

| Delivery index | ID | Normalized business content |
|---:|---|---|
| 0 | A | X |
| 1 | A | X |
| 2 | A | Y |
| 3 | B | Z |

The correct result under SPEC L35 is:

| Delivery index | Disposition |
|---:|---|
| 0 | CONFLICT |
| 1 | CONFLICT |
| 2 | CONFLICT |
| 3 | VALID |

The first two attempts must not remain classified as `VALID` and `DUPLICATE` after the global group is found to contain conflicting content.

The report should contain:

- One conflicted logical identity, A.
- Two distinct business content hashes for A.
- Three physical conflict attempts.
- A globally uncertified snapshot.
- Null aggregate output.

This verifies the proposed two-phase reconciliation architecture and distinguishes it from a streaming first-observation-wins implementation.

## 8.4 Independent comparison order

I recommend that the verification harness distinguish the following checks, even when several fail simultaneously:

1. Approved baseline identity.
2. Input and manifest byte integrity.
3. Manifest structural and semantic validity.
4. Attempt identity and classification.
5. Logical identity membership.
6. Typed business content.
7. Conflict identity and distinct content.
8. Analytical aggregation.
9. Final certification state.

This matters because an input digest mismatch can otherwise mask missing verification logic.

For example, changing a record should cause the complete-file fingerprint to differ. A verifier that stops there has not demonstrated its ability to detect a substituted logical identity.

The mutation suite should include controlled cases where earlier integrity checks remain satisfied and the intended later detector must identify the defect.

---

# 9. Missing Verification Scenarios

The following scenarios supplement V01–V17. They can be incorporated into existing tests rather than creating a separate infrastructure project.

| ID | Priority | Test scenario | Expected behavior | Required evidence |
|---|---|---|---|---|
| X01 | P0 | Manifest logical ID differs from embedded recomputed identity | Deterministic manifest rejection | Status and manifest validation category |
| X02 | P0 | Manifest payload hash differs from embedded business content | Deterministic manifest rejection | Independently recomputed content digest |
| X03 | P0 | Duplicate expected logical IDs or delivery indices | `run_error` | Validation trace |
| X04 | P0 | Reuse dataset namespace with changed configuration and an approved prior binding | Reuse rejected by designated verification layer | Prior and current configuration fingerprints |
| X05 | P0 | Replace input and manifest consistently against an existing approved fingerprint | Original baseline acceptance fails | External fingerprint comparison |
| X06 | P0 | Shared generator/manifest unit conversion defect | Independent generator verification fails | Hand-derived expected measurements |
| X07 | P0 | Same identity contains X, X and Y across batches | All three valid attempts become conflicts | Attempt classifications and distinct hashes |
| X08 | P0 | Two different conflicting identities spanning several windows | All conflicts reported in stable order, aggregates null | Full conflict inventory |
| X09 | P0 | Conflict plus missing attempt or input hash mismatch | `conflicted` wins | Status precedence evidence |
| X10 | P0 | Valid record with foreign dataset and incorrect digest | `IDENTITY_MISMATCH` | Exact rejection reason |
| X11 | P0 | Valid JSON with decoded duplicate key, wrong version and missing fields | `DUPLICATE_KEY` | Cross-language outcome |
| X12 | P0 | Very long valid integer token within permitted line length | Approved domain-range classification | Oracle/implementation agreement |
| X13 | P0 | Leading-zero numeric syntax | Invalid JSON classification | Exact reason |
| X14 | P0 | 65,536 bytes followed by CRLF and 65,537-byte oversized line followed by valid input | Exact line-size behavior and parser recovery | Raw line digests and classifications |
| X15 | P0 | Semantic duplicate encoded with LF, CRLF and reordered fields | Content digest unchanged, physical fingerprints reflect actual bytes | Semantic and physical hash comparison |
| X16 | P0 | One-microsecond interval on either side of an analytical boundary | Correct interval-start bucket | Expected bucket IDs |
| X17 | P0 | Latest supported observation in final minute of 2099 | Explicitly supported boundary or documented rejection | Window-range validation |
| X18 | P0 | Unequal fine-window denominators, empty windows and different latency populations | Correct coarse recomputation | Exact additive totals and pooled population |
| X19 | P0 | Maximum measurement values where total exceeds unsigned 64-bit range | Exact decimal output | Three-record maximum-value fixture |
| X20 | P0 | Invalid manifest or run-level failure following an observed conflict | `run_error` precedence | Null aggregate output and run evidence |
| X21 | P1 | Curated snapshot containing only planned invalid attempts | Complete expected rejection accounting under declared policy | Exact status and empty aggregate behavior |
| X22 | P1 | Deeply nested input below line-size cap | Bounded deterministic rejection | Resource observations and reason |
| X23 | P1 | Oversized manifest with minimal JSONL input | Bounded failure with no certification | Resource and exit evidence |
| X24 | P1 | Noncanonical decimal strings in manifest | Rejected under approved grammar | Manifest negative fixtures |
| X25 | P1 | Different serialization of numerical output with equivalent value | Exact wire representation verified | Output-schema comparison |
| X26 | P1 | Mutation changes a repeated sample into a distinct-only population | Percentile or mean verification detects defect | Independent raw-population result |
| X27 | P1 | Reordered delivery positions with remapped manifest | Canonical output preserved, snapshot hashes may change | Separate physical/logical comparison |
| X28 | P1 | Interrupt input before EOF | No premature certification | Incomplete or run-error outcome according to actual failure mechanism |

---

# 10. Verification Strategy and Oracle Independence

## 10.1 Assessment of the clean-room Python oracle

The proposed independent Python oracle is appropriate for M1.

It provides useful separation from both production languages while remaining accessible to the project owner.

Its value depends on organizational independence and independent derivation of the expected behavior.

### Recommended responsibilities

| Component | Responsibility |
|---|---|
| Approved specification | Defines normative business and verification rules |
| Hand-calculated fixtures | Establishes small independently understandable truths |
| Python oracle | Independently applies the approved contract |
| Go generator | Generates deterministic observations and transport expectations |
| Rust core | Implements validation, reconciliation and aggregation |
| Verification harness | Compares actual results with approved expectations and records evidence |
| Owner | Approves semantic changes, golden updates and learning acceptance |

### Recommended sequencing

1. Resolve the specification findings.
2. Freeze the approved contract and hand-worked examples.
3. Prepare independent generator and analytical golden outputs.
4. Develop and review the clean-room oracle under the approved M1 workflow.
5. Validate the generator separately.
6. Validate the Rust core against curated inputs.
7. Validate the complete generator-to-core workflow.
8. Execute mutation and resource tests.
9. Conduct independent implementation review.
10. Obtain human milestone acceptance.

The independent oracle author should continue to avoid production code and production outputs while establishing expected behavior.

## 10.2 Mutation-test adequacy

The current V15 list is valuable. Each mutant should have an identified detector.

| Mutant | Expected detector |
|---|---|
| Average packet-loss percentages | Unequal-denominator golden fixture |
| Use zero for missing latency | Null-versus-zero fixture |
| Drop duplicate latency samples from percentile population | Repeated-value population |
| Incorrect nearest rank | Rank-edge populations around 20 and 100 |
| Use observation end for bucket attribution | Boundary fixture D |
| Include duplicate observations twice | Logical reconciliation and totals |
| Keep latest conflicting value | Global conflict fixture |
| Keep first conflicting value | Reversed-arrival conflict fixture |
| Ignore earlier equivalent duplicates when later conflict appears | X/X/Y classification fixture |
| Compare only observation counts | Equal-count missing/substituted ID fixture |
| Compare only logical IDs | Same-ID altered payload fixture |
| Ignore planned invalid attempts | Missing and duplicated rejection fixture |
| Use floating-point integer decoding | Adjacent large integer values above \(2^{53}\) |
| Use signed 64-bit sum | V12 maximum-value fixture |
| Generate incorrect units consistently in input and manifest | Independent hand-derived generator fixture |
| Ignore manifest provenance | Controlled replacement-pair test |

A mutant should fail a relevant semantic assertion. A failure caused exclusively by malformed output or an unrelated exception provides limited evidence about the intended property.

## 10.3 Arithmetic and parser library behavior

The project should independently establish that the chosen libraries preserve the approved contract.

Particular attention is warranted for:

- Python decoder handling of repeated names and oversized integers.
- Go and Rust handling of exact integer tokens.
- JSON handling of invalid UTF-8 and Unicode escapes.
- Timestamp acceptance beyond the approved lexical profile.
- Automatic newline conversion.
- Default parser buffering and recursion limits.

Existing primary documentation establishes that these behaviors can differ from the desired profile. The exact pinned dependency versions should be verified before relying on them.

---

# 11. Resource, Security and Learning Scope Assessment

## 11.1 Resource policy

The proposed 4 GiB working RSS and 2 GiB scratch ceilings are reasonable initial guardrails for this host.

They remain assumptions.

The six-week plan does not require demonstrating large-scale performance during M1.

Recommended M1 verification progression:

| Workload | Purpose |
|---|---|
| Hand-calculated fixtures | Semantic understanding |
| Small deterministic generated dataset | Reproducibility and interoperability |
| Curated negative cases | Validation and conflict correctness |
| Larger bounded generated dataset | Resource profile and reconciliation |
| 100,000 attempts, subject to resource confirmation | Maximum supported attempt-count exercise |
| Synthetic limit-plus-one inputs | Safe failure verification |

The current verification plan permits the maximum dataset run subject to resource availability. That is sensible.

If the maximum run is deferred, the evidence should explicitly distinguish:

- Verified behavior at the executed size.
- Analytically established bounds.
- Untested operational capacity.

## 11.2 Security and trust

The v0.3 threat model is appropriate for a local offline learning milestone.

The strongest existing controls are:

- Synthetic-only data.
- No network services.
- Strict input bounds.
- No embedded operational secrets.
- Sanitized errors.
- Independent oracle isolation.
- Owner-controlled baseline approval.

The remaining security-relevant M1 concerns are primarily input-resource limits, diagnostic sanitization and trustworthy comparison of approved fixture artifacts.

No authentication platform, production security infrastructure or network security experiment is justified during M1.

## 11.3 Feasibility of the M1 learning schedule

The current M1 estimate is four to five learning days.

That remains ambitious given the combined scope:

- Deterministic Go generation.
- Strict lexical JSON validation.
- Rust domain modeling.
- Two-phase conflict classification.
- Manifest validation.
- Exact aggregation.
- Clean-room oracle.
- Property tests.
- Mutation tests.
- Resource evidence.
- Owner hands-on exercises.

The six-week flexible project horizon makes this acceptable as a planning hypothesis.

I recommend organizing M1 around four acceptance checkpoints.

| Checkpoint | Focus | Evidence |
|---|---|---|
| M1-A | Approved fixtures and independent reference | Frozen golden inputs, calculations and expected outputs |
| M1-B | Generator and wire validation | Exact generation and rejection behavior |
| M1-C | Logical reconciliation and analytics | Conflict, closure, weighted math, percentile and window evidence |
| M1-D | Verification and learning | Mutation results, resource profile, independent review and owner exercise |

These checkpoints can remain within M1. Additional Linear issues or architectural milestones are optional.

The approach preserves the educational progression without introducing additional infrastructure.

---

# 12. Consistency With Approved ADRs

| ADR | Alignment | Assessment |
|---|---|---|
| ADR-001 — Source identity and immutability | Strong | Identity and payload encoding agree. Both digest vectors independently match. Global conflict preservation is correctly represented. |
| ADR-002 — Metric mathematics and windows | Strong | Interval-start attribution, exact arithmetic, weighted loss, null latency and nearest-rank percentiles agree. Window-edge and V14 clarifications remain. |
| ADR-003 — Time, fixtures and independent verification | Substantial | EOF closure, physical attempts, expected logical content and independent verification are incorporated. Manifest validity and external expectation trust need clarification. |
| ADR-004 — Phased delivery and learning | Strong | M1 remains offline, synchronous and educationally focused. Future integration decisions remain appropriately deferred. |

## 12.1 Previously identified risks that are adequately addressed

I would consider the following design issues closed for M1:

- Stable source-generated identity.
- Explicit business-content hash versioning.
- Immutable logical observations.
- Clear distinction between malformed identity and same-ID conflict.
- Dataset-global conflict suppression.
- Cross-batch reconciliation before certification.
- Nullable latency semantics.
- Weighted packet loss.
- Exact percentile definition.
- Checked wide arithmetic.
- Interval-start attribution.
- Separation of historical event time and operational time.
- Independent hand calculations and clean-room reference direction.
- No mandatory Kafka, databases or async runtime in M1.

These decisions should not be reopened in response to the remaining findings.

---

# 13. Decisions That Can Remain Deferred

The following are correctly outside the scope of this specification review.

| Decision | Appropriate milestone |
|---|---|
| Kafka client selection, partitioning and consumer lifecycle | M2 |
| Broker timestamp policy and retained replay behavior | M2 |
| Production sink batching and acknowledgment | M2 |
| ClickHouse physical storage and canonical query strategy | M2 |
| Database-specific conflict evidence | M2 |
| Async processing and task supervision | M2 |
| Historical metadata and freshness API | M3 |
| Database benchmark durability equivalence | M4 |
| TimescaleDB operational adoption | M4 or later |
| Large-scale performance optimization | M4–M5 |
| VictoriaMetrics comparison | M5 |
| Kubernetes and replicated failure experiments | M6 |
| AI operations tools and held-out evaluations | M7 |
| Cumulative counters, availability, sketches and mutable corrections | Separate approved extensions |

The M1 domain contract should support future integration without attempting to solve these concerns prematurely.

---

# 14. Remaining Empirical Work

The following evidence cannot be established through document review and must remain future implementation acceptance work.

| Capability | Evidence still required |
|---|---|
| Cross-language identity generation | Go and Rust agreement with independently calculated vectors |
| Strict wire validation | Executed shared positive, negative and compound fixtures |
| Generator determinism | Independently reproduced event and manifest bytes |
| Manifest handling | Structural, semantic and resource-boundary tests |
| Logical reconciliation | Executed missing, unexpected, duplicate and conflict cases |
| Exact arithmetic | Executed maximum inputs and large-value preservation |
| Certification | Full approved status and precedence matrix |
| Independent oracle | Separately authored and reviewed reference results |
| Mutation strength | Demonstrated detection of targeted incorrect behavior |
| Resource safety | Peak memory, scratch use and safe limit failures |
| Reproducibility | Recorded tool versions, commands and input/output fingerprints |
| Rust learning | Owner explanation and independent defect correction |
| Implementation quality | Independent post-implementation review |

No positive runtime or performance claims should be inferred from this report.

---

# 15. Recommended Specification Approval Checklist

## 15.1 Mandatory before implementation planning authorization

- [ ] Resolve M1-01 by freezing the manifest grammar and semantic validation rules.
- [ ] Resolve M1-02 by identifying the authoritative prior namespace binding or revising V01's scope.
- [ ] Resolve M1-03 by defining certification relative to independently approved expectations.
- [ ] Correct V14's nested-window equivalence requirements.
- [ ] Separate reachable arithmetic failures from analytical bounds and unit-level checked arithmetic tests.
- [ ] Approve the exact analytical and diagnostic output model.
- [ ] Clarify generator byte-replay obligations and add independently approved generator examples.
- [ ] Define manifest, nesting and resource-boundary requirements.
- [ ] Confirm timestamp and analytical window endpoint behavior.
- [ ] Approve the additional compound rejection and certification status cases.
- [ ] Record the revised specification and verification-plan fingerprints.
- [ ] Confirm local Git baseline and resource assumptions under owner authorization.
- [ ] Obtain explicit human M0 exit and M1 specification approval.

## 15.2 Required before implementation evaluation

- [ ] Freeze hand-calculated golden values and canonical test artifacts.
- [ ] Establish the separate clean-room oracle authoring process.
- [ ] Record implementation and oracle dependency versions.
- [ ] Define exact build, lint, test and comparison commands.
- [ ] Define expected CLI exit behavior.
- [ ] Establish the mutation-to-detector mapping.
- [ ] Distinguish trusted fixture expectations from generated metadata.
- [ ] Establish evidence retention and independent implementation review procedures.

## 15.3 Explicitly unnecessary for M1 approval

- [ ] Kafka installation or experiments.
- [ ] Database installation or storage-schema design.
- [ ] Docker environment setup.
- [ ] Async Rust implementation.
- [ ] Database benchmark results.
- [ ] Distributed deployment decisions.
- [ ] AI agent implementation.

These remain later-milestone responsibilities.

---

# 16. Final Recommendation

## Decision

**CHANGES REQUIRED — focused specification amendments before implementation planning.**

The architecture remains approved in principle. I found no reason to reopen the consolidated Round 2 architectural decisions.

All four supplied SHA-256 vectors independently match. The published weighted calculations, percentile examples, interval-start attribution and widened integer sums are correct.

The remaining work should be concentrated in the M1 telemetry specification and verification plan.

### Highest-priority amendments

1. **Make the manifest a complete normative contract.** Define its schema, internal consistency rules and expected error classifications.
2. **Define the information required to detect dataset namespace reuse.** An isolated verifier cannot infer previous configurations.
3. **Clarify the scope of certification.** Internal snapshot reconciliation and independently approved dataset correctness require distinct evidence.
4. **Make every mandatory verification property mathematically precise.** Correct nested-window equivalence and arithmetic overflow expectations.
5. **Freeze independently reproducible generator, output and negative-test examples.**

### Recommended review path

After these corrections, conduct a focused review of the amended specification sections and acceptance matrix.

A third full architecture review is unnecessary.

### Most important engineering principle

M1 will become the reference against which later Kafka delivery, ClickHouse canonicalization, historical replay and database benchmarks are evaluated.

Its primary responsibility is to establish a trustworthy and independently reproducible definition of correctness.

The proposed architecture now supports that goal. The remaining specification amendments should ensure that a successful M1 verification result has one precise, demonstrable meaning.

---

**Independent XIA-143 specification review concluded.**

All six required local fingerprints match XIA-142. The repository and Linear remain unchanged. No implementation was performed, no services were started, and no M0 exit or M1 implementation authorization has been assumed.
