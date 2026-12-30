# M1 Implementation Plan: Telemetry Core

**Revision:** 0.1 | **Date:** 2026-12-30 | **Tracking:** XIA-145
**Status:** DRAFT for owner review. Planning only: this document does not authorize code, oracle work, fixture generation or installs.
**Baseline:** commit `6f8dace33df54dcb4038cede5442052610baad5e`

**Contract:** `docs/specs/m1-telemetry-core-v0.4.md` (**Spec**), `docs/specs/m1-verification-plan-v0.4.md` (**VPlan**) and `docs/specs/M1_SPEC_FINAL_ERRATA.md` (**Errata**, which wins on E01–E05). If this plan disagrees with them, they win: stop and ask the owner.

## 1. What gets built

| Part | Language | Purpose |
|---|---|---|
| Reference oracle and reference generator | Python, standard library only | Independent expected answers, written first |
| Harness | Python, standard library only | Checks approved hashes, runs each case, compares results and exit codes |
| `np-gen` | Go, standard library only | Deterministic input and manifest |
| `np-engine` library and `np-eval` CLI | Rust | Validate, reconcile, aggregate |

Everything is offline and synchronous. Kafka, databases, async, containers, services and all M2+ work are out of scope.

**Order of work.** Each checkpoint ends with an owner gate:

1. **M1-A:** oracle, harness and frozen fixtures
2. **M1-B:** Go generator and Rust parser
3. **M1-C:** reconciliation and aggregation
4. **M1-D:** full verification, review and owner exercise

M1-A finishes before any production code exists. That makes oracle independence checkable from Git history, not just promised.

## 2. Decisions for the owner

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Who writes the oracle? | A different agent from the production author, in a fresh session (section 5). Codex or Antigravity for the oracle if Claude Code writes production code. |
| D2 | Install Rust 1.101.0 for Apple Silicon? | Yes, at the start of M1-B (section 3). |
| D3 | JSON parsing in Rust | A small hand-written scanner; `serde_json` only for writing results (section 7.1). |
| D4 | Plan interpretations PI-1 to PI-4 | Accept (section 12). |
| D5 | Effort of 5.5–7.5 learning days, against the 4–5 day hypothesis | Accept as a working estimate; re-estimate after M1-B (section 11). |

## 3. Tools and dependencies

Versions were checked on 2026-12-30 against official sources (section 14). Nothing has been installed.

| Item | Pin | Notes |
|---|---|---|
| Rust | 1.101.0, `aarch64-apple-darwin` | Released 2026-12-24 |
| Go | 1.27.5 | Already installed, arm64, current stable |
| Python | 3.14.11 at `/opt/homebrew/bin/python3.14` | Already installed. Homebrew can upgrade it, so evidence records the actual version. |
| `sha2` | 0.11.3 | Runtime; needs Rust 1.88 |
| `serde`, `serde_json` | 1.0.230, 1.0.157 | Runtime; result output only |
| `proptest` | 1.12.0 | Tests only |

**The current Rust install is not suitable.** It is version 1.62.0 (June 2022), an Intel build running under emulation on an Apple M3. It cannot build the pinned `sha2`, and emulation would distort resource measurements.

- After approval, run `rustup toolchain install 1.101.0-aarch64-apple-darwin --profile default`. If rustup 1.25.1 (July 2022) cannot install it, stop and ask before updating rustup.
- The Makefile exports `RUSTUP_TOOLCHAIN=1.101.0-aarch64-apple-darwin`. This selects the toolchain for this project without changing the global default.
- Do not add a `rust-toolchain.toml`. Its documented `channel` format has no host field, so on this Mac it could select the Intel build.
- `Cargo.toml` sets `edition = "2024"` and `rust-version = "1.101"`, so a plain `cargo` call with 1.62.0 fails visibly.

`Cargo.toml` uses exact versions (`=x.y.z`), and `Cargo.lock` is committed. One approved `cargo fetch --locked` needs the network; every later build uses `--locked --offline`.

**Deliberately not used:**

