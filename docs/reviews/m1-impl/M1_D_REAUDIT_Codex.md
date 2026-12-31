# NetworkPulse M1-D independent re-audit

**Verdict — CHANGES REQUIRED.** New findings total four P1 and one P2. The product corrects the observed record-precedence, publication-path and cap-hashing defects. The gate and mutant summaries can still give credit for evidence they did not obtain. Gate D remains an owner decision.

## Scope and identity

I reviewed detached commit `176f7672292d62002270e53ab29feb6f982b4300` against base `8e43110b9d7e431e5cedd7c4cc408792e51b786b` and the previously audited `7ec3e0e9fd0efce4bac3a5980c3169cc58589d94`. I reviewed both diffs and recorded my first observations in [first-view.md](/Users/bxl/workspace/np-m1d-reaudit/first-view.md) before opening the author's resolution and D evidence. From the author's run on `1c01b394ae6701e4e6289608a6cd2f7ac71e1027` to the audited commit, only four files changed, all Markdown. They are the D learning notes, independence record, D evidence and audit resolution.

- Both supplied SHA-256 values matched. Spec and Verification Plan v0.4, Errata, and all 11 baseline fingerprints matched both this checkout and `6f8dace`. Plan 0.2.1 matches `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01`.
- The externally supplied root `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` verified all 885 approved files, including recipe and namespace metadata. No listed path or the fingerprint table appears in any per-commit change after `36a96a3`. The freeze is an ancestor of `e8540b9`, the first production commit. [Identity log](/Users/bxl/workspace/np-m1d-reaudit/logs/identity.txt)
- I used two `git clone --no-local` checkouts outside the source repository and verified both were initially empty of tracked changes, untracked and ignored files. Acceptance ran only in `clone`. Separate commands for instrumentation and the old or mutated code ran in `probes`. On macOS, `sandbox-exec` denied IPv4 and IPv6 loopback connect with `EPERM`. The monitor and `/usr/bin/time -l` worked in that sandbox.
- Go 1.27.5 darwin/arm64, Rust 1.101.0 aarch64-apple-darwin and Python 3.14.11 matched the pins. Offline Cargo tree and metadata showed the direct pins and allowed features, with `sha2` defaults off and `proptest` using std and regex-syntax. The native dependency choices are MIT/Apache-2.0, with `zmij` MIT-only, `memchr` offering MIT/Unlicense and `unicode-ident` also requiring Unicode-3.0. The inactive `r-efi` lock entry also offers LGPL-2.1-or-later. Go has no external module dependencies. Lockfile SHA-256 matches `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3`. [Cargo feature tree](/Users/bxl/workspace/np-m1d-reaudit/logs/cargo-tree.txt)
- I verified the integrated order A2 `f46b776`, A3/A4 `3284f85`, A6a `4fcf952`, A5/A6b `557a347`, then freeze and production. I independently derived the input and manifest for both goldens from the Spec and compared exact bytes. In v2 the two window counts are 4 and 2, both null and non-null latencies occur, and delivery and event-ID order differ. The evaluator results matched the frozen results. This supports fixture and namespace acceptance separately from the evaluator's snapshot-relative certification. The clean-room mapping and the author access statement are records I read. The account and machine are shared, so the latter provides procedural evidence. [Golden verification log](/Users/bxl/workspace/np-m1d-reaudit/logs/goldens-hand.txt)

All post-freeze edits under the harness and mutant directories are outside the root.

| Commit | Paths under those directories | Review |
|---|---|---|
| `2e46b56` | `tests/harness/{gate_report,mutants,production_mutants}.py`; `tests/mutants/go/{M05.patch,M06.patch,map.json}`; `tests/mutants/rust/{M07.patch–M17.patch,map.json}` | Added production detectors and supplemental named-test checks. |
| `bb96966` | `tests/harness/production_mutants.py` | Large-detector memory check. |
| `dbe48ca` | `tests/harness/{mutants,production_mutants}.py`; `tests/mutants/rust/{M18.patch–M31.patch,map.json}` | Added C detectors and cleans both Cargo profiles per mutant. |
| `a082dbe` | `tests/harness/gate_report.py` | Requires the evaluator at C/D for the two early controls. |
| `f961f66` | `tests/mutants/rust/M14.patch` | Adapts the detector to consumption-based file hashing. See R-05. |
| `1c01b39` | `tests/harness/{gate_report,mutants,production_mutants,test_gate_tools}.py` | Adds fail-closed checks for several states. See D-02, D-03 and R-01 through R-03 for gaps. |

## Earlier findings

| ID | State | Evidence |
|---|---|---|
| D-01 | Closed | A new nested array/escaped duplicate produced INVALID_JSON. The correct plan certified with exit 0. Planning DUPLICATE_KEY instead yielded exit 3 with no aggregates. The object variant returned DUPLICATE_KEY. Syntax, depth, UTF-8 and line-size controls each won as specified. The old binary reversed the first pair. The new tests are outside the approval root and provide snapshot-relative evidence. No frozen case was added. [record.rs](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/src/record.rs:103) |
| D-02 | Partly closed | The original ignored-plus-pass probe now earns zero credit. A cross-language name earns no credit for the required language, and duplicate detected names, failed processes, wrong-gate mutant reports and phase breaches are rejected. Plan §9.1 binds language and exact name, so I accept the author's reading that no target is independently pinned. I still verified the current named implementations. A same-gate report marked `complete:false` with M99 carrying `mutant_M14` still credits M14. The reader binds neither the mutant ID nor evidence of its detector run. [gate_report.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/gate_report.py:152) |
| D-03 | Partly closed | The required inventory now comes from the approved table and catches missing or duplicate IDs. The skip option is gone and the real clean rerun invokes both Python discovery commands. Its completion test still accepts zero cases and ignores missing or inconsistent report fields. See R-01 and R-03. [mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/mutants.py:322) |
| D-04 | Closed | The original false-success path on command failure is closed. A reader stub exiting 7 with plausible output stopped the recipe at scenario 1 and Make exited 2. A real semantic or missing-measurement gap remains in R-04. [Makefile](/Users/bxl/workspace/np-m1d-reaudit/clone/Makefile:131) |
| D-05 | Closed | Every detector and secondary detector receives the large-host check when required. It refuses 1 byte under either threshold. Incoming source size and existing scratch are checked before copying. The existing supervisor also checks scratch before launching builds. [production_mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/production_mutants.py:149) |
| D-06 | Closed | `chunk_sizes` covers the 13 V04 inputs at 1, 7 and 65,536. It checks ordered content, raw line digests, indices, counts and file digest. All four earlier omissions are now included. [rows.rs](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/tests/rows.rs:165) |
| D-07 | Closed | The opener-count test runs the committed rejected manifests and the six previously missing recipe dispositions. It checks actual manifest digest or absence and the expected result hash for the six. The large and small case runs separately checked the frozen full results. [runs.rs](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/tests/runs.rs:49) |
| D-08 | Closed | A relative symlink followed by `..` and invocation from a symlink-spelled working folder both produced the requested files. Aliases, missing parent, directory syntax through a regular file or symlink to one, and trailing slash returned exit 4. Old-code controls reproduced success at the wrong path. [publish.go](/Users/bxl/workspace/np-m1d-reaudit/clone/simulator/internal/publish/publish.go:87) |
| D-09 | Still open | The sequential injected replacement test passed, and the documentation now names the race. Plan §7.5 step 4 says to remove the published target only while it is still the same file. Two `Lstat` calls and a separate `Remove` cannot establish that condition at removal. A replacement after `SameFile` remains removable. This is a source review of the interleaving. The plan's exception for a kill or power loss does not dispose of it. [publish.go](/Users/bxl/workspace/np-m1d-reaudit/clone/simulator/internal/publish/publish.go:126) |
| D-10 | Closed | A deliberately failing M25 property saved `engine/tests/properties.regressions`. It failed on replay under a different seed before generating anything new. With the original shrink budget the minimized input was identical. It passed after restoring the product, and the regression file stayed byte-identical. [Property configuration](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/tests/common/mod.rs:283) |
| D-11 | Closed | An independent unit probe used mixed LF and CRLF records plus a non-LF suffix after attempt 100,000. The old code included suffix bytes at all three read sizes. The corrected hash equaled the consumed prefix at 1, 7 and 65,536. An EOF control also confirmed isolated CR and both digests. [framing.rs](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/src/framing.rs:78) |
| D-12 | Closed | The author is right about the existing map. The added pointer resolves both previously cited clean-room IDs to `f46b776` and `4fcf952`. I resolved each integrated object and checked its order. [Gate A integration map](/Users/bxl/workspace/np-m1d-reaudit/clone/docs/reviews/m1-impl/M1_GATE_A_INTEGRATION_EVIDENCE.md:71) |

