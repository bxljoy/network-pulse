-- Q5, track B: events with two contents. Equal copies may still be there, so count hashes.
SELECT lower(hex(event_id)) AS event
FROM observations
GROUP BY event_id
HAVING uniqExact(payload_hash) > 1
ORDER BY event