- `clap`, because the CLI has two flags and `clap` exits 2 on usage errors, which E05 forbids.
- `chrono`, because the timestamp grammar is one fixed shape.
- `thiserror`, because hand-written error types are part of the Rust learning goal.

## 4. File layout

```text
.gitattributes                    tests/fixtures/** -text  (no newline conversion)
Makefile                          all commands in section 10
simulator/                        Go module networkpulse/simulator
  cmd/np-gen/main.go              flags, exit codes, atomic file publishing
  internal/gen/config.go          validation, bounds, node IDs, time grid
  internal/gen/hash.go            H(field), event ID, payload hash
  internal/gen/encode.go          canonical JSONL and manifest bytes
engine/                           one Rust crate: np-engine
  Cargo.toml  Cargo.lock
  src/lib.rs                      public API; #![forbid(unsafe_code)]
  src/main.rs                     np-eval binary (thin)
  src/cli.rs                      argument parsing, exit codes
  src/limits.rs                   every cap as a named constant
  src/scan.rs                     byte-level JSON scanner
  src/time.rs                     timestamp parse, format, bounds
  src/domain.rs                   Identifier, Count, EventId and similar types
  src/digest.rs                   event ID, payload hash, file hash
  src/framing.rs                  line framing and input caps
  src/record.rs                   row validation and reason precedence
  src/manifest.rs                 E01 phases and semantic checks
  src/reconcile.rs                grouping, dispositions, status
  src/aggregate.rs                windows, sums, ranks
  src/result.rs                   normative output types
  src/error.rs                    RunError
  tests/                          integration and property tests
tests/reference/                  oracle.py, refgen.py, test_*.py, HAND_CALCULATIONS.md
tests/harness/                    run.py, compare.py, recipes.py, mutants.py, test_*.py
tests/fixtures/golden/            golden-gen-v1 (unchanged), golden-gen-v2
tests/fixtures/curated/<case>/    case.json, input.jsonl, manifest.json, expected.json
tests/approved/                   FINGERPRINTS.sha256, namespace_bindings.json
tests/mutants/                    one patch per mutant, plus map.json
docs/learning/                    M1 notes and owner exercise
docs/reviews/m1-impl/             evidence and code reviews
```

- The `contracts/` folder in the Spec's candidate layout is not needed in M1; the contract is the approved documents.
- `.gitignore` ignores any folder named `bin/`, so the CLI lives in `src/main.rs`, not `src/bin/`.
- Large cases are built by `recipes.py` in `$NP_SCRATCH`, outside the repository. Only their hashes are committed.

## 5. Oracle independence

| Rule | How it is enforced |
|---|---|
| Oracle author sees only the approved documents and golden v1 | Fresh session with an explicit reading list |
| Oracle is written before production code | M1-A freeze commit precedes the first commit under `simulator/` or `engine/` |
| No shared code | `oracle.py` imports only the Python standard library; the harness checks this |
| Hand values come first | `HAND_CALCULATIONS.md` is committed before `oracle.py` |
| Later oracle fixes stay independent | Work from a checkout of the freeze commit; owner approves; the reason is recorded |
| Expected results never change to match code | A fingerprint change needs a new owner approval |

**Excluded material:** during closure review, this Claude Code session wrote a scratch evaluator and proposed hashes for golden v2. The oracle author must not see the evaluator or this session. The proposed hashes must not be used as input or as a target; `M1_SPEC_CLOSURE_Claude_Code.md` contains them, so it is excluded from the reading list.

**Traps for the Python author:**

- `json.loads` accepts `NaN` and lone surrogates and keeps the last duplicate key, so the oracle needs its own strict scanner.
- Python refuses to convert integers above 4,300 digits by default. Compare the digit count before calling `int()`.
- Read files as bytes, never in text mode.

## 6. M1-A: reference and fixtures

