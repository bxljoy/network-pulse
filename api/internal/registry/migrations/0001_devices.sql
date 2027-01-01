-- The current description of each device. It is not history: what a device looked like when
-- it was observed is stored with its telemetry, in ClickHouse.
CREATE TABLE devices (
  node_id         text COLLATE "C" PRIMARY KEY CHECK (node_id ~ '^[A-Za-z0-9_-]{1,64}$'),
  display_name    text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 100),
  region          text NOT NULL CHECK (region ~ '^[A-Za-z0-9_-]{1,64}$'),
  network_domain  text NOT NULL CHECK (network_domain ~ '^[A-Za-z0-9_-]{1,64}$'),
  status          text NOT NULL CHECK (status IN ('active', 'maintenance', 'retired')),
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

-- The only right the API has in this database.
GRANT SELECT ON devices TO np_api;
