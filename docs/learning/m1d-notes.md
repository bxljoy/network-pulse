# M1-D Learning Notes: Checking the Checks

**Scope:** M1-D. No new features. The question is now: *how do we know the tests are any good?*

| Tool | Question it answers |
|---|---|
| Property test | Does the rule hold for inputs nobody thought of? |
| Mutation test | Would the tests notice if the code were wrong? |
| Profile | Does it stay inside its limits, and which part uses the memory? |

## 1. Property tests

**Files:** `engine/tests/properties.rs`, `engine/tests/scan_properties.rs`

A normal test fixes one input and one answer. A property test fixes a *rule* and lets `proptest` invent the inputs. It has three parts:

1. **A strategy** builds inputs. `scenario()` makes up to 24 observations, repeats some and shuffles them.
2. **A property** must hold for all of them.
3. **Shrinking** simplifies a failing input before showing it to you.

**The strategy matters as much as the rule.** `any_count()` often picks `i64::MAX` and 2^53 + 1, because uniform random numbers almost never hit the edges. `json_like()` joins pieces such as `{"a":` and `1e`, because random bytes are almost never close to JSON.

### Consistent is not the same as correct

`prop_invariants` checks two kinds of rule:

| Kind | Example |
|---|---|
| **Relation:** two runs must agree | Another delivery order, another read size, or fine windows added up to coarse ones |
| **Model:** the answer must equal a second calculation | `model()` finds each bucket and percentile directly from the definitions |

Mutant M25 puts an observation that starts exactly on a window boundary into the window before. All three relations still hold, because both runs are wrong in the same way. Only the model catches it.

Relations are cheap and useful, but a program that is always wrong in the same way passes them. The model has a limit too: it has the same author as the code. That is why the frozen cases, written by someone else, remain the independent evidence.

### Reading a failure

With M25 applied, the test reports 8 observations and this line:

```text
proptest: Aborting shrinking after the PROPTEST_MAX_SHRINK_ITERS environment variable or ...
```

So "minimal failing input" was **not** minimal; shrinking ran out of steps. With `PROPTEST_MAX_SHRINK_ITERS=1000000` one observation is left:

```text
observed_at: ...000007,  interval_us: 1,  every counter 0,  latency_us: None
```

It starts at 7 - 1 = 6, and the windows are 2 µs wide, so 6 is the first instant of window [6, 8). That is the whole bug, in one record. **Shrink fully before you start thinking.**

**The seed.** Ours is fixed (20261231), so a failure repeats exactly. The price is that every normal run tries the same inputs. Run other seeds now and then with `PROPTEST_RNG_SEED`. A pass means "no counterexample found", never "proved".

**The saved failure.** When a property fails, `proptest` also writes `engine/tests/<test file>.regressions`. Later runs try the saved input first, whatever the seed. For a real bug, commit this file together with the fix.

## 2. Mutation testing

**Files:** `tests/mutants/`, `tests/harness/production_mutants.py`

Coverage tells you that a line *ran*. It does not tell you that a test would notice if the line were wrong. So we break the code on purpose, one small bug at a time, and see whether a test catches it. M1 has 31 such bugs: M01–M04 in the harness, the rest in the Go and Rust code.

**"The test failed" is not enough.** A mutant counts as caught only if:

1. the unmodified program gives the correct value;
2. the mutant builds and ends normally;
3. it gives exactly the wrong value written down beforehand.

| Without this rule | What would be misread |
|---|---|
| 1 | At Gate C, M19's "unmodified" run gave M18's wrong value: Cargo had reused the old binary |
| 2 | A compile error or crash would count as a caught bug |
| 3 | A failure for an unrelated reason would count too |

Predicting the value also tests *you*. If you cannot say what the bug will print, you do not understand it yet.

**A mutant needs an input where it matters.** M26 averages the loss rates instead of dividing the sums. If every observation sends the same number of packets, both methods agree. V10-03 catches it because the sizes differ: the correct answer is 1/100, the mutant says 90/1800. If a mutant survives, there are two explanations: a test is missing, or the change makes no difference to any input.

