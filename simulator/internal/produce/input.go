// Package produce sends one M1 input file to Kafka, one message per line, and reports
// what the broker acknowledged (M2 specification, sections 5.2 and 5.3).
package produce

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
)

// M1's limits for a whole file, and a line limit that leaves room for the key, the headers
// and the framing below the broker's 1 MiB message limit.
const (
	maxInputBytes = 256 << 20
	maxLines      = 100_000
	maxLineBytes  = 900_000
)

var (
	errRead     = errors.New("cannot read the input file")
	errTooBig   = errors.New("the input is over 256 MiB")
	errLines    = errors.New("the input has more than 100,000 lines")
	errLongLine = errors.New("a line is over 900,000 bytes")
)

// Input is a whole file that passed every check.
type Input struct {
	SHA256 string
	Lines  [][]byte // slices of one buffer, so the content is not copied
}

// ReadInput checks the whole file before anything is sent. An oversized last line must
// not be discovered after the first 99,999 lines are already in Kafka.
func ReadInput(r io.Reader) (Input, error) {
	// One byte more than allowed is enough to prove that the file is too big.
	data, err := io.ReadAll(io.LimitReader(r, maxInputBytes+1))
	if err != nil {
		return Input{}, errRead
	}
	if len(data) > maxInputBytes {
		return Input{}, errTooBig
	}
	lines, err := splitLines(data)
	if err != nil {
		return Input{}, err
	}
	sum := sha256.Sum256(data)
	return Input{SHA256: hex.EncodeToString(sum[:]), Lines: lines}, nil
}

// splitLines follows M1's rule. A line ends at LF, and one CR directly before that LF is
// part of the ending. Without a final LF, the remaining bytes are a line of their own, and
// a CR at their end is content.
func splitLines(data []byte) ([][]byte, error) {
	var lines [][]byte
	for len(data) > 0 {
		line, rest, found := bytes.Cut(data, []byte{'\n'})
		if found {
			line = bytes.TrimSuffix(line, []byte{'\r'})
		}
		if len(lines) == maxLines {
			return nil, errLines
		}
		if len(line) > maxLineBytes {
			return nil, errLongLine
		}
		// A blank line must stay an empty value. In Kafka, a nil value means "null",
		// which is a different message.
		if line == nil {
			line = []byte{}
		}
		lines = append(lines, line)
		data = rest
	}
	return lines, nil
}

// key gives the node ID if ordinary JSON parsing finds one. It only chooses a partition, so
// a wrong or missing key can never change a result.
func key(line []byte) []byte {
	var record map[string]any
	if json.Unmarshal(line, &record) != nil {
		return nil
	}
	node, _ := record["node_id"].(string)
	if node == "" {
		return nil
	}
	return []byte(node)
}
