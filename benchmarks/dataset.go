package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math/big"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

// Tier is one size of the dataset: ten parts of ten devices. Only the sampling differs.
type Tier struct {
	Name       string
	PerNode    int
	IntervalUS int64
	Base       int64 // event time of the first interval
}

const (
	parts        = 10
	nodesPerPart = 10
	windowUS     = hour
	benchBase    = int64(1_767_225_600) * second // 2026-01-01T00:00:00Z
)

var tiers = map[string]Tier{
	"10k":  {"10k", 100, hour, benchBase},
	"100k": {"100k", 1_000, hour / 6, benchBase},
	"1m":   {"1m", 10_000, 60 * second, benchBase},
}

func (t Tier) Records() int { return parts * nodesPerPart * t.PerNode }

func partName(tier string, part int) string { return fmt.Sprintf("bench-%s-%02d", tier, part) }

// Aggregate is one window of an M1 result. np-eval and the approved fixtures use this form.
type Aggregate struct {
	Start   string  `json:"window_start"`
	Count   string  `json:"observation_count"`
	Bytes   string  `json:"bytes_sum"`
	Sent    string  `json:"packets_sent_sum"`
	Lost    string  `json:"packets_lost_sum"`
	Samples string  `json:"sample_count"`
	Latency string  `json:"latency_sum_us"`
	P95     *string `json:"latency_p95_us"`
	P99     *string `json:"latency_p99_us"`
}

// Dataset is the input in arrival order, with the answers that np-eval gave for each part.
type Dataset struct {
	Tier     Tier
	Rows     []Row
	Expected map[string][]Aggregate // by region; a region is a part
	answers  map[string][]string
}

type partRecord struct {
	Part        string `json:"part"`
	Command     string `json:"command"`
	InputSHA256 string `json:"input_sha256"`
	InputBytes  int    `json:"input_bytes"`
	Status      string `json:"np_eval_status"`
}

// makeDataset runs the unchanged np-gen and np-eval once for each part. Files that exist and
// have the recorded hash are kept.
func makeDataset(t Tier, again bool) ([]partRecord, error) {
	dir := filepath.Join(root, "data", "bench", t.Name)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	var records []partRecord
	for part := 1; part <= parts; part++ {
		name := partName(t.Name, part)
		input, manifest := filepath.Join(dir, name+".jsonl"), filepath.Join(dir, name+".manifest.json")
		answers := filepath.Join(dir, name+".aggregates.json")
		domain := []string{"core", "edge"}[part%2]
		args := []string{"--dataset-id", name, "--seed", strconv.Itoa(1000 + part), "--base-time", formatTime(t.Base),
			"--node-count", strconv.Itoa(nodesPerPart), "--observations-per-node", strconv.Itoa(t.PerNode),
			"--interval-us", strconv.FormatInt(t.IntervalUS, 10), "--region", fmt.Sprintf("region-%02d", part),
			"--network-domain", domain, "--window-us", strconv.FormatInt(windowUS, 10),
			"--window-start", formatTime(t.Base), "--window-end", formatTime(t.Base + 7*day)}
		record := partRecord{Part: name, Command: "np-gen " + strings.Join(args, " "), Status: "complete"}
		if again {
			os.Remove(answers)
		}
		if _, err := os.Stat(answers); err != nil {
			os.Remove(input) // np-gen never overwrites
			os.Remove(manifest)
			if out, err := exec.Command(filepath.Join(root, "build", "np-gen"),
				append(args, "--out-input", input, "--out-manifest", manifest)...).CombinedOutput(); err != nil {
				return nil, fmt.Errorf("np-gen: %w: %s", err, out)
			}
			result, err := exec.Command(filepath.Join(root, "build", "np-eval"), "--manifest", manifest, "--input", input).Output()
			if err != nil {
				return nil, fmt.Errorf("np-eval does not accept %s: %w", name, err)
			}
			var r struct {
				Status     string
				Aggregates json.RawMessage
			}
			if err := json.Unmarshal(result, &r); err != nil || r.Status != "complete" {
				return nil, fmt.Errorf("np-eval: %s is %q: %v", name, r.Status, err)
			}
			if err := os.WriteFile(answers, r.Aggregates, 0o644); err != nil {
				return nil, err
			}
			os.Remove(manifest) // the largest file, and not needed any more
		}
		data, err := os.ReadFile(input)
		if err != nil {
			return nil, err
		}
		sum := sha256.Sum256(data)
		record.InputSHA256, record.InputBytes = hex.EncodeToString(sum[:]), len(data)
		records = append(records, record)
	}
	return records, nil
}

