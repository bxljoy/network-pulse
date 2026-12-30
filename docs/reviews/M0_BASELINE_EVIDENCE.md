# M0 Baseline Evidence

**Date:** 2026-12-30 | **Tracking:** XIA-144 | **Prepared by:** Claude Code (Claude Opus 5.6)

**Status: BASELINE COMMITTED AND VERIFIED. Awaiting owner sign-off.**

**Baseline commit:** `6f8dace33df54dcb4038cede5442052610baad5e` (branch `main`, local only)

## 1. Missing file, now resolved

The first pass stopped before committing because `M1_SPEC_CONSOLIDATED_REVIEW.md`, which XIA-144 requires, was not in the repository. The owner then added it, together with the two M0 consolidated reviews. I read all three before committing.

| Added file | SHA-256 as committed |
|---|---|
| docs/reviews/M0_CONSOLIDATED_REVIEW.md | `37aa8c3ba24d7b3f3d403244dd0077058e482e77bdc9a668967d70ecdf20d2fc` |
| docs/reviews/M0_ROUND2_CONSOLIDATED_REVIEW.md | `ce0e69e5e3a33b999f63d6f861dd153914136ec8d43786cb8088dc28ffec9ab0` |
| docs/reviews/m1-spec/M1_SPEC_CONSOLIDATED_REVIEW.md | `7e14a6a30f10aa6dbb41a864725f43dcdd95c6ad971d6eb785220537525fa8ef` |

XIA-142 lists no fingerprint for these three, so they could not be checked against an approved hash. Their contents are consistent with the baseline: the M1 consolidation covers 29 findings as S01–S10, and its SHA-256 values for the three M1 reviews match the local files. The M0 consolidations cite the same v0.1 and v0.2 plan and v0.2 ADR hashes as the local files.

## 2. Fingerprints against XIA-142

All 11 files match.

| Path | SHA-256 | Result |
|---|---|---|
| docs/NetworkPulse_Master_Plan_v0.4.md | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` | MATCH |
| docs/M0_ADRs_v0.4.md | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` | MATCH |
| docs/M0_THREAT_MODEL_v0.4.md | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` | MATCH |
| docs/specs/m1-telemetry-core-v0.4.md | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` | MATCH |
| docs/specs/m1-verification-plan-v0.4.md | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` | MATCH |
| AGENTS.md | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` | MATCH |
| tests/fixtures/golden/golden-gen-v1.jsonl | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` | MATCH |
| tests/fixtures/golden/golden-gen-v1.manifest.json | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` | MATCH |
| tests/fixtures/golden/golden-gen-v1.expected.json | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` | MATCH |
| docs/specs/M1_SPEC_FINAL_ERRATA.md | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` | MATCH |
| docs/reviews/m1-spec/closure/M1_SPEC_FINAL_CLOSURE_REPORT.md | `f386674ed260b75bad9bbc4d336cb44079c781415482d2308b934367ed19c39a` | MATCH |

The three closure reports match the hashes in `M1_SPEC_FINAL_CLOSURE_REPORT.md` §1.

| Report | SHA-256 | Result |
|---|---|---|
| M1_SPEC_CLOSURE_Claude_Code.md | `20c809ea241c03b30b18a61e9194170fe69794ea2c6f323e4fadd1a8e19004d4` | MATCH |
| M1_SPEC_CLOSURE_Codex.md | `d7a53b956c04db9db12d937da5ff0f5d3e6d1c6f1dc244b44877326f865a4063` | MATCH |
| M1_SPEC_CLOSURE_Antigravity.md | `5da4a805d423b4d0b295a031840b3044b2a2089a9beb0a3d298088e87a4d89d1` | MATCH |

Historical files have no fingerprint in the current XIA-142 table. These are their hashes as found (the three consolidated reviews are in section 1):

