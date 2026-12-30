# NetworkPulse M1-A local integration evidence

**Integration complete. Ready for owner Gate A sign-off under the recorded risk acceptance.** Gate A remains pending.

## Imported revision

| Item | Verified value |
|---|---|
| Approved main baseline | `221f371b92b3dbffca180663e3f1fc213e665faf` |
| Reviewed isolated R4 freeze | `d065cf19a1b2daac4f67c403dc2c9e9dc90ef3ed` |
| Imported R4 freeze on main | `36a96a3020ea04bcc86c73aed58a4d72847bc4ee` |
| Imported revision tested, including the ignore rule | `9475a8afdc32d80616888d9033e5c0aa9a6c4121` |
| Approval root | `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` |
| Complete pinned set | 885 distinct paths |
| Implementation plan v0.2.1 SHA-256 | `d626dedb7bf93b1d5b0d42d16c71d4a51350cd3e1adc95ed0567080a91564b01` |

The isolated entry commits established the clean-room inputs and refreshed the brief. I verified the seven common inputs against main and checked the approved Revision 1 brief digest against the owner’s local copy. I imported the 35 subsequent implementation, regression and remediation commits in order, preserving authored identity, date and subject. Every imported commit records its isolated source SHA. The imported freeze contains the same candidate blobs for implementation, specification, fixtures and evidence. Main retains its existing documents, implementation plan and the three untracked owner launch and brief files, whose bytes were checked before and after the fast-forward.

Only one line, `/build/`, was appended to `.gitignore` in a separate commit. Golden v1, golden v2, expected results, the specifications and approved plan are preserved. I derived the expected fingerprint set from the tracked specification and approved test paths, applying the plan’s exclusions, and matched it exactly against all 885 entries. The approval root and every pinned file matched on the imported revision.

## Protected baseline fingerprints

