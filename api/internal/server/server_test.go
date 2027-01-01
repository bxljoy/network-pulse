package server

import (
	"bytes"
	"context"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"networkpulse/api/internal/clickhouse"
	"networkpulse/api/internal/registry"
)

const (
	token   = "the-token"
	secret  = "s3cret-text"
	nodes   = "/v1/datasets/d/nodes"
	metrics = "/v1/datasets/d/metrics?start=2026-01-01T00:00:00.000000Z&end=2026-01-01T00:02:00.000000Z&window_us=60000000"
)

// stores are the three stores together. The zero value works and is caught up.
type stores struct {
	clickhouse string // "", "empty", "down", or an error number
	conflicted bool
	registry   func(context.Context) error
	kafka      func(context.Context) error
	query      func(context.Context) // runs inside each ClickHouse query
	nodeCount  int
	labelCount int

	running, most, queries atomic.Int32
	sync.Mutex
	order []string
}

func (s *stores) note(what string) { s.Lock(); s.order = append(s.order, what); s.Unlock() }

func (s *stores) List(ctx context.Context, after string, limit int) ([]registry.Device, error) {
	if s.registry != nil {
		if err := s.registry(ctx); err != nil {
			return nil, err
		}
	}
	var found []registry.Device
	for i := range 3 {
		if name := fmt.Sprintf("node-%03d", i); name > after && len(found) < limit {
			found = append(found, device(name))
		}
	}
	return found, nil
}

func device(name string) registry.Device {
	now := time.Date(2027, 1, 1, 0, 0, 0, 0, time.UTC)
	return registry.Device{NodeID: name, DisplayName: "A <device> & more", Region: "region-now", NetworkDomain: "core",
		Status: "active", CreatedAt: now, UpdatedAt: now}
}

// Find knows all nodes except node-001.
func (s *stores) Find(ctx context.Context, names []string) ([]registry.Device, error) {
	s.note("registry")
	if s.registry != nil {
		if err := s.registry(ctx); err != nil {
			return nil, err
		}
	}
	var found []registry.Device
	for _, name := range names {
		if name != "node-001" && strings.HasPrefix(name, "node-") {
			found = append(found, device(name))
		}
	}
	return found, nil
}

func (s *stores) Ping(ctx context.Context) error {
	if s.registry != nil {
		return s.registry(ctx)
	}
	return nil
}

func (s *stores) offsets(ctx context.Context) (map[int32]int64, error) {
	s.note("kafka")
	if s.kafka != nil {
		if err := s.kafka(ctx); err != nil {
			return nil, err
		}
	}
	return map[int32]int64{0: 0, 1: 0, 2: 0}, nil
}
func (s *stores) LogStarts(ctx context.Context) (map[int32]int64, error) { return s.offsets(ctx) }
func (s *stores) LogEnds(ctx context.Context) (map[int32]int64, error)   { return s.offsets(ctx) }
func (s *stores) Committed(ctx context.Context) (map[int32]int64, error) { return s.offsets(ctx) }
func (s *stores) GroupState(ctx context.Context) (string, error) {
	_, err := s.offsets(ctx)
	return "Empty", err
}

