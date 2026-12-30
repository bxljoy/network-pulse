# M1-A Learning Notes — Independent Reference, Harness, and Fixtures

**Audience:** Owner learning systems verification, clean-room testing, and deterministic telemetry evaluation.
**Scope:** M1-A only (before any Go or Rust production code exists).

## 1. Why write the oracle and fixtures before production code?

If you write production code first and generate test expectations from it, bugs in your code become "expected behavior" in your tests. In M1-A we build the specification side in three independent layers:

1. **Hand derivation (`HAND_CALCULATIONS.md`, A2):** computed with `openssl dgst -sha256` and `bc` before any Python code existed.
2. **Reference generator and oracle (`refgen.py`, `oracle.py`, A3/A5):** separate clean-room Python programs written directly from the Spec, VPlan, and Errata.
3. **Curated fixtures and expected results (A6a):** committed *before* `oracle.py` existed, then cross-checked against `oracle.py` in A6b.

When `oracle.py` first ran against all 200 committed cases, 194 passed and 6 failed — all from one bug in `oracle.py` (it rejected `node-0001` because it applied the canonical-integer no-leading-zero regex to the zero-padded node suffix). That is exactly how independent cross-checking catches mistakes early.

## 2. Snapshot certification vs independent fixture acceptance

A program outputting `"certified": true` only proves the input file matches the **manifest handed to it**. An attacker (or accidental rewrite) can change a measurement, recompute the hashes, and produce a perfectly self-consistent pair (`V01-09` `pair-replaced`).

That is why the harness enforces three checks *outside* the evaluator:

- **Approval root (`APPROVAL_ROOT`):** SHA-256 of `tests/approved/FINGERPRINTS.sha256`, supplied externally (no default in the repo). Editing both a fixture and the fingerprint table still fails `APPROVAL_ROOT` (`V01-12`).
- **Fingerprint pinning (`FINGERPRINT`):** every committed file is hashed, and any *unlisted* file under `tests/fixtures/` or `tests/approved/` fails preflight (`V01-15`). Plain `shasum -c` misses unlisted files, which is why it is only a diagnostic.
- **Namespace binding (`NAMESPACE_BINDING`):** normal-profile datasets tie a `dataset_id` to one exact config tuple in `namespace_bindings.json`. Reusing `golden-gen-v1` with seed `43` fails `NAMESPACE_BINDING` even though its own hashes match (`V01-10`).

## 3. Binary framing and the CR hold-back rule

Never use text-mode universal newlines when hashing wire records. The Spec splits strictly on `0x0A` (LF) and drops at most **one** immediately preceding `0x0D` (CR). If a record ends with `0x0D` at EOF without LF, that CR stays part of the record content and is both counted and hashed.

To handle a `\r\n` pair split right across a 64 KiB read chunk boundary, `oracle.py` keeps a 1-byte `held_cr` state flag: it does not count or hash `\r` until it sees what follows.
- `\r` followed by `\n` -> drop the held `\r` and finish the line.
- `\r` followed by `\r` -> flush the first `\r` as content, hold the second (`V04-08`).
- `\r` followed by EOF -> flush the `\r` as content (`V04-06`: 65536 bytes + `\r` at EOF becomes 65537 -> `LINE_TOO_LARGE`).

## 4. Phase ordering and PI-1 (E01)

When a manifest has two defects, the *first* failing phase decides `run_error_reason`:
1. Raw byte cap (`128 MiB`) before parsing (`RESOURCE_LIMIT`, null manifest hash).
2. Inline byte-order JSON/UTF-8/depth scan (`depth 33` -> `RESOURCE_LIMIT`; earlier syntax/surrogate fault -> `MANIFEST_INVALID`). Checking duplicate decoded keys happens **after** this scan so a depth-33 fault later in the file still beats an earlier duplicate key.
3. Object root, then lengths of recognized `expected_logical` / `expected_attempts` arrays (even if element 0 is malformed or a sibling has the wrong type).
4. Single-value shape/bounds (`4a`), window range/order/alignment (`4b`), window count (`4c`, `RESOURCE_LIMIT`), and cross-field rules (`4d`, `MANIFEST_INVALID`).

