package server

import (
	"net/http"
	"net/url"
	"slices"
	"strconv"

	"networkpulse/api/internal/clickhouse"
	"networkpulse/api/internal/m1time"
	"networkpulse/api/internal/registry"
)

const (
	maxWindows   = 1000
	maxLimit     = 200
	defaultLimit = 50
	maxWindowUS  = 86_400_000_000 // M1: one day
)

// invalidParameter names what is wrong. It does not repeat the value.
type invalidParameter string

// parameters returns the query's parameters. Each must be known, and appear once with a value.
func parameters(r *http.Request, known ...string) (map[string]string, invalidParameter) {
	values, err := url.ParseQuery(r.URL.RawQuery)
	if err != nil {
		return nil, "the query is not valid"
	}
	found := map[string]string{}
	for name, all := range values {
		switch {
		case !slices.Contains(known, name):
			return nil, "unknown parameter"
		case len(all) != 1:
			return nil, invalidParameter(name + " must appear once")
		case all[0] == "":
			return nil, invalidParameter(name + " is empty")
		}
		found[name] = all[0]
	}
	return found, ""
}

// positive reads 1 to limit, written in the only usual way: no sign, no leading zero.
func positive(text string, limit int64) (int64, bool) {
	value, err := strconv.ParseInt(text, 10, 64)
	return value, err == nil && value >= 1 && value <= limit && strconv.FormatInt(value, 10) == text
}

type page struct {
	after string
	limit int
}

func parsePage(r *http.Request) (page, invalidParameter) {
	values, problem := parameters(r, "limit", "after")
	if problem != "" {
		return page{}, problem
	}
	result := page{after: values["after"], limit: defaultLimit}
	if text, given := values["limit"]; given {
		limit, ok := positive(text, maxLimit)
		if !ok {
			return page{}, "limit must be 1 to 200"
		}
		result.limit = int(limit)
	}
	if result.after != "" && !registry.Identifier.MatchString(result.after) {
		return page{}, "after is not a valid node_id"
	}
	return result, ""
}

func parseRange(r *http.Request) (clickhouse.Range, invalidParameter) {
	var none clickhouse.Range
	values, problem := parameters(r, "start", "end", "window_us", "region", "network_domain", "node_id")
	if problem != "" {
		return none, problem
	}
	for _, name := range []string{"region", "network_domain", "node_id"} {
		if value := values[name]; value != "" && !registry.Identifier.MatchString(value) {
			return none, invalidParameter(name + " is not valid")
		}
	}
	start, startOK := m1time.Parse(values["start"])
	end, endOK := m1time.Parse(values["end"])
	window, windowOK := positive(values["window_us"], maxWindowUS)
	switch {
	case !startOK || !endOK:
		return none, "start and end are needed, like 2026-01-01T00:00:00.000000Z"
	case !windowOK:
		return none, "window_us must be 1 to 86400000000"
	case start >= end:
		return none, "start must be before end"
	case start%window != 0 || end%window != 0:
		return none, "start and end must be multiples of window_us since 1970"
	case (end-start)/window > maxWindows:
		return none, "more than 1000 windows"
	}
	return clickhouse.Range{DatasetID: r.PathValue("dataset_id"), StartUS: start, EndUS: end, WindowUS: window,
		NodeID: values["node_id"], Region: values["region"], NetworkDomain: values["network_domain"]}, ""
}
