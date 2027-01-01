-- One row per event of the whole dataset, over all runs and without a time filter.
-- More than one payload hash means a conflict.
SELECT event_id,
       arraySort(groupUniqArray(payload_hash)) AS payload_hashes,
       min(toUnixTimestamp64Micro(interval_start)) AS lo,
       max(toUnixTimestamp64Micro(interval_start)) AS hi
FROM observations
WHERE dataset_id = {dataset:String}
GROUP BY event_id
ORDER BY event_id