// inputBytes is the size of a tier's input files, as recorded in dataset.json. The files
// themselves may have been deleted.
func inputBytes(tier string) (float64, error) {
	text, err := os.ReadFile(filepath.Join(root, "benchmarks", "dataset.json"))
	if err != nil {
		return 0, err
	}
	var all map[string][]partRecord
	if err := json.Unmarshal(text, &all); err != nil {
		return 0, err
	}
	total := 0
	for _, record := range all[tier] {
		total += record.InputBytes
	}
	if total == 0 {
		return 0, fmt.Errorf("dataset.json has no input sizes for %s", tier)
	}
	return float64(total), nil
}

func loadDataset(t Tier) (*Dataset, error) {
	d := &Dataset{Tier: t, Rows: make([]Row, 0, t.Records()), Expected: map[string][]Aggregate{}}
	names := map[string]string{}
	for part := 1; part <= parts; part++ {
		base := filepath.Join(root, "data", "bench", t.Name, partName(t.Name, part))
		data, err := os.ReadFile(base + ".jsonl")
		if err != nil {
			return nil, err
		}
		lines := bufio.NewScanner(bytes.NewReader(data))
		for lines.Scan() {
			r, err := parseRow(lines.Bytes(), names)
			if err != nil {
				return nil, err
			}
			d.Rows = append(d.Rows, r)
		}
		text, err := os.ReadFile(base + ".aggregates.json")
		if err != nil {
			return nil, err
		}
		var windows []Aggregate
		if err := json.Unmarshal(text, &windows); err != nil {
			return nil, err
		}
		d.Expected[fmt.Sprintf("region-%02d", part)] = windows
	}
	if len(d.Rows) != t.Records() {
		return nil, fmt.Errorf("%d records instead of %d", len(d.Rows), t.Records())
	}
	// Arrival order: by time, and within one moment by device. Every engine gets this order.
	sort.SliceStable(d.Rows, func(i, j int) bool {
		a, b := &d.Rows[i], &d.Rows[j]
		if a.Start != b.Start {
			return a.Start < b.Start
		}
		if a.Dataset != b.Dataset {
			return a.Dataset < b.Dataset
		}
		return a.Node < b.Node
	})
	return d, nil
}

func batches(rows []Row, size int) [][]Row {
	var out [][]Row
	for len(rows) > size {
		out, rows = append(out, rows[:size]), rows[size:]
	}
	return append(out, rows)
}

// --- Queries and their expected answers ---

// Params of one question. Only Q1 and Q2 use them.
type Params struct {
	Start, End    int64
	Dataset, Node string
}

var allQueries = []string{"q1", "q2", "q3", "q4"}

// kinds describes the columns of each answer, see appendCell.
var kinds = map[string]string{"q1": "isssis", "q2": "tiiiin", "q3": "stisssis", "q4": "stisssisnn", "q5": "s"}

var q1Hours = []int64{3, 17, 29, 38, 46, 55, 63, 74, 88, 97}
var q2Hours = []int64{0, 5, 12, 24, 30, 41, 48, 60, 70, 76}

