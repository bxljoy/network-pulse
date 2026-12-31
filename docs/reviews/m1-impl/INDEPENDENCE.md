# M1-A Independence Record (`INDEPENDENCE.md`)

**Role:** M1-A oracle author (fresh Antigravity session, per Revision 1 D1 role amendment).
**Folder:** `/Users/bxl/workspace/np-m1a-cleanroom` (exported clean-room folder, offline).
**Brief approved by owner:** `M1_A_CLEAN_ROOM_BRIEF.md` (Revision 1), SHA-256 `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8`.

## 1. Input verification (all 8 hashes matched before work began)

| File | Verified SHA-256 |
|---|---|
| `AGENTS.md` | `ff167bce7e2ae293b606ac2e1d67da430f376795442a5e76e2b85c745fdf277b` |
| `docs/specs/m1-telemetry-core-v0.4.md` | `367288378c2d0fd5b965c4e823bc8979c8c54a38bd09db07af6337ef4d4d8f50` |
| `docs/specs/m1-verification-plan-v0.4.md` | `1f4c9438e0ff763f2dbd55a3aa40eed1e246adb3240e23f15c91d08a9eb9883b` |
| `docs/specs/M1_SPEC_FINAL_ERRATA.md` | `a815779f94629c5383149f60b165924f7b0660ad81970170a0c768c2b1bee01f` |
| `tests/fixtures/golden/golden-gen-v1.jsonl` | `bd5d1db439ca8da15ccfaecbd11fac406e5c2b4c640e2adedb4f68b7d197e866` |
| `tests/fixtures/golden/golden-gen-v1.manifest.json` | `a474c3c02a57d1700c1bca4f7c824405e022295c4ffd7f9901b3c67a7f742d79` |
| `tests/fixtures/golden/golden-gen-v1.expected.json` | `c4c1110821a3f2e57177002758eb8e496bc4e0de352e90e4aa4e34f437fbc65d` |
| `M1_A_CLEAN_ROOM_BRIEF.md` | `2b56a9eba95d1a24d38ba55e9caced4d5e8e652f73a1a4e18a64b043dd3626c8` |

No other project file was present at entry (only the expected owner tool-limit file `.agents/agents/m1a-author.md`, which was not read).

## 2. Files opened and isolation rules

- **Read from inputs:** all eight files listed in §1 above, plus `.git/info/exclude` (to verify `/build/` exclusion).
- **Not opened / not accessed:** the main repository, the superseded older brief in local Git history, Master Plan / ADRs / threat policy, any `docs/reviews/` file other than the three new files written by this session, any production Go/Rust code or output, any scratch evaluator, any review-proposed golden v2 hashes, Linear, web search, package registries, or any earlier agent session/log/memory.
- **Earlier-review recall disclosure (§B3):** this fresh session has no recollection of any earlier NetworkPulse review and did not use any prior review material.
- **Offline tools used:** Python 3.14.11 stdlib (`/opt/homebrew/bin/python3.14 -I -B`), Go 1.27.5 (`go version` check only), OpenSSL 4.1.1, `bc` 7.0.3, `/usr/bin/time -l`, `patch`, `shasum`, `make`, and local `git`. No packages installed, no remotes added, no pushes.
- **Files created by this session:** `.gitattributes`, `Makefile`, `tests/reference/{HAND_CALCULATIONS.md,refgen.py,oracle.py,test_refgen.py,test_oracle.py}`, `tests/harness/{INTERFACE.md,compare.py,run.py,recipes.py,mutants.py,test_harness.py,test_recipes.py}`, `tests/fixtures/golden/golden-gen-v2.*`, `tests/fixtures/curated/**` (initially 239 dirs, now 243 dirs after adding `v18-ga02-disposition-{array,object}` and `v18-14-{manifest-property-order,attempts-out-of-order}`), `tests/fixtures/controls/**`, `tests/approved/{COVERAGE.json,COVERAGE_BINDINGS.json,RECIPE_FINGERPRINTS.json,namespace_bindings.json,FINGERPRINTS.sha256}`, `tests/mutants/harness/{M01..M04.patch,map.json}`, `tests/mutants/{go,rust}/.gitkeep`, `docs/learning/m1a-notes.md`, and `docs/reviews/m1-impl/{INDEPENDENCE.md,M1_EVIDENCE.md,GATE_A.md,RESOURCE_SUPERVISION_INVENTORY.md,M1_GATE_A_REMEDIATION_RESOLUTION.md,M1_GATE_A_REMEDIATION_R2_RESOLUTION.md,M1_GATE_A_REMEDIATION_R3_RESOLUTION.md,M1_GATE_A_REMEDIATION_R4_RESOLUTION.md}`.
- **Golden v1 files:** untouched (hashes re-verified unchanged).

## 3. Sandbox and refused/canceled commands

