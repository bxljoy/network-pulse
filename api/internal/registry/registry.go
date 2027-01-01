// Package registry owns the PostgreSQL device registry: its migrations, the file import and
// the reads that the API needs.
package registry

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/url"
	"time"

	"github.com/jackc/pgx/v5/pgconn"
)

// Device is the current description of one device. Region and NetworkDomain say where it is
// now, and nothing about where it was when it was observed.
type Device struct {
	NodeID        string
	DisplayName   string
	Region        string
	NetworkDomain string
	Status        string
	CreatedAt     time.Time
	UpdatedAt     time.Time
}

// URL builds the connection string. It contains the password, so it must never be printed.
func URL(address, database, user, password string) string {
	u := url.URL{Scheme: "postgres", User: url.UserPassword(user, password), Host: address,
		Path: "/" + database, RawQuery: "sslmode=disable&connect_timeout=5"}
	return u.String()
}

// Describe turns an error into text that is safe to print. PostgreSQL's own messages can
// contain SQL, and connection errors can contain the connection string, so neither is
// repeated. The five-character code is enough to look the problem up.
func Describe(err error) string {
	var server *pgconn.PgError
	var invalid *InvalidError
	var network *net.OpError
	switch {
	case errors.As(err, &invalid):
		return invalid.Error()
	case errors.As(err, &server):
		return "PostgreSQL error " + server.Code
	case errors.Is(err, context.DeadlineExceeded):
		return "PostgreSQL did not answer in time"
	case errors.Is(err, context.Canceled):
		return "cancelled"
	case errors.As(err, &network):
		return "cannot reach PostgreSQL"
	default:
		return "PostgreSQL client error"
	}
}

// InvalidError is a problem with the user's file or the migration files. Its text is ours.
type InvalidError struct{ text string }

func (e *InvalidError) Error() string { return e.text }

func invalid(format string, args ...any) error {
	return &InvalidError{fmt.Sprintf(format, args...)}
}
