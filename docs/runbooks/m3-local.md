# M3 Runbook: registry and API

Synthetic data only. The API and all databases listen on this machine only. Kafka and ClickHouse are in [m2-local.md](m2-local.md); every command there works without PostgreSQL.

## Every day

| Task | Command |
|---|---|
| Start all three, migrate | `make m3-up` |
| Load or change devices | `set -a; . ./.env; set +a; build/np-registry import --file devices.json` |
| Run the API on port 8080 | `make m3-run` (Ctrl-C stops it) |
| Memory and disk | `make m2-usage` |
| Stop, keep the data | `make m2-down` |
| Test everything | `make m3-test` (about 4 minutes; **resets the topic and tables and deletes all devices**) |

`devices.json` is a list. Devices that are not in the file stay as they are:

```json
[{"node_id": "node-0001", "display_name": "Lab router 1", "region": "region-1", "network_domain": "core", "status": "active"}]
```

`status` is `active`, `maintenance` or `retired`. There is no delete: a device that leaves service becomes `retired`.

## Asking

```bash
T=$(sed -n 's/^NP_API_TOKEN=//p' .env); A="http://127.0.0.1:8080"
curl -s -H "Authorization: Bearer $T" $A/readyz
curl -s -H "Authorization: Bearer $T" "$A/v1/datasets/m3-demo/nodes?limit=2"
curl -s -H "Authorization: Bearer $T" "$A/v1/datasets/m3-demo/metrics?start=2026-01-01T00:00:00.000000Z&end=2026-01-01T01:00:00.000000Z&window_us=60000000"
```

The contract is `contracts/openapi-v1.yaml`.

## Reading `data_status`

| You see | It means | Do this |
|---|---|---|
| `caught_up`, old event times | The source is idle | Nothing |
| `behind`, and `committed` moves | The consumer is working | Ask again |
| `behind`, and `committed` stands still | The consumer is stopped or stuck. `consumer_group` is `Empty` if nobody consumes | Start it, or read its log |
| `gap` | Kafka deleted records that were never read | See "When it stops by itself" in the M2 runbook |
| `no_offset` | The group is new | `build/np-ingest init-group` |
| `invalid_offset` | The offset belongs to another log | `make m2-reset`, then `init-group` |
| `unavailable` | Kafka did not answer | Start Kafka. Stored data is still served |
| `completeness: unknown` | Always | Use `infra/reconcile.py` with the manifest |

## When something fails

| Answer | Cause | Way back |
|---|---|---|
| 401 | Token missing or wrong | See above |
| 409 `dataset_conflicted` | An event was stored with two contents | The source is wrong. The answer lists the events |
| 422 `query_too_large` | Over 2,000,000 rows read or 512 MiB. A query reads the stored rows three times, so this is reached at about 660,000 stored rows | Redelivered copies count too: a merge removes them. Otherwise this needs a new decision |
| 431, plain text | More than about 20 KiB of URL and headers | The HTTP server refuses it before the API sees it. Send less |
| 500 `internal_error` | A bug in `np-api` | Keep the log line with this `request_id`, and report it |
| 503 `busy` | Two dataset requests are already running | Ask again after a second |
| 503 `store_unavailable` | See `/readyz`. In the log, the line with the same `request_id` has ClickHouse's or PostgreSQL's error number | Start the store; the API needs no restart |
| `np-registry`: a migration file has changed | An applied file was edited | Restore it, and put the change into a new file |

**If `.env` is lost:** PostgreSQL and ClickHouse keep the old passwords in their volumes. For PostgreSQL, the volume must be created again and the device file imported again, because it reads its passwords only when the volume is new.
