# Reviewer Brief: M1 Implementation Plan

**Date:** 2026-12-30 | **Tracking:** XIA-145 | **Prepared by:** Claude Code, which also wrote the plan

**Your task:** decide whether `docs/plans/M1_IMPLEMENTATION_PLAN.md` (revision 0.1) is ready to guide implementation. This is a plan review. The architecture and specification are already approved, so do not reopen them without a concrete counterexample.

## 1. Check the files first

Repository: `/Users/bxl/workspace/network-pulse`

Run `shasum -a 256` on each file. If any hash differs, stop and tell the owner.

| File | SHA-256 |
|---|---|
| **docs/plans/M1_IMPLEMENTATION_PLAN.md** (under review) | `90f95c95b710b0a7314d2f420e32eb9e432ff95abe3094982afce150b254950f` |
| docs/specs/m1-telemetry-core-v0.4.md | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| docs/specs/m1-verification-plan-v0.4.md | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| docs/specs/M1_SPEC_FINAL_ERRATA.md | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| docs/NetworkPulse_Master_Plan_v0.4.md | `42bf5660bf8de2cf049c41264e29de4aa77ef0680fffe622ec4b17696ab51917` |
| docs/M0_ADRs_v0.4.md | `1eb9968241379febccca372f057c8d4f73853260d59be271184e238bc6421649` |
| docs/M0_THREAT_MODEL_v0.4.md | `804a29e59f345e84b5923ef1e4f7f91c7d75c6373c5586e81648261077569a8a` |
| AGENTS.md | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| tests/fixtures/golden/golden-gen-v1.jsonl | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| tests/fixtures/golden/golden-gen-v1.manifest.json | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| tests/fixtures/golden/golden-gen-v1.expected.json | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |

The approved baseline is commit `6f8dace33df54dcb4038cede5442052610baad5e`. The plan and this brief are not committed yet, so the plan's hash above is its only pin.

**Read the Errata.** `AGENTS.md` does not mention it, but it overrides the v0.4 documents on E01–E05. If the plan conflicts with the Errata or the v0.4 documents, that is a finding against the plan.

## 2. Rules

- Work read-only. The one exception is your own report (section 5).
- Do not write code, install tools or dependencies, generate fixtures, start services, change Git or update Linear.
- Reading public documentation is fine. Do not send project content to outside services.
- Do not read other reviewers' plan reviews.
- **Do not open `docs/reviews/m1-spec/closure/M1_SPEC_CLOSURE_Claude_Code.md`.** It contains proposed golden v2 hashes. Your tool may later write the independent oracle, which must not have seen them.

## 3. Questions to answer

1. **Coverage:** Does every V01–V18 and E01–E05 requirement have a case that would really test it? Check the subcases, not just the row labels.
2. **Expected results:** Are the statuses, reasons, exit codes and null hashes in sections 7.3 and 9 correct under the Spec and Errata?
3. **Independence:** Would section 5 keep the oracle independent of production code? Is there a way for both to share an error unnoticed?
4. **Parser design:** Does the multi-pass manifest design (7.1) follow the E01 order exactly? Is the memory argument sound? Is a hand-written scanner justified?
5. **Harness and mutants:** Can the harness pass when it should fail? Would each mutant be caught by its named case for the right reason?
6. **Order and gates:** Are the task dependencies right, and does any step start work before its approval?
7. **Tools:** Are the pins valid, compatible and minimal? Is the Rust toolchain approach correct for this Mac?
8. **Resources:** Can the limit tests run safely within 4 GiB of memory and 2 GiB of scratch?
9. **Learning and effort:** Does the plan leave the owner enough hands-on Rust work? Is 5.5–7.5 learning days reasonable?
10. **Scope:** Does anything go beyond M1?

## 4. Points where the author wants a second opinion

Test these claims rather than accepting them:

- **PI-1 to PI-4** (plan section 12): are these gaps in the Spec, or does an approved document already answer them?
- **Manifest memory:** the plan estimates that a full JSON tree could need about 2 GiB or more in the worst case. This was calculated, not measured.
- **Library behavior:** the claims about `serde_json`, `clap`, Go's `flag` and Rust's stdout come from reading source code, not running it.
- **Rust 1.101.0** was released on 2026-12-24. Is a release this new a reasonable pin?
- **Effort** is a judgment, not a measurement.

Give a recommendation on each owner decision, D1–D5 (plan section 2).

## 5. Your report

Save one Markdown file in `docs/reviews/m1-plan/`:

- `M1_PLAN_REVIEW_Codex.md`
- `M1_PLAN_REVIEW_Antigravity.md`
- `M1_PLAN_REVIEW_Claude_Code.md` (only from a fresh session, not the one that wrote the plan)

Include:

1. Reviewer, model, date and the hashes you checked
2. Verdict: APPROVED, APPROVED WITH CHANGES or CHANGES REQUIRED
3. Findings, each with priority, plan section, conflicting document section, a concrete counterexample or failure, the smallest fix, and how to verify the fix
4. Answers to the ten questions, briefly where there is no finding
5. Recommendations on D1–D5 and PI-1 to PI-4
6. What you did not check
7. Whether the plan is ready for owner approval

| Priority | Meaning |
|---|---|
| P0 | Following the plan would produce a wrong or unverifiable result, or break an approval rule |
| P1 | Must be fixed before the affected checkpoint starts |
| P2 | Useful clarification; does not block |

If you find nothing at a priority, say so. Do not invent findings to fill the report.

## 6. After the reviews

The owner collects the reports, decides on the findings and approves the plan or asks for changes. A changed plan gets a new hash. Plan approval does not start M1-A; that needs its own authorization.
