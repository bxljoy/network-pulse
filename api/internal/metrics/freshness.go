package metrics

import (
	"time"

	"networkpulse/api/internal/catchup"
)

// maxPairs is about one hour of scrapes. Forgetting the oldest pair can only make the value
// older than the truth, never newer.
const maxPairs = 720

// freshness finds the newest time T for which this is certain: every record that reached Kafka
// before T is stored.
//
// It remembers where the logs ended at each scrape. As soon as the commits have passed those
// ends, everything that was in Kafka at that scrape is stored, because the consumer commits
// only what is stored.
type freshness struct {
	topic   string
	ends    map[int32]int64 // the last known end of each log
	pairs   []pair          // oldest first, none of them reached yet
	through time.Time       // zero: unknown
}

type pair struct {
	at   time.Time
	ends [catchup.Partitions]int64
}

// add uses one sample. An empty topic means that its ID could not be read.
func (f *freshness) add(sample catchup.Sample, topic string) {
	// 1. Is it still the same log? A new topic has the same name and starts at 0 again.
	if f.isOther(sample, topic) {
		*f = freshness{topic: topic, ends: map[int32]int64{}}
		f.remember(sample)
		return
	}
	if topic == "" {
		return
	}
	f.remember(sample)

	// 2. Only if all three partitions are known.
	if sample.Status != catchup.CaughtUp && sample.Status != catchup.Behind {
		return
	}
	now := pair{at: sample.From}
	var stored [catchup.Partitions]int64
	for i, part := range sample.Partitions {
		now.ends[i], stored[i] = *part.LogEnd, *part.Committed
	}

	// 3. An unchanged log: what was true for the earlier time is true for this one.
	if last := len(f.pairs) - 1; last >= 0 && f.pairs[last].ends == now.ends {
		f.pairs[last].at = now.at
	} else {
		f.pairs = append(f.pairs, now)
	}

	// 4. The newest pair that the commits have reached. Ends only grow, so all pairs before
	// it are reached too.
	for i := len(f.pairs) - 1; i >= 0; i-- {
		if reached(f.pairs[i].ends, stored) {
			if f.pairs[i].at.After(f.through) {
				f.through = f.pairs[i].at
			}
			f.pairs = f.pairs[i+1:]
			break
		}
	}
	if len(f.pairs) > maxPairs {
		f.pairs = f.pairs[len(f.pairs)-maxPairs:]
	}
}

// isOther also looks at the ends, in case the ID cannot be read.
func (f *freshness) isOther(sample catchup.Sample, topic string) bool {
	if topic != "" && topic != f.topic {
		return true
	}
	for _, part := range sample.Partitions {
		if before, known := f.ends[part.Partition]; known && part.LogEnd != nil && *part.LogEnd < before {
			return true
		}
	}
	return false
}

func (f *freshness) remember(sample catchup.Sample) {
	for _, part := range sample.Partitions {
		if part.LogEnd != nil && f.topic != "" {
			f.ends[part.Partition] = *part.LogEnd
		}
	}
}

func reached(ends, stored [catchup.Partitions]int64) bool {
	for i := range ends {
		if stored[i] < ends[i] {
			return false
		}
	}
	return true
}
