# NetworkPulse Gate A R4 targeted closure audit

**Verdict — CHANGES REQUIRED**

GA04-R4a, GA04-R4b and GA04-R4c are closed on their independently verified implementation behavior. The final runtime disposition is in §4. This was a targeted audit. The previously closed findings were preserved, and Gate A remains the owner's decision.

## 1. Candidate, scope and integrity

| Item | Independently verified identifier or SHA-256 |
|---|---|
| Main HEAD and approved baseline | `221f371b92b3dbffca180663e3f1fc213e665faf` |
| Previous R3 freeze | `8545189b806d247f3e01c61a932549ec499969a0` |
| Regression-first R4 | `275be73897728db88dc2f4223e44b42916a4034b` |
| R4 implementation fix | `902fa06660c8c2d871b719a5b46036cf24cd1e83` |
| R4 pinned tree | `211f7810936d3baf4875b8262034004447bde319` |
| R4 freeze, isolated HEAD and audit checkout | `d065cf19a1b2daac4f67c403dc2c9e9dc90ef3ed` |
| R4 provisional approval root | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` |
| R4 resolution report | `ffa52fb5abe813805ab6d452871dca51b0bc4f6461e405cfaf8400c9a2549a04` |
| Resource Supervision Inventory | `68849db213a79bf0a020a261e3463475f62b20c5a08f46c4741d5de82ef52d24` |
| Approved plan v0.2.1 | `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01` |
| Approved clean-room brief Revision 1 | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |

The parent chain is R3 freeze → regression tests → fix → pin → evidence commit → final evidence citation update. The RED commit changes only the harness tests. The R3 and R4 tables cover exactly the independently derived 885 tracked specification and approved test files. The excluded paths are the table itself, the expressly excluded mutation runner and two production placeholders. I recomputed each R4 entry from checkout bytes and verified the table is byte-identical at pin and freeze. The range changes nine paths, with no fixture, expected result, reference, specification, coverage or production-source changes.

All eight approved clean-room inputs and all 11 main protected fingerprints matched. The seven copied baseline inputs match the refreshed clean-room entry commit, the R4 candidate and the brief's allowlist. The eighth is the brief. Both golden triples and all prior expected results are byte-identical to the R3 freeze. The baseline comparisons used commit blobs and the working copies. Both original repositories remained read-only.

| Protected main path | SHA-256 |
|---|---|
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| `docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md` | `f386674ed260b75bad9bbc4d336cb44079c781415482d2308b934367ed19c39a` |

## 2. Regression-first and preservation evidence

Using separate detached checkouts, I ran `python3.14 -I -B -m unittest discover -s tests/harness -k _r4 -v`. RED ran 13 tests in 7.775 s, exit 1, with nine assertion failures, two errors and two passing controls. The errors were the intentionally injected serialization ValueError escaping unclassified, and KeyError when a successful golden lacked the required namespace phase record. Neither was an unrelated setup failure. The passing controls preserved the altered-binding rejection and genuinely empty or exited process-list outcomes. GREEN ran 13 tests in 2.591 s, exit 0.

The R2-T01/T02 and R3a-T02/T03 changes increase the **synthetic** scratch thresholds from 1,024 to 16,384 B and the injected writes from 4,096 to 32,768 B. This permits baseline IPC before launch and still triggers a breach after the worker starts. The assertions for rejection stage, failure to pass the semantic case, cleanup and prompt termination were retained where applicable. No Gate A threshold changed. Exact `make test-oracle` ran all 79 tests successfully, including these adaptations.

## 3. Closure decisions and inventory

| Disposition | Decision | Independent result |
|---|---|---|
| GA04-R4a | **CLOSED** | Real golden-v1 IPC counted 112,982 B against a 32,768 B probe limit. RESOURCE_BUDGET was returned before launch with no residual IPC. A normal run counted 113,788 B and removed the IPC directory. An injected IPC write error returned SETUP and removed partial scratch. |
| GA04-R4b | **CLOSED** | A caller-side trap for namespace parsing did not run. Golden v1 accepted with a supervised namespace phase. A namespace worker writing past its reduced budget was stopped in 0.281 s, before its three-second completion marker, with RESOURCE_BUDGET and empty scratch. Altered binding still rejects at NAMESPACE_BINDING. |
| GA04-R4c | **CLOSED** | With an actual owned process tree, injecting `(0, ENOMEM)` into either listing API raised MeasurementError. A leaf and a reaped process preserved their expected behavior. Caller and unrelated-process safety held in the targeted suite. |

**IPC accounting.** `tests/harness/run.py:1057`–`:1077` puts request, result, stderr and timer files inside tracked scratch and cleans preparation errors. The pre-launch check sees the actual serialized request. The worker sees the same monitored scratch roots (`:1116`) and removes IPC in `finally`. This directly resolves the R3 reduced-limit reproduction. The bounded trusted JSON request is prepared before launch. The pre-launch measurement accounts for those bytes, and the sampled contract permits brief changes between observations.

**Namespace supervision.** The worker at `run.py:1091` parses the supplied manifest and checks the existing typed binding. The ordinary recipe and committed fixture routes at `:1728` and `:1793` both invoke that worker and record a distinct namespace phase. The tamper-control path still validates namespace inside its supervised fingerprint branch. The independent namespace fault probe used a disposable worker copy for injection. The pinned checkout was unchanged. Compliant and rejected controls retained their different meanings, including evaluator-alone acceptance of the tampered binding pair.

**Process discovery.** `run.py:225`–`:249` clears errno and treats a zero result with nonzero errno as an error, apart from confirmed ESRCH. Injecting the zero/ENOMEM response against the live parent and group produced distinct failure messages for both APIs. The monitor routes discovery failures to SETUP and cleans the run. The audited termination path retains the owned-session boundary and birth-time verification for individual signals. The unrelated process survived, and normal empty lists and reaped PID checks stayed valid.

**Inventory assessment.** I reconciled the worker calls, temp paths, Make hash guards, preflight entry points, mutation setup and clean reruns with the inventory. All fingerprint, namespace and preflight operations identified in R3 now use monitored workers. The relevant temporaries have explicit tracked directories, including nested mutation paths. The old in-process helper has no acceptance-path caller and is retained for its direct legacy unit test. Lightweight orchestration remains in the caller. The independent measurements below corroborate the relevant phase coverage.

I found no remaining implementation blocker in the approved R4 scope. Sampled peaks can miss brief spikes and include shared pages more than once. The fixed discovery buffer, bounded caller orchestration and single-account procedural trust remain reasonable for this project. A larger isolation or monitoring framework is outside the approved closure requirement.

## 4. Exact commands and resource evidence

Execution used independent scratch checkouts under `/Users/bxl/workspace/np-m1a-audit/r4.ppDGAxHa`, the externally supplied R4 root and a network-denied profile that allows the pinned macOS timer to report RSS. Large verification and mutant commands were invoked sequentially. The 4 GiB RSS, 2 GiB scratch, 8 GiB available-memory and 5 GiB free-disk thresholds were preserved.

| Exact command | Observed invocations | Outcome |
|---|---|---|
| `make versions` | exit=0 elapsed=0.091 | Python 3.14.11 and Go 1.27.5 darwin/arm64 |
| `make test-oracle` | exit=0 elapsed=24.552 | 15 reference plus 64 harness tests passed |
| `make verify-approved` | exit=0 elapsed=0.642 | 885 paths and supervised preflight |
| `make coverage-check GATE=A` | exit=0 elapsed=0.202 | 402 IDs, 72 deferred, E04-03 definition-only |
| `make verify GATE=A` | exit=0 elapsed=82.102 | 235/235 small cases |
| `make verify-limits GATE=A` | exit=2 elapsed=0.921 · exit=2 elapsed=1.004 | rejected:RESOURCE_BUDGET available memory 5043617792 < 8589934592 |
| `make mutants GATE=A` | exit=2 elapsed=91.530 | 4/4 detectors caught, clean small 235/235 |

Initial direct large refusal was `rejected:RESOURCE_BUDGET available memory 4867260416 < 8589934592`.
The clean small rerun exited 0 with 235/235. The clean large rerun exited 1 at `rejected:RESOURCE_BUDGET available memory 5310758912 < 8589934592`.

| Run | Timer RSS peak (B) | Sampled tree RSS peak (B) | Logical scratch peak (B) |
|---|---:|---:|---:|
| Direct small | 55,017,472 | 87,965,696 | 11,858,483 |
| Mutant clean verify | 54,870,016 | 119,930,880 | 11,857,706 |

The small suite recorded 861 monitored case phases, including 200 namespace phases. Both goldens accepted. Golden v1 recorded 113,788 B in the fingerprint phase and 2,740 B in its namespace phase. The four tamper controls passed at their exact FINGERPRINT, NAMESPACE_BINDING, FINGERPRINT and APPROVAL_ROOT stages, with successful evaluator-alone checks where required. The closed-pipe control passed.

| Mutant | Exact unmodified detector | Exact patched detector | Detector subprocess exits |
|---|---|---|---|
| M01 | `rejected:FINGERPRINT` | `accepted` | 1 → 0 |
| M02 | `rejected:NAMESPACE_BINDING` | `accepted` | 1 → 0 |
| M03 | `rejected:APPROVAL_ROOT` | `accepted` | 1 → 0 |
| M04 | `rejected:RESULT_MISMATCH` | `accepted` | 0 → 0 |

All 4 detectors were caught for the named transitions. Golden v1 accepted before and after each patch. Normal case scratch was empty after the completed runs. Small-suite stdout SHA-256 was `26ac6737ae643a9e702f990c82244276b9eea94b70ed9c8444ed422893abbe2d`, large target stdout SHA-256 was `244afd661c7c55e1e569b7a45ebf02d63ed2d70898f386e279f67a3eaaf1f916`, and mutant target stdout SHA-256 was `15173624da7fbd1e6baee8c9f7ebc00731334370751f05fb6924013a1be75609`.

The host refusal was reported to the owner with a request for memory headroom. The retry preserved the approved threshold. Neither large workload started, so the recipe namespace route was verified by code inspection and the shared worker probes. Its large end-to-end execution remains unverified.

## 5. Integration readiness

Hold integration until the outstanding large verification and clean mutation evidence can be reproduced under the existing host preflight. This verdict reflects incomplete mandatory runtime evidence. The three R4 fixes passed the focused audit, so the remaining action is to free host memory and rerun the blocked targets. The author reports both large runs passed on the same candidate and root. For this learning project the owner could explicitly accept reliance on that author evidence, but independent large-run verification would remain incomplete. No broad implementation remediation is indicated.

Once separately authorized, verify the imported revision against the reviewed external root and the 11 protected main fingerprints and preserve the approved ignore-file adjustment. Gate A approval and M1-B authorization remain separate owner decisions. All 72 deferred rows, including E04-03, remain deferred.
