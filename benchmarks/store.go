package main

import (
	"embed"
	"strings"
	"time"
)

//go:embed sql
var sqlFiles embed.FS

func sqlFile(name string) string {
	text, err := sqlFiles.ReadFile("sql/" + name + ".sql")
	if err != nil {
		panic(err)
	}
	return string(text)
}

// Schema says which table to create (specification, sections 4.2 to 4.4 and 6.3).
type Schema struct {
	Track   string // "a" append-only, "b" retry-safe
	Variant string // "" is the baseline of section 4.2; other names are in schemas.go
	Class   string // "F" flush requested before confirmation, "W" written
}

// Store is one database of one engine with one table, observations.
type Store interface {
	Create(Schema) error
	Encode([]Row) []byte
	// Load stores the batches one after the other and returns the time until each was confirmed.
	Load([][]byte) ([]time.Duration, error)
	// Settle finishes postponed work and returns how long that took (section 6.2).
	Settle() (time.Duration, error)
	Ask(worker int, query string, p Params) ([]string, error)
	Plan(query string, p Params) (string, error)
	Ping(worker int) error
	Read(func(*Row) error) error
	Exec(sql string) error
	// Facts returns named numbers: rows, sizes in bytes, flushes, and whatever the engine knows.
	Facts() (map[string]int64, error)
	Settings() (map[string]string, error)
	SetWindow(us int64)
	// ReplaceSQL swaps a piece of every query. Only the deliberate faults use it; "" ends it.
	ReplaceSQL(from, to string)
	// Drop removes the whole database. Close removes nothing.
	Drop() error
	Close()
}

func open(engine, database string) (Store, error) {
	if !strings.HasPrefix(database, "bench_") {
		panic("only databases named bench_* are ever used")
	}
	if engine == "clickhouse" {
		return openCH(database)
	}
	return openPG(engine, database)
}
