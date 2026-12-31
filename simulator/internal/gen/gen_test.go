package gen

import (
	"bytes"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func golden(t *testing.T, name string) []byte {
	t.Helper()
	b, err := os.ReadFile(filepath.Join("..", "..", "..", "tests", "fixtures", "golden", name))
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func goldenV2Config() Config {
	return Config{
		DatasetID: "golden-gen-v2", Seed: 42, BaseTime: mustMicros("2026-01-01T12:00:00.000000Z"),
		NodeCount: 2, ObservationsPerNode: 3, IntervalUS: 10_000_000,
		Region: "region-1", NetworkDomain: "core", WindowUS: 20_000_000,
		WindowStart: mustMicros("2026-01-01T12:00:00.000000Z"),
		WindowEnd:   mustMicros("2026-01-01T12:00:40.000000Z"),
	}
}

// V01-05: the table published in the verification plan, section 4.
func TestGeneratorVectors(t *testing.T) {
	const absent = -1
	for _, v := range []struct {
		seed, seq                               int64
		bytes, sent, lost, presence, latencyMod uint64
		latency                                 int64
	}{
		{0, 0, 633407, 344, 278, 4, 537697, 537697},
		{42, 0, 71924, 957, 693, 0, 534224, absent},
		{42, 1, 730614, 643, 507, 0, 511982, absent},
		{42, 2, 672766, 806, 433, 3, 901333, 901333},
	} {
		m := generate(v.seed, "node-0001", v.seq)
		if m.bytesDelta != v.bytes || m.packetsSent != v.sent || m.packetsLost != v.lost {
			t.Errorf("seed %d seq %d: got %+v", v.seed, v.seq, m)
		}
		if got := field(v.seed, "node-0001", v.seq, "latency_presence") % 5; got != v.presence {
			t.Errorf("seed %d seq %d: presence %d", v.seed, v.seq, got)
		}
		if got := field(v.seed, "node-0001", v.seq, "latency_value") % 1_000_001; got != v.latencyMod {
			t.Errorf("seed %d seq %d: latency value %d", v.seed, v.seq, got)
		}
		switch {
		case v.latency == absent && m.latencyUS != nil:
			t.Errorf("seed %d seq %d: latency should be null", v.seed, v.seq)
		case v.latency != absent && (m.latencyUS == nil || int64(*m.latencyUS) != v.latency):
			t.Errorf("seed %d seq %d: wrong latency", v.seed, v.seq)
		}
	}
}

func TestIdentityAndPayloadVectors(t *testing.T) {
	const id = "16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87"
	if got := eventID("ds-001", "node-A", 0); got != id {
		t.Errorf("event ID %s", got)
	}
	c := Config{DatasetID: "ds-001", IntervalUS: 10_000_000, Region: "region-1", NetworkDomain: "core"}
	latency := uint64(10)
	o := observation{node: "node-A", eventID: id, observed: "2026-01-01T12:00:10.000000Z",
		measures: measures{100, 10, 1, &latency}}
	if got := hexSHA256(c.appendPayload(nil, &o)); got != "3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1" {
		t.Errorf("payload hash %s", got)
	}
}

func TestGoldenV2Bytes(t *testing.T) {
	out, err := Build(goldenV2Config())
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(out.Input, golden(t, "golden-gen-v2.jsonl")) {
		t.Error("input differs from golden v2")
	}
	if !bytes.Equal(out.Manifest, golden(t, "golden-gen-v2.manifest.json")) {
		t.Error("manifest differs from golden v2")
	}
}

func TestNodeOrder(t *testing.T) {
	for i, want := range map[int64]string{1: "node-0001", 9999: "node-9999", 10000: "node-10000", 100000: "node-100000"} {
		if got := nodeID(i); got != want {
			t.Errorf("node %d: %s", i, got)
		}
	}
}

func TestConfigBounds(t *testing.T) {
	at := func(s string) Micros { return mustMicros(s) }
	for _, tc := range []struct {
		name    string
		edit    func(*Config)
		setting string // empty means valid
	}{
		{"unchanged", func(c *Config) {}, ""},
		{"max seed", func(c *Config) { c.Seed = 1<<63 - 1 }, ""},
		{"negative seed", func(c *Config) { c.Seed = -1 }, "seed"},
		{"64-character ID", func(c *Config) { c.DatasetID = strings.Repeat("a", 64) }, ""},
		{"65-character ID", func(c *Config) { c.DatasetID = strings.Repeat("a", 65) }, "dataset-id"},
		{"empty region", func(c *Config) { c.Region = "" }, "region"},
		{"non-ASCII domain", func(c *Config) { c.NetworkDomain = "k\u00e4rna" }, "network-domain"},
		{"zero nodes", func(c *Config) { c.NodeCount = 0 }, "node-count"},
		{"product exactly at limit", func(c *Config) { c.NodeCount, c.ObservationsPerNode = 100_000, 1 }, ""},
		{"product over limit", func(c *Config) { c.NodeCount, c.ObservationsPerNode = 50_001, 2 }, "node-count"},
		{"zero interval", func(c *Config) { c.IntervalUS = 0 }, "interval-us"},
		{"interval over a day", func(c *Config) { c.IntervalUS = MaxIntervalUS + 1 }, "interval-us"},
		{"base before 2000", func(c *Config) { c.BaseTime = eventMin - 1 }, "base-time"},
		{"base before window", func(c *Config) { c.BaseTime-- }, "window-start"},
		{"last interval starts at window end", func(c *Config) { c.IntervalUS = 20_000_000 }, "window-start"},
		{"last interval crosses window end", func(c *Config) { c.IntervalUS = 19_999_999 }, ""},
		{"empty window", func(c *Config) { c.WindowEnd = c.WindowStart }, "window-start"},
		{"unaligned start", func(c *Config) { c.WindowStart-- }, "window-start"},
		{"unaligned end", func(c *Config) { c.WindowEnd++ }, "window-end"},
		{"window end too late", func(c *Config) { c.WindowEnd = analyticalMax + 20_000_000 }, "window-end"},
		{"100000 windows", func(c *Config) { c.WindowUS = 1_000; c.WindowEnd = c.WindowStart + 100_000_000 }, ""},
		{"100001 windows", func(c *Config) { c.WindowUS = 1_000; c.WindowEnd = c.WindowStart + 100_001_000 }, "window-us"},
		{"ends at the last microsecond", func(c *Config) {
			c.BaseTime, c.IntervalUS = eventMax-3, 1
			c.WindowStart, c.WindowEnd = at("2099-12-31T23:59:40.000000Z"), at("2100-01-01T00:00:00.000000Z")
		}, ""},
		{"ends one microsecond too late", func(c *Config) {
			c.BaseTime, c.IntervalUS = eventMax-2, 1
			c.WindowStart, c.WindowEnd = at("2099-12-31T23:59:40.000000Z"), at("2100-01-01T00:00:00.000000Z")
		}, "base-time"},
	} {
		c := goldenV2Config()
		tc.edit(&c)
		err := c.Validate()
		if tc.setting == "" {
			if err != nil {
				t.Errorf("%s: unexpected error %v", tc.name, err)
			}
			continue
		}
		var ce *ConfigError
		if !errors.As(err, &ce) || ce.Setting != tc.setting {
			t.Errorf("%s: got %v, want an error for %s", tc.name, err, tc.setting)
		}
	}
}

func TestParseMicros(t *testing.T) {
	for _, s := range []string{
		"2000-01-01T00:00:00.000000Z", "2028-02-29T23:59:59.999999Z", "2100-01-02T00:00:00.000000Z",
	} {
		if m, ok := ParseMicros(s); !ok || m.String() != s {
			t.Errorf("%s should round-trip", s)
		}
	}
	for _, s := range []string{
		"", "2026-02-29T00:00:00.000000Z", "2026-01-01T00:00:60.000000Z", "2026-01-01T24:00:00.000000Z",
		"2026-01-01T1:00:00.000000Z", "2026-01-01T01:00:00,000000Z", "2026-01-01T01:00:00.00000Z",
		"2026-01-01T01:00:00.0000000Z", "2026-01-01T01:00:00.000000+00:00", "2026-01-01t01:00:00.000000z",
		" 2026-01-01T01:00:00.000000Z", "2026-01-01T01:00:00Z",
	} {
		if _, ok := ParseMicros(s); ok {
			t.Errorf("%q should be rejected", s)
		}
	}
}