## New findings

### R-01 — P1 — An empty or failed case report can pass the gate summary

**Clause:** Plan §§9.1, 9.4 and 10.1 require every due case and a full clean rerun. **Location:** [gate_report.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/gate_report.py:92), [mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/mutants.py:345) and [mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/mutants.py:447).

**Input:** A successful named-test run and one case command exiting 1 with a parsed object whose `results` is empty. **Expected:** Failed or incomplete suite; no clean-rerun success. **Observed:** In a report-only probe, `report_cases` returned empty errors and zero due failures. The full report-only invocation consequently returned exit 0 and `ok:true` with zero due cases. It does not reconcile reported IDs with the frozen inventory and uses the exit status only when JSON parsing fails. In a separate probe, an empty clean-rerun report with exit 0 kept `failed=None`, which the outer check treats as zero. The actual current reports contained all 247 case IDs. The sample reports were injected into the summary functions only. [Report probes](/Users/bxl/workspace/np-m1d-reaudit/logs/gate-probes-new.txt)

### R-02 — P1 — A mutant detector can count an unrelated rejection

**Clause:** Plan §9.4 requires normal completion and the intended wrong observation. Timeouts, resource loss or an unrelated panic do not prove a catch. **Location:** [production_mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/production_mutants.py:192), [production_mutants.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/production_mutants.py:249).

**Input:** A single-case detector captures the exact mutated value at program exit 4, while its completed case report says `rejected:RESOURCE_BUDGET`. **Expected:** The mutant is unmeasured or fails the runner's evidence check. **Observed:** A probe of `_detect` returned the same two values as for a semantic mismatch, and `Runner.test` uses that pair to credit the mutant. The case rejection stage has been lost. The Cargo branch similarly accepts exit 101 with the last wrong marker without deciding whether the named assertion or an unrelated panic ended the test. The outer monitor still rejects its own recorded breaches. [Report probes](/Users/bxl/workspace/np-m1d-reaudit/logs/gate-probes-new.txt)

### R-03 — P1 — The gate credits empty Python discovery and zero property trials

**Clause:** Plan §§9.4 and 10.1 require the reference and harness self-tests to run in the full clean rerun. **Location:** [gate_report.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/gate_report.py:141), [test_gate_tools.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/test_gate_tools.py:66).

**Input:** Python discovery reports exit 0 with `Ran 0 tests` and `OK`. **Expected:** Missing self-test evidence fails the rerun. **Observed:** `report_self_tests` returned no errors in a report-only probe. The corresponding test covers a nonzero process status and misses empty discovery. A reported skip did fail the check. In a separate direct run with no saved regressions, `PROPTEST_CASES=0` produced the same passing named-test lines while generating zero samples. The gate inherits that setting and records names, so the resulting report does not demonstrate V14-05’s generated trials. I removed the override for acceptance. The real acceptance run executed 15 reference and 76 harness tests. [Report probes](/Users/bxl/workspace/np-m1d-reaudit/logs/gate-probes-new.txt)

### R-04 — P1 — Parser profiling still succeeds without a memory result or the expected scenario outcome

**Clause:** Plan §§7.4, 10.1 and 10.2 require measured scenarios and resource evidence. **Location:** [Makefile](/Users/bxl/workspace/np-m1d-reaudit/clone/Makefile:127), [parse_profile.rs](/Users/bxl/workspace/np-m1d-reaudit/clone/engine/examples/parse_profile.rs:38), [test_gate_tools.py](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/harness/test_gate_tools.py:168).

**Input:** The measurement process exits 0 and prints only `0.01 real`. **Expected:** No memory peak was measured, so profiling fails. **Observed:** The recipe completed all five scenarios and returned 0. It also returned 0 when an exit-0 stub printed `outcome=Invalid` for all scenarios, including both legal manifests and the input-reader scenario. The real manifest reader reports either parse outcome at exit 0, so its status cannot enforce the distinction by itself. The author's self-test uses exit status to test the original fix and intentionally supplies no memory peak even for its success control. Plan §10.2's large-run host preflight is also absent from this target. I checked the host separately before the real run. [Profile stub output](/Users/bxl/workspace/np-m1d-reaudit/logs/profile-stub-missing.txt)

### R-05 — P2 — M14 also changes the result of a raw-byte cap failure

**Clause:** Plan §9.4 defines M14 as continuing after the attempt cap and emitting the full input hash. **Location:** [M14.patch](/Users/bxl/workspace/np-m1d-reaudit/clone/tests/mutants/rust/M14.patch:1), especially the change to `snapshot.rs` near the end. **Input:** One unterminated record of 256 MiB plus one byte, with an accepted manifest. **Expected for the named mutation:** The raw-byte cap alone returns exit 4, RESOURCE_LIMIT and a null input hash. **Observed:** The baseline returned null. The manual mutant emitted the independently checked SHA-256 of the 256 MiB prefix, `a6d72ac7690f53be6ae46ba88506bd97302a093f7108472bd9efc3cefda06484`. V16-04 still catches M14 for the intended attempt-cap behavior and full digest. The extra mutation of the raw-cap result weakens isolation of the patch.

## Coverage and behavior

I reviewed the entire base-to-head change and traced the approved coverage IDs to the current runs below. The prior audit covers the unchanged broader production code and detailed labelled-row assertions. On this re-audit I inspected the changed validation, framing and publication paths and their callers. The exact frozen comparison and the independent synthetic controls exercised separate aspects of the contract.

