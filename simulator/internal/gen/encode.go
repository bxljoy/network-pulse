package gen

import (
	"sort"
	"strconv"
)

// The bytes of both files are part of the contract, so this file writes JSON
// directly instead of using encoding/json. That keeps key order, number text and
// whitespace visible in one place. No escaping is needed: every string here is a
// validated identifier, a hash, a timestamp or a literal.

type observation struct {
	node     string
	seq      int64
	eventID  string
	observed string
	measures
}

// Output is the complete content of the two files.
type Output struct {
	Input    []byte
	Manifest []byte
}

// Build validates the configuration and returns both files.
func Build(c Config) (Output, error) {
	if err := c.Validate(); err != nil {
		return Output{}, err
	}
	total := int(c.NodeCount * c.ObservationsPerNode)
	input := make([]byte, 0, total*420)
	attempts := make([]attempt, 0, total)

	// Delivery order: numeric node order, then source_seq.
	for n := int64(1); n <= c.NodeCount; n++ {
		node := nodeID(n)
		for seq := int64(0); seq < c.ObservationsPerNode; seq++ {
			o := observation{
				node:     node,
				seq:      seq,
				eventID:  eventID(c.DatasetID, node, seq),
				observed: c.observedAt(seq).String(),
				measures: generate(c.Seed, node, seq),
			}
			start := len(input)
			input = c.appendRecord(input, &o)
			end := len(input)
			input = append(input, '\n')
			attempts = append(attempts, attempt{
				eventID:     o.eventID,
				lineHash:    hexSHA256(input[start:end]),
				payloadHash: hexSHA256(c.appendPayload(nil, &o)),
				start:       start,
				end:         end,
			})
		}
	}
	return Output{Input: input, Manifest: c.manifest(input, attempts)}, nil
}

// attempt describes one generated line. start and end locate its content in the
// input buffer, so the manifest can reuse those bytes without a second copy.
type attempt struct {
	eventID, lineHash, payloadHash string
	start, end                     int
}

// appendRecord writes the 14 business fields in Spec section 1 order. A generated
// record has no ingested_at, so the same bytes serve as business_content.
func (c *Config) appendRecord(b []byte, o *observation) []byte {
	b = append(b, `{"schema_version":1,"dataset_id":"`...)
	b = append(b, c.DatasetID...)
	b = append(b, `","node_id":"`...)
	b = append(b, o.node...)
	b = append(b, `","stream_id":"`+streamID+`","source_seq":`...)
	b = strconv.AppendInt(b, o.seq, 10)
	b = append(b, `,"event_id":"`...)
	b = append(b, o.eventID...)
	b = append(b, `","observed_at":"`...)
	b = append(b, o.observed...)
	b = append(b, `","interval_us":`...)
	b = strconv.AppendInt(b, c.IntervalUS, 10)
	b = append(b, `,"region":"`...)
	b = append(b, c.Region...)
	b = append(b, `","network_domain":"`...)
	b = append(b, c.NetworkDomain...)
	b = append(b, `","bytes_delta":`...)
	b = strconv.AppendUint(b, o.bytesDelta, 10)
	b = append(b, `,"packets_sent":`...)
	b = strconv.AppendUint(b, o.packetsSent, 10)
	b = append(b, `,"packets_lost":`...)
	b = strconv.AppendUint(b, o.packetsLost, 10)
	b = append(b, `,"latency_us":`...)
	b = appendLatency(b, o.latencyUS)
	return append(b, '}')
}

// appendPayload writes the payload hash preimage of Spec section 3.
func (c *Config) appendPayload(b []byte, o *observation) []byte {
	for _, s := range []string{
		"np-payload-v1", "1", c.DatasetID, o.node, streamID,
		strconv.FormatInt(o.seq, 10), o.eventID, o.observed,
		strconv.FormatInt(c.IntervalUS, 10), c.Region, c.NetworkDomain,
		strconv.FormatUint(o.bytesDelta, 10),
		strconv.FormatUint(o.packetsSent, 10),
		strconv.FormatUint(o.packetsLost, 10),
	} {
		b = append(b, s...)
		b = append(b, '|')
	}
	return appendLatency(b, o.latencyUS)
}

func appendLatency(b []byte, v *uint64) []byte {
	if v == nil {
		return append(b, "null"...)
	}
	return strconv.AppendUint(b, *v, 10)
}

func (c *Config) manifest(input []byte, attempts []attempt) []byte {
	b := make([]byte, 0, len(input)*2+len(attempts)*400+2048)
	b = append(b, `{"manifest_version":1`...)
	b = appendString(b, "dataset_id", c.DatasetID)
	b = appendString(b, "generator_version", generatorVersion)
	b = appendDecimal(b, "seed", c.Seed)
	b = appendString(b, "base_time", c.BaseTime.String())
	b = append(b, `,"generator_config":{"node_count":"`...)
	b = strconv.AppendInt(b, c.NodeCount, 10)
	b = append(b, '"')
	b = appendDecimal(b, "observations_per_node", c.ObservationsPerNode)
	b = appendDecimal(b, "interval_us", c.IntervalUS)
	b = appendString(b, "region", c.Region)
	b = appendString(b, "network_domain", c.NetworkDomain)
	b = appendString(b, "mode", "fixed")
	b = append(b, '}')
	b = appendString(b, "profile", "normal")
	b = appendString(b, "input_sha256", hexSHA256(input))
	b = appendDecimal(b, "window_us", c.WindowUS)
	b = appendString(b, "window_start", c.WindowStart.String())
	b = appendString(b, "window_end", c.WindowEnd.String())

	// expected_logical is a set, written in event_id order. Attempts stay in
	// delivery order, so sort a copy.
	logical := append([]attempt(nil), attempts...)
	sort.Slice(logical, func(i, j int) bool { return logical[i].eventID < logical[j].eventID })
	b = append(b, `,"expected_logical":[`...)
	for i, a := range logical {
		if i > 0 {
			b = append(b, ',')
		}
		b = append(b, `{"event_id":"`...)
		b = append(b, a.eventID...)
		b = append(b, '"')
		b = appendString(b, "payload_hash", a.payloadHash)
		b = append(b, `,"business_content":`...)
		b = append(b, input[a.start:a.end]...)
		b = append(b, '}')
	}

	b = append(b, `],"expected_attempts":[`...)
	for i, a := range attempts {
		if i > 0 {
			b = append(b, ',')
		}
		b = append(b, `{"delivery_index":"`...)
		b = strconv.AppendInt(b, int64(i), 10)
		b = append(b, '"')
		b = appendString(b, "raw_line_sha256", a.lineHash)
		b = append(b, `,"expected_disposition":"VALID","expected_reason":null`...)
		b = appendString(b, "event_id", a.eventID)
		b = append(b, '}')
	}
	return append(b, "]}\n"...)
}

// appendString writes ,"key":"value".
func appendString(b []byte, key, value string) []byte {
	b = append(b, `,"`...)
	b = append(b, key...)
	b = append(b, `":"`...)
	b = append(b, value...)
	return append(b, '"')
}

// appendDecimal writes ,"key":"123". Manifest integers are decimal strings.
func appendDecimal(b []byte, key string, value int64) []byte {
	return appendString(b, key, strconv.FormatInt(value, 10))
}
