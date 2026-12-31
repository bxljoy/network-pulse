# M1-D Verification Evidence (M1-D.1 and M1-D.2)

**Status: GATE D APPROVED and M1 ACCEPTED by the owner, 2026-12-31**, on merged `main` `e096fca`. Its last full run was on `db19aa6`; only documents changed after that. The approval does not start M2, which needs its own approval. Section 7 lists what is deferred or accepted as a limit.

Every automated check due at Gate D first ran and passed on merged `main` `7ec3e0e`, 2026-12-31, from a clean clone without network.

**Update, 2026-12-31:** the Codex audit of this code ended with CHANGES REQUIRED. `M1_D_AUDIT_RESOLUTION.md` lists the findings, the fixes, the two follow-up checks and the new full runs. The figures below are for `7ec3e0e`, before those fixes.

| Task | State |
|---|---|
| M1-D.1 Full suite, clean and offline | Done, passed |
| M1-D.2 Mutants, limits, profile | Done, passed |
| M1-D.3 Independent audit | Closed by the owner, 2026-12-31. Audit and two follow-up checks, each CHANGES REQUIRED; every finding is now fixed, accepted by the owner or not confirmed; the last two fixes were checked only by their author |
| M1-D.4 Owner exercise | **NOT RUN / DEFERRED BY OWNER**, 2026-12-31 |
| M1-D.4 Learning sign-off | **NOT DONE / DEFERRED BY OWNER**, 2026-12-31 |

`M1_EVIDENCE.md`, the name given in plan 10.3, holds the Gate A record, so this file is separate. Read it with `M1_B_EVIDENCE.md` and `M1_C_EVIDENCE.md`.

## 1. Setup

- A fresh `git clone` from GitHub at `7ec3e0e9fd0efce4bac3a5980c3169cc58589d94`, with no build output.
- Every command ran under `sandbox-exec` with `(deny network*)`. Before the run, `curl` failed inside the sandbox and worked outside it.
- Crates came from the local Cargo cache filled at B1. Nothing was installed or downloaded.
- Host: Apple M3, 24 GiB, macOS 27.2.1. Go 1.27.5, Python 3.14.11, rustc 1.101.0 `aarch64-apple-darwin`.
- The clone had no changed or untracked files after the run.

## 2. Identity

| Item | Result |
|---|---|
| Approval root `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1` | 885 files verified |
| 11 baseline fingerprints | 11 of 11 match |
| Approved files changed since the freeze `36a96a3` | None |
| Order | Freeze 2026-12-30 23:32, first production commit `e8540b9` 2026-12-31 01:25, and the freeze is its ancestor |
| `engine/Cargo.lock` | `3129eae3518de842bfb71af95cb44763acc8839c8246dccbf92691371b88ebf3`, unchanged since B1; features and licenses are in `M1_B_EVIDENCE.md` |
| `build/np-eval` | `c0dd2d3305231447ff9eef0e9ded3b6a45c7bae1bdcecc9e524bd97ff4d7f6d4`, the same bytes as at Gate C |
| `build/np-gen` | `e1946d8681d9ec3c47e0cc63203c2f0e47536d342863b5df8e8eda4fbc0c0207` |

## 3. Commands

| Command | Exit | Time | Result |
|---|---:|---:|---|
| `make versions` | 0 | under 1 s | All pins match |
| `make verify-approved` | 0 | 1 s | 885 files |
| `make lint` | 0 | 10 s | No findings |
| `make build` | 0 | 6 s | Both programs arm64 |
| `make test` | 0 | 47 s | 15 reference, 64 harness, all Go packages, 55 Rust tests |
| `make coverage-check GATE=D` | 0 | 1 s | 402 IDs, definitions only |
| `make verify GATE=D` | 0 | 177 s | 235 of 235 small cases |
| `make verify-limits GATE=D` | 0 | 52 s | 12 of 12 large cases |
| `make mutants GATE=D` | 0 | 463 s | 31 of 31 caught; clean rerun 247 of 247 cases and 40 of 40 named tests; nothing deferred |
| `make profile` | 0 | 16 s | Section 4 |

