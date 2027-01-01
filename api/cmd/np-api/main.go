// Command np-api answers read-only questions about telemetry and devices over HTTP, on this
// machine only.
//
// Secrets come from the environment: NP_API_TOKEN, CLICKHOUSE_API_PASSWORD and
// POSTGRES_API_PASSWORD. Exit codes: 0 stopped by a signal, 1 failed, 2 wrong usage.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"log/slog"
	"net"
	"net/http"
	"net/netip"
	"os"
	"os/signal"
	"syscall"
	"time"

	"networkpulse/api/internal/catchup"
	"networkpulse/api/internal/clickhouse"
	"networkpulse/api/internal/registry"
	"networkpulse/api/internal/server"
)

const shutdownTimeout = 10 * time.Second

type options struct {
	listen, clickhouse, kafka, postgres         string
	token, clickhousePassword, postgresPassword string
}

func main() {
	o, err := parse(os.Args[1:], os.Getenv)
	if err != nil {
		fmt.Fprintln(os.Stderr, "np-api:", err)
		os.Exit(2)
	}
	logger := slog.New(slog.NewJSONHandler(os.Stderr, nil))
	if err := run(o, logger); err != nil {
		logger.Error("stopped", "reason", err.Error())
		os.Exit(1)
	}
}

func parse(args []string, env func(string) string) (options, error) {
	var o options
	flags := flag.NewFlagSet("np-api", flag.ContinueOnError)
	flags.SetOutput(io.Discard)
	flags.StringVar(&o.listen, "listen", "127.0.0.1:8080", "")
	flags.StringVar(&o.clickhouse, "clickhouse", "http://127.0.0.1:8123", "")
	flags.StringVar(&o.kafka, "kafka", "127.0.0.1:9092", "")
	flags.StringVar(&o.postgres, "postgres", "127.0.0.1:5432", "")
	if err := flags.Parse(args); err != nil || flags.NArg() > 0 {
		return o, errors.New("usage: np-api [--listen A] [--clickhouse URL] [--kafka A] [--postgres A]")
	}
	// Only a literal address counts. A name could point somewhere else tomorrow.
	address, err := netip.ParseAddrPort(o.listen)
	if err != nil || !address.Addr().IsLoopback() {
		return o, errors.New("--listen must be a loopback address with a port, like 127.0.0.1:8080")
	}
	for name, target := range map[string]*string{"NP_API_TOKEN": &o.token,
		"CLICKHOUSE_API_PASSWORD": &o.clickhousePassword, "POSTGRES_API_PASSWORD": &o.postgresPassword} {
		if *target = env(name); *target == "" {
			return o, errors.New(name + " is missing or empty")
		}
	}
	return o, nil
}

func run(o options, logger *slog.Logger) error {
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	devices, err := registry.NewPool(ctx, registry.URL(o.postgres, "networkpulse", "np_api", o.postgresPassword))
	if err != nil {
		return err
	}
	defer devices.Close()
	kafka, err := catchup.NewKafka(o.kafka)
	if err != nil {
		return err
	}
	defer kafka.Close()

	api := &server.API{Token: o.token, Registry: devices, Kafka: kafka, Log: logger,
		ClickHouse: clickhouse.New(o.clickhouse, "np_api", o.clickhousePassword)}
	httpServer := newServer(api.Handler())
	listener, err := net.Listen("tcp", o.listen)
	if err != nil {
		return errors.New("cannot listen on the given address")
	}
	logger.Info("listening", "address", listener.Addr().String())

	failed := make(chan error, 1)
	go func() { failed <- httpServer.Serve(listener) }()
	select {
	case <-failed:
		return errors.New("the HTTP server ended by itself")
	case <-ctx.Done():
	}
	stop() // a second signal ends the program at once

	logger.Info("stopping")
	deadline, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()
	if err := httpServer.Shutdown(deadline); err != nil {
		httpServer.Close()
		return errors.New("a request was still running after 10 seconds")
	}
	return nil
}

func newServer(handler http.Handler) *http.Server {
	return &http.Server{
		Handler:           handler,
		ReadHeaderTimeout: 5 * time.Second, // a client that never finishes its headers
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      15 * time.Second,
		IdleTimeout:       60 * time.Second,
		MaxHeaderBytes:    16 << 10,
		ErrorLog:          log.New(io.Discard, "", 0), // its texts can contain parts of requests
	}
}
