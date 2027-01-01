package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"strconv"
	"time"
)

// Times are microseconds since the UNIX epoch, as everywhere in NetworkPulse.
const (
	second     = int64(1_000_000)
	hour       = 3600 * second
	day        = 24 * hour
	timeLayout = "2006-01-02T15:04:05.000000Z"
)

// pgEpoch is 2000-01-01, where PostgreSQL starts to count.
const pgEpoch = int64(946_684_800) * second

type hash [32]byte

// Row is one stored observation: the 14 columns of specification section 4.1.
type Row struct {
	Start, Observed, Seq, Interval int64
	Bytes, Sent, Lost, Latency     int64
	HasLatency                     bool
	Event, Payload                 hash
	Dataset, Node, Region, Domain  string
}

func formatTime(us int64) string { return time.UnixMicro(us).UTC().Format(timeLayout) }

func parseTime(s string) (int64, error) {
	t, err := time.Parse(timeLayout, s)
	return t.UnixMicro(), err
}

// payloadHash rebuilds M1's business hash (M1 specification, section 3) from stored columns.
func (r *Row) payloadHash() hash {
	latency := "null"
	if r.HasLatency {
		latency = strconv.FormatInt(r.Latency, 10)
	}
	b := make([]byte, 0, 320)
	for _, s := range []string{"np-payload-v1", "1", r.Dataset, r.Node, "interval-v1", strconv.FormatInt(r.Seq, 10),
		hex.EncodeToString(r.Event[:]), formatTime(r.Observed), strconv.FormatInt(r.Interval, 10), r.Region, r.Domain,
		strconv.FormatInt(r.Bytes, 10), strconv.FormatInt(r.Sent, 10), strconv.FormatInt(r.Lost, 10)} {
		b = append(append(b, s...), '|')
	}
	return sha256.Sum256(append(b, latency...))
}

// parseRow reads one valid M1 record. Validation is np-eval's job, which has accepted the file.
func parseRow(line []byte, names map[string]string) (Row, error) {
	var in struct {
		Dataset  string `json:"dataset_id"`
		Node     string `json:"node_id"`
		Seq      int64  `json:"source_seq"`
		Event    string `json:"event_id"`
		Observed string `json:"observed_at"`
		Interval int64  `json:"interval_us"`
		Region   string `json:"region"`
		Domain   string `json:"network_domain"`
		Bytes    int64  `json:"bytes_delta"`
		Sent     int64  `json:"packets_sent"`
		Lost     int64  `json:"packets_lost"`
		Latency  *int64 `json:"latency_us"`
	}
	if err := json.Unmarshal(line, &in); err != nil {
		return Row{}, err
	}
	observed, err := parseTime(in.Observed)
	if err != nil {
		return Row{}, err
	}
	// Equal names share one string, which keeps a million rows small.
	same := func(s string) string {
		if known, ok := names[s]; ok {
			return known
		}
		names[s] = s
		return s
	}
	r := Row{Start: observed - in.Interval, Observed: observed, Seq: in.Seq, Interval: in.Interval,
		Bytes: in.Bytes, Sent: in.Sent, Lost: in.Lost,
		Dataset: same(in.Dataset), Node: same(in.Node), Region: same(in.Region), Domain: same(in.Domain)}
	if in.Latency != nil {
		r.Latency, r.HasLatency = *in.Latency, true
	}
	if n, err := hex.Decode(r.Event[:], []byte(in.Event)); err != nil || n != 32 {
		return Row{}, fmt.Errorf("bad event_id")
	}
	r.Payload = r.payloadHash()
	return r, nil
}

// --- Wire formats. Batches are encoded before the clock starts, so that the time of a load
// is the time of sending and storing, not of Go converting values. ---