| Task | Output | Done when |
|---|---|---|
| A1 | Folders, `.gitattributes`, Makefile | Golden v1 hashes unchanged |
| A2 | `HAND_CALCULATIONS.md` | VPlan §3 values, rank table, boundary and nested examples worked by hand |
| A3 | `refgen.py` | Reproduces golden v1 bytes and all four generator vectors |
| A4 | Golden v2 (E04) | See below |
| A5 | `oracle.py` | Matches golden v1, golden v2 and every hand value |
| A6 | Curated cases (section 9) | Expected result written from the Spec first, then confirmed by the oracle |
| A7 | `run.py`, `compare.py` | Self-tests reject each tampered result listed below |
| A8 | `FINGERPRINTS.sha256`, `namespace_bindings.json` | Every fixture and recipe output listed |
| **Gate A** | **Owner approves the freeze commit** | **No production code before this** |

**Golden v2 (E04):** namespace `golden-gen-v2`, seed 42, 2 nodes × 3 observations, 10-second interval, base `2026-01-01T12:00:00.000000Z`, `region-1`/`core`, 20-second windows over [12:00:00, 12:00:40). Confirm that it has null and non-null samples, and that sorted ID order differs from delivery order. Compute it with `refgen.py`, then recompute every hash and generator integer with OpenSSL and `bc`. Record both sets before the owner approves it.

**Harness behavior:** for each case, in this order:

1. Check input and manifest against `FINGERPRINTS.sha256`. Fail if they differ, even if `np-eval` certifies.
2. For normal profiles, compare the namespace tuple with `namespace_bindings.json`.
3. Run `np-eval`; capture stdout, stderr and exit code.
4. Parse stdout strictly: one object, no duplicate keys, no floats.
5. Compare keys, types, values, array order and exit code with `expected.json`.

**Harness self-tests** must reject: a number where a string is required, an unsorted array, an extra key, a missing key, a wrong exit code, truncated JSON, a crash, and a jointly replaced input and manifest.

## 7. M1-B: generator and parser

### 7.1 Why a hand-written scanner

The approved contract needs behavior that a general JSON library does not offer directly:

- Nesting limit of 32. `serde_json` uses 128.
- First fault in byte order decides between depth and syntax (E01 step 2).
- Decoded duplicate keys at any depth, reported after syntax.
- Exact number text, so `1.0`, `-0` and 400-digit integers get the right reason.

The scanner is also good Rust practice: slices, lifetimes, enums and `Result`. `serde_json` is still used in tests to cross-check which documents are valid JSON.

**Do not build a full JSON tree for the manifest.** A 128 MiB manifest filled with a tiny repeated value such as `0,` holds about 67 million values. At a typical 32 bytes per tree node that is about 2 GiB before vector growth, which puts the 4 GiB limit at risk. Instead, walk the same bytes several times:

| Pass | E01 step | Work |
|---|---|---|
| 1 | 2 | Syntax, UTF-8 and depth in byte order; no allocation per value |
| 2 | 2 | Duplicate decoded keys |
| 3 | 3 | Object root, then list lengths |
| 4 | 4 | Typed decoding, schema and scalar rules, window rules, then semantic checks |

**UTF-8 trap:** do not validate the whole manifest as UTF-8 first. A depth fault at byte 100 must win over a bad UTF-8 byte at 200.

### 7.2 Tasks

| Task | Work | Main tests |
|---|---|---|
| B1 | Install toolchain and fetch crates (approved in D2) | Versions recorded |
| B2 | Go config validation, H(field), node and time grid | Four vectors; `node-9999` then `node-10000`; bounds and overflow |
| B3 | Go encoders and `np-gen` CLI | Byte-identical golden v1 and v2; two runs identical |
| B4 | Rust `scan`, `time`, `domain`, `digest` | V05 values; ID and payload vectors |
| B5 | Rust `framing` | V04 at buffer sizes 1, 7 and 65536 bytes |
| B6 | Rust `record` | Every VPlan V03 row, plus adjacent-category pairs |
| B7 | Rust `manifest` | E01 controls (a)–(e); V18 cases |
| B8 | `np-eval` CLI | Usage errors exit 4 with empty stdout |
| **Gate B** | Re-estimate remaining effort; first memory measurement | Owner confirms before M1-C |

