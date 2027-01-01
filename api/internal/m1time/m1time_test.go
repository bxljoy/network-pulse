package m1time

import "testing"

func TestParse(t *testing.T) {
	for text, want := range map[string]bool{
		"1999-12-30T23:59:59.999999Z": false, "1999-12-31T00:00:00.000000Z": true,
		"2100-01-02T00:00:00.000000Z": true, "2100-01-02T00:00:00.000001Z": false, "2026-01-01T00:00:00Z": false,
		"2026-01-01T00:00:00.0000001Z": false, "2026-02-29T00:00:00.000000Z": false, "2026-01-01t00:00:00.000000z": false,
		"": false,
	} {
		us, ok := Parse(text)
		if ok != want || (ok && Format(us) != text) {
			t.Errorf("%q: %v", text, ok)
		}
	}
}