// ServeHTTP plays ClickHouse.
func (s *stores) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	sql, _ := io.ReadAll(r.Body)
	q := r.URL.Query()
	if s.clickhouse == "down" {
		w.WriteHeader(http.StatusInternalServerError)
		return
	}
	if r.URL.Path == "/ping" {
		return
	}
	s.note("clickhouse")
	s.queries.Add(1)
	now := s.running.Add(1)
	defer s.running.Add(-1)
	for most := s.most.Load(); now > most && !s.most.CompareAndSwap(most, now); most = s.most.Load() {
	}
	if s.query != nil {
		s.query(r.Context())
	}
	code := s.clickhouse
	isMain := q.Has("param_windows") || q.Has("param_limit")
	if s.conflicted && isMain {
		code = "395"
	}
	if code != "" && code != "empty" {
		w.Header().Set("X-ClickHouse-Exception-Code", code)
		fmt.Fprint(w, "Code: ", code, " SELECT ", secret)
		return
	}
	dataset := `"dataset_observations":"6","newest_observed_us":"1767225700000000","newest_broker_ms":"1767225700123"`
	if code == "empty" {
		dataset = `"dataset_observations":"0","newest_observed_us":"0","newest_broker_ms":"0"`
	}
	var rows []string
	switch {
	case q.Has("param_windows"):
		rows = []string{
			`{"window_start_us":"1767225600000000","observation_count":"2","sample_count":"2","bytes":"5","sent":"9","lost":"1","latency":"7","p95":"4","p99":"4","outside_range":"4",` + dataset + `}`,
			`{"window_start_us":"1767225660000000","observation_count":"0","sample_count":"0","bytes":"0","sent":"0","lost":"0","latency":"0","p95":null,"p99":null,"outside_range":"4",` + dataset + `}`}
	case q.Has("param_limit"):
		var limit int
		fmt.Sscan(q.Get("param_limit"), &limit)
		labels := `["1767225600000000","region-old","core","1767225600000000"]` +
			strings.Repeat(`,["1767225600000000","region-old","edge","1767225600000000"]`, min(max(s.labelCount, 1), 10)-1)
		for i := range s.nodeCount {
			if name := fmt.Sprintf("node-%03d", i); name > q.Get("param_after") && len(rows) < limit {
				rows = append(rows, fmt.Sprintf(`{"node_id":"%s","observation_count":"2","first_us":"1767225600000000","last_us":"1767225600000000","label_count":"%d","first_labels":[%s],%s}`,
					name, max(s.labelCount, 1), labels, dataset))
			}
		}
		if len(rows) == 0 {
			rows = []string{`{"node_id":"","observation_count":"0","first_us":"0","last_us":"0","label_count":"0","first_labels":[],` + dataset + `}`}
		}
	case bytes.Contains(sql, []byte("AS rejected")):
		rows = []string{`{"rejected":"3"}`}
	default:
		rows = []string{`{"conflicting":"2","event_ids":["event-a","event-b"],` + dataset + `}`}
	}
	fmt.Fprintf(w, `{"data":[%s],"rows":%d}`, strings.Join(rows, ","), len(rows))
}

func start(t *testing.T, s *stores) (*API, *bytes.Buffer) {
	server := httptest.NewServer(s)
	t.Cleanup(server.Close)
	log := &bytes.Buffer{}
	return &API{Token: token, Registry: s, Kafka: s, ClickHouse: clickhouse.New(server.URL, "np_api", secret),
		Log: slog.New(slog.NewJSONHandler(log, nil))}, log
}

func get(h http.Handler, target string) *httptest.ResponseRecorder {
	return send(h, "GET", target, token, nil)
}

