// Package metrics gives Prometheus numbers about np-api itself and about the way from Kafka
// to ClickHouse (M5 specification, sections 5.2 to 5.4).
//
// The rule everything serves: what is not known is left out. Prometheus then ends the series,
// and nobody can mistake "unknown" for 0.
package metrics

import (
	"net/http"
	"strconv"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// The fixed label values. Nothing that a client sends can become a label.
var (
	queryRoutes = []string{"GET /v1/devices", "GET /v1/devices/{node_id}",
		"GET /v1/datasets/{dataset_id}/metrics", "GET /v1/datasets/{dataset_id}/nodes"}
	otherRoutes = []string{"GET /healthz", "GET /readyz", "none"}
	// What the contract allows on /v1. 401 is missing: it is decided before the route is known.
	queryCodes  = []int{200, 400, 404, 405, 409, 414, 422, 500, 503}
	storeErrors = map[string][]string{
		"clickhouse": {"busy", "too_large", "unavailable"},
		"postgresql": {"unavailable"},
	}
)

// Requests counts what the HTTP side reports. It is safe for concurrent use.
type Requests struct {
	total    *prometheus.CounterVec
	duration *prometheus.HistogramVec
	errors   *prometheus.CounterVec
}

// NewRequests creates the series that matter with the value 0. Otherwise the first 503 would
// be the first value of its series, and rate() sees no increase in a first value.
func NewRequests() *Requests {
	r := &Requests{
		total: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "np_api_requests_total", Help: "Answered requests."}, []string{"route", "code"}),
		duration: prometheus.NewHistogramVec(prometheus.HistogramOpts{
			Name: "np_api_request_seconds", Help: "Time until the answer was written.",
			Buckets: []float64{0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10}}, []string{"route"}),
		errors: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "np_api_store_errors_total", Help: "Why a store gave no usable answer."}, []string{"store", "kind"}),
	}
	for _, route := range queryRoutes {
		r.duration.WithLabelValues(route)
		for _, code := range queryCodes {
			r.total.WithLabelValues(route, strconv.Itoa(code))
		}
	}
	for _, route := range otherRoutes {
		r.duration.WithLabelValues(route)
	}
	for store, kinds := range storeErrors {
		for _, kind := range kinds {
			r.errors.WithLabelValues(store, kind)
		}
	}
	return r
}

// Request counts one answer.
func (r *Requests) Request(route string, status int, duration time.Duration) {
	r.total.WithLabelValues(route, strconv.Itoa(status)).Inc()
	r.duration.WithLabelValues(route).Observe(duration.Seconds())
}

// StoreError counts one failed question to a store.
func (r *Requests) StoreError(store, kind string) {
	r.errors.WithLabelValues(store, kind).Inc()
}

// Handler answers GET /metrics, and nothing else.
func Handler(requests *Requests, pipeline *Pipeline) http.Handler {
	// A registry of our own: the library's global one could contain anything.
	registry := prometheus.NewRegistry()
	registry.MustRegister(requests.total, requests.duration, requests.errors, pipeline,
		collectors.NewGoCollector(), collectors.NewProcessCollector(collectors.ProcessCollectorOpts{}))
	mux := http.NewServeMux()
	mux.Handle("GET /metrics", promhttp.HandlerFor(registry, promhttp.HandlerOpts{}))
	return mux
}
