# NetworkPulse M1-D independent audit

**Verdict — CHANGES REQUIRED.** Findings by severity are 1 P0, 7 P1, 3 P2 and 1 P3. The evaluator certifies a snapshot whose planned rejection reason violates the Spec, and the generator can return success without writing to the requested input path. Gate D remains the owner's decision.

Audited production commit: `7ec3e0e9fd0efce4bac3a5980c3169cc58589d94`. The detached checkout `938aa1b3771a7e33cdb8469f55ef88dda5180c3e` differs only by `docs/reviews/m1-impl/M1_D_EVIDENCE.md`. The checkout was initially clean including ignored files. Independent observations were recorded before opening the production author's B/C/D evidence or learning notes. The acceptance commands, builds and runtime probes ran under a macOS sandbox with `(deny network*)`. IPv4 and IPv6 loopback connects returned `EPERM`. `/usr/bin/time -l` and the harness's libproc RSS and process identity checks worked. The separate `/bin/ps` probe was denied. The harness uses libproc and required no change. I made no edits to the source repository and performed no commits, pushes, installs, or remote changes.

## Findings

### D-01 — P0 — Duplicate keys in a non-object record can falsely certify the snapshot

[record.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/src/record.rs:116), [scan.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/src/scan.rs:455). Spec §2 reasons 2 and 3, §5.3–5.5, Verification Plan V03. Input is a terminal record `[{"a":0,"a":1}]` with no LF. Use a valid curated manifest with the correct input and line hashes, one planned INVALID with null ID, an empty logical set and one aligned window. For planned `INVALID_JSON`, expected exit 0 and `complete`; observed exit 3 and `incomplete`, with actual `DUPLICATE_KEY`. Change only the planned reason to `DUPLICATE_KEY`. Expected exit 3 and no certification; observed exit 0, `complete`, `certified=true` and aggregates. The document check returns its duplicate error before record validation can classify the root. The existing V03 array and duplicate fixtures exercise those conditions separately. This is a snapshot-relative false certification. The input was outside the independently approved fixtures.

### D-02 — P1 — The gate report can credit a skipped or missing named test

[gate_report.py](/Users/bxl/workspace/np-m1d-audit/clone/tests/harness/gate_report.py:112) and lines 139–166. Plan §9.1 and the owner's accepted named-test check. In a report-only probe, feed a successful Cargo run containing the required `chunk_sizes` test marked ignored and one successful `chunk_sizes` in another target. Expected missing or failed; observed exit 0 with 1/1 names credited. The same pass line also covers a missing required target. A unique ignored test and a failing Cargo process correctly produced exit 1. The script combines bare names without binding their package, test target or language. It also appends resource-breach text to stderr but returns the child exit code, which the caller can treat as success if the monitored child exited 0. The supplied-report route trusts any `caught` test name. In the actual audit I compared the named bindings with their source definitions and the unmodified test output.

### D-03 — P1 — The mutant entry point does not require the complete approved mutant inventory or full clean rerun

[mutants.py](/Users/bxl/workspace/np-m1d-audit/clone/tests/harness/mutants.py:322), lines 408–453, [production_mutants.py](/Users/bxl/workspace/np-m1d-audit/clone/tests/harness/production_mutants.py:253), and [gate_report.py](/Users/bxl/workspace/np-m1d-audit/clone/tests/harness/gate_report.py:152). Plan §§9.4 and 10.1. In a temporary test of the map loader, both production maps contained only `{"mutants":[]}`. Expected a missing-detector failure. The loader returned zero results and the caller's `all(caught)` condition evaluated true. The clean Gate D rerun excludes mutant names when invoked without `--mutants`, so it provides no independent inventory check. It runs both case tiers and the Go and Rust tests, while the reference and harness self-tests from `make test` are absent from this post-mutation rerun. `--skip-clean-rerun` also permits exit 0 without that rerun. The audit checked the actual mutant IDs and recorded a separate `make test` run.

### D-04 — P1 — Parser profiling can return success after a failed reader or monitor

[Makefile](/Users/bxl/workspace/np-m1d-audit/clone/Makefile:131), Plan §§7.4 and 10.2. The final pipeline tests `grep`'s exit code. With the same `time -l` and grep pattern, `/usr/bin/false` produced timing and RSS lines and the shell returned 0. Expected the profile step to fail when the reader fails. A resource diagnostic can also be dropped by the filter. Review the scenario output as well as the reported exit before treating a profile as measured.

### D-05 — P1 — Production mutant setup omits required resource checks

[production_mutants.py](/Users/bxl/workspace/np-m1d-audit/clone/tests/harness/production_mutants.py:149) and lines 210–229, Plan §10.2 and M0 threat/resource policy v0.4. A large detector such as M12 with free disk below 5 GiB and sufficient memory must refuse before running. The check reads available memory only and the detector invokes the single-case entry point, which does not apply the large-tier disk preflight. The source copy also occurs in the runner before a scratch precheck or supervised copy. If existing scratch plus the incoming copy exceeds 2 GiB the next guarded operation can catch it only after the copy. A dry helper probe returned without calling the disk check at a simulated 5 GiB minus one byte and 9 GiB available RAM. No large process was started by that probe. Copy ordering was verified by inspection.

### D-06 — P1 — V04-11 leaves four framing scenarios out of its chunk-size check

[rows.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/tests/rows.rs:48) and line 163, Plan §9.2 V04-11. The matrix requires all prior framing scenarios at read sizes 1, 7 and 65,536. The nine-entry loop omits the empty file, blank line, oversized-then-valid stream and LF-to-CRLF old-manifest case. A regression triggered only at one-byte reads by an overlong line followed by another record would escape this test. The omitted scenarios have default-read-size evaluator cases.

### D-07 — P1 — V18-16 does not count input opens for the exact frozen recipe manifests

[runs.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/tests/runs.rs:28), [common/mod.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/tests/common/mod.rs:42), Plan §9.2 V18-16. The exact recipe for V16-10, for instance, has 100,001 attempts and a malformed first attempt. The test should assert zero input opens using that manifest. It uses a short object containing an overlength array of scalar zeroes instead. The direct evaluator case checks the full run-error result but does not count the input opener. A branch that opens the input only for the real overlength fixture and then preserves the expected run error would not be detected.

### D-08 — P1 — Go publication can return exit 0 after writing the input to a different directory

[publish.go](/Users/bxl/workspace/np-m1d-audit/clone/simulator/internal/publish/publish.go:83), Plan §7.5 output-path and publication rules. In a temporary directory, let `a/link` point to an existing `b/nest`. Supply `a/link/../in.jsonl` and an independent `man.json` as the destinations with one legal observation. The OS resolves the input parent to `b`. Expected exit 0 only with `b/in.jsonl` and the manifest present. Observed exit 0, no file at the requested input path, and `a/in.jsonl` plus the manifest present. The lexical `filepath.Abs` cleanup discards the symlink and its following parent step before resolving symlinks.

### D-09 — P2 — Rollback does not guarantee that the input path still names the published file when it is removed

[publish.go](/Users/bxl/workspace/np-m1d-audit/clone/simulator/internal/publish/publish.go:114), Plan §7.5 step 4. A second publication fails and the first path changes between the identity check and the removal. The plan requires preserving the replacement. The path-based removal can delete it. The injected replacement test changes the path before the identity check and does not cover this interleaving. The remove error is also discarded. This is a source-review finding, with ordinary sequential rollback covered by the existing tests.

### D-10 — P2 — Property failures do not retain the regression file called for by the plan

[common/mod.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/tests/common/mod.rs:275), Plan §8 replay. A failing property should retain its minimized regression for review and replay alongside its recorded seed. The test config explicitly disables persistence. The Gate B/C records describe seed-only replay and I did not see an owner disposition of that change. No property failure was injected for this audit.

### D-11 — P2 — The framer hashes bytes from record 100,001 before returning the immediate cap error

[framing.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/src/framing.rs:69) and line 119, Errata E01 step 5 and Plan §7.6. With a one-byte reader and 100,001 LF bytes, the final read itself proves there is a record beyond the cap. The plan calls for stopping at that byte without hashing it. By inspection, the refill first feeds it into the file hasher, then the attempt-count check returns the limit. The current CLI still emits RESOURCE_LIMIT and a null input hash, issues no further reads, and performs at most one buffered chunk of extra hashing. The counting-reader test checks later read calls and cannot observe this internal work.

### D-12 — P3 — The independence record cites clean-room commit IDs that do not resolve in the integrated history

[INDEPENDENCE.md](/Users/bxl/workspace/np-m1d-audit/clone/docs/reviews/m1-impl/INDEPENDENCE.md:32), Plan §§5.3–5.4. Resolving the stated A2 and A6a commits `68a9eda` and `31f677f` in the audit clone or local source repository failed. Expected a usable mapping to the integrated history. The integrated history independently shows the required order through `f46b776` (hand), `3284f85` (generator), `4fcf952` (fixtures) and `557a347` (oracle), so the missing mapping does not invalidate ordering. The original clean-room workspace was outside this audit.

