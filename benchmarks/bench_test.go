package main

import (
	"encoding/hex"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func init() { root, _ = filepath.Abs("..") }

// The approved results of the conflicted fixtures list payload hashes, so M1 itself checks
// the Go version of its hash.
func TestPayloadHashEqualsM1(t *testing.T) {
	fixtures, err := loadFixtures()
	if err != nil {
		t.Fatal(err)
	}
	checked := 0
	for _, f := range fixtures {
		text, err := os.ReadFile(filepath.Join(root, "tests", "fixtures", "curated", f.name, "expected.json"))
		if err != nil || len(f.conflicts) == 0 {
			continue
		}
		for _, r := range f.rows {
			if slices.Contains(f.conflicts, hex.EncodeToString(r.Event[:])) {
				checked++
				if !strings.Contains(string(text), hex.EncodeToString(r.Payload[:])) {
					t.Errorf("%s: M1 does not know payload hash %x", f.name, r.Payload)
				}
			}
		}
	}
	if checked < 20 {
		t.Fatalf("only %d hashes were compared", checked)
	}
}

func TestRowBinaryRoundTrip(t *testing.T) {
	rows := []Row{
		{Start: 1, Observed: 2, Seq: 3, Interval: 4, Bytes: math.MaxInt64, Sent: 6, Lost: 7, Dataset: "d", Node: "n", Region: "r", Domain: strings.Repeat("x", 200)},
		{Latency: 0, HasLatency: true, Event: hash{1}, Payload: hash{31: 9}},
	}
	var back []Row
	if err := readRows(encodeCH(rows), func(r *Row) error { back = append(back, *r); return nil }); err != nil {
		t.Fatal(err)
	}
	if !slices.Equal(rows, back) {
		t.Fatalf("got %+v", back)
	}
}

func TestACutAnswerIsAnError(t *testing.T) {
	whole := []byte{1, 0, 0, 0, 0, 0, 0, 0, 1, 3, 'a', 'b', 'c'}
	got, err := decodeCH(whole, "ins")
	if err != nil || !slices.Equal(got, []string{"1|null|abc"}) {
		t.Fatal(got, err)
	}
	for n := 1; n < len(whole); n++ {
		if _, err := decodeCH(whole[:n], "ins"); err == nil {
			t.Errorf("an answer cut after %d bytes was accepted", n)
		}
	}
}

func TestJudge(t *testing.T) {
	base := map[string]float64{"q1": 1, "q3": 1000}
	score, least, most, _ := judge(map[string]float64{"q1": 0.5, "q3": 2000}, base)
	if math.Abs(score-1) > 1e-9 || least != 0.5 || most != 2 {
		t.Fatal(score, least, most) // twice as fast and twice as slow cancel out
	}
}

func TestMedian(t *testing.T) {
	if median([]int64{9, 1, 5}) != 5 || median([]int64{4, 1, 2, 9}) != 3 {
		t.Fatal("median")
	}
}

func TestQuestionsExistInEveryTier(t *testing.T) {
	for _, tier := range tiers {
		d := &Dataset{Tier: tier}
		for i := 0; i < 10; i++ {
			for _, q := range []string{"q1", "q2"} {
				if p := d.params(q, i); p.Start < tier.Base || p.End > tier.Base+int64(tier.PerNode)*tier.IntervalUS {
					t.Errorf("%s, %s %d asks for time without data", tier.Name, q, i)
				}
			}
		}
	}
}

func TestBatchesKeepEveryRow(t *testing.T) {
	sizes := []int{}
	for _, b := range batches(make([]Row, 25), 10) {
		sizes = append(sizes, len(b))
	}
	if !slices.Equal(sizes, []int{10, 10, 5}) {
		t.Fatal(sizes)
	}
}

// The report must work without data/bench/, and it must not take ClickHouse's own number for
// the hash columns, which leaves out compact parts.
func TestSizesInTheReport(t *testing.T) {
	all, err := load("round-1m-1", "round-1m-2", "round-1m-3")
	if err != nil {
		t.Fatal(err)
	}
	d := &document{}
	if err := d.sizes(all, "1m"); err != nil {
		t.Fatal(err)
	}
	text := d.String()
	for _, want := range []string{"| 61.0, calculated | 10 | 5.1× | 7 parts |", "The JSON input has 364.1 MiB"} {
		if !strings.Contains(text, want) {
			t.Errorf("%q is missing in:\n%s", want, text)
		}
	}
	if _, err := inputBytes("unknown"); err == nil {
		t.Error("a tier without recorded sizes must be an error")
	}
}
