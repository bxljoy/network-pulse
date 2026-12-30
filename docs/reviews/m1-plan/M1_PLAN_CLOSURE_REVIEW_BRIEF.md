# M1 Implementation Plan Revision 0.2: Focused Closure Review Brief

**Date:** 2026-12-30 | **Tracking:** XIA-145
**Reviewers:** Codex and Antigravity, each in a fresh session, working independently
**Question:** Does revision 0.2 close R01–R09 without adding a new problem?

This is a closure review, not another architecture, specification or full plan review. The architecture, the v0.4 contract, the Errata and the owner's decisions are settled.

## 1. What to review

| File | SHA-256 |
|---|---|
| **`docs/plans/M1_IMPLEMENTATION_PLAN.md`**, revision 0.2 (under review) | `3a11efd5eaef2a72af0527080a2a5b982228c41c5f620d9b685ab078a32d7077` |
| `docs/reviews/m1-plan/M1_PLAN_REVISION_RESOLUTION.md` | `36bf47e3566ed7dca37d3f900b64d16b1175d9027928ba6dacea0f27e953b77f` |
| `docs/reviews/m1-plan/M1_PLAN_CONSOLIDATED_REVIEW.md` (approved dispositions) | `78272ed0df8fce91b72dd0bd2ca23a6a2d447892ba02c05fab836aa4f30ec160` |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Codex.md` | `4c293c990f7e99e54c6b188903cb979c96563cf4322be16537315cc97cd164f8` |
| `docs/reviews/m1-plan/M1_PLAN_REVIEW_Antigravity.md` | `94489f3f4c1d700c18a997a41db0abaaf422dfe9cf845fa1bbc4446c7dc303dc` |

**Git references**

| Reference | Commit |
|---|---|
| Approved inputs (M0 baseline) | `6f8dace33df54dcb4038cede5442052610baad5e` |
| Revision 0.1 review baseline | `49cfe9d86dce1694be8ca39a369faf8e1c33f1f0` (plan SHA-256 `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f`) |
| Revision 0.2 candidate | The commit that contains this brief; its SHA is recorded on XIA-145 |

To see what changed:

```bash
git diff 49cfe9d86dce1694be8ca39a369faf8e1c33f1f0 HEAD -- docs/plans/M1_IMPLEMENTATION_PLAN.md
```

## 2. Protected baseline

Verify all 11 before you start. **If any hash in section 1 or 2 differs, stop and report it.**

| File | SHA-256 |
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

Verify `M1_SPEC_FINAL_CLOSURE_REPORT.md` by hash only. You do not need to open it.

## 3. Rules

- Read-only, except for your own report. Do not change the plan, contract, fixtures, Git or Linear.
- Do not install anything, start services, or write implementation, oracle or fixture code.
- Do not read another reviewer's **closure** report for revision 0.2. The revision 0.1 reviews listed above are allowed.

**Protect oracle independence:**

- Do not open `docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md`. It contains proposed golden v2 hashes.
- Do not compute, guess or write down golden v2 hashes, measurements or expected output in your report.
- Do not look for or use any scratch evaluator.
- Codex is the approved oracle author. The oracle must be written in a **different, new** session from this review, and closure reports are not part of its reading list.

## 4. Scope

### 4.1 Closure of each finding

For each of R01–R09, compare the disposition in the consolidated review with the plan text itself, not only with the resolution report. Give one result:

| Result | Meaning |
|---|---|
| **CLOSED** | The plan has a concrete rule and a way to verify it |
| **PARTIAL** | Something required is missing. State exactly what. |
| **OPEN** | The finding still stands |

These checks matter most:

| ID | Check |
|---|---|
| R01 | Can any acceptance path pass without the external root? Does each tampering control fail at the intended stage? |
| R02 | Sample at least two subcases from each V item in VPlan §2, and every E01–E05 control. Is each one mapped to an ID with an exact observation? |
| R03 | Could any mode pass for the wrong reason? Does each mutant give a normal, wrong result in its named detector? |
| R04 | Does 7.3 match E01 steps 1–4 and the approved PI-1? |
| R05 | Can any task start without its approval or its inputs? |
| R06 | Do the reading rules work in both directions, and are the limits stated honestly? |
| R07 | Is the duplicate-key memory bound correct? Are process and scratch limits workable? |
| R08 | Would the bootstrap, argument rules and publishing steps work as written? |
| R09 | Is anything here now blocking? |

### 4.2 Approved decisions

Confirm that D1–D5 and PI-1 to PI-4 are applied as approved. Do not reopen the decisions.

### 4.3 Regressions

Report a new problem only if revision 0.2 introduced it, or if it contradicts the frozen contract. Please give a view on these choices by the plan author:

1. The added `generator_output` harness mode (6.4).
2. Placing "reason and ID agree with the disposition" in phase 4d (7.3, E01-05).
3. The 2 GiB warning level at Gate B (7.4).
4. The corrected bucket start for V13-07: 1999-12-31T**18:00**, where the Antigravity report says 19:00.

### 4.4 Out of scope

- The architecture, the v0.4 specification, the Errata, and technology choices.
- Style preferences.
- Runtime proof. Nothing has been implemented, so missing test results are not a finding. A missing **plan** for a test is.

If you find a real conflict with the frozen contract, report it for the owner. Do not propose a silent change.

## 5. Report

Save one file:

- Codex: `docs/reviews/m1-plan/M1_PLAN_CLOSURE_Codex.md`
- Antigravity: `docs/reviews/m1-plan/M1_PLAN_CLOSURE_Antigravity.md`

Include:

1. Reviewer, model, date, and the commit reviewed.
2. The result of every hash check in sections 1 and 2.
3. **Final verdict:** `APPROVED`, `APPROVED WITH CHANGES` or `CHANGES REQUIRED`.
4. A table of R01–R09 with the result, evidence (plan section) and anything missing.
5. D1–D5 and PI-1 to PI-4: applied correctly, or not.
6. New regressions, each with priority, plan section, a concrete failure example and the smallest fix.
7. **Remaining blockers:** an explicit list, or the words "No remaining blockers".
8. What you did not check.

| Priority | Meaning |
|---|---|
| **P0** | Contradicts the contract, breaks an approval rule, or lets a wrong result pass |
| **P1** | Must be fixed before the affected checkpoint |
| **P2** | Useful, not blocking |

An open P0, or an open P1 that affects M1-A, blocks approval. After your report, the owner decides. A favorable review does not approve the plan or authorize M1-A.
