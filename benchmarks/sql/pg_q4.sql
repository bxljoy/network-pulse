-- Q4: Q3 with exact p95 and p99. percentile_disc is M1's nearest rank and skips nulls.
SELECT region, bucket, observations, bytes, sent, lost, samples, latency,
       ranks[1] AS p95, ranks[2] AS p99
FROM (
  SELECT region, {bucket} AS bucket,
         count(*) AS observations, sum(bytes_delta)::text AS bytes,
         sum(packets_sent)::text AS sent, sum(packets_lost)::text AS lost,
         count(latency_us) AS samples, coalesce(sum(latency_us), 0)::text AS latency,
         percentile_disc(ARRAY[0.95, 0.99]) WITHIN GROUP (ORDER BY latency_us) AS ranks
  FROM observations
  GROUP BY region, bucket) AS windows
ORDER BY region, bucket
