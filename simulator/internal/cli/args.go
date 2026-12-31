// Package cli parses the np-gen command line.
//
// It does not use the flag package: flag accepts repeated flags, signs, hex
// numbers and underscores, and ignores trailing arguments. All of those are
// usage errors here (plan 7.5).
package cli

import (
	"strconv"

	"networkpulse/simulator/internal/gen"
)

// Options is a fully parsed command line. BaseNow means Config.BaseTime still has
// to be resolved from the clock.
type Options struct {
	Config      gen.Config
	BaseNow     bool
	OutInput    string
	OutManifest string
}

// UsageError names a flag from the fixed list and the kind of problem. It never
// repeats what the user typed.
type UsageError struct {
	Flag    string // empty when no known flag is involved
	Problem string
}

func (e *UsageError) Error() string {
	if e.Flag == "" {
		return "usage error: " + e.Problem
	}
	return "usage error: " + e.Flag + ": " + e.Problem
}

const baseNow = "--base-now"

// valueFlags lists every flag that takes a value, in the order they are checked.
var valueFlags = []string{
	"--dataset-id", "--seed", "--base-time", "--node-count",
	"--observations-per-node", "--interval-us", "--region", "--network-domain",
	"--window-us", "--window-start", "--window-end", "--out-input", "--out-manifest",
}

// Parse reads the arguments after the program name.
func Parse(args []string) (Options, error) {
	values, now, err := collect(args)
	if err != nil {
		return Options{}, err
	}
	_, hasTime := values["--base-time"]
	if now == hasTime {
		return Options{}, &UsageError{"--base-time", "give exactly one of --base-time and --base-now"}
	}
	for _, f := range valueFlags {
		if _, ok := values[f]; !ok && !(f == "--base-time" && now) {
			return Options{}, &UsageError{f, "missing"}
		}
	}

	o := Options{BaseNow: now, OutInput: values["--out-input"], OutManifest: values["--out-manifest"]}
	c := &o.Config
	c.DatasetID = values["--dataset-id"]
	c.Region = values["--region"]
	c.NetworkDomain = values["--network-domain"]
	for _, f := range []struct {
		flag string
		dst  *int64
	}{
		{"--seed", &c.Seed},
		{"--node-count", &c.NodeCount},
		{"--observations-per-node", &c.ObservationsPerNode},
		{"--interval-us", &c.IntervalUS},
		{"--window-us", &c.WindowUS},
	} {
		if *f.dst, err = canonicalInt(f.flag, values[f.flag]); err != nil {
			return Options{}, err
		}
	}
	for _, f := range []struct {
		flag string
		dst  *gen.Micros
	}{
		{"--base-time", &c.BaseTime},
		{"--window-start", &c.WindowStart},
		{"--window-end", &c.WindowEnd},
	} {
		if f.flag == "--base-time" && now {
			continue
		}
		m, ok := gen.ParseMicros(values[f.flag])
		if !ok {
			return Options{}, &UsageError{f.flag, "not a valid timestamp"}
		}
		*f.dst = m
	}
	return o, nil
}

// collect pairs each flag with its value. The token after a value flag is always
// its value, even if it starts with "--".
func collect(args []string) (map[string]string, bool, error) {
	values := make(map[string]string, len(valueFlags))
	now := false
	for i := 0; i < len(args); i++ {
		if args[i] == baseNow {
			if now {
				return nil, false, &UsageError{baseNow, "repeated"}
			}
			now = true
			continue
		}
		name := knownFlag(args[i])
		if name == "" {
			return nil, false, &UsageError{"", "unknown or positional argument"}
		}
		if _, seen := values[name]; seen {
			return nil, false, &UsageError{name, "repeated"}
		}
		i++
		if i == len(args) {
			return nil, false, &UsageError{name, "missing value"}
		}
		values[name] = args[i]
	}
	return values, now, nil
}

func knownFlag(arg string) string {
	for _, f := range valueFlags {
		if arg == f {
			return f
		}
	}
	return ""
}

// canonicalInt accepts only 0 or [1-9][0-9]*. ParseInt alone would also take
// "+1", "-0" and "010".
func canonicalInt(flag, s string) (int64, error) {
	if s == "" || (len(s) > 1 && s[0] == '0') {
		return 0, &UsageError{flag, "not a canonical integer"}
	}
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return 0, &UsageError{flag, "not a canonical integer"}
		}
	}
	n, err := strconv.ParseInt(s, 10, 64)
	if err != nil {
		return 0, &UsageError{flag, "out of range"}
	}
	return n, nil
}
