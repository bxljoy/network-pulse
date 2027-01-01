package main

import "testing"

// M5, AC8: off by default, and only ever on this machine.
func TestMetricsListen(t *testing.T) {
	env := func(name string) string { return complete[name] }
	if o, err := parse(nil, env); err != nil || o.metrics != "off" {
		t.Error(o.metrics, err)
	}
	for listen, want := range map[string]bool{"off": true, "127.0.0.1:9465": true, "[::1]:9465": true,
		"0.0.0.0:9465": false, ":9465": false, "localhost:9465": false, "192.168.1.2:9465": false, "": false} {
		if _, err := parse([]string{"--metrics-listen", listen}, env); (err == nil) != want {
			t.Errorf("%q: %v", listen, err)
		}
	}
}