**Details that are easy to get wrong:**

- **CR handling:** hold back one CR until the next byte is known. Drop it only if LF follows; otherwise it counts toward length and hash.
- **Long lines:** keep hashing after 65,536 bytes without storing the rest.
- **Input caps:** stop on the first byte past 256 MiB, or the first byte of record 100,001. Set `input_sha256` to null in both cases.
- **Huge integers:** compare digit count, then digits. Never convert first.
- **Go JSON:** write strings and numbers directly rather than with `encoding/json`, so key order and bytes are explicit.

### 7.3 Command lines

```text
np-gen  --dataset-id ID --seed N (--base-time TS | --base-now)
        --node-count N --observations-per-node N --interval-us N
        --region ID --network-domain ID
        --window-us N --window-start TS --window-end TS
        --out-input PATH --out-manifest PATH

np-eval --manifest PATH --input PATH
```

| Exit | `np-eval` | `np-gen` |
|---:|---|---|
| 0 | complete | both files written |
| 2 | conflicted | not used |
| 3 | incomplete | not used |
| 4 | run_error, usage error or output failure | any failure |

- `np-eval` usage errors print a short message to stderr and nothing to stdout (E05).
- Go's `flag` package exits 2 by default. Use `flag.ContinueOnError` and map failures to 4.
- `np-gen` refuses to overwrite files. It validates everything, writes temporary files, then renames both. If the second rename fails, it removes the first output.
- `--base-now` prints the resolved base to stderr. Replaying with `--base-time` must give identical bytes. Tests inject a fixed clock.

## 8. M1-C: reconciliation and aggregation

| Task | Work | Main tests |
|---|---|---|
| C1 | Group valid attempts by ID across the whole file; assign dispositions | V02, V06, E02 |
| C2 | Compare attempts and logical sets in both directions | V07 |
| C3 | Status priority and certification | V08 table, V13 |
| C4 | Windows, checked i128 sums, exact ratios, nearest rank | V09–V13 |
| C5 | Normative result output | Golden v1 and v2 end to end |
| C6 | Property tests | V14 |
| C7 | Targeted mutants for C1–C5 | Section 9.2 |
| **Gate C** | All curated cases pass | Owner confirms |

**Property tests (`proptest`):**

- Reordering attempts, with a remapped manifest, keeps the same aggregates.
- Read buffer size never changes the result.
- Fine-window sums equal coarse-window sums. Coarse ratios come from summed parts, and coarse percentiles from pooled samples.
- Nearest rank matches a simple counting definition, and p99 is at least p95.
- For arbitrary bytes, the scanner never panics.

**Arithmetic:** use `checked_add` and `checked_mul` on `i128`, and set `overflow-checks = true` in the release profile. Real input cannot overflow `i128`, so a unit test starts an accumulator near its maximum and expects `ARITHMETIC_ERROR`.

## 9. Verification map

### 9.1 Requirements to cases

Every case records the V and E items it covers in `case.json`. The harness fails if any item has no case. "Recipe" means built in scratch at test time.

