-- Q2: one device, 24 hours, row by row.
SELECT interval_start, source_seq, bytes_delta, packets_sent, packets_lost, latency_us
FROM observations
WHERE dataset_id = $1 AND node_id = $2 AND interval_start >= $3 AND interval_start < $4
ORDER BY interval_start
