# NetworkPulse M1-D fix check

**Verdict — CHANGES REQUIRED.** This review covers the last changes after the independent re-audit. The owner decides Gate D.

## Scope and identity

I checked detached `dd62878eb8204c253b4a214d014167765ac7abcc` against re-audited `176f7672292d62002270e53ab29feb6f982b4300`. Both supplied document fingerprints matched. I recorded [my first view](/Users/bxl/workspace/np-m1d-fixcheck/first-view.md) before opening the author's resolution. I treated its run at `c381bf11882498816784dcf359ee8f1982452f8d` as a comparison. The only changes after that commit were the resolution and D evidence Markdown files. Neither `engine/src` nor `simulator` changed from the re-audited base.

The supplied root matched the current fingerprint table and its version at freeze `36a96a3`. All 885 listed paths matched, and no listed path or the fingerprint table changed in the per-commit history after the freeze. I matched the 11 M0 baseline fingerprints against the checkout and `6f8dace`. Plan 0.2.1 and the unchanged Cargo lockfile matched the re-audit. The harness changes under review are outside the approved root. [Identity log](/Users/bxl/workspace/np-m1d-fixcheck/logs/identity.txt)

Both `git clone --no-local` checkouts started detached and clean, including ignored files. Acceptance ran sequentially in `clone` under the launched root. Historical comparisons, stubs and manual mutations used `probes`. macOS `sandbox-exec` denied IPv4 and IPv6 loopback connect with `EPERM`. [Network check](/Users/bxl/workspace/np-m1d-fixcheck/logs/network.txt)

## Dispositions

| ID | State | Evidence |
|---|---|---|
| R-01 | Partly closed | The base counted an empty nonzero child report as zero failures. HEAD rejects it and accepts a complete control. HEAD still credits a complete ID list with the wrong gate or inconsistent totals and accepts a truncated clean-rerun report. See F-01. |
| R-02 | Partly closed | A captured exit 2 with a resource rejection produced the same observation as a genuine wrong exit in the base. HEAD rejects the resource result and still accepts the genuine exit mismatch as detector evidence. A Rust failure at an unrelated assertion can still earn credit. See F-02. |
| R-03 | Closed | The pinned Python 3.14.11 exits 5 with real empty discovery, so the author's qualification is correct. The base also accepted an injected exit-0 empty summary. HEAD rejects that summary and a reported skip while accepting singular positive counts. The gate drops externally supplied property count and seed settings. The real Rust suite passed with zero trials on the base, and HEAD rejected that setting with exit 101. The `prop_invariants` test passed with independent seed `8493032917` and the checked-in count of 1,000 trials. |
| R-04 | Partly closed | The base profile succeeded with no memory line and with the wrong outcome. HEAD rejects both and its host check accepts the exact thresholds and rejects both one-byte shortages. Section 7.4 specifies the workloads without prescribing the checks' exact implementation. An over-limit or malformed RSS line still earns success. See F-03. |
| R-05 | Partly closed | The base M14 emitted a hash for a raw-only cap failure. HEAD keeps that hash null and still produces the exact mapped V16-04 wrong value. HEAD still emits a partial hash when both caps are encountered. See F-04. |
| D-02 | Closed | The base credited `mutant_M24` supplied under M99 in an incomplete report. HEAD removed the external mutant-credit route and returns CLI exit 2 for `--mutants`. The gate also withheld a skipped or duplicated required Rust name. Mutants are counted in their own runner. |
| D-03 | Partly closed | Inventory completion binds the mutant IDs to frozen coverage. The updated clean rerun rejects a missing failure count or a false/missing verdict. A wrong-gate report missing its runnable inventory still passes that phase. See F-01. |

D-09 is recorded accurately in the resolution §4 as the rollback replacement race accepted by the owner on 2026-12-31. I checked the wording and did not re-test the race. [Resolution](/Users/bxl/workspace/np-m1d-fixcheck/clone/docs/reviews/m1-impl/M1_D_AUDIT_RESOLUTION.md:90)

## Findings

### F-01 — P1 — Gate D can credit case evidence from another gate or an incomplete rerun

**Clause.** Plan §§9.1, 9.4 and 10.1 require the due cases and named tests in the same gate's clean rerun.

**Smallest probe.** Supply the 12 correct large case IDs with passing booleans and exit 0, but label the report Gate A. Separately, return `{"gate":"A","ok":true,"cases":{"due_failed":[]},"not_run":["mutants","large cases"]}` from the D clean-rerun child with exit 0.

**Expected.** Reject both reports. A production gate cannot take credit for a different gate's results or a report with missing case and named-test evidence.

