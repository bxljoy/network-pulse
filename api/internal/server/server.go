// Package server is the HTTP side of the API: who may ask, what may be asked, and how
// answers and errors look.
package server

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json/v2"
	"log/slog"
	"net/http"
	"path"
	"strings"
	"time"

	"networkpulse/api/internal/catchup"
	"networkpulse/api/internal/clickhouse"
	"networkpulse/api/internal/registry"
)

const (
	requestTimeout  = 10 * time.Second
	registryTimeout = 3 * time.Second // PostgreSQL itself stops a statement after 2
	maxURI          = 8 << 10
)

// Registry is what the API reads from PostgreSQL.
type Registry interface {
	List(ctx context.Context, after string, limit int) ([]registry.Device, error)
	Find(ctx context.Context, nodeIDs []string) ([]registry.Device, error)
	Ping(ctx context.Context) error
}

// Meter counts for Prometheus. The route is a pattern and never a URL.
type Meter interface {
	Request(route string, status int, duration time.Duration)
	StoreError(store, kind string)
}

// API holds what the handlers need. Timeout is a field so that tests need not wait.
type API struct {
	Token      string
	Registry   Registry
	ClickHouse *clickhouse.Client
	Kafka      catchup.Offsets
	Log        *slog.Logger
	Timeout    time.Duration
	Meter      Meter // nil: nothing is counted
}

// Handler builds the whole chain. Checks run in this order: token, path and method, size,
// parameters. Only then is a store asked.
func (a *API) Handler() http.Handler {
	if a.Timeout == 0 {
		a.Timeout = requestTimeout
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", a.health)
	mux.HandleFunc("GET /readyz", a.ready)
	mux.HandleFunc("GET /v1/devices", a.devices)
	mux.HandleFunc("GET /v1/devices/{node_id}", a.device)
	mux.HandleFunc("GET /v1/datasets/{dataset_id}/metrics", a.metrics)
	mux.HandleFunc("GET /v1/datasets/{dataset_id}/nodes", a.nodes)
	return a.observe(a.authenticate(a.route(mux)))
}

type contextKey struct{}

func requestID(r *http.Request) string {
	id, _ := r.Context().Value(contextKey{}).(string)
	return id
}

// statusWriter remembers the status for the log.
type statusWriter struct {
	http.ResponseWriter
	status int
}

func (w *statusWriter) WriteHeader(status int) {
	if w.status == 0 {
		w.status = status
	}
	w.ResponseWriter.WriteHeader(status)
}

// observe gives the request an ID, and writes one log line at the end. The line has the
// route and not the URL, so nothing that a client sends gets into the log.
func (a *API) observe(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		started := time.Now()
		var random [8]byte
		rand.Read(random[:])
		r = r.WithContext(context.WithValue(r.Context(), contextKey{}, hex.EncodeToString(random[:])))
		out := &statusWriter{ResponseWriter: w}
		route := "none"
		defer func() {
			if recover() != nil { // a bug in our code; the text could contain anything
				a.Log.Error("internal error", "request_id", requestID(r))
				if out.status == 0 {
					fail(out, r, http.StatusInternalServerError, "internal_error", "")
				}
			}
			a.Log.Info("request", "request_id", requestID(r), "route", route, "status", out.status,
				"duration_ms", time.Since(started).Milliseconds())
			if a.Meter != nil {
				a.Meter.Request(route, out.status, time.Since(started))
			}
		}()
		out.Header().Set("X-Request-Id", requestID(r))
		next.ServeHTTP(out, r.WithContext(context.WithValue(r.Context(), routeKey{}, &route)))
	})
}

type routeKey struct{}

// authenticate compares hashes, so that the time it takes says nothing about the token.
func (a *API) authenticate(next http.Handler) http.Handler {
	want := sha256.Sum256([]byte(a.Token))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		token, isBearer := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
		got := sha256.Sum256([]byte(token))
		if r.URL.Path != "/healthz" && (!isBearer || a.Token == "" || subtle.ConstantTimeCompare(got[:], want[:]) != 1) {
			w.Header().Set("WWW-Authenticate", "Bearer")
			fail(w, r, http.StatusUnauthorized, "unauthorized", "")
			return
		}
		next.ServeHTTP(w, r)
	})
}