| Item | Cases | Expected result | Spec / files |
|---|---|---|---|
| V01 | `golden-v1`, `golden-v2`, `replay-base`, `node-10000` (recipe), `binding-altered`, `pair-replaced` | Exact bytes; harness rejects the last two even though the evaluator certifies `pair-replaced` | §1 / `simulator`, harness |
| V02 | `vectors-ds001`, `reordered-json`, `ingested-at-differs`, `payload-changed`, `timestamp-changed`, `old-id-new-tuple` | complete; DUPLICATE; DUPLICATE; conflicted; conflicted; IDENTITY_MISMATCH | §3 / `digest`, `record` |
| V03 | One case per VPlan row, plus adjacent pairs | First applicable reason | §2 / `scan`, `record` |
| V04 | `lf`, `crlf`, `no-final-lf`, `content-65536`, `content-65537`, `65536-crlf`, `65536-cr-eof`, `blank-line`, `empty-file`, `oversize-then-valid`, `lf-to-crlf-old-manifest` | Exact line hashes; last case incomplete with matching line hashes | §2 / `framing` |
| V05 | `i64-max`, `i64-max-plus-1`, `digits-400`, `lost-gt-sent`, `leap-valid`, `leap-invalid`, `second-60`, `offset-time`, `time-ends`, `interval-underflow` | Accepted at bounds; DOMAIN_RANGE or FIELD_SHAPE outside | §2 / `domain`, `time` |
| V06 + E02 | `xx-equivalent`, `x-plus-malformed`, `x-plus-malformed-wrong-reason`, `xxy`, `yxx`, `xxy-across-windows`, `two-conflicts` | 0; 0; 3; then 2 for each conflict case | §5, E02 / `reconcile` |
| V07 | `reject-swapped-for-duplicate`, `content-altered`, `extra-equivalent`, `missing-equivalent`, `logical-missing` | incomplete, exact diagnostics | §5–6 / `reconcile` |
| V08 | `all-invalid-planned`, `invalid-wrong-reason`, `conflict-planned`, `conflict-plus-missing`, `conflict-plus-hash`, `cap-after-conflict` (recipe) | VPlan status table | §5–6 / `reconcile`, `result` |
| V09 | `start-1us-before`, `start-on-boundary`, `ends-on-boundary`, `spans-boundary` | Start decides the bucket | §6 / `aggregate` |
| V10 | `weighted-loss`, `zero-sent` | 1/100; null | §6 / `aggregate` |
| V11 | `ranks-n` for n = 0, 1, 19, 20, 21, 99, 100, 101; `null-vs-zero`; `repeated-samples` | Hand-calculated ranks | §6 / `aggregate` |
| V12 | `two-max`, `three-max`, `adjacent-2p53` | Exact decimal strings | §6 / `aggregate` |
| V13 | `empty-bucket`, `empty-logical`, `expected-out-of-range`, `actual-out-of-range`, `out-of-range-conflict`, `end-2099`, `start-2000` | 0; 0; 4; 3; 2; 0; 0 | §4–6 / `manifest`, `aggregate` |
| V14 | Property tests plus `nested-fine`, `nested-coarse`, `permuted` | Same metrics; pooled percentiles | §6 / engine tests |
| V15 | Mutants in 9.2 | Each fails its named case | harness |
| V16 + E03 | See 9.3 | Row reason or run error as stated | §4, E01, E03 |
| V17 | Format, lint, build, tests, owner exercise | Evidence package | section 10 |
| V18 + E01 | Manifest cases for each rule in Spec §4; E01 controls (a)–(e) | Exact `run_error_reason` and hash nullability; input never opened | §4, E01 / `manifest` |
| E04 | `golden-v2` | Exact bytes; sort mutant fails | §4 / `simulator` |
| E05 | `usage-missing`, `usage-unknown`, `usage-duplicate` | Exit 4, empty stdout; harness rejects as a result | E05 / `cli` |

To prove the input is never opened after a manifest rejection, V18 passes an input path that does not exist: the reason must stay `MANIFEST_INVALID` or `RESOURCE_LIMIT`, not `INPUT_IO`.

### 9.2 Mutants

`mutants.py` copies the source to scratch, applies one patch, builds it and runs the named cases. A mutant counts as caught only if it **builds, runs normally and gives a wrong answer** in the named case. A compile error or crash does not count.

| Mutant | Must fail |
|---|---|
| Average the per-row loss rates | V10, V14 |
| Remove repeated samples; count null as a sample; rank off by one | V11, V14 |
| Attribute by interval end; include the bucket end | V09 |
| Last write wins; first write wins | V06 |
| Drop earlier equivalent duplicates | V06, V08 |
| Compare counts only; compare IDs only | V07 |
| Ignore invalid rows | V07, V08 |
| Wrong unit in the generator | V01 |
| Convert counts through floating point; sum in i64 | V12 |
| Skip the external fingerprint check; skip the namespace check (harness mutants) | V01 |
| Skip manifest identity and hash checks | V18 |
| Skip dataset validation; swap two reason checks | V03 |
| Include CR in the CRLF line hash | V04 |
| Skip the `expected_logical` sort | E04 golden v2 |
| Usage error exits 2 | E05 |
| Keep hashing after the attempt cap | E01 control (b) |
| Check manifest shape before list length | E01 control (a) |

