package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

// ch is a ClickHouse database, reached over HTTP with the binary format RowBinary.
type ch struct {
	database string
	client   *http.Client
	window   int64
	schema   Schema
	swap     [2]string
}

// chSettings go with every request (specification, section 4.4).
var chSettings = map[string]string{
	"max_threads":               "4",
	"async_insert":              "0", // default 1 would merge our batches
	"use_query_cache":           "0",
	"use_query_condition_cache": "0", // default 1 remembers filter results of earlier runs
	"wait_end_of_query":         "1", // an error must not hide behind status 200
}

func openCH(database string) (Store, error) {
	s := &ch{database: "default", window: windowUS,
		client: &http.Client{Timeout: 10 * time.Minute, Transport: &http.Transport{MaxIdleConnsPerHost: 8}}}
	if err := s.Exec("CREATE DATABASE IF NOT EXISTS " + database); err != nil {
		return nil, err
	}
	s.database = database
	return s, nil
}

func (s *ch) Close() { s.client.CloseIdleConnections() }

// request returns the whole answer, or an error. Parameters are never pasted into the SQL.
func (s *ch) request(sql string, body []byte, params map[string]string) ([]byte, error) {
	values := url.Values{"query": {sql}, "database": {s.database}}
	for name, value := range chSettings {
		values.Set(name, value)
	}
	for name, value := range params {
		values.Set("param_"+name, value)
	}
	request, err := http.NewRequest("POST", "http://127.0.0.1:18123/?"+values.Encode(), bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	request.Header.Set("X-ClickHouse-User", "bench")
	request.Header.Set("X-ClickHouse-Key", password())
	response, err := s.client.Do(request)
	if err != nil {
		return nil, err
	}
	defer response.Body.Close()
	answer, err := io.ReadAll(response.Body)
	if err != nil {
		return nil, err
	}
	if response.StatusCode != 200 || response.Header.Get("X-ClickHouse-Exception-Code") != "" {
		return nil, fmt.Errorf("clickhouse: %.400s", answer)
	}
	return answer, nil
}

func (s *ch) Drop() error { defer s.Close(); return s.Exec("DROP DATABASE " + s.database + " SYNC") }

func (s *ch) Exec(sql string) error { _, err := s.request(sql, nil, nil); return err }

func (s *ch) Create(schema Schema) error {
	s.schema = schema
	for _, sql := range append([]string{"DROP TABLE IF EXISTS observations SYNC"}, chSchema(schema)...) {
		if err := s.Exec(sql); err != nil {
			return err
		}
	}
	return nil
}

func (s *ch) Encode(rows []Row) []byte { return encodeCH(rows) }

// Load sends one INSERT for each batch.
func (s *ch) Load(data [][]byte) ([]time.Duration, error) {
	var times []time.Duration
	for _, batch := range data {
		started := time.Now()
		if _, err := s.request("INSERT INTO observations FORMAT RowBinary", batch, nil); err != nil {
			return times, err
		}
		times = append(times, time.Since(started))
	}
	return times, nil
}

// Settle waits until no merge has run and no part has changed for ten seconds. The result
// counts only up to the last change, not the waiting.
func (s *ch) Settle() (time.Duration, error) {
	started := time.Now()
	last, before := started, ""
	for time.Since(last) < 10*time.Second {
		if time.Since(started) > 10*time.Minute {
			return 0, fmt.Errorf("merges did not end")
		}
		answer, err := s.request(`SELECT (SELECT count() FROM system.merges WHERE database = currentDatabase()),
			(SELECT groupBitXor(cityHash64(name)) FROM system.parts WHERE database = currentDatabase() AND active)
			FORMAT TSV`, nil, nil)
		if err != nil {
			return 0, err
		}
		if now := string(answer); now != before || !strings.HasPrefix(now, "0\t") {
			last, before = time.Now(), now
		}
		time.Sleep(200 * time.Millisecond)
	}
	return last.Sub(started), nil
}

func (s *ch) SetWindow(us int64) { s.window = us }

func (s *ch) ReplaceSQL(from, to string) { s.swap = [2]string{from, to} }

func (s *ch) query(name string, p Params) (string, map[string]string) {
	source := "observations"
	if s.schema.Track == "b" {
		source = sqlFile("ch_distinct")
	}
	sql := strings.ReplaceAll(sqlFile("ch_"+name), "{source}", source)
	if s.swap[0] != "" {
		sql = strings.ReplaceAll(sql, s.swap[0], s.swap[1])
	}
	return sql, map[string]string{"start": strconv.FormatInt(p.Start, 10), "end": strconv.FormatInt(p.End, 10),
		"window": strconv.FormatInt(s.window, 10), "dataset": p.Dataset, "node": p.Node}
}

func (s *ch) Ask(_ int, name string, p Params) ([]string, error) {
	sql, params := s.query(name, p)
	answer, err := s.request(sql+"\nFORMAT RowBinary", nil, params)
	if err != nil {
		return nil, err
	}
	return decodeCH(answer, kinds[name])
}

func (s *ch) Plan(name string, p Params) (string, error) {
	sql, params := s.query(name, p)
	answer, err := s.request("EXPLAIN indexes = 1 "+sql+"\nFORMAT TSVRaw", nil, params)
	return string(answer), err
}

func (s *ch) Ping(int) error { return s.Exec("SELECT 1") }

// Read asks for one part of the dataset at a time, so that no answer is very large.
func (s *ch) Read(use func(*Row) error) error {
	names, err := s.request("SELECT DISTINCT toString(dataset_id) AS d FROM observations ORDER BY d FORMAT TSV", nil, nil)
	if err != nil {
		return err
	}
	for _, name := range strings.Fields(string(names)) {
		answer, err := s.request(`SELECT interval_start, observed_at, source_seq, interval_us, bytes_delta, packets_sent,
			packets_lost, latency_us, event_id, payload_hash, toString(dataset_id), toString(node_id), toString(region),
			toString(network_domain) FROM observations WHERE dataset_id = {dataset:String} FORMAT RowBinary`, nil,
			map[string]string{"dataset": name})
		if err != nil {
			return err
		}
		if err := readRows(answer, use); err != nil {
			return err
		}
	}
	return nil
}

func (s *ch) Facts() (map[string]int64, error) {
	const active = " FROM system.parts WHERE database = currentDatabase() AND table = 'observations' AND active"
	const columns = " FROM system.parts_columns WHERE database = currentDatabase() AND table = 'observations' AND active"
	answer, err := s.request(`SELECT
		(SELECT count() FROM observations) AS rows,
		(SELECT sum(bytes_on_disk)`+active+`) AS table_bytes,
		(SELECT sum(primary_key_size) + sum(secondary_indices_compressed_bytes)`+active+`) AS index_bytes_inside,
		(SELECT count()`+active+`) AS parts,
		(SELECT sum(data_uncompressed_bytes)`+active+`) AS uncompressed_bytes,
		(SELECT sum(column_data_compressed_bytes)`+columns+` AND column IN ('event_id', 'payload_hash')) AS hash_bytes, -- too low: parts in the compact format report 0 for each column
		(SELECT sum(value) FROM system.events WHERE event = 'FileSync') AS file_flushes,
		(SELECT sum(value) FROM system.events WHERE event = 'DirectorySync') AS directory_flushes
		FORMAT JSONEachRow SETTINGS output_format_json_quote_64bit_integers = 0`, nil, nil)
	if err != nil {
		return nil, err
	}
	out := map[string]int64{}
	return out, json.Unmarshal(answer, &out)
}

func (s *ch) Settings() (map[string]string, error) {
	// This one belongs to the HTTP interface, so the server does not list it.
	out := map[string]string{"request wait_end_of_query": chSettings["wait_end_of_query"]}
	answer, err := s.request(`SELECT 'server_version', version() UNION ALL
		SELECT name, value FROM system.settings WHERE changed OR name IN
			('max_threads', 'async_insert', 'use_query_cache', 'use_query_condition_cache') UNION ALL
		SELECT concat('server ', name), value FROM system.server_settings WHERE changed FORMAT TSV`, nil, nil)
	if err != nil {
		return nil, err
	}
	for _, line := range strings.Split(strings.TrimSpace(string(answer)), "\n") {
		name, value, _ := strings.Cut(line, "\t")
		out[name] = value
	}
	return out, nil
}
