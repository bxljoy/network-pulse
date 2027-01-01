  interval_start  timestamptz NOT NULL,   -- 8-byte columns first: no space lost to alignment
  observed_at     timestamptz NOT NULL,
  source_seq      bigint NOT NULL,
  interval_us     bigint NOT NULL,
  bytes_delta     bigint NOT NULL,
  packets_sent    bigint NOT NULL,
  packets_lost    bigint NOT NULL,
  latency_us      bigint,                 -- null means no sample, not zero
  event_id        bytea NOT NULL,
  payload_hash    bytea NOT NULL,
  dataset_id      text COLLATE "C" NOT NULL,
  node_id         text COLLATE "C" NOT NULL,
  region          text COLLATE "C" NOT NULL,
  network_domain  text COLLATE "C" NOT NULL