Afterwards, rerun the full suite on the unmodified source to prove a clean baseline.

### 9.3 Limits and failures (V16, E01, E03)

| Case | Built as | Expected |
|---|---|---|
| 65,537-byte row, or row depth 33, planned | Fixture recipe | Row INVALID; complete; exit 0 |
| Exactly 100,000 attempts; exactly 100,000 windows | Recipe | complete; compared with the oracle |
| 100,001 attempts | Recipe | RESOURCE_LIMIT; input hash null |
| Input of exactly 256 MiB; of 256 MiB + 1 byte with no newline | Sparse file: one oversized row | Row LINE_TOO_LARGE with a full input hash; RESOURCE_LIMIT with a null input hash |
| Manifest at 128 MiB; at 128 MiB + 1 | Valid manifest padded with spaces | Accepted; RESOURCE_LIMIT with null hashes |
| 100,001 list items; 100,001 windows | Recipe | RESOURCE_LIMIT; manifest hash present |
| Manifest depth 33 before, and after, a syntax fault | Small fixture | RESOURCE_LIMIT; MANIFEST_INVALID |
| Manifest or input missing | Path that does not exist | MANIFEST_IO; INPUT_IO |
| Read failure partway through | Unit test with a failing reader | INPUT_IO; input hash null |
| Output failure | stdout is a pipe whose read end is already closed | Exit 4; harness rejects |

**Output failure trap:** macOS has no `/dev/full`, and closing stdout (`>&-`) proves nothing: Rust reopens it as `/dev/null` and also treats a bad stdout descriptor as success. Use a closed pipe, and handle errors from both `write_all` and `flush`. Never use `println!`, which panics on failure.

## 10. Commands and evidence

| Command | Runs | Success |
|---|---|---|
| `make verify-approved` | `shasum -a 256 -c tests/approved/FINGERPRINTS.sha256` | All OK |
| `make lint` | `gofmt -l`, `go vet ./...`, `cargo fmt --check`, `cargo clippy --locked --offline --all-targets -- -D warnings` | No output from `gofmt`; all exit 0 |
| `make test-go` | `go test ./...` in `simulator/` | Exit 0 |
| `make test-rust` | `cargo test --locked --offline` in `engine/` | Exit 0 |
| `make build` | `go build` and `cargo build --release --locked --offline`, both to `build/` | Exit 0 |
| `make test-oracle` | `python3.14 -I -m unittest discover -s tests/reference`, then the same for `tests/harness` | Exit 0 |
| `make verify` | Harness over all committed and small recipe cases | All pass; coverage complete |
| `make verify-limits` | Large cases, one at a time | All pass within budget |
| `make mutants` | Section 9.2, then the clean rerun | All caught; clean rerun passes |
| `make profile` | `/usr/bin/time -l` on the 100,000-attempt case | Peak memory recorded |

M1-A adds `/build/` to `.gitignore`; the other generated folders are already ignored.

**Resource rules:** run one process at a time. Before `verify-limits`, check for at least 8 GiB of available memory and 5 GiB of free disk; otherwise stop and report. The harness deletes each large file after use and fails if scratch passes 2 GiB or peak memory passes 4 GiB. On macOS, `/usr/bin/time -l` reports peak memory in bytes. Any size not actually run is reported as untested.

**Evidence package** (`docs/reviews/m1-impl/M1_EVIDENCE.md`): approved and actual hashes, tool and dependency versions, source commits for oracle and implementation, every command with its exit code, result hashes, time, peak memory and scratch use, mutant results, the clean rerun, limitations, and the owner exercise.

## 11. M1-D, learning and effort