- At least 8,778,334,208 bytes of memory were available before each command; large cases need 8,589,934,592.
- Property seed: 20261231. The mutants' observed values are those in `M1_C_EVIDENCE.md` section 3 and `M1_B_EVIDENCE.md` section 2; the runner requires exact equality.

## 4. Memory and scratch

Limits: 4 GiB memory and 2 GiB scratch, for all verification processes together. The figures are peak resident memory from `/usr/bin/time -l`, unless stated.

**`np-eval`, complete evaluation**

| Case | Peak |
|---|---:|
| V16-03: 100,000 attempts and logical entries | **245 MiB** |
| V16-08: 128 MiB manifest | 130 MiB |
| V16-05: 100,000 invalid records | 76 MiB |
| V16-14: 100,000 windows | 38 MiB |
| V16-06: 256 MiB input in one line | 2 MiB |

**Parser alone, worst inputs** (`make profile`)

| Scenario | Peak |
|---|---:|
| 128 MiB of repeated empty keys | **337 MiB** |
| 128 MiB of distinct short keys | 246 MiB |
| Largest legal manifest | 162 MiB |
| Padded manifest, 128 MiB | 130 MiB |
| 256 MiB input in one line | 2 MiB |

**Harness and totals**

| Part | Peak memory | Peak scratch |
|---|---:|---:|
| Harness namespace check on V16-03, its largest step | 438 MiB | |
| Large cases, all processes | 476 MiB | 671 MiB |
| Mutants, all processes | 1.01 GiB | 885 MiB |

Polling can miss short peaks. These are single runs on one machine, so no performance claim is made.

## 5. Not run, and limits of this evidence

- The two independent Gate A large-run checks stay **NOT RUN / OWNER RISK ACCEPTED**.
- `coverage-check` does not look for production tests. `gate_report.py`, accepted by the owner on 2026-12-31, does that.
- The rustup channel manifest's signature was not verified at B1; see `M1_B_EVIDENCE.md` section 6.
- **The production author ran this verification.** It is not the independent audit. Separation from the oracle is by procedure, not by technical isolation. I did not open `oracle.py`, `refgen.py`, `recipes.py` or `tests/reference/test_*.py`.
- CodeRabbit reviewed PR 4 and reported no findings. Its own Clippy step failed without details. It is advisory only.

## 6. For the auditor

In a new clone at `7ec3e0e`, with 8 GiB of memory available:

```bash
export APPROVED_ROOT=48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1; make mutants GATE=D
```

This runs the preflight, all mutants, and then every case and named test. Take the root from the owner's Gate A approval on Linear, not from this file. The corrections in `M1_C_EVIDENCE.md` section 4 deserve a close look.

## 7. Owner decisions at Gate D, 2026-12-31

1. **Audit: closed.** The owner accepted `M1_D_AUDIT_RESOLUTION.md`. The brief for the first audit is `docs/plans/M1_D_AUDIT_BRIEF.md`.
   *Correction, 2026-12-31: this line first named Antigravity as auditor, following the plan's original role table. The owner's D1 amendment of 2026-12-30 (XIA-146) names Codex, because Antigravity wrote the oracle and harness.*
2. **Learning: deferred.** The owner wants to finish building the project first, and then learn it from scratch. The plan places these two items at Gate D; the owner has moved them, and they do not hold it up.
   - **Owner exercise (V17-04): NOT RUN / DEFERRED BY OWNER.** A prepared exercise is ready for that time, under `docs/plans/M1_D_EXERCISE_BRIEF.md`.
   - **Review of the M1-A to M1-D learning notes: NOT DONE / DEFERRED BY OWNER.** No owner hours are logged for now.
3. **M1: accepted, and Gate D approved**, with these limits that the owner had already accepted:
   - the two independent Gate A large-run checks, **NOT RUN / OWNER RISK ACCEPTED**;
   - D-09, F-02 and F-04 in `M1_D_AUDIT_RESOLUTION.md`;
   - the last two fixes, F-01 and F-03, were checked only by their author.