| Path | SHA-256 |
|---|---|
| docs/NetworkPulse_Master_Plan.md | `795ad6bda3d48dce7eb7093db05717c5e444af00e7dbe072c86a4862264481dd` |
| docs/NetworkPulse_Master_Plan_v0.2.md | `0dbe0b7cef629bca8ce5eeaadddf6e937dc60ee59aaf885d37b27df2137e75d6` |
| docs/NetworkPulse_Master_Plan_v0.3.md | `8c6811b22af3fdcb5b829ecb0ea5e006906288c0060d12583ef45fe4a52209d9` |
| docs/M0_ADRs_v0.2.md | `c28b5f4b3251a5e7255516945e657e62654a6edd4ead221f68ba778b9683049f` |
| docs/M0_ADRs_v0.3.md | `00b6be3a20406739d532df92c5e026e477770ed60374e1beec2ee98010b9db85` |
| docs/M0_THREAT_MODEL.md | `e93aff93abef3a80e7273427ffba503dd8ecb72eed3f503d74555b1514042169` |
| docs/specs/m1-telemetry-core.md | `6b0fcad9a24f514b1941331737bb82298ace533e6ba793dc13ef01a860f33dbd` |
| docs/specs/m1-verification-plan.md | `e385a6caf761b6b031938d44bd7d4955950af9c53b85ccb708247569c01710ef` |
| docs/reviews/M0_Antigravity_Review.md | `8662f7cef7321de31f775a4280f308dee8de4eef1787a6d4fd15bf3825cc4569` |
| docs/reviews/M0_Antigravity_Review_R2.md | `42d966880f163eb97e176e662786dd8910c03876b21ec32f28e4fb5aa7e9ad78` |
| docs/reviews/M0_Claude_Code_Review.md | `bc46de0513cb6bedca41fbda1c9a9cc1e3cc6d80bd38b654eed91041b3c9e895` |
| docs/reviews/M0_Claude_Code_Review_Round2.md | `671c02d9151c7e1fe2a489d9d9e204aa798d7c54faec70a380a01237912d3684` |
| docs/reviews/M0_Codex_Review.md | `611815e56c2f8c45af6b37c7912964a9cffa23d318b077f1221bc4eedee2504a` |
| docs/reviews/M0_Codex_Review_Round2.md | `977a86da86dc8b865562cb81aee368defb6318b9e672dfc3c5194bae9abf90eb` |
| docs/reviews/m1-spec/M1_SPEC_REVIEW_Antigravity.md | `05df39230abd389a9fb160bc6306f83b0f3029da6079f9905bb22c9d2414bf62` |
| docs/reviews/m1-spec/M1_SPEC_REVIEW_Claude_Code.md | `17c65539e0433944d1df398ba0b3f2d956f3d76ee2ee0201157ca4c1d5f26b59` |
| docs/reviews/m1-spec/M1_SPEC_REVIEW_Codex.md | `ed11d252a27ef5dc1149e51dda7ec37304d4dbe8b8db8d4906712f17f06d40be` |

## 3. Errata and closure report check

This was a narrow consistency check, not a new review.

| Item | Result |
|---|---|
| E01 | Consistent. Fixes one manifest check order and null-hash rules, covering both CL-01 counterexamples. Mandatory controls (a)–(e) follow from its steps. |
| E02 | Consistent with Spec §5.3–5.4: equivalent duplicates and exactly planned INVALID rows can certify; an actual valid conflict cannot. |
| E03 | Consistent with Spec §2 and §4: record length and record depth are row reasons, separate from run-level caps. |
| E04 | Consistent. Requires independent recomputation and does not adopt the hashes proposed in the Claude Code closure review. |
| E05 | Consistent with Spec §6: exit 4 when no valid result can be produced. |
| Closure report | Its Claude Code row (verdict, 9/1, 0/1/2) matches my report. The other two rows were checked by file hash only; I did not compare their contents. |

**Observation, no change made:** `AGENTS.md` tells agents to read the v0.4 documents but does not mention `M1_SPEC_FINAL_ERRATA.md`, which overrides parts of them. An agent following only `AGENTS.md` could miss it. Editing `AGENTS.md` would change its approved fingerprint, so this is an owner decision. Until then, the XIA-145 brief should name the Errata explicitly.

## 4. Git state

