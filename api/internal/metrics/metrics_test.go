package metrics

import (
	"context"
	"errors"
	"fmt"
	"net/http/httptest"
	"regexp"
	"slices"
	"strings"
	"testing"
	"time"

	"networkpulse/api/internal/catchup"
)

// fake is a Kafka whose answers a test can change. A nil map means no answer.
type fake struct {
	starts, ends, committed map[int32]int64
	topic                   string
	hang                    bool
}

func same(value int64) map[int32]int64 { return map[int32]int64{0: value, 1: value, 2: value} }

func (f *fake) answer(ctx context.Context, values map[int32]int64) (map[int32]int64, error) {
	if f.hang {
		<-ctx.Done()
	}
	if values == nil || f.hang {
		return nil, errors.New("down")
	}
	return values, nil
}
func (f *fake) LogStarts(ctx context.Context) (map[int32]int64, error) {
	return f.answer(ctx, f.starts)
}
func (f *fake) LogEnds(ctx context.Context) (map[int32]int64, error) { return f.answer(ctx, f.ends) }
func (f *fake) Committed(ctx context.Context) (map[int32]int64, error) {
	return f.answer(ctx, f.committed)
}
func (f *fake) GroupState(ctx context.Context) (string, error) {
	_, err := f.answer(ctx, f.ends)
	return "Stable", err
}
func (f *fake) TopicID(ctx context.Context) (string, error) {
	_, err := f.answer(ctx, f.ends)
	return f.topic, err
}

func up(context.Context) error   { return nil }
func down(context.Context) error { return errors.New("down") }

// scrape returns only our own lines, without comments and the Go runtime.
func scrape(t *testing.T, r *Requests, p *Pipeline) []string {
	t.Helper()
	answer := httptest.NewRecorder()
	Handler(r, p).ServeHTTP(answer, httptest.NewRequest("GET", "/metrics", nil))
	if answer.Code != 200 {
		t.Fatal(answer.Code, answer.Body)
	}
	var lines []string
	for line := range strings.Lines(answer.Body.String()) {
		if strings.HasPrefix(line, "np_") {
			lines = append(lines, strings.TrimSpace(line))
		}
	}
	return lines
}

func having(lines []string, prefix string) []string {
	return slices.DeleteFunc(slices.Clone(lines), func(l string) bool { return !strings.HasPrefix(l, prefix) })
}

// AC4: what is not known is absent, and never 0 or an older value.
func TestUnknownIsAbsent(t *testing.T) {
	kafka := &fake{starts: same(0), ends: same(10), committed: same(7), topic: "a"}
	stores := map[string]func(context.Context) error{"clickhouse": up, "postgresql": down}
	p := NewPipeline(kafka, stores)
	r := NewRequests()
	expect := func(step string, want map[string]int, contains ...string) {
		t.Helper()
		lines := scrape(t, r, p)
		for prefix, count := range want {
			if got := having(lines, prefix); len(got) != count {
				t.Errorf("%s: %d lines of %s, want %d: %v", step, len(got), prefix, count, got)
			}
		}
		for _, line := range contains {
			if !slices.Contains(lines, line) {
				t.Errorf("%s: no line %q", step, line)
			}
		}
	}
	all := map[string]int{"np_kafka_lag": 3, "np_kafka_log_end": 3, "np_kafka_committed": 3, "np_kafka_stored": 0}
	expect("behind", all, `np_kafka_lag_records{partition="1"} 3`, `np_kafka_catch_up_state{state="behind"} 1`,
		`np_kafka_catch_up_state{state="caught_up"} 0`, `np_dependency_up{dependency="kafka"} 1`,
		`np_dependency_up{dependency="clickhouse"} 1`, `np_dependency_up{dependency="postgresql"} 0`)

	kafka.committed = same(10)
	expect("caught up", map[string]int{"np_kafka_lag": 3, "np_kafka_stored": 1}, `np_kafka_lag_records{partition="1"} 0`)

	kafka.committed = map[int32]int64{0: 10, 1: 10, 2: catchup.None}
	expect("one partition unknown", map[string]int{"np_kafka_lag": 2, "np_kafka_log_end": 3, "np_kafka_committed": 2},
		`np_kafka_catch_up_state{state="unknown"} 1`)

	kafka.ends, kafka.starts, kafka.committed = nil, nil, nil
	expect("Kafka is down", map[string]int{"np_kafka_lag": 0, "np_kafka_log_end": 0, "np_kafka_committed": 0, "np_kafka_stored": 1},
		`np_kafka_catch_up_state{state="unknown"} 1`, `np_dependency_up{dependency="kafka"} 0`)
}

// P6: everything hangs, and the scrape still ends within Prometheus's 4 seconds.
func TestAScrapeEndsWhenEverythingHangs(t *testing.T) {
	hang := func(ctx context.Context) error { <-ctx.Done(); return ctx.Err() }
	p := NewPipeline(&fake{hang: true}, map[string]func(context.Context) error{"clickhouse": hang, "postgresql": hang})
	started := time.Now()
	lines := scrape(t, NewRequests(), p)
	if passed := time.Since(started); passed > 3500*time.Millisecond {
		t.Error(passed)
	}
	if got := having(lines, "np_dependency_up"); len(got) != 3 || strings.Contains(fmt.Sprint(got), "} 1") {
		t.Error(got)
	}
}

// AC6: the label values come from fixed lists, and the important series exist from the start.
func TestRequests(t *testing.T) {
	r := NewRequests()
	p := NewPipeline(&fake{}, nil)
	before := scrape(t, r, p)
	if got := having(before, "np_api_requests_total"); len(got) != 36 || strings.Contains(fmt.Sprint(got), "} 1") {
		t.Error("4 routes with 9 codes, all 0:", got)
	}
	r.Request("GET /v1/devices", 503, 600*time.Millisecond)
	r.Request("none", 401, time.Millisecond)
	r.StoreError("postgresql", "unavailable")
	after := scrape(t, r, p)
	for _, line := range []string{
		`np_api_requests_total{code="503",route="GET /v1/devices"} 1`,
		`np_api_requests_total{code="401",route="none"} 1`,
		`np_api_request_seconds_bucket{route="GET /v1/devices",le="0.5"} 0`,
		`np_api_request_seconds_bucket{route="GET /v1/devices",le="1"} 1`,
		`np_api_store_errors_total{kind="unavailable",store="postgresql"} 1`,
	} {
		if !slices.Contains(after, line) {
			t.Errorf("no line %q", line)
		}
	}
	for _, line := range after {
		if regexp.MustCompile(`event|dataset=|run=|node=`).MatchString(line) {
			t.Error("a label with an identifier:", line)
		}
	}
}

func TestOnlyGetMetrics(t *testing.T) {
	h := Handler(NewRequests(), NewPipeline(&fake{}, nil))
	for target, want := range map[string]int{"GET /": 404, "GET /metrics/x": 404, "GET /v1/devices": 404, "POST /metrics": 405} {
		method, path, _ := strings.Cut(target, " ")
		answer := httptest.NewRecorder()
		h.ServeHTTP(answer, httptest.NewRequest(method, path, nil))
		if answer.Code != want {
			t.Errorf("%s: %d", target, answer.Code)
		}
	}
}
