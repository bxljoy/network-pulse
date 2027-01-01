# M3 Learning Notes: a Go API over three stores

To operate it, see `docs/runbooks/m3-local.md`. The specification is `docs/plans/M3_PROPOSAL.md`.

## Try it yourself

```bash
make build m2-build m3-up
build/np-gen --dataset-id m3-demo --seed 42 --base-time 2026-01-01T00:00:00.000000Z \
  --node-count 3 --observations-per-node 300 --interval-us 10000000 --region region-1 --network-domain core \
  --window-us 60000000 --window-start 2026-01-01T00:00:00.000000Z --window-end 2026-01-01T01:00:00.000000Z \
  --out-input build/demo.jsonl --out-manifest build/demo.json
```

Send it with `np-produce` and store it with `np-ingest`, as in the M2 notes. Then start `make m3-run` and use the `curl` lines in the runbook.

## The shape of the work

```text
np-registry   devices.json -> PostgreSQL     api/cmd/np-registry, api/internal/registry
np-api        HTTP -> answers                api/cmd/np-api
  server/       who may ask, what may be asked, how answers look
  clickhouse/   four fixed SELECTs, and when to believe an answer
  catchup/      has the consumer stored what Kafka has?
  registry/     migrations, import, reads
contract      what the answers look like      contracts/openapi-v1.yaml
```

Start with `catchup.go`. It is short, and its comments explain the most important idea. Then `metrics.sql`, `client.go` and `server.go`.

## 1. The order of two reads can be a proof

"Are we up to date?" needs two facts: where Kafka's log ends, and what the consumer has committed. They come from separate requests, so they never describe the same moment.

The order makes this harmless. Read the end first, then the commit, then the data:

```text
end = 500        everything Kafka has now
committed = 500  the consumer has stored everything before 500 (it commits only after storing)
SELECT ...       so all of it must be in this answer
```

In the other order, a commit of 500 could belong to an old log, and an end of 500 to a moment after the query. Nothing would look wrong. That is why a test checks the order itself (`TestOrderOfReads`), and not only the result.

The API then says what it knows and no more: everything Kafka had **at `sampled_from`**.

## 2. Three questions that sound like one

"Is the data fresh?" hides three questions, and each has another answer:

| Question | Who knows | In the answer |
|---|---|---|
| Is the consumer behind? | Kafka | `catch_up` |
| How recent are the events? | The rows themselves | `event_freshness` |
| Is anything missing? | Only the manifest | `completeness: unknown` |

An idle source is caught up with old events. A lost record was never in Kafka, so the consumer is caught up without it. One field called `fresh: true` would be wrong in both cases.

## 3. Not knowing has names

`committed` can be missing for several reasons: no commit yet (-1), no answer from Kafka, or an offset that belongs to another log. Go makes it easy to lose this: a missing key in a map gives 0, and 0 is a legal offset. So the code always uses the second result:

```go
offset, offsetKnown := committed[p]
```

And unknown numbers are pointers, so that they become `null` in JSON and never `0`. In Rust, `Option<i64>` would force you to decide. In Go, you have to remember.

## 4. Who owns a fact

A device moves from region A to B. Where did last month's traffic happen? In A, and the telemetry says so, because every record carries its own region. PostgreSQL knows only today's region.

A join of the two on `node_id` looks natural and would move history to B. So region filters compare with telemetry only, and an answer with both keeps them apart: `observed` and `registry`.

For the same reason an outage of PostgreSQL gives 503 and not `registry: null`. `null` is a fact: "not registered".

## 5. HTTP 200 is not success

ClickHouse starts to send rows before the query has finished. If it then runs out of memory, the status line is already on its way. `client.go` therefore believes an answer only if the error header is absent, the JSON object is closed, it has no `exception` field, the row count fits, and every window is there. One test for each way of being wrong: `TestOnlyACompleteAnswerCounts`.

## 6. Deadlines: asking and enforcing

`context.Context` only *asks* a function to stop. One that ignores it runs on. So there are two mechanisms:

- The context goes into every store call. Normally it ends the work: Go closes the connection, and ClickHouse cancels the query.
- `http.TimeoutHandler` answers after 10 seconds, whatever the handler does.

The handler may then still run in the background. Its place among the two queries comes back only when it has really ended, because `defer session.Close()` belongs to the handler and not to the answer. Otherwise a slow server would get more and more queries.

Tokio differs: dropping a future stops it at its next `await`. In Go, nobody can stop a goroutine from outside.

## 7. Small things that were surprising

- `http.Server` has **no** timeouts by default. A client that never finishes its headers holds a connection for ever. `ReadHeaderTimeout` ends that.
- A Go server notices that a client has left only after the request body was read. A fake server in a test hung for that reason.
- A mux answers unknown paths in plain text. A contract that promises `application/problem+json` must handle them itself.
- PostgreSQL's `statement_timeout` in a role is a default and not a right: the role can switch it off. What it can never do is write, because that needs a grant.
- PostgreSQL sorts text by language rules, ClickHouse by bytes. With `COLLATE "C"`, both page in the same order.
- A container that was paused counts as unhealthy for some seconds, and `docker compose up --wait` then fails at once.

## 8. Exercises, for later

Each starts from a working system. Undo the change afterwards with `git restore`.

1. **Consistency.** In `catchup.go`, read the commits before the ends. Which test fails? Then write down a sequence of events in which `caught_up` would be false.
2. **Ownership.** Let the `region` filter use the registry's region. Import a device, ask for metrics, move the device, ask again. Explain why last year's numbers changed.
3. **Migrations.** Add a column `vendor` in `0002_vendor.sql` and migrate. Then edit `0001_devices.sql` and read the error. Why is it not simply applied?
4. **Cancellation.** Fill ClickHouse with a million rows (see `Large.fill` in `tests/m3/test_queries.py`), ask with `curl` and press Ctrl-C. Find the query in `system.query_log`. Which error number does it have?
5. **Contracts.** Rename `outside_range` in `datasets.go`. Which tests fail, and which would not have?
6. **Paging.** Replace `after` with an offset. Insert a device between two pages and find the one that appears twice.
