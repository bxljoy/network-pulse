// Package clickhouse runs the API's four SELECT statements, and nothing else.
//
// It is not a general client: no function accepts SQL text, and it does not insert, retry,
// follow redirects or stream.
package clickhouse

import (
	"bytes"
	"context"
	"embed"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"time"
)

//go:embed *.sql
var statements embed.FS

const (
	maxAnswer    = 4 << 20
	queryTimeout = 6 * time.Second // the server stops after 5; this is the second guard
	pingTimeout  = 2 * time.Second
	maxQueries   = 2
)

// Kind is the reason for a failure, as far as a caller needs to tell them apart.
type Kind string

const (
	Busy        Kind = "busy"        // all places are taken
	TooLarge    Kind = "too_large"   // a limit on rows or memory was reached
	Conflicted  Kind = "conflicted"  // the dataset has an event with two contents
	Unavailable Kind = "unavailable" // no answer, or one that cannot be trusted
)

// Error never contains SQL, a URL or the server's own text. Detail is one of our words.
type Error struct {
	Kind   Kind
	Query  string // name of the statement
	Code   int    // ClickHouse's error number, or 0
	Detail string
}

func (e *Error) Error() string {
	return fmt.Sprintf("ClickHouse query %s: %s (code %d, %s)", e.Query, e.Kind, e.Code, e.Detail)
}

// Client talks to one server as one user.
type Client struct {
	http     *http.Client
	url      string
	user     string
	password string
	places   chan struct{} // one token for each query that may run now
}

// New does not connect yet.
func New(baseURL, user, password string) *Client {
	return &Client{
		http: &http.Client{
			Transport: &http.Transport{ // without the proxy settings of the environment
				DisableCompression: true, MaxIdleConnsPerHost: maxQueries, IdleConnTimeout: 30 * time.Second},
			CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
		},
		url: baseURL, user: user, password: password, places: make(chan struct{}, maxQueries),
	}
}

// Session belongs to one request and holds one of the two places until Close. Its methods
// must be called one after the other, so a request never has two active queries.
type Session struct {
	client *Client
	id     string
	count  int
	open   bool
}

// Open takes a place or fails at once; it never waits.
func (c *Client) Open(requestID string) (*Session, error) {
	select {
	case c.places <- struct{}{}:
		return &Session{client: c, id: requestID, open: true}, nil
	default:
		return nil, &Error{Kind: Busy, Query: "none", Detail: "no free place"}
	}
}

// Close gives the place back. A second call does nothing.
func (s *Session) Close() {
	if s.open {
		s.open = false
		<-s.client.places
	}
}

// Ping asks whether the server is up. It is not a query and takes no place.
func (c *Client) Ping(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, pingTimeout)
	defer cancel()
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, c.url+"/ping", nil)
	if err != nil {
		return &Error{Kind: Unavailable, Query: "ping", Detail: "bad address"}
	}
	response, err := c.http.Do(request)
	if err != nil {
		return &Error{Kind: Unavailable, Query: "ping", Detail: "no connection"}
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return &Error{Kind: Unavailable, Query: "ping", Detail: "wrong status"}
	}
	return nil
}

// answer is ClickHouse's JSON format. The object is closed at the very end, so an answer
// that was cut off is not valid JSON.
type answer[T any] struct {
	Data      []T     `json:"data"`
	Rows      *int    `json:"rows"`
	Exception *string `json:"exception"`
}

// query runs one named statement. Status 200 alone does not prove success: ClickHouse may
// notice an error after it has sent the status. So every sign is checked, and when in doubt
// there is no result.
func query[T any](ctx context.Context, s *Session, name string, params map[string]string) ([]T, error) {
	fail := func(kind Kind, code int, detail string) ([]T, error) {
		return nil, &Error{Kind: kind, Query: name, Code: code, Detail: detail}
	}
	if !s.open {
		return fail(Unavailable, 0, "the session is closed")
	}
	sql, err := statements.ReadFile(name + ".sql")
	if err != nil {
		return fail(Unavailable, 0, "unknown statement")
	}
	ctx, cancel := context.WithTimeout(ctx, queryTimeout)
	defer cancel()

	s.count++
	options := url.Values{"database": {"networkpulse"}, "default_format": {"JSON"}, "wait_end_of_query": {"1"},
		"query_id": {s.id + "-" + strconv.Itoa(s.count)}}
	for key, value := range params { // typed places in the SQL; values never become SQL text
		options.Set("param_"+key, value)
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, s.client.url+"/?"+options.Encode(), bytes.NewReader(sql))
	if err != nil {
		return fail(Unavailable, 0, "bad address")
	}
	request.Header.Set("X-ClickHouse-User", s.client.user)
	request.Header.Set("X-ClickHouse-Key", s.client.password)

	// When ctx ends, Go closes the connection, and the server then stops the query.
	response, err := s.client.http.Do(request)
	if err != nil {
		return fail(Unavailable, 0, reason(ctx, "no connection"))
	}
	defer response.Body.Close()
	if text := response.Header.Get("X-ClickHouse-Exception-Code"); text != "" {
		code, _ := strconv.Atoi(text)
		return fail(kindOf(code), code, "server error")
	}
	if response.StatusCode != http.StatusOK {
		return fail(Unavailable, 0, "wrong status")
	}
	body, err := io.ReadAll(io.LimitReader(response.Body, maxAnswer+1))
	if err != nil {
		return fail(Unavailable, 0, reason(ctx, "the answer was cut off"))
	}
	if len(body) > maxAnswer {
		return fail(Unavailable, 0, "the answer is too large")
	}
	var result answer[T]
	if err := json.Unmarshal(body, &result); err != nil { // also refuses text after the object
		return fail(Unavailable, 0, "the answer is not valid")
	}
	if result.Exception != nil {
		return fail(Unavailable, 0, "an error inside the answer")
	}
	if result.Rows == nil || *result.Rows != len(result.Data) {
		return fail(Unavailable, 0, "the row count does not fit")
	}
	return result.Data, nil
}

func reason(ctx context.Context, otherwise string) string {
	switch {
	case errors.Is(ctx.Err(), context.DeadlineExceeded):
		return "too slow"
	case errors.Is(ctx.Err(), context.Canceled):
		return "cancelled"
	default:
		return otherwise
	}
}

func kindOf(code int) Kind {
	switch code {
	case 158, 241: // TOO_MANY_ROWS, MEMORY_LIMIT_EXCEEDED
		return TooLarge
	case 202: // TOO_MANY_SIMULTANEOUS_QUERIES
		return Busy
	case 395: // FUNCTION_THROW_IF_VALUE_IS_NON_ZERO: our own conflict check
		return Conflicted
	default:
		return Unavailable
	}
}
