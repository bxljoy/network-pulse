package catchup

import (
	"context"
	"errors"

	"github.com/twmb/franz-go/pkg/kadm"
	"github.com/twmb/franz-go/pkg/kgo"
)

const (
	topic = "telemetry.raw.v1"
	group = "np-ingest"
)

// Kafka reads offsets. The local broker has no access control, so this type is what keeps
// the API from writing: it offers only the four reads, and its client joins no group.
type Kafka struct{ admin *kadm.Client }

// NewKafka does not connect yet.
func NewKafka(broker string) (*Kafka, error) {
	client, err := kgo.NewClient(kgo.SeedBrokers(broker))
	if err != nil {
		return nil, errors.New("the Kafka address is not valid")
	}
	return &Kafka{kadm.NewClient(client)}, nil
}

// Close ends the connections.
func (k *Kafka) Close() { k.admin.Close() }

func (k *Kafka) LogStarts(ctx context.Context) (map[int32]int64, error) {
	return collect(k.admin.ListStartOffsets(ctx, topic))
}

func (k *Kafka) LogEnds(ctx context.Context) (map[int32]int64, error) {
	return collect(k.admin.ListEndOffsets(ctx, topic))
}

func collect(listed kadm.ListedOffsets, err error) (map[int32]int64, error) {
	if err != nil {
		return nil, err
	}
	found := map[int32]int64{}
	listed.Each(func(o kadm.ListedOffset) {
		if o.Err == nil && o.Partition >= 0 && o.Offset >= 0 {
			found[o.Partition] = o.Offset
		}
	})
	return found, nil
}

func (k *Kafka) Committed(ctx context.Context) (map[int32]int64, error) {
	offsets, err := k.admin.FetchOffsetsForTopics(ctx, group, topic)
	if err != nil {
		return nil, err
	}
	found := map[int32]int64{}
	offsets.Each(func(o kadm.OffsetResponse) {
		if o.Err == nil {
			found[o.Partition] = max(o.At, None)
		}
	})
	return found, nil
}

func (k *Kafka) GroupState(ctx context.Context) (string, error) {
	described, err := k.admin.DescribeGroups(ctx, group)
	if err != nil {
		return "", err
	}
	one, err := described.On(group, nil)
	if err != nil {
		return "", err
	}
	return one.State, one.Err
}