// params returns the i-th question. The hours exist in every tier, which all cover 100 hours.
func (d *Dataset) params(query string, i int) Params {
	i %= 10
	switch query {
	case "q1":
		start := d.Tier.Base + q1Hours[i]*hour
		return Params{Start: start, End: start + hour}
	case "q2":
		start := d.Tier.Base + q2Hours[i]*hour
		return Params{Start: start, End: start + day, Dataset: partName(d.Tier.Name, i+1), Node: fmt.Sprintf("node-%04d", (i*7)%10+1)}
	}
	return Params{}
}

// answer is expected with a memory, so that a measurement does not compute it again.
func (d *Dataset) answer(query string, i int) []string {
	key := fmt.Sprint(query, d.params(query, i))
	if known, ok := d.answers[key]; ok {
		return known
	}
	if d.answers == nil {
		d.answers = map[string][]string{}
	}
	d.answers[key] = d.expected(query, d.params(query, i))
	return d.answers[key]
}

// expected gives the right answer without any database. Q1, Q3 and Q4 come from np-eval,
// Q2 from the input itself.
func (d *Dataset) expected(query string, p Params) []string {
	switch query {
	case "q1":
		var count, samples int64
		sums := [4]big.Int{}
		for _, windows := range d.Expected {
			for _, w := range windows {
				if start, _ := parseTime(w.Start); start < p.Start || start >= p.End {
					continue
				}
				count += mustInt(w.Count)
				samples += mustInt(w.Samples)
				for i, text := range []string{w.Bytes, w.Sent, w.Lost, w.Latency} {
					v, _ := new(big.Int).SetString(text, 10)
					sums[i].Add(&sums[i], v)
				}
			}
		}
		return []string{fmt.Sprintf("%d|%s|%s|%s|%d|%s", count, &sums[0], &sums[1], &sums[2], samples, &sums[3])}
	case "q2":
		var out []string
		for i := range d.Rows {
			r := &d.Rows[i]
			if r.Dataset == p.Dataset && r.Node == p.Node && r.Start >= p.Start && r.Start < p.End {
				latency := "null"
				if r.HasLatency {
					latency = strconv.FormatInt(r.Latency, 10)
				}
				out = append(out, fmt.Sprintf("%d|%d|%d|%d|%d|%s", r.Start, r.Seq, r.Bytes, r.Sent, r.Lost, latency))
			}
		}
		return out
	case "q3", "q4":
		regions := make([]string, 0, len(d.Expected))
		for region := range d.Expected {
			regions = append(regions, region)
		}
		sort.Strings(regions)
		var out []string
		for _, region := range regions {
			out = append(out, windowLines(region, d.Expected[region], query == "q4")...)
		}
		return out
	}
	return nil // q5: no conflicts
}

// windowLines writes M1 windows the way Q3 and Q4 answer. A database returns no row for an
// empty window, so those are left out.
func windowLines(region string, windows []Aggregate, ranks bool) []string {
	var out []string
	for _, w := range windows {
		if w.Count == "0" {
			continue
		}
		start, err := parseTime(w.Start)
		if err != nil {
			panic(err)
		}
		line := strings.Join([]string{region, strconv.FormatInt(start, 10), w.Count, w.Bytes, w.Sent, w.Lost, w.Samples, w.Latency}, "|")
		if ranks {
			for _, v := range []*string{w.P95, w.P99} {
				if v == nil {
					line += "|null"
				} else {
					line += "|" + *v
				}
			}
		}
		out = append(out, line)
	}
	return out
}

func mustInt(s string) int64 {
	v, err := strconv.ParseInt(s, 10, 64)
	if err != nil {
		panic(err)
	}
	return v
}

// sameAnswer describes the first difference.
func sameAnswer(got, want []string) error {
	for i := 0; i < len(got) && i < len(want); i++ {
		if got[i] != want[i] {
			return fmt.Errorf("row %d: got %s, want %s", i, got[i], want[i])
		}
	}
	if len(got) != len(want) {
		return fmt.Errorf("%d rows instead of %d", len(got), len(want))
	}
	return nil
}

var errDifferent = errors.New("the stored data differs from the input")