## Identity, dependencies and independence

- Audit-brief SHA-256 `df1f8452fae2bbcf2ec3cd8a56f135b1afab5c70503cb220e67151e0df20c35d` matched. The launch root `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` matched the table. The unmodified preflight verified all 885 approved files, including its namespace and recipe metadata. Git ancestry and per-commit path inspection found no change to the table or its listed paths after `36a96a3020ea04bcc86c73aed58a4d72847bc4ee`, including intermediate commits. The freeze precedes `e8540b9ba9f151b3c52404e0bd4c208c6e8abe80`, the first production commit. Independently hashed all 11 baseline paths both at the checkout and at `6f8dace`. Plan 0.2.1 digest matched the recorded `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01`.
- Go 1.27.5 darwin/arm64, Python 3.14.11 and Rust 1.101.0 aarch64-apple-darwin match §3. The exact lockfile hash is `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3`. The offline tree and metadata showed 32 registry packages. Direct pins match. `sha2` has defaults off. `serde` enables std and derive, `serde_json` enables std. Dev-only `proptest` has std and its implied regex-syntax feature with no fork, timeout or bit-set. The enabled native dependency graph has MIT or Apache-2.0 choices, except MIT-only `zmij` and the additional Unicode-3.0 requirement for `unicode-ident`. `memchr` offers Unlicense or MIT. The target-specific, inactive `r-efi` lock entry also offers LGPL-2.1-or-later. The Go module has no external dependencies. This verifies local resolution and policy fit. The rustup channel signature was reported unverified at installation and remains so.
- The owner-supplied D1 amendment supersedes the older role names in the plan and D evidence. Git confirms the hand work, reference generator, curated fixtures and oracle preceded the freeze and production. I independently re-derived the complete v1 and v2 input and manifest bytes, including payloads, and confirmed v2 has populated buckets of 4 and 2, null and non-null samples, and different delivery and event-ID order. I read the oracle author's isolation statement and production author's B/C/D disclosures. The production author reports reading parts of the frozen harness beyond the plan's black-box interface while keeping the clean-room sources unread. Separate sessions and commit chronology support the record. One machine and user account provide procedural separation only.
- I reviewed the post-freeze changes outside the root. `2e46b56` added the production runner, Gate report, Go M05–M06 and Rust M07–M17. `bb96966` added the memory check. `dbe48ca` added M18–M31 and profile-specific cleans. `a082dbe` removed the Gate A oracle fallback from Gate C and later. The fallback change strengthens the Gate D evidence. D-02 through D-05 describe weaknesses in the new evidence path. The frozen comparator and preflight are unchanged. The full path list appears below.
- Confirmed the two owner-disposed Gate A items from the integration record. They are the independent direct large suite and independent large clean-mutant rerun. Both retain **NOT RUN / OWNER RISK ACCEPTED**. Independent Gate D results are new evidence for a different gate.
- The known plan versus frozen harness conflicts are recorded in Gate B evidence §4. The owner accepted the supplement for named test runs and gate filtering. There is also an internal wording conflict between Plan §§3.1/2.1 D3, which specify Serde for runtime output, and §7.2, which says `serde_json` appears in tests only. The actual dependency serializes results in [result.rs](/Users/bxl/workspace/np-m1d-audit/clone/engine/src/result.rs:25), in line with the observed package metadata. This wording is referred to the owner.

## Production code and independent probes

| Area | Observation |
|---|---|
| Go generation | Verified hashing preimages, numeric node/sequence order, exact canonical bytes and time grid. A hand-derived two-record case with maximum seed, 64-character identifier and final legal observation time matched. One additional microsecond beyond the event domain returned 4 without output. The repeated publication probe preserved both files and left no temporary files. D-08 and D-09 cover publication failures. |
| Rust parser | Scanner preserves number spans and validates syntax, escaped Unicode and nesting within line bounds. Distinct surrogate escape spellings of the same key were detected. Overlong UTF-8 before a duplicate and trailing-comma-plus-duplicate produced INVALID_JSON. A final unterminated CR remained part of the digest. A non-object root with duplicate keys failed the normative precedence check in D-01. |
| Manifest and caps | Checked raw bounded reads, EOF hashes, syntax/depth ordering, decoded array names and length-before-shape, then scalar, aligned window count and cross-field checks under E01/PI-1. Additional non-frozen inputs with syntax before depth and depth before syntax gave the required different reasons. A malformed array at exactly 100,000 produced MANIFEST_INVALID; the same array of 100,001 produced RESOURCE_LIMIT. Frozen limit and failure controls complement these probes. |
| Reconciliation | Verified sorted sets, per-attempt provenance, typed equality and whole-file group decisions. An unplanned scenario combined a duplicated version, another version starting outside the range, missing expected observations and mismatched input provenance. It reported three CONFLICT attempts, one out-of-range ID and two distinct payload hashes, without aggregates. |
| Aggregation | A hand-calculated two-window probe used starts one microsecond before and exactly at the boundary, 20 distinct non-null samples, a null and a zero. The first bucket had 21 observations, 42 bytes, loss 21/63, latency mean 210/20, p95 19 and p99 20. The second had one observation, mean 0/1 and both ranks zero. Production uses checked i128 totals and rank math. For a complete snapshot every start is proven in range before aggregation. |
| Failure behavior | Missing manifest returned MANIFEST_IO, exit 4, two null hashes and no stderr leakage. A closed stdout pipe on an otherwise complete case gave exit 4 and sanitized diagnostics. The frozen controls also confirm late output failure, true conflict exit 2, incomplete exit 3 and ordinary usage exit 4. |
| Implementation and teaching | Reviewed all tracked Rust and Go source, tests, manifest/lock configuration, the parser profile and the production harness diff. The two programs are synchronous and local. Rust forbids unsafe code in the crate. Production ownership follows from a borrowed line buffer and owned typed rows/manifest. Read/Write and Source traits support injected failures. Option represents absence and nullable metrics. Result carries explicit failures. Bounded casts in the normal CLI path follow input caps or fixed domain bounds. The Go initialization panic is on constant timestamp parsing. Rust test unwraps and assertions are separate from the production path. |

## Coverage assessment

The appendix traces all 402 frozen IDs to a case, named test, mutant or record. Multiple IDs can use one snapshot. For committed labelled rows I resolved the case label to its delivery index and checked the expected disposition and reason, where defined. I examined the production test assertions, case modes, exit expectations, frozen full-result controls and large recipe fingerprints. Whole-result and byte comparisons would detect a change to the specified result or bytes. The separately generated invariant tests are supporting evidence for metrics and read/delivery order, and share some domain construction with production. The fresh seed and independently derived probes complement those tests.

- V03 has a missing combined root-shape/duplicate precedence check, exposed by D-01. V04-11 and V18-16 are narrower than their named matrix contracts (D-06 and D-07). V06-08 and V14-02 exercise input read boundaries. The evaluator groups after EOF in one pass over retained rows and has no separate configurable processing batch to exercise.
- V15 depends on an explicit comparison of the mutant inventory and recorded changes in this audit (D-03). E04-03 depends on the M06 exact-manifest detector, with a direct byte comparison in the hand rebuild.
- V17-03 covers the learning topics through the later D notes in `4c7808e`. Those notes are outside the pinned checkout and were read as a supplemental record. Owner review/sign-off remains open. V17-04 is open and was **NOT RUN** under the launch instruction. E04-01 and E04-02 were independently corroborated as described above.

## Runtime evidence

The first-run commands ran singly, in the order shown, with the supplied `APPROVED_ROOT` and the network denied. Wall time and single-process maximum RSS are from the outer `/usr/bin/time -l`. Tree RSS and logical scratch are sampled. Asterisks mark a separate monitored repeat after the mutation run, with warm caches and the entire audit directory counted as scratch. The repeat supplies tree/scratch figures for targets that do not emit these fields. It also reran both Python suites after the mutants. These repeat figures and first-run single-process peaks are separate measurements.

