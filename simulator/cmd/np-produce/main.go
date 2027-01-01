// Command np-produce sends an M1 input file to Kafka and writes a run report.
//
// Exit codes: 0 when every record is acknowledged and the report exists, 4 for any failure.
// A failed run may have sent some records, but it never has a report.
package main

import (
	"context"
	"fmt"
	"os"
	"os/signal"
	"syscall"

	"networkpulse/simulator/internal/produce"
)

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "np-produce:", err)
		os.Exit(4)
	}
}

func run(args []string) error {
	options, err := produce.ParseOptions(args)
	if err != nil {
		return err
	}
	// Found now, a name that is taken costs nothing. WriteReport checks it again.
	if _, err := os.Lstat(options.Report); err == nil {
		return fmt.Errorf("the report file already exists")
	}
	file, err := os.Open(options.Input)
	if err != nil {
		return fmt.Errorf("cannot open the input file")
	}
	defer file.Close()
	input, err := produce.ReadInput(file)
	if err != nil {
		return err
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	report, err := produce.Send(ctx, options, input)
	if err != nil {
		return err
	}
	return produce.WriteReport(options.Report, report)
}
