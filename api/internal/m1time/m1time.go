// Package m1time reads and writes times in the one format that M1 allows: UTC with exactly
// six fractional digits. Inside the API a time is a whole number of microseconds.
package m1time

import "time"

const layout = "2006-01-02T15:04:05.000000Z"

// M1's range for the boundaries of windows.
var (
	first = time.Date(1999, 12, 31, 0, 0, 0, 0, time.UTC).UnixMicro()
	last  = time.Date(2100, 1, 2, 0, 0, 0, 0, time.UTC).UnixMicro()
)

// Parse accepts only text that Format would write, within M1's range.
func Parse(text string) (int64, bool) {
	t, err := time.Parse(layout, text)
	if err != nil || t.Format(layout) != text {
		return 0, false
	}
	us := t.UnixMicro()
	return us, us >= first && us <= last
}

// Format writes microseconds since the epoch.
func Format(us int64) string { return time.UnixMicro(us).UTC().Format(layout) }

// FormatMilli writes Kafka's times, which have only milliseconds.
func FormatMilli(ms int64) string {
	return time.UnixMilli(ms).UTC().Format("2006-01-02T15:04:05.000Z")
}
