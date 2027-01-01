package clickhouse

import (
	"context"
	"strconv"
)

// Dataset holds what every answer says about the whole dataset, whatever was filtered.
type Dataset struct {
	Observations     int64
	NewestObservedUS int64 // event time. Means nothing if Observations is 0
	NewestBrokerMS   int64 // arrival in Kafka. Means nothing if Observations is 0
}

// Window is one time window. Sums may be larger than an int64, so they stay decimal text.
type Window struct {
	StartUS      int64
	Observations string
	Samples      string
	Bytes        string
	Sent         string
	Lost         string
	Latency      string
	P95, P99     *string
}

// Range asks for windows. Empty filters match everything.
type Range struct {
	DatasetID                     string
	StartUS, EndUS, WindowUS      int64
	NodeID, Region, NetworkDomain string
}

// Metrics is the answer to a Range.
type Metrics struct {
	Dataset      Dataset
	OutsideRange string
	Windows      []Window
}

// Node is one node as it was observed.
type Node struct {
	NodeID          string
	Observations    string
	FirstUS, LastUS int64
	Labels          []Label // at most 10, oldest first
	Truncated       bool
}

// Label is a region and domain that a node had, and when.
type Label struct {
	Region, NetworkDomain string
	FirstUS, LastUS       int64
}

// Conflicts lists the events with more than one content, at most 100 of them.
type Conflicts struct {
	Dataset  Dataset
	Total    string
	EventIDs []string
}

// numbers reads decimal text and remembers the first problem. A missing column arrives as
// "", so it is a problem too.
type numbers struct{ bad bool }

func (n *numbers) int64(text string) int64 {
	value, err := strconv.ParseInt(text, 10, 64)
	n.bad = n.bad || err != nil
	return value
}

func (n *numbers) text(text string) string {
	for _, r := range text {
		n.bad = n.bad || r < '0' || r > '9'
	}
	n.bad = n.bad || text == "" || (len(text) > 1 && text[0] == '0')
	return text
}

func (n *numbers) optional(text *string) *string {
	if text != nil {
		n.text(*text)
	}
	return text
}

type datasetRow struct {
	DatasetObservations string `json:"dataset_observations"`
	NewestObservedUS    string `json:"newest_observed_us"`
	NewestBrokerMS      string `json:"newest_broker_ms"`
}

func (r datasetRow) read(n *numbers) Dataset {
	return Dataset{n.int64(r.DatasetObservations), n.int64(r.NewestObservedUS), n.int64(r.NewestBrokerMS)}
}

func wrong(query, detail string) error {
	return &Error{Kind: Unavailable, Query: query, Detail: detail}
}

// Metrics returns exactly one window for each step of the range, in order.
func (s *Session) Metrics(ctx context.Context, r Range) (Metrics, error) {
	count := (r.EndUS - r.StartUS) / r.WindowUS
	rows, err := query[struct {
		datasetRow
		WindowStart  string  `json:"window_start_us"`
		Observations string  `json:"observation_count"`
		Samples      string  `json:"sample_count"`
		Bytes        string  `json:"bytes"`
		Sent         string  `json:"sent"`
		Lost         string  `json:"lost"`
		Latency      string  `json:"latency"`
		P95          *string `json:"p95"`
		P99          *string `json:"p99"`
		Outside      string  `json:"outside_range"`
	}](ctx, s, "metrics", map[string]string{
		"dataset": r.DatasetID, "node": r.NodeID, "region": r.Region, "domain": r.NetworkDomain,
		"start_us": strconv.FormatInt(r.StartUS, 10), "end_us": strconv.FormatInt(r.EndUS, 10),
		"window_us": strconv.FormatInt(r.WindowUS, 10), "windows": strconv.FormatInt(count, 10)})
	if err != nil {
		return Metrics{}, err
	}
	if int64(len(rows)) != count || count == 0 {
		return Metrics{}, wrong("metrics", "a window is missing")
	}
	var n numbers
	result := Metrics{Dataset: rows[0].read(&n), OutsideRange: n.text(rows[0].Outside)}
	for i, row := range rows {
		w := Window{StartUS: n.int64(row.WindowStart), Observations: n.text(row.Observations), Samples: n.text(row.Samples),
			Bytes: n.text(row.Bytes), Sent: n.text(row.Sent), Lost: n.text(row.Lost), Latency: n.text(row.Latency),
			P95: n.optional(row.P95), P99: n.optional(row.P99)}
		if w.StartUS != r.StartUS+int64(i)*r.WindowUS {
			return Metrics{}, wrong("metrics", "a window is missing")
		}
		if (w.Samples == "0") != (w.P95 == nil) || (w.P95 == nil) != (w.P99 == nil) {
			return Metrics{}, wrong("metrics", "percentiles and samples do not fit")
		}
		result.Windows = append(result.Windows, w)
	}
	if n.bad {
		return Metrics{}, wrong("metrics", "a number is not valid")
	}
	return result, nil
}

