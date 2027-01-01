package metrics

import (
	"testing"
	"time"

	"networkpulse/api/internal/catchup"
)

var start = time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC)

// at builds a sample taken `second` seconds after the start, with the same numbers in all
// three partitions.
func at(second int, status string, end, stored int64) catchup.Sample {
	s := catchup.Sample{From: start.Add(time.Duration(second) * time.Second), Status: status}
	for p := range int32(catchup.Partitions) {
		s.Partitions = append(s.Partitions, catchup.Partition{Partition: p, LogEnd: &end, Committed: &stored})
	}
	return s
}

func without(s catchup.Sample, p int) catchup.Sample {
	s.Partitions[p] = catchup.Partition{Partition: int32(p), State: catchup.Unavailable}
	return s
}

// AC5: one case for each row of section 5.3. `want` is in seconds after the start; -1 means
// that no value may be reported.
func TestFreshness(t *testing.T) {
	type step struct {
		sample catchup.Sample
		topic  string
		want   int
	}
	const up, behind = catchup.CaughtUp, catchup.Behind
	first := step{at(0, up, 10, 10), "a", -1} // the topic is only remembered
	ready := step{at(5, up, 10, 10), "a", 5}
	for name, steps := range map[string][]step{
		"idle source stays fresh": {first, ready, {at(10, up, 10, 10), "a", 10}, {at(15, up, 10, 10), "a", 15}},
		"constant load, lag never 0": {first, ready,
			{at(10, behind, 20, 15), "a", 5}, {at(15, behind, 30, 21), "a", 10}, {at(20, behind, 40, 31), "a", 15}},
		"an outage stops the value, the end brings it back": {first, ready,
			{at(10, behind, 20, 10), "a", 5}, {at(15, behind, 20, 10), "a", 5}, {at(60, behind, 30, 10), "a", 5},
			{at(65, behind, 30, 20), "a", 15}, {at(70, up, 30, 30), "a", 70}},
		"Kafka is down": {first, ready,
			{catchup.Sample{From: start.Add(time.Hour), Status: catchup.Unknown}, "", 5}, {at(90, up, 10, 10), "a", 90}},
		"gap and unknown do not count": {first, ready,
			{at(10, catchup.Gap, 10, 10), "a", 5}, {without(at(15, catchup.Unknown, 10, 10), 1), "a", 5}},
		"a new topic": {first, ready, {at(10, up, 2, 2), "b", -1}, {at(15, up, 2, 2), "b", 15}},
		"a new topic that has already overtaken the old one": {first, ready,
			{at(10, behind, 50, 20), "b", -1}, {at(15, behind, 50, 20), "b", -1}, {at(20, up, 50, 50), "b", 20}},
		"a shorter log, ID unreadable": {first, ready, {at(10, up, 2, 2), "", -1}, {at(15, up, 2, 2), "b", -1}, {at(20, up, 2, 2), "b", 20}},
		"a shorter log, same ID":       {first, ready, {at(10, up, 2, 2), "a", -1}, {at(15, up, 2, 2), "a", 15}},
		"ID unreadable":                {first, ready, {at(10, up, 10, 10), "", 5}, {at(15, up, 10, 10), "a", 15}},
		"start during an outage":       {{at(0, behind, 30, 10), "a", -1}, {at(5, behind, 30, 10), "a", -1}, {at(50, up, 30, 30), "a", 50}},
		"the clock goes back":          {first, ready, {at(3, up, 10, 10), "a", 5}},
		"one partition is behind": {first, ready, {func() catchup.Sample {
			s, late := at(10, behind, 20, 20), int64(19)
			s.Partitions[2].Committed = &late
			return s
		}(), "a", 5}},
	} {
		t.Run(name, func(t *testing.T) {
			var f freshness
			for i, step := range steps {
				f.add(step.sample, step.topic)
				got := -1
				if !f.through.IsZero() {
					got = int(f.through.Sub(start).Seconds())
				}
				if got != step.want {
					t.Errorf("step %d: %d, want %d", i, got, step.want)
				}
			}
		})
	}
}

// A long outage must not use more and more memory, and forgetting must not look fresher.
func TestFreshnessForgetsTheOldest(t *testing.T) {
	var f freshness
	f.add(at(0, catchup.CaughtUp, 0, 0), "a")
	for i := 1; i <= 2*maxPairs; i++ {
		f.add(at(i, catchup.Behind, int64(i), 0), "a")
	}
	if len(f.pairs) != maxPairs || !f.through.IsZero() {
		t.Fatal(len(f.pairs), f.through)
	}
	f.add(at(3*maxPairs, catchup.Behind, 2*maxPairs, maxPairs), "a") // the pair for this commit is gone
	if !f.through.IsZero() {
		t.Fatal("a value without proof:", f.through)
	}
}
