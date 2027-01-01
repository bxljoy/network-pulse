# M2 Runbook: local Kafka and ClickHouse

Synthetic data only. Ports 9092 and 8123 are open on this machine only.

## Every day

| Task | Command |
|---|---|
| Start and prepare | `make m2-up` |
| Build | `make build m2-build` |
| Memory and disk | `make m2-usage` (fails above 5 GiB) |
| Stop, keep the data | `make m2-down` |
| Start from zero | Stop the consumer, then `make m2-reset` and `build/np-ingest init-group` |
| Test everything | `make m2-test` (about 17 minutes; **resets the topic and tables**) |

The steps for a run are at the top of `docs/learning/m2-notes.md`. The consumer needs the password: `export CLICKHOUSE_PASSWORD=$(sed -n 's/^CLICKHOUSE_PASSWORD=//p' .env)`.

## Reading the log

`np-ingest run` writes one JSON object per line. Every five seconds there is a `health` line:

```bash
build/np-ingest run 2>&1 | jq -c 'select(.event == "health") | {healthy, kafka, clickhouse, lag, queue, paused, retries}'
```

| You see | It means | Do this |
|---|---|---|
| `"clickhouse":"retrying"` | ClickHouse does not answer | Start it. Nothing is lost, and the consumer catches up |
| `"paused":true` | The queue is full | Normal during an outage |
| `"kafka":"down"` | No broker | Start it. The consumer reconnects by itself |
| `commit_failed` now and then | Kafka was busy or moving partitions | Nothing. It is repeated after a second |
| `lag` stays above 0, `healthy` is true, `received` stands still | Should not happen | Restart the consumer and keep the log |

While `paused`, `lag` shows the last known end of the log. The real lag may be larger.

## When it stops by itself

Exit code 0: everything received is stored and committed. Exit code 4: read the last line. What was not committed comes again at the next start.

| Last line | Cause | Way back |
|---|---|---|
| `has no committed offset` | A new group | `build/np-ingest init-group` |
| `committed offset N, but Kafka has A to B` | Records were deleted before they were read | `make m2-reset`, `init-group`, send the files again |
| `ClickHouse error` | For example a missing table | `make m2-up` creates missing tables; then start again |
| `stopped before everything was stored` | Stopped during an outage | Start ClickHouse, then the consumer |
| `Kafka did not answer in time` | Kafka was away during the stop | Start Kafka, then the consumer |
| Exit code 4, and no line says why | The 10-second limit ended the process. Perhaps nobody read its log | Start the consumer again |

After `kill -9`, the group waits up to 10 seconds before the next consumer gets the partitions.