Notice why **4a vs 4d (PI-1)** matters: `packets_sent` and `packets_lost` are each checked individually in `4a`, while `packets_lost <= packets_sent` relates two fields so it lives in `4d`. When the same manifest also has `100,001` aligned windows, `4c` catches the window cap first (`RESOURCE_LIMIT`, `E01-02`).

## 5. Exact integers and strict JSON parsing in Python

Three Python traps we avoided:
- `json.loads` silently accepts `NaN`, `Infinity`, lone surrogates, and duplicate keys (keeping the last). Both `oracle.py` and `compare.py` use byte-level strict scanners.
- Python treats `True == 1` as `True`, so `compare.py` checks `type(a) is type(b)` at every level (`M04` flips this to plain `==` to prove the harness catches it).
- Python refuses `int()` on >4,300-digit strings by default, so we compare digit counts before calling `int()` (`V03-35` has a 5,000-digit integer).

## 6. Physical attempts vs canonical observations

- Physical attempts count every line in the file (`valid + duplicate + conflict + invalid = total`).
- Canonical observations exist only for **non-conflicting** valid event IDs. An equivalent duplicate (`X, X`) yields 2 attempts (`VALID`, `DUPLICATE`) and 1 canonical observation (`OK0`). A conflict (`X, X, Y`) yields 3 attempts (all `CONFLICT`), 0 canonical observations, and `CON2` regardless of order or accompanying mismatches.
- A planned `INVALID` row (`V06-02`, `V08-01`) does *not* prevent `complete` / `certified=true` when the exact rejection reason matches.

## 7. Mutation testing proves the tests actually catch bugs

Passing tests alone can be misleading if a check is never exercised. Mutants `M01–M04` deliberately break the harness in scratch copies:
- `M01` skips case fingerprint check -> `V01-09` flips from `rejected:FINGERPRINT` to `accepted`.
- `M02` skips namespace check -> `V01-10` flips from `rejected:NAMESPACE_BINDING` to `accepted`.
- `M03` skips approval root check -> `V01-12` flips from `rejected:APPROVAL_ROOT` to `accepted`.
- `M04` replaces strict typed equality with `==` -> `true_for_1` flips from `rejected:RESULT_MISMATCH` to `accepted`.

A mutant only counts as **caught** if it compiles, runs normally, and produces the exact predicted wrong outcome — crashes and timeouts never count.

## 8. Resource monitoring on macOS

Inside the sandbox `ps` is blocked, so `run.py` combines two mechanisms:
- `ctypes` calls into `/usr/lib/libproc.dylib` (`proc_listchildpids` recursively + `proc_pidinfo(PROC_PIDTASKINFO)` / `PROC_PIDTBSDINFO`) to sum RSS strictly across the harness and its verified live descendants every ~20 ms (stopping owned child sessions if combined RSS exceeds 4 GiB or logical scratch exceeds 2 GiB).
- `/usr/bin/time -l` (with program stderr separated into its own capped file) records macOS `maximum resident set size` in bytes and wall time.

## 9. Lessons from Gate A Remediation (GA01–GA08)

