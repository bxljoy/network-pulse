-- Window metrics of one dataset, exactly as M1 defines them (section 7.3).
--
-- Order matters. Conflicts are found over the whole dataset first. If one exists, or if
-- any version lies outside the requested range, the query fails instead of returning
-- numbers that only look complete.
WITH
canonical AS (                              -- whole dataset, no window filter
  SELECT event_id,
         uniqExact(payload_hash) AS versions,
         min(toUnixTimestamp64Micro(interval_start)) AS lo,
         max(toUnixTimestamp64Micro(interval_start)) AS hi,
         any(bytes_delta) AS bytes, any(packets_sent) AS sent,
         any(packets_lost) AS lost, any(latency_us) AS latency
  FROM observations
  WHERE dataset_id = {dataset:String}
  GROUP BY event_id),
guard AS (
  SELECT throwIf(countIf(versions > 1) > 0, 'dataset is conflicted')
       + throwIf(countIf(lo < {start_us:Int64} OR hi >= {end_us:Int64}) > 0, 'observation out of range') AS failed
  FROM canonical),
buckets AS (
  SELECT intDiv(lo - {start_us:Int64}, {window_us:Int64}) AS bucket,
         count() AS n_observations,
         sum(toInt128(bytes)) AS bytes_sum,
         sum(toInt128(sent)) AS sent_sum,
         sum(toInt128(lost)) AS lost_sum,
         sum(toInt128(ifNull(latency, 0))) AS latency_sum,
         arraySort(groupArray(latency)) AS samples        -- groupArray skips nulls
  FROM canonical GROUP BY bucket)
SELECT {start_us:Int64} + toInt64(n.number) * {window_us:Int64} AS window_start_us,
       n_observations AS observation_count, length(samples) AS sample_count,
       toString(buckets.bytes_sum) AS bytes_text, toString(buckets.sent_sum) AS sent_text,
       toString(buckets.lost_sum) AS lost_text, toString(buckets.latency_sum) AS latency_text,
       if(empty(samples), NULL, samples[intDiv(95 * length(samples) + 99, 100)]) AS p95,
       if(empty(samples), NULL, samples[intDiv(99 * length(samples) + 99, 100)]) AS p99
FROM numbers({windows:UInt64}) AS n
LEFT JOIN buckets ON buckets.bucket = toInt64(n.number)
WHERE (SELECT failed FROM guard) = 0
ORDER BY window_start_us
SETTINGS join_use_nulls = 0                 -- empty windows become zeros and empty arrays