// encodePG writes PostgreSQL's binary COPY format: big-endian, each field with its length.
func encodePG(rows []Row) []byte {
	b := make([]byte, 0, len(rows)*310+32)
	b = append(b, "PGCOPY\n\xff\r\n\x00\x00\x00\x00\x00\x00\x00\x00\x00"...)
	number := func(v int64) {
		b = binary.BigEndian.AppendUint32(b, 8)
		b = binary.BigEndian.AppendUint64(b, uint64(v))
	}
	data := func(v []byte) {
		b = binary.BigEndian.AppendUint32(b, uint32(len(v)))
		b = append(b, v...)
	}
	for i := range rows {
		r := &rows[i]
		b = binary.BigEndian.AppendUint16(b, 14)
		number(r.Start - pgEpoch)
		number(r.Observed - pgEpoch)
		for _, v := range []int64{r.Seq, r.Interval, r.Bytes, r.Sent, r.Lost} {
			number(v)
		}
		if r.HasLatency {
			number(r.Latency)
		} else {
			b = binary.BigEndian.AppendUint32(b, 0xffffffff) // length -1 is null
		}
		data(r.Event[:])
		data(r.Payload[:])
		for _, s := range []string{r.Dataset, r.Node, r.Region, r.Domain} {
			data([]byte(s))
		}
	}
	return binary.BigEndian.AppendUint16(b, 0xffff)
}

// encodeCH writes ClickHouse's RowBinary: little-endian, only strings have a length.
func encodeCH(rows []Row) []byte {
	b := make([]byte, 0, len(rows)*200)
	number := func(v int64) { b = binary.LittleEndian.AppendUint64(b, uint64(v)) }
	for i := range rows {
		r := &rows[i]
		for _, v := range []int64{r.Start, r.Observed, r.Seq, r.Interval, r.Bytes, r.Sent, r.Lost} {
			number(v)
		}
		if r.HasLatency {
			b = append(b, 0)
			number(r.Latency)
		} else {
			b = append(b, 1)
		}
		b = append(append(b, r.Event[:]...), r.Payload[:]...)
		for _, s := range []string{r.Dataset, r.Node, r.Region, r.Domain} {
			b = append(binary.AppendUvarint(b, uint64(len(s))), s...)
		}
	}
	return b
}

// --- Answers. Every engine returns the same text for the same answer: the fields of a row,
// joined by "|". kinds has one letter per column: i integer, n integer or null, t time, s text. ---

type cell struct {
	null   bool
	number int64
	text   []byte
}

func appendCell(line []byte, kind byte, c cell) []byte {
	if len(line) > 0 {
		line = append(line, '|')
	}
	switch {
	case c.null:
		return append(line, "null"...)
	case kind == 's':
		return append(line, c.text...)
	default:
		return strconv.AppendInt(line, c.number, 10)
	}
}

// decodeCH reads RowBinary until the end of the answer.
func decodeCH(body []byte, kinds string) ([]string, error) {
	in := bufio.NewReader(bytes.NewReader(body))
	var out []string
	number := func() (int64, error) {
		var b [8]byte
		_, err := io.ReadFull(in, b[:])
		return int64(binary.LittleEndian.Uint64(b[:])), err
	}
	var line []byte
	for {
		if _, err := in.Peek(1); err == io.EOF {
			return out, nil
		}
		line = line[:0]
		for _, kind := range []byte(kinds) {
			var c cell
			var err error
			switch kind {
			case 'n':
				var flag byte
				if flag, err = in.ReadByte(); err == nil && flag == 0 {
					c.number, err = number()
				}
				c.null = flag == 1
			case 's':
				var n uint64
				if n, err = binary.ReadUvarint(in); err == nil {
					c.text = make([]byte, n)
					_, err = io.ReadFull(in, c.text)
				}
			default:
				c.number, err = number()
			}
			if err != nil {
				return nil, fmt.Errorf("the answer ends inside a row: %w", err)
			}
			line = appendCell(line, kind, c)
		}
		out = append(out, string(line))
	}
}

// readRows reads whole rows in RowBinary, the inverse of encodeCH.
func readRows(body []byte, use func(*Row) error) error {
	at := 0
	number := func() int64 { v := int64(binary.LittleEndian.Uint64(body[at:])); at += 8; return v }
	text := func() string {
		n, size := binary.Uvarint(body[at:])
		at += size + int(n)
		return string(body[at-int(n) : at])
	}
	for at < len(body) {
		r := Row{Start: number(), Observed: number(), Seq: number(), Interval: number(), Bytes: number(), Sent: number(), Lost: number()}
		at++
		if body[at-1] == 0 {
			r.Latency, r.HasLatency = number(), true
		}
		at += copy(r.Event[:], body[at:])
		at += copy(r.Payload[:], body[at:])
		r.Dataset, r.Node, r.Region, r.Domain = text(), text(), text(), text()
		if err := use(&r); err != nil {
			return err
		}
	}
	return nil
}
