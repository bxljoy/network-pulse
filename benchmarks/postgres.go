package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"fmt"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgtype"
)

// pg is a database of PostgreSQL or TimescaleDB. Both use the same code; only the schema and
// the name of the function for time windows differ.
type pg struct {
	timescale bool
	database  string
	conns     []*pgx.Conn // one for each worker, opened when first used
	schema    Schema
	window    int64
	swap      [2]string
	sql       map[string]string
}

var background = context.Background()

func pgConnect(database string) (*pgx.Conn, error) {
	return pgx.Connect(background, fmt.Sprintf("host=127.0.0.1 port=15432 user=postgres password=%s dbname=%s sslmode=disable",
		password(), database))
}

func openPG(engine, database string) (Store, error) {
	s := &pg{timescale: engine == "timescaledb", database: database, window: windowUS}
	admin, err := pgConnect("postgres")
	if err != nil {
		return nil, err
	}
	defer admin.Close(background)
	var exists bool
	if err := admin.QueryRow(background, "SELECT EXISTS (SELECT FROM pg_database WHERE datname = $1)", database).Scan(&exists); err != nil {
		return nil, err
	}
	if !exists {
		if _, err := admin.Exec(background, "CREATE DATABASE "+database); err != nil {
			return nil, err
		}
	}
	if s.timescale {
		if err := s.Exec("CREATE EXTENSION IF NOT EXISTS timescaledb"); err != nil {
			return nil, err
		}
		s.Close() // a new connection loads the library from the start
	}
	return s, nil
}

func (s *pg) conn(worker int) (*pgx.Conn, error) {
	for len(s.conns) <= worker {
		c, err := pgConnect(s.database)
		if err != nil {
			return nil, err
		}
		s.conns = append(s.conns, c)
	}
	return s.conns[worker], nil
}

func (s *pg) Close() {
	for _, c := range s.conns {
		c.Close(background)
	}
	s.conns = nil
}

func (s *pg) Drop() error {
	s.Close()
	admin, err := pgConnect("postgres")
	if err != nil {
		return err
	}
	defer admin.Close(background)
	// FORCE: the server may still be closing our own connections.
	_, err = admin.Exec(background, "DROP DATABASE "+s.database+" WITH (FORCE)")
	return err
}

func (s *pg) Exec(sql string) error {
	c, err := s.conn(0)
	if err != nil {
		return err
	}
	_, err = c.Exec(background, sql)
	return err
}

func (s *pg) Create(schema Schema) error {
	s.schema = schema
	for _, sql := range append([]string{"DROP TABLE IF EXISTS observations"}, pgSchema(s.timescale, schema)...) {
		if err := s.Exec(sql); err != nil {
			return fmt.Errorf("%w in %s", err, sql)
		}
	}
	if s.timescale {
		// No job may convert chunks while the rowstore is measured.
		c, err := s.conn(0)
		if err != nil {
			return err
		}
		var jobs int
		if err := c.QueryRow(background, "SELECT count(*) FROM timescaledb_information.jobs WHERE hypertable_name = 'observations'").Scan(&jobs); err != nil {
			return err
		}
		if jobs != 0 {
			return fmt.Errorf("the new table has %d background jobs", jobs)
		}
	}
	return nil
}

func (s *pg) Encode(rows []Row) []byte { return encodePG(rows) }

// Load sends one COPY, and so one transaction, for each batch. COPY cannot skip rows that
// exist, so track B copies into a temporary table first, in the same transaction.
func (s *pg) Load(data [][]byte) ([]time.Duration, error) {
	c, err := s.conn(0)
	if err != nil {
		return nil, err
	}
	if s.schema.Track == "b" {
		if err := s.Exec("CREATE TEMP TABLE IF NOT EXISTS incoming (LIKE observations) ON COMMIT DELETE ROWS"); err != nil {
			return nil, err
		}
	}
	var times []time.Duration
	for _, batch := range data {
		started := time.Now()
		if s.schema.Track == "b" {
			err = pgx.BeginFunc(background, c, func(tx pgx.Tx) error {
				if _, err := c.PgConn().CopyFrom(background, bytes.NewReader(batch), "COPY incoming FROM STDIN (FORMAT binary)"); err != nil {
					return err
				}
				_, err := tx.Exec(background, "INSERT INTO observations SELECT * FROM incoming ON CONFLICT DO NOTHING")
				return err
			})
		} else {
			_, err = c.PgConn().CopyFrom(background, bytes.NewReader(batch), "COPY observations FROM STDIN (FORMAT binary)")
		}
		if err != nil {
			return times, err
		}
		times = append(times, time.Since(started))
	}
	return times, nil
}

