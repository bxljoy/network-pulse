package server

import (
	"fmt"
	"maps"
	"testing"
	"time"
)

// counted is a Meter that only remembers.
type counted struct{ requests, errors map[string]int }

func (c *counted) Request(route string, status int, _ time.Duration) {
	c.requests[fmt.Sprint(route, " ", status)]++
}
func (c *counted) StoreError(store, kind string) { c.errors[store+" "+kind]++ }

// Each request is counted once, under its pattern, and each store error under its cause (M5).
func TestTheMeterSeesEachRequest(t *testing.T) {
	const device, dataset, list = "GET /v1/devices/{node_id}", "GET /v1/datasets/{dataset_id}/metrics",
		"GET /v1/datasets/{dataset_id}/nodes"
	for _, test := range []struct {
		name, path string
		stores     *stores
		request    string
		failure    string // "": no store error
	}{
		{"health", "/healthz", &stores{}, "GET /healthz 200", ""},
		{"ready", "/readyz", &stores{}, "GET /readyz 200", ""},
		{"not ready", "/readyz", &stores{registry: fails}, "GET /readyz 503", ""},
		{"devices", "/v1/devices", &stores{}, "GET /v1/devices 200", ""},
		{"one device", "/v1/devices/node-000", &stores{}, device + " 200", ""},
		{"no such device", "/v1/devices/other", &stores{}, device + " 404", ""},
		{"metrics", metrics, &stores{}, dataset + " 200", ""},
		{"nodes", nodes, &stores{nodeCount: 1}, list + " 200", ""},
		{"conflict", metrics, &stores{conflicted: true}, dataset + " 409", ""},
		{"no route", "/v1/nothing", &stores{}, "none 404", ""},
		{"devices, no PostgreSQL", "/v1/devices", &stores{registry: fails}, "GET /v1/devices 503", "postgresql unavailable"},
		{"nodes, no PostgreSQL", nodes, &stores{nodeCount: 1, registry: fails}, list + " 503", "postgresql unavailable"},
		{"no ClickHouse", metrics, &stores{clickhouse: "down"}, dataset + " 503", "clickhouse unavailable"},
		{"ClickHouse is busy", nodes, &stores{clickhouse: "202"}, list + " 503", "clickhouse busy"},
		{"too much", metrics, &stores{clickhouse: "158"}, dataset + " 422", "clickhouse too_large"},
		{"panic", "/v1/devices", &stores{registry: panics}, "GET /v1/devices 500", ""},
	} {
		t.Run(test.name, func(t *testing.T) {
			api, _ := start(t, test.stores)
			seen := &counted{map[string]int{}, map[string]int{}}
			api.Meter = seen
			get(api.Handler(), test.path)
			if want := map[string]int{test.request: 1}; !maps.Equal(seen.requests, want) {
				t.Errorf("requests %v, want %v", seen.requests, want)
			}
			want := map[string]int{}
			if test.failure != "" {
				want[test.failure] = 1
			}
			if !maps.Equal(seen.errors, want) {
				t.Errorf("errors %v, want %v", seen.errors, want)
			}
		})
	}
}