1. **Separate measurement scope from termination scope (GA01):** Putting `os.getpgrp()` in the termination set killed the caller (`make`) during timeout/breach tests. That was the real root cause of the earlier `make test-oracle` cancellations. Terminate only owned child sessions (`start_new_session=True`) and verified descendants matched by start time.
2. **Validate scalar type before membership checks (GA02):** Checking `disp not in DISPOSITIONS` when `disp` is a `list` or `dict` raises `TypeError: unhashable type` in Python. Always check `isinstance(val, str)` before hashing or set membership.
3. **Unbuffered streaming reads prevent waiting for EOF (GA03):** Python's `BufferedReader.read(65536)` can block on pipes/FIFOs waiting to fill the buffer even after a definitive excess byte arrives. Open with `buffering=0` (`io.FileIO`) and cap each read to `min(65536, (max_bytes - total) + 1)` (and `1` byte once the record cap is reached).
4. **Supervise every phase and fail visibly on missing measurements (GA04):** Resource accounting covers `preflight`, `recipe_build`, `fingerprint`, `setup_copy` (V01-12), `subject`, `compare`, `control`, `control_compare`, `evaluator_alone`, `evaluator_alone_compare`, and `mutants.py` (`preflight`, `mutant_setup`, `mutant_patch`, `mutant_compile`, `run1`–`run4`, `clean_rerun`), tracking all live scratch roots (`build/` + `scratch_root`) together. Polling remains best-effort (brief spikes can slip between polls; shared pages can double-count).
5. **Coverage checkers must resolve real targets, slots, and verdicts (GA05):** Checking only ID existence misses broken references, wrong label slots, and wrong expected verdicts. Splitting `V18-14` ensures manifest property-order/whitespace invariance and out-of-order `expected_attempts` are both tested independently.
6. **Negative tests must prove the failure actually happened (GA06):** Failed-stdout stubs must exit 4 *only* after observing `BrokenPipeError`/`EPIPE`, and `midway_pipe` must verify that the reader received at least `midway_read_bytes` and that the partial JSON prefix is rejected as `RESULT_SYNTAX`.
7. **Spy real entry points and derive leak markers from actual inputs (GA07):** Unit tests that call helper functions directly or check hardcoded markers not present in the input can miss bugs in CLI wiring or stderr sanitization.
8. **Document reference scope honestly (GA08):** `tests/reference/refgen.py` assumes callers supply fresh output paths (`os.replace`); Go `np-gen`'s no-overwrite and publication-cleanup semantics remain Gate B production verification requirements.

## 10. Lessons from Targeted Remediation Rounds 2 & 3

1. **A background sampler cannot cancel arbitrary Python callbacks (GA04-R3a):** Recording peaks from a daemon thread still lets an over-budget callback run to completion. Reusing the established `start_new_session=True` child-process supervisor (`run_monitored_command`) with pre-launch budget checks blocks entry when already over budget and terminates breaches promptly (`4.09 s` → `0.38 s`).
2. **Distinguish `errno=ESRCH` from live metadata failures (GA04-R3b):** On macOS arm64, `os.kill(zombie, 0)` succeeds for unreaped zombies whereas `libproc` with `use_errno=True` returns `ret=0, errno=ESRCH`. Treat only confirmed non-self `ESRCH` as exited; raise `MeasurementError` on any live metadata or RSS lookup failure, and never send individual kill signals to unverified PIDs.
3. **Preserve exact failure classifications in shell wrappers (GA04-R3c):** Writing `guarded_cmd || { echo "rejected:FINGERPRINT"; exit 1; }` overwrites `RESOURCE_BUDGET` or `SETUP` failures (`exit 4`). Check the exact exit code so only genuine `shasum -c` failures (`rc == 1`) emit `rejected:FINGERPRINT`.
4. **Semantic coverage validation needs authoritative bindings plus wire-byte checks (GA05-R2):** Target existence and matching verdict strings alone let confusable labels (`bom` vs `utf16`) or variants (`property-order-whitespace` vs `attempts-out-of-order`) swap silently. Pinning `COVERAGE_BINDINGS.json` and asserting raw fixture bytes closes that gap.
5. **Correlate closed-pipe test evidence per invocation (GA06-R2):** Pairing open/closed execution of the same pinned Gate A stub with a fresh nonce-matched write-error file proves the `EPIPE`/`BrokenPipeError` branch actually fired without instrumenting production Go/Rust code.
