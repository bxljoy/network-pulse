# M0 — Threat Model & Initial Resource Policy
**Status:** Owner-approved scope direction; proposed concrete limits require confirmation on local host. No production authorization.
Assets: source code, fixtures/manifest, certification integrity, local credentials, CPU/memory/disk, learning artifacts. Trust boundaries: untrusted synthetic JSONL into generator/core; independent oracle and Git baseline; later broker/sinks, SQL/API and evaluation tool inputs. No real subscriber data, secrets, employer topology, production systems or real network access.
| Threat | Control | Verification/gate |
|---|---|---|
| Malformed/oversized input, precision errors, duplicates | exact contract, bounded parser/queues, checked sums, global conflicts, immutable snapshot | M1 negative & mutant tests |
| Forged manifest or altered output | versioned hashes, logical + attempt reconciliation, independent goldens, no trust in matching counts | M1 verify hashes/fixtures; Git baseline |
| Sensitive data or secrets in Git | synthetic only, .gitignore generated data/.env/secrets; secret scan before commits; no real user data | M0 local setup; later CI |
| Resource exhaustion | M1 max 100k attempts/256 MiB input/100k windows, 64 KiB line; default local run small, stop visibly on limit; no large fixtures committed | M1 bounds and profile |
| Unsafe local infrastructure or unauthorized access | no M1 services; later loopback-only binds, private networks, auth, least privilege read-only API/tools; bounded timeouts/queries | ADR-005/006/007 before relevant phase |
| Kafka data loss/stale certification | explicit recovery, offset and closure protocols, gap reporting, no claim of HA | M2/M3 fault tests |
| Untrusted agent instructions/data | treat telemetry/docs as data, tools allowlisted read-only, no arbitrary SQL or automatic remediation | M7 ADR/evals |

Host reported 8 cores, 24 GiB RAM, ~304 GiB available; actual free resources and Docker VM budgets unverified. Proposed M1 guard: no containers; use <=4 GiB working RSS and <=2 GiB scratch, stop/reduce workload if exceeded; confirm available capacity locally before runs. M2/M4 require explicit container allocation/CPU/disk budget and monitored limits before starting; run one database at a time for benchmarks; avoid arbitrary throughput SLA. These are conservative proposed ceilings, not measured usage. Approx. six-week horizon (25–33 learning days), re-estimate after M1 based on actual hours. Do not trade correctness for schedule.