**What 31 of 31 means:** the tests notice these 31 bugs. We chose them, so it says nothing about bugs we did not think of. That is one reason for the independent audit.

## 3. Reading a profile

`make profile` runs only the parser, on hostile files, under `/usr/bin/time -l`. The number to read is `maximum resident set size`: the most physical memory the process held at once. macOS prints **bytes**; Linux tools usually print KiB.

**Calculate first, then measure.** A number alone tells you little. A number next to a prediction tells you whether you understand the program.

| Scenario | Prediction | Measured |
|---|---|---:|
| Padded 128 MiB manifest | The raw buffer: 128 MiB | 130 MiB |
| Largest legal manifest | Raw 94 + typed lists 55 + ID index 10: about 160 MiB | 162 MiB |
| 128 MiB of repeated empty keys | Raw 128 + 27 million key spans of 8 bytes, 205: 333 MiB | 337 MiB |
| 256 MiB input in one line | One 64 KiB buffer, so almost nothing | 2 MiB |

- **The last row is the best one.** The input is twice as large as the manifests, but memory stays flat because the line is hashed in pieces. Memory that does not grow with the input is the goal of streaming.
- **A gap is a question.** The plan allowed about 512 MiB for the third row, for the moment when the vector grows and both copies exist. We measured less. A likely reason is that the system can move large blocks without copying them, but we did not test that.
- **Ask whose memory it is.** At Gate C the largest case showed 473 MiB. The Gate D breakdown gave `np-eval` 245 MiB; the harness's own check needed 438 MiB. Optimizing `np-eval` from the first number would have been a mistake.
- **Know what the tool misses.** `time -l` reports one process, the largest. The harness adds up all of them, but looks only at intervals, so it can miss a short peak.

These are single runs on one Mac. They show that the limits hold. They are not a benchmark.

## 4. Before the planted defect

The auditor hides one small bug, and you find, explain, fix and test it. A method that works for any bug:

1. **Reproduce.** Get one failing case and run it alone.
2. **Shrink.** Use the smallest input that still fails.
3. **Predict.** Work out the right answer by hand from the Spec, before reading code.
4. **Locate.** Which stage first holds a wrong value: framing, record, manifest, reconciliation or aggregation?
5. **Explain.** Name the broken rule in one sentence.
6. **Test first.** Write a test that fails for that reason. Then fix the code and watch it pass.
7. **Run everything** with `make test`.

Do not start by comparing with `main`. `git diff` would show the answer and skip the exercise.

## Exercise (about 45 minutes)

Work on a clean `main`.

1. Read `tests/mutants/rust/M25.patch`. Write down which checks in `prop_invariants` will fail and which will still hold.
2. Apply it:

   ```bash
   git apply tests/mutants/rust/M25.patch
   ```

3. Run the property test alone:

   ```bash
   env RUSTUP_TOOLCHAIN=1.101.0-aarch64-apple-darwin PATH="$HOME/.rustup/toolchains/1.101.0-aarch64-apple-darwin/bin:$PATH" CARGO_TARGET_DIR="$PWD/build/cargo" PROPTEST_MAX_SHRINK_ITERS=1000000 cargo test --locked --offline --manifest-path engine/Cargo.toml --test properties
   ```

4. Explain the one remaining observation without looking at section 1.
5. Undo the change:

   ```bash
   git checkout engine/src/aggregate.rs
   ```

   The failing run also left `engine/tests/properties.regressions`. Look at it, then delete it: this bug was planted for practice.

6. Run step 3 again. It must pass.

**Why the long command?** The plan gives `cargo +1.101.0-aarch64-apple-darwin ...`. On this Mac the installed `cargo` launcher is an Intel program, and linking then fails with an `x86_64` error. Putting the toolchain's own folder first in `PATH` avoids it. The Make targets already do this.

**Questions to answer in your own words**

1. Why can a test suite with 100% line coverage still miss M25?
2. Why must the unmodified program be run before each mutant?
3. Peak memory doubles when the input doubles. Is that a bug? What would you check first?
