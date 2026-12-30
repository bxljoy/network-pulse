# NetworkPulse Gate A R4 runtime supplement

**Outcome — blocked at the approved host-memory preflight.** The direct large suite and the mutant clean reruns remain outstanding. This supplement records runtime evidence only. The R4 implementation closure decisions remain in the previous audit.

## Candidate and scope

- Existing audit checkout under `/Users/bxl/workspace/np-m1a-audit/r4.ppDGAxHa/candidate` resolved to `d065cf19a1b2daac4f67c403dc2c9e9dc90ef3ed`, with no tracked working-tree changes.
- The SHA-256 of `tests/approved/FINGERPRINTS.sha256` matched the supplied external provisional approval root `48b9835a8132ef6fbacd2bcac98040ef00515dea130d28578e32b152d78e9db1`. All 885 listed paths matched.
- Execution used the existing network-denied audit profile and unchanged candidate thresholds, including the 8 GiB available-memory preflight. Both original repositories and the prior closure report were preserved.

## Exact command outcomes

| Command | Exit | Wall time | Result |
|---|---:|---:|---|
| `make verify-limits GATE=A` | 2 | 1.445 s | Approval preflight passed. The large-run memory preflight refused execution before any case. The failing recipe process exited 1. |
| `make mutants GATE=A` | | | Not run. The owner directed the audit to stop on the first preflight refusal. Neither clean rerun was exercised in this attempt. |

The large-run preflight reported **5,174,001,664 B available** against **8,589,934,592 B required**. The shortfall was **3,415,932,928 B** (about **3.18 GiB**). The current attempt produced no large-workload RSS, scratch peaks, case outcomes, mutant results or clean-rerun results. Earlier observations remain in the previous closure report.

Logs are under `/Users/bxl/workspace/np-m1a-audit/r4.ppDGAxHa/runtime-supplement`. Both large checks must complete before this supplement can establish runtime readiness for separately authorized integration. Gate A remains pending.