| Task | Work |
|---|---|
| M1-D.1 | Full suite from a clean checkout |
| M1-D.2 | All mutants, limits and profiling |
| M1-D.3 | Independent code review by an agent that wrote neither production code nor the oracle |
| M1-D.4 | Owner exercise and learning notes |
| **Gate D** | Owner accepts M1. M2 needs its own approval. |

**Owner exercise:** the reviewer plants one small defect on a scratch branch and does not say where. The owner finds it from a failing case, explains it, fixes it and adds a test. Good candidates are CR handling, a rank error or a missed checked operation.

| Checkpoint | Rust and Go topics for `docs/learning/` |
|---|---|
| M1-A | Why an oracle must be independent; exact versus floating arithmetic |
| M1-B | Ownership, borrowing and lifetimes in the scanner; newtypes; `Option` and `Result`; Go error values compared with Rust enums |
| M1-C | Traits, iterators, checked arithmetic, exhaustive `match` for status |
| M1-D | Property tests, mutation testing, reading a profile |

**Effort, in owner learning days** (including reading, review and practice). These are judgment-based ranges, not measurements:

| M1-A | M1-B | M1-C | M1-D | Total |
|---|---|---|---|---|
| 1.5–2 | 2–2.5 | 1–1.5 | 1–1.5 | **5.5–7.5** |

This is above the Master Plan's 4–5 day hypothesis, mainly because of the fixture set and the strict parser. If time runs short, extend the schedule; do not drop P0 cases.

## 12. Plan interpretations

These fill small gaps without changing the contract. Any that the owner rejects goes back to the Spec.

| ID | Gap | Choice |
|---|---|---|
| PI-1 | A manifest where `node_count × observations_per_node` exceeds 100,000 and the window count also exceeds 100,000 | The product is a config rule in E01 step 4 and is checked before window count: `MANIFEST_INVALID`. |
| PI-2 | `np-gen` exit codes are not specified | 0 or 4 only, matching `np-eval`. |
| PI-3 | `--base-now` with explicit windows | The caller still supplies the window range. Generation fails if the resolved grid falls outside it. |
| PI-4 | Repeated CLI flags | Usage error, exit 4. |

## 13. Risks

| Risk | Response |
|---|---|
| Oracle and production share a misreading of the Spec | Hand calculations first; different authors; disagreements go to the owner |
| Large manifest exceeds the memory limit | Multi-pass design (7.1); measured at Gate B, before M1-C |
| Fixture count grows beyond the estimate | One idea per case; recipes for variants; re-estimate at Gate B |
| Mutant patches go stale | A patch that does not apply is a failure, not a skip |
| An agent misses the Errata, because `AGENTS.md` does not mention it | Every task brief names it; the owner may update `AGENTS.md` separately |
| New crate or toolchain problem | Stop and ask; never change versions silently |

## 14. Sources

- Rust 1.101.0: <https://blog.rust-lang.org/2026/12/24/Rust-1.101.0/> and <https://static.rust-lang.org/dist/channel-rust-stable.toml>
- rustup toolchain file: <https://rust-lang.github.io/rustup/overrides.html>
- Crate versions and minimum Rust versions: <https://index.crates.io/>
- Go releases: <https://go.dev/dl/>
- `serde_json` depth limit: <https://github.com/serde-rs/json/blob/v1.0.157/src/de.rs>
- `clap` usage exit code: <https://github.com/clap-rs/clap/blob/v4.6.10/clap_builder/src/util/mod.rs>
- Go `flag` exit code: <https://github.com/golang/go/blob/go1.27.5/src/flag/flag.go>
- Rust stdout and startup behavior: <https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/io/stdio.rs> and <https://github.com/rust-lang/rust/blob/1.101.0/library/std/src/sys/pal/unix/mod.rs>

These were read, not run. Local tool versions and the Python digit limit were checked on this Mac.

## 15. Next step

1. An independent reviewer checks this plan against the Spec, VPlan and Errata.
2. The owner decides D1–D5 and approves the plan.
3. M1-A starts under its own explicit authorization.
