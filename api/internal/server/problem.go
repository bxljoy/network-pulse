package server

import (
	"encoding/json/v2"
	"net/http"
)

// problem is an error answer after RFC 9457. Clients decide by Code; the texts may change.
type problem struct {
	Type      string `json:"type"`
	Title     string `json:"title"`
	Status    int    `json:"status"`
	Code      string `json:"code"`
	Detail    string `json:"detail,omitempty"`
	RequestID string `json:"request_id"`

	// Only for errors about a dataset.
	DataStatus        *dataStatus `json:"data_status,omitzero"`
	ConflictingEvents string      `json:"conflicting_events,omitempty"`
	EventIDs          []string    `json:"event_ids,omitempty"`
}

func newProblem(r *http.Request, status int, code, detail string) problem {
	return problem{Type: "about:blank", Title: http.StatusText(status), Status: status, Code: code,
		Detail: detail, RequestID: requestID(r)}
}

func (p problem) write(w http.ResponseWriter) {
	write(w, p.Status, "application/problem+json", p)
}

func fail(w http.ResponseWriter, r *http.Request, status int, code, detail string) {
	newProblem(r, status, code, detail).write(w)
}

func write(w http.ResponseWriter, status int, contentType string, value any) {
	body, err := json.Marshal(value)
	if err != nil {
		panic(err) // our own types can always be written
	}
	w.Header().Set("Content-Type", contentType)
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	w.Write(body)
}
