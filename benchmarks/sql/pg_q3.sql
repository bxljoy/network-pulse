-- Q3: region and window, whole table. The sum of a bigint is numeric, so it cannot overflow.
SELECT region, {bucket} AS bucket,
       count(*), sum(bytes_delta)::text, sum(packets_sent)::text, sum(packets_lost)::text,
       count(latency_us), coalesce(sum(latency_us), 0)::text
FROM observations
GROUP BY region, bucket
ORDER BY region, bucket
