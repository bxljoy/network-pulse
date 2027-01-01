// Command np-registry changes the PostgreSQL device registry. It is the only program that does.
//
//	np-registry migrate
//	np-registry import --file devices.json
//
// The password of the owner role comes from POSTGRES_OWNER_PASSWORD.
// Exit codes: 0 done, 1 refused or failed, 2 wrong usage.
package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/jackc/pgx/v5"

	"networkpulse/api/internal/registry"
)

func main() {
	if len(os.Args) < 2 || (os.Args[1] != "migrate" && os.Args[1] != "import") {
		fmt.Fprintln(os.Stderr, "usage: np-registry migrate | np-registry import --file devices.json")
		os.Exit(2)
	}
	flags := flag.NewFlagSet(os.Args[1], flag.ExitOnError)
	address := flags.String("postgres", "127.0.0.1:5432", "host and port of PostgreSQL")
	database := flags.String("database", "networkpulse", "database name")
	file := flags.String("file", "", "device file, for import only")
	flags.Parse(os.Args[2:])
	if flags.NArg() > 0 || (os.Args[1] == "import") != (*file != "") {
		fmt.Fprintln(os.Stderr, "usage: import needs --file, migrate does not take it")
		os.Exit(2)
	}
	password := os.Getenv("POSTGRES_OWNER_PASSWORD")
	if password == "" {
		fmt.Fprintln(os.Stderr, "POSTGRES_OWNER_PASSWORD is missing or empty")
		os.Exit(2)
	}

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()

	url := registry.URL(*address, *database, "np_owner", password)
	if err := run(ctx, os.Args[1], url, *file); err != nil {
		fmt.Fprintln(os.Stderr, "np-registry:", registry.Describe(err))
		os.Exit(1)
	}
}

func run(ctx context.Context, command, url, file string) error {
	var devices []registry.Device
	if command == "import" { // check the file before connecting
		var err error
		if devices, err = registry.ReadFile(file); err != nil {
			return err
		}
	}
	conn, err := pgx.Connect(ctx, url)
	if err != nil {
		return err
	}
	defer conn.Close(context.WithoutCancel(ctx))

	if command == "migrate" {
		names, err := registry.Migrate(ctx, conn, registry.Migrations())
		for _, name := range names {
			fmt.Println("applied", name)
		}
		if err == nil && len(names) == 0 {
			fmt.Println("nothing to apply")
		}
		return err
	}
	changed, err := registry.Import(ctx, conn, devices)
	if err == nil {
		fmt.Printf("%d devices in the file, %d new or changed\n", len(devices), changed)
	}
	return err
}
