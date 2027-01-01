# M3 Implementation Review — Findings and Resolutions

**Date:** 2027-01-01 | **Reviewed commit:** `3f87f95c5acefb922a6e54fea587b5ef76829aeb` | **Fixed in:** `a453e9a`
**Reviewer:** Antigravity, `gemini-4-neon`, high effort, in a fresh read-only thread; one round, no second opinion | **Brief:** [M3_IMPL_REVIEW_BRIEF.md](M3_IMPL_REVIEW_BRIEF.md)
**Verdict:** APPROVE WITH CHANGES: no blocking, 3 important and 4 optional findings

The fingerprint of the repository was the same before and after the review. Each finding was checked before it was fixed; all seven were right.

| ID | Severity | Finding | Resolution |
|---|---|---|---|
| F1 | Important | `make m3-check-responses` ended with 0 even when a recorded answer broke the contract, because the exit code of `go test` was lost in a pipe | Fixed. A bad recording now gives exit code 2; before, it gave 0. The earlier passes were real: their saved log has no failure |
| F2 | Important | `/healthz` and `/readyz` ignored unknown parameters. The specification wants 400 | Fixed, with two tests |
| F3 | Important | The load test wrote answers to one file from four threads without a lock | Fixed with a lock |
| F4 | Optional | `np-registry import` accepted a file with only `null` as an empty list | Fixed, with a test |
| F5 | Optional | `m2-usage` would fail on a machine without any Docker volume | Fixed. Not tested: this machine has volumes |
| F6 | Optional | A test for SIGTERM depended on which of two threads finished first | Fixed |
| F7 | Optional | The contract gave no length for `registry.display_name`; a test looked at the whole URL instead of the path | Both fixed |

The reviewer also named places where a test proved less than it seemed to:

| Gap | Resolution |
|---|---|
| AC10 used databases with rights set by the test, not by `init.sh` | `TestRealDatabaseRights` checks the real database |
| The load test had no registered nodes | All 100 nodes are registered now, and the test checks it |
| AC17 never saw a failing `np-registry` | New test: a bad file, a wrong password, no server |
| No fixture was known to have more than 100 conflicts | New test with 120 |

The fixes had no second review, as the owner decided. The full regression ran again on `a453e9a`.
