# Gate A Record — Freeze Candidate (`GATE_A.md`)

**Status:** **NOT APPROVED — PROVISIONAL FREEZE CANDIDATE ONLY.**
Awaiting independent Codex audit and explicit owner approval. Do not start M1-B before owner approval is recorded in Linear.

## Candidate identifiers (not a trust source)

- **Provisional approval root (`SHA-256` of `tests/approved/FINGERPRINTS.sha256`):**
  `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127`
- **Pinned-tree commit (A8a+A7c):** `4e14b22` (local clean-room repository; commit IDs will change upon import into the main repository; the approval root depends only on file contents and must remain identical).
- **Freeze candidate commit (A8b):** HEAD commit containing this file (reported in the owner handoff message).

## Gate A readiness checklist (§6.7)

- [x] `oracle.py` run through the harness reproduces every `expected.json` and recipe result (`verify` 231/231, `verify-limits` 12/12).
- [x] `refgen.py` run through the harness reproduces every `generator_output` case (`V01-01`, `V01-02`, `V01-03`, `V01-06`, `V01-07`).
- [x] Stubs exercise every `cli_non_result` check (`V01-13`×3, `E05-01`×3, `E05-02`×4, `E05-03`×10, `V16-26`, `V16-27`, with real `oracle.py` `OK0` controls for `V16-26` and `V16-27`).
- [x] `V01-09`..`V01-12`, `V01-14`, `V01-15` reject at their named stages (`FINGERPRINT`, `NAMESPACE_BINDING`, `FINGERPRINT`, `APPROVAL_ROOT`, `SETUP`, `FINGERPRINT`).
- [x] `COVERAGE.json` contains 398 individual entries across §9.2–§9.4; `coverage-check GATE=A` passes with 0 missing IDs.
- [x] All 72 deferred production entries (including `E04-03` definition-only, 63 Rust `R` tests, 4 Go `T` tests, 4 `V17` `O` rows) and all `np-gen`/`np-eval` runs are marked `deferred`, never passed.
- [x] All 12 large recipes built and evaluated within 4 GiB RSS / 2 GiB scratch (peak `/usr/bin/time -l` RSS 923.8 MB, peak `libproc` tree RSS 1.09 GB, peak scratch 268.7 MB).
- [x] Harness mutants M01–M04 caught 4/4 with exact predicted outcome transitions, followed by clean rerun (`verify` 231/231, `verify-limits` 12/12).
- [x] Hand derivation (`HAND_CALCULATIONS.md`, A2) committed before Python; curated cases/controls (A6a) committed before `oracle.py`; Golden v2 agrees byte-for-byte with A2 (`E04-01`) and satisfies all §6.3 properties (`E04-02`).
- [ ] **Open anomaly for auditor/owner:** `make test-oracle` returned `Tool execution was canceled` 3× when invoked directly; the exact two underlying `unittest discover` commands passed (12/12 and 13/13).
- [ ] **Pending:** Integrator import (incl. appending `/build/` to `.gitignore` and verifying the remaining 4 of 11 baseline fingerprints).
- [ ] **Pending:** Independent Codex Gate A audit.
- [ ] **Pending:** Owner approval recording the final freeze commit and root digest outside the working tree.

## Decision

- **Owner decision:** *PENDING* (do not mark approved here).
