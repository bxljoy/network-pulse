# M1-B Learning Notes: Generator and Parser

**Scope:** M1-B only. The parser can accept or reject a snapshot. It cannot yet evaluate one; that is M1-C.

## The shape of the work

```text
np-gen (Go)                      np-eval (Rust)
Config -> hash -> encode         manifest bytes -> phases -> Manifest
       -> publish two files      input bytes -> lines -> rows -> (M1-C)
```

The two programs share no code. They agree only through the Spec and the frozen files. If they shared a helper, one bug could sit on both sides and never show.

## 1. Deterministic generation (Go)

**Files:** `simulator/internal/gen/hash.go`, `encode.go`

A usual random generator has state: value 500 depends on the 499 before it. Ours has none. Each value is `SHA-256(version | seed | node | seq | field name)`, reduced with `%`. So any single value can be checked by hand, and adding a field does not shift the others.

- **Why build JSON by hand?** The output must match byte for byte. `append` calls fix the field order and spacing. `encoding/json` would tie us to its choices.
- **Null is not zero.** `latencyUS` is a `*uint64`; `nil` means "no sample". Rust says the same with `Option<Count>`.
- **Rules by construction:** `lost = hash % (sent + 1)` can never give `lost > sent`, so no check is needed.

**Publishing** (`internal/publish/publish.go`) writes temporary files, then uses `os.Link`. A link fails if the target exists, so nothing is overwritten. `os.Rename` would replace it silently. Two links are not one atomic step, so only exit code 0 means the pair is complete.

## 2. Ownership and borrowing: the scanner

**File:** `engine/src/scan.rs`

The scanner does not copy. It returns *spans*: slices that point into the caller's buffer.

```rust
pub struct RawStr<'a>(&'a [u8]);
```

Read `'a` as "this value may not outlive the buffer". Nothing is checked at run time; the compiler refuses code that breaks it. In `snapshot.rs`, `read_manifest` returns a `Manifest` with no lifetime, which proves that it borrows nothing. So the 128 MiB buffer can be dropped before the input is opened.

The framer uses the same idea in the other direction. `next_record(&mut self) -> Step<'_>` lends out its line buffer. You must finish with one record before asking for the next, so one 64 KiB buffer is enough for any file.

**Try it:** in `snapshot::read_input`, push `r.content` into a `Vec` outside the loop and read the compiler error.

## 3. Types that carry proof

**Files:** `domain.rs`, `record.rs`, `manifest.rs`

`Identifier`, `Count` and `Timestamp` have private fields and checking constructors. Holding one *is* the proof that it is legal, so later code never checks again.

A row passes through several types, and each step can fail in one way only:

```text
bytes -> Document -> RawFields -> ShapedFields -> Content -> Observation
```

The order of the steps is the order of the reasons in the Spec. Compare `ManifestFault`, `RowReason` and `RunErrorReason`: they are separate types, because a bad row is a normal result while a bad manifest ends the run.

`Plan` is another example. `Valid(Hash32)` holds an ID and `Invalid(RowReason)` holds a reason. A "valid row without an ID" cannot be written down.

## 4. `Option`, `Result` and `?`

- `Option`: absent, or "not legal" when there is only one possible cause.
- `Result<T, E>`: the caller needs to know why.
- `?` returns early. `ok_or(RowReason::FieldShape)?` turns "no value" into a named reason.

In Go, forgetting `if err != nil` compiles. In Rust, the value is locked inside the `Result` until you handle the error. Go is simpler to read; Rust is harder to get wrong. `println!` is the exception to know: it panics on a closed pipe, so `main.rs` writes through a handle and checks errors.

## 5. Bounded memory

| Idea | Where |
|---|---|
| Read at most one byte past the limit | `framing.rs::fill`, `manifest.rs::read` |
| Hash a long line without storing it | `Line::content` |
| 8-byte key spans, sorted in place | `KeyScratch` in `scan.rs` |
| Check list lengths before allocating lists | `manifest.rs`, phase 3 before 4a |
| Compare the digit count before converting | `Count::from_canonical` |

The result: the worst 128 MiB manifest we could build peaks at 337 MiB, and a 256 MiB input at 2 MiB.

**CR handling** is the classic streaming trap. `\r` and `\n` can arrive in different reads, so the framer *holds* a `\r` until it sees the next byte. The `chunk_sizes` test repeats every case with reads of 1, 7 and 65,536 bytes.

## 6. Traits for injected failures

`Source` (`source.rs`) says how to open the two files. Production uses real files. Tests use a reader that fails halfway, or one that counts calls. That is how we can prove "no read after the limit" and "the input was never opened", which no output file could show.

`impl Read` and `S: Source` are resolved at compile time, so this costs nothing at run time. A Go interface value is resolved while running.

## 7. How do we know it is right?

1. **Frozen answers.** Tests compare with `expected.json`, which was written before this code existed.
2. **An independent parser.** Property tests compare the scanner with `serde_json` on generated text. Their one disagreement was `1e312`: legal JSON, but too large for the `f64` that `serde_json` uses. The scanner was right, so the test now excludes that case and says why.
3. **Mutants.** 13 deliberate bugs. Each must produce one *predicted* wrong value.

**A lesson from the mutants.** The first run gave errors for five of them. Cargo had reused a binary from an earlier copy, because copying files keeps their timestamps. A looser rule, "the test failed, so the bug was caught", would have reported success while testing the wrong program. Always check *how* a test fails.

## Reading order

1. `engine/src/domain.rs`, `time.rs`: small checked types
2. `engine/src/framing.rs`: state, borrowing, limits
3. `engine/src/record.rs`: the chain of types
4. `engine/src/scan.rs`: lifetimes and iterators
5. `engine/src/manifest.rs`: start at `parse`, which lists the phases
6. `engine/src/snapshot.rs`, `cli.rs`: how the parts connect
7. `simulator/internal/gen/encode.go`, `internal/publish/publish.go`
8. `engine/tests/runs.rs`, then `tests/mutants/rust/*.patch`

## Exercise (about one hour)

1. In `framing.rs`, change `line_feed` so that it calls `self.release_cr()`.
2. Before running anything, write down which `framing_*` tests will fail, and which will still pass.
3. Run `make test-rust` and compare. `framing_no_final_lf` still passes. Why?
4. Undo the change with `git checkout engine/src/framing.rs`.
5. Write `is_canonical_uint` again from its doc comment, without looking, as a `for` loop. Run the tests. Which version is easier to check by eye?
