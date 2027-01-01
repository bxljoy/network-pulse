package server

import (
	"context"
	"errors"
	"net/http"
	"strconv"
	"time"

	"networkpulse/api/internal/catchup"
	"networkpulse/api/internal/clickhouse"
	"networkpulse/api/internal/m1time"
	"networkpulse/api/internal/registry"
)

// dataStatus answers three separate questions. None of the answers implies another.
type dataStatus struct {
	CatchUp        catchUpBody        `json:"catch_up"`        // has the consumer stored what Kafka has?
	EventFreshness eventFreshnessBody `json:"event_freshness"` // how recent are the stored events?
	Completeness   completenessBody   `json:"completeness"`    // are all expected records there?
}

type catchUpBody struct {
	Status        string          `json:"status"`
	SampledFrom   string          `json:"sampled_from"`
	SampledTo     string          `json:"sampled_to"`
	ConsumerGroup *string         `json:"consumer_group"`
	Partitions    []partitionBody `json:"partitions"`
}

type partitionBody struct {
	Partition int32   `json:"partition"`
	State     string  `json:"state"`
	LogStart  *string `json:"log_start"`
	Committed *string `json:"committed"`
	LogEnd    *string `json:"log_end"`
	Lag       *string `json:"lag"`
}

type eventFreshnessBody struct {
	NewestObservedAt *string `json:"newest_observed_at"`
	NewestBrokerTime *string `json:"newest_broker_time"`
}

type completenessBody struct {
	Status          string `json:"status"`
	RejectedRecords string `json:"rejected_records"`
}

func newDataStatus(s catchup.Sample, d clickhouse.Dataset, rejected string) *dataStatus {
	decimal := func(value *int64) *string {
		if value == nil {
			return nil
		}
		text := strconv.FormatInt(*value, 10)
		return &text
	}
	status := &dataStatus{
		CatchUp: catchUpBody{Status: s.Status, SampledFrom: m1time.Format(s.From.UnixMicro()),
			SampledTo: m1time.Format(s.To.UnixMicro()), ConsumerGroup: s.GroupState},
		// The API has no manifest, so it can never know what is missing.
		Completeness: completenessBody{Status: "unknown", RejectedRecords: rejected},
	}
	for _, p := range s.Partitions {
		status.CatchUp.Partitions = append(status.CatchUp.Partitions, partitionBody{p.Partition, p.State,
			decimal(p.LogStart), decimal(p.Committed), decimal(p.LogEnd), decimal(p.Lag)})
	}
	if d.Observations > 0 {
		observed, arrived := m1time.Format(d.NewestObservedUS), m1time.FormatMilli(d.NewestBrokerMS)
		status.EventFreshness = eventFreshnessBody{&observed, &arrived}
	}
	return status
}

// readDataset does what both dataset endpoints have in common. ask runs the main query; it
// returns false if an error has already been answered.
//
// The offsets are read first and ClickHouse second. See catchup.Take for the reason.
func (a *API) readDataset(w http.ResponseWriter, r *http.Request, ask func(*clickhouse.Session) (clickhouse.Dataset, error)) (*dataStatus, clickhouse.Dataset, bool) {
	datasetID := r.PathValue("dataset_id")
	session, err := a.ClickHouse.Open(requestID(r))
	if err != nil {
		a.clickhouseFailed(w, r, err)
		return nil, clickhouse.Dataset{}, false
	}
	defer session.Close()

	sample := catchup.Take(r.Context(), a.Kafka, time.Now)
	dataset, err := ask(session)

	var conflicts clickhouse.Conflicts
	var known *clickhouse.Error
	conflicted := errors.As(err, &known) && known.Kind == clickhouse.Conflicted
	if conflicted {
		conflicts, err = session.Conflicts(r.Context(), datasetID)
		dataset = conflicts.Dataset
	}
	var rejected string
	if err == nil {
		rejected, err = session.Rejected(r.Context(), datasetID)
	}
	if err != nil {
		a.clickhouseFailed(w, r, err)
		return nil, clickhouse.Dataset{}, false
	}

	status := newDataStatus(sample, dataset, rejected)
	switch {
	case conflicted:
		p := newProblem(r, http.StatusConflict, "dataset_conflicted", "events of this dataset have more than one content, so there are no metrics")
		p.DataStatus, p.ConflictingEvents, p.EventIDs = status, conflicts.Total, conflicts.EventIDs
		p.write(w)
		return nil, dataset, false
	case dataset.Observations == 0:
		p := newProblem(r, http.StatusNotFound, "dataset_not_found", "no stored observations; data_status shows whether some may be on their way")
		p.DataStatus = status
		p.write(w)
		return nil, dataset, false
	}
	return status, dataset, true
}

