-- M2 tables (docs/plans/M2_PROPOSAL.md, section 5.4).
--
-- Every Kafka position (topic, partition, offset) goes to exactly one of the two tables.
-- The position is part of both sorting keys. A message that is delivered twice therefore
-- gives two identical rows, and a merge may drop one. Two different messages never share
-- a key, so evidence of a conflict survives every merge.
--
-- ReplacingMergeTree only tidies up, at a time of its own choosing. No query may rely on it.

CREATE TABLE IF NOT EXISTS observations (
  dataset_id       LowCardinality(String),
  event_id         String,                  -- 64 hex characters, as in the manifest
  payload_hash     String,
  node_id          LowCardinality(String),
  source_seq       Int64,
  observed_at      DateTime64(6, 'UTC'),
  interval_us      Int64,
  interval_start   DateTime64(6, 'UTC'),    -- computed by np-engine
  region           LowCardinality(String),
  network_domain   LowCardinality(String),
  bytes_delta      Int64,
  packets_sent     Int64,
  packets_lost     Int64,
  latency_us       Nullable(Int64),         -- null means no sample, not zero
  run_id           LowCardinality(String),
  delivery_index   UInt32,
  raw_line_sha256  String,
  kafka_topic      LowCardinality(String),
  kafka_partition  Int32,
  kafka_offset     Int64,
  broker_time      DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree
ORDER BY (dataset_id, event_id, payload_hash, kafka_topic, kafka_partition, kafka_offset);

CREATE TABLE IF NOT EXISTS rejects (
  kafka_topic      LowCardinality(String),
  kafka_partition  Int32,
  kafka_offset     Int64,
  reason           LowCardinality(String),
  dataset_id       LowCardinality(String),  -- '' if the header was not legal
  run_id           LowCardinality(String),  -- '' if the header was not legal
  delivery_index   Nullable(UInt32),        -- null if the header was not legal
  raw_line_sha256  Nullable(String),        -- null only for a null value
  raw_size         Nullable(UInt32),        -- null only for a null value
  broker_time      DateTime64(3, 'UTC')
) ENGINE = ReplacingMergeTree
ORDER BY (kafka_topic, kafka_partition, kafka_offset);