**Observed.** The D case reader credited 12/12 without errors even with the wrong gate, wrong tier and contradictory totals. It also credited a string `"false"` as a pass. The clean-rerun reader returned true for the second probe, even though its report expressly omits the large cases and provides no passed-case or named-test counts. The real commands emit structured results. These probes substitute the returned child evidence and do not claim the clean D run used a substituted report. [Case reader](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/harness/gate_report.py:96) · [Rerun reader](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/harness/mutants.py:345) · [Rerun verdict](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/harness/mutants.py:396) · [Probe log](/Users/bxl/workspace/np-m1d-fixcheck/logs/light-probes.txt)

### F-02 — P1 — An unrelated Rust assertion can count as a caught mutant

**Clause.** Plan §9.4 and Verification Plan §2 V15 require the recorded wrong observation and failure of the relevant assertion.

**Smallest probe.** Print `observed opens=1`, fail an unrelated integer assertion `1 == 2`, and leave the intended assertion `opens == 0` unreachable.

**Expected.** Reject the mutant evidence. The intended assertion did not fail.

**Observed.** A compiled standalone Rust test failed at the unrelated assertion with exit 101. With its actual stdout and stderr, the HEAD adapter returned the candidate catch `(False, "opens=1")`, which matches a map entry expecting that value. The detector uses a single panic phrase and a matching left-hand operand. The check does not bind the failure to its assertion or its expected operand. A second compiled test failed its intended assertion with `state=invalid` on the left. HEAD refused that genuine catch because it treated the text after the last equals sign as the observation. The shipped detectors passed in the full run. [Assertion check](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/harness/production_mutants.py:120) · [Detector](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/harness/production_mutants.py:201)

### F-03 — P1 — Profile accepts evidence that exceeds the RSS budget

**Clause.** Plan §§7.4 and 10.2 require measured peaks and visible failure for a 4 GiB budget breach.

**Smallest probe.** Return the expected scenario output and a well-formed maximum resident set size of `4294967297` bytes, one byte above the 4 GiB limit, from a successful guarded command.

**Expected.** Refuse the evidence. A single measured process peak above the aggregate ceiling establishes a breach.

**Observed.** With that injected measurement, the real profile recipe ran five scenarios and returned 0. It also returned 0 for `123 maximum resident bogus`, which is not an RSS measurement. The guard checks sampled live memory. If polling misses a spike, the profile target should still act on a measured single-process peak. I used a stub to exercise the evidence handling without exceeding the budget. The real clean profile's observed peaks are reported below. [Profile recipe](/Users/bxl/workspace/np-m1d-fixcheck/clone/Makefile:137) · [Probe log](/Users/bxl/workspace/np-m1d-fixcheck/logs/profile-probes.txt)

### F-04 — P2 — M14 can emit a partial digest if draining after the attempt cap hits the raw cap

**Clause.** Plan §9.4 isolates M14 to the attempt-cap behavior and describes a full hash. Errata E01 step 5 requires a null input hash on raw-cap failure.

**Smallest probe.** With an accepted manifest, start the 100,001st physical record after 100,000 newline-terminated records and make the input exactly 256 MiB plus one byte.

**Expected.** The unmodified evaluator stops at the attempt cap. M14's extra drain reaches the raw cap without EOF, so it must retain a null input hash on that framing failure.

**Observed.** The unmodified evaluator returned RESOURCE_LIMIT, exit 4, with a null input hash. M14 returned the same reason and exit with hash `ee2b440b4abce475836aac5abf9e5c65409787cb1d37d1d77ba9b62405146cc3`, independently verified as the first 256 MiB only. The completed record count remains 100,000 throughout the extra drain, so the count-based hash accessor treats that raw-cap failure as though draining had reached EOF. [M14 patch](/Users/bxl/workspace/np-m1d-fixcheck/clone/tests/mutants/rust/M14.patch:6)

## Clean-clone evidence

The outer monitor measured each Make invocation, including descendants. The wall time and maximum single-process RSS come from `/usr/bin/time -l`. Tree RSS and logical scratch are sampled. The scratch scope includes the acceptance build directory and captured logs. Per-case and per-mutant summaries are also retained.