type ratio struct {
	Numerator   string `json:"numerator"`
	Denominator string `json:"denominator"`
}

// newRatio follows M1: the pair is not reduced, and there is no ratio over zero.
func newRatio(numerator, denominator string) *ratio {
	if denominator == "0" {
		return nil
	}
	return &ratio{numerator, denominator}
}

// windowBody has the fields and the text format of an M1 aggregate.
type windowBody struct {
	WindowStart      string  `json:"window_start"`
	WindowEnd        string  `json:"window_end"`
	Coverage         string  `json:"coverage"`
	ObservationCount string  `json:"observation_count"`
	BytesSum         string  `json:"bytes_sum"`
	PacketsSentSum   string  `json:"packets_sent_sum"`
	PacketsLostSum   string  `json:"packets_lost_sum"`
	PacketLoss       *ratio  `json:"packet_loss"`
	SampleCount      string  `json:"sample_count"`
	LatencySumUS     string  `json:"latency_sum_us"`
	LatencyMeanUS    *ratio  `json:"latency_mean_us"`
	LatencyP95US     *string `json:"latency_p95_us"`
	LatencyP99US     *string `json:"latency_p99_us"`
}

func newWindowBody(w clickhouse.Window, width int64) windowBody {
	return windowBody{
		WindowStart: m1time.Format(w.StartUS), WindowEnd: m1time.Format(w.StartUS + width),
		Coverage: "unknown", ObservationCount: w.Observations,
		BytesSum: w.Bytes, PacketsSentSum: w.Sent, PacketsLostSum: w.Lost, PacketLoss: newRatio(w.Lost, w.Sent),
		SampleCount: w.Samples, LatencySumUS: w.Latency, LatencyMeanUS: newRatio(w.Latency, w.Samples),
		LatencyP95US: w.P95, LatencyP99US: w.P99,
	}
}

type filtersBody struct {
	Region        *string `json:"region"`
	NetworkDomain *string `json:"network_domain"`
	NodeID        *string `json:"node_id"`
}

func optional(text string) *string {
	if text == "" {
		return nil
	}
	return &text
}

func (a *API) metrics(w http.ResponseWriter, r *http.Request) {
	asked, problem := parseRange(r)
	if problem == "" && !registry.Identifier.MatchString(asked.DatasetID) {
		problem = "dataset_id is not valid"
	}
	if problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	var found clickhouse.Metrics
	status, dataset, ok := a.readDataset(w, r, func(s *clickhouse.Session) (_ clickhouse.Dataset, err error) {
		found, err = s.Metrics(r.Context(), asked)
		return found.Dataset, err
	})
	if !ok {
		return
	}
	windows := make([]windowBody, 0, len(found.Windows))
	for _, one := range found.Windows {
		windows = append(windows, newWindowBody(one, asked.WindowUS))
	}
	write(w, http.StatusOK, "application/json", struct {
		DatasetID           string       `json:"dataset_id"`
		ObservedFilters     filtersBody  `json:"observed_filters"`
		DatasetObservations string       `json:"dataset_observations"`
		OutsideRange        string       `json:"outside_range"`
		Windows             []windowBody `json:"windows"`
		DataStatus          *dataStatus  `json:"data_status"`
	}{asked.DatasetID, filtersBody{optional(asked.Region), optional(asked.NetworkDomain), optional(asked.NodeID)},
		strconv.FormatInt(dataset.Observations, 10), found.OutsideRange, windows, status})
}

