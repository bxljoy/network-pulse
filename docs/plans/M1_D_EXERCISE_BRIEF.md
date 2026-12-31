# M1-D Owner Exercise: Brief for Planting One Defect

**Status: approved by the owner, 2026-12-31.**

**For:** Antigravity, Claude Opus 5.5, medium, in a new session. **Covers:** V17-04 and plan section 11 (M1-D.4).

**Role.** The plan says "the auditor plants one small Rust defect". Codex did the M1-D audit; the owner chose Antigravity for this task. It is a teaching task, not an audit, and gives no evidence about the quality of the code.

## 1. Your task

Hide one small Rust defect in a private copy of NetworkPulse. The owner must reproduce it from a failing case, explain the rule it breaks, fix it and add a test. **Nobody but you may learn where it is or what it is until the owner has finished.** That includes Claude Code, which wrote the production code and may read your replies.

Read first: plan section 11, `docs/learning/m1d-notes.md` section 4, and the parts of the Spec and Errata that govern the code you choose.

## 2. Launch values

- Source: `/Users/bxl/workspace/network-pulse`, `main` at `0667714174ec33a25ac2ff4ba05b79facabc2ae3`
- `APPROVED_ROOT=48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1`
- Your workspace: `/Users/bxl/workspace/np-m1d-exercise`. Stop if it already exists.

| Folder or file | Use | Who reads it |
|---|---|---|
| `sealed/` | Your trial clone, logs and `ANSWER.md` | You only, until the owner has finished |
| `exercise/` | The clean copy with the defect | The owner |
| `START_HERE.md` | Instructions without any hint | The owner |

## 3. The defect

**It must:**

- be one logical mistake in one file under `engine/src/`, of about one to five changed lines;
- break a rule that the Spec, Errata or plan states clearly;
- teach something about Rust or the contract: ownership, `Option` or `Result`, checked arithmetic, types, boundaries or ordering. The plan suggests CR handling, a rank error or a missed checked operation;
- make at least one **small, frozen** evaluator case fail with a wrong result or a wrong exit code;
- look like an honest mistake, and be fixable in about one to two hours by someone who is learning Rust.

**It must not:**

- be the same as a mutant M01 to M31, or a finding of the M1-D audits (D-01 to D-12, R-01 to R-05, F-01 to F-04);
- cause a compile error, a compiler or Clippy warning, a formatting change, a hang, or a memory or disk problem;
- depend on timing or on random input;
- change a test, fixture, approved file, tool, `Makefile` or `Cargo` file;
- leave a hint: no comment, odd name, or telling commit message.

## 4. Steps

1. Clone the source into `sealed/trial` with `git clone --no-local` and check out the commit above. Confirm that it is clean.
2. Run `make verify-approved`, `make lint`, `make build`, `make test` and `make verify GATE=D` there. All must pass before you change anything.
3. Make the change. Run the same commands again. `verify-approved`, `lint` and `build` must still pass, and at least one small case must fail as planned. Unit tests may fail too.
4. Undo the change and confirm that the failing case passes again. This proves that your change is the only cause.
5. Make a **new** clone in `exercise/`, from the same commit. Create the branch `exercise/m1d`, apply the change, and commit it there with the message `chore: exercise baseline`. Remove the Git remote, so that nothing can be pushed by accident. Leave no build output, logs or patch files.
6. Write `sealed/ANSWER.md`: the file and line, the diff, the broken rule with its clause, the Rust idea it teaches, every failing case and test, a good fix, what a good new test must check, and three hints from vague to specific.
7. Write `START_HERE.md` from section 5.

Run commands one at a time, with the network denied. Large cases, mutants and the profile are not needed.

## 5. What `START_HERE.md` must contain

- **One failing case ID**, and the exact commands to build and to run that case alone, tested by you. On this Mac, direct `cargo` commands need the toolchain folder first in `PATH`; see `docs/learning/m1d-notes.md`.
- The method in `docs/learning/m1d-notes.md` section 4, and this warning: **do not compare with `main`, read the last commit's diff, open `sealed/`, or read the messages and activity of the planting thread.** Each of these shows the answer.
- What to hand in, in `exercise/OWNER_ANSWER.md`, in the owner's own words:
  1. the smallest failing input, and the right answer worked out by hand from the Spec;
  2. the broken rule, in one sentence with its clause;
  3. the type, ownership or contract idea involved;
  4. the fix, and why it is right;
  5. the new test, with proof that it fails before the fix and passes after it;
  6. the time spent.
- The final check: `make lint`, `make test` and `make verify GATE=D` all pass.
- How to ask for a hint: reply "hint" in the planting thread. The first hint is the vaguest.

Do not name the module, the rule or the kind of defect.

## 6. Rules

- `/Users/bxl/workspace/network-pulse` is read-only for you. Write only in `/Users/bxl/workspace/np-m1d-exercise`, plus the temporary and cache files that the documented commands create.
- Do not commit anywhere except in your own clones. Do not push, change GitHub or Linear, install anything, or use the network. Full access to the machine does not widen these limits.
- Do not quote or describe the implementation of `oracle.py`, `refgen.py`, `recipes.py` or `tests/reference/`.
- `AGENTS.md` says that M1 code is forbidden until sign-off. That text predates the later gate approvals, and does not stop this task.
- If a rule conflicts with a step, or a check fails before your change, stop and ask the owner. Do not mention the defect in the question.

## 7. Your reply

Reply with only this: that the exercise is ready, the path of `START_HERE.md`, the SHA-256 of `sealed/ANSWER.md`, and whether the checks in section 4 went as required. **Give no hint, and do not say what you changed.** Keep the defect out of your progress messages too.

## 8. When the owner has finished

Do nothing more until the owner says so in your thread. Then:

1. Read `exercise/OWNER_ANSWER.md` and the owner's changes. Do not edit them.
2. Undo only the fix in a new clone under `sealed/`, and confirm that the owner's test fails there and passes with the fix.
3. Rerun the final check from section 5 on a clean clone of the owner's work.
4. Write `/Users/bxl/workspace/np-m1d-exercise/M1_D_EXERCISE_REVIEW.md`: what was right, what was missing, the hints used, the results of the checks, and the content of `ANSWER.md`.

The exercise branch is never merged, because `main` does not have the defect. Whether the new test is worth adding to `main` is a separate decision. The owner alone accepts the exercise and Gate D.
