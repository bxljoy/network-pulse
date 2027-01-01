package clickhouse

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

const row = `{"window_start_us":"%d","observation_count":"1","sample_count":"1","bytes":"5","sent":"5",` +
	`"lost":"0","latency":"7","p95":"7","p99":"7","dataset_observations":"2","outside_range":"0",` +
	`"newest_observed_us":"20","newest_broker_ms":"1"}`

var twoWindows = Range{DatasetID: "d", StartUS: 0, EndUS: 20, WindowUS: 10}

func serve(t *testing.T, handler http.HandlerFunc) *Client {
	server := httptest.NewServer(handler)
	t.Cleanup(server.Close)
	return New(server.URL, "np_api", "secret")
}

func open(t *testing.T, c *Client) *Session {
	session, err := c.Open("test")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(session.Close)
	return session
}

// AC19: status 200 is not enough.
func TestOnlyACompleteAnswerCounts(t *testing.T) {
	first, second := fmt.Sprintf(row, 0), fmt.Sprintf(row, 10)
	good := `{"data":[` + first + "," + second + `],"rows":2}`
	broken := func(w http.ResponseWriter, _ *http.Request) { // the connection breaks in the middle
		w.Header().Set("Content-Length", "100000")
		w.Write([]byte(good))
	}
	body := func(text string) http.HandlerFunc {
		return func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(text)) }
	}
	header := func(code string) http.HandlerFunc {
		return func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("X-ClickHouse-Exception-Code", code)
			w.Write([]byte(good))
		}
	}
	status := func(code int) http.HandlerFunc {
		return func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(code); w.Write([]byte(good)) }
	}
	for name, test := range map[string]struct {
		answer http.HandlerFunc
		kind   Kind
	}{
		"good":                   {body(good), ""},
		"error code in a header": {header("999"), Unavailable},
		"rows limit":             {header("158"), TooLarge},
		"memory limit":           {header("241"), TooLarge},
		"too many queries":       {header("202"), Busy},
		"time limit":             {header("159"), Unavailable},
		"conflict":               {header("395"), Conflicted},
		"unreadable code":        {header("x"), Unavailable},
		"error in the body":      {body(`{"data":[` + first + "," + second + `],"rows":2,"exception":"Code: 241"}`), Unavailable},
		"text after the object":  {body(good + "\nCode: 241. Exception"), Unavailable},
		"second object":          {body(good + good), Unavailable},
		"cut off":                {body(good[:len(good)-1]), Unavailable},
		"connection breaks":      {broken, Unavailable},
		"empty body":             {body(""), Unavailable},
		"wrong row count":        {body(strings.Replace(good, `"rows":2`, `"rows":3`, 1)), Unavailable},
		"no row count":           {body(strings.Replace(good, `,"rows":2`, ``, 1)), Unavailable},
		"missing window":         {body(`{"data":[` + first + `],"rows":1}`), Unavailable},
		"repeated window":        {body(`{"data":[` + first + "," + first + `],"rows":2}`), Unavailable},
		"missing column":         {body(strings.Replace(good, `"lost":"0",`, ``, 1)), Unavailable},
		"missing percentile":     {body(strings.Replace(good, `"p95":"7",`, ``, 1)), Unavailable},
		"not a number":           {body(strings.Replace(good, `"bytes":"5"`, `"bytes":"5e3"`, 1)), Unavailable},
		"too large":              {body(good + strings.Repeat(" ", maxAnswer)), Unavailable},
		"status 500":             {status(500), Unavailable},
		"status 206":             {status(206), Unavailable},
		"redirect": {func(w http.ResponseWriter, r *http.Request) {
			http.Redirect(w, r, "/elsewhere", http.StatusTemporaryRedirect)
		}, Unavailable},
	} {
		t.Run(name, func(t *testing.T) {
			result, err := open(t, serve(t, test.answer)).Metrics(t.Context(), twoWindows)
			if test.kind == "" {
				if err != nil || len(result.Windows) != 2 {
					t.Fatal(result, err)
				}
				return
			}
			var known *Error
			if !errors.As(err, &known) || known.Kind != test.kind {
				t.Fatalf("got %v, want kind %s", err, test.kind)
			}
			if result.Windows != nil {
				t.Fatal("numbers next to an error")
			}
			if strings.Contains(err.Error(), "SELECT") || strings.Contains(err.Error(), "secret") || strings.Contains(err.Error(), "http") {
				t.Fatal("the error says too much: ", err)
			}
		})
	}
}

// Values travel as typed parameters and credentials as headers.
func TestTheRequest(t *testing.T) {
	c := serve(t, func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-ClickHouse-User") != "np_api" || r.Header.Get("X-ClickHouse-Key") != "secret" ||
			strings.Contains(r.URL.String(), "secret") {
			t.Error("credentials belong into the headers")
		}
		q := r.URL.Query()
		if q.Get("param_dataset") != "x' OR 1=1" || q.Get("wait_end_of_query") != "1" || q.Get("query_id") != "test-1" {
			t.Error("wrong parameters", q)
		}
		w.Write([]byte(`{"data":[{"rejected":"3"}],"rows":1}`))
	})
	if got, err := open(t, c).Rejected(t.Context(), "x' OR 1=1"); got != "3" || err != nil {
		t.Fatal(got, err)
	}
}

// C1: two places in the whole program. Nobody waits for one.
func TestTwoPlaces(t *testing.T) {
	c := New("http://127.0.0.1:1", "", "")
	first, second := open(t, c), open(t, c)
	var known *Error
	if _, err := c.Open("third"); !errors.As(err, &known) || known.Kind != Busy {
		t.Fatal(err)
	}
	first.Close()
	first.Close() // must not give back the place of the second
	third, err := c.Open("third")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := c.Open("fourth"); err == nil {
		t.Fatal("three places")
	}
	second.Close()
	third.Close()
	if _, err := first.Rejected(t.Context(), "d"); err == nil {
		t.Fatal("a closed session must not ask")
	}
}

func TestCancelEndsTheCall(t *testing.T) {
	gone := make(chan struct{})
	c := serve(t, func(_ http.ResponseWriter, r *http.Request) {
		io.Copy(io.Discard, r.Body) // Go notices a lost client only after the body is read
		<-r.Context().Done()
		close(gone)
	})
	ctx, cancel := context.WithTimeout(t.Context(), 50*time.Millisecond)
	defer cancel()
	_, err := open(t, c).Rejected(ctx, "d")
	if err == nil || !strings.Contains(err.Error(), "too slow") {
		t.Fatal(err)
	}
	select {
	case <-gone: // the server saw that the connection was closed
	case <-time.After(5 * time.Second):
		t.Fatal("the connection stayed open")
	}
}
