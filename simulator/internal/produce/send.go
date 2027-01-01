package produce

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/twmb/franz-go/pkg/kgo"
)

// Topic is the only topic in M2.
const Topic = "telemetry.raw.v1"

// Report says what one complete run put into Kafka. It is the evidence that later checks
// count against, so it is written only after every record was acknowledged.
type Report struct {
	RunID       string               `json:"run_id"`
	DatasetID   string               `json:"dataset_id"`
	Topic       string               `json:"topic"`
	InputSHA256 string               `json:"input_sha256"`
	Records     int                  `json:"records"`
	Partitions  map[string]Partition `json:"partitions"`
}

// Partition counts the run's records in one partition. NextOffset is the last acknowledged
// offset plus one: a consumer that committed it has stored all of them.
type Partition struct {
	Records    int   `json:"records"`
	NextOffset int64 `json:"next_offset"`
}

// Send produces every line and waits until all of them are acknowledged.
func Send(ctx context.Context, o Options, in Input) (Report, error) {
	report := Report{RunID: o.RunID, DatasetID: o.DatasetID, Topic: Topic,
		InputSHA256: in.SHA256, Records: len(in.Lines), Partitions: map[string]Partition{}}
	if len(in.Lines) == 0 {
		return report, nil // nothing to send, so no broker is needed
	}

	client, err := kgo.NewClient(
		kgo.SeedBrokers(strings.Split(o.Brokers, ",")...),
		kgo.DefaultProduceTopic(Topic),
		// These two are the defaults. They are written out because the guarantee rests on
		// them; idempotent writes stay on as long as DisableIdempotentWrite is not used.
		kgo.RequiredAcks(kgo.AllISRAcks()),
		kgo.RecordPartitioner(kgo.StickyKeyPartitioner(nil)),
		kgo.ProducerBatchCompression(kgo.NoCompression()),
		// Produce blocks when either limit is reached, so memory stays bounded.
		kgo.MaxBufferedRecords(10_000),
		kgo.MaxBufferedBytes(32<<20),
		// Without a limit the client would retry forever. A cancelled record may still
		// have been written, but the run has failed by then and is sent again under a new
		// run ID, so the worst case is duplicates.
		kgo.RecordDeliveryTimeout(30*time.Second),
		kgo.AllowIdempotentProduceCancellation(),
	)
	if err != nil {
		return Report{}, fmt.Errorf("cannot create the Kafka client: %w", err)
	}
	defer client.Close()

	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	var (
		mu    sync.Mutex
		first error
		wait  sync.WaitGroup
	)
	for i, line := range in.Lines {
		record := &kgo.Record{
			Key:   key(line),
			Value: line,
			Headers: []kgo.RecordHeader{
				{Key: "np-dataset-id", Value: []byte(o.DatasetID)},
				{Key: "np-run-id", Value: []byte(o.RunID)},
				{Key: "np-delivery-index", Value: strconv.AppendInt(nil, int64(i), 10)},
			},
		}
		wait.Add(1)
		// The callback runs once per record, on one of the client's goroutines.
		client.Produce(ctx, record, func(r *kgo.Record, err error) {
			defer wait.Done()
			mu.Lock()
			defer mu.Unlock()
			if err != nil {
				if first == nil {
					first = err
					cancel() // the run has failed; do not send the rest
				}
				return
			}
			p := report.Partitions[strconv.Itoa(int(r.Partition))]
			p.Records++
			p.NextOffset = max(p.NextOffset, r.Offset+1)
			report.Partitions[strconv.Itoa(int(r.Partition))] = p
		})
	}
	wait.Wait()
	if first != nil {
		return Report{}, fmt.Errorf("the run failed and has no report; send it again with a new run ID: %w", first)
	}
	return report, nil
}

// WriteReport creates the file in one step and never replaces an existing one.
func WriteReport(path string, report Report) error {
	failed := errors.New("cannot write the report (it may already exist)")
	data, err := json.Marshal(report)
	if err != nil {
		return failed
	}
	temp, err := os.CreateTemp(filepath.Dir(path), ".np-produce-*")
	if err != nil {
		return failed
	}
	defer os.Remove(temp.Name())
	_, err = temp.Write(append(data, '\n'))
	if errors.Join(err, temp.Close()) != nil {
		return failed
	}
	if os.Link(temp.Name(), path) != nil { // unlike a rename, a link fails if path exists
		return failed
	}
	return nil
}
