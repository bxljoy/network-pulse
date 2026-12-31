package gen

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"strconv"
)

const (
	generatorVersion = "np-gen-v1"
	streamID         = "interval-v1"
)

// field is Spec section 1's H(field): the first 8 bytes of a SHA-256, read as an
// unsigned big-endian integer. Hashing instead of a random number generator
// means any language can reproduce the same values from the same text.
func field(seed int64, node string, seq int64, name string) uint64 {
	pre := generatorVersion + "|" + strconv.FormatInt(seed, 10) + "|" + node + "|" +
		strconv.FormatInt(seq, 10) + "|" + name
	sum := sha256.Sum256([]byte(pre))
	return binary.BigEndian.Uint64(sum[:8])
}

// measures holds the four generated values of one observation.
type measures struct {
	bytesDelta  uint64
	packetsSent uint64
	packetsLost uint64
	latencyUS   *uint64 // nil means no sample, which is not the same as zero
}

func generate(seed int64, node string, seq int64) measures {
	sent := field(seed, node, seq, "packets_sent") % 1000
	m := measures{
		bytesDelta:  field(seed, node, seq, "bytes_delta") % 1_000_000,
		packetsSent: sent,
		// The modulus depends on sent, which guarantees lost <= sent.
		packetsLost: field(seed, node, seq, "packets_lost") % (sent + 1),
	}
	if field(seed, node, seq, "latency_presence")%5 != 0 {
		v := field(seed, node, seq, "latency_value") % 1_000_001
		m.latencyUS = &v
	}
	return m
}

// eventID identifies the observation slot. It deliberately excludes the time and
// the measures, so changed content under the same ID is detectable (ADR-001).
func eventID(dataset, node string, seq int64) string {
	return hexSHA256([]byte("np-id-v1|" + dataset + "|" + node + "|" + streamID + "|" + strconv.FormatInt(seq, 10)))
}

func hexSHA256(b []byte) string {
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}
