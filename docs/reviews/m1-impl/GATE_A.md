# Gate A Record — Freeze Candidate (Post-Remediation, `GATE_A.md`)

**Status:** **NOT APPROVED — PROVISIONAL FREEZE CANDIDATE ONLY.**
Awaiting independent Codex closure audit of GA01–GA08 and explicit owner approval. Do not start M1-B before owner approval is recorded in Linear.

## Candidate identifiers (not a trust source)

- **New provisional approval root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
  `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36` (884 pinned entries)
- **Pinned-tree commit:** `a99aab4f81cee8dc7e10748defba6c07f2460734` (local clean-room repository; commit IDs will change upon import into the main repository; the approval root depends only on file contents and must remain identical).
- **New freeze candidate commit:** HEAD commit containing this file and `M1_GATE_A_REMEDIATION_RESOLUTION.md` (reported in the owner handoff message).
- **Superseded historical candidate (preserved intact in Git history):**
  - Commit `04b77c7d7cc7f3cea9cf6a68b9decd207902854f`
  - Root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` (868 pinned entries)

## Gate A readiness checklist (§6.7 + XIA-146 GA01–GA08)

- [x] `make versions` exits `0` (`Python 3.14.11`, `go version go1.27.5 darwin/arm64`).
- [x] `make test-oracle` exits `0` (`tests/reference`: **15/15** OK, `tests/harness`: **22/22** OK) — prior cancellation root cause (GA01 `os.getpgrp()` signaling Make) resolved and verified with caller-survival regression tests.
- [x] `make verify-approved` exits `0` (`shasum -c` OK + `preflight:ok files=884`).
- [x] `oracle.py` run through the harness reproduces every `expected.json` and recipe result (`verify` **235/235**, `verify-limits` **12/12**), including GA02 array/object `expected_disposition` and GA05 split `V18-14` cases.
- [x] `refgen.py` run through the harness reproduces every `generator_output` case (`V01-01`, `V01-02`, `V01-03`, `V01-06`, `V01-07`); fresh-output-path assumption documented (GA08).
- [x] Stubs exercise every `cli_non_result` check (`V01-13`×3, `E05-01`×3, `E05-02`×4, `E05-03`×10, `V16-26`, `V16-27`), exiting 4 only on `BrokenPipeError`/`EPIPE`, verifying `midway_bytes_read=1024` and rejecting captured partial JSON (GA06), with real `oracle.py` `OK0` controls.
- [x] `V01-09`..`V01-12`, `V01-14`, `V01-15` reject at their named stages (`FINGERPRINT`, `NAMESPACE_BINDING`, `FINGERPRINT`, `APPROVAL_ROOT`, `SETUP`, `FINGERPRINT`).
- [x] `COVERAGE.json` contains **402** individual entries with target, label-slot, and expected-verdict validation; `make coverage-check GATE=A` exits `0`.
- [x] All 72 deferred production entries (including `E04-03` definition-only, 63 Rust `R` tests, 4 Go `T` tests, 4 `V17` `O` rows) and all `np-gen`/`np-eval` runs are marked `deferred`, never passed.
- [x] All 12 large recipes built and evaluated within 4 GiB RSS / 2 GiB scratch with phase-specific and aggregate accounting (peak `/usr/bin/time -l` RSS `921,911,296` B, peak `libproc` tree RSS `1,048,100,864` B, peak scratch `269,029,424` B); `build/harness-scratch/` cleaned.
- [x] Harness mutants `M01`–`M04` caught **4/4** with exact predicted outcome transitions and supervised setup/patch/compile/run phases, followed by clean rerun (`verify` **235/235**, `verify-limits` **12/12**).
- [x] Hand derivation (`HAND_CALCULATIONS.md`, A2) committed before Python; curated cases/controls (A6a) committed before `oracle.py`; Golden v1 and Golden v2 preserved unchanged (`E04-01`, `E04-02`).
- [ ] **Pending:** Integrator import (incl. appending `/build/` to `.gitignore` and verifying the remaining 4 of 11 baseline fingerprints).
- [ ] **Pending:** Independent Codex Gate A closure audit.
- [ ] **Pending:** Owner approval recording the final freeze commit and root digest outside the working tree.

## Decision

- **Owner decision:** *PENDING* (do not mark approved here).
