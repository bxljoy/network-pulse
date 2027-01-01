-- How many Kafka positions with this dataset's name were rejected. A position may be stored
-- twice, so positions are counted and not rows. Reads the whole table: its sorting key does
-- not contain the dataset.
SELECT toString(uniqExact(kafka_topic, kafka_partition, kafka_offset)) AS rejected
FROM rejects
WHERE dataset_id = {dataset:String}
