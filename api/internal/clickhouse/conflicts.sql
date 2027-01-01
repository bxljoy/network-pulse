-- Which events of a dataset have more than one content. Asked only after another query has
-- failed because of them. Always one row.
SELECT toString(count()) AS dataset_observations,
       toString(countIf(versions > 1)) AS conflicting,
       arraySlice(arraySort(groupArrayIf(event_id, versions > 1)), 1, 100) AS event_ids,
       toString(max(observed)) AS newest_observed_us,
       toString(max(arrived)) AS newest_broker_ms
FROM (
  SELECT event_id, uniqExact(payload_hash) AS versions,
         max(toUnixTimestamp64Micro(observed_at)) AS observed,
         max(toUnixTimestamp64Milli(broker_time)) AS arrived
  FROM observations
  WHERE dataset_id = {dataset:String}
  GROUP BY event_id)
