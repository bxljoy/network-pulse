package main

// The alternatives of the tuning step (specification, section 4.4). Two for each engine.
// Each is a small change to the baseline of section 4.2, which has the empty name.

var variants = map[string][]string{
	"postgres":    {"brin", "covering"},
	"timescaledb": {"week", "nosegment"},
	"clickhouse":  {"hourkey", "skipindex"},
}

const segmentBy = `tsdb.segmentby = 'dataset_id, node_id, region, network_domain', tsdb.orderby = 'interval_start'`

func pgSchema(timescale bool, s Schema) []string {
	table := "CREATE TABLE observations (\n" + sqlFile("columns_pg")
	if s.Track == "b" {
		if timescale {
			// A unique key must contain the partitioning column. The payload hash already
			// depends on it, so this key means the same as PostgreSQL's.
			table += ", UNIQUE (event_id, payload_hash, interval_start)"
		} else {
			table += ", PRIMARY KEY (event_id, payload_hash)"
		}
	}
	table += ")"
	byTime := "CREATE INDEX ON observations (interval_start)"
	byDevice := "CREATE INDEX ON observations (dataset_id, node_id, interval_start)"
	after := []string{}
	if timescale {
		chunk, layout := "1 day", segmentBy
		switch s.Variant {
		case "week":
			chunk = "7 days"
		case "hour": // experiment E1 only
			chunk = "1 hour"
		case "nosegment":
			layout = `tsdb.segmentby = '', tsdb.orderby = 'dataset_id, node_id, interval_start'`
		}
		table += " WITH (tsdb.hypertable, tsdb.partition_column = 'interval_start', tsdb.chunk_interval = '" + chunk +
			"', tsdb.create_default_indexes = false, " + layout + ")"
		// This form of CREATE TABLE also adds a job that converts old chunks. Our data is old.
		after = append(after, "CALL remove_columnstore_policy('observations')")
	}
	switch s.Variant {
	case "brin":
		byTime = "CREATE INDEX ON observations USING brin (interval_start)"
	case "covering":
		byDevice += " INCLUDE (source_seq, bytes_delta, packets_sent, packets_lost, latency_us)"
	}
	return append(append([]string{table}, after...), byTime, byDevice)
}

func chSchema(s Schema) []string {
	columns, engine, key := sqlFile("columns_ch"), "MergeTree", "(dataset_id, node_id, interval_start)"
	switch s.Variant {
	case "hourkey":
		key = "(toStartOfHour(interval_start), dataset_id, node_id, interval_start)"
	case "skipindex":
		columns += ", INDEX by_time interval_start TYPE minmax GRANULARITY 1"
	}
	if s.Track == "b" {
		// Every column of the key depends on the payload hash, so only equal copies share a key.
		engine = "ReplacingMergeTree"
		key = key[:len(key)-1] + ", event_id, payload_hash)"
	}
	settings := ""
	if s.Class == "F" {
		settings = " SETTINGS fsync_after_insert = 1, fsync_part_directory = 1, min_rows_to_fsync_after_merge = 1"
	}
	return []string{"CREATE TABLE observations (\n" + columns + ") ENGINE = " + engine + " ORDER BY " + key + settings}
}
