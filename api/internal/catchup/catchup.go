// Package catchup answers one question: has the consumer stored what Kafka has?
//
// It says nothing about how recent the events are, or whether all expected ones exist.
package catchup

import (
	"context"
	"time"
)

// Partitions is fixed by M2's topic.
const Partitions = 3

const timeout = 2 * time.Second

// The states of one partition. Every way of not knowing has its own name, so that none of
// them can be mistaken for success.
const (
	CaughtUp      = "caught_up"
	Behind        = "behind"
	Gap           = "gap"            // Kafka deleted records that were never read
	NoOffset      = "no_offset"      // the group has no committed offset here
	InvalidOffset = "invalid_offset" // the committed offset does not fit this log
	Unavailable   = "unavailable"    // Kafka gave no answer
	Unknown       = "unknown"        // for the overall status only
)

// None is what Offsets.Committed reports for a partition without a committed offset.
const None = -1

// Offsets is everything the API may ask Kafka. All of it is reading. A partition that could
// not be read is missing from the map.
type Offsets interface {
	LogStarts(context.Context) (map[int32]int64, error)
	LogEnds(context.Context) (map[int32]int64, error)
	Committed(context.Context) (map[int32]int64, error)
	GroupState(context.Context) (string, error)
}

// Partition is one line of the sample. A value that is not known is nil, never 0.
type Partition struct {
	Partition                        int32
	State                            string
	LogStart, Committed, LogEnd, Lag *int64
}

// Sample describes the time between From and To, not one single moment.
type Sample struct {
	From, To   time.Time
	Status     string
	GroupState *string
	Partitions []Partition
}

// Take reads the offsets. The order gives the result its meaning:
//
//  1. note the time
//  2. read where each log starts and ends
//  3. read what the group has committed
//  4. the caller then reads ClickHouse
//
// The consumer commits only what is stored. So if the commit (3) has reached the end (2),
// everything that Kafka had at (1) is in ClickHouse at (4). In another order it need not be.
func Take(ctx context.Context, kafka Offsets, now func() time.Time) Sample {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	sample := Sample{From: now()}
	starts := read(ctx, kafka.LogStarts)
	ends := read(ctx, kafka.LogEnds)
	committed := read(ctx, kafka.Committed)

	// A commit above the end is normal if records arrived between the two reads. Only a
	// second look at the end can tell that from an offset that belongs to another log.
	var secondEnds map[int32]int64
	for p, offset := range committed {
		if end, known := ends[p]; known && offset > end {
			secondEnds = read(ctx, kafka.LogEnds)
			break
		}
	}
	if state, err := kafka.GroupState(ctx); err == nil {
		sample.GroupState = &state
	}
	sample.To = now()

	for p := range int32(Partitions) {
		sample.Partitions = append(sample.Partitions, judge(p, starts, ends, committed, secondEnds))
	}
	sample.Status = overall(sample.Partitions, max(len(starts), len(ends), len(committed)))
	return sample
}

// read turns an error into "nothing is known".
func read(ctx context.Context, ask func(context.Context) (map[int32]int64, error)) map[int32]int64 {
	values, err := ask(ctx)
	if err != nil {
		return nil
	}
	return values
}

// judge checks the rules of section 8.1 in their fixed order. The first that fits wins.
func judge(p int32, starts, ends, committed, secondEnds map[int32]int64) Partition {
	start, startKnown := starts[p]
	end, endKnown := ends[p]
	offset, offsetKnown := committed[p]

	result := Partition{Partition: p}
	if startKnown {
		result.LogStart = &start
	}
	if endKnown {
		result.LogEnd = &end
	}
	if offsetKnown && offset >= 0 {
		result.Committed = &offset
	}
	if !startKnown || !endKnown || !offsetKnown {
		result.State = Unavailable
		return result
	}
	if offset < 0 {
		result.State = NoOffset
		return result
	}
	lag := max(end-offset, 0)
	switch secondEnd, known := secondEnds[p]; {
	case offset < start:
		result.State, result.Lag = Gap, &lag
	case offset < end:
		result.State, result.Lag = Behind, &lag
	case offset > end && !known:
		result.State = Unavailable
	case offset > end && offset > secondEnd:
		result.State = InvalidOffset
	default:
		result.State, result.Lag = CaughtUp, &lag
	}
	return result
}

// overall reports success only if every partition does, and the topic has exactly the
// partitions that we expect.
func overall(partitions []Partition, seen int) string {
	count := map[string]int{}
	for _, p := range partitions {
		count[p.State]++
	}
	switch {
	case count[Gap] > 0:
		return Gap
	case count[CaughtUp]+count[Behind] < Partitions || seen != Partitions:
		return Unknown
	case count[Behind] > 0:
		return Behind
	default:
		return CaughtUp
	}
}
