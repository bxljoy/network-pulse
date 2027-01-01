-- Window metrics for the API. Based on infra/clickhouse/metrics.sql (M2), which judges a
-- whole manifest. This one answers a question about a part of a dataset. The order matters:
--
--   1. one row per event, over the whole dataset, without any filter
--   2. fail if any event has two contents, so that no filter can hide a conflict
--   3. only then the filters and the time range
--   4. only then the window number: intDiv rounds toward zero, so an event just before the
--      start would otherwise fall into the first window
WITH
canonical AS (
  SELECT event_id,
         uniqExact(payload_hash) AS versions,
         any(toUnixTimestamp64Micro(interval_start)) AS at,
         any(node_id) AS node, any(region) AS reg, any(network_domain) AS dom,
         any(bytes_delta) AS bytes, any(packets_sent) AS sent,
         any(packets_lost) AS lost, any(latency_us) AS latency,
         max(toUnixTimestamp64Micro(observed_at)) AS observed,
         max(toUnixTimestamp64Milli(broker_time)) AS arrived
  FROM observations
  WHERE dataset_id = {dataset:String}
  GROUP BY event_id),
chosen AS (
  SELECT *, at >= {start_us:Int64} AND at < {end_us:Int64} AS in_range
  FROM canonical
  WHERE ({node:String} = '' OR node = {node:String})
    AND ({region:String} = '' OR reg = {region:String})
    AND ({domain:String} = '' OR dom = {domain:String})),
summary AS (                                -- always one row
  SELECT throwIf(countIf(versions > 1) > 0, 'dataset is conflicted') AS failed,
         count() AS total,
         max(observed) AS newest_observed,
         max(arrived) AS newest_arrived
  FROM canonical),
outside AS (SELECT countIf(NOT in_range) AS n_outside FROM chosen),
buckets AS (
  SELECT intDiv(at - {start_us:Int64}, {window_us:Int64}) AS bucket,
         count() AS n_observations,
         sum(toInt128(bytes)) AS bytes_sum,
         sum(toInt128(sent)) AS sent_sum,
         sum(toInt128(lost)) AS lost_sum,
         sum(toInt128(ifNull(latency, 0))) AS latency_sum,
         arraySort(groupArray(latency)) AS samples        -- groupArray skips nulls
  FROM chosen WHERE in_range GROUP BY bucket)
SELECT toString({start_us:Int64} + toInt64(n.number) * {window_us:Int64}) AS window_start_us,
       toString(n_observations) AS observation_count,
       toString(length(samples)) AS sample_count,
       toString(buckets.bytes_sum) AS bytes, toString(buckets.sent_sum) AS sent,
       toString(buckets.lost_sum) AS lost, toString(buckets.latency_sum) AS latency,
       if(empty(samples), NULL, toString(samples[intDiv(95 * length(samples) + 99, 100)])) AS p95,
       if(empty(samples), NULL, toString(samples[intDiv(99 * length(samples) + 99, 100)])) AS p99,
       toString(summary.total) AS dataset_observations,
       toString(outside.n_outside) AS outside_range,
       toString(summary.newest_observed) AS newest_observed_us,
       toString(summary.newest_arrived) AS newest_broker_ms
FROM numbers({windows:UInt64}) AS n
LEFT JOIN buckets ON buckets.bucket = toInt64(n.number)
CROSS JOIN summary
CROSS JOIN outside
WHERE summary.failed = 0
ORDER BY n.number
