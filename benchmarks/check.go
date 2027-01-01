package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
)

// checkStored reads every row back (specification, 7.2 step 3). The client rebuilds M1's hash
// from the stored columns, so an equal hash means equal fields. It returns the physical rows.
func checkStored(s Store, input []Row, copies bool) (int, error) {
	position := make(map[hash]int, len(input))
	for i := range input {
		position[input[i].Event] = i
	}
	seen := make([]bool, len(input))
	stored, distinct := 0, 0
	err := s.Read(func(r *Row) error {
		stored++
		i, known := position[r.Event]
		switch {
		case !known:
			return fmt.Errorf("%w: event %x was never sent", errDifferent, r.Event[:6])
		case r.payloadHash() != r.Payload || r.Payload != input[i].Payload || r.Start != r.Observed-r.Interval:
			return fmt.Errorf("%w: event %x has other values", errDifferent, r.Event[:6])
		case seen[i] && !copies:
			return fmt.Errorf("%w: event %x is stored twice", errDifferent, r.Event[:6])
		case !seen[i]:
			seen[i] = true
			distinct++
		}
		return nil
	})
	if err == nil && distinct != len(input) {
		err = fmt.Errorf("%w: %d of %d events are missing", errDifferent, len(input)-distinct, len(input))
	}
	return stored, err
}

// checkAnswers asks every question with all ten parameter sets.
func checkAnswers(s Store, d *Dataset, queries []string) error {
	for _, q := range queries {
		for i := 0; i < 10; i++ {
			p := d.params(q, i)
			got, err := s.Ask(0, q, p)
			if err == nil {
				err = sameAnswer(got, d.expected(q, p))
			}
			if err != nil {
				return fmt.Errorf("%s, parameter set %d: %w", q, i, err)
			}
			if p == (Params{}) {
				break // no parameters, so one answer is enough
			}
		}
	}
	return nil
}

// --- Approved fixtures (step 4) ---

type fixture struct {
	name                string
	rows, first, second []Row // all valid lines; only the first line of each event; the others
	window              int64
	answers             []Aggregate
	conflicts           []string
}

func loadFixtures() ([]fixture, error) {
	cases, err := filepath.Glob(filepath.Join(root, "tests", "fixtures", "curated", "*", "case.json"))
	if err != nil {
		return nil, err
	}
	var out []fixture
	for _, path := range cases {
		var c struct {
			Files struct{ Input, Manifest, Expected string }
		}
		var manifest struct {
			Window string `json:"window_us"`
		}
		var expected struct {
			Status         string
			Aggregates     []Aggregate
			Reconciliation struct {
				Attempts []struct {
					Actual *struct{ Disposition string }
				}
				Conflicts []struct {
					Event string `json:"event_id"`
				}
			}
		}
		read := func(name string, into any) error {
			data, err := os.ReadFile(filepath.Join(filepath.Dir(path), name))
			if err != nil {
				return err
			}
			return json.Unmarshal(data, into)
		}
		if err := read("case.json", &c); err != nil {
			return nil, err
		}
		if c.Files.Input == "" || c.Files.Manifest == "" || c.Files.Expected == "" {
			continue
		}
		if err := read(c.Files.Expected, &expected); err != nil {
			return nil, err
		}
		if expected.Status != "complete" && expected.Status != "conflicted" {
			continue
		}
		if err := read(c.Files.Manifest, &manifest); err != nil {
			return nil, err
		}
		f := fixture{name: filepath.Base(filepath.Dir(path)), window: mustInt(manifest.Window), answers: expected.Aggregates}
		for _, conflict := range expected.Reconciliation.Conflicts {
			f.conflicts = append(f.conflicts, conflict.Event)
		}
		slices.Sort(f.conflicts)
		data, err := os.ReadFile(filepath.Join(filepath.Dir(path), c.Files.Input))
		if err != nil {
			return nil, err
		}
		lines := strings.Split(string(data), "\n")
		names, seen := map[string]string{}, map[hash]bool{}
		for i, attempt := range expected.Reconciliation.Attempts {
			if attempt.Actual == nil || attempt.Actual.Disposition == "INVALID" {
				continue
			}
			r, err := parseRow([]byte(strings.TrimSuffix(lines[i], "\r")), names)
			if err != nil {
				return nil, fmt.Errorf("%s: %w", f.name, err)
			}
			f.rows = append(f.rows, r)
			if seen[r.Event] {
				f.second = append(f.second, r)
			} else {
				f.first = append(f.first, r)
			}
			seen[r.Event] = true
		}
		if len(f.rows) > 0 { // seven complete fixtures have no observations
			out = append(out, f)
		}
	}
	return out, nil
}

