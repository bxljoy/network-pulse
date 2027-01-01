package server

import (
	"bufio"
	"bytes"
	"encoding/json/v2"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"

	"github.com/getkin/kin-openapi/openapi3"
	"github.com/getkin/kin-openapi/openapi3filter"
	"github.com/getkin/kin-openapi/routers"
	"github.com/getkin/kin-openapi/routers/legacy"
)

// contract checks answers, and remembers which parts of the contract have occurred.
type contract struct {
	doc    *openapi3.T
	router routers.Router
	seen   map[string]bool
}

func loadContract(t *testing.T) *contract {
	doc, err := openapi3.NewLoader().LoadFromFile("../../../contracts/openapi-v1.yaml")
	if err != nil {
		t.Fatal(err)
	}
	if err := doc.Validate(t.Context()); err != nil {
		t.Fatal(err)
	}
	router, err := legacy.NewRouter(doc)
	if err != nil {
		t.Fatal(err)
	}
	return &contract{doc, router, map[string]bool{}}
}

// check compares one answer with the contract. An answer with 200 also needs a legal request.
func (c *contract) check(method, target string, status int, header http.Header, body []byte) error {
	request := httptest.NewRequest(method, "http://127.0.0.1:8080"+target, nil)
	route, path, err := c.router.FindRoute(request)
	if err != nil || (strings.HasSuffix(target, "/") && route.Path != target) { // this router forgives a last slash
		// The contract describes unknown paths and methods only in words.
		if status != 401 && status != 404 && status != 405 {
			return fmt.Errorf("%s %s is not in the contract but gave %d", method, target, status)
		}
		if header.Get("Content-Type") != "application/problem+json" {
			return fmt.Errorf("not a problem body: %s", header.Get("Content-Type"))
		}
		var value any
		if err := json.Unmarshal(body, &value); err != nil {
			return err
		}
		return c.doc.Components.Schemas["Problem"].Value.VisitJSON(value)
	}
	input := &openapi3filter.RequestValidationInput{Request: request, PathParams: path, Route: route,
		Options: &openapi3filter.Options{IncludeResponseStatus: true, AuthenticationFunc: openapi3filter.NoopAuthenticationFunc}}
	if status == http.StatusOK {
		if err := openapi3filter.ValidateRequest(request.Context(), input); err != nil {
			return fmt.Errorf("200 for a request that the contract forbids: %w", err)
		}
	}
	c.seen[fmt.Sprintf("%s %d", route.Path, status)] = true
	return openapi3filter.ValidateResponse(request.Context(), &openapi3filter.ResponseValidationInput{
		RequestValidationInput: input, Status: status, Header: header,
		Body: io.NopCloser(bytes.NewReader(body)), Options: input.Options})
}

// AC15, second half: every path and status in the contract really occurs.
func (c *contract) missing() []string {
	var missing []string
	for path, item := range c.doc.Paths.Map() {
		for _, operation := range item.Operations() {
			for status := range operation.Responses.Map() {
				if key := path + " " + status; !c.seen[key] {
					missing = append(missing, key)
				}
			}
		}
	}
	return missing
}

// AC15, first half, for the real program: the tests in tests/m3 write down every answer.
func TestRecordedResponses(t *testing.T) {
	path := os.Getenv("M3_RESPONSES")
	if path == "" {
		t.Skip("M3_RESPONSES is not set")
	}
	file, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	c, count := loadContract(t), 0
	lines := bufio.NewScanner(file)
	lines.Buffer(nil, 16<<20)
	for lines.Scan() {
		var answer struct {
			Method, Target, Body, Type string
			Status                     int
		}
		if err := json.Unmarshal(lines.Bytes(), &answer, json.MatchCaseInsensitiveNames(true)); err != nil {
			t.Fatal(err)
		}
		if err := c.check(answer.Method, answer.Target, answer.Status, http.Header{"Content-Type": {answer.Type}}, []byte(answer.Body)); err != nil {
			t.Errorf("%s %.200s: %d: %v", answer.Method, answer.Target, answer.Status, err)
		}
		count++
	}
	if lines.Err() != nil || count == 0 {
		t.Fatal("nothing was recorded", lines.Err())
	}
	t.Logf("%d recorded answers, %d kinds", count, len(c.seen))
}

// A contract test is worth something only if it can fail.
func TestTheContractNoticesMistakes(t *testing.T) {
	c := loadContract(t)
	good := `{"clickhouse":"ok","postgresql":"ok","kafka":"ok"}`
	header := http.Header{"Content-Type": {"application/json"}}
	if err := c.check("GET", "/readyz", 200, header, []byte(good)); err != nil {
		t.Fatal(err)
	}
	for name, err := range map[string]error{
		"renamed field": c.check("GET", "/readyz", 200, header, []byte(strings.Replace(good, "kafka", "broker", 1))),
		"extra field":   c.check("GET", "/readyz", 200, header, []byte(strings.Replace(good, "{", `{"x":1,`, 1))),
		"unknown value": c.check("GET", "/readyz", 200, header, []byte(strings.Replace(good, "ok", "fine", 1))),
		"status":        c.check("GET", "/readyz", 418, header, []byte(good)),
		"request":       c.check("GET", "/v1/devices?limit=201", 200, header, []byte(`{"devices":[],"next_after":null}`)),
	} {
		if err == nil {
			t.Error("not noticed:", name)
		}
	}
}
