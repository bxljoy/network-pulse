-- Q5, track B: events with two contents. The unique key already removed equal copies, so two
-- rows for one event mean two different payload hashes.
SELECT encode(event_id, 'hex') AS event
FROM observations
GROUP BY event_id
HAVING count(*) > 1
ORDER BY event
