# Gate A Record — Freeze Candidate (Post-Remediation Round 4, `GATE_A.md`)

**Status:** **NOT APPROVED — PROVISIONAL FREEZE CANDIDATE ONLY.**
Awaiting independent targeted Codex closure verification of GA04-R4a/b/c and `RESOURCE_SUPERVISION_INVENTORY.md`, plus explicit owner approval. Do not start M1-B before owner approval is recorded in Linear.

## Candidate identifiers (not a trust source)

- **New R4 provisional approval root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
  `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` (885 pinned entries)
- **R4 pinned-tree commit:** `211f7810936d3baf4875b8262034004447bde319` (local clean-room repository; commit IDs will change upon import; the approval root depends only on file contents).
- **New R4 freeze candidate commit:** HEAD commit containing this file, `RESOURCE_SUPERVISION_INVENTORY.md`, and `M1_GATE_A_REMEDIATION_R4_RESOLUTION.md` (reported in the owner handoff message).
- **Superseded historical candidates (preserved intact in Git history):**
  - Initial: `04b77c7` (`6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127`, 868 entries)
  - R1: `ba35459` (`797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`, 884 entries)
  - R2: `7fae92c` (`cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867`, 885 entries)
  - R3: `8545189` (`f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24`, 885 entries)

## Gate A readiness checklist (§6.7 + XIA-146 R1–R4)

- [x] Closed dispositions (GA01, GA02, GA03, GA05, GA06, GA07, GA08, GA04-R3c) preserved intact with no regressions observed.
- [x] Round 4 regression-first workflow completed (`275be73` RED: 9 fail, 2 err, 2 controls pass → `902fa06` GREEN: 50/50 targeted suite OK; `2 files changed, +62/-25`).
- [x] `RESOURCE_SUPERVISION_INVENTORY.md` reconciled against final call sites and temp-dir allocations.
- [x] `make versions` exits `0` (`Python 3.14.11`, `go version go1.27.5 darwin/arm64`).
- [x] `make test-oracle` exits `0` (`tests/reference`: **15/15**, `tests/harness`: **64/64**).
- [x] `make verify-approved` exits `0` (`preflight:ok files=885`, stderr 0 B).
- [x] `make coverage-check GATE=A` exits `0` (**402** IDs, `deferred=72`, `E04-03` definition-only).
- [x] `make verify GATE=A` exits `0` (**235/235**, **861/861** recorded phases use `run_monitored_command`, `min fp_sc=115,121 B`, `200` `namespace` phases, stderr 0 B).
- [x] `make verify-limits GATE=A` exits `0` (**12/12**, `v16-03` `namespace` supervised, stderr 0 B).
- [x] `make mutants GATE=A` exits `0` (**4/4** caught for exact semantic transitions + clean reruns `verify` **235/235** and `verify-limits` **12/12**, stderr 0 B); `build/harness-scratch/` empty.
- [x] All 8 approved clean-room inputs, golden v1, and golden v2 verified unchanged.
- [ ] **Pending:** Integrator import (incl. appending `/build/` to `.gitignore` and verifying the remaining 4 of 11 baseline fingerprints).
- [ ] **Pending:** Independent targeted Codex closure verification (GA04-R4a/b/c).
- [ ] **Pending:** Owner approval recording the final freeze commit and root digest outside the working tree.

## Decision

- **Owner decision:** *PENDING* (do not mark approved here).
