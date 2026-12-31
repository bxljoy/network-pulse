// Package gen builds the deterministic NetworkPulse input file and manifest.
//
// Everything here is a pure function of Config: no clock, no randomness, no
// file access. The same Config always yields the same bytes.
package gen

import (
	"fmt"
	"time"
)

// Bounds from Spec sections 1, 2 and 4.
const (
	MaxObservations = 100_000
	MaxWindows      = 100_000
	MaxIntervalUS   = 86_400_000_000
)

// timeLayout is the only timestamp shape on the wire: exactly six fractional
// digits and a literal Z.
const timeLayout = "2006-01-02T15:04:05.000000Z"

// Supported ranges, as microseconds since the UNIX epoch. Both ends are inclusive.
var (
	eventMin      = mustMicros("2000-01-01T00:00:00.000000Z")
	eventMax      = mustMicros("2099-12-31T23:59:59.999999Z")
	analyticalMin = mustMicros("1999-12-31T00:00:00.000000Z")
	analyticalMax = mustMicros("2100-01-02T00:00:00.000000Z")
)

// Micros is a UTC instant in microseconds since the UNIX epoch.
type Micros int64

// String formats the instant in the wire layout.
func (m Micros) String() string {
	return time.UnixMicro(int64(m)).UTC().Format(timeLayout)
}

// ParseMicros accepts only the exact wire layout. time.Parse alone is too
// lenient (it allows a one-digit hour and a comma before the fraction), so the
// result must also format back to the same text.
func ParseMicros(s string) (Micros, bool) {
	t, err := time.Parse(timeLayout, s)
	if err != nil {
		return 0, false
	}
	m := Micros(t.UnixMicro())
	return m, m.String() == s
}

func mustMicros(s string) Micros {
	m, ok := ParseMicros(s)
	if !ok {
		panic("gen: bad built-in timestamp")
	}
	return m
}

// Config is the complete resolved input of one generation run.
type Config struct {
	DatasetID           string
	Seed                int64
	BaseTime            Micros
	NodeCount           int64
	ObservationsPerNode int64
	IntervalUS          int64
	Region              string
	NetworkDomain       string
	WindowUS            int64
	WindowStart         Micros
	WindowEnd           Micros
}

// ConfigError names the setting that is wrong and why. It never holds the
// supplied value, so it is always safe to print.
type ConfigError struct {
	Setting string
	Problem string
}

func (e *ConfigError) Error() string { return e.Setting + ": " + e.Problem }

func bad(setting, problem string) error {
	return &ConfigError{Setting: setting, Problem: problem}
}

// Validate checks every bound before any output exists.
func (c *Config) Validate() error {
	for _, id := range []struct{ setting, value string }{
		{"dataset-id", c.DatasetID},
		{"region", c.Region},
		{"network-domain", c.NetworkDomain},
	} {
		if !validIdentifier(id.value) {
			return bad(id.setting, "not a valid identifier")
		}
	}
	for _, n := range []struct {
		setting       string
		value, lo, hi int64
	}{
		{"seed", c.Seed, 0, 1<<63 - 1},
		{"node-count", c.NodeCount, 1, MaxObservations},
		{"observations-per-node", c.ObservationsPerNode, 1, MaxObservations},
		{"interval-us", c.IntervalUS, 1, MaxIntervalUS},
		{"window-us", c.WindowUS, 1, MaxIntervalUS},
	} {
		if n.value < n.lo || n.value > n.hi {
			return bad(n.setting, "out of range")
		}
	}
	// Each factor is at most 100000, so this product cannot overflow int64.
	if c.NodeCount*c.ObservationsPerNode > MaxObservations {
		return bad("node-count", "too many observations in total")
	}
	if c.BaseTime < eventMin || c.BaseTime > eventMax {
		return bad("base-time", "outside the event time range")
	}
	if err := c.validateWindow(); err != nil {
		return err
	}
	return c.validateGrid()
}

func (c *Config) validateWindow() error {
	if c.WindowStart < analyticalMin || c.WindowStart > analyticalMax {
		return bad("window-start", "outside the analytical range")
	}
	if c.WindowEnd < analyticalMin || c.WindowEnd > analyticalMax {
		return bad("window-end", "outside the analytical range")
	}
	if c.WindowStart >= c.WindowEnd {
		return bad("window-start", "not before window-end")
	}
	// Both ends are after 1970, so % is the mathematical remainder here.
	if int64(c.WindowStart)%c.WindowUS != 0 {
		return bad("window-start", "not aligned to window-us")
	}
	if int64(c.WindowEnd)%c.WindowUS != 0 {
		return bad("window-end", "not aligned to window-us")
	}
	if int64(c.WindowEnd-c.WindowStart)/c.WindowUS > MaxWindows {
		return bad("window-us", "too many windows")
	}
	return nil
}

// validateGrid checks the first and last interval. Times only grow with
// source_seq, so everything between them is then in range too.
//
// No overflow: the base is below 5e15 and the offset at most 1e5*8.64e10.
func (c *Config) validateGrid() error {
	lastEnd := c.observedAt(c.ObservationsPerNode - 1)
	lastStart := lastEnd - Micros(c.IntervalUS)
	if lastEnd > eventMax {
		return bad("base-time", "a generated time is outside the event time range")
	}
	if c.BaseTime < c.WindowStart || lastStart >= c.WindowEnd {
		return bad("window-start", "a generated interval starts outside the window range")
	}
	return nil
}

// observedAt is the end of interval seq: base + (seq+1)*interval.
func (c *Config) observedAt(seq int64) Micros {
	return c.BaseTime + Micros((seq+1)*c.IntervalUS)
}

// nodeID formats a 1-based node index. %04d is a minimum width, so index 10000
// becomes node-10000 and never loses digits.
func nodeID(index int64) string { return fmt.Sprintf("node-%04d", index) }

// validIdentifier implements ^[A-Za-z0-9_-]{1,64}$.
func validIdentifier(s string) bool {
	if len(s) < 1 || len(s) > 64 {
		return false
	}
	for i := 0; i < len(s); i++ {
		b := s[i]
		switch {
		case b >= 'A' && b <= 'Z', b >= 'a' && b <= 'z', b >= '0' && b <= '9', b == '_', b == '-':
		default:
			return false
		}
	}
	return true
}
