(SELECT event_id, any(region) AS region, any(interval_start) AS interval_start, any(bytes_delta) AS bytes_delta,
        any(packets_sent) AS packets_sent, any(packets_lost) AS packets_lost, any(latency_us) AS latency_us
 FROM observations GROUP BY event_id)