| Check | Result |
|---|---|
| Before | No repository here or in any parent directory |
| Action | `git init -b main`, with owner authorization |
| Result | Two local commits on `main`: the baseline, then this evidence file |
| Remote | None |
| Author | Name and email already set in global config; not changed |
| Commit signing, `core.autocrlf` | Not set |
| Active hooks | None |
| Byte preservation | For every candidate file, Git's object hash is the same with and without filters |

**Baseline commit:** `6f8dace33df54dcb4038cede5442052610baad5e`, 2026-12-30 01:22:57 +0100, 35 files:

- `.gitignore` and `AGENTS.md`
- 14 plan, ADR, threat-model and specification files, including the Errata
- 16 review, consolidation and closure files
- 3 golden fixtures

**Checks on the commit:**

- Every file exported from the commit is byte-identical to the working copy.
- All 11 XIA-142 fingerprints match the committed files.
- `git fsck --full` found no errors. It listed one dangling blob, the earlier version of this evidence file that was staged and then unstaged. It is harmless and is not in any commit.

This file is not in the baseline commit, because a commit cannot contain its own hash. It is committed separately, directly after the baseline. `.DS_Store` files are ignored, and no unrelated files were found.

`.gitignore` excludes OS and editor files, secrets and `.env` files, build output, logs, local agent settings, and the root folders `/data/`, `/generated/`, `/scratch/` and `/tmp/`. It has no blanket `*.jsonl` or `*.json` rule, so approved fixtures stay tracked.

## 5. Secrets and large files

| Check | Result |
|---|---|
| Common key and token formats, private keys, JWTs | None found |
| Credential-style assignments | One match: prose about "Idempotency" and `ENGINE =` in `M0_Antigravity_Review.md`; false positive |
| Email addresses in files | None found (all 35 baseline files) |
| Files over 200 KB, or binary | None (largest is 120,828 bytes) |

This was pattern matching, not a dedicated secret scanner. Nine review reports contain the local path `/Users/bxl/...`, and the commits record the Git author name and email. Neither matters locally; review both before any future push.

## 6. Host resources

Observed 2026-12-30 at about 01:15 local time.

| Item | Observed |
|---|---|
| macOS | 27.2.1 (26B131), arm64 |
| CPU | Apple M3, 8 cores |
| Physical memory | 24 GiB (25,769,803,776 bytes) |
| Memory free, per `memory_pressure` | 64%, about 15 GiB including reclaimable memory |
| Memory pressure level | 1 (normal) |
| Swap | 744 MB used of 2,048 MB |
| Disk available on the repository volume | 305 GiB of 926 GiB |
| Load average | 10.87 / 8.22 / 5.43 (busy during the check) |
| Tools already installed | Git 2.54.0, Go 1.27.5, Rust and Cargo 1.62.0, Python 3.9.6 |

| Guardrail | Assessment |
|---|---|
| 4 GiB working RSS, sequential processes | Fits the memory observed as available |
| 2 GiB scratch | Fits the 305 GiB available |

These are design limits checked against one snapshot, not measured NetworkPulse usage. Recheck headroom before large runs.

**For M1 planning:** Rust 1.62.0 dates from June 2022, and current crates may need a newer compiler. Choose and pin a toolchain in XIA-145. Nothing was installed or updated.

## 7. Limitations

- The three consolidated reviews have no approved fingerprint to compare with (section 1).
- No generator, evaluator, oracle or resource trial has run.
- The owner has not yet confirmed the resource assumptions; section 6 supplies the evidence.
- XIA-142, XIA-143 and XIA-144 were not changed, and XIA-145 was not started.

## 8. Recommendation

**Ready for the owner's final M0 sign-off.** Every XIA-144 step I can perform is complete: fingerprints match, the Errata is consistent, the baseline is committed and verified, no secrets were found, and the host has headroom for the 4 GiB and 2 GiB limits.

At sign-off, the owner should:

1. confirm the resource assumptions in section 6;
2. record M0 exit and M1 specification approval;
3. decide how agents will be told about the Errata (section 3), at least by naming it in the XIA-145 brief.

Closing XIA-142 and XIA-143 and starting XIA-145 remain the owner's decisions.