func send(h http.Handler, method, target, withToken string, body io.Reader) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, "http://127.0.0.1:8080"+target, body)
	if withToken != "" {
		r.Header.Set("Authorization", "Bearer "+withToken)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func code(t *testing.T, w *httptest.ResponseRecorder) string {
	var body struct {
		Code      string `json:"code"`
		RequestID string `json:"request_id"`
	}
	if err := json.Unmarshal(w.Body.Bytes(), &body); err != nil {
		t.Fatal(err, w.Body)
	}
	if body.Code != "" && body.RequestID != w.Header().Get("X-Request-Id") {
		t.Error("the request ID in the body is another one")
	}
	return body.Code
}

var errDown = errors.New("down: " + secret + " SELECT")

func fails(context.Context) error  { return errDown }
func panics(context.Context) error { panic(secret) }

// AC15: each path and each status, checked against the contract.
func TestEveryPathAndStatus(t *testing.T) {
	c := loadContract(t)
	paths := []string{"/healthz", "/readyz", "/v1/devices", "/v1/devices/node-000", metrics, nodes}
	type expectation struct {
		name         string
		stores       *stores
		method, path string
		token        string
		body         io.Reader
		status       int
		code         string
	}
	var all []expectation
	add := func(s *stores, status int, code string, paths ...string) {
		for _, path := range paths {
			all = append(all, expectation{stores: s, method: "GET", path: path, token: token, status: status, code: code})
		}
	}
	add(&stores{nodeCount: 3}, 200, "", paths...)
	add(&stores{nodeCount: 3, labelCount: 11, kafka: fails}, 200, "", "/readyz", metrics, nodes)
	add(&stores{clickhouse: "empty"}, 404, "dataset_not_found", metrics, nodes)
	add(&stores{}, 404, "device_not_found", "/v1/devices/other")
	add(&stores{conflicted: true}, 409, "dataset_conflicted", metrics, nodes)
	add(&stores{clickhouse: "158"}, 422, "query_too_large", metrics, nodes)
	add(&stores{clickhouse: "241"}, 422, "query_too_large", metrics, nodes)
	add(&stores{clickhouse: "202"}, 503, "busy", metrics, nodes)
	add(&stores{clickhouse: "159"}, 503, "store_unavailable", metrics, nodes)
	add(&stores{clickhouse: "down"}, 503, "store_unavailable", metrics, nodes)
	add(&stores{clickhouse: "down"}, 503, "", "/readyz")
	add(&stores{clickhouse: "down"}, 200, "", "/v1/devices", "/v1/devices/node-000")
	add(&stores{nodeCount: 1, registry: fails}, 503, "store_unavailable", "/v1/devices", "/v1/devices/node-000", nodes)
	add(&stores{registry: fails}, 503, "", "/readyz")
	add(&stores{registry: fails}, 200, "", metrics)
	add(&stores{registry: panics}, 500, "internal_error", "/readyz", "/v1/devices", "/v1/devices/node-000")
	add(&stores{kafka: panics}, 500, "internal_error", metrics, nodes)
	add(&stores{}, 404, "not_found", "/", "/v1", "/v1/devices/", "/v1/devices/a/b", "/v1//devices", "/v1/x/../devices",
		"/v1/datasets/d", "/healthz/", "/metrics")
	long := strings.Repeat("x", maxURI)
	for _, path := range paths {
		separator := "?"
		if strings.Contains(path, "?") {
			separator = "&"
		}
		add(&stores{}, 414, "uri_too_long", path+separator+"x="+long)
		all = append(all,
			expectation{method: "GET", path: path, token: token, body: strings.NewReader("{}"), status: 400, code: "body_not_allowed"},
			expectation{method: "GET", path: path, token: token, body: io.MultiReader(strings.NewReader("")), status: 400, code: "body_not_allowed"},
			expectation{method: "POST", path: path, token: token, status: 405, code: "method_not_allowed"},
			expectation{method: "HEAD", path: path, token: token, status: 405, code: "method_not_allowed"})
		if path != "/healthz" {
			for _, wrong := range []string{"", "wrong", token + "x", token[:3]} {
				all = append(all, expectation{method: "GET", path: path, token: wrong, status: 401, code: "unauthorized"},
					expectation{method: "POST", path: path, token: wrong, status: 401, code: "unauthorized"})
			}
		}
	}
	all = append(all, expectation{method: "GET", path: "/unknown", status: 401, code: "unauthorized"},
		expectation{method: "GET", path: "/healthz", status: 200})

	for _, e := range all {
		t.Run(fmt.Sprintf("%s %.40s %d %s", e.method, e.path, e.status, e.code), func(t *testing.T) {
			if e.stores == nil {
				e.stores = &stores{}
			}
			api, log := start(t, e.stores)
			w := send(api.Handler(), e.method, e.path, e.token, e.body)
			if w.Code != e.status || code(t, w) != e.code {
				t.Fatalf("got %d %s", w.Code, w.Body)
			}
			if err := c.check(e.method, e.path, w.Code, w.Header(), w.Body.Bytes()); err != nil {
				t.Error(err)
			}
			if (e.code == "busy") != (w.Header().Get("Retry-After") != "") {
				t.Error("Retry-After belongs to busy")
			}
			for _, text := range []string{secret, token, "SELECT"} { // AC17
				if strings.Contains(w.Body.String(), text) || strings.Contains(log.String(), text) {
					t.Errorf("%q got out: %s %s", text, w.Body, log)
				}
			}
			if strings.Count(log.String(), `"msg":"request"`) != 1 {
				t.Error("one log line for each request:", log)
			}
			if e.status < 500 && e.status != 200 && e.status != 404 && e.status != 409 && e.status != 422 && len(e.stores.order) > 0 {
				t.Error("a store was asked:", e.stores.order)
			}
		})
	}
	if missing := c.missing(); len(missing) > 0 {
		t.Error("in the contract, but never seen: ", missing)
	}
}

func TestParameters(t *testing.T) {
	base := "/v1/datasets/d/metrics?"
	s := "start=2026-01-01T00:00:00.000000Z"
	e := "&end=2026-01-01T00:02:00.000000Z"
	w := "&window_us=60000000"
	c := loadContract(t)
	for target, valid := range map[string]bool{
		base + s + e + w: true,
		base + s + e + w + "&region=r&network_domain=d": true,
		base + e + w:                                             false,
		base + s + w:                                             false,
		base + s + e:                                             false,
		base + s + e + w + "&x=1":                                false,
		base + s + e + w + w:                                     false,
		base + s + e + w + "&region=":                            false,
		base + s + e + w + "&region=a%20b":                       false,
		base + s + e + w + "&node_id=" + "a%27OR%271":            false,
		base + s + e + w + "&region=" + long(65):                 false,
		base + s + e + w + ";x=1":                                false,
		base + s + e + w + "&x=%zz":                              false,
		base + s + e + "&window_us=0":                            false,
		base + s + e + "&window_us=-60000000":                    false,
		base + s + e + "&window_us=%2B60000000":                  false,
		base + s + e + "&window_us=060000000":                    false,
		base + s + e + "&window_us=6e7":                          false,
		base + s + e + "&window_us=86400000001":                  false,
		base + s + e + "&window_us=7000000":                      false, // not aligned
		base + s + e + "&window_us=100000":                       false, // 1200 windows
		base + s + "&end=2026-01-01T00:00:00.000000Z" + w:        false,
		base + s + "&end=2025-01-01T00:00:00.000000Z" + w:        false,
		base + s + "&end=2026-01-01T00:02:00Z" + w:               false,
		base + s + "&end=2026-01-01T00:02:00.000Z" + w:           false,
		base + s + "&end=2026-01-01T00:02:00,000000Z" + w:        false,
		base + s + "&end=2026-01-01T00:02:00.000000%2B00:00" + w: false,
		base + s + "&end=2026-02-30T00:02:00.000000Z" + w:        false,
		base + "start=1999-12-30T00:00:00.000000Z&end=1999-12-30T00:01:00.000000Z" + w: false,
		base + "start=2100-01-02T00:00:00.000000Z&end=2100-01-02T00:01:00.000000Z" + w: false,
		"/v1/datasets/a%20b/nodes":      false,
		"/v1/datasets/a%2Fb/nodes":      false,
		"/v1/datasets/d/nodes":          true,
		"/v1/devices?limit=1":           true,
		"/v1/devices?limit=200":         true,
		"/v1/devices?limit=0":           false,
		"/v1/devices?limit=201":         false,
		"/v1/devices?limit=":            false,
		"/v1/devices?limit":             false,
		"/v1/devices?limit=1&limit=1":   false,
		"/v1/devices?after=a%00":        false,
		"/v1/devices?after=" + long(64): true,
		"/v1/devices?offset=1":          false,
		"/v1/devices/a.b":               false,
		"/v1/devices/node-000?x=1":      false,
		"/healthz?x=1":                  false,
		"/readyz?x=1":                   false,
	} {
		t.Run(fmt.Sprintf("%.150s", target), func(t *testing.T) {
			st := &stores{nodeCount: 1}
			api, _ := start(t, st)
			w := get(api.Handler(), target)
			if valid && w.Code != 200 || !valid && (w.Code != 400 || code(t, w) != "invalid_parameter" || len(st.order) > 0) {
				t.Fatalf("%d %s, stores asked: %v", w.Code, w.Body, st.order)
			}
			if err := c.check("GET", target, w.Code, w.Header(), w.Body.Bytes()); err != nil && !strings.Contains(target, "%zz") && !strings.Contains(target, "%2F") {
				t.Error(err)
			}
		})
	}
}

func long(n int) string { return strings.Repeat("a", n) }

func TestMetricsText(t *testing.T) {
	api, _ := start(t, &stores{})
	body := get(api.Handler(), metrics).Body.String()
	for _, part := range []string{
		`"dataset_observations":"6","outside_range":"4"`, `"region":null`,
		`{"window_start":"2026-01-01T00:00:00.000000Z","window_end":"2026-01-01T00:01:00.000000Z","coverage":"unknown"`,
		`"packet_loss":{"numerator":"1","denominator":"9"}`, `"latency_mean_us":{"numerator":"7","denominator":"2"}`,
		`"packet_loss":null,"sample_count":"0","latency_sum_us":"0","latency_mean_us":null,"latency_p95_us":null`,
		`"newest_broker_time":"2026-01-01T00:01:40.123Z"`, `"completeness":{"status":"unknown","rejected_records":"3"}`,
		`{"partition":2,"state":"caught_up","log_start":"0","committed":"0","log_end":"0","lag":"0"}`,
	} {
		if !strings.Contains(body, part) {
			t.Errorf("missing %s in %s", part, body)
		}
	}
}

// AC9: first all Kafka reads, then ClickHouse, then PostgreSQL. AC11: two queries at most
// in one request, one after the other.
func TestOrderOfStores(t *testing.T) {
	s := &stores{nodeCount: 1}
	api, _ := start(t, s)
	if w := get(api.Handler(), nodes); w.Code != 200 {
		t.Fatal(w.Body)
	}
	if got := strings.Join(s.order, " "); got != "kafka kafka kafka kafka clickhouse clickhouse registry" {
		t.Fatal(got)
	}
	if s.most.Load() != 1 {
		t.Fatal("two queries at the same time in one request")
	}
}

type nodesAnswer struct {
	Nodes []struct {
		NodeID   string `json:"node_id"`
		Observed struct {
			Labels    []struct{ Region string } `json:"labels"`
			Truncated bool                      `json:"labels_truncated"`
		} `json:"observed"`
		Registry *struct{ Region string } `json:"registry"`
	} `json:"nodes"`
	Devices []struct {
		NodeID string `json:"node_id"`
	} `json:"devices"`
	NextAfter *string `json:"next_after"`
}

func TestPages(t *testing.T) {
	api, _ := start(t, &stores{nodeCount: 3, labelCount: 11})
	handler := api.Handler()
	for _, path := range []string{nodes, "/v1/devices"} {
		for limit := 1; limit <= 4; limit++ {
			var found []string
			after := ""
			for {
				var page nodesAnswer
				w := get(handler, fmt.Sprintf("%s?limit=%d%s", path, limit, after))
				if err := json.Unmarshal(w.Body.Bytes(), &page, json.MatchCaseInsensitiveNames(true)); err != nil {
					t.Fatal(err, w.Body)
				}
				for _, n := range page.Nodes {
					found = append(found, n.NodeID)
					if (n.Registry == nil) != (n.NodeID == "node-001") || len(n.Observed.Labels) != 10 || !n.Observed.Truncated {
						t.Error("wrong node", n)
					}
				}
				for _, d := range page.Devices {
					found = append(found, d.NodeID)
				}
				if page.NextAfter == nil {
					break
				}
				after = "&after=" + *page.NextAfter
			}
			if strings.Join(found, " ") != "node-000 node-001 node-002" {
				t.Errorf("%s limit %d: %v", path, limit, found)
			}
		}
		w := get(handler, path+"?after=zzz")
		if !strings.Contains(w.Body.String(), `:[],"next_after":null`) {
			t.Error("beyond the end", w.Body)
		}
	}
}

// C2: a store that ignores its context cannot hold up the answer. The query's place stays
// taken until the call has really ended.
func TestDeadlineWithAStubbornStore(t *testing.T) {
	release := make(chan struct{})
	stubborn := func(context.Context) error { <-release; return errDown }
	s := &stores{nodeCount: 1, kafka: stubborn, registry: stubborn}
	api, _ := start(t, s)
	api.Timeout = 50 * time.Millisecond
	handler, c := api.Handler(), loadContract(t)

	for i, path := range []string{"/readyz", "/v1/devices", nodes, metrics} {
		started := time.Now()
		w := get(handler, path)
		if w.Code != 503 || code(t, w) != "store_unavailable" || time.Since(started) > time.Second {
			t.Fatal(i, w.Code, w.Body, time.Since(started))
		}
		if err := c.check("GET", path, w.Code, w.Header(), w.Body.Bytes()); err != nil {
			t.Error(err)
		}
	}
	// nodes and metrics still run in the background, so both places are taken.
	if w := get(handler, nodes); code(t, w) != "busy" {
		t.Fatal(w.Body)
	}
	close(release)
	for i := 0; ; i++ {
		if w := get(handler, metrics); w.Code == 200 {
			break
		} else if i > 100 {
			t.Fatal("the places never came back: ", w.Body)
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func TestTheRealDeadline(t *testing.T) {
	api, _ := start(t, &stores{})
	api.Handler()
	if api.Timeout != 10*time.Second {
		t.Fatal(api.Timeout)
	}
}

// AC11: whatever arrives at once, ClickHouse never sees more than two queries.
func TestManyRequestsAtOnce(t *testing.T) {
	s := &stores{nodeCount: 2, query: func(context.Context) { time.Sleep(5 * time.Millisecond) }}
	api, _ := start(t, s)
	handler := api.Handler()
	var wait sync.WaitGroup
	var ok, busy atomic.Int32
	for i := range 60 {
		wait.Go(func() {
			w := get(handler, []string{nodes, metrics}[i%2])
			switch {
			case w.Code == 200:
				ok.Add(1)
			case w.Code == 503 && strings.Contains(w.Body.String(), `"busy"`):
				busy.Add(1)
			default:
				t.Error(w.Code, w.Body)
			}
		})
	}
	wait.Wait()
	if s.most.Load() > 2 || ok.Load() < 2 || busy.Load() == 0 {
		t.Fatalf("%d at once, %d ok, %d busy", s.most.Load(), ok.Load(), busy.Load())
	}
}

// When the client leaves, the running query is cancelled.
func TestAClientThatLeaves(t *testing.T) {
	began, ended := make(chan struct{}), make(chan struct{})
	s := &stores{query: func(ctx context.Context) { close(began); <-ctx.Done(); close(ended) }}
	api, _ := start(t, s)
	ctx, cancel := context.WithCancel(t.Context())
	go func() { <-began; cancel() }()
	r := httptest.NewRequest("GET", metrics, nil).WithContext(ctx)
	r.Header.Set("Authorization", "Bearer "+token)
	api.Handler().ServeHTTP(httptest.NewRecorder(), r)
	select {
	case <-ended:
	case <-time.After(5 * time.Second):
		t.Fatal("the query went on")
	}
}