| Command | Exit | Wall (s) | Max process RSS (MiB) | Peak tree RSS (MiB) | Peak scratch (MiB) | Result |
|---|---:|---:|---:|---:|---:|---|
| `make versions` | 0 | 0.17 | 30.3 | 65.0 | 0.0 | pins matched |
| `make verify-approved` | 0 | 0.38 | 35.0 | 104.1 | 0.2 | 885 approved paths and full preflight |
| `make lint` | 0 | 7.09 | 281.1 | 977.1 | 100.2 | format, vet and Clippy |
| `make build` | 0 | 4.27 | 262.0 | 942.0 | 152.4 | two arm64 programs |
| `make test` | 0 | 43.34 | 492.2 | 1367.5 | 419.0 | 15 reference, 84 harness, 4 Go packages, 58 Rust |
| `make coverage-check GATE=D` | 0 | 0.13 | 48.5 | 84.9 | 419.0 | 402 definitions |
| `make verify GATE=D` | 0 | 142.23 | 42.9 | 110.8 | 430.3 | 235/235 small, all IDs distinct |
| `make verify-limits GATE=D` | 0 | 40.46 | 437.5 | 508.5 | 676.0 | 12/12 large, all IDs distinct |
| `make mutants GATE=D` | 0 | 441.48 | 478.8 | 1113.2 | 890.2 | 31/31 caught, complete inventory, clean rerun 247/247 cases and 40/40 named tests |
| `make profile` | 0 | 14.00 | 366.2 | 692.8 | 706.8 | five parser scenarios and five RSS measurements, highest 336.8 MiB |

[Command logs](/Users/bxl/workspace/np-m1d-fixcheck/logs) · [Run summary](/Users/bxl/workspace/np-m1d-fixcheck/logs/accept-summary.txt)

All ten exit codes and suite counts matched resolution §3. All 27 production mutants matched their declared correct and wrong observations, including secondary detectors. Logged elapsed times differ, and the outer monitor reported a maximum tree of 1.34 GiB and scratch of 890.2 MiB. The author reported 1.11 GiB and 889 MiB. The mutant runner's own reported peaks here were 1.04 GiB and 889.0 MiB. The outer accounting additionally includes the Make process, audit supervisor and captured logs. All measured peaks stayed within the approved ceilings. Both builds were arm64. `np-eval` matched `4a9818781eef94e57d42ba95547b30bca30f714f1a56936fd26933906602230e`. `np-gen` was `2e2fb9ddde928f077e7f417fa517dddb86c4220c7cf7b3c41d7252b7d80d3fba`, versus the author's `de142894183f7610d62a316877944d26a190df3042f723e90a9f928e3ba63b68`. The local Go binary embeds both the audit clone path and its documentation-only HEAD revision. The generator's frozen byte comparisons passed.

The five profile measurements had a largest reader peak of 336.8 MiB, close to the author's rounded 337 MiB. Plan §10.1 calls for full large cases at D. The profile target itself runs the §7.4 parser scenarios. The independent `verify-limits GATE=D` and clean mutant rerun supplied the full large-case evidence. The acceptance clone ended with no tracked or untracked changes and only documented ignored build output.

## Independent probes and limits

I built three mutants with the pinned offline Cargo release build after applying each patch directly with Git. I ran the binaries against the frozen inputs or CLI and reversed each patch. M14 changed the V16-04 hash from null to `5c24c22ad1ebc9462a1e5952e5d6d6caf61138afab6f8cfe652a3b2fbebd257f`. An independent CRLF input also got its full hash after the attempt cap. An empty input yielded identical results. M17 changed the missing-argument exit from 4 to 2 with empty stdout and a diagnostic on both runs. M29 changed p95 from 19 to 20 and kept p99 at 20, both at exit 0. I ran `cargo test --locked --offline --manifest-path engine/Cargo.toml --test properties` with my seed, and separately set the case count to zero on base and HEAD. The historical commands were targeted reproductions. [Manual probe summary](/Users/bxl/workspace/np-m1d-fixcheck/logs/manual-summary.txt)

- I used injected reports to check how the real readers respond to wrong or incomplete evidence. Those runs were separate from all real acceptance runs. Only the disposable clone received applied patches, and I reversed them after building.
- **NOT RUN / OWNER RISK ACCEPTED** — the independent direct Gate A large suite and the independent Gate A large clean-mutant rerun. The D cases do not change their disposition.
- **NOT RUN** — the planted owner defect, V17-04 exercise and owner sign-off on the learning notes or Gate D. The previously disclosed rustup channel-manifest signature check also remains unperformed.
- Outside this follow-up's scope were the broader product re-review, closed findings, ownership of the learning records, and any fresh independent derivation of the frozen fixtures or namespace bindings. A full suite on the old commit, hand rebuilds of the remaining mutants and a forced D-09 interleaving were outside this check. The approval-root acceptance run establishes the approved fixtures and context separately from certification relative to a supplied snapshot.