// checkFixtures runs all fixtures in one track and returns how many were equal and refused.
func checkFixtures(s Store, track string, columnstore bool) (complete, refused int, err error) {
	fixtures, err := loadFixtures()
	if err != nil {
		return 0, 0, err
	}
	defer s.SetWindow(windowUS)
	for _, f := range fixtures {
		rows := f.rows
		if track == "a" {
			if len(f.conflicts) > 0 {
				continue // track A promises nothing about them
			}
			rows = f.first
		}
		problem := func(err error) error { return fmt.Errorf("fixture %s, track %s: %w", f.name, track, err) }
		if err := s.Create(Schema{Track: track, Class: "W"}); err != nil {
			return 0, 0, problem(err)
		}
		// Two batches, so that a copy meets a row that is already stored.
		load := [][]byte{s.Encode(f.first)}
		if track == "b" && len(f.second) > 0 {
			load = append(load, s.Encode(f.second))
		}
		if _, err := s.Load(load); err != nil {
			return 0, 0, problem(err)
		}
		if columnstore {
			if _, err := s.(*pg).Convert(); err != nil {
				return 0, 0, problem(err)
			}
		}
		if track == "b" {
			// The conflict check comes before any metric.
			got, err := s.Ask(0, "q5", Params{})
			if err == nil {
				err = sameAnswer(got, f.conflicts)
			}
			if err != nil {
				return 0, 0, problem(err)
			}
			if len(got) > 0 {
				refused++
				continue
			}
		}
		s.SetWindow(f.window)
		for _, q := range []string{"q3", "q4"} {
			got, err := s.Ask(0, q, Params{})
			if err == nil {
				err = sameAnswer(got, windowLines(rows[0].Region, f.answers, q == "q4"))
			}
			if err != nil {
				return 0, 0, problem(fmt.Errorf("%s: %w", q, err))
			}
		}
		complete++
	}
	return complete, refused, nil
}

// --- Deliberate errors (AC5). Each must be noticed. ---

func checkFaults(s Store, d *Dataset) (map[string]string, error) {
	caught := map[string]string{}
	load := func(rows []Row) error {
		if err := s.Create(Schema{Track: "a", Class: "W"}); err != nil {
			return err
		}
		_, err := s.Load([][]byte{s.Encode(rows)})
		return err
	}
	expect := func(name string, err error) error {
		if err == nil {
			return fmt.Errorf("the harness did not notice: %s", name)
		}
		caught[name] = err.Error()
		return nil
	}

	// 1 and 2: right data, wrong SQL.
	if err := load(d.Rows); err != nil {
		return nil, err
	}
	_, clickhouse := s.(*ch)
	closed := []string{"interval_start < $2", "interval_start <= $2"}
	// Both replacements are the interpolating percentile, turned back into a whole number.
	continuous := []string{"percentile_disc(ARRAY[0.95, 0.99]) WITHIN GROUP (ORDER BY latency_us)",
		"(percentile_cont(ARRAY[0.95, 0.99]) WITHIN GROUP (ORDER BY latency_us))::bigint[]"}
	if clickhouse {
		closed = []string{"interval_start < from", "interval_start <= from"}
		continuous = []string{"sorted[intDiv(95 * length(sorted) + 99, 100)]",
			"toInt64(round(arrayReduce('quantileExactInclusive(0.95)', sorted)))"}
	}
	for _, fault := range []struct {
		name, query string
		swap        []string
	}{{"closed end of the range", "q1", closed}, {"interpolating percentile", "q4", continuous}} {
		s.ReplaceSQL(fault.swap[0], fault.swap[1])
		err := checkAnswers(s, d, []string{fault.query})
		s.ReplaceSQL("", "")
		if err != nil && !strings.Contains(err.Error(), ", want ") {
			return nil, fmt.Errorf("%s: this is not a wrong answer: %w", fault.name, err)
		}
		if err := expect(fault.name, err); err != nil {
			return nil, err
		}
	}

	// 3 to 5: right SQL, wrong data. Both the answers and the stored rows must show it.
	middle := len(d.Rows) / 2
	changed := slices.Clone(d.Rows)
	changed[middle].Bytes++ // the payload hash stays, as if a store had damaged one value
	for name, rows := range map[string][]Row{
		"one row missing":   slices.Delete(slices.Clone(d.Rows), middle, middle+1),
		"one row twice":     append(slices.Clone(d.Rows), d.Rows[middle]),
		"one value changed": changed,
	} {
		if err := load(rows); err != nil {
			return nil, err
		}
		_, err := checkStored(s, d.Rows, false)
		if err := expect(name+", stored rows", err); err != nil {
			return nil, err
		}
		if err := expect(name+", answers", checkAnswers(s, d, []string{"q3"})); err != nil {
			return nil, err
		}
	}
	return caught, nil
}

// conflictRows returns two new versions of stored events: one with another value, and one in
// which only the time differs, which a key of (event_id, interval_start) would not see.
func conflictRows(d *Dataset) ([]Row, []string) {
	value, moved := d.Rows[10], d.Rows[20]
	value.Bytes++
	moved.Observed += hour
	moved.Start += hour
	out := []Row{value, moved}
	var events []string
	for i := range out {
		out[i].Payload = out[i].payloadHash()
		events = append(events, hex.EncodeToString(out[i].Event[:]))
	}
	slices.Sort(events)
	return out, events
}