func (s *pg) Settle() (time.Duration, error) {
	started := time.Now()
	for _, sql := range []string{"VACUUM (ANALYZE) observations", "CHECKPOINT"} {
		if err := s.Exec(sql); err != nil {
			return 0, err
		}
	}
	return time.Since(started), nil
}

// Convert moves every chunk to the columnstore.
func (s *pg) Convert() (time.Duration, error) {
	c, err := s.conn(0)
	if err != nil {
		return 0, err
	}
	rows, err := c.Query(background, "SELECT c::text FROM show_chunks('observations') c ORDER BY 1")
	if err != nil {
		return 0, err
	}
	chunks, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil {
		return 0, err
	}
	started := time.Now()
	for _, chunk := range chunks {
		if err := s.Exec("CALL convert_to_columnstore('" + chunk + "')"); err != nil {
			return 0, err
		}
	}
	took := time.Since(started)
	var left int
	err = c.QueryRow(background, "SELECT count(*) FROM timescaledb_information.chunks WHERE hypertable_name = 'observations' AND NOT is_compressed").Scan(&left)
	if err == nil && left > 0 {
		err = fmt.Errorf("%d chunks were not converted", left)
	}
	return took, err
}

// convertedHashes measures the two hash columns in the columnstore, where each column of a
// chunk is a column of compressed arrays in a table of its own.
func (s *pg) convertedHashes() (int64, error) {
	c, err := s.conn(0)
	if err != nil {
		return 0, err
	}
	rows, err := c.Query(background, `SELECT format('%I.%I', packed.schema_name, packed.table_name)
		FROM _timescaledb_catalog.chunk c JOIN _timescaledb_catalog.chunk packed ON packed.id = c.compressed_chunk_id`)
	if err != nil {
		return 0, err
	}
	tables, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil {
		return 0, err
	}
	var total int64
	for _, table := range tables {
		var n int64
		if err := c.QueryRow(background, "SELECT coalesce(sum(pg_column_size(event_id) + pg_column_size(payload_hash)), 0)::bigint FROM "+table).Scan(&n); err != nil {
			return 0, err
		}
		total += n
	}
	return total, nil
}

func (s *pg) SetWindow(us int64) { s.window, s.sql = us, nil }

func (s *pg) ReplaceSQL(from, to string) { s.swap, s.sql = [2]string{from, to}, nil }

func (s *pg) query(name string, p Params) (string, []any) {
	if s.sql == nil {
		// Both functions count from the UNIX epoch here. time_bucket's own origin is another.
		bucket := "date_bin"
		if s.timescale {
			bucket = "time_bucket"
		}
		bucket += fmt.Sprintf("(interval '%d microseconds', interval_start, timestamptz '1970-01-01 00:00:00+00')", s.window)
		s.sql = map[string]string{}
		for _, q := range []string{"q1", "q2", "q3", "q4", "q5"} {
			text := strings.ReplaceAll(sqlFile("pg_"+q), "{bucket}", bucket)
			if s.swap[0] != "" {
				text = strings.ReplaceAll(text, s.swap[0], s.swap[1])
			}
			s.sql[q] = text
		}
	}
	start, end := time.UnixMicro(p.Start).UTC(), time.UnixMicro(p.End).UTC()
	switch name {
	case "q1":
		return s.sql[name], []any{start, end}
	case "q2":
		return s.sql[name], []any{p.Dataset, p.Node, start, end}
	}
	return s.sql[name], nil
}

