package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func args(dir string, base ...string) []string {
	a := []string{
		"--dataset-id", "replay", "--seed", "7", "--node-count", "2", "--observations-per-node", "2",
		"--interval-us", "1000000", "--region", "r", "--network-domain", "d", "--window-us", "60000000",
		"--window-start", "2026-03-04T05:06:00.000000Z", "--window-end", "2026-03-04T05:08:00.000000Z",
		"--out-input", filepath.Join(dir, "in"), "--out-manifest", filepath.Join(dir, "man"),
	}
	return append(a, base...)
}

func read(t *testing.T, dir, name string) []byte {
	t.Helper()
	b, err := os.ReadFile(filepath.Join(dir, name))
	if err != nil {
		t.Fatal(err)
	}
	return b
}

// V01-04: a live run can be replayed exactly from its recorded base time.
func TestBaseNowReplay(t *testing.T) {
	calls := 0
	clock := func() time.Time {
		calls++
		return time.Date(2026, 3, 4, 5, 6, 7, 123456789, time.UTC) // nanoseconds are cut to microseconds
	}
	const base = "2026-03-04T05:06:07.123456Z"

	live, replay := t.TempDir(), t.TempDir()
	var stderr bytes.Buffer
	if code := run(args(live, "--base-now"), clock, &stderr); code != 0 {
		t.Fatalf("live run: exit %d: %s", code, stderr.String())
	}
	if calls != 1 {
		t.Errorf("clock read %d times", calls)
	}
	if !strings.Contains(stderr.String(), base) {
		t.Errorf("stderr does not report the base: %q", stderr.String())
	}
	if code := run(args(replay, "--base-time", base), nil, &stderr); code != 0 {
		t.Fatalf("replay: exit %d", code)
	}
	for _, name := range []string{"in", "man"} {
		if !bytes.Equal(read(t, live, name), read(t, replay, name)) {
			t.Errorf("%s differs on replay", name)
		}
	}
	if !bytes.Contains(read(t, live, "man"), []byte(`"mode":"fixed"`)) {
		t.Error("manifest mode is not fixed")
	}
}

func TestFailureExitsFourAndPublishesNothing(t *testing.T) {
	dir := t.TempDir()
	var stderr bytes.Buffer
	// Legal arguments, but every interval starts before the window.
	if code := run(args(dir, "--base-time", "2026-03-04T05:05:00.000000Z"), nil, &stderr); code != 4 {
		t.Errorf("exit %d", code)
	}
	if strings.Contains(stderr.String(), dir) || stderr.Len() == 0 {
		t.Errorf("stderr: %q", stderr.String())
	}
	if entries, _ := os.ReadDir(dir); len(entries) != 0 {
		t.Errorf("files left behind: %v", entries)
	}
}
