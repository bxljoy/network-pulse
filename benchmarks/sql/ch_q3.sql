-- Q3: region and window, whole table. An Int64 sum would wrap around silently, so Int128.
SELECT toString(region),
       fromUnixTimestamp64Micro(intDiv(toUnixTimestamp64Micro(interval_start), {window:Int64}) * {window:Int64}) AS bucket,
       toInt64(count()), toString(sum(toInt128(bytes_delta))), toString(sum(toInt128(packets_sent))),
       toString(sum(toInt128(packets_lost))), toInt64(count(latency_us)),
       toString(sum(toInt128(ifNull(latency_us, 0))))
FROM {source}
GROUP BY region, bucket
ORDER BY region, bucket
