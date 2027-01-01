package metrics

import (
	"context"
	"strconv"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus"

	"networkpulse/api/internal/catchup"
)

// scrapeTimeout covers everything that one scrape asks. Prometheus waits for 4 seconds.
const scrapeTimeout = 3 * time.Second

// Kafka is what M3's sample needs, and the topic's identity.
type Kafka interface {
	catchup.Offsets
	TopicID(context.Context) (string, error)
}

// Pipeline asks Kafka and the two stores at the moment of the scrape. A value that it cannot
// read is absent from the answer. It is never repeated from an earlier scrape.
type Pipeline struct {
	kafka Kafka
	pings map[string]func(context.Context) error
	now   func() time.Time

	scrape    sync.Mutex // one scrape at a time, so that two samples cannot mix
	freshness freshness
}

// NewPipeline gets one function per store that says whether the store answers.
func NewPipeline(kafka Kafka, pings map[string]func(context.Context) error) *Pipeline {
	return &Pipeline{kafka: kafka, pings: pings, now: time.Now}
}

func describe(name, help string, labels ...string) *prometheus.Desc {
	return prometheus.NewDesc(name, help, labels, nil)
}

var (
	dependencyUp = describe("np_dependency_up", "The dependency answered this scrape.", "dependency")
	logEnd       = describe("np_kafka_log_end_offset", "End of the log. Absent if unknown.", "partition")
	committed    = describe("np_kafka_committed_offset", "Committed by the consumer group. Absent if unknown.", "partition")
	lag          = describe("np_kafka_lag_records", "Records not yet committed. Absent if unknown.", "partition")
	catchUpState = describe("np_kafka_catch_up_state", "Exactly one state is 1.", "state")
	storedUntil  = describe("np_kafka_stored_through_timestamp_seconds",
		"Every record that reached Kafka before this time is stored. Absent if unknown.")
	states = []string{catchup.CaughtUp, catchup.Behind, catchup.Gap, catchup.Unknown}
)

// Describe is part of prometheus.Collector.
func (p *Pipeline) Describe(out chan<- *prometheus.Desc) {
	for _, desc := range []*prometheus.Desc{dependencyUp, logEnd, committed, lag, catchUpState, storedUntil} {
		out <- desc
	}
}

// Collect is part of prometheus.Collector. The stores are asked at the same time, so one that
// hangs costs only its own value.
func (p *Pipeline) Collect(out chan<- prometheus.Metric) {
	p.scrape.Lock()
	defer p.scrape.Unlock()
	ctx, cancel := context.WithTimeout(context.Background(), scrapeTimeout)
	defer cancel()

	gauge := func(desc *prometheus.Desc, value float64, labels ...string) {
		out <- prometheus.MustNewConstMetric(desc, prometheus.GaugeValue, value, labels...)
	}
	var asked sync.WaitGroup
	for name, ping := range p.pings {
		asked.Go(func() { gauge(dependencyUp, number(ping(ctx) == nil), name) })
	}
	p.collectKafka(ctx, gauge)
	asked.Wait()
}

func (p *Pipeline) collectKafka(ctx context.Context, gauge func(*prometheus.Desc, float64, ...string)) {
	// The ID is read last. If it is still the remembered one, the topic was the same one
	// during the whole sample.
	sample := catchup.Take(ctx, p.kafka, p.now)
	topic, err := p.kafka.TopicID(ctx)

	answered := err == nil || sample.GroupState != nil
	for _, part := range sample.Partitions {
		name := strconv.Itoa(int(part.Partition))
		for desc, value := range map[*prometheus.Desc]*int64{logEnd: part.LogEnd, committed: part.Committed, lag: part.Lag} {
			if value != nil {
				answered = true
				gauge(desc, float64(*value), name)
			}
		}
	}
	gauge(dependencyUp, number(answered), "kafka")
	for _, state := range states {
		gauge(catchUpState, number(state == sample.Status), state)
	}
	p.freshness.add(sample, topic)
	if through := p.freshness.through; !through.IsZero() {
		gauge(storedUntil, float64(through.UnixMicro())/1e6)
	}
}

func number(yes bool) float64 {
	if yes {
		return 1
	}
	return 0
}
