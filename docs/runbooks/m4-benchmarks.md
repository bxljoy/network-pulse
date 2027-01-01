# M4 Runbook: storage benchmarks

What is measured and why: `docs/plans/M4_PROPOSAL.md`. What came out: `docs/reviews/m4-impl/GATE_4_EVIDENCE.md`. How to think about it: `docs/learning/m4-notes.md`.

## Before you start

- Mac on mains power, other work closed. 8 GiB of memory (for the container and `np-bench` together) and 20 GiB of disk must be available.
- **No other container may run.** Stop M2 and M3 with `make m2-down`; their volumes stay. `np-bench` refuses to start otherwise, and never stops a container that is not its own.
- `make build` once, for `np-gen` and `np-eval`.

`np-bench` creates `benchmarks/.env` with a random password on first use. Git ignores the file.

## Commands

| Command | What it does | Time |
|---|---|---|
| `make m4-dataset` | Makes all three tiers again and compares them with `benchmarks/dataset.json` | 20 s |
| `make m4-test-unit` | Unit tests, no database | 5 s |
| `make m4-check` | 71 fixtures, the 10,000 tier and 8 deliberate errors in all configurations | 1 min |
| `make m4-rehearse` | The whole measuring procedure on the small tier; keeps nothing | 6 min |
| `build/np-bench tune 100k` | Tries two alternatives for each engine and writes `benchmarks/tuning.json`. Refuses if the tier is already decided | 2 min |
| `build/np-bench measure 100k 1` | One round. Repeat with 2 and 3. Refuses if the harness has changes that are not committed | 3 min |
| `build/np-bench project` | May the 1,000,000 tier start? | 1 s |
| `build/np-bench tune 1m`, `measure 1m 1` to `3` | The same for the large tier | 10 min each |
| `make m4-crash` | SIGKILL after the last confirmation, both durability classes | 2 min |
| `make m4-chunks` | E1, three chunk sizes | 5 min |
| `make m4-lifecycle` | E2 to E5 with data that ends today. `BENCH_BASE=2026-12-25` uses a recorded base day, but the policies compare with the current time, so retention then behaves differently | 1 min |
| `make m4-report` | Writes `docs/reviews/m4-impl/M4_RESULTS.md` from `benchmarks/results/` | 1 s |
| `make m4-down` | Stops the container. The volume stays | |

Times are without waiting for memory: if less than 8 GiB is available, `np-bench` waits up to 10 minutes and then gives up.

A new run overwrites the raw file of the same name in `benchmarks/results/`. Git has the old one. A run that fails writes nothing.

## Looking around yourself

```bash
docker compose -p networkpulse-bench -f benchmarks/compose.yaml up -d --wait timescaledb
docker exec -it networkpulse-bench-timescaledb-1 psql -U postgres
```

Finished rounds drop their database, so make one of your own. Give it a name that does not start with `bench_`: `np-bench` reuses and drops those. `benchmarks/sql/` has all queries, `benchmarks/schemas.go` all tables.

## When something goes wrong

| Message | Meaning |
|---|---|
| `another container is running` | Stop it yourself if it is yours to stop |
| `another container started during the measurement` | The round is discarded. Run it again |
| `commit the harness and the choices first` | A measurement must belong to a commit |
| `row 5: got ..., want ...` | A wrong answer. Do not repeat until it goes away; find out why |
| `the kernel killed a process for memory` | The limit of 3 GiB was reached. This is a result; write it down |

## Removing it

The volumes stay until the owner has accepted M4. After that, this removes the three benchmark volumes and nothing else:

```bash
docker compose -p networkpulse-bench -f benchmarks/compose.yaml down --volumes
```

Check the project name before you press Enter. Without `-p networkpulse-bench` and this file, the command could mean the volumes of M2 and M3. The datasets in `data/bench/` can be deleted at any time; `make m4-dataset` makes them again.