type labelBody struct {
	Region             string `json:"region"`
	NetworkDomain      string `json:"network_domain"`
	FirstIntervalStart string `json:"first_interval_start"`
	LastIntervalStart  string `json:"last_interval_start"`
}

// observedBody and registryBody keep history and the present apart. The first comes from
// the telemetry and never changes; the second is what PostgreSQL says now.
type observedBody struct {
	ObservationCount   string      `json:"observation_count"`
	FirstIntervalStart string      `json:"first_interval_start"`
	LastIntervalStart  string      `json:"last_interval_start"`
	Labels             []labelBody `json:"labels"`
	LabelsTruncated    bool        `json:"labels_truncated"`
}

type registryBody struct {
	DisplayName   string `json:"display_name"`
	Region        string `json:"region"`
	NetworkDomain string `json:"network_domain"`
	Status        string `json:"status"`
	UpdatedAt     string `json:"updated_at"`
}

type nodeBody struct {
	NodeID   string        `json:"node_id"`
	Observed observedBody  `json:"observed"`
	Registry *registryBody `json:"registry"` // null: the device is not registered
}

func (a *API) nodes(w http.ResponseWriter, r *http.Request) {
	datasetID := r.PathValue("dataset_id")
	page, problem := parsePage(r)
	if problem == "" && !registry.Identifier.MatchString(datasetID) {
		problem = "dataset_id is not valid"
	}
	if problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	var found []clickhouse.Node
	status, dataset, ok := a.readDataset(w, r, func(s *clickhouse.Session) (d clickhouse.Dataset, err error) {
		d, found, err = s.Nodes(r.Context(), datasetID, page.after, page.limit+1)
		return d, err
	})
	if !ok {
		return
	}
	found, next := cut(found, page.limit, func(n clickhouse.Node) string { return n.NodeID })

	registered, err := a.registered(r.Context(), found)
	if err != nil { // never answer null here: that would mean "not registered"
		a.registryFailed(w, r, err)
		return
	}
	bodies := make([]nodeBody, 0, len(found))
	for _, n := range found {
		body := nodeBody{NodeID: n.NodeID, Registry: registered[n.NodeID], Observed: observedBody{
			ObservationCount: n.Observations, FirstIntervalStart: m1time.Format(n.FirstUS),
			LastIntervalStart: m1time.Format(n.LastUS), LabelsTruncated: n.Truncated}}
		for _, l := range n.Labels {
			body.Observed.Labels = append(body.Observed.Labels,
				labelBody{l.Region, l.NetworkDomain, m1time.Format(l.FirstUS), m1time.Format(l.LastUS)})
		}
		bodies = append(bodies, body)
	}
	write(w, http.StatusOK, "application/json", struct {
		DatasetID           string      `json:"dataset_id"`
		DatasetObservations string      `json:"dataset_observations"`
		Nodes               []nodeBody  `json:"nodes"`
		NextAfter           *string     `json:"next_after"`
		DataStatus          *dataStatus `json:"data_status"`
	}{datasetID, strconv.FormatInt(dataset.Observations, 10), bodies, next, status})
}

func (a *API) registered(ctx context.Context, nodes []clickhouse.Node) (map[string]*registryBody, error) {
	result := map[string]*registryBody{}
	if len(nodes) == 0 {
		return result, nil
	}
	var names []string
	for _, n := range nodes {
		names = append(names, n.NodeID)
	}
	ctx, cancel := context.WithTimeout(ctx, registryTimeout)
	defer cancel()
	devices, err := a.Registry.Find(ctx, names)
	for _, d := range devices {
		result[d.NodeID] = &registryBody{d.DisplayName, d.Region, d.NetworkDomain, d.Status, m1time.Format(d.UpdatedAt.UnixMicro())}
	}
	return result, err
}
