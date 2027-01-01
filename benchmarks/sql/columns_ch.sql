  interval_start  DateTime64(6, 'UTC') CODEC(Delta, ZSTD(1)),
  observed_at     DateTime64(6, 'UTC') CODEC(Delta, ZSTD(1)),
  source_seq      Int64 CODEC(Delta, ZSTD(1)),
  interval_us     Int64 CODEC(ZSTD(1)),
  bytes_delta     Int64 CODEC(ZSTD(1)),
  packets_sent    Int64 CODEC(ZSTD(1)),
  packets_lost    Int64 CODEC(ZSTD(1)),
  latency_us      Nullable(Int64) CODEC(ZSTD(1)),
  event_id        FixedString(32) CODEC(NONE),      -- random bytes cannot be compressed
  payload_hash    FixedString(32) CODEC(NONE),
  dataset_id      LowCardinality(String) CODEC(ZSTD(1)),
  node_id         LowCardinality(String) CODEC(ZSTD(1)),
  region          LowCardinality(String) CODEC(ZSTD(1)),
  network_domain  LowCardinality(String) CODEC(ZSTD(1))