| Path | SHA-256 | Result |
|---|---|---|
| `docs/NetworkPulse_Master_Plan_v0.4.md` | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | Match before and after import |
| `docs/M0_ADRs_v0.4.md` | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | Match before and after import |
| `docs/M0_THREAT_MODEL_v0.4.md` | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | Match before and after import |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | Match before and after import |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | Match before and after import |
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | Match before and after import |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | Match before and after import |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | Match before and after import |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | Match before and after import |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` | Match before and after import |
| `docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md` | `f386674ed260b75bad9bbc4d336cb44079c781415482d2308b934367ed19c39a` | Match before and after import |

## Post-import verification

The first run used the main worktree. An ignored `tests/fixtures/.DS_Store` file, dated before integration, caused the full approval preflight to reject that worktree at FINGERPRINT. The harness entry-point test also exercised a scratch copy carrying that file and failed on the same rejection. I preserved the file and reran all five exact commands in a clean detached checkout cloned from main at the imported revision above. The worktree obstruction remains relevant if these commands are run in place.

| Exact command | Main worktree exit | Clean imported exit | Clean time (s) | Clean result |
|---|---:|---:|---:|---|
| `make versions` | 0 | 0 | 0.043 | Python 3.14.11 and Go 1.27.5 darwin/arm64 |
| `make test-oracle` | 2 | 0 | 21.900 | 15 reference tests and 64 harness tests passed |
| `make verify-approved` | 2 | 0 | 0.541 | 885 listed files and full approval preflight passed |
| `make coverage-check GATE=A` | 0 | 0 | 0.173 | 402 coverage entries, with 72 deferred |
| `make verify GATE=A` | 2 | 0 | 66.641 | 235/235 small cases passed |

The clean small suite reported 55,132,160 B timer peak RSS, 95,617,024 B sampled tree RSS and 11,858,483 B logical scratch. Its stdout SHA-256 was `669857e9dcd127e0693a1f688bce6fbcf314fbdaac5f39d8f02962bf670733f9`. Both command sets ran offline with unchanged resource thresholds. Raw logs are in `/private/tmp/np-m1a-integration-fd7nu9be/logs` and `/private/tmp/np-m1a-integration-fd7nu9be/clean-logs`.

## Owner risk acceptance and evidence boundary

The owner authorized local integration and accepted the remaining independent large-run evidence gap based on the completed author verification and the independent R4 unit, small-suite and mutant-detector evidence. Both independent large paths stopped before running cases because of the approved 8 GiB available-memory preflight. The direct large suite and full mutation target were excluded from post-import execution as directed. The resource limits and assertions remain those in the reviewed candidate.

| Check | Independent record | Author record |
|---|---|---|
| Direct large suite | **NOT RUN / OWNER RISK ACCEPTED** | R4 `make verify-limits GATE=A` exited 0, 12/12 cases |
| Large clean mutant rerun | **NOT RUN / OWNER RISK ACCEPTED** | R4 clean `verify-limits` exited 0, 12/12 cases within `make mutants GATE=A` |
| Harness mutant detectors and clean small rerun | M01–M04 all caught for the named transitions and 235/235 clean small cases passed in the independent R4 audit | R4 `make mutants GATE=A` exited 0 with four catches and both clean reruns |

The independent unmodified detector stages were FINGERPRINT, NAMESPACE_BINDING, APPROVAL_ROOT and RESULT_MISMATCH for M01–M04 respectively. Each patched detector accepted, and the golden v1 controls accepted before and after patching. The prior independent large preflight observed 5,174,001,664 B available against 8,589,934,592 B required. The sampled-monitor and single-account procedural-isolation limitations remain as recorded. All 72 deferred coverage entries, including E04-03, remain deferred.

The imported [author R4 resolution](M1_GATE_A_REMEDIATION_R4_RESOLUTION.md) preserves the successful large-suite and clean-rerun results. The archived [independent R4 closure audit](M1_GATE_A_R4_CLOSURE_AUDIT_Codex.md) preserves the mutant detector evidence. The archived [runtime supplement](M1_GATE_A_R4_RUNTIME_SUPPLEMENT_Codex.md) preserves the last independent preflight refusal. Both independent documents were copied byte-for-byte.

| Archived audit file | SHA-256 |
|---|---|
| `M1_GATE_A_R4_CLOSURE_AUDIT_Codex.md` | `528bb74b8244c0bb410b935eb189d0a9988e8d61017efda4085693eb03443ff1` |
| `M1_GATE_A_R4_RUNTIME_SUPPLEMENT_Codex.md` | `2ed60fdfe4a04965c61e5a8171b7ce0acd349b7535e6d4b089f9386f866229ce` |

## Chronological commit map

The hand calculations precede the reference implementation and golden v2. The curated fixtures and expected results precede the oracle commit. Each R2–R4 regression-first commit precedes its remediation. The imported independence record and historical candidate evidence retain their original bytes.

| Isolated source commit | Imported main commit | Subject |
|---|---|---|
| `b49518d5836c5810f4ae731a656eba10eb4aba03` | `ee3ad09ccd5be3c50101c8bf1b65a4066be2e69b` | chore(m1a-A1): create layout, gitattributes, and Gate A Makefile |
| `68a9eda3ecc0cc84f9d8d06e931ef8bc4edf83a4` | `f46b77631079147c74806ebe50ba868c54c45776` | docs(m1a-A2): add independent hand calculations via OpenSSL and bc |
| `fa0f1de22e7e28375508e4c4f8bf402e782e38e8` | `3284f8547449b74e49acb9ac3886931f984f0057` | feat(m1a-A3,A4): add reference generator and independently derived golden v2 |
| `2294a2dd58f90a113e4addf483be63498f14a387` | `75318e69492ba2e491c88f6759468daf5c073ac7` | feat(m1a-A7a): add harness core, strict comparator, libproc monitor, self-tests, and M01-M04 patches |
| `31f677f3d711dfd53d9800b056dd97ed0fe94cb4` | `4fcf952d4be083bb9458a716948745cab4fcb0e3` | feat(m1a-A6a): add curated cases and tamper controls before oracle.py |
| `095786551d2e3657026ecf1ebaea3c71c4f8fdea` | `557a347b64764a12d65e8bbf0e5adb1c9367c56f` | feat(m1a-A5,A6b): add clean-room oracle and verify 200/200 agreement with A6a and goldens |
| `4ccbf0cfaaa7f09e4603d99964537bf4a3a01cbc` | `7cdba944d1aa2f86edd2184335c837f320801e26` | feat(m1a-A7b): add deterministic chunk-written recipes and tests |
| `4e14b2223b225fa7de0f98d4dc44598db4db558b` | `ea4e2024f50da7ca718f9236c31df4af9c2876cf` | feat(m1a-A8a,A7c): add approved tables, coverage IDs, entry-point tests, and mutants.py |
| `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` | `f3fad36266020be7d68f12c93635096d5c2b3e8c` | docs(m1a-A8b): add learning notes, independence record, evidence, and Gate A candidate record |
| `e5162a0c81129d85d668ec897928fdd326a22dc8` | `e4bb986298f39e8cfc133d37b555cae7ff4d0d74` | fix(m1a-GA01): separate measurement and termination scopes in resource monitor |
| `07cdb5fc1ad2570238b0077a7396e56047833054` | `ef30c98a66947953444d3eed70d4ce8911e8a05b` | fix(m1a-GA02): validate enum scalar types before membership checks and add fixtures |
| `56abc7a966de3e6afdbd673ae651613a20a01f9d` | `e790d86c1701dd396b0cc6f1af8456fbbb8ec376` | fix(m1a-GA03): use unbuffered remaining+1 reads and immediate limit abort |
| `2a1244f78f58abe1f35034e0335a993028188986` | `3898920467b4f879542b0bf0c6af979434fbc694` | fix(m1a-GA04): supervise recipe, compare, preflight, and mutant phases with visible measurement failures |
| `e38af44ba5f270791e1c28156e1afe7e8be987b5` | `34c7b8415cb5f7e47b5a72b51de25d558484ceb7` | fix(m1a-GA05): split V18-14 variants and enforce target, slot, and verdict checks in coverage |
| `65a8ec1acca9692e1e69d175dd6d1c2224826286` | `824aea1be37794c7ac4bf4672872b5302043a4a6` | fix(m1a-GA06): require real write failure and verified midway prefix in failed-stdout checks |
| `61f50f081f785c22e5667b5dd7a214a4e8632f93` | `b74c7602634eb7a86a57c50f473633bc253b790b` | fix(m1a-GA07): test real oracle entry point with open spy and derive leak markers from wire input |
| `64f4bf05ca2b1f1b751999d1c7549472471e1193` | `16bc6b5a94a63719f325262f27b3237069f0749e` | fix(m1a-GA04): monitor generator, cli_non_result, and V01-12 setup_copy phases with full scratch_dirs |
| `890b4a92cfac0f9dbfe79531200a0340b96e39db` | `6bf335f1d549428073b26ed1b09e82a2da059eb0` | docs(m1a-GA08): document refgen fresh-output-path assumption and updated harness interface |
| `a99aab4f81cee8dc7e10748defba6c07f2460734` | `f56d171090b720668083004f701d02f2252a6cbe` | chore(m1a): regenerate FINGERPRINTS.sha256 for GA01-GA08 candidate (884 files) |
| `ba35459ffd498a619292073a20aee43c527564e7` | `13123e03a9d74d774f5fb2e812a7bf52e1c7fc98` | docs(m1a): record GA01-GA08 Gate A remediation resolution and new freeze candidate |
| `8def59b57fec41bc9f861ae7ac0eacbfe55cc394` | `2dbb9edbd1ff497bfe875c5d426a02f6f9b4ba14` | test(m1a-R2): add failing regression tests for GA04-R2, GA05-R2, and GA06-R2 before fixes |
| `9fe30e69c8b4e5a4df298ac2cea768cc2fb2bf59` | `15950b7cc7a008075da336c533ede61c55235be8` | fix(m1a-GA04-R2): enforce live RSS/scratch budgets in fingerprint, preflight, and Makefile hash diagnostics |
| `386224222bf5a0a98592a28169e7dfd9353b7129` | `b0bff91bc372e913dde30fcef3544cfa993bc796` | fix(m1a-GA05-R2): add authoritative COVERAGE_BINDINGS.json, raw-byte semantic checks, and recipe verdict validation |
| `878c7d39c37cb4494bcce8ec97f26892c5ab7e7f` | `149c97871d7873713d5cdc708f5b484b2a11de9c` | fix(m1a-GA06-R2): pair open/closed pinned-stub execution with invocation-correlated EPIPE evidence |
| `ba3a0c3b20f05eb0e037d258ed12b2eb877a97b7` | `109de5693f5f1745f4f5601a83cebcf30220e0a3` | chore(m1a-R2): update INTERFACE.md and regenerate FINGERPRINTS.sha256 (885 files) |
| `7fae92c3e034cd1b19336312790e3f41d076a5c5` | `acf612659ef09d79851c09406680ba4f6a316bff` | docs(m1a-R2): record GA04-R2, GA05-R2, GA06-R2 resolution and new freeze candidate |
| `c99ab3e5ae0ede9bd8148b3f5da13e3fba394a28` | `fa7a92b10749877c13828b63cde39b0490d1c558` | test(m1a-R3): add failing regression tests for GA04-R3a, GA04-R3b, and GA04-R3c before fixes |
| `49f23b9cf8c2cc3b95c2bb643de745d62df80a64` | `4911418445a0264a5d4fa8efa05d9eff1ea13e6f` | fix(m1a-GA04-R3): migrate fingerprint/preflight to cancellable supervised child, fail on live metadata errors, preserve Make exit classification |
| `698a46d892611f6f8e50b5e690967f4dd97f333a` | `de6968654fc670f1cd3863cd08a931e72a0b7c0f` | chore(m1a-R3): update INTERFACE.md and regenerate FINGERPRINTS.sha256 (885 files) |
| `8545189b806d247f3e01c61a932549ec499969a0` | `252ad5d5cc6268a7db5f0d84bb669a66eb172322` | docs(m1a-R3): record GA04-R3a/b/c resolution and new freeze candidate |
| `275be73897728db88dc2f4223e44b42916a4034b` | `8db6cf2c79694379a639d9a7990f6b689daac89d` | test(m1a-R4): add failing regression tests for GA04-R4a, GA04-R4b, and GA04-R4c before fixes |
| `902fa06660c8c2d871b719a5b46036cf24cd1e83` | `fb6ab26afe75eb3555d4bcd6ef40a123fc2ebaa1` | fix(m1a-GA04-R4): track fingerprint IPC in scratch, supervise ordinary namespace checks, handle 0+ENOMEM discovery errors |
| `211f7810936d3baf4875b8262034004447bde319` | `e51ce4e86af5bb0744f488ac0732778c5a07ce8b` | chore(m1a-R4): update INTERFACE.md and regenerate FINGERPRINTS.sha256 (885 files) |
| `1f50a8c261864632a42ce31035865980532c7b1d` | `5caf944b3d2795572e7deafe1aa5ee2237ca9366` | docs(m1a-R4): add resource supervision inventory, GA04-R4 resolution, and new freeze candidate |
| `d065cf19a1b2daac4f67c403dc2c9e9dc90ef3ed` | `36a96a3020ea04bcc86c73aed58a4d72847bc4ee` | docs(m1a-R4): align run.py call-site line citations in inventory and R4 report |

No remote push, dependency installation or M1-B work was performed.