| Command | Exit | Wall (s) | RSS (MiB), single process | Sampled tree RSS (MiB) | Scratch (MiB) | Result |
|---|---:|---:|---:|---:|---:|---|
| make versions | 0 | 0.21 | 30.3 | 34.2* | 612.2* | All three pins match |
| make verify-approved | 0 | 0.38 | 35.0 | 82.2* | 612.3* | 885 approved paths |
| make lint | 0 | 6.54 | 283.5 | 135.0* | 612.3* | gofmt, go vet, rustfmt, Clippy |
| make build | 0 | 4.41 | 256.1 | 73.5* | 612.3* | Two arm64 binaries |
| make test | 0 | 39.42 | 483.7 | 479.5* | 612.3* | 15 reference, 64 harness, four Go packages, 55 Rust tests |
| make coverage-check GATE=D | 0 | 0.13 | 48.2 | 85.1* | 612.3* | 402 definitions |
| make verify GATE=D | 0 | 117.82 | 42.4 | 73.8 | 426.3 | 235/235 cases |
| make verify-limits GATE=D | 0 | 37.12 | 437.5 | 477.7 | 671.0 | 12/12 cases |
| make mutants GATE=D | 0 | 552.93 | 482.2 | 1084.5 | 885.1 | 31/31 caught; clean rerun 247 cases, 40/40 named rows |
| make profile | 0 | 14.81 | 371.6 | 414.6* | 868.3* | Five profile scenarios |

Independent large-run results by case follow. Subject RSS is the harness-reported single-process maximum. The V16-27 figure is for the failed-write subject. MiB values use 1,048,576 bytes.

| Case | Subject RSS (MiB) | Sampled tree RSS (MiB) | Scratch (MiB) |
|---|---:|---:|---:|
| v16-03-100k-valid | 244.6 | 477.7 | 617.4 |
| v16-05-final-lf-result | 75.7 | 115.8 | 503.1 |
| v16-06-input-256mib | 2.1 | 73.9 | 671.0 |
| v16-07-input-256mib-plus-1 | 2.1 | 73.5 | 671.0 |
| v16-08-manifest-128mib | 130.0 | 170.1 | 543.0 |
| v16-09-manifest-128mib-plus-1 | 129.8 | 74.6 | 543.0 |
| v16-10-attempts-100001 | 20.5 | 73.8 | 433.5 |
| v16-11-logical-100001 | 55.0 | 95.1 | 468.0 |
| v16-12-escaped-attempts-100001 | 20.5 | 73.5 | 433.5 |
| v16-13-logical-num-attempts-100001 | 20.5 | 73.5 | 433.5 |
| v16-14-windows-100000 | 37.5 | 91.1 | 476.8 |
| v16-27-stdout-closes-midway | 37.5 | 90.9 | 476.8 |

| Parser profile | Reader wall (s) | Reader RSS (MiB) | Observation |
|---|---:|---:|---|
| Distinct keys | 5.18 | 246.0 | 134,217,727 bytes, invalid manifest |
| Repeated keys | 0.53 | 336.8 | 134,217,726 bytes, invalid manifest |
| Largest-legal profile case | 1.32 | 162.4 | 109,689,329 bytes, accepted 100,000 logical entries and attempts |
| Padded | 0.13 | 129.9 | 134,217,728 bytes, accepted |
| No newline | 0.32 | 2.0 | 268,435,456 bytes, one oversized row |

The early libproc preflight probe showed 9,839,116,288 bytes available and 316,873,551,872 bytes free. The actual large-suite preflights accepted. No reported phase exceeded 4 GiB RSS or 2 GiB logical scratch. Polling can miss short spikes and can count shared RSS more than once. The figures establish observed resource use for these runs.

### Mutants and additional runs

- Checked all 31 IDs in the actual mutation report against the plan. M01–M04 recorded the four predicted changes from their specific rejection stages, with the unmodified controls accepted. Compared every baseline and mutated observation for M05–M31, including secondary detectors, with both maps. Each baseline passed and each mutant gave the predicted wrong value. I found no catch due to a crash, build error, signal, timeout or unrelated observable. M11's first changed embedded identity assertion stops the mutant test before it reaches the second payload-hash assertion. The unmodified test and separate frozen cases exercise both.
- Rebuilt M06, M17 and M22 by hand. I used separate local disposable clones of `7ec3e0e`, direct pinned offline Go or Cargo builds, one documented patch per clone, and direct executable checks. No acceptance target was run on those changed checkouts.

  | Mutant | Unmodified | Hand-mutated |
  |---|---|---|
  | M06 | Golden v2 input and manifest byte-identical | Input still byte-identical. Manifest differs, with expected logical entries in delivery order |
  | M17 | Missing arguments exit 4, empty stdout, sanitized stderr | Same stdout and stderr, exit 2 |
  | M22 | V07-02 full frozen result matches, exit 3, incomplete | Exit 0, complete, certified, empty logical-content mismatch list |

- Verified the Gate B stale-build mechanism from `2e46b56` and Gate C's fix at `dbe48ca`. In the M17 disposable clone, historical `cargo clean -p np-engine` left the release binary with the same inode and mtime. The explicit release clean removed it. The current runner cleans both dev and release before each unmodified build. I independently checked clean and changed M17 observations. The identification of M13/M14/M17 as affected in the old Gate B evidence remains a historical author disclosure. I did not repeat the old Gate B campaign.
- Ran `cargo test --locked --offline --manifest-path engine/Cargo.toml --test properties --test scan_properties` with `PROPTEST_RNG_SEED=76124463` and `PROPTEST_CASES=4000`, using the pinned native toolchain. All 7 tests passed, including six generated properties and the scanner order control. The run took 10.59 s, with 79.0 MiB tree RSS and 452.6 MiB scoped scratch.
- Other completed checks were local Git history/path and fingerprint verification, offline Cargo feature tree and metadata, golden derivation, direct program probes, gate-report stub probes, the profile exit propagation probe and the dry mutant preflight probe. The direct program probe suite returned 1 for the D-01 discrepancy. A first gate-report probe failed in its audit stub because the stub lacked `repo_root`; after correction it produced the results reported above. The first log cross-check used the host's older Python, whose `zip` lacks the `strict` option. Repeating under the pinned Python passed. Neither failed audit-script invocation changed the production checkout.
- Raw repeated-build and probe commands are in the audit directory. [Independent program probes](/Users/bxl/workspace/np-m1d-audit/probes.py), [golden derivation](/Users/bxl/workspace/np-m1d-audit/goldens.py), [guarded property and hand-mutation commands](/Users/bxl/workspace/np-m1d-audit/extra.py), [mutation output](/Users/bxl/workspace/np-m1d-audit/mutants.stdout).

## Differences from the production author's evidence

- The checkout was cloned locally under network deny. The author's reported checkout was fetched from GitHub before its offline run. I used the evidence-only descendant required by the launch and verified the single-file delta. Final audit checkout status showed only ignored `build/`. The source repository ended with the same three pre-existing untracked launch documents.
- `np-eval` matched the reported binary SHA-256 `c0dd2d3305231447ff9eef0e9ded3b6a45c7bae1bdcecc9e524bd97ff4d7f6d4`. `np-gen` differed, with observed `f6f0211bd2bf77238d29954692ef0faf1cf5d55af3abf736e7da35aa1103b137` versus reported `e1946d8681d9ec3c47e0cc63203c2f0e47536d342863b5df8e8eda4fbc0c0207`. The built Go binary contains the audit's absolute source paths and VCS stamp `938aa1b`; the reported build used a different checkout path and revision. The artifact tests and independent exact bytes agree. I did not have the author's binary for a byte-by-byte diagnosis.
- Exit codes and case counts agree across all ten commands. Test totals agree. The clean mutation rerun reports `not_run: ["mutants"]` because that subordinate report was invoked without a mutation result. The enclosing command did run all 31 and each was caught. The property seed used here is deliberately different from the author's 20261231.
- Relative to the author, first-run elapsed times were 0.21 s versus under 1 s for versions, 0.38 versus 1 for preflight, 6.54 versus 10 for lint, 4.41 versus 6 for build, 39.42 versus 47 for test, 0.13 versus 1 for coverage, 117.82 versus 177 for small verify, 37.12 versus 52 for limits, 552.93 versus 463 for mutants, and 14.81 versus 16 for profile. The clean rerun's measured phases sum to 291.26 s here. These are elapsed times on independent runs with different checkout/cache and host states. The author's report does not include comparable phase timings or load measurements to attribute the differences.
- Full evaluator peaks rounded to the same MiB values for V16-03, V16-08, V16-05, V16-14 and V16-06. Parser-only peaks likewise agree at the author's precision. Large-suite tree RSS was 477.7 MiB versus 476 MiB, and scratch 671.0 MiB versus 671 MiB. Namespace-check single-process RSS was 437.5 MiB versus 438 MiB. Mutants peaked at about 1.06 GiB tree RSS versus 1.01 GiB, and 885.1 MiB scratch versus 885 MiB. The changed tree peak is a sampled observation. The author did not supply the exact phase sample needed to attribute it.
- The author's frozen-suite claim reproduced. The newly derived probes found D-01 and D-08 outside that suite. The later M1-D learning notes exist at `4c7808e`; the statement that they were unwritten describes the audited checkout's evidence date.

## NOT RUN and limitations

