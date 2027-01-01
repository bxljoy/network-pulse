-- Every attempt of one run, accepted or rejected, once per Kafka position.
--
-- GROUP BY the position removes redelivered copies. `versions` must be 1: a position with
-- two different contents, or in both tables, is an integrity error, never a duplicate.
SELECT kafka_topic, kafka_partition, kafka_offset,
       uniqExact(content) AS versions,
       any(content) AS attempt    -- (delivery_index, raw_line_sha256, reason, event_id, payload_hash)
FROM (
  SELECT kafka_topic, kafka_partition, kafka_offset,
         tuple(toNullable(delivery_index), toNullable(raw_line_sha256), '', event_id, payload_hash) AS content
  FROM observations
  WHERE dataset_id = {dataset:String} AND run_id = {run:String}
  UNION ALL
  SELECT kafka_topic, kafka_partition, kafka_offset,
         tuple(delivery_index, raw_line_sha256, toString(reason), '', '') AS content
  FROM rejects
  WHERE dataset_id = {dataset:String} AND run_id = {run:String}
)
GROUP BY kafka_topic, kafka_partition, kafka_offset
ORDER BY kafka_topic, kafka_partition, kafka_offset
