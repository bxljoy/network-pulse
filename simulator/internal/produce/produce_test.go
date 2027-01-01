package produce

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSplitLinesFollowsM1(t *testing.T) {
	cases := map[string][]string{
		"":          {},
		"a\nb\n":    {"a", "b"},
		"a\nb":      {"a", "b"},
		"a\r\nb\r":  {"a", "b\r"}, // a CR without LF is content
		"a\r\r\n":   {"a\r"},      // only one CR belongs to the ending
		"\n\na\n":   {"", "", "a"},
		"a\rb\r\n":  {"a\rb"},
		"a\n\r\n\n": {"a", "", ""},
	}
	for data, want := range cases {
		got, err := splitLines([]byte(data))
		if err != nil || len(got) != len(want) {
			t.Errorf("%q: got %q, %v", data, got, err)
			continue
		}
		for i := range want {
			if string(got[i]) != want[i] {
				t.Errorf("%q line %d: got %q, want %q", data, i, got[i], want[i])
			}
			if got[i] == nil {
				t.Errorf("%q line %d is nil and would become a null message", data, i)
			}
		}
	}
}

func TestLimitsAreCheckedForTheWholeFile(t *testing.T) {
	long := strings.Repeat("x", maxLineBytes)
	cases := []struct {
		name, data string
		want       error
	}{
		{"longest line", "a\n" + long + "\n", nil},
		{"last line too long", "a\n" + long + "x", errLongLine},
		{"most lines", strings.Repeat("\n", maxLines), nil},
		{"one line too many", strings.Repeat("\n", maxLines) + "a", errLines},
	}
	for _, c := range cases {
		if _, err := ReadInput(strings.NewReader(c.data)); !errors.Is(err, c.want) {
			t.Errorf("%s: got %v, want %v", c.name, err, c.want)
		}
	}
	if in, _ := ReadInput(strings.NewReader("")); in.SHA256 != "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" {
		t.Errorf("hash of the empty file: %s", in.SHA256)
	}
}

func TestKey(t *testing.T) {
	cases := map[string]string{
		`{"node_id":"node-1"}`: "node-1", `{"node_id":7}`: "", `{"NODE_ID":"x"}`: "",
		`{}`: "", `[]`: "", ``: "", `{"node_id":`: "", `null`: "",
	}
	for line, want := range cases {
		if got := key([]byte(line)); string(got) != want {
			t.Errorf("%s: got %q, want %q", line, got, want)
		}
	}
}

func TestParseOptions(t *testing.T) {
	good := []string{"--input", "i", "--dataset-id", "d", "--run-id", "r", "--brokers", "b", "--report", "p"}
	if o, err := ParseOptions(good); err != nil || o.RunID != "r" {
		t.Fatal(o, err)
	}
	bad := map[string][]string{
		"nothing":     nil,
		"missing":     good[:8],
		"no value":    good[:9],
		"repeated":    append(append([]string{}, good...), "--input", "x"),
		"unknown":     append(append([]string{}, good...), "--SECRET", "x"),
		"bad dataset": append([]string{"--dataset-id", "SECRET value"}, append(append([]string{}, good[:2]...), good[4:]...)...),
		"line break":  append([]string{"--dataset-id", "d\n"}, append(append([]string{}, good[:2]...), good[4:]...)...),
	}
	for name, args := range bad {
		_, err := ParseOptions(args)
		var usage *UsageError
		if !errors.As(err, &usage) || strings.Contains(err.Error(), "SECRET") {
			t.Errorf("%s: got %v", name, err)
		}
	}
}

func TestReportIsNeverReplaced(t *testing.T) {
	path := filepath.Join(t.TempDir(), "report.json")
	if err := WriteReport(path, Report{RunID: "first"}); err != nil {
		t.Fatal(err)
	}
	if WriteReport(path, Report{RunID: "second"}) == nil {
		t.Error("the second report replaced the first")
	}
	data, _ := os.ReadFile(path)
	if !strings.Contains(string(data), "first") {
		t.Errorf("got %s", data)
	}
	if left, _ := filepath.Glob(filepath.Join(filepath.Dir(path), ".np-produce-*")); len(left) > 0 {
		t.Errorf("temporary files left: %v", left)
	}
}
