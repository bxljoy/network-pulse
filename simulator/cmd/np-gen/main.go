// Command np-gen writes a deterministic telemetry input file and its manifest.
//
// Exit codes: 0 when both files are published, 4 for any failure.
package main

import (
	"fmt"
	"io"
	"os"
	"time"

	"networkpulse/simulator/internal/cli"
	"networkpulse/simulator/internal/gen"
	"networkpulse/simulator/internal/publish"
)

const exitFailure = 4

func main() {
	os.Exit(run(os.Args[1:], time.Now, os.Stderr))
}

// run holds everything except os.Exit, so deferred cleanup always happens and
// tests can supply a fixed clock.
func run(args []string, now func() time.Time, stderr io.Writer) int {
	if err := generate(args, now, stderr); err != nil {
		fmt.Fprintln(stderr, "np-gen:", err)
		return exitFailure
	}
	return 0
}

func generate(args []string, now func() time.Time, stderr io.Writer) error {
	opts, err := cli.Parse(args)
	if err != nil {
		return err
	}
	if opts.BaseNow {
		// The clock is read once. The manifest records the resolved value, so a
		// later run with --base-time reproduces the same bytes.
		opts.Config.BaseTime = gen.Micros(now().UnixMicro())
		fmt.Fprintln(stderr, "np-gen: base time resolved to", opts.Config.BaseTime)
	}
	out, err := gen.Build(opts.Config)
	if err != nil {
		return err
	}
	return publish.Publish(
		publish.File{Path: opts.OutInput, Data: out.Input},
		publish.File{Path: opts.OutManifest, Data: out.Manifest},
	)
}