- **Record and manifest.** Besides D-01, a duplicate outranked a bad version, a bad version outranked an unknown field, and a later syntax, depth or UTF-8 fault outranked a detected duplicate. Small E01 and PI-1 contrasts and the six exact recipe-manifest dispositions corroborate manifest-first validation. The separate recipe tests exercise the run cap, input I/O and independently frozen results.
- **Framing and reconciliation.** Full-file hashing includes physical delimiters. Exact line content drops one CR only before LF. Complete and incomplete results in the precedence probes stayed distinct even with the same input and a different planned reason. The unchanged status and aggregation implementations were covered by the frozen complete/conflicted/incomplete cases, the end-to-end goldens and the fresh independent seed. A separate three-observation probe crossed a one-microsecond bucket boundary, kept null and zero latencies distinct and summed two maximum i64 values to 18446744073709551614. A changed version correctly took precedence over the accompanying input-hash mismatch. [Metrics probe](/Users/bxl/workspace/np-m1d-reaudit/logs/metrics-probe.txt) V06-08 and V14-02 exercise read segmentation. There is no separate runtime batching option.
- **Go publication.** The resolver preserves raw parent components until symlink resolution. The final target is not followed. Relative, absolute and symlink spellings, an invalid intermediate component, and the no-overwrite and rollback unit tests exercise the ordinary publication paths. D-09 remains the concurrent replacement limit.
- **Evidence self-tests.** All twelve added Python tests ran. They exercise single-name credit, language binding, nonzero exits, wrong-gate reports, recorded phase breaches, frozen mutant inventory, low host/scratch budgets, and the failed-reader recipe. The narrower inputs in R-01–R-04 show what those tests still do not cover. The old runner used a dev-only Cargo clean, allowing release artifacts to survive into a new baseline. The current runner cleans both profiles. The manual mutant builds used a separate target directory from the accepted binaries.
- **Owner rows.** V17-01 and V17-02 have local command and sandbox evidence. I read the four learning notes for V17-03 and found the planned topics, including ownership, borrowing, traits, Option/Result, checked arithmetic and property replay. Owner review/sign-off is open. V17-04 belongs to the owner exercise and was NOT RUN. E04-01 and E04-02 were independently corroborated as above. E04-03 depends on M06's exact-manifest detector.

## Commands, measurements and comparison

Each command ran sequentially with the launched root and a network-denied checkout. The command times and process RSS refer to the first pass. For the first six commands, the tree and scratch columns come from a second, monitored pass using warm caches. The case and mutant columns come from the harness reports, and the profile columns use an outer monitor around the entire target. Outer monitor scratch includes captured audit logs. All peaks are sampled where reported as trees or scratch.

| Command | Exit | Wall (s) | Max process RSS (MiB) | Peak tree RSS (MiB) | Peak scratch (MiB) | Result |
|---|---:|---:|---:|---:|---:|---|
| `make versions` | 0 | 0.18 | 30.3 | 39.3 | 451.0 | pins matched |
| `make verify-approved` | 0 | 0.41 | 35.0 | 104.6 | 451.0 | 885 approved files and full preflight |
| `make lint` | 0 | 6.21 | 274.0 | 133.1 | 451.0 | format, vet and Clippy |
| `make build` | 0 | 4.07 | 258.3 | 110.8 | 451.0 | arm64 Go and Rust executables |
| `make test` | 0 | 37.82 | 483.2 | 522.8 | 451.1 | 15 reference, 76 harness, 4 Go packages, 58 Rust |
| `make coverage-check GATE=D` | 0 | 0.12 | 48.2 | 84.0 | 451.1 | 402 definitions |
| `make verify GATE=D` | 0 | 116.41 | 42.1 | 73.4 | 430.1 | 235/235 small |
| `make verify-limits GATE=D` | 0 | 36.49 | 437.1 | 472.2 | 674.9 | 12/12 large |
| `make mutants GATE=D` | 0 | 400.97 | 475.3 | 1124.4 | 889.0 | 31/31; clean rerun 247/247 cases and 40/40 named tests |
| `make profile` | 0 | 13.46 | 366.0 | 700.4 | 706.9 | 5/5 readers |

All first-run and repeated measurements stayed below 4 GiB RSS and 2 GiB scratch. The largest parser-reader measurement was repeated keys at 336.8 MiB. The distinct-key, largest-legal, padded and single-line reader peaks were 246.0, 162.4, 129.9 and 2.0 MiB. The first two were rejected as invalid, the legal manifest counted 100,000 logical entries and attempts, the padded manifest counted zero, and the raw reader reported one oversized record. The largest end-to-end evaluator peak in the large cases was V16-03 at 244.6 MiB. [Profile output](/Users/bxl/workspace/np-m1d-reaudit/logs/profile.stdout)

### Independent probes

| Probe | Command or input | Result |
|---|---|---|
| Old and current evaluator/generator | Direct guarded release builds in the old disposable checkout, then direct CLI invocations with 16 reason/plan combinations and seven path scenarios on each binary pair | Reproduced D-01 and D-08 on the old commit. New outcomes matched all planned controls. [Old](/Users/bxl/workspace/np-m1d-reaudit/logs/behavior-old.txt) · [Current](/Users/bxl/workspace/np-m1d-reaudit/logs/behavior-new.txt) |
| Large-host and profile controls | Python helper probes at threshold and one byte short, the original timing pipeline with `false`, the current recipe in scratch with a guard stub | The old disk check credited insufficient capacity and the old pipeline gave exit 0. The updated disk and nonzero-reader checks refused. A missing measurement still returned 0 as in R-04. [Budget comparison](/Users/bxl/workspace/np-m1d-reaudit/logs/preflight-probes-new.txt) |
| D-11 hash boundary | Direct `cargo test --lib framing::independent_audit_probe::audit_cap_hash_and_delimiter_boundaries -- --exact` with an added test in the disposable checkout only | Old code exit 101 with three digests that included part of the unconsumed suffix. New code exit 0. The first filter omitted the Rust module prefix and selected zero tests. The qualified rerun selected one per commit. [Old](/Users/bxl/workspace/np-m1d-reaudit/logs/old-framing-exact.stdout) · [Current](/Users/bxl/workspace/np-m1d-reaudit/logs/new-framing-exact.stdout) |
| M13 by hand | `git apply` then locked offline release build and direct `np-eval` on E01-01 | Both exit 4. RESOURCE_LIMIT became MANIFEST_INVALID. |
| M14 by hand | Same build method, approved V16-04 input/manifest separately checked for size and hash, then a sparse 256 MiB + 1 raw-cap contrast | Both exit 4. On V16-04, RESOURCE_LIMIT was retained and the null input hash became the exact full input digest `5c24c22ad1ebc9462a1e5952e5d6d6caf61138afab6f8cfe652a3b2fbebd257f`. The raw-cap contrast reproduced R-05. |
| M17 by hand | Same build method, direct `np-eval` without arguments | Exit 4 became exit 2, both with empty stdout and the expected usage diagnostic. |
| Fresh properties | `PROPTEST_RNG_SEED=734135071 cargo test --locked --offline --test properties --test scan_properties` | Exit 0. Ran with defaults of 1,000 metric and 4,000 generated trials per scanner property. The scanner target also has one deterministic test. [Fresh property output](/Users/bxl/workspace/np-m1d-reaudit/logs/property-fresh.stdout) |
| Saved-property replay | Apply M25 in disposable clone, run `cargo test --test properties` with seed 734135073, then replay with seed 734135079 and zero fresh trials | Exits 101 and 101. Setting the replay shrink budget to 4,000 reproduces the same minimized input. The first zero-trial replay also failed but inherited zero shrink iterations. Removing M25 yielded exit 0 on the saved input and left the file digest unchanged. [Replay output](/Users/bxl/workspace/np-m1d-reaudit/logs/property-m25-replay-with-shrink.stdout) |
| Report-only controls | Run the summary helpers and gate command entry with synthetic process reports. Run named Rust targets directly with `PROPTEST_CASES=0` on an empty regression set | The gate entry returned 0 with zero due cases and zero Python tests. Rust printed its ordinary pass names with zero generated trials. See R-01 and R-03. [Gate control](/Users/bxl/workspace/np-m1d-reaudit/logs/gate-probes-new.txt) |

### Differences from the author’s evidence

