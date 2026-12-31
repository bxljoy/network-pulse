package cli

import (
	"errors"
	"slices"
	"strings"
	"testing"
)

func valid() []string {
	return []string{
		"--dataset-id", "ds", "--seed", "0", "--base-time", "2026-01-01T12:00:00.000000Z",
		"--node-count", "1", "--observations-per-node", "1", "--interval-us", "10",
		"--region", "r", "--network-domain", "d", "--window-us", "10",
		"--window-start", "2026-01-01T12:00:00.000000Z", "--window-end", "2026-01-01T12:01:00.000000Z",
		"--out-input", "in", "--out-manifest", "man",
	}
}

// with replaces the value of one flag.
func with(flag, value string) []string {
	a := valid()
	a[slices.Index(a, flag)+1] = value
	return a
}

// without removes one flag and its value.
func without(flag string) []string {
	a := valid()
	i := slices.Index(a, flag)
	return slices.Delete(a, i, i+2)
}

func TestParseAccepts(t *testing.T) {
	if _, err := Parse(valid()); err != nil {
		t.Fatal(err)
	}
	// A value may look like a flag: "--x" is a legal identifier.
	o, err := Parse(with("--region", "--x"))
	if err != nil || o.Config.Region != "--x" {
		t.Errorf("flag-like value: %v %q", err, o.Config.Region)
	}
	// --base-now takes no value, so the next token is read as a flag.
	o, err = Parse(append([]string{"--base-now"}, without("--base-time")...))
	if err != nil || !o.BaseNow {
		t.Errorf("--base-now: %v", err)
	}
	if o, err := Parse(with("--seed", "9223372036854775807")); err != nil || o.Config.Seed != 1<<63-1 {
		t.Errorf("max seed: %v", err)
	}
}

func TestParseRejects(t *testing.T) {
	cases := map[string][]string{
		"nothing":          nil,
		"repeated":         append(valid(), "--seed", "0"),
		"repeated switch":  append(without("--base-time"), "--base-now", "--base-now"),
		"unknown":          append(valid(), "--SECRET", "x"),
		"positional":       append(valid(), "SECRET"),
		"no value":         append(without("--seed"), "--seed"),
		"both bases":       append(valid(), "--base-now"),
		"neither base":     without("--base-time"),
		"flag as integer":  append(without("--seed"), "--seed", "--base-now"),
		"help":             {"--help"},
		"double dash":      append(valid(), "--"),
		"single dash form": append(without("--seed"), "-seed", "0"),
		"equals form":      append(without("--seed"), "--seed=0"),
		"bad timestamp":    with("--window-end", "SECRET"),
	}
	for _, n := range []string{"", "+1", "-0", "-1", "010", "0x10", "1_000", "1.0", "1e3", " 1", "9223372036854775808", strings.Repeat("9", 400)} {
		cases["integer "+n] = with("--seed", n)
	}
	for _, f := range valueFlags {
		cases["missing "+f] = without(f)
	}
	for name, args := range cases {
		_, err := Parse(args)
		var u *UsageError
		if !errors.As(err, &u) {
			t.Errorf("%s: got %v, want a usage error", name, err)
		} else if strings.Contains(err.Error(), "SECRET") {
			t.Errorf("%s: the message repeats a supplied value", name)
		}
	}
}
