package registry

import (
	"context"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"io/fs"
	"slices"

	"github.com/jackc/pgx/v5"
)

//go:embed migrations/*.sql
var embedded embed.FS

// Migrations returns the files that are built into the program.
func Migrations() fs.FS {
	files, err := fs.Sub(embedded, "migrations")
	if err != nil {
		panic(err) // the folder name is a constant
	}
	return files
}

type migration struct{ name, sha256, sql string }

// Any number works, as long as every migration run uses the same one.
const lockKey = 7_311_001

// Migrate applies every file that is not applied yet and returns their names.
//
// Each file has its own transaction, together with its record. It is applied completely or
// not at all. Statements that PostgreSQL refuses inside a transaction are not supported.
func Migrate(ctx context.Context, conn *pgx.Conn, files fs.FS) ([]string, error) {
	wanted, err := load(files)
	if err != nil {
		return nil, err
	}
	var done []string
	for {
		name, err := applyNext(ctx, conn, wanted)
		if err != nil {
			return done, err
		}
		if name == "" {
			return done, nil
		}
		done = append(done, name)
	}
}

func load(files fs.FS) ([]migration, error) {
	names, err := fs.Glob(files, "*.sql") // sorted by name
	if err != nil {
		return nil, err
	}
	var found []migration
	for _, name := range names {
		text, err := fs.ReadFile(files, name)
		if err != nil {
			return nil, err
		}
		sum := sha256.Sum256(text)
		found = append(found, migration{name, hex.EncodeToString(sum[:]), string(text)})
	}
	return found, nil
}

// applyNext applies one file, or returns "" if nothing is left to do.
func applyNext(ctx context.Context, conn *pgx.Conn, wanted []migration) (string, error) {
	tx, err := conn.Begin(ctx)
	if err != nil {
		return "", err
	}
	defer tx.Rollback(context.WithoutCancel(ctx)) // does nothing after a commit

	// The lock ends with the transaction, so it can never be left behind. A second run waits
	// here and then sees what the first one did, because it reads the table afterwards.
	if _, err := tx.Exec(ctx, "SELECT pg_advisory_xact_lock($1)", lockKey); err != nil {
		return "", err
	}
	if _, err := tx.Exec(ctx, `CREATE TABLE IF NOT EXISTS schema_migrations (
		name text PRIMARY KEY, sha256 text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())`); err != nil {
		return "", err
	}
	applied, err := history(ctx, tx)
	if err != nil {
		return "", err
	}
	if err := check(applied, wanted); err != nil {
		return "", err
	}
	if len(applied) == len(wanted) {
		return "", tx.Commit(ctx)
	}

	next := wanted[len(applied)]
	// This form of Exec accepts a file with several statements.
	if _, err := tx.Conn().PgConn().Exec(ctx, next.sql).ReadAll(); err != nil {
		return "", err
	}
	if tx.Conn().PgConn().TxStatus() != 'T' {
		return "", invalid("migration %s must not end the transaction itself", next.name)
	}
	if _, err := tx.Exec(ctx, "INSERT INTO schema_migrations (name, sha256) VALUES ($1, $2)", next.name, next.sha256); err != nil {
		return "", err
	}
	return next.name, tx.Commit(ctx)
}

func history(ctx context.Context, tx pgx.Tx) ([]migration, error) {
	rows, err := tx.Query(ctx, `SELECT name, sha256 FROM schema_migrations ORDER BY name COLLATE "C"`)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, func(row pgx.CollectableRow) (m migration, err error) {
		err = row.Scan(&m.name, &m.sha256)
		return m, err
	})
}

// check demands that the applied files are the first ones we have, unchanged. That covers an
// edited file, a deleted one, and a new one that was put between two old ones.
func check(applied, wanted []migration) error {
	for i, old := range applied {
		if i >= len(wanted) || !slices.ContainsFunc(wanted, func(m migration) bool { return m.name == old.name }) {
			return invalid("migration %s was applied earlier, but its file is missing", old.name)
		}
		if wanted[i].name != old.name {
			return invalid("migration %s comes before %s, which is already applied", wanted[i].name, old.name)
		}
		if wanted[i].sha256 != old.sha256 {
			return invalid("migration %s was changed after it was applied", old.name)
		}
	}
	return nil
}
