# NetworkPulse M1 implementation plan review

**Reviewer** Codex · **Model** GPT-6 · **Date** 2026-12-30 · **Linear** XIA-145  
**Verdict** CHANGES REQUIRED · **Ready for owner approval** No

## Executive summary

The Go generator, synchronous Rust evaluator and independent Python reference fit M1. The checkpoint split, global conflict rules, exact arithmetic and distinction between snapshot certification and fixture acceptance are sound. Plan revision 0.1 needs changes before it can guide implementation. Its per-case harness can trust an edited expected result, its mandatory coverage check can pass on labels alone, and several fault tests can pass without observing the behavior they claim to verify. The plan also needs to make entry approvals explicit and resolve the manifest window-count precedence in PI-1.

A bounded byte scanner is justified by E01. The proposed passes provide a reasonable starting point, with acceptance contingent on explicit phase boundaries and a memory budget that covers duplicate-key tracking, typed decoding and the complete verification run. The proposed tool pins are credible. Native Rust installation, first lockfile resolution and actual capacity remain gated work.

## Verified baseline and fingerprints

The working tree was clean at review entry. `HEAD` was the requested review commit `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0`. The brief’s approved-input commit `6f8dace33df54dcb4038cede5442052610baad5e` is an ancestor. The plan and brief are committed at the review snapshot, and their Git blobs match the supplied hashes. The approved guidance, design, contract and golden v1 files listed below are byte-identical across the two commits. This reconciles the brief’s historical uncommitted-plan note while preserving both references.

All twelve local SHA-256 values matched the supplied fingerprints before technical review.