- No requested Gate D command, frozen case, mapped mutant, hand rebuild or fresh-seed property run was skipped. The accepted named-test report is scoped as described in D-02 and D-03.
- Independent Gate A direct large suite and independent Gate A large clean-mutant rerun remain **NOT RUN / OWNER RISK ACCEPTED**, per the historical record.
- V17-04 owner defect planting, reproduction, explanation, repair and regression test were **NOT RUN** under the launch instruction. V17-03 owner learning review and sign-off remain open.
- Rustup channel manifest signature verification was **NOT RUN** at installation per the author and was not repeated during this offline audit.
- V04-11's four omitted chunk-size permutations and V18-16's exact recipe input-open instrumentation were **NOT RUN** by the named tests. The default CLI coverage and synthetic substitutes are recorded separately. I inspected the rollback interleaving and internal cap hashing, and did not force a live race or deliberately exhaust host resources.
- This is a fresh review session. Integrated records identify prior Codex sessions as specification, plan and Gate A reviewers. I did not resume those sessions or contribute production code, reference code or fixtures in this audit. I read the hand, independence and evidence records and audited the production sources, harness control paths and frozen bindings. The full Python oracle/generator/recipe implementation and historical clean-room workspace were outside this line-by-line code review. Their approved files were fingerprinted, and relevant tests and harness processes ran. The evidence reports approved exact comparisons but does not retain every actual small-result byte stream or its separate digest.

## Post-freeze harness and mutant paths

Every path below is outside the 885-entry approval table. A is added. M is modified.

- A `tests/harness/gate_report.py`
- M `tests/harness/mutants.py`
- A `tests/harness/production_mutants.py`
- A `tests/mutants/go/M05.patch`
- A `tests/mutants/go/M06.patch`
- A `tests/mutants/go/map.json`
- A `tests/mutants/rust/M07.patch`
- A `tests/mutants/rust/M08.patch`
- A `tests/mutants/rust/M09.patch`
- A `tests/mutants/rust/M10.patch`
- A `tests/mutants/rust/M11.patch`
- A `tests/mutants/rust/M12.patch`
- A `tests/mutants/rust/M13.patch`
- A `tests/mutants/rust/M14.patch`
- A `tests/mutants/rust/M15.patch`
- A `tests/mutants/rust/M16.patch`
- A `tests/mutants/rust/M17.patch`
- A `tests/mutants/rust/M18.patch`
- A `tests/mutants/rust/M19.patch`
- A `tests/mutants/rust/M20.patch`
- A `tests/mutants/rust/M21.patch`
- A `tests/mutants/rust/M22.patch`
- A `tests/mutants/rust/M23.patch`
- A `tests/mutants/rust/M24.patch`
- A `tests/mutants/rust/M25.patch`
- A `tests/mutants/rust/M26.patch`
- A `tests/mutants/rust/M27.patch`
- A `tests/mutants/rust/M28.patch`
- A `tests/mutants/rust/M29.patch`
- A `tests/mutants/rust/M30.patch`
- A `tests/mutants/rust/M31.patch`
- A `tests/mutants/rust/map.json`

## Appendix — Coverage by ID

H compares evaluator results, G checks generator artifacts, N checks CLI non-results, X checks harness rejection, R and T denote Rust and Go tests, and O denotes owner/evidence records. “Passed” means execution with the bound case or test passed. The findings and partial notes qualify whether that check satisfies the entire matrix row. E02 and E03 are cross-tags on the V06 and V16 controls, respectively.

### E01

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| E01-01 | B / H | `e01-01-product-100k-win` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| E01-01/contrast | B / H | `e01-01-product-few-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-02 | B / H | `e01-02-lost-gt-sent-100k-win` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| E01-02/contrast | B / H | `e01-02-lost-gt-sent-few-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-03 | B / H | `e01-03-interval-underflow-100k-win` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| E01-03/contrast | B / H | `e01-03-interval-underflow-few-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-04 | B / H | `e01-04-wrong-payload-hash-100k-win` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| E01-04/contrast | B / H | `e01-04-wrong-payload-hash-few-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-05 | B / H | `e01-05-invalid-with-id-100k-win` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| E01-05/contrast | B / H | `e01-05-invalid-with-id-few-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-06 | B / H | `e01-06-hash-63-100k-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-07 | B / H | `e01-07-node-count-0-100k-win` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-08 | B / H | `e01-08-unaligned-over-cap` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| E01-09 | B / H | `e01-09-reversed-range` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |

### E04

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| E04-01 | A / O | Clean-room chronology + independent v1/v2 exact bytes | Record + independently recomputed |
| E04-02 | A / O | Two v2 buckets, nullable samples and distinct orders | Independently checked |
| E04-03 | B / G | M06 — Skip the expected_logical sort | Caught / hand rebuild |

### E05

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| E05-01/usage-missing-flag | B / N | `e05-01-usage-missing-flag` — CLI exit, output checks | Passed |
| E05-01/usage-missing-value | B / N | `e05-01-usage-missing-value` — CLI exit, output checks | Passed |
| E05-01/usage-none | B / N | `e05-01-usage-none` — CLI exit, output checks | Passed |
| E05-02/usage-duplicate | B / N | `e05-02-usage-duplicate` — CLI exit, output checks | Passed |
| E05-02/usage-equals-form | B / N | `e05-02-usage-equals-form` — CLI exit, output checks | Passed |
| E05-02/usage-positional | B / N | `e05-02-usage-positional` — CLI exit, output checks | Passed |
| E05-02/usage-unknown | B / N | `e05-02-usage-unknown` — CLI exit, output checks | Passed |
| E05-03/both-base-flags | B / N | `e05-03-gen-usage-both-base` — CLI exit, output checks | Passed |
| E05-03/neither-base-flags | B / N | `e05-03-gen-usage-neither-base` — CLI exit, output checks | Passed |
| E05-03/noncanonical-int | B / N | `e05-03-gen-usage-noncanonical-int` — CLI exit, output checks | Passed |
| E05-03/usage-duplicate | B / N | `e05-03-gen-usage-duplicate` — CLI exit, output checks | Passed |
| E05-03/usage-equals-form | B / N | `e05-03-gen-usage-equals-form` — CLI exit, output checks | Passed |
| E05-03/usage-missing-flag | B / N | `e05-03-gen-usage-missing-flag` — CLI exit, output checks | Passed |
| E05-03/usage-missing-value | B / N | `e05-03-gen-usage-missing-value` — CLI exit, output checks | Passed |
| E05-03/usage-none | B / N | `e05-03-gen-usage-none` — CLI exit, output checks | Passed |
| E05-03/usage-positional | B / N | `e05-03-gen-usage-positional` — CLI exit, output checks | Passed |
| E05-03/usage-unknown | B / N | `e05-03-gen-usage-unknown` — CLI exit, output checks | Passed |
| E05-04 | C / H | `v06-xxy` — Exit + typed result (conflicted, 2) | Passed |

### V01

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V01-01 | B / G | `v01-01-gen-golden-v1` — Exact generator artifacts | Passed |
| V01-02 | B / G | `v01-02-gen-golden-v2` — Exact generator artifacts | Passed |
| V01-03 | B / G | `recipe:v01-03-gen-repeat` — Exact generator artifacts (0) | Passed |
| V01-04 | B / T | `simulator/cmd/np-gen/main_test.go:32` — Fixed clock --base-now then --base-time produces identical bytes, mode=fixed | Passed |
| V01-05 | B / T | `simulator/internal/gen/gen_test.go:32` — All four generator vectors seeds 0 and 42 match all fields | Passed |
| V01-06 | B / G | `recipe:v01-06-gen-namespace-only` — Exact generator artifacts (0) | Passed |
| V01-07 | B / G | `recipe:v01-07-gen-node-10000` — Exact generator artifacts (0) | Passed |
| V01-08/golden-v1 | C / H | `golden-v1` — Exit + typed result (complete, 0) | Passed |
| V01-08/golden-v2 | C / H | `golden-v2` — Exit + typed result (complete, 0) | Passed |
| V01-09 | A,C / X | `pair-replaced` — FINGERPRINT (FINGERPRINT) | Passed |
| V01-10 | A,C / X | `binding-altered` — NAMESPACE_BINDING (NAMESPACE_BINDING) | Passed |
| V01-11 | A / X | `expected-altered` — FINGERPRINT (FINGERPRINT) | Passed |
| V01-12 | A / X | `approval-altered` — APPROVAL_ROOT (APPROVAL_ROOT) | Passed |
| V01-13/outside-window | B / N | `v01-13-gen-outside-window` — CLI exit, output checks | Passed |
| V01-13/product-over | B / N | `v01-13-gen-product-over` — CLI exit, output checks | Passed |
| V01-13/time-overflow | B / N | `v01-13-gen-time-overflow` — CLI exit, output checks | Passed |
| V01-14/mutants | A / X | TestCoverageAndEntryPoints / entry:missing-root:mutants | Passed |
| V01-14/verify | A / X | TestCoverageAndEntryPoints / entry:missing-root:verify | Passed |
| V01-14/verify-approved | A / X | TestCoverageAndEntryPoints / entry:missing-root:verify-approved | Passed |
| V01-14/verify-limits | A / X | TestCoverageAndEntryPoints / entry:missing-root:verify-limits | Passed |
| V01-15/mutants | A / X | TestCoverageAndEntryPoints / entry:unlisted-file:mutants | Passed |
| V01-15/verify | A / X | TestCoverageAndEntryPoints / entry:unlisted-file:verify | Passed |
| V01-15/verify-approved | A / X | TestCoverageAndEntryPoints / entry:unlisted-file:verify-approved | Passed |
| V01-15/verify-limits | A / X | TestCoverageAndEntryPoints / entry:unlisted-file:verify-limits | Passed |