// Nodes returns at most limit nodes whose name comes after the given one.
func (s *Session) Nodes(ctx context.Context, datasetID, after string, limit int) (Dataset, []Node, error) {
	rows, err := query[struct {
		datasetRow
		NodeID       string     `json:"node_id"`
		Observations string     `json:"observation_count"`
		First        string     `json:"first_us"`
		Last         string     `json:"last_us"`
		LabelCount   string     `json:"label_count"`
		Labels       [][]string `json:"first_labels"`
	}](ctx, s, "nodes", map[string]string{"dataset": datasetID, "after": after, "limit": strconv.Itoa(limit)})
	if err != nil {
		return Dataset{}, nil, err
	}
	if len(rows) == 0 || len(rows) > limit {
		return Dataset{}, nil, wrong("nodes", "wrong number of rows")
	}
	var n numbers
	dataset, nodes := rows[0].read(&n), []Node{}
	for _, row := range rows {
		if row.NodeID == "" && len(rows) == 1 {
			break // an empty page
		}
		node := Node{NodeID: row.NodeID, Observations: n.text(row.Observations), FirstUS: n.int64(row.First), LastUS: n.int64(row.Last)}
		for _, l := range row.Labels {
			if len(l) != 4 {
				return Dataset{}, nil, wrong("nodes", "a label is not valid")
			}
			node.Labels = append(node.Labels, Label{Region: l[1], NetworkDomain: l[2], FirstUS: n.int64(l[0]), LastUS: n.int64(l[3])})
		}
		total := n.int64(row.LabelCount)
		node.Truncated = total > int64(len(node.Labels))
		if row.NodeID == "" || total == 0 || (node.Truncated && len(node.Labels) != 10) {
			return Dataset{}, nil, wrong("nodes", "a node is not valid")
		}
		nodes = append(nodes, node)
	}
	if n.bad {
		return Dataset{}, nil, wrong("nodes", "a number is not valid")
	}
	return dataset, nodes, nil
}

// Conflicts explains why Metrics or Nodes failed with Conflicted.
func (s *Session) Conflicts(ctx context.Context, datasetID string) (Conflicts, error) {
	rows, err := query[struct {
		datasetRow
		Total    string   `json:"conflicting"`
		EventIDs []string `json:"event_ids"`
	}](ctx, s, "conflicts", map[string]string{"dataset": datasetID})
	if err != nil {
		return Conflicts{}, err
	}
	var n numbers
	if len(rows) != 1 {
		return Conflicts{}, wrong("conflicts", "wrong number of rows")
	}
	found := Conflicts{Dataset: rows[0].read(&n), Total: n.text(rows[0].Total), EventIDs: rows[0].EventIDs}
	if n.bad || len(found.EventIDs) == 0 {
		return Conflicts{}, wrong("conflicts", "the conflict is gone")
	}
	return found, nil
}

// Rejected counts the Kafka positions that name this dataset and were not valid.
func (s *Session) Rejected(ctx context.Context, datasetID string) (string, error) {
	rows, err := query[struct {
		Rejected string `json:"rejected"`
	}](ctx, s, "rejects", map[string]string{"dataset": datasetID})
	if err != nil {
		return "", err
	}
	var n numbers
	if len(rows) != 1 || n.text(rows[0].Rejected) == "" || n.bad {
		return "", wrong("rejects", "a number is not valid")
	}
	return rows[0].Rejected, nil
}
