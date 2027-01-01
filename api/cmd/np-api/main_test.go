package main

import (
	"net"
	"net/http"
	"strings"
	"testing"
	"time"
)

var complete = map[string]string{"NP_API_TOKEN": "t", "CLICKHOUSE_API_PASSWORD": "c", "POSTGRES_API_PASSWORD": "p"}

// AC20: only a loopback address, and only with all secrets.
func TestParse(t *testing.T) {
	env := func(name string) string { return complete[name] }
	for listen, want := range map[string]bool{
		"127.0.0.1:8080": true, "127.0.0.2:0": true, "[::1]:8080": true,
		"0.0.0.0:8080": false, ":8080": false, "[::]:8080": false, "192.168.1.2:8080": false,
		"localhost:8080": false, "127.0.0.1": false, "127.0.0.1:99999": false, "": false,
	} {
		if _, err := parse([]string{"--listen", listen}, env); (err == nil) != want {
			t.Errorf("%q: %v", listen, err)
		}
	}
	for name := range complete {
		_, err := parse(nil, func(asked string) string {
			if asked == name {
				return ""
			}
			return complete[asked]
		})
		if err == nil || !strings.Contains(err.Error(), name) {
			t.Errorf("without %s: %v", name, err)
		}
	}
	if _, err := parse([]string{"--token", "x"}, env); err == nil {
		t.Error("a secret must not be a flag")
	}
}

// C3: a client that never finishes its headers is cut off after about 5 seconds.
func TestUnfinishedHeaders(t *testing.T) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	server := newServer(http.NotFoundHandler())
	go server.Serve(listener)
	t.Cleanup(func() { server.Close() })
	connection, err := net.Dial("tcp", listener.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer connection.Close()
	started := time.Now()
	connection.Write([]byte("GET /healthz HTTP/1.1\r\nHost: x\r\n"))
	connection.SetReadDeadline(started.Add(9 * time.Second))
	buffer := make([]byte, 100)
	for err == nil {
		_, err = connection.Read(buffer)
	}
	if took := time.Since(started); took < 4*time.Second || took > 7*time.Second {
		t.Fatalf("closed after %v: %v", took, err)
	}
}