- Exit codes, suite counts, complete mutant inventory, 40 named tests, parser outcomes and 337 MiB rounded parser peak match the resolution. M01–M04 show the four intended rejection-to-acceptance transitions and accept golden v1 before and after each patch. For all 27 production mutants I compared the declared detector coverage IDs and exact observed correct and mutated values. The actual rerun lists mutants as NOT RUN because it verifies the unmodified suite after the 31 mutations have completed. This is expected.
- My small, large and mutant wall times were 116.41 s, 36.49 s and 400.97 s versus the author’s 128 s, 40 s and 447 s. Cold lint, build and test times were 6.21 s, 4.07 s and 37.82 s versus 6 s, 4 s and 38 s. Parser profiling took 13.46 s versus 14 s. These are elapsed-time observations from separate runs. The mutant peak tree was 1.10 GiB versus 1.14 GiB and scratch was 889.0 MiB versus 889 MiB. The directly observed large full-evaluator profiles now describe the audited code.
- The `np-eval` hash equals `4a9818781eef94e57d42ba95547b30bca30f714f1a56936fd26933906602230e` in the resolution. The `np-gen` hash is `50c9ea3fe8e74dd829587c9066f0c7d2627b7593d93fa7f3a2ed2379a11213c9` versus `484f603869b7de9c92dffad40e5766a9a4453f5f1c7fa5a28bed8dede1ac4da1`. `go version -m` confirms the current binary embeds the audited revision. The author built at a different revision. Both exact canonical-generator golden comparisons passed in the present run.
- Reviewed the known plan/tool discrepancy for named-test coverage. The owner accepted the supplemental gate report. The definition-only coverage result by itself cannot prove execution. The earlier plan wording discrepancy remains for the owner: §7.2 calls `serde_json` test-only, whereas §§2.1 and 3.1 permit runtime result serialization. The binary uses it there. I followed the launch brief’s D1 role amendment.

[Command exit log](/Users/bxl/workspace/np-m1d-reaudit/logs/status.tsv) · [Mutant output](/Users/bxl/workspace/np-m1d-reaudit/logs/mutants.stdout) · [Small cases](/Users/bxl/workspace/np-m1d-reaudit/logs/verify.stdout) · [Large cases](/Users/bxl/workspace/np-m1d-reaudit/logs/verify-limits.stdout)

## NOT RUN and limits

- **NOT RUN** under the historical Gate A owner disposition: independent direct Gate A large suite and independent Gate A large clean-mutant rerun. The fresh Gate D runs do not change those records.
- **NOT RUN** by instruction or scope: planted owner defect, V17-04 exercise, owner review and sign-off on learning notes and Gate D, and verification of the rustup channel manifest signature at installation. The existing Gate B evidence disclosed the latter.
- **NOT RUN** as separate experiments: a forced concurrent publish/unlink interleaving for D-09, a new full suite on the old commit, and individual hand rebuilds for every mutant. I hand-built the three listed above and exercised M25 separately for persistence. The runner executed all 31. The original clean-room workspace and Linear were outside this local audit.
- This re-audit reviewed the complete base-to-head changes. It used the first audit as prior evidence for unchanged production paths and labelled-row comparisons, with fresh suite results and additional probes. I did not repeat a line-by-line audit of the frozen oracle and reference implementations. The measured ceilings apply to this machine and polling can miss short peaks.
- Observed no actual headroom refusal in the ten acceptance commands or in the extra large probe. Monitor self-tests emit intentional rejection diagnostics. The detached acceptance checkout ended with zero tracked or untracked changes and only ignored `build/` outputs. No source-repository files or remote records were changed.


## Coverage appendix

Every approved ID is listed below. A case pass refers to the observed Gate D comparison, including the expected rejection for negative controls. Labelled subcases share the case comparison. Named tests cover the behavior asserted in the matrix, with the qualifications in the findings. The earlier audit records the independent assertion-by-assertion review for unchanged cases.