- **Never requested outside-sandbox execution or network access.**
- `ps` is blocked in this sandbox (as noted in Brief §B5); resident memory monitoring uses Python `ctypes` with `/usr/lib/libproc.dylib` (`proc_listchildpids`, `proc_pidinfo(PROC_PIDTASKINFO)`, `proc_pidinfo(PROC_PIDTBSDINFO)`) plus `/usr/bin/time -l` for recorded peaks.
- **Root cause of earlier `make test-oracle` cancellations (resolved under GA01):** during the initial M1-A candidate (`04b77c7`), `make test-oracle` returned `Tool execution was canceled` three times. Gate A remediation identified the true cause as GA01 in `tests/harness/run.py`: the resource monitor previously placed `os.getpgrp()` members into the termination set, sending `SIGTERM` to Make itself on timeout/breach tests. After separating measurement scope from owned-descendant termination scope (`e5162a0`), the exact `make test-oracle` target ran to completion with exit code `0` (`tests/reference`: 15/15 OK; `tests/harness`: 22/22 OK).

## 4. Two independent derivations and A6a/A5 ordering (§5.4, §5.5)

*Added 2026-12-31 (audit finding D-12): the commit IDs in this record belong to the clean-room repository. `M1_GATE_A_INTEGRATION_EVIDENCE.md`, "Chronological commit map", gives the matching commits in this repository.*

1. **A2 (`68a9eda`):** `tests/reference/HAND_CALCULATIONS.md` was derived with OpenSSL 4.1.1 and `bc` 7.0.3 and committed *before any Python file existed*.
2. **A3/A4 (`fa0f1de`):** `refgen.py` reproduced golden v1 bytes, all four generator vectors, and golden v2 byte-for-byte against A2.
3. **A6a (`31f677f`):** all 239 curated directories and 4 control directories (inputs, manifests, `expected.json`, `case.json`) were generated from the Spec and committed *before `oracle.py` existed*.
4. **A5/A6b (`0957865`):** on its first run against 200 committed evaluator cases (both goldens, 196 curated cases, and `V01-09`/`V01-10` evaluator-alone controls), `oracle.py` passed 194 and failed 6 — all due to one bug in `oracle.py`'s normal-profile grid validator (`UINT_STR_RE` rejected zero-padded `node-0001`). Per §5.5 and Spec §1, `oracle.py` was fixed; rerun passed 200/200.
5. **Gate A Remediation Round 1 (GA01–GA08, `XIA-146`):** executed in this same isolated clean-room workspace using only the owner's sanitized remediation dispositions, the approved clean-room inputs, and independently derived normative expectations. The full Codex audit report was **not** opened; the main repository, Linear, and prior agent sessions were **not** accessed; no earlier review-proposed golden v2 values were used. Original candidate `04b77c7` and provisional root `6d996ed2dba8ea4c4ffe84d154135cc701594077f8351e93cd57e69b1907e127` were preserved intact in Git history. Four new curated regression fixtures (`v18-ga02-disposition-array`, `v18-ga02-disposition-object`, `v18-14-manifest-property-order`, `v18-14-attempts-out-of-order`) were added without altering golden v1, golden v2, or any existing curated expected result.
6. **Gate A Targeted Remediation Round 2 (GA04-R2, GA05-R2, GA06-R2, `XIA-146`):** executed regression-first against `ba35459` (root `797d8356373448f9ad1c5e09ce5edb4cd117c24544ab04da4e6c168e64bb8f36`) using only the owner's sanitized Round 2 dispositions and approved clean-room inputs. Full Codex audit reports, main repository, Linear, network, and prior sessions were **not** accessed. Closed dispositions (GA01, GA02, GA03, GA07, GA08) were not reopened. Historical candidates `04b77c7` and `ba35459` remain intact in Git history.
7. **Gate A Targeted Remediation Round 3 (GA04-R3a, GA04-R3b, GA04-R3c, `XIA-146`):** executed regression-first against `7fae92c` (root `cc3fa8385f2acc53c6cec18a1242434369ba0671d18ab4c16ee13f75d3b05867`) using only the owner's sanitized Round 3 dispositions and approved clean-room inputs. Seven closed dispositions (GA01, GA02, GA03, GA05, GA06, GA07, GA08) were not reopened. Historical candidates `04b77c7`, `ba35459`, and `7fae92c` remain intact in Git history.
8. **Gate A Resource Supervision Boundary Closure Round 4 (GA04-R4a/b/c + `RESOURCE_SUPERVISION_INVENTORY.md`, `XIA-146`):** executed regression-first against `8545189` (root `f264146f1273569d834601661a9e9107fac34d80cde3120abb52d47084929f24`) under the owner's learning-project simplicity scope clarification. Previously closed dispositions (GA01, GA02, GA03, GA05, GA06, GA07, GA08, GA04-R3c) were not reopened. All historical candidates remain intact in Git history.

## 5. Honest limit (§5.3)

Both this session and future production/audit sessions run on one Mac under one user account. These rules and records are **procedural separation, not technical isolation**. A fresh session is not cryptographic or OS-level proof of independence. The independent Codex Gate A closure audit and owner approval remain required.
