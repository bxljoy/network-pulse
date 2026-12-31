# M1-C Learning Notes: Reconciliation and Aggregation

**Scope:** M1-C. `np-eval` now gives a full result for every readable snapshot.

## The shape of the work

```text
snapshot.rs   both files -> Snapshot + Vec<Row>      (only after end of file)
reconcile.rs  rows against the plan -> Reconciliation -> Status
aggregate.rs  one observation per ID -> Vec<Bucket>  (only if complete)
evaluation.rs joins them into a Verdict
result.rs     Verdict or RunError -> JSON;  cli.rs -> exit code
```

Read them in that order. `reconcile.rs` and `aggregate.rs` are the two that matter most.

## 1. Attempt or observation?

An **attempt** is one physical line. An **observation** is one logical fact, named by its event ID. Three lines can be one observation (a retry), or no usable observation at all (a conflict).

- Attempts are counted, compared with the plan and reported one by one.
- Only observations are summed. That is why a duplicate never doubles the traffic.

When two versions of one ID differ, the program does not pick one. "Last write wins" would give a clean answer that may be wrong. Mutants M18 and M19 are exactly that shortcut.

## 2. Grouping without a hash map

**File:** `reconcile.rs`, `Groups::of`

```rust
valid.sort_unstable_by_key(|(i, o)| (o.event_id, *i));
for group in valid.chunk_by(|(_, a), (_, b)| a.event_id == b.event_id) { ... }
```

Sorting puts equal IDs next to each other, and `chunk_by` lends out each run as a slice. Because the index is part of the key, the first item in a group is the earliest delivery. The output lists must be sorted by ID anyway, so a `HashMap` would only add a second sort. In Go you would write the same with `slices.SortFunc` and a loop.

`let [(_, first), later @ ..] = group` splits a slice into its first item and the rest. It makes the empty case visible, so nothing can index out of bounds.

## 3. Exhaustive `match`

**Files:** `evaluation.rs`, `result.rs`, `cli.rs`

```rust
pub enum Verdict { Complete(Vec<Bucket>), Incomplete, Conflicted }
```

The buckets are *inside* `Complete`. "Conflicted, but with aggregates" is a contract violation, and here it cannot even be written. With a struct holding `status` and `Option<Vec<Bucket>>`, every caller would have to be careful instead.

No `match` on these enums has a `_` arm. Add a fourth verdict and the compiler lists every place that must decide what to do. Go's `switch` would compile and fall through silently.

The status order (conflict, then incomplete, then complete) is a plain `if / else if / else` in `Reconciliation::status`. A run error never reaches it: `?` has already returned.

## 4. Checked arithmetic

**File:** `aggregate.rs`

| Choice | Why |
|---|---|
| `i128` totals | Two `i64::MAX` values already overflow `i64` |
| `checked_add(...).ok_or(Overflow)?` | An overflow becomes a typed error, never a wrong total |
| Ratios as two integers | `10/100` stays exact and shows the real population |
| No floats | `f64` cannot tell 2^53 from 2^53 + 1 (M30) |

Real input cannot overflow `i128`. The test starts a `Total` just below the maximum to show that the error path works.

**Nearest rank:** `(percent * n + 99) / 100` is a ceiling written with integers. For n = 20, p95 is rank 19 and p99 is rank 20. `None` for an empty list falls out of `checked_sub(1)`.

**Why not average the averages?** Loss of 1/10 and 0/90 is 1/100, not 5%. The same holds for percentiles: you cannot combine two p95 values. You must go back to the samples.

## 5. Iterators that borrow

`aggregate` takes `impl IntoIterator<Item = &'a Content>`. The caller passes `canonical.iter().map(|o| &o.content)`: no copy, no temporary list.

`result.rs` goes further. `List` holds a closure that makes an iterator, and Serde pulls one item at a time. A result with 100,000 attempts is written without existing in memory as text.

**Collecting into `Result`:** in `aggregate`, `.map(...).collect()` turns many `Result<Bucket, _>` into one `Result<Vec<Bucket>, _>` and stops at the first error.

## 6. What the tests taught

- **An independent model.** `tests/properties.rs` computes each percentile by counting ("the smallest sample that at least 95% do not exceed"). It shares no code with `nearest_rank`, so both would need the same mistake to agree.
- **A test tool can be wrong too.** The first full mutant run reported failures on *unmodified* code. `cargo clean -p` had left the release build in place, so one mutant's binary became the next one's baseline. Requiring a correct baseline exposed it.

## Reading order and exercise

1. `Groups::of`, then `reconcile` and `status`
2. `aggregate`, `Sums`, `nearest_rank`
3. `Verdict` and `judge`, then `report` in `cli.rs`

**Exercise (optional, about 45 minutes).** Delete the body of `nearest_rank` and write it again from the Spec sentence: "nearest-rank, one-based `(p*n+99)//100`, null when n = 0". Then run:

```bash
make test-rust
```

`prop_invariants` checks it against the counting definition. Afterwards, answer in your own words: why does the function return `Result<Option<i64>, Overflow>` and not just `Option<i64>`?

The required exercise, a planted defect, belongs to M1-D.