func (s *pg) Ask(worker int, name string, p Params) ([]string, error) {
	c, err := s.conn(worker)
	if err != nil {
		return nil, err
	}
	sql, args := s.query(name, p)
	rows, err := c.Query(background, sql, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []string
	var line []byte
	for rows.Next() {
		line = line[:0]
		for i, raw := range rows.RawValues() {
			line = appendCell(line, kinds[name][i], pgCell(kinds[name][i], raw))
		}
		out = append(out, string(line))
	}
	return out, rows.Err()
}

// pgCell reads one value of PostgreSQL's binary format.
func pgCell(kind byte, raw []byte) cell {
	switch {
	case raw == nil:
		return cell{null: true}
	case kind == 's':
		return cell{text: raw}
	}
	v := int64(binary.BigEndian.Uint64(raw))
	if kind == 't' {
		v += pgEpoch
	}
	return cell{number: v}
}

func (s *pg) Plan(name string, p Params) (string, error) {
	c, err := s.conn(0)
	if err != nil {
		return "", err
	}
	sql, args := s.query(name, p)
	rows, err := c.Query(background, "EXPLAIN (ANALYZE, BUFFERS) "+sql, args...)
	if err != nil {
		return "", err
	}
	lines, err := pgx.CollectRows(rows, pgx.RowTo[string])
	return strings.Join(lines, "\n"), err
}

func (s *pg) Ping(worker int) error {
	c, err := s.conn(worker)
	if err != nil {
		return err
	}
	var one int
	return c.QueryRow(background, "SELECT 1").Scan(&one)
}

func (s *pg) Read(use func(*Row) error) error {
	c, err := s.conn(0)
	if err != nil {
		return err
	}
	rows, err := c.Query(background, `SELECT interval_start, observed_at, source_seq, interval_us, bytes_delta, packets_sent,
		packets_lost, latency_us, event_id, payload_hash, dataset_id, node_id, region, network_domain FROM observations`)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		v := rows.RawValues()
		number := func(i int) int64 { return int64(binary.BigEndian.Uint64(v[i])) }
		r := Row{Start: number(0) + pgEpoch, Observed: number(1) + pgEpoch, Seq: number(2), Interval: number(3),
			Bytes: number(4), Sent: number(5), Lost: number(6),
			Dataset: string(v[10]), Node: string(v[11]), Region: string(v[12]), Domain: string(v[13])}
		if v[7] != nil {
			r.Latency, r.HasLatency = number(7), true
		}
		copy(r.Event[:], v[8])
		copy(r.Payload[:], v[9])
		if err := use(&r); err != nil {
			return err
		}
	}
	return rows.Err()
}

func (s *pg) Facts() (map[string]int64, error) {
	facts := map[string]string{
		"rows":            "SELECT count(*) FROM observations",
		"wal_position":    "SELECT (pg_current_wal_insert_lsn() - '0/0'::pg_lsn)::bigint",
		"wal_flushes":     "SELECT coalesce(sum(fsyncs), 0)::bigint FROM pg_stat_io WHERE object = 'wal'",
		"table_bytes":     "SELECT pg_table_size('observations')",
		"index_bytes":     "SELECT pg_indexes_size('observations')",
		"hash_bytes_calc": "SELECT 66 * count(*) FROM observations",
	}
	if s.timescale {
		facts["table_bytes"] = "SELECT (table_bytes + coalesce(toast_bytes, 0))::bigint FROM hypertable_detailed_size('observations')"
		facts["index_bytes"] = "SELECT index_bytes::bigint FROM hypertable_detailed_size('observations')"
		facts["chunks"] = "SELECT count(*) FROM show_chunks('observations')"
		facts["chunks_converted"] = "SELECT count(*) FROM timescaledb_information.chunks WHERE hypertable_name = 'observations' AND is_compressed"
	}
	c, err := s.conn(0)
	if err != nil {
		return nil, err
	}
	// Counters reach the shared statistics with a delay, unless asked for.
	if err := s.Exec("SELECT pg_stat_force_next_flush()"); err != nil {
		return nil, err
	}
	out := map[string]int64{}
	for name, sql := range facts {
		var v pgtype.Int8
		if err := c.QueryRow(background, sql).Scan(&v); err != nil {
			return nil, fmt.Errorf("%s: %w", name, err)
		}
		out[name] = v.Int64
	}
	return out, nil
}

// Settings returns the version and every setting that does not have its default value.
func (s *pg) Settings() (map[string]string, error) {
	c, err := s.conn(0)
	if err != nil {
		return nil, err
	}
	rows, err := c.Query(background, `SELECT name, setting || coalesce(' ' || unit, '') FROM pg_settings
		WHERE source NOT IN ('default', 'client', 'session')
		   OR name IN ('server_version', 'fsync', 'synchronous_commit', 'full_page_writes', 'wal_sync_method', 'io_method',
		               'shared_preload_libraries')
		UNION ALL SELECT 'extension ' || extname, extversion FROM pg_extension`)
	if err != nil {
		return nil, err
	}
	out := map[string]string{}
	var name, value string
	_, err = pgx.ForEachRow(rows, []any{&name, &value}, func() error { out[name] = value; return nil })
	return out, err
}

// pgClass switches the durability class of the whole server, until the next call.
func pgClass(class string) error {
	c, err := pgConnect("postgres")
	if err != nil {
		return err
	}
	defer c.Close(background)
	sql := "ALTER SYSTEM RESET fsync"
	if class == "W" {
		sql = "ALTER SYSTEM SET fsync = off"
	}
	if _, err := c.Exec(background, sql); err != nil {
		return err
	}
	_, err = c.Exec(background, "SELECT pg_reload_conf(), pg_sleep(1)")
	return err
}
