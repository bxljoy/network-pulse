//go:build integration

// These tests need the local PostgreSQL and the passwords from .env (make m3-test-registry).
// Each test has its own database, which is removed afterwards.
package registry

import (
	"context"
	"errors"
	"fmt"
	"os"
	"strings"
	"sync"
	"testing"
	"testing/fstest"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

const address = "127.0.0.1:5432"

func connect(t *testing.T, database, user, variable string) *pgx.Conn {
	t.Helper()
	password := os.Getenv(variable)
	if password == "" {
		t.Fatalf("%s is not set; use make m3-test-registry", variable)
	}
	conn, err := pgx.Connect(t.Context(), URL(address, database, user, password))
	if err != nil {
		t.Fatal(Describe(err))
	}
	t.Cleanup(func() { conn.Close(context.Background()) })
	return conn
}

// scratch creates an empty database with the same rights as the real one.
func scratch(t *testing.T) string {
	t.Helper()
	name := fmt.Sprintf("np_test_%d", time.Now().UnixNano())
	admin := connect(t, "postgres", "postgres", "POSTGRES_PASSWORD")
	run(t, admin, "CREATE DATABASE "+name+" OWNER np_owner")
	t.Cleanup(func() {
		admin := context.Background()
		conn, err := pgx.Connect(admin, URL(address, "postgres", "postgres", os.Getenv("POSTGRES_PASSWORD")))
		if err == nil {
			_, err = conn.Exec(admin, "DROP DATABASE "+name+" WITH (FORCE)")
			conn.Close(admin)
		}
		if err != nil {
			t.Error("cannot remove the test database:", Describe(err))
		}
	})
	run(t, admin, "REVOKE ALL ON DATABASE "+name+" FROM PUBLIC")
	run(t, admin, "GRANT CONNECT ON DATABASE "+name+" TO np_api")
	return name
}

func run(t *testing.T, conn *pgx.Conn, sql string) {
	t.Helper()
	if _, err := conn.Exec(t.Context(), sql); err != nil {
		t.Fatal(err)
	}
}

func exists(t *testing.T, conn *pgx.Conn, table string) bool {
	t.Helper()
	var found bool
	if err := conn.QueryRow(t.Context(), "SELECT to_regclass($1) IS NOT NULL", table).Scan(&found); err != nil {
		t.Fatal(err)
	}
	return found
}

func files(pairs ...string) fstest.MapFS {
	found := fstest.MapFS{}
	for i := 0; i < len(pairs); i += 2 {
		found[pairs[i]] = &fstest.MapFile{Data: []byte(pairs[i+1])}
	}
	return found
}

func TestMigrateTwice(t *testing.T) { // AC13
	conn := connect(t, scratch(t), "np_owner", "POSTGRES_OWNER_PASSWORD")
	if names, err := Migrate(t.Context(), conn, Migrations()); err != nil || len(names) != 1 {
		t.Fatalf("first run: %v, %v", names, err)
	}
	if names, err := Migrate(t.Context(), conn, Migrations()); err != nil || len(names) != 0 {
		t.Fatalf("second run: %v, %v", names, err)
	}
}

func TestMigrateRefusesChangedHistory(t *testing.T) { // AC13
	conn := connect(t, scratch(t), "np_owner", "POSTGRES_OWNER_PASSWORD")
	a, b := "CREATE TABLE a (x int)", "CREATE TABLE b (x int)"
	if _, err := Migrate(t.Context(), conn, files("0001.sql", a, "0003.sql", b)); err != nil {
		t.Fatal(err)
	}
	extra := "CREATE TABLE c (x int)"
	for name, changed := range map[string]fstest.MapFS{
		"edited":   files("0001.sql", a+" ", "0003.sql", b, "0004.sql", extra),
		"missing":  files("0003.sql", b, "0004.sql", extra),
		"all gone": files(),
		"between":  files("0001.sql", a, "0002.sql", extra, "0003.sql", b),
	} {
		var problem *InvalidError
		if _, err := Migrate(t.Context(), conn, changed); !errors.As(err, &problem) {
			t.Errorf("%s: not refused: %v", name, err)
		}
		if exists(t, conn, "c") {
			t.Fatalf("%s: a new file was applied anyway", name)
		}
	}
}

func TestMigrateFailsCompletely(t *testing.T) { // AC13
	conn := connect(t, scratch(t), "np_owner", "POSTGRES_OWNER_PASSWORD")
	broken := files("0001.sql", "CREATE TABLE a (x int)", "0002.sql", "CREATE TABLE b (x int); SELECT 1/0;")
	names, err := Migrate(t.Context(), conn, broken)
	if err == nil || len(names) != 1 {
		t.Fatalf("applied %v, error %v", names, err)
	}
	if !exists(t, conn, "a") || exists(t, conn, "b") {
		t.Fatal("the first file must stay, and the second must leave nothing behind")
	}
	// After a repair, the same run continues where it stopped.
	names, err = Migrate(t.Context(), conn, files("0001.sql", "CREATE TABLE a (x int)", "0002.sql", "CREATE TABLE b (x int)"))
	if err != nil || len(names) != 1 {
		t.Fatalf("after the repair: %v, %v", names, err)
	}
}

func TestMigrateAtTheSameTime(t *testing.T) { // AC13
	database := scratch(t)
	slow := files("0001.sql", "CREATE TABLE a (x int); SELECT pg_sleep(0.3)", "0002.sql", "CREATE TABLE b (x int)")
	var wait sync.WaitGroup
	results := make([][]string, 4)
	for i := range results {
		conn := connect(t, database, "np_owner", "POSTGRES_OWNER_PASSWORD")
		wait.Go(func() {
			var err error
			if results[i], err = Migrate(t.Context(), conn, slow); err != nil {
				t.Error(err)
			}
		})
	}
	wait.Wait()
	total := 0
	for _, names := range results {
		total += len(names)
	}
	if total != 2 {
		t.Fatalf("each file must be applied once, got %v", results)
	}
}

func migrated(t *testing.T) (string, *pgx.Conn) {
	t.Helper()
	database := scratch(t)
	conn := connect(t, database, "np_owner", "POSTGRES_OWNER_PASSWORD")
	if _, err := Migrate(t.Context(), conn, Migrations()); err != nil {
		t.Fatal(err)
	}
	return database, conn
}

func TestImport(t *testing.T) { // AC14
	_, conn := migrated(t)
	a := Device{NodeID: "a", DisplayName: "A", Region: "r1", NetworkDomain: "core", Status: "active"}
	b := Device{NodeID: "b", DisplayName: "B", Region: "r1", NetworkDomain: "core", Status: "active"}
	if n, err := Import(t.Context(), conn, []Device{a, b}); err != nil || n != 2 {
		t.Fatal(n, err)
	}
	before, _ := List(t.Context(), conn, "", 10)
	if n, err := Import(t.Context(), conn, []Device{a, b}); err != nil || n != 0 {
		t.Fatalf("the same file again changed %d devices, %v", n, err)
	}
	a.Region = "r2"
	if n, err := Import(t.Context(), conn, []Device{a}); err != nil || n != 1 {
		t.Fatal(n, err)
	}
	after, _ := List(t.Context(), conn, "", 10)
	if len(after) != 2 || after[0].Region != "r2" || !after[0].UpdatedAt.After(before[0].UpdatedAt) || after[1] != before[1] {
		t.Fatalf("before %v, after %v", before, after)
	}
	// Our own check would refuse this device. Here the database is the one that must.
	bad := Device{NodeID: "c", DisplayName: "C", Region: "r1", NetworkDomain: "core", Status: "broken"}
	good := Device{NodeID: "d", DisplayName: "D", Region: "r1", NetworkDomain: "core", Status: "active"}
	if _, err := Import(t.Context(), conn, []Device{good, bad}); err == nil {
		t.Fatal("a bad device was accepted")
	}
	if found, _ := Find(t.Context(), conn, []string{"c", "d"}); len(found) != 0 {
		t.Fatalf("a failed import left %v", found)
	}
}

func TestPages(t *testing.T) { // AC16, devices
	_, conn := migrated(t)
	var devices []Device
	for _, id := range []string{"b", "B", "a-1", "a_1", "a1", "Z", "10", "9"} {
		devices = append(devices, Device{NodeID: id, DisplayName: id, Region: "r", NetworkDomain: "d", Status: "active"})
	}
	if _, err := Import(t.Context(), conn, devices); err != nil {
		t.Fatal(err)
	}
	var seen []string
	for after := ""; ; {
		page, err := List(t.Context(), conn, after, 3)
		if err != nil {
			t.Fatal(err)
		}
		if len(page) == 0 {
			break
		}
		for _, d := range page {
			seen = append(seen, d.NodeID)
		}
		after = page[len(page)-1].NodeID
	}
	if got := strings.Join(seen, " "); got != "10 9 B Z a-1 a1 a_1 b" {
		t.Fatalf("order by bytes, each once: %s", got)
	}
}

// AC10 on the real database, whose rights come from infra/postgres/init.sh. The other tests
// set the rights of their own databases and would not notice a mistake in that file.
func TestRealDatabaseRights(t *testing.T) {
	conn := connect(t, "networkpulse", "np_api", "POSTGRES_API_PASSWORD")
	run(t, conn, "SET default_transaction_read_only = off")
	for _, sql := range []string{"CREATE TABLE t (x int)", "CREATE TEMPORARY TABLE t (x int)", "CREATE SCHEMA s"} {
		_, err := conn.Exec(t.Context(), sql)
		var problem *pgconn.PgError
		if !errors.As(err, &problem) || problem.Code != "42501" {
			t.Errorf("%s: %v", sql, err)
		}
	}
	if _, err := List(t.Context(), conn, "", 1); err != nil {
		t.Error(err)
	}
}

func TestAPIRoleCannotWrite(t *testing.T) { // AC10
	database, _ := migrated(t)
	conn := connect(t, database, "np_api", "POSTGRES_API_PASSWORD")
	if _, err := List(t.Context(), conn, "", 1); err != nil {
		t.Fatal("the role must be able to read devices:", err)
	}
	// The defaults are in place, but the role may switch them off. Rights must do the work.
	var timeout, readOnly string
	if err := conn.QueryRow(t.Context(), "SELECT current_setting('statement_timeout'), current_setting('default_transaction_read_only')").Scan(&timeout, &readOnly); err != nil {
		t.Fatal(err)
	}
	if timeout != "2s" || readOnly != "on" {
		t.Errorf("defaults: %s, %s", timeout, readOnly)
	}
	run(t, conn, "SET default_transaction_read_only = off")
	for _, sql := range []string{
		"INSERT INTO devices (node_id, display_name, region, network_domain, status) VALUES ('x','x','x','x','active')",
		"UPDATE devices SET region = 'x'",
		"DELETE FROM devices",
		"TRUNCATE devices",
		"CREATE TABLE t (x int)",
		"CREATE TEMPORARY TABLE t (x int)",
		"CREATE SCHEMA s",
		"DROP TABLE devices",
		"SELECT * FROM schema_migrations",
		"SELECT * FROM pg_authid",
		"SET ROLE np_owner",
	} {
		_, err := conn.Exec(t.Context(), sql)
		var problem *pgconn.PgError
		if !errors.As(err, &problem) || problem.Code != "42501" { // insufficient_privilege
			t.Errorf("%s: %v", sql, err)
		}
	}
}
