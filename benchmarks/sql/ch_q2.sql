-- Q2: one device, 24 hours, row by row.
SELECT interval_start, source_seq, bytes_delta, packets_sent, packets_lost, latency_us
FROM observations
WHERE dataset_id = {dataset:String} AND node_id = {node:String}
  AND interval_start >= fromUnixTimestamp64Micro({start:Int64}) AND interval_start < fromUnixTimestamp64Micro({end:Int64})
ORDER BY interval_start