| File | Verified SHA-256 |
|---|---|
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |
| `docs/plans/M1_IMPLEMENTATION_PLAN.md` | `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f` |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_BRIEF.md` | `6ae5c1b319ea8c6f245d57d03271696092decf6871a705c71cfba16ad3f52c82` |

Citations below use **Spec** for the telemetry core v0.4, **VPlan** for the verification plan v0.4 and **Errata** for the owner-approved supplement. Priority follows the brief. Each finding also identifies whether the issue is a contract or approval violation, an implementation or verification risk, or an optional improvement.

## Findings

### P0-1 · Entry requirements omit explicit M0 and M1 specification sign-offs

**Approval rule.** Plan §§1, 6, 7.2 and 15 describe approval of the plan, separate M1-A authorization and A–D checkpoints. The entry sequence has no explicit check for recorded owner confirmation of the local baseline and host assumptions, final M0 exit, and final M1 specification sign-off. The review brief’s statement that the architecture and specification are approved settles the review scope. The pinned Errata still lists distinct operational sign-offs. Following §15 after a plan approval and a generic “start A” could begin A1 or oracle work without the required prerequisites. A freeze commit, later implementation commits and the scratch exercise branch also rely on explicit authorization for the relevant Git actions. See Errata “Exit and remaining evidence,” Spec §7, VPlan §5, Master Plan §§6 and 9, ADR-004 and AGENTS.md.

**Fix and verification.** Add a single entry checklist before A1 with owner-recorded references for the local baseline and resource assumptions, M0 exit, final M1 spec sign-off, the approved plan hash and a separate M1-A authorization. Name the local Git actions authorized at each gate. Keep D2 installation, package downloads and any rustup update behind the corresponding owner authorization and Gate A. Verify that plan approval alone, or M1-A authorization with an unrecorded M0/spec prerequisite, leaves A1 blocked. No completed owner approvals are inferred in this review.

### P0-2 · Per-case comparison can trust substituted expected output or acceptance metadata

**Specification and verification violation.** Plan §6 A8 names a fingerprint table, but its per-case sequence checks only input and manifest before reading `expected.json`; §10 lists the checksum target and the harness target separately. An incorrect result can pass if somebody replaces `expected.json` with that result and runs the harness directly. Updating a mutable fingerprint table or the namespace catalog beside changed fixtures has a similar effect if the approval root is taken from the working directory. VPlan §§1 and 5, Spec §§1 and 5.5 and ADR-003 require externally approved fixture and expectation fingerprints and a previously approved typed namespace tuple.

**Fix and verification.** Make each acceptance entry point verify the fixture and expected bytes, the applicable contract pins, and the approval artifacts against the owner-approved freeze revision or equivalent pinned evidence. Apply the same rule to deterministic recipes, with pinned recipe/output expectations. Compare the namespace catalog before blessing a new normal fixture. Use two isolated negative controls. A different internally certifiable pair with the original namespace tuple should fail the original input/manifest fingerprint check. A candidate whose bytes match the control’s own pinned fingerprints but whose known tuple differs should fail the approved binding check. Also test changed expected bytes and changed approval metadata. A control must fail on the intended check, and the baseline must pass.

### P0-3 · PI-1 puts a cross-field check ahead of the aligned window-count cap

**Specification precedence.** Plan §§7.1 and 12 order the generator configuration product before counting windows. Errata E01 step 4 puts schema, scalar bounds and profile rules before window validation, then remaining semantic cross-field checks after it. Spec §4 places the product condition in the generator configuration description, but the condition relates two individually legal scalars. Treating every rule about normal configuration as an early profile rule would also risk pulling the grid and other explicitly late checks forward.

A normal manifest can have `node_count="2"` and `observations_per_node="50001"`, legal scalar values and profile shape, both list lengths within their caps, and a legal aligned span of 100,001 windows. The plan returns `MANIFEST_INVALID`. Under the E01 cross-field ordering, the expected result is `RESOURCE_LIMIT`, exit 4, full manifest hash and null input hash. An illegal individual scalar or an unaligned span still gives `MANIFEST_INVALID` before the count check. An in-cap aligned span with the bad product gives `MANIFEST_INVALID` at semantic validation.

**Fix and verification.** Move the product check to the semantic phase in the plan and oracle cases. Record this reading of the profile-rule boundary with the owner. If the owner intended an early product exception, get a narrow written clarification before freezing the affected expectations. Add the three controls above, holding other earlier phases legal. Apply the same split to item schemas versus recomputation. A correctly shaped but incorrect payload hash must wait for semantic checks, while a malformed scalar hash belongs to the earlier shape phase.

### P0-4 · Coverage labels can pass with required subcases absent

**Verification contract violation.** Plan §§7.2, 8 and 9.1 require one case for each V/E label. VPlan §2 and Errata E01–E05 require specific combinations and assertions. For example, `xxy-across-windows` and `yxx` can both pass while the reversed ordering is never exercised across boundaries. A V07 case with one changed attempt and a mismatched input digest can pass on status alone while the evaluator skips logical content comparison. A V03 case per truth-table row can select just one of several independent defects in that row. The coverage table below identifies the other gaps and the assertions that distinguish them.

**Fix and verification.** For Gate A, map each mandatory subcase to a named case or parameter and to the observable it must assert. Reuse fixtures and variants where the same case proves several predicates. Freeze exact expected results or independent expected assertions, including the mismatch lists, order, nullability and process outcome. Check that removing an independently required variant, such as the valid foreign-dataset row or a cross-batch reversed conflict, leaves an explicit coverage failure even with the parent V label present.

### P0-5 · Failure tests and several mutant mappings can accept the wrong failure

**Verification contract violation.** Plan §§6 and 9 run every case through file fingerprints and strict JSON comparison. Usage and failed stdout have no accepted JSON to compare, and missing-file cases have no bytes for that path. As written, a harness could report success simply because the same generic preflight or JSON error rejected each control. V18’s absent input path checks reason precedence, while a program that tries to open input, ignores the error, and then rejects the manifest would still pass it. The attempt-cap mutant can keep reading/hashing and discard its digest before returning the exact expected cap result. See VPlan §2 V15/V16/V18 and status assertions, Spec §§5–6 and Errata E01/E05.

**Fix and verification.** Define distinct expected process outcomes for normative results, usage failures and output failures. For missing paths use a frozen recipe that intentionally leaves the path missing, and check the exact normative I/O result. For usage, assert exit 4, empty stdout and sanitized stderr. For output failure, use a valid control that succeeds with normal stdout, then reproduce a closed-reader pipe deterministically and require exit 4 plus harness rejection of any partial or unusable result. A signal, crash or generic preflight error fails the case. Add an injected input opener for manifest rejection and a counting/failing reader that detects a further read after the definitive cap. For mutants, record exact case IDs, baseline success and the changed field, process outcome or reader assertion that kills each patch. For example, an `i64` sum mutant must produce a normal but wrong result or typed error rather than panic. A namespace-check mutant must reach the binding check in the unmodified harness, and a dataset-check mutant needs an otherwise valid foreign row. Rerun the unmodified suite after the mutations.

### P1-1 · The scanner and verification processes need bounded allocation plans

**Implementation and resource risk.** Plan §§7.1, 9.3 and 10 avoid a full manifest JSON tree. Pass 2 can still allocate millions of entries for a legal, very wide object that will be rejected for schema in pass 4. A single decoded key or scalar can also approach the raw manifest size before its field bound is checked. Padding a small manifest to 128 MiB exercises raw buffering, while producing little allocation pressure in those passes. At the opposite end of the pipeline, parsing expected and actual maximum-size results into separate Python object trees while capturing subprocess output, or retaining scratch build trees across mutants, can defeat the combined verification budget. A post-run peak or disk check cannot stop an over-budget process during the run. See Spec §4, VPlan §§2 and 5, Errata E01 and the Threat Model resource policy.

**Fix and verification.** Specify bounded lexical state, a memory accounting approach for decoded-key tracking and large tokens, and bounded typed decoding of the validated lists. Reuse source spans when practical and release pass-specific or raw buffers when their data is no longer needed. Preserve decoded-key equality and avoid introducing a smaller undocumented wire limit. Before applicable limit runs, budget the harness plus child working set and all live scratch, including recipes, stdout and mutant builds. Stream large recipes, bound capture and writes, clean up one case or mutant before starting the next, and stop on a budget breach. At Gate B profile a dense malformed manifest and a legal populated manifest as well as a space-padded manifest. At Gate D measure the large-result path, including the harness. Use owner-dispositioned unmeasured capacity if available resources prevent a run.

### P1-2 · Code separation needs an independent derivation and a clean correction path

**Verification risk.** Plan §§5–6 separate authors, languages and commits, which prevents direct reuse when the reading boundary is enforced. Two authors can still share a wrong interpretation. For example, a second calculation using OpenSSL and `bc` can confirm every result from reference-generated preimages while both use the same wrong sequence or field label. An oracle fix from a freeze checkout can acquire the same dependency if its author receives a production diff or actual output as a target. See Spec §§1 and 5.5, VPlan §1 and Errata E04.

**Fix and verification.** Give the oracle author the allowlisted contract, approved fixtures and independent hand-work requirements in a fresh session. Record access scope and provenance along with the freeze revision. Derive golden v2’s preimages, order, expected metric values and byte claims independently of `refgen.py` before comparing both derivations. Use hand assertions for representative lexical and precedence cases in addition to aggregate math. Route later discrepancies through contract clauses and independently derived counterexamples, with any changed oracle expectations reviewed and re-fingerprinted by the owner. At Gate A, check agreement and provenance, then freeze before production work starts. A first production commit after the freeze supports the ordering evidence.

### P1-3 · The build bootstrap has no producer for the first lockfile

**Implementation and approval risk.** Plan §§3, 7.2 and 10 make the first online dependency step `cargo fetch --locked`. The reviewed baseline contains no Rust crate or lockfile. The approved M1-A order also defers the crate until after the reference freeze. A missing lockfile fails `--locked`. Separately, one global Makefile export alone leaves the scratch mutant runner and direct learning commands vulnerable to using the older toolchain if called outside Make. See VPlan §5, Master Plan §3 and AGENTS.md. [Cargo fetch](https://doc.rust-lang.org/cargo/commands/cargo-fetch.html)

**Fix and verification.** In authorized M1-B, create the minimal Cargo manifest, arrange the approved first resolution and review the resulting lockfile, then fetch the locked graph if needed. The initial resolution can require registry access. Explicitly include it in the same scope as the installation and fetch decision. Run all later commands with the locked, offline graph and explicit native toolchain, including mutants and the owner exercise. Record the lockfile hash, feature set, licensing, compiler/Cargo versions and selected host. Declare the actual nested Go module and build/output locations used by the harness. Verify an offline build, test and lint from a clean checkout with the populated cache and the pinned tools. A missing pin, component or cache entry should produce a visible setup error. [Cargo generate-lockfile](https://doc.rust-lang.org/cargo/commands/cargo-generate-lockfile.html) · [Rustup overrides](https://rust-lang.github.io/rustup/overrides.html)

### P1-4 · Two renames can overwrite output and do not publish a pair atomically

**Implementation risk.** Plan §§4 and 7.3 promise no overwrite and describe writing two temporaries and renaming them. A destination created after a pre-check can be replaced by Go’s `os.Rename`. If both output flags resolve to the same absent path, two renames can leave only the manifest even though the generator returns success. A reader or interruption can also observe the interval between renames. Spec §1 requires valid configuration before publishing and an input/manifest pair on success. See also ADR-003 on immutable snapshot evidence. [Go os.Rename](https://pkg.go.dev/os#Rename)

**Fix and verification.** Reject aliased output destinations, validate before publication, and use no-clobber publication for each prepared file. Document the pair’s completion boundary as generator success and make cleanup on ordinary second-publication failure explicit. Keep recovery scoped to local files the invocation owns. Test existing and newly occupied destinations, equal or aliased paths and injected second-publication failure. Require correct exit status and preservation of pre-existing bytes.

### P2-1 · Mark the two Git references explicitly in the next plan revision

**Optional provenance clarification.** Plan header and Brief §1 refer to the approved-input commit, while the review request pins a later commit that contains the candidate plan and brief. The verified ancestry and unchanged approved files resolve this review’s reference discrepancy. In the revised plan or its review request, label the approved-input commit and the plan-under-review commit or file hash separately. Verify that an independent reviewer can reproduce both pins without assuming the plan is uncommitted.

### P2-2 · Pin only the tool features the plan uses and make property failures replayable

**Optional tooling improvement.** Plan §§3, 8 and 10 give exact direct versions. The current `proptest` default adds fork/timeout and bit-set features that the listed properties do not inherently need. The `sha2` default includes OID and allocation-related features. A direct `serde` dependency is appropriate if the result types derive serialization. Declare features intentionally during B1 and use the exact Python path or check its version at launch. Record property seeds or saved regressions and use bounded inputs. Verify the resolved feature graph and reproduce a failing seed through the pinned commands. See AGENTS.md and VPlan §5. [Proptest feature declarations](https://github.com/proptest-rs/proptest/blob/v1.12.0/proptest/Cargo.toml) · [SHA-2 feature declarations](https://github.com/RustCrypto/hashes/blob/sha2-v0.11.3/sha2/Cargo.toml)

**P3** No findings.

## Answers to the ten review questions

### 1. Coverage

The current mapping covers every parent label. The following checks are needed to make the individual requirements demonstrable. Existing case names can be retained when their inputs and assertions provide the required distinction.

| Requirement | Assessment and required assertion |
|---|---|
| V01 | The two goldens, replay, node-order case and four generator vectors are useful. Explicitly vary only the namespace, assert different IDs with unchanged generator measurements, and check omission of `ingested_at`. Check repeated fixed invocation and fixed-clock now-relative replay against exact independently expected bytes for both files. Isolate input/manifest fingerprints from prior namespace binding as in P0-2. |
| V02 | Both published ID and payload vectors are required. The named equivalence, changed-business and old-ID cases can cover the distinctions if they compare typed values, payload hashes, exact dispositions and the full result. Test field order and changed `ingested_at` as independent equivalent variants. |
| V03 | Expand each multi-variant truth-table row. Include BOM and UTF-16, malformed UTF-8/escape/surrogate, nonstandard constants, non-object/blank/trailing, escaped and nested duplicates, wrong/missing/noncanonical version, wrong case and null `ingested_at`, signed/fraction/exponent/leading-zero/huge numbers, adjacent-category pairs, and valid foreign versus wrong-ID foreign. Each single fault needs an otherwise legal record or an isolated first-reason assertion. A positive token over Python’s default 4,300-digit conversion cap gives useful evidence beyond the mandatory 400-digit example. |
| V04 | Named framing cases cover the required boundaries if the exact-cap CRLF row is otherwise valid and the standalone CR at EOF contributes to both size and content digest. Compare exact line and file hashes, no phantom final attempt, and delivery of the valid row after an oversized row. For LF-to-CRLF with the old manifest, assert matched attempt rows and a mismatching input digest. |
| V05 | Specify a valid number above `2^53` in the parser assertions, or explicitly credit V12’s adjacent values for this. Assert exact typed magnitude and the distinct lexical and domain reasons. Use an earliest legal interval start at midnight on 2000-01-01 with a later `observed_at`. An observation at midnight with a positive interval necessarily underflows the event domain. Exercise the latest legal observed time separately. |
| V06 / E02 | Test both orderings with versions on opposite analytical windows and on opposite read or processing boundaries. Assert every valid attempt’s disposition, all conflict IDs and sorted distinct hashes. For equivalent repeats and precisely planned malformed same-ID input, assert one canonical observation and aggregates. For the malformed row, assert `DOMAIN_RANGE` and null ID, then vary only the planned reason. |
| V07 | Add an unexpected distinct logical ID and an equal-count substitution with missing and unexpected IDs. Isolate a same-ID content mismatch with the physical digest and attempt expectations still matched. Check exact union rows with absent-side nulls, invalid null IDs and sorted diagnostics in both directions. |
| V08 | The cases have the right shape for the four statuses. Credit the missing/extra/hash controls explicitly and include planned conflict without actual conflict, which is incomplete. Inject I/O after reading conflicting versions as well as the cap case, and check failure before EOF and all nullability rules. |
| V09 | The named cases cover the boundary choices. Assert entire observations and samples in exactly the start bucket, including the consecutive buckets around 12:01. A split or double attribution must fail on counts and sums. |
| V10 | Assert the exact object `1/100` and a null whole ratio for zero sent. Also preserve the independently worked `10/100` case, which distinguishes unreduced from reduced ratios. |
| V11 | The population sizes are present. Assert both ranks, exact latency sum/count/mean and null versus numeric zero. Use repetitions that distinguish the rank or sample count, such as nineteen 1s and one 100, where p95 is 1 and p99 is 100. |
| V12 | Assert the two exact published sums `18446744073709551614` and `27670116110564327421`, and the values around `2^53`, as canonical decimal strings. The fixture should use legal independent observations so deduplication cannot reduce the population. |
| V13 | Use exactly reconciled planned invalid attempts for the empty-logical fixture and assert zero totals, null ratios/ranks and complete coverage in every empty bucket. Assert both analytical endpoints, including a legal bucket starting before 2000 that contains the earliest possible interval start. Assert out-of-range diagnostics both alone and with conflict. |
| V14 | Make read chunk and processing segmentation explicit, including a multiversion group across segments as in V06. Use the same included events across nested ranges with unequal denominators, repeated samples and an empty bucket. Assert conserved totals, pooled percentile and recomputed ratio and mean, with provenance differences allowed after a remapped permutation. Use the independently worked VPlan populations to detect averaging. |
| V15 | The mutant families cover the requested directions if the exact detector mappings and failure reasons in P0-5 are recorded. Keep the clean rerun. |
| V16 / E03 | Distinguish accepted maxima from limit-plus-one. Exercise record depth 32/33 and manifest depth 32/33, each recognized list at 100,000/100,001, actual attempts, windows and both raw byte ceilings. Add an LF-only 100,001st record, a read failure from each file before a definitive cap, and an observed no-more-reads assertion for cap abort. Keep the delimiter-less drain, checked overflow injection and both process controls for output failure. |
| V17 | The tasks cover lint, build, tests, evidence and exercise. Use the resolved native toolchain and executable paths and capture the approvals, exact commands and owner’s exercise evidence. |
| V18 / E01 | Enumerate the rule families and E01 controls (a)–(e) as individual assertions. Include wrong/missing/extra/duplicate keys, versions/profile nullability, noncanonical scalar values, embedded ID/hash, foreign dataset, grid and bounds, duplicate IDs, index gaps and duplicates, invalid planned attempts, both list caps and window precedence. Add true opener observation after manifest rejection. Keep an internally valid but inaccurate manifest control so the harness distinguishes manifest rejection from incomplete or conflicted evaluation. |
| E04 | The candidate dimensions and parameters match the Errata. Freeze independently derived exact JSONL and manifest bytes, expected result and hashes. Verify both latency populations and more than one bucket, and compare the logical ID order to delivery order before exercising the sort mutant. |
| E05 | The planned exit is correct. Add malformed arguments with otherwise valid arguments surrounding them, including a missing value or unexpected positional token. Assert exit 4, empty stdout and sanitized stderr. Preserve a correctly evaluated conflict as the exit-2 control. |

### 2. Expected statuses, reasons, exit codes and hashes

The §7.3 evaluator exit table agrees with Spec §6 and E05. The sequence in §9.1 for V06/E02 is correct given the planned attempt details, as is V13 with legal test inputs. For `x-plus-malformed`, the malformed attempt has null ID and `DOMAIN_RANGE`. The manifest’s changed planned reason in the negative variant yields `incomplete` with null aggregates. An actual conflict wins over hash/attempt mismatches and out-of-range IDs, until a run-level failure supersedes it. The two planned row limit cases in §9.3 can certify after complete EOF and exact reconciliation. They need explicit reasons `LINE_TOO_LARGE` for 65,537 content bytes and `INVALID_JSON` for row depth 33. At exactly 256 MiB with the planned oversized row, check a full-file hash and `complete`/0.

For fault cases, freeze the following full-result assertions wherever the process can emit a result. All normative `run_error` cases exit 4 with `certified=false` and null reconciliation and aggregates.

| Condition | Reason or process result | Dataset ID | Manifest hash | Input hash |
|---|---|---|---|---|
| Missing/unreadable manifest or injected read error before complete EOF and before cap excess | `MANIFEST_IO` | null | null | null |
| Manifest raw cap exceeded | `RESOURCE_LIMIT` | null | null | null |
| Fully read manifest with malformed JSON, earlier syntax/encoding fault, or an in-cap contract violation | `MANIFEST_INVALID` | null | full | null |
| Fully read manifest with depth-33 first, overlong recognized array, or valid over-cap aligned window count | `RESOURCE_LIMIT` | null | full | null |
| Accepted manifest, input missing or read interruption before definitive excess | `INPUT_IO` | validated ID | full | null |
| Accepted manifest, actual byte or attempt cap exceeded | `RESOURCE_LIMIT` | validated ID | full | null |
| Arithmetic error after successful EOF for both files, if injected at that layer | `ARITHMETIC_ERROR` | validated ID | full | full |
| Usage or output failure | Exit 4 with no accepted result. Usage has empty stdout | — | — | — |

PI-1 is the precedence correction in P0-3. For an arithmetic unit test, assert the typed error at the accumulator and the exit mapping separately.

### 3. Independence

The independent author, language and freeze-before-code order are appropriate. The hand calculations and independently derived golden v2 must anchor the shared interpretations that commit order cannot prove. E01 phase ordering, the source of generator preimages and the distinction between canonical observations and physical attempts are useful points to check independently. Keep later corrections within the same reading boundary. Python’s standard decoder confirms the plan’s concerns about constants, surrogate handling and duplicate names. The integer conversion ceiling also supports lexical range checks. The oracle can choose its own implementation, provided it preserves the contract, including byte-order validation. [Python JSON compliance](https://docs.python.org/3.14/library/json.html#standard-compliance-and-interoperability) · [Python integer conversion limits](https://docs.python.org/3.14/library/stdtypes.html#integer-string-conversion-length-limitation)

### 4. Parser design

The four passes can implement E01 if manifest reading first obeys the raw cap and records a hash only at successful EOF. Scan syntax, encoding and opening depth in actual byte order. Reject decoded duplicates after that scan, then require an object and count both recognized root arrays before inspecting element shape or other shapes. Missing or wrong-type list fields are handled in the schema phase. Within the final pass, preserve the schema/scalar → window validity → window count → semantic order described in P0-3. Keep the row-level error ladder separate. A depth-33 opening token after an already definitive encoding or lexical error leaves `MANIFEST_INVALID`; swapping their positions yields `RESOURCE_LIMIT` with the same hash availability.

The tree estimate is reasonable as an order-of-magnitude argument. Roughly 67 million minimal values at 32 bytes each approach 2 GiB before spare capacity, source bytes or retained structures. The node size is an assumption and the estimate supplies no bound for the duplicate-key pass. A narrowly scoped Rust byte scanner is justified. Use one lexical walker to drive the necessary passes, and reserve `serde_json` as a comparison aid for an overlapping legal subset. Its documented source recursion counter starts at 128 and ordinary numeric deserialization is unsuitable as a verdict for every arbitrary-length number token. [serde_json 1.0.157 deserializer source](https://github.com/serde-rs/json/blob/v1.0.157/src/de.rs)

### 5. Harness and mutants

Yes, the harness can pass incorrectly or reject a test before reaching the intended assertion. Address P0-2, P0-4 and P0-5 before relying on its results. Add exact-type self-tests including boolean versus numeric version, duplicate decoded keys, malformed or trailing output, and a valid-looking JSON result with the wrong process status. Validate generator byte comparisons with the E04 sort mutant and the shared wrong-unit mutant. Use the lower-index disposition to kill the omitted-duplicate mutant, a matching physical ledger with changed logical content to kill ID-only comparison, and the LF/CRLF content hash to kill the CR mutant. Use the expected earlier reason for each precedence swap and a good normally evaluated conflict for the usage-exit distinction. Harness mutants should demonstrably allow the tampered control through the targeted gate. Every mutant needs a passing unmodified counterpart and a specific observed difference.

### 6. Order and gates

Keep A → B → C → D. Within A, derive hand controls and independent generator claims before comparison, and freeze case definitions, expected values, approval artifacts and evidence together. Within B, finish the CLI usage path, Go byte tests and parser tests independently of the full evaluator result. C supplies the end-to-end implementation and exact comparison. Schedule C7’s smaller mutation checks where their detectors are available and run the complete sequence at D. The two gaps are the entry approvals in P0-1 and bootstrap ordering in P1-3. Each affected gate should name the artifacts and authorizations it consumes.

### 7. Tools

- **Versions.** Verified local Go 1.27.5 on darwin/arm64, Homebrew Python 3.14.11 as arm64, and installed Rust 1.62.0 with host `x86_64-apple-darwin` on an arm64 macOS host. Rust 1.101.0 is a stable release dated 2026-12-24 and the native host target is supported. Six days on stable is reasonable for this project if the pinned install and offline smoke check pass. [Go downloads](https://go.dev/dl/) · [Python 3.14.11](https://www.python.org/downloads/release/python-31411/) · [Rust 1.101.0 announcement](https://blog.rust-lang.org/2026/12/24/Rust-1.101.0/) · [Rust platform support](https://doc.rust-lang.org/rustc/platform-support.html)
- **Dependency pins.** The registry lists all four proposed versions as published and unyanked. The declared minimum Rust versions are 1.88 for `sha2` and `proptest`, and 1.71 for `serde` and `serde_json`. The direct versions are compatible on paper with Rust 1.101.0. `serde_json`’s `serde_core` range admits the version pinned by `serde`. The exact transitive graph and native build remain for B1. Runtime scope is lean, with the feature reductions in P2-2 available at that checkpoint. [SHA-2 index](https://raw.githubusercontent.com/rust-lang/crates.io-index/master/sh/a2/sha2) · [Serde index](https://raw.githubusercontent.com/rust-lang/crates.io-index/master/se/rd/serde) · [Serde JSON index](https://raw.githubusercontent.com/rust-lang/crates.io-index/master/se/rd/serde_json) · [Proptest index](https://raw.githubusercontent.com/rust-lang/crates.io-index/master/pr/op/proptest)
- **Rust selection.** A host-qualified rustup toolchain name and an explicit `RUSTUP_TOOLCHAIN` are appropriate on this mixed-architecture Mac. Check the actual compiler host, native executables and fmt/Clippy availability before recording resource evidence. The proposed installation through the existing Intel rustup has yet to be exercised. A crate `rust-version` is a minimum version; the explicit environment pin selects the tested release. [Rustup toolchains](https://rust-lang.github.io/rustup/concepts/toolchains.html) · [Rustup overrides](https://rust-lang.github.io/rustup/overrides.html) · [Cargo rust-version](https://doc.rust-lang.org/cargo/reference/rust-version.html)
- **CLI behavior.** The pinned Go source confirms `ExitOnError` maps ordinary parse errors to 2 and `ContinueOnError` returns them. It also confirms that repeated flags are ordinarily set again, parsing stops at a positional token or `--`, and diagnostics may include the supplied text. Track repeats, reject unexpected remaining args, and control diagnostic output for the chosen CLI contract. Test `--base-time` and `--base-now` mutual exclusion. Clap’s default usage exit is 2, and its fallible API supports remapping. The two-argument evaluator can reasonably use a small parser. [Go 1.27.5 flag source](https://github.com/golang/go/blob/go1.27.5/src/flag/flag.go) · [Clap 4.6.10 error source](https://github.com/clap-rs/clap/blob/v4.6.10/clap_builder/src/error/mod.rs)
- **Output and reference tooling.** Rust 1.101.0’s Unix startup sanitizes closed standard descriptors and normally ignores SIGPIPE. Its stdout wrapper also absorbs EBADF, which supports the closed-reader pipe test with checked writes and flush. `/dev/full` was absent on this host. OpenSSL 4.1.1 and `bc` are available for the independent E04 calculation. Record the commands and versions at A. In Make, exercise Python isolated mode with the actual test layout, since its normal module search path omits the current directory. [Rust 1.101.0 Unix startup](https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/sys/pal/unix/mod.rs) · [Rust 1.101.0 stdout implementation](https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/io/stdio.rs) · [Python isolated mode](https://docs.python.org/3.14/using/cmdline.html#cmdoption-I)

### 8. Resources

The raw artifacts can fit on disk if created and removed case by case. At the two raw ceilings, one input plus one manifest accounts for 384 MiB of logical bytes before results, copies, build trees and other scratch. Sparse input reduces allocation on disk and still exercises the logical byte budget. The main uncertainty is memory across parser passes and Python result handling, plus scratch accounting during mutants. Report the combined run and its peaks. The plan’s 8 GiB available memory and 5 GiB free disk are proposed preflight headroom, with 4 GiB RSS and 2 GiB scratch as the approved run ceilings. Settle the host preflight at the gate and use the VPlan process for owner disposition of unmeasured runs. Workspace and temporary space appeared on the same volume with about 304 GiB available at inspection. Available RAM and any runtime peaks were unverified.

### 9. Learning and effort

The owner’s blind Rust defect exercise satisfies the hands-on requirement if the owner reproduces the failure, explains the type, ownership or contract invariant involved, makes the fix and demonstrates a regression case. The learning topics also meet Spec §7 and VPlan §5. Section 11’s arithmetic is correct and 5.5–7.5 learning days is a plausible hypothesis. Track owner hands-on hours and distinguish them from tool setup, review and agent execution. The multi-fault fixture set, scanner and mutant evidence can push the estimate above that range. Re-estimate with actual evidence at Gate B as planned. Master Plan §§1 and 6 permit adjusting the schedule while retaining mandatory coverage.

### 10. Scope

The proposed runnable deliverables fit M1. The plan keeps I/O local, the Rust evaluator synchronous, and Kafka, databases, containers and services deferred. Public dependency acquisition is gated build preparation. Namespace binding belongs in the local harness, consistent with Spec §1. A scratch exercise and targeted write-failure tests fit M1 if their local changes and resource use are covered by the corresponding authorization. Pair publication needs only local CLI guarantees and clear failure semantics.

## Recommendations on D1–D5

| Decision | Recommendation |
|---|---|
| D1 · Oracle author | Approve a different author in a fresh, allowlisted session with independently derived controls and the P1-2 correction path. Keep oracle and production roles distinct, including during fixes. |
| D2 · Rust pin | Approve `1.101.0-aarch64-apple-darwin` for the separately authorized M1-B setup, subject to the bootstrap and smoke checks in P1-3. Keep rustup updates and changes to the machine’s default under separate owner authorization. |
| D3 · JSON parsing | Approve the bounded byte-scanner direction with E01 phase tests, bounded decoded-key tracking and typed decoding. Keep output serialization with Serde. Validate the resource claim at the affected gates. |
| D4 · Interpretations | Approve PI-2 and PI-4 as interface choices, record PI-3 as existing contract behavior, and revise or explicitly resolve PI-1 before Gate A. |
| D5 · Effort | Accept 5.5–7.5 owner learning days as a planning hypothesis. Re-estimate after M1-B using recorded owner hours, setup and remaining cases. Preserve the owner exercise and mandatory coverage if the estimate grows. |

## Disposition of PI-1 to PI-4

| Interpretation | Disposition |
|---|---|
| PI-1 · Bad product plus excessive window count | Revise as in P0-3. E01 already supplies the phase ordering. The product is a semantic relationship between two fields under that reading. The narrow point for owner confirmation is whether the product was expressly intended as an early profile rule. Freeze the combined-fault outcome only after that decision. |
| PI-2 · Generator exit codes | Accept 0 and 4 as a plan-defined interface. Spec §§1 and 6 define what the generator emits and the evaluator’s status mapping respectively. The generator shares the success and generic failure codes with the evaluator. |
| PI-3 · Explicit windows with `--base-now` | Already follows Spec §1 with §4. Resolve the base once, keep the declared bounds and check generated interval starts against that range before publishing. Replay uses the recorded base, exact window inputs and canonical `mode="fixed"`. Test a source interval crossing the analytical end whose start remains in range. |
| PI-4 · Repeated CLI flags | Accept as a plan-level syntax choice. E05 governs exit 4 and sanitized diagnostics when evaluator arguments are invalid. It leaves the repeat policy to CLI design. Apply the selected policy deliberately in both commands and test it separately from missing, unknown or otherwise invalid arguments. |

## Required changes before implementation approval

1. Add the entry approval checklist and implementation/Git authorization boundaries. Pin the revised plan and resolve PI-1 before the affected results are frozen.
2. Tie per-case verification to the approved freeze evidence for fixtures, expected outputs and namespace bindings. Include isolated tampering controls and distinct process assertions for failures without accepted JSON.
3. Replace label-count coverage with mandatory subcase and assertion coverage. Add a direct no-input-open check, cap-abort observation and exact mutant detectors, using the existing fixture families where possible.
4. Put the oracle derivation and correction rules into Gate A. Include the native toolchain bootstrap, resource accounting plan and local publication contract in the revision, with the associated empirical checks at B and D.

## Remaining risks and verification limitations

This was a static review of revision 0.1 and its pinned inputs, with read-only local version and environment checks and public primary-source checks. I did not consult peer reports, closure review artifacts or the Linear issue state. I did not generate or recompute golden v2, run implementation or harness code, install or resolve dependencies, measure memory or scratch peaks, or perform the owner exercise. Host installation compatibility, exact transitive features, large-run feasibility, fault injection, mutant outcomes and atomicity of individual publication steps remain for the authorized checkpoints. The owner’s local baseline confirmation, M0 exit, final M1 specification sign-off and M1-A authorization require their own recorded evidence.