// route refuses what the mux would answer in its own style, and then enforces the deadline.
func (a *API) route(mux *http.ServeMux) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		asGet := r.Clone(r.Context())
		asGet.Method = http.MethodGet
		_, pattern := mux.Handler(asGet)
		if pattern == "" || path.Clean(r.URL.Path) != r.URL.Path {
			fail(w, r, http.StatusNotFound, "not_found", "")
			return
		}
		if route, ok := r.Context().Value(routeKey{}).(*string); ok {
			*route = pattern
		}
		if r.Method != http.MethodGet {
			w.Header().Set("Allow", http.MethodGet)
			fail(w, r, http.StatusMethodNotAllowed, "method_not_allowed", "")
			return
		}
		if len(r.RequestURI) > maxURI {
			fail(w, r, http.StatusRequestURITooLong, "uri_too_long", "")
			return
		}
		if r.ContentLength != 0 { // -1 means a body of unknown length
			fail(w, r, http.StatusBadRequest, "body_not_allowed", "")
			return
		}

		// TimeoutHandler answers at the deadline even if the handler is still busy. The
		// handler then ends in the background and gives back its ClickHouse place itself.
		late, err := json.Marshal(newProblem(r, http.StatusServiceUnavailable, "store_unavailable", "the request took too long"))
		if err != nil {
			panic(err)
		}
		w.Header().Set("Content-Type", "application/problem+json") // for the late answer
		http.TimeoutHandler(mux, a.Timeout, string(late)).ServeHTTP(w, r)
	})
}

func (a *API) health(w http.ResponseWriter, r *http.Request) {
	if _, problem := parameters(r); problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	write(w, http.StatusOK, "application/json", map[string]string{"status": "ok"})
}

func (a *API) ready(w http.ResponseWriter, r *http.Request) {
	if _, problem := parameters(r); problem != "" {
		fail(w, r, http.StatusBadRequest, "invalid_parameter", string(problem))
		return
	}
	word := func(err error) string {
		if err != nil {
			return "unavailable"
		}
		return "ok"
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	_, kafka := a.Kafka.GroupState(ctx)
	answer := struct {
		ClickHouse string `json:"clickhouse"`
		PostgreSQL string `json:"postgresql"`
		Kafka      string `json:"kafka"`
	}{word(a.ClickHouse.Ping(r.Context())), word(a.ping(r.Context())), word(kafka)}
	status := http.StatusOK
	if answer.ClickHouse != "ok" || answer.PostgreSQL != "ok" {
		status = http.StatusServiceUnavailable // Kafka is not needed for answers
	}
	write(w, status, "application/json", answer)
}

func (a *API) ping(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, registryTimeout)
	defer cancel()
	return a.Registry.Ping(ctx)
}

// clickhouseFailed writes the answer for an error that is not about a conflict.
func (a *API) clickhouseFailed(w http.ResponseWriter, r *http.Request, err error) {
	kind := clickhouse.Unavailable
	if known, ok := err.(*clickhouse.Error); ok {
		kind = known.Kind
		a.Log.Warn("store error", "request_id", requestID(r), "store", "clickhouse", "query", known.Query,
			"class", string(known.Kind), "code", known.Code, "detail", known.Detail)
	}
	a.countStoreError("clickhouse", string(kind))
	switch kind {
	case clickhouse.Busy:
		w.Header().Set("Retry-After", "1")
		fail(w, r, http.StatusServiceUnavailable, "busy", "two dataset requests are already running")
	case clickhouse.TooLarge:
		fail(w, r, http.StatusUnprocessableEntity, "query_too_large", "a limit on rows or memory was reached")
	default:
		fail(w, r, http.StatusServiceUnavailable, "store_unavailable", "ClickHouse gave no usable answer")
	}
}

func (a *API) registryFailed(w http.ResponseWriter, r *http.Request, err error) {
	a.Log.Warn("store error", "request_id", requestID(r), "store", "postgresql", "detail", registry.Describe(err))
	a.countStoreError("postgresql", "unavailable")
	fail(w, r, http.StatusServiceUnavailable, "store_unavailable", "PostgreSQL gave no usable answer")
}

func (a *API) countStoreError(store, kind string) {
	if a.Meter != nil {
		a.Meter.StoreError(store, kind)
	}
}
