-- Q1: one hour, all devices.
SELECT toInt64(count()), toString(sum(toInt128(bytes_delta))), toString(sum(toInt128(packets_sent))),
       toString(sum(toInt128(packets_lost))), toInt64(count(latency_us)),
       toString(sum(toInt128(ifNull(latency_us, 0))))
FROM observations
WHERE interval_start >= fromUnixTimestamp64Micro({start:Int64}) AND interval_start < fromUnixTimestamp64Micro({end:Int64})
