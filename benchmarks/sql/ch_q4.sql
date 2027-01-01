-- Q4: Q3 with exact p95 and p99, M1's nearest rank on a sorted array (as in M2).
SELECT toString(region), bucket, observations, bytes, sent, lost, toInt64(length(sorted)), latency,
       if(empty(sorted), NULL, sorted[intDiv(95 * length(sorted) + 99, 100)]) AS p95,
       if(empty(sorted), NULL, sorted[intDiv(99 * length(sorted) + 99, 100)]) AS p99
FROM (
  SELECT region,
         fromUnixTimestamp64Micro(intDiv(toUnixTimestamp64Micro(interval_start), {window:Int64}) * {window:Int64}) AS bucket,
         toInt64(count()) AS observations, toString(sum(toInt128(bytes_delta))) AS bytes,
         toString(sum(toInt128(packets_sent))) AS sent, toString(sum(toInt128(packets_lost))) AS lost,
         toString(sum(toInt128(ifNull(latency_us, 0)))) AS latency,
         arraySort(groupArray(latency_us)) AS sorted        -- groupArray skips nulls
  FROM {source}
  GROUP BY region, bucket)
ORDER BY region, bucket
