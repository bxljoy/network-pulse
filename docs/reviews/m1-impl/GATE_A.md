# Gate A Record — Freeze Candidate (Post-Remediation Round 3, `GATE_A.md`)

**Status:** **NOT APPROVED — PROVISIONAL FREEZE CANDIDATE ONLY.**
Awaiting independent targeted Codex closure verification of GA04-R3a/b/c and explicit owner approval. Do not start M1-B before owner approval is recorded in Linear.

## Candidate identifiers (not a trust source)

- **New R3 provisional approval root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
  `f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24` (885 pinned entries)
- **R3 pinned-tree commit:** `698a46d892611f6f8e50b5e690967f4dd97f333a` (local clean-room repository; commit IDs will change upon import into the main repository; the approval root depends only on file contents and must remain identical).
- **New R3 freeze candidate commit:** HEAD commit containing this file and `M1_GATE_A_REMEDIATION_R3_RESOLUTION.md` (reported in the owner handoff message).
- **Superseded historical candidates (preserved intact in Git history):**
  - Initial candidate: `04b77c7d7cc7f3cea9cf6a68b9decd207902854f` — root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` (868 entries)
  - R1 candidate: `ba35459ffd498a619292073a20aee43c527564e7` — root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36` (884 entries)
  - R2 candidate: `7fae92c3e034cd1b19336312790e3f41d076a5c5` — root `cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867` (885 entries)

## Gate A readiness checklist (§6.7 + XIA-146 R1, R2, R3)

- [x] Seven closed dispositions (GA01, GA02, GA03, GA05, GA06, GA07, GA08) left intact with no regressions observed.
- [x] Round 3 regression-first workflow completed (`c99ab3e` RED: 8 fail, 0 err, 4 controls pass → `49f23b9` GREEN: 37/37 targeted suite OK).
- [x] `make versions` exits `0` (`Python 3.14.11`, `go version go1.27.5 darwin/arm64`).
- [x] `make test-oracle` exits `0` (`tests/reference`: **15/15** OK, `tests/harness`: **51/51** OK).
- [x] `make verify-approved` exits `0` (`shasum` via `run.py guard --` preserving failure classification + supervised `run.py preflight` → `preflight:ok files=885`).
- [x] `make coverage-check GATE=A` exits `0` (**402** IDs, `deferred=72`, `E04-03` definition-only, validated against pinned `COVERAGE_BINDINGS.json`, raw fixture bytes, and recipe verdicts).
- [x] `make verify GATE=A` exits `0` (**235/235** passed, 0 B stderr; 661/661 recorded phase stats use `run_monitored_command`).
- [x] `make verify-limits GATE=A` exits `0` (**12/12** passed sequentially, 0 B stderr; peak `time` RSS `923,713,536` B, peak `libproc` tree RSS `1,050,673,152` B, peak scratch `269,409,432` B).
- [x] `make mutants GATE=A` exits `0` (**4/4** caught for exact semantic transitions + clean reruns `verify` **235/235** and `verify-limits` **12/12**, 0 B stderr); `build/harness-scratch/` empty.
- [x] All 8 approved clean-room inputs, golden v1, and golden v2 verified unchanged.
- [ ] **Pending:** Integrator import (incl. appending `/build/` to `.gitignore` and verifying the remaining 4 of 11 baseline fingerprints).
- [ ] **Pending:** Independent targeted Codex Gate A closure verification (GA04-R3a/b/c).
- [ ] **Pending:** Owner approval recording the final freeze commit and root digest outside the working tree.

## Decision

- **Owner decision:** *PENDING* (do not mark approved here).
