package registry

import (
	"errors"
	"strings"
	"testing"

	"github.com/jackc/pgx/v5/pgconn"
)

const good = `{"node_id":"n1","display_name":"Näcka 1","region":"r1","network_domain":"core","status":"active"}`

func TestParse(t *testing.T) {
	if got, err := parse([]byte("[" + good + "]")); err != nil || len(got) != 1 || got[0].DisplayName != "Näcka 1" {
		t.Fatalf("a valid file: %v, %v", got, err)
	}
	if got, err := parse([]byte("[]")); err != nil || len(got) != 0 {
		t.Fatalf("an empty list: %v, %v", got, err)
	}
	for name, file := range map[string]string{
		"not JSON":        `[`,
		"null":            `null`,
		"not a list":      good,
		"text at the end": "[" + good + "] x",
		"unknown field":   `[` + strings.Replace(good, `"region"`, `"colour":"red","region"`, 1) + `]`,
		"other case":      `[` + strings.Replace(good, `"region"`, `"Region"`, 1) + `]`,
		"repeated key":    `[` + strings.Replace(good, `"region"`, `"region":"r0","region"`, 1) + `]`,
		"repeated device": `[` + good + `,` + good + `]`,
		"missing field":   `[{"node_id":"n1"}]`,
		"bad node":        `[` + strings.Replace(good, `"n1"`, `"n 1"`, 1) + `]`,
		"bad region":      `[` + strings.Replace(good, `"r1"`, `"r|1"`, 1) + `]`,
		"bad domain":      `[` + strings.Replace(good, `"core"`, `""`, 1) + `]`,
		"bad status":      `[` + strings.Replace(good, `"active"`, `"broken"`, 1) + `]`,
		"long name":       `[` + strings.Replace(good, `Näcka 1`, strings.Repeat("ä", 101), 1) + `]`,
		"control char":    `[` + strings.Replace(good, `Näcka 1`, `a\u0000b`, 1) + `]`,
		"too many":        `[` + strings.Repeat(`{},`, maxDevices) + `{}]`,
	} {
		var problem *InvalidError
		if _, err := parse([]byte(file)); !errors.As(err, &problem) {
			t.Errorf("%s: accepted, or the wrong kind of error: %v", name, err)
		}
	}
}

func TestDescribeHidesDetails(t *testing.T) {
	for _, err := range []error{
		&pgconn.PgError{Code: "42P01", Message: `relation "secret" does not exist`, InternalQuery: "SELECT secret"},
		errors.New("failed to connect to postgres://np_owner:secret@127.0.0.1"),
	} {
		if text := Describe(err); strings.Contains(text, "secret") {
			t.Errorf("leaks: %s", text)
		}
	}
}
