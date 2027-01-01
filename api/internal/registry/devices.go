package registry

import (
	"context"
	"encoding/json/v2"
	"io"
	"os"
	"regexp"
	"unicode"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

const (
	maxDevices  = 10_000
	maxFileSize = 4 << 20
)

// Identifier is M1's rule for the names of nodes, regions, domains and datasets.
var Identifier = regexp.MustCompile(`^[A-Za-z0-9_-]{1,64}$`)

type fileDevice struct {
	NodeID        string `json:"node_id"`
	DisplayName   string `json:"display_name"`
	Region        string `json:"region"`
	NetworkDomain string `json:"network_domain"`
	Status        string `json:"status"`
}

// ReadFile reads and checks a whole device file. Nothing reaches the database before every
// device in it is valid.
func ReadFile(path string) ([]Device, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, invalid("cannot open the device file")
	}
	defer file.Close()
	data, err := io.ReadAll(io.LimitReader(file, maxFileSize+1))
	if err != nil {
		return nil, invalid("cannot read the device file")
	}
	if len(data) > maxFileSize {
		return nil, invalid("the device file is larger than 4 MiB")
	}
	return parse(data)
}

func parse(data []byte) ([]Device, error) {
	// Version 2 of the JSON package also refuses repeated keys, and compares names exactly.
	var entries []fileDevice
	if err := json.Unmarshal(data, &entries, json.RejectUnknownMembers(true)); err != nil {
		return nil, invalid("the device file is not a JSON list of devices with the known fields")
	}
	if entries == nil { // the text was null; an empty list is not nil
		return nil, invalid("the device file is not a JSON list")
	}
	if len(entries) > maxDevices {
		return nil, invalid("the device file has more than %d devices", maxDevices)
	}
	seen := make(map[string]bool, len(entries))
	devices := make([]Device, 0, len(entries))
	for i, e := range entries {
		switch {
		case !Identifier.MatchString(e.NodeID):
			return nil, invalid("device %d: node_id is missing or not valid", i+1)
		case seen[e.NodeID]:
			return nil, invalid("device %d: this node_id appears twice", i+1)
		case !validName(e.DisplayName):
			return nil, invalid("device %d: display_name needs 1 to 100 printable characters", i+1)
		case !Identifier.MatchString(e.Region):
			return nil, invalid("device %d: region is missing or not valid", i+1)
		case !Identifier.MatchString(e.NetworkDomain):
			return nil, invalid("device %d: network_domain is missing or not valid", i+1)
		case e.Status != "active" && e.Status != "maintenance" && e.Status != "retired":
			return nil, invalid("device %d: status must be active, maintenance or retired", i+1)
		}
		seen[e.NodeID] = true
		devices = append(devices, Device{NodeID: e.NodeID, DisplayName: e.DisplayName, Region: e.Region,
			NetworkDomain: e.NetworkDomain, Status: e.Status})
	}
	return devices, nil
}

func validName(name string) bool {
	for _, r := range name {
		if !unicode.IsPrint(r) {
			return false
		}
	}
	return name != "" && utf8.RuneCountInString(name) <= 100
}

// Import inserts or updates all devices with one statement, so it happens completely or not
// at all. It returns how many were new or really changed; only those get a new updated_at.
func Import(ctx context.Context, conn *pgx.Conn, devices []Device) (int64, error) {
	columns := make([][]string, 5)
	for _, d := range devices {
		for i, value := range []string{d.NodeID, d.DisplayName, d.Region, d.NetworkDomain, d.Status} {
			columns[i] = append(columns[i], value)
		}
	}
	tag, err := conn.Exec(ctx, `
		INSERT INTO devices (node_id, display_name, region, network_domain, status)
		SELECT * FROM unnest($1::text[], $2::text[], $3::text[], $4::text[], $5::text[])
		ON CONFLICT (node_id) DO UPDATE SET
			display_name = EXCLUDED.display_name, region = EXCLUDED.region,
			network_domain = EXCLUDED.network_domain, status = EXCLUDED.status, updated_at = now()
		WHERE (devices.display_name, devices.region, devices.network_domain, devices.status)
			IS DISTINCT FROM
			(EXCLUDED.display_name, EXCLUDED.region, EXCLUDED.network_domain, EXCLUDED.status)`,
		columns[0], columns[1], columns[2], columns[3], columns[4])
	return tag.RowsAffected(), err
}

// Querier is the part of a connection or a pool that the reads need.
type Querier interface {
	Query(ctx context.Context, sql string, args ...any) (pgx.Rows, error)
	Exec(ctx context.Context, sql string, args ...any) (pgconn.CommandTag, error)
}

const selectDevice = `SELECT node_id, display_name, region, network_domain, status, created_at, updated_at FROM devices `

func collect(rows pgx.Rows, err error) ([]Device, error) {
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Device])
}

// List returns at most limit devices whose node_id comes after the given one. Starting from
// a key and not from a row number means that new devices cannot shift the pages.
func List(ctx context.Context, db Querier, after string, limit int) ([]Device, error) {
	return collect(db.Query(ctx, selectDevice+`WHERE node_id > $1 ORDER BY node_id LIMIT $2`, after, limit))
}

// Find returns the devices that exist among the given names, in no particular order.
func Find(ctx context.Context, db Querier, nodeIDs []string) ([]Device, error) {
	return collect(db.Query(ctx, selectDevice+`WHERE node_id = ANY($1)`, nodeIDs))
}