### V02

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V02-01 | C / H | `v02-01-vectors-ds001` — Exit + typed result (complete, 0) | Passed |
| V02-01/rust | B / R | `engine/tests/rows.rs:28` — Both ds-001 published event_id and payload_hash vectors match | Passed |
| V02-02 | C / H | `v02-02-reordered-json` — Exit + typed result (complete, 0) | Passed |
| V02-03 | C / H | `v02-03-ingested-at-differs` — Exit + typed result (complete, 0) | Passed |
| V02-04 | C / H | `v02-04-payload-changed` — Exit + typed result (conflicted, 2) | Passed |
| V02-05 | C / H | `v02-05-timestamp-changed` — Exit + typed result (conflicted, 2) | Passed |
| V02-06 | C / H | `v02-06-old-id-new-tuple` — Exit + typed result (complete, 0) | Passed |

### V03

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V03-01 | B/C / H | `v03-json#bom` — Exit + typed result (index 1 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-02 | B/C / H | `v03-json#utf16` — Exit + typed result (index 2 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-03 | B/C / H | `v03-json#bad-utf8` — Exit + typed result (index 3 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-04 | B/C / H | `v03-json#bad-escape` — Exit + typed result (index 4 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-05 | B/C / H | `v03-json#lone-surrogate` — Exit + typed result (index 5 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-06 | B/C / H | `v03-json#nan` — Exit + typed result (index 6 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-07 | B/C / H | `v03-json#infinity` — Exit + typed result (index 7 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-08 | B/C / H | `v03-json#syntax-error` — Exit + typed result (index 8 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-09 | B/C / H | `v03-json#leading-zero` — Exit + typed result (index 9 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-10 | B/C / H | `v03-json#root-array` — Exit + typed result (index 10 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-11 | B/C / H | `v03-json#root-scalar` — Exit + typed result (index 11 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-12 | B/C / H | `v03-json#blank` — Exit + typed result (index 12 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-13 | B/C / H | `v03-json#trailing-bytes` — Exit + typed result (index 13 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-14 | B/C / H | `v03-json#depth-33` — Exit + typed result (index 14 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-15 | B/C / H | `v03-keys#plain-duplicate` — Exit + typed result (index 1 INVALID/DUPLICATE_KEY, complete, 0) | Passed |
| V03-16 | B/C / H | `v03-keys#escaped-duplicate` — Exit + typed result (index 2 INVALID/DUPLICATE_KEY, complete, 0) | Passed |
| V03-17 | B/C / H | `v03-keys#nested-escaped-duplicate` — Exit + typed result (index 3 INVALID/DUPLICATE_KEY, complete, 0) | Passed |
| V03-18 | B/C / H | `v03-version#missing` — Exit + typed result (index 1 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-19 | B/C / H | `v03-version#null` — Exit + typed result (index 2 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-20 | B/C / H | `v03-version#string-1` — Exit + typed result (index 3 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-21 | B/C / H | `v03-version#1.0` — Exit + typed result (index 4 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-22 | B/C / H | `v03-version#1e0` — Exit + typed result (index 5 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-23 | B/C / H | `v03-shape#missing-field` — Exit + typed result (index 1 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-24 | B/C / H | `v03-shape#unknown-field` — Exit + typed result (index 2 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-25 | B/C / H | `v03-shape#wrong-case` — Exit + typed result (index 3 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-26 | B/C / H | `v03-shape#wrong-type` — Exit + typed result (index 4 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-27 | B/C / H | `v03-shape#null-ingested-at` — Exit + typed result (index 5 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-28 | B/C / H | `v03-shape#null-required` — Exit + typed result (index 6 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-29 | B/C / H | `v03-shape#minus-zero` — Exit + typed result (index 7 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-30 | B/C / H | `v03-shape#negative` — Exit + typed result (index 8 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-31 | B/C / H | `v03-shape#fraction` — Exit + typed result (index 9 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-32 | B/C / H | `v03-shape#exponent` — Exit + typed result (index 10 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-33 | B/C / H | `v03-shape#depth-32` — Exit + typed result (index 11 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-34 | B/C / H | `v03-domain#digits-400` — Exit + typed result (index 1 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-35 | B/C / H | `v03-domain#digits-5000` — Exit + typed result (index 2 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-36 | B/C / H | `v03-domain#bad-identifier` — Exit + typed result (index 3 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-37 | B/C / H | `v03-domain#bad-stream` — Exit + typed result (index 4 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-38 | B/C / H | `v03-domain#bad-ingested-at` — Exit + typed result (index 5 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-39 | B/C / H | `v03-identity#wrong-id` — Exit + typed result (index 1 INVALID/IDENTITY_MISMATCH, complete, 0) | Passed |
| V03-40 | B/C / H | `v03-identity#short-id` — Exit + typed result (index 2 INVALID/IDENTITY_MISMATCH, complete, 0) | Passed |
| V03-41 | B/C / H | `v03-identity#uppercase-id` — Exit + typed result (index 3 INVALID/IDENTITY_MISMATCH, complete, 0) | Passed |
| V03-42 | B/C / H | `v03-identity#foreign-valid` — Exit + typed result (index 4 INVALID/DATASET_MISMATCH, complete, 0) | Passed |
| V03-43 | B/C / H | `v03-version#int-2` — Exit + typed result (index 6 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-50 | B/C / H | `v03-pairs#p50` — Exit + typed result (index 1 INVALID/LINE_TOO_LARGE, complete, 0) | Passed |
| V03-51 | B/C / H | `v03-pairs#p51` — Exit + typed result (index 2 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-52 | B/C / H | `v03-pairs#p52` — Exit + typed result (index 3 INVALID/INVALID_JSON, complete, 0) | Passed |
| V03-53 | B/C / H | `v03-pairs#p53` — Exit + typed result (index 4 INVALID/DUPLICATE_KEY, complete, 0) | Passed |
| V03-54 | B/C / H | `v03-pairs#p54` — Exit + typed result (index 5 INVALID/DUPLICATE_KEY, complete, 0) | Passed |
| V03-55 | B/C / H | `v03-pairs#p55` — Exit + typed result (index 6 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-56 | B/C / H | `v03-pairs#p56` — Exit + typed result (index 7 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-57 | B/C / H | `v03-pairs#p57` — Exit + typed result (index 8 INVALID/SCHEMA_VERSION, complete, 0) | Passed |
| V03-58 | B/C / H | `v03-pairs#p58` — Exit + typed result (index 9 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-59 | B/C / H | `v03-pairs#p59` — Exit + typed result (index 10 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-60 | B/C / H | `v03-pairs#p60` — Exit + typed result (index 11 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-61 | B/C / H | `v03-pairs#p61` — Exit + typed result (index 12 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V03-62 | B/C / H | `v03-pairs#p62` — Exit + typed result (index 13 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-63 | B/C / H | `v03-pairs#p63` — Exit + typed result (index 14 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V03-64 | B/C / H | `v03-pairs#p64` — Exit + typed result (index 15 INVALID/IDENTITY_MISMATCH, complete, 0) | Passed |

### V04

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V04-01/crlf | C / H | `v04-crlf` — Exit + typed result (complete, 0) | Passed |
| V04-01/lf | C / H | `v04-lf` — Exit + typed result (complete, 0) | Passed |
| V04-01/no-final-lf | C / H | `v04-no-final-lf` — Exit + typed result (complete, 0) | Passed |
| V04-01/rust-crlf | B / R | `engine/tests/rows.rs:76` — CRLF framing strips single CR before LF | Passed |
| V04-01/rust-lf | B / R | `engine/tests/rows.rs:69` — LF framing matches raw line digests and file hash | Passed |
| V04-01/rust-no-final-lf | B / R | `engine/tests/rows.rs:84` — Unterminated final line accepted | Passed |
| V04-02 | C / H | `v04-empty-file` — Exit + typed result (complete, 0) | Passed |
| V04-03 | C / H | `v04-blank-line` — Exit + typed result (complete, 0) | Passed |
| V04-04/65536 | C / H | `v04-content-65536` — Exit + typed result (complete, 0) | Passed |
| V04-04/65536-crlf | C / H | `v04-65536-crlf` — Exit + typed result (complete, 0) | Passed |
| V04-04/rust-65536 | B / R | `engine/tests/rows.rs:90` — 65536-byte content accepted VALID | Passed |
| V04-04/rust-65536-crlf | B / R | `engine/tests/rows.rs:99` — 65536 bytes + CRLF accepted VALID, CR not hashed | Passed |
| V04-05 | C / H | `v04-content-65537` — Exit + typed result (complete, 0) | Passed |
| V04-05/rust | B / R | `engine/tests/rows.rs:109` — 65537 bytes LINE_TOO_LARGE, all bytes hashed | Passed |
| V04-06 | C / H | `v04-65536-cr-eof` — Exit + typed result (complete, 0) | Passed |
| V04-06/rust | B / R | `engine/tests/rows.rs:116` — 65536 bytes + trailing CR at EOF LINE_TOO_LARGE | Passed |
| V04-07 | C / H | `v04-mid-line-cr` — Exit + typed result (complete, 0) | Passed |
| V04-07/rust | B / R | `engine/tests/rows.rs:124` — Mid-line CR between JSON tokens VALID and hashed | Passed |
| V04-08 | C / H | `v04-cr-cr-lf` — Exit + typed result (complete, 0) | Passed |
| V04-08/rust | B / R | `engine/tests/rows.rs:132` — CR-CR-LF hashes first CR only and is VALID | Passed |
| V04-09 | C / H | `v04-oversize-then-valid` — Exit + typed result (complete, 0) | Passed |
| V04-10 | C / H | `v04-lf-to-crlf-old-manifest` — Exit + typed result (incomplete, 3) | Passed |
| V04-11 | B / R | `engine/tests/rows.rs:163` — All V04 framing cases identical at read sizes 1, 7, 65536 | Partial, missing scenarios (D-06) |

### V05

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V05-01/above-2p53 | B/C / H | `v05-valid#above-2p53` — Exit + typed result (index 0 VALID, complete, 0) | Passed |
| V05-01/i64-max | B/C / H | `v05-valid#i64-max` — Exit + typed result (index 1 VALID, complete, 0) | Passed |
| V05-01/rust-above-2p53 | B / R | `engine/tests/rows.rs:209` — Value above 2^53 VALID exact | Passed |
| V05-01/rust-i64-max | B / R | `engine/tests/rows.rs:226` — i64::MAX VALID exact | Passed |
| V05-02 | B/C / H | `v05-valid#leap-day` — Exit + typed result (index 2 VALID, complete, 0) | Passed |
| V05-02/rust | B / R | `engine/tests/rows.rs:232` — 2028-02-29 VALID | Passed |
| V05-03 | B/C / H | `v05-earliest` — Exit + typed result (complete, 0) | Passed |
| V05-03/rust | B / R | `engine/tests/rows.rs:238` — interval_start 2000-01-01T00:00:00.000000Z VALID | Passed |
| V05-04 | B/C / H | `v05-latest` — Exit + typed result (complete, 0) | Passed |
| V05-04/rust | B / R | `engine/tests/rows.rs:251` — observed_at 2099-12-31T23:59:59.999999Z VALID | Passed |
| V05-05/i64-max-plus-1 | B/C / H | `v05-invalid#i64-max-plus-1` — Exit + typed result (index 1 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-05/interval-underflow | B/C / H | `v05-invalid#interval-underflow` — Exit + typed result (index 3 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-05/lost-gt-sent | B/C / H | `v05-invalid#lost-gt-sent` — Exit + typed result (index 2 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-05/rust-i64-max-plus-1 | B / R | `engine/tests/rows.rs:259` — i64::MAX + 1 DOMAIN_RANGE | Passed |
| V05-05/rust-interval-underflow | B / R | `engine/tests/rows.rs:269` — interval underflow DOMAIN_RANGE | Passed |
| V05-05/rust-lost-gt-sent | B / R | `engine/tests/rows.rs:264` — lost > sent DOMAIN_RANGE | Passed |
| V05-06/after-2099 | B/C / H | `v05-invalid#after-2099` — Exit + typed result (index 8 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-06/bad-leap-day | B/C / H | `v05-invalid#bad-leap-day` — Exit + typed result (index 4 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-06/before-2000 | B/C / H | `v05-invalid#before-2000` — Exit + typed result (index 7 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-06/offset | B/C / H | `v05-invalid#offset` — Exit + typed result (index 6 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-06/rust-after-2099 | B / R | `engine/tests/rows.rs:294` — after 2099 DOMAIN_RANGE | Passed |
| V05-06/rust-bad-leap-day | B / R | `engine/tests/rows.rs:274` — 2026-02-29 DOMAIN_RANGE | Passed |
| V05-06/rust-before-2000 | B / R | `engine/tests/rows.rs:289` — before 2000 DOMAIN_RANGE | Passed |
| V05-06/rust-offset | B / R | `engine/tests/rows.rs:284` — timezone offset DOMAIN_RANGE | Passed |
| V05-06/rust-second-60 | B / R | `engine/tests/rows.rs:279` — second 60 DOMAIN_RANGE | Passed |
| V05-06/second-60 | B/C / H | `v05-invalid#second-60` — Exit + typed result (index 5 INVALID/DOMAIN_RANGE, complete, 0) | Passed |
| V05-07/exponent | B/C / H | `v05-invalid#exponent` — Exit + typed result (index 11 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V05-07/fraction | B/C / H | `v05-invalid#fraction` — Exit + typed result (index 10 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V05-07/negative | B/C / H | `v05-invalid#negative` — Exit + typed result (index 9 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V05-07/rust-exponent | B / R | `engine/tests/rows.rs:309` — exponent number FIELD_SHAPE | Passed |
| V05-07/rust-fraction | B / R | `engine/tests/rows.rs:304` — fraction number FIELD_SHAPE | Passed |
| V05-07/rust-negative | B / R | `engine/tests/rows.rs:299` — negative number FIELD_SHAPE | Passed |

### V06

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V06-01 | C / H | `v06-xx-equivalent` — Exit + typed result (complete, 0) | Passed |
| V06-02 | C / H | `v06-x-plus-malformed` — Exit + typed result (complete, 0) | Passed |
| V06-03 | C / H | `v06-x-plus-malformed-wrong-reason` — Exit + typed result (incomplete, 3) | Passed |
| V06-04 | C / H | `v06-xxy` — Exit + typed result (conflicted, 2) | Passed |
| V06-05 | C / H | `v06-yxx` — Exit + typed result (conflicted, 2) | Passed |
| V06-06 | C / H | `v06-xxy-across-windows` — Exit + typed result (conflicted, 2) | Passed |
| V06-07 | C / H | `v06-yxx-across-windows` — Exit + typed result (conflicted, 2) | Passed |
| V06-08 | C / R | `engine/tests/evaluation.rs:38` — XXY and YXX identical across segment boundaries at every position | Passed |
| V06-09 | C / H | `v06-two-conflicts` — Exit + typed result (conflicted, 2) | Passed |

### V07

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V07-01 | C / H | `v07-reject-swapped-for-duplicate` — Exit + typed result (incomplete, 3) | Passed |
| V07-02 | C / H | `v07-logical-content-only` — Exit + typed result (incomplete, 3) | Passed |
| V07-03 | C / H | `v07-extra-equivalent` — Exit + typed result (incomplete, 3) | Passed |
| V07-04 | C / H | `v07-missing-equivalent` — Exit + typed result (incomplete, 3) | Passed |
| V07-05 | C / H | `v07-logical-missing` — Exit + typed result (incomplete, 3) | Passed |
| V07-06 | C / H | `v07-logical-unexpected` — Exit + typed result (incomplete, 3) | Passed |
| V07-07 | C / H | `v07-equal-count-substitution` — Exit + typed result (incomplete, 3) | Passed |
| V07-08 | C / H | `v07-sorted-diagnostics` — Exit + typed result (incomplete, 3) | Passed |
| V07-09 | C / H | `v07-raw-content-altered` — Exit + typed result (incomplete, 3) | Passed |

### V08

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V08-01 | C / H | `v08-all-invalid-planned` — Exit + typed result (complete, 0) | Passed |
| V08-02 | C / H | `v08-invalid-wrong-reason` — Exit + typed result (incomplete, 3) | Passed |
| V08-03 | C / H | `v08-conflict-planned` — Exit + typed result (conflicted, 2) | Passed |
| V08-04 | C / H | `v08-conflict-planned-not-actual` — Exit + typed result (incomplete, 3) | Passed |
| V08-05 | C / H | `v08-hash-mismatch-only` — Exit + typed result (incomplete, 3) | Passed |
| V08-06 | C / H | `v08-conflict-plus-missing` — Exit + typed result (conflicted, 2) | Passed |
| V08-07 | C / H | `v08-conflict-plus-hash` — Exit + typed result (conflicted, 2) | Passed |
| V08-08 | C / H | `recipe:v08-08-cap-after-conflict` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V08-09 | C / R | `engine/tests/evaluation.rs:74` — Reader I/O failure after conflict yields RE4(INPUT_IO; full, null) | Passed |
| V08-10 | C / R | `engine/tests/evaluation.rs:106` — No status emitted before EOF | Passed |

### V09

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V09-01/before | C / H | `v09-start-1us-before` — Exit + typed result (complete, 0) | Passed |
| V09-01/on-boundary | C / H | `v09-start-on-boundary` — Exit + typed result (complete, 0) | Passed |
| V09-02 | C / H | `v09-worked-boundary` — Exit + typed result (complete, 0) | Passed |
| V09-03 | C / H | `v09-spans-boundary` — Exit + typed result (complete, 0) | Passed |

### V10

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V10-01 | C / H | `v10-worked-base` — Exit + typed result (complete, 0) | Passed |
| V10-02 | C / H | `v10-worked-loss` — Exit + typed result (complete, 0) | Passed |
| V10-03 | C / H | `v10-weighted-loss` — Exit + typed result (complete, 0) | Passed |
| V10-04 | C / H | `v10-zero-sent` — Exit + typed result (complete, 0) | Passed |

### V11

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V11-01/all-null | C / H | `v11-ranks-0-all-null` — Exit + typed result (complete, 0) | Passed |
| V11-01/zero-observations | C / H | `v11-ranks-0-empty` — Exit + typed result (complete, 0) | Passed |
| V11-02 | C / H | `v11-ranks-1` — Exit + typed result (complete, 0) | Passed |
| V11-03 | C / H | `v11-ranks-19` — Exit + typed result (complete, 0) | Passed |
| V11-04 | C / H | `v11-ranks-20` — Exit + typed result (complete, 0) | Passed |
| V11-05 | C / H | `v11-ranks-21` — Exit + typed result (complete, 0) | Passed |
| V11-06 | C / H | `v11-ranks-99` — Exit + typed result (complete, 0) | Passed |
| V11-07 | C / H | `v11-ranks-100` — Exit + typed result (complete, 0) | Passed |
| V11-08 | C / H | `v11-ranks-101` — Exit + typed result (complete, 0) | Passed |
| V11-09 | C / H | `v11-null-vs-zero` — Exit + typed result (complete, 0) | Passed |
| V11-10 | C / H | `v11-repeated-samples` — Exit + typed result (complete, 0) | Passed |

### V12

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V12-01 | C / H | `v12-two-max` — Exit + typed result (complete, 0) | Passed |
| V12-02 | C / H | `v12-three-max` — Exit + typed result (complete, 0) | Passed |
| V12-03 | C / H | `v12-adjacent-2p53` — Exit + typed result (complete, 0) | Passed |

### V13

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V13-01 | C / H | `v11-ranks-0-empty` — Exit + typed result (complete, 0) | Passed |
| V13-02 | C / H | `v08-all-invalid-planned` — Exit + typed result (complete, 0) | Passed |
| V13-03 | B / H | `v13-expected-out-of-range` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V13-04 | C / H | `v13-actual-out-of-range` — Exit + typed result (incomplete, 3) | Passed |
| V13-05 | C / H | `v13-out-of-range-conflict` — Exit + typed result (conflicted, 2) | Passed |
| V13-06 | C / H | `v13-end-2099` — Exit + typed result (complete, 0) | Passed |
| V13-07 | C / H | `v13-start-2000` — Exit + typed result (complete, 0) | Passed |
| V13-08 | C / H | `v13-range-lower-endpoint` — Exit + typed result (complete, 0) | Passed |
| V13-09 | C / H | `v13-range-upper-endpoint` — Exit + typed result (complete, 0) | Passed |

### V14

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V14-01 | C / H | `v14-permuted` — Exit + typed result (complete, 0) | Passed |
| V14-02 | C / R | `engine/tests/evaluation.rs:54` — Same result across read and segment sizes | Passed |
| V14-03/coarse | C / H | `v14-nested-coarse` — Exit + typed result (complete, 0) | Passed |
| V14-03/fine | C / H | `v14-nested-fine` — Exit + typed result (complete, 0) | Passed |
| V14-04 | C / H | `v14-nested-repeated` — Exit + typed result (complete, 0) | Passed |
| V14-05 | C / R | `engine/tests/properties.rs:216` — Property tests pass with recorded seeds | Passed |

### V15

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V15/M01 | A / X | M01 — Harness mutant M01 caught with exact predicted outcome change | Caught |
| V15/M02 | A / X | M02 — Harness mutant M02 caught with exact predicted outcome change | Caught |
| V15/M03 | A / X | M03 — Harness mutant M03 caught with exact predicted outcome change | Caught |
| V15/M04 | A / X | M04 — Harness mutant M04 caught with exact predicted outcome change | Caught |
| V15/M05 | B / T | M05 — Write interval_us in milliseconds in both files | Caught |
| V15/M06 | B / T | M06 — Skip the expected_logical sort | Caught / hand rebuild |
| V15/M07 | B / R | M07 — Skip the dataset check | Caught |
| V15/M08 | B / R | M08 — Swap DOMAIN_RANGE and IDENTITY_MISMATCH | Caught |
| V15/M09 | B / R | M09 — Swap SCHEMA_VERSION and FIELD_SHAPE | Caught |
| V15/M10 | B / R | M10 — Include the CR in the CRLF line hash | Caught |
| V15/M11 | B / R | M11 — Skip identity and hash checks in the manifest | Caught |
| V15/M12 | B / R | M12 — Check shape before list length | Caught |
| V15/M13 | B / R | M13 — Check the product before the window count | Caught |
| V15/M14 | B / R | M14 — After the attempt cap, hash to the end and output the hash | Caught |
| V15/M15 | B / R | M15 — After the attempt cap, read to the end but still output null | Caught |
| V15/M16 | B / R | M16 — Open the input before checking the manifest, and ignore the error | Caught |
| V15/M17 | B / R | M17 — A usage error exits 2 | Caught / hand rebuild |
| V15/M18 | C / R | M18 — Last write wins | Caught |
| V15/M19 | C / R | M19 — First write wins | Caught |
| V15/M20 | C / R | M20 — Keep only the latest equivalent copy | Caught |
| V15/M21 | C / R | M21 — Compare logical sets by count only | Caught |
| V15/M22 | C / R | M22 — Compare logical IDs only | Caught / hand rebuild |
| V15/M23 | C / R | M23 — Ignore invalid rows | Caught |
| V15/M24 | C / R | M24 — Use the interval end for the bucket (an end past the range stays in the last bucket) | Caught |
| V15/M25 | C / R | M25 — Treat the bucket end as inclusive | Caught |
| V15/M26 | C / R | M26 — Average the loss rates | Caught |
| V15/M27 | C / R | M27 — Remove repeated samples | Caught |
| V15/M28 | C / R | M28 — Count null as a zero sample | Caught |
| V15/M29 | C / R | M29 — p95 rank plus one; p99 unchanged | Caught |
| V15/M30 | C / R | M30 — Convert counts through f64 | Caught |
| V15/M31 | C / R | M31 — Sum with i64::wrapping_add | Caught |

### V16

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V16-01 | C / H | `v04-content-65537` — Exit + typed result (complete, 0) | Passed |
| V16-02/depth-32 | C / H | `v16-row-depth-32-33#depth-32` — Exit + typed result (index 1 INVALID/FIELD_SHAPE, complete, 0) | Passed |
| V16-02/depth-33 | C / H | `v16-row-depth-32-33#depth-33` — Exit + typed result (index 2 INVALID/INVALID_JSON, complete, 0) | Passed |
| V16-03 | D / H | `recipe:v16-03-100k-valid` — Exit + typed result (complete, 0) | Passed |
| V16-04 | B / H | `recipe:v16-04-100001-records` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-05/extra-lf | B / H | `recipe:v16-05-extra-lf` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-05/framing | B / R | `engine/tests/rows.rs:180` — 100000 records with single final LF: normal EOF, full hash, no cap error | Passed |
| V16-05/result | D / H | `recipe:v16-05-final-lf-result` — Exit + typed result (complete, 0) | Passed |
| V16-06 | D / H | `recipe:v16-06-input-256mib` — Exit + typed result (complete, 0) | Passed |
| V16-07 | B / H | `recipe:v16-07-input-256mib-plus-1` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-08 | D / H | `recipe:v16-08-manifest-128mib` — Exit + typed result (complete, 0) | Passed |
| V16-09 | B / H | `recipe:v16-09-manifest-128mib-plus-1` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-10 | B / H | `recipe:v16-10-attempts-100001` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-11 | B / H | `recipe:v16-11-logical-100001` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-12 | B / H | `recipe:v16-12-escaped-attempts-100001` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-13 | B / H | `recipe:v16-13-logical-num-attempts-100001` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-14 | D / H | `recipe:v16-14-windows-100000` — Exit + typed result (complete, 0) | Passed |
| V16-15 | B / H | `v16-windows-100001` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-16 | B / H | `v16-manifest-depth33-then-syntax` — Exit + typed result (RESOURCE_LIMIT, run_error, 4) | Passed |
| V16-17 | B / H | `v16-manifest-syntax-then-depth33` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V16-18 | B / H | `v16-manifest-surrogate-then-depth33` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V16-19 | B / H | `v16-manifest-depth32-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V16-20 | B / H | `v16-manifest-malformed-in-cap` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V16-21/input-missing | B / H | `recipe:v16-21-missing-input` — Exit + typed result (INPUT_IO, run_error, 4) | Passed |
| V16-21/manifest-missing | B / H | `recipe:v16-21-missing-manifest` — Exit + typed result (MANIFEST_IO, run_error, 4) | Passed |
| V16-22 | B / R | `engine/tests/runs.rs:85` — Partway manifest read error yields RE4(MANIFEST_IO; null, null) | Passed |
| V16-23 | B / R | `engine/tests/runs.rs:98` — Partway input read error yields RE4(INPUT_IO; full, null) | Passed |
| V16-24 | B / R | `engine/tests/runs.rs:140` — Zero read calls after cap-proving byte at read sizes 1 and 65536 | Passed |
| V16-25 | C / R | `engine/tests/evaluation.rs:139` — Checked i128 overflow yields typed ARITHMETIC_ERROR, exit 4, both hashes kept | Passed |
| V16-26 | C / N | `v16-26-stdout-closed-pipe` — CLI exit, output checks | Passed |
| V16-27 | D / N | `recipe:v16-27-stdout-closes-midway` — CLI exit, output checks (4, midway_pipe) | Passed |

### V17

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V17-01 | B,C,D / O | Versions, lint, test, build | Ran |
| V17-02 | B,D / O | Audit clone + IPv4/IPv6 sandbox deny | Ran |
| V17-03 | D / O | A/B/C notes + later D-only note | Pinned checkout missing D note. Owner review open |
| V17-04 | D / O | Plan §11 / owner defect exercise | NOT RUN |

### V18

| ID | Gate / kind | Detector and observation | Audit evidence |
|---|---|---|---|
| V18-01/duplicate | B / H | `v18-01-duplicate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-01/escaped-duplicate | B / H | `v18-01-escaped-duplicate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-01/missing | B / H | `v18-01-missing` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-01/unknown | B / H | `v18-01-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/attempt-missing | B / H | `v18-02-att-missing` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/attempt-unknown | B / H | `v18-02-att-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/business_content-ingested_at | B / H | `v18-02-bc-ingested-at` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/business_content-missing | B / H | `v18-02-bc-missing` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/business_content-unknown | B / H | `v18-02-bc-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/generator_config-missing | B / H | `v18-02-gc-missing` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/generator_config-unknown | B / H | `v18-02-gc-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/logical-missing | B / H | `v18-02-log-missing` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-02/logical-unknown | B / H | `v18-02-log-unknown` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-03/unknown-profile | B / H | `v18-03-unknown-profile` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-03/version-1.0 | B / H | `v18-03-version-1-0` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-03/version-2 | B / H | `v18-03-version-2` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-03/version-string-1 | B / H | `v18-03-version-string-1` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/curated-nonnull-base_time | B / H | `v18-04-curated-nonnull-base_time` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/curated-nonnull-generator_config | B / H | `v18-04-curated-nonnull-generator_config` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/curated-nonnull-generator_version | B / H | `v18-04-curated-nonnull-generator_version` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/curated-nonnull-seed | B / H | `v18-04-curated-nonnull-seed` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/normal-null-base_time | B / H | `v18-04-normal-null-base_time` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/normal-null-generator_config | B / H | `v18-04-normal-null-generator_config` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/normal-null-generator_version | B / H | `v18-04-normal-null-generator_version` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/normal-null-seed | B / H | `v18-04-normal-null-seed` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-04/null-elsewhere | B / H | `v18-04-null-elsewhere` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/empty | B / H | `v18-05-empty` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/leading-zero | B / H | `v18-05-leading-zero` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/negative | B / H | `v18-05-negative` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/number | B / H | `v18-05-number` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/over-bound | B / H | `v18-05-over-bound` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-05/plus | B / H | `v18-05-plus` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-06/bad-identifier | B / H | `v18-06-bad-identifier` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-06/bad-timestamp | B / H | `v18-06-bad-timestamp` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-06/hash-63 | B / H | `v18-06-hash-63` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-06/uppercase-hash | B / H | `v18-06-uppercase-hash` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-06/wrong-mode | B / H | `v18-06-wrong-mode` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-07/end-unaligned | B / H | `v18-07-end-unaligned` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-07/outside-range | B / H | `v18-07-outside-range` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-07/reversed | B / H | `v18-07-reversed` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-07/start-eq-end | B / H | `v18-07-start-eq-end` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-07/start-unaligned | B / H | `v18-07-start-unaligned` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-08/item-id-mismatch | B / H | `v18-08-item-id-mismatch` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-08/other-dataset | B / H | `v18-08-other-dataset` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-08/wrong-event-id | B / H | `v18-08-wrong-event-id` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-08/wrong-payload-hash | B / H | `v18-08-wrong-payload-hash` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-09/duplicate-id | B / H | `v18-09-duplicate-id` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-09/lost-gt-sent | B / H | `v18-09-lost-gt-sent` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-09/start-at-end | B / H | `v18-09-start-at-end` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-09/start-before-range | B / H | `v18-09-start-before-range` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-10/duplicate | B / H | `v18-10-duplicate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-10/gap | B / H | `v18-10-gap` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-10/not-starting-at-0 | B / H | `v18-10-not-starting-at-0` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/conflict-with-logical | B / H | `v18-11-conflict-with-logical` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/conflict-with-valid | B / H | `v18-11-conflict-with-valid` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/duplicate-before-valid | B / H | `v18-11-duplicate-before-valid` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/invalid-with-id | B / H | `v18-11-invalid-with-id` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/invalid-without-reason | B / H | `v18-11-invalid-without-reason` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/logical-without-valid | B / H | `v18-11-logical-without-valid` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/lone-conflict | B / H | `v18-11-lone-conflict` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/two-valid | B / H | `v18-11-two-valid` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/valid-with-reason | B / H | `v18-11-valid-with-reason` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-11/valid-without-logical | B / H | `v18-11-valid-without-logical` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/planned-duplicate | B / H | `v18-12-planned-duplicate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/product-over-100000 | B / H | `v18-12-product-over-100000` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-counts | B / H | `v18-12-wrong-counts` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-domain | B / H | `v18-12-wrong-domain` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-interval | B / H | `v18-12-wrong-interval` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-node-id | B / H | `v18-12-wrong-node-id` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-region | B / H | `v18-12-wrong-region` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-sequence | B / H | `v18-12-wrong-sequence` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-12/wrong-time | B / H | `v18-12-wrong-time` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/array-root | B / H | `v18-13-array-root` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/bom | B / H | `v18-13-bom` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/invalid-utf8 | B / H | `v18-13-invalid-utf8` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/lone-surrogate | B / H | `v18-13-lone-surrogate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/nan | B / H | `v18-13-nan` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-13/trailing-bytes | B / H | `v18-13-trailing-bytes` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-14 | C / H | `v18-14-accepted-reordered-curated` — Exit + typed result (complete, 0) | Passed |
| V18-14/attempts-out-of-order | C / H | `v18-14-attempts-out-of-order` — Exit + typed result (complete, 0) | Passed |
| V18-14/property-order-whitespace | C / H | `v18-14-manifest-property-order` — Exit + typed result (complete, 0) | Passed |
| V18-15 | C / H | `v07-logical-content-only` — Exit + typed result (incomplete, 3) | Passed |
| V18-16 | B / R | `engine/tests/runs.rs:28` — Zero input opens across every rejected manifest in frozen set | Partial, substitutes recipe cases (D-07) |
| V18-17/null | B / H | `v18-17-logical-null` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-17/number | B / H | `v18-17-logical-number` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-17/object | B / H | `v18-17-logical-object` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-18/null | B / H | `v18-18-attempts-null` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-18/number | B / H | `v18-18-attempts-number` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-18/object | B / H | `v18-18-attempts-object` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-19 | B / H | `v18-19-orphan-duplicate` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-GA02/array | B / H | `v18-ga02-disposition-array` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |
| V18-GA02/object | B / H | `v18-ga02-disposition-object` — Exit + typed result (MANIFEST_INVALID, run_error, 4) | Passed |

