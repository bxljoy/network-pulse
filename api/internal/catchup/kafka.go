package catchup

import (
	"context"
	"errors"

	"github.com/twmb/franz-go/pkg/kadm"
	"github.com/twmb/franz-go/pkg/kgo"
	"github.com/twmb/franz-go/pkg/kmsg"
)

const (
	topic = "telemetry.raw.v1"
	group = "np-ingest"
)

// Kafka reads offsets. The local broker has no access control, so this type is what keeps
// the API from writing: it offers only reads, and its client joins no group.
type Kafka struct {
	admin  *kadm.Client
	client *kgo.Client // the same connections, for TopicID
}

// NewKafka does not connect yet.
func NewKafka(broker string) (*Kafka, error) {
	client, err := kgo.NewClient(kgo.SeedBrokers(broker))
	if err != nil {
		return nil, errors.New("the Kafka address is not valid")
	}
	return &Kafka{kadm.NewClient(client), client}, nil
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

// TopicID tells a topic from a later one with the same name. M5's freshness needs it.
//
// It asks the broker itself. kadm's ListTopics may answer from a cache of 5 seconds, and
// would then report the old topic after a reset, and a stopped broker as present.
func (k *Kafka) TopicID(ctx context.Context) (string, error) {
	request := kmsg.NewPtrMetadataRequest()
	wanted := kmsg.NewMetadataRequestTopic()
	wanted.Topic = kmsg.StringPtr(topic)
	request.Topics = append(request.Topics, wanted)
	request.AllowAutoTopicCreation = false // this type only reads
	answer, err := request.RequestWith(ctx, k.client)
	if err != nil {
		return "", err
	}
	if len(answer.Topics) != 1 || answer.Topics[0].ErrorCode != 0 || answer.Topics[0].TopicID == [16]byte{} {
		return "", errors.New("the topic has no readable ID")
	}
	return string(answer.Topics[0].TopicID[:]), nil
}
