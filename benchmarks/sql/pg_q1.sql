-- Q1: one hour, all devices.
SELECT count(*), sum(bytes_delta)::text, sum(packets_sent)::text, sum(packets_lost)::text,
       count(latency_us), coalesce(sum(latency_us), 0)::text
FROM observations
WHERE interval_start >= $1 AND interval_start < $2