| ID | Kind / gate | Detector | Re-audit evidence |
|---|---|---|---|
| E01-01 | H / B | `e01-01-product-100k-win` | Case passed |
| E01-01/contrast | H / B | `e01-01-product-few-win` | Case passed |
| E01-02 | H / B | `e01-02-lost-gt-sent-100k-win` | Case passed |
| E01-02/contrast | H / B | `e01-02-lost-gt-sent-few-win` | Case passed |
| E01-03 | H / B | `e01-03-interval-underflow-100k-win` | Case passed |
| E01-03/contrast | H / B | `e01-03-interval-underflow-few-win` | Case passed |
| E01-04 | H / B | `e01-04-wrong-payload-hash-100k-win` | Case passed |
| E01-04/contrast | H / B | `e01-04-wrong-payload-hash-few-win` | Case passed |
| E01-05 | H / B | `e01-05-invalid-with-id-100k-win` | Case passed |
| E01-05/contrast | H / B | `e01-05-invalid-with-id-few-win` | Case passed |
| E01-06 | H / B | `e01-06-hash-63-100k-win` | Case passed |
| E01-07 | H / B | `e01-07-node-count-0-100k-win` | Case passed |
| E01-08 | H / B | `e01-08-unaligned-over-cap` | Case passed |
| E01-09 | H / B | `e01-09-reversed-range` | Case passed |
| E04-01 | O / A | `docs/reviews/m1-impl/M1_EVIDENCE.md#e04-01` | Independently derived both golden input and manifest pairs |
| E04-02 | O / A | `docs/reviews/m1-impl/M1_EVIDENCE.md#e04-02` | Independently derived counts, nulls and sorted order |
| E04-03 | G / B | `recipe:v01-02-gen-golden-v2` | Caught |
| E05-01/usage-missing-flag | N / B | `e05-01-usage-missing-flag` | Case passed |
| E05-01/usage-missing-value | N / B | `e05-01-usage-missing-value` | Case passed |
| E05-01/usage-none | N / B | `e05-01-usage-none` | Case passed |
| E05-02/usage-duplicate | N / B | `e05-02-usage-duplicate` | Case passed |
| E05-02/usage-equals-form | N / B | `e05-02-usage-equals-form` | Case passed |
| E05-02/usage-positional | N / B | `e05-02-usage-positional` | Case passed |
| E05-02/usage-unknown | N / B | `e05-02-usage-unknown` | Case passed |
| E05-03/both-base-flags | N / B | `e05-03-gen-usage-both-base` | Case passed |
| E05-03/neither-base-flags | N / B | `e05-03-gen-usage-neither-base` | Case passed |
| E05-03/noncanonical-int | N / B | `e05-03-gen-usage-noncanonical-int` | Case passed |
| E05-03/usage-duplicate | N / B | `e05-03-gen-usage-duplicate` | Case passed |
| E05-03/usage-equals-form | N / B | `e05-03-gen-usage-equals-form` | Case passed |
| E05-03/usage-missing-flag | N / B | `e05-03-gen-usage-missing-flag` | Case passed |
| E05-03/usage-missing-value | N / B | `e05-03-gen-usage-missing-value` | Case passed |
| E05-03/usage-none | N / B | `e05-03-gen-usage-none` | Case passed |
| E05-03/usage-positional | N / B | `e05-03-gen-usage-positional` | Case passed |
| E05-03/usage-unknown | N / B | `e05-03-gen-usage-unknown` | Case passed |
| E05-04 | H / C | `v06-xxy` | Case passed |
| V01-01 | G / B | `v01-01-gen-golden-v1` | Case passed |
| V01-02 | G / B | `v01-02-gen-golden-v2` | Case passed |
| V01-03 | G / B | `recipe:v01-03-gen-repeat` | Case passed |
| V01-04 | T / B | `TestBaseNowReplay` | Named test passed |
| V01-05 | T / B | `TestGeneratorVectors` | Named test passed |
| V01-06 | G / B | `recipe:v01-06-gen-namespace-only` | Case passed |
| V01-07 | G / B | `recipe:v01-07-gen-node-10000` | Case passed |
| V01-08/golden-v1 | H / C | `golden-v1` | Case passed |
| V01-08/golden-v2 | H / C | `golden-v2` | Case passed |
| V01-09 | X / A,C | `pair-replaced` | Case passed (rejected:FINGERPRINT) |
| V01-10 | X / A,C | `binding-altered` | Case passed (rejected:NAMESPACE_BINDING) |
| V01-11 | X / A | `expected-altered` | Case passed (rejected:FINGERPRINT) |
| V01-12 | X / A | `approval-altered` | Case passed (rejected:APPROVAL_ROOT) |
| V01-13/outside-window | N / B | `v01-13-gen-outside-window` | Case passed |
| V01-13/product-over | N / B | `v01-13-gen-product-over` | Case passed |
| V01-13/time-overflow | N / B | `v01-13-gen-time-overflow` | Case passed |
| V01-14/mutants | X / A | `entry:missing-root:mutants` | Frozen harness entry-point self-test passed |
| V01-14/verify | X / A | `entry:missing-root:verify` | Frozen harness entry-point self-test passed |
| V01-14/verify-approved | X / A | `entry:missing-root:verify-approved` | Frozen harness entry-point self-test passed |
| V01-14/verify-limits | X / A | `entry:missing-root:verify-limits` | Frozen harness entry-point self-test passed |
| V01-15/mutants | X / A | `entry:unlisted-file:mutants` | Frozen harness entry-point self-test passed |
| V01-15/verify | X / A | `entry:unlisted-file:verify` | Frozen harness entry-point self-test passed |
| V01-15/verify-approved | X / A | `entry:unlisted-file:verify-approved` | Frozen harness entry-point self-test passed |
| V01-15/verify-limits | X / A | `entry:unlisted-file:verify-limits` | Frozen harness entry-point self-test passed |
| V02-01 | H / C | `v02-01-vectors-ds001` | Case passed |
| V02-01/rust | R / B | `vectors_ds001` | Named test passed |
| V02-02 | H / C | `v02-02-reordered-json` | Case passed |
| V02-03 | H / C | `v02-03-ingested-at-differs` | Case passed |
| V02-04 | H / C | `v02-04-payload-changed` | Case passed |
| V02-05 | H / C | `v02-05-timestamp-changed` | Case passed |
| V02-06 | H / C | `v02-06-old-id-new-tuple` | Case passed |
| V03-01 | H / B/C | `v03-json#bom` | Case passed |
| V03-02 | H / B/C | `v03-json#utf16` | Case passed |
| V03-03 | H / B/C | `v03-json#bad-utf8` | Case passed |
| V03-04 | H / B/C | `v03-json#bad-escape` | Case passed |
| V03-05 | H / B/C | `v03-json#lone-surrogate` | Case passed |
| V03-06 | H / B/C | `v03-json#nan` | Case passed |
| V03-07 | H / B/C | `v03-json#infinity` | Case passed |
| V03-08 | H / B/C | `v03-json#syntax-error` | Case passed |
| V03-09 | H / B/C | `v03-json#leading-zero` | Case passed |
| V03-10 | H / B/C | `v03-json#root-array` | Case passed |
| V03-11 | H / B/C | `v03-json#root-scalar` | Case passed |
| V03-12 | H / B/C | `v03-json#blank` | Case passed |
| V03-13 | H / B/C | `v03-json#trailing-bytes` | Case passed |
| V03-14 | H / B/C | `v03-json#depth-33` | Case passed |
| V03-15 | H / B/C | `v03-keys#plain-duplicate` | Case passed |
| V03-16 | H / B/C | `v03-keys#escaped-duplicate` | Case passed |
| V03-17 | H / B/C | `v03-keys#nested-escaped-duplicate` | Case passed |
| V03-18 | H / B/C | `v03-version#missing` | Case passed |
| V03-19 | H / B/C | `v03-version#null` | Case passed |
| V03-20 | H / B/C | `v03-version#string-1` | Case passed |
| V03-21 | H / B/C | `v03-version#1.0` | Case passed |
| V03-22 | H / B/C | `v03-version#1e0` | Case passed |
| V03-23 | H / B/C | `v03-shape#missing-field` | Case passed |
| V03-24 | H / B/C | `v03-shape#unknown-field` | Case passed |
| V03-25 | H / B/C | `v03-shape#wrong-case` | Case passed |
| V03-26 | H / B/C | `v03-shape#wrong-type` | Case passed |
| V03-27 | H / B/C | `v03-shape#null-ingested-at` | Case passed |
| V03-28 | H / B/C | `v03-shape#null-required` | Case passed |
| V03-29 | H / B/C | `v03-shape#minus-zero` | Case passed |
| V03-30 | H / B/C | `v03-shape#negative` | Case passed |
| V03-31 | H / B/C | `v03-shape#fraction` | Case passed |
| V03-32 | H / B/C | `v03-shape#exponent` | Case passed |
| V03-33 | H / B/C | `v03-shape#depth-32` | Case passed |
| V03-34 | H / B/C | `v03-domain#digits-400` | Case passed |
| V03-35 | H / B/C | `v03-domain#digits-5000` | Case passed |
| V03-36 | H / B/C | `v03-domain#bad-identifier` | Case passed |
| V03-37 | H / B/C | `v03-domain#bad-stream` | Case passed |
| V03-38 | H / B/C | `v03-domain#bad-ingested-at` | Case passed |
| V03-39 | H / B/C | `v03-identity#wrong-id` | Case passed |
| V03-40 | H / B/C | `v03-identity#short-id` | Case passed |
| V03-41 | H / B/C | `v03-identity#uppercase-id` | Case passed |
| V03-42 | H / B/C | `v03-identity#foreign-valid` | Case passed |
| V03-43 | H / B/C | `v03-version#int-2` | Case passed |
| V03-50 | H / B/C | `v03-pairs#p50` | Case passed |
| V03-51 | H / B/C | `v03-pairs#p51` | Case passed |
| V03-52 | H / B/C | `v03-pairs#p52` | Case passed |
| V03-53 | H / B/C | `v03-pairs#p53` | Case passed |
| V03-54 | H / B/C | `v03-pairs#p54` | Case passed |
| V03-55 | H / B/C | `v03-pairs#p55` | Case passed |
| V03-56 | H / B/C | `v03-pairs#p56` | Case passed |
| V03-57 | H / B/C | `v03-pairs#p57` | Case passed |
| V03-58 | H / B/C | `v03-pairs#p58` | Case passed |
| V03-59 | H / B/C | `v03-pairs#p59` | Case passed |
| V03-60 | H / B/C | `v03-pairs#p60` | Case passed |
| V03-61 | H / B/C | `v03-pairs#p61` | Case passed |
| V03-62 | H / B/C | `v03-pairs#p62` | Case passed |
| V03-63 | H / B/C | `v03-pairs#p63` | Case passed |
| V03-64 | H / B/C | `v03-pairs#p64` | Case passed |
| V04-01/crlf | H / C | `v04-crlf` | Case passed |
| V04-01/lf | H / C | `v04-lf` | Case passed |
| V04-01/no-final-lf | H / C | `v04-no-final-lf` | Case passed |
| V04-01/rust-crlf | R / B | `framing_crlf` | Named test passed |
| V04-01/rust-lf | R / B | `framing_lf` | Named test passed |
| V04-01/rust-no-final-lf | R / B | `framing_no_final_lf` | Named test passed |
| V04-02 | H / C | `v04-empty-file` | Case passed |
| V04-03 | H / C | `v04-blank-line` | Case passed |
| V04-04/65536 | H / C | `v04-content-65536` | Case passed |
| V04-04/65536-crlf | H / C | `v04-65536-crlf` | Case passed |
| V04-04/rust-65536 | R / B | `framing_content_65536` | Named test passed |
| V04-04/rust-65536-crlf | R / B | `framing_65536_crlf` | Named test passed |
| V04-05 | H / C | `v04-content-65537` | Case passed |
| V04-05/rust | R / B | `framing_content_65537` | Named test passed |
| V04-06 | H / C | `v04-65536-cr-eof` | Case passed |
| V04-06/rust | R / B | `framing_65536_cr_eof` | Named test passed |
| V04-07 | H / C | `v04-mid-line-cr` | Case passed |
| V04-07/rust | R / B | `framing_mid_line_cr` | Named test passed |
| V04-08 | H / C | `v04-cr-cr-lf` | Case passed |
| V04-08/rust | R / B | `framing_cr_cr_lf` | Named test passed |
| V04-09 | H / C | `v04-oversize-then-valid` | Case passed |
| V04-10 | H / C | `v04-lf-to-crlf-old-manifest` | Case passed |
| V04-11 | R / B | `chunk_sizes` | Named test passed at all three read sizes |
| V05-01/above-2p53 | H / B/C | `v05-valid#above-2p53` | Case passed |
| V05-01/i64-max | H / B/C | `v05-valid#i64-max` | Case passed |
| V05-01/rust-above-2p53 | R / B | `num_above_2p53` | Named test passed |
| V05-01/rust-i64-max | R / B | `num_i64_max` | Named test passed |
| V05-02 | H / B/C | `v05-valid#leap-day` | Case passed |
| V05-02/rust | R / B | `ts_leap_day` | Named test passed |
| V05-03 | H / B/C | `v05-earliest` | Case passed |
| V05-03/rust | R / B | `ts_earliest` | Named test passed |
| V05-04 | H / B/C | `v05-latest` | Case passed |
| V05-04/rust | R / B | `ts_latest` | Named test passed |
| V05-05/i64-max-plus-1 | H / B/C | `v05-invalid#i64-max-plus-1` | Case passed |
| V05-05/interval-underflow | H / B/C | `v05-invalid#interval-underflow` | Case passed |
| V05-05/lost-gt-sent | H / B/C | `v05-invalid#lost-gt-sent` | Case passed |
| V05-05/rust-i64-max-plus-1 | R / B | `num_i64_max_plus_1` | Named test passed |
| V05-05/rust-interval-underflow | R / B | `ts_interval_underflow` | Named test passed |
| V05-05/rust-lost-gt-sent | R / B | `num_lost_gt_sent` | Named test passed |
| V05-06/after-2099 | H / B/C | `v05-invalid#after-2099` | Case passed |
| V05-06/bad-leap-day | H / B/C | `v05-invalid#bad-leap-day` | Case passed |
| V05-06/before-2000 | H / B/C | `v05-invalid#before-2000` | Case passed |
| V05-06/offset | H / B/C | `v05-invalid#offset` | Case passed |
| V05-06/rust-after-2099 | R / B | `ts_after_2099` | Named test passed |
| V05-06/rust-bad-leap-day | R / B | `ts_bad_leap_day` | Named test passed |
| V05-06/rust-before-2000 | R / B | `ts_before_2000` | Named test passed |
| V05-06/rust-offset | R / B | `ts_offset` | Named test passed |
| V05-06/rust-second-60 | R / B | `ts_second_60` | Named test passed |
| V05-06/second-60 | H / B/C | `v05-invalid#second-60` | Case passed |
| V05-07/exponent | H / B/C | `v05-invalid#exponent` | Case passed |
| V05-07/fraction | H / B/C | `v05-invalid#fraction` | Case passed |
| V05-07/negative | H / B/C | `v05-invalid#negative` | Case passed |
| V05-07/rust-exponent | R / B | `num_exponent_shape` | Named test passed |
| V05-07/rust-fraction | R / B | `num_fraction_shape` | Named test passed |
| V05-07/rust-negative | R / B | `num_negative_shape` | Named test passed |
| V06-01 | H / C | `v06-xx-equivalent` | Case passed |
| V06-02 | H / C | `v06-x-plus-malformed` | Case passed |
| V06-03 | H / C | `v06-x-plus-malformed-wrong-reason` | Case passed |
| V06-04 | H / C | `v06-xxy` | Case passed |
| V06-05 | H / C | `v06-yxx` | Case passed |
| V06-06 | H / C | `v06-xxy-across-windows` | Case passed |
| V06-07 | H / C | `v06-yxx-across-windows` | Case passed |
| V06-08 | R / C | `xxy_yxx_segments` | Named test passed |
| V06-09 | H / C | `v06-two-conflicts` | Case passed |
| V07-01 | H / C | `v07-reject-swapped-for-duplicate` | Case passed |
| V07-02 | H / C | `v07-logical-content-only` | Case passed |
| V07-03 | H / C | `v07-extra-equivalent` | Case passed |
| V07-04 | H / C | `v07-missing-equivalent` | Case passed |
| V07-05 | H / C | `v07-logical-missing` | Case passed |
| V07-06 | H / C | `v07-logical-unexpected` | Case passed |
| V07-07 | H / C | `v07-equal-count-substitution` | Case passed |
| V07-08 | H / C | `v07-sorted-diagnostics` | Case passed |
| V07-09 | H / C | `v07-raw-content-altered` | Case passed |
| V08-01 | H / C | `v08-all-invalid-planned` | Case passed |
| V08-02 | H / C | `v08-invalid-wrong-reason` | Case passed |
| V08-03 | H / C | `v08-conflict-planned` | Case passed |
| V08-04 | H / C | `v08-conflict-planned-not-actual` | Case passed |
| V08-05 | H / C | `v08-hash-mismatch-only` | Case passed |
| V08-06 | H / C | `v08-conflict-plus-missing` | Case passed |
| V08-07 | H / C | `v08-conflict-plus-hash` | Case passed |
| V08-08 | H / C | `recipe:v08-08-cap-after-conflict` | Case passed |
| V08-09 | R / C | `io_after_conflict` | Named test passed |
| V08-10 | R / C | `no_status_before_eof` | Named test passed |
| V09-01/before | H / C | `v09-start-1us-before` | Case passed |
| V09-01/on-boundary | H / C | `v09-start-on-boundary` | Case passed |
| V09-02 | H / C | `v09-worked-boundary` | Case passed |
| V09-03 | H / C | `v09-spans-boundary` | Case passed |
| V10-01 | H / C | `v10-worked-base` | Case passed |
| V10-02 | H / C | `v10-worked-loss` | Case passed |
| V10-03 | H / C | `v10-weighted-loss` | Case passed |
| V10-04 | H / C | `v10-zero-sent` | Case passed |
| V11-01/all-null | H / C | `v11-ranks-0-all-null` | Case passed |
| V11-01/zero-observations | H / C | `v11-ranks-0-empty` | Case passed |
| V11-02 | H / C | `v11-ranks-1` | Case passed |
| V11-03 | H / C | `v11-ranks-19` | Case passed |
| V11-04 | H / C | `v11-ranks-20` | Case passed |
| V11-05 | H / C | `v11-ranks-21` | Case passed |
| V11-06 | H / C | `v11-ranks-99` | Case passed |
| V11-07 | H / C | `v11-ranks-100` | Case passed |
| V11-08 | H / C | `v11-ranks-101` | Case passed |
| V11-09 | H / C | `v11-null-vs-zero` | Case passed |
| V11-10 | H / C | `v11-repeated-samples` | Case passed |
| V12-01 | H / C | `v12-two-max` | Case passed |
| V12-02 | H / C | `v12-three-max` | Case passed |
| V12-03 | H / C | `v12-adjacent-2p53` | Case passed |
| V13-01 | H / C | `v11-ranks-0-empty` | Case passed |
| V13-02 | H / C | `v08-all-invalid-planned` | Case passed |
| V13-03 | H / B | `v13-expected-out-of-range` | Case passed |
| V13-04 | H / C | `v13-actual-out-of-range` | Case passed |
| V13-05 | H / C | `v13-out-of-range-conflict` | Case passed |
| V13-06 | H / C | `v13-end-2099` | Case passed |
| V13-07 | H / C | `v13-start-2000` | Case passed |
| V13-08 | H / C | `v13-range-lower-endpoint` | Case passed |
| V13-09 | H / C | `v13-range-upper-endpoint` | Case passed |
| V14-01 | H / C | `v14-permuted` | Case passed |
| V14-02 | R / C | `segments` | Named test passed |
| V14-03/coarse | H / C | `v14-nested-coarse` | Case passed |
| V14-03/fine | H / C | `v14-nested-fine` | Case passed |
| V14-04 | H / C | `v14-nested-repeated` | Case passed |
| V14-05 | R / C | `prop_invariants` | Named test passed |
| V15/M01 | X / A | `mutant:M01` | Caught |
| V15/M02 | X / A | `mutant:M02` | Caught |
| V15/M03 | X / A | `mutant:M03` | Caught |
| V15/M04 | X / A | `mutant:M04` | Caught |
| V15/M05 | T / B | `mutant_M05` | Caught |
| V15/M06 | T / B | `mutant_M06` | Caught |
| V15/M07 | R / B | `mutant_M07` | Caught |
| V15/M08 | R / B | `mutant_M08` | Caught |
| V15/M09 | R / B | `mutant_M09` | Caught |
| V15/M10 | R / B | `mutant_M10` | Caught |
| V15/M11 | R / B | `mutant_M11` | Caught |
| V15/M12 | R / B | `mutant_M12` | Caught |
| V15/M13 | R / B | `mutant_M13` | Caught and independently rebuilt |
| V15/M14 | R / B | `mutant_M14` | Caught and independently rebuilt (R-05) |
| V15/M15 | R / B | `mutant_M15` | Caught |
| V15/M16 | R / B | `mutant_M16` | Caught |
| V15/M17 | R / B | `mutant_M17` | Caught and independently rebuilt |
| V15/M18 | R / C | `mutant_M18` | Caught |
| V15/M19 | R / C | `mutant_M19` | Caught |
| V15/M20 | R / C | `mutant_M20` | Caught |
| V15/M21 | R / C | `mutant_M21` | Caught |
| V15/M22 | R / C | `mutant_M22` | Caught |
| V15/M23 | R / C | `mutant_M23` | Caught |
| V15/M24 | R / C | `mutant_M24` | Caught |
| V15/M25 | R / C | `mutant_M25` | Caught |
| V15/M26 | R / C | `mutant_M26` | Caught |
| V15/M27 | R / C | `mutant_M27` | Caught |
| V15/M28 | R / C | `mutant_M28` | Caught |
| V15/M29 | R / C | `mutant_M29` | Caught |
| V15/M30 | R / C | `mutant_M30` | Caught |
| V15/M31 | R / C | `mutant_M31` | Caught |
| V16-01 | H / C | `v04-content-65537` | Case passed |
| V16-02/depth-32 | H / C | `v16-row-depth-32-33#depth-32` | Case passed |
| V16-02/depth-33 | H / C | `v16-row-depth-32-33#depth-33` | Case passed |
| V16-03 | H / D | `recipe:v16-03-100k-valid` | Case passed |
| V16-04 | H / B | `recipe:v16-04-100001-records` | Case passed |
| V16-05/extra-lf | H / B | `recipe:v16-05-extra-lf` | Case passed |
| V16-05/framing | R / B | `final_lf_is_not_a_record` | Named test passed |
| V16-05/result | H / D | `recipe:v16-05-final-lf-result` | Case passed |
| V16-06 | H / D | `recipe:v16-06-input-256mib` | Case passed |
| V16-07 | H / B | `recipe:v16-07-input-256mib-plus-1` | Case passed |
| V16-08 | H / D | `recipe:v16-08-manifest-128mib` | Case passed |
| V16-09 | H / B | `recipe:v16-09-manifest-128mib-plus-1` | Case passed |
| V16-10 | H / B | `recipe:v16-10-attempts-100001` | Case passed |
| V16-11 | H / B | `recipe:v16-11-logical-100001` | Case passed |
| V16-12 | H / B | `recipe:v16-12-escaped-attempts-100001` | Case passed |
| V16-13 | H / B | `recipe:v16-13-logical-num-attempts-100001` | Case passed |
| V16-14 | H / D | `recipe:v16-14-windows-100000` | Case passed |
| V16-15 | H / B | `v16-windows-100001` | Case passed |
| V16-16 | H / B | `v16-manifest-depth33-then-syntax` | Case passed |
| V16-17 | H / B | `v16-manifest-syntax-then-depth33` | Case passed |
| V16-18 | H / B | `v16-manifest-surrogate-then-depth33` | Case passed |
| V16-19 | H / B | `v16-manifest-depth32-unknown` | Case passed |
| V16-20 | H / B | `v16-manifest-malformed-in-cap` | Case passed |
| V16-21/input-missing | H / B | `recipe:v16-21-missing-input` | Case passed |
| V16-21/manifest-missing | H / B | `recipe:v16-21-missing-manifest` | Case passed |
| V16-22 | R / B | `manifest_read_fails_partway` | Named test passed |
| V16-23 | R / B | `input_read_fails_partway` | Named test passed |
| V16-24 | R / B | `no_read_after_cap` | Named test passed |
| V16-25 | R / C | `accumulator_overflow` | Named test passed |
| V16-26 | N / C | `v16-26-stdout-closed-pipe` | Case passed |
| V16-27 | N / D | `recipe:v16-27-stdout-closes-midway` | Case passed |
| V17-01 | O / B,C,D | `Owner or run record` | Ran pins, lint, test and build |
| V17-02 | O / B,D | `Owner or run record` | Ran in network-denied detached clone |
| V17-03 | O / D | `Owner or run record` | Topics present. Owner review open |
| V17-04 | O / D | `Owner or run record` | NOT RUN. Owner exercise |
| V18-01/duplicate | H / B | `v18-01-duplicate` | Case passed |
| V18-01/escaped-duplicate | H / B | `v18-01-escaped-duplicate` | Case passed |
| V18-01/missing | H / B | `v18-01-missing` | Case passed |
| V18-01/unknown | H / B | `v18-01-unknown` | Case passed |
| V18-02/attempt-missing | H / B | `v18-02-att-missing` | Case passed |
| V18-02/attempt-unknown | H / B | `v18-02-att-unknown` | Case passed |
| V18-02/business_content-ingested_at | H / B | `v18-02-bc-ingested-at` | Case passed |
| V18-02/business_content-missing | H / B | `v18-02-bc-missing` | Case passed |
| V18-02/business_content-unknown | H / B | `v18-02-bc-unknown` | Case passed |
| V18-02/generator_config-missing | H / B | `v18-02-gc-missing` | Case passed |
| V18-02/generator_config-unknown | H / B | `v18-02-gc-unknown` | Case passed |
| V18-02/logical-missing | H / B | `v18-02-log-missing` | Case passed |
| V18-02/logical-unknown | H / B | `v18-02-log-unknown` | Case passed |
| V18-03/unknown-profile | H / B | `v18-03-unknown-profile` | Case passed |
| V18-03/version-1.0 | H / B | `v18-03-version-1-0` | Case passed |
| V18-03/version-2 | H / B | `v18-03-version-2` | Case passed |
| V18-03/version-string-1 | H / B | `v18-03-version-string-1` | Case passed |
| V18-04/curated-nonnull-base_time | H / B | `v18-04-curated-nonnull-base_time` | Case passed |
| V18-04/curated-nonnull-generator_config | H / B | `v18-04-curated-nonnull-generator_config` | Case passed |
| V18-04/curated-nonnull-generator_version | H / B | `v18-04-curated-nonnull-generator_version` | Case passed |
| V18-04/curated-nonnull-seed | H / B | `v18-04-curated-nonnull-seed` | Case passed |
| V18-04/normal-null-base_time | H / B | `v18-04-normal-null-base_time` | Case passed |
| V18-04/normal-null-generator_config | H / B | `v18-04-normal-null-generator_config` | Case passed |
| V18-04/normal-null-generator_version | H / B | `v18-04-normal-null-generator_version` | Case passed |
| V18-04/normal-null-seed | H / B | `v18-04-normal-null-seed` | Case passed |
| V18-04/null-elsewhere | H / B | `v18-04-null-elsewhere` | Case passed |
| V18-05/empty | H / B | `v18-05-empty` | Case passed |
| V18-05/leading-zero | H / B | `v18-05-leading-zero` | Case passed |
| V18-05/negative | H / B | `v18-05-negative` | Case passed |
| V18-05/number | H / B | `v18-05-number` | Case passed |
| V18-05/over-bound | H / B | `v18-05-over-bound` | Case passed |
| V18-05/plus | H / B | `v18-05-plus` | Case passed |
| V18-06/bad-identifier | H / B | `v18-06-bad-identifier` | Case passed |
| V18-06/bad-timestamp | H / B | `v18-06-bad-timestamp` | Case passed |
| V18-06/hash-63 | H / B | `v18-06-hash-63` | Case passed |
| V18-06/uppercase-hash | H / B | `v18-06-uppercase-hash` | Case passed |
| V18-06/wrong-mode | H / B | `v18-06-wrong-mode` | Case passed |
| V18-07/end-unaligned | H / B | `v18-07-end-unaligned` | Case passed |
| V18-07/outside-range | H / B | `v18-07-outside-range` | Case passed |
| V18-07/reversed | H / B | `v18-07-reversed` | Case passed |
| V18-07/start-eq-end | H / B | `v18-07-start-eq-end` | Case passed |
| V18-07/start-unaligned | H / B | `v18-07-start-unaligned` | Case passed |
| V18-08/item-id-mismatch | H / B | `v18-08-item-id-mismatch` | Case passed |
| V18-08/other-dataset | H / B | `v18-08-other-dataset` | Case passed |
| V18-08/wrong-event-id | H / B | `v18-08-wrong-event-id` | Case passed |
| V18-08/wrong-payload-hash | H / B | `v18-08-wrong-payload-hash` | Case passed |
| V18-09/duplicate-id | H / B | `v18-09-duplicate-id` | Case passed |
| V18-09/lost-gt-sent | H / B | `v18-09-lost-gt-sent` | Case passed |
| V18-09/start-at-end | H / B | `v18-09-start-at-end` | Case passed |
| V18-09/start-before-range | H / B | `v18-09-start-before-range` | Case passed |
| V18-10/duplicate | H / B | `v18-10-duplicate` | Case passed |
| V18-10/gap | H / B | `v18-10-gap` | Case passed |
| V18-10/not-starting-at-0 | H / B | `v18-10-not-starting-at-0` | Case passed |
| V18-11/conflict-with-logical | H / B | `v18-11-conflict-with-logical` | Case passed |
| V18-11/conflict-with-valid | H / B | `v18-11-conflict-with-valid` | Case passed |
| V18-11/duplicate-before-valid | H / B | `v18-11-duplicate-before-valid` | Case passed |
| V18-11/invalid-with-id | H / B | `v18-11-invalid-with-id` | Case passed |
| V18-11/invalid-without-reason | H / B | `v18-11-invalid-without-reason` | Case passed |
| V18-11/logical-without-valid | H / B | `v18-11-logical-without-valid` | Case passed |
| V18-11/lone-conflict | H / B | `v18-11-lone-conflict` | Case passed |
| V18-11/two-valid | H / B | `v18-11-two-valid` | Case passed |
| V18-11/valid-with-reason | H / B | `v18-11-valid-with-reason` | Case passed |
| V18-11/valid-without-logical | H / B | `v18-11-valid-without-logical` | Case passed |
| V18-12/planned-duplicate | H / B | `v18-12-planned-duplicate` | Case passed |
| V18-12/product-over-100000 | H / B | `v18-12-product-over-100000` | Case passed |
| V18-12/wrong-counts | H / B | `v18-12-wrong-counts` | Case passed |
| V18-12/wrong-domain | H / B | `v18-12-wrong-domain` | Case passed |
| V18-12/wrong-interval | H / B | `v18-12-wrong-interval` | Case passed |
| V18-12/wrong-node-id | H / B | `v18-12-wrong-node-id` | Case passed |
| V18-12/wrong-region | H / B | `v18-12-wrong-region` | Case passed |
| V18-12/wrong-sequence | H / B | `v18-12-wrong-sequence` | Case passed |
| V18-12/wrong-time | H / B | `v18-12-wrong-time` | Case passed |
| V18-13/array-root | H / B | `v18-13-array-root` | Case passed |
| V18-13/bom | H / B | `v18-13-bom` | Case passed |
| V18-13/invalid-utf8 | H / B | `v18-13-invalid-utf8` | Case passed |
| V18-13/lone-surrogate | H / B | `v18-13-lone-surrogate` | Case passed |
| V18-13/nan | H / B | `v18-13-nan` | Case passed |
| V18-13/trailing-bytes | H / B | `v18-13-trailing-bytes` | Case passed |
| V18-14 | H / C | `v18-14-accepted-reordered-curated` | Case passed |
| V18-14/attempts-out-of-order | H / C | `v18-14-attempts-out-of-order` | Case passed |
| V18-14/property-order-whitespace | H / C | `v18-14-manifest-property-order` | Case passed |
| V18-15 | H / C | `v07-logical-content-only` | Case passed |
| V18-16 | R / B | `manifest_rejection_never_opens_input` | Named test passed including exact rejected recipe manifests |
| V18-17/null | H / B | `v18-17-logical-null` | Case passed |
| V18-17/number | H / B | `v18-17-logical-number` | Case passed |
| V18-17/object | H / B | `v18-17-logical-object` | Case passed |
| V18-18/null | H / B | `v18-18-attempts-null` | Case passed |
| V18-18/number | H / B | `v18-18-attempts-number` | Case passed |
| V18-18/object | H / B | `v18-18-attempts-object` | Case passed |
| V18-19 | H / B | `v18-19-orphan-duplicate` | Case passed |
| V18-GA02/array | H / B | `v18-ga02-disposition-array` | Case passed |
| V18-GA02/object | H / B | `v18-ga02-disposition-object` | Case passed |
