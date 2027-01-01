// np-bench compares how four storage configurations handle the same telemetry (milestone M4).
//
// It starts one benchmark container at a time, loads the same rows, compares every answer
// with np-eval, and only then measures. The specification is docs/plans/M4_PROPOSAL.md.
package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"strconv"
	"strings"
	"syscall"
	"time"
)

// root is the repository. np-bench is started there by make.
var root = func() string {
	dir, err := os.Getwd()
	if err != nil {
		panic(err)
	}
	return dir
}()

const usage = `np-bench <command>, from the root of the repository

  dataset [again]      make all tiers with np-gen and np-eval; "again" proves that they repeat
  check                fixtures, small tier and deliberate errors in all configurations
  rehearse             the whole procedure on the small tier; keeps nothing
  tune <tier> [engine] try the two alternatives of each engine and freeze the choice
  measure <tier> <n>   one round (n = 1 to 3)
  project              may the 1,000,000 tier start, judging by the 100,000 tier?
  crash                SIGKILL after the last confirmation, both durability classes
  chunks               E1, chunk sizes
  probe                side check: PostgreSQL's Q3 and Q4 with a better estimate
  lifecycle            E2 to E5, late data, rollups and retention
  report               write the tables from the raw results
  down                 stop the benchmark container; its volume stays`

func main() {
	// The collector would run in the middle of a measurement. It now runs only when asked,
	// between the blocks, or when the program reaches 1.2 GiB (its limit is 1.5).
	debug.SetGCPercent(-1)
	debug.SetMemoryLimit(1200 << 20)
	args := append(os.Args[1:], "", "")
	commands := map[string]func() error{
		"dataset":   func() error { return makeDatasets(args[1] == "again") },
		"check":     check,
		"tune":      func() error { return tune(args[1], args[2]) },
		"measure":   func() error { n, _ := strconv.Atoi(args[2]); return measure(args[1], n) },
		"rehearse":  rehearse,
		"project":   projection,
		"crash":     crash,
		"chunks":    chunks,
		"lifecycle": lifecycle,
		"probe":     probe,
		"report":    report,
		"down":      func() error { _, err := compose("stop"); return err },
	}
	password() // Compose needs benchmarks/.env for every command
	command, ok := commands[args[0]]
	if _, err := os.Stat(filepath.Join(root, "benchmarks", "compose.yaml")); !ok || err != nil {
		fmt.Fprintln(os.Stderr, usage)
		os.Exit(2)
	}
	err := command()
	if args[0] != "report" {
		// Never leave a database running that nobody asked for.
		if _, stop := compose("stop"); stop != nil {
			err = errors.Join(err, stop)
		}
	}
	var used syscall.Rusage
	syscall.Getrusage(syscall.RUSAGE_SELF, &used)
	if err == nil && used.Maxrss > 1536<<20 {
		err = fmt.Errorf("np-bench used %d MiB, its limit is 1536", used.Maxrss>>20)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "np-bench:", err)
		os.Exit(1)
	}
	say("np-bench used at most %d MiB", used.Maxrss>>20)
}

func say(format string, args ...any) {
	fmt.Printf(time.Now().Format("15:04:05 ")+format+"\n", args...)
}

// Log appends results to a file of JSON lines. Every line says where it comes from.
type Log struct {
	path   string
	common map[string]any
	lines  []map[string]any
}

func newLog(name string, common map[string]any) (*Log, error) {
	commit, err := run("git", "-C", root, "rev-parse", "--short=12", "HEAD")
	if err != nil {
		return nil, err
	}
	changed, err := run("git", "-C", root, "status", "--porcelain", "--", "benchmarks/*.go", "benchmarks/sql", "benchmarks/settings",
		"benchmarks/compose.yaml", "benchmarks/tuning.json")
	if err != nil {
		return nil, err
	}
	if changed != "" {
		commit += "+changes"
	}
	common["commit"], common["go"] = commit, runtime.Version()
	return &Log{path: filepath.Join(root, "benchmarks", "results", name+".jsonl"), common: common}, nil
}

func (l *Log) Add(kind string, fields map[string]any) {
	line := map[string]any{"kind": kind, "at": time.Now().UTC().Format(time.RFC3339)}
	for _, from := range []map[string]any{l.common, fields} {
		for name, value := range from {
			line[name] = value
		}
	}
	l.lines = append(l.lines, line)
}

// Save replaces the file. Nothing is written for a run that failed: a wrong answer discards
// the numbers that came before it.
func (l *Log) Save() error {
	var b strings.Builder
	for _, line := range l.lines {
		text, err := json.Marshal(line)
		if err != nil {
			return err
		}
		b.Write(append(text, '\n'))
	}
	return os.WriteFile(l.path, []byte(b.String()), 0o644)
}

func makeDatasets(again bool) error {
	all := map[string][]partRecord{}
	for _, name := range []string{"10k", "100k", "1m"} {
		say("dataset %s", name)
		records, err := makeDataset(tiers[name], again)
		if err != nil {
			return err
		}
		all[name] = records
	}
	text, err := json.MarshalIndent(all, "", " ")
	if err != nil {
		return err
	}
	path := filepath.Join(root, "benchmarks", "dataset.json")
	if old, err := os.ReadFile(path); err == nil && string(old) != string(text)+"\n" {
		return fmt.Errorf("the files differ from %s", path)
	}
	say("30 files, all accepted by np-eval, hashes as recorded")
	return os.WriteFile(path, append(text, '\n'), 0o644)
}

// check is phase 1: everything that must be right before anything is timed.
func check() error {
	d, err := loadDataset(tiers["10k"])
	if err != nil {
		return err
	}
	log, err := newLog("check", map[string]any{"tier": "10k"})
	if err != nil {
		return err
	}
	for _, engine := range []string{"postgres", "timescaledb", "clickhouse"} {
		if err := checkEngine(engine, d, log); err != nil {
			return fmt.Errorf("%s: %w", engine, err)
		}
	}
	return log.Save()
}

func checkEngine(engine string, d *Dataset, log *Log) error {
	server, err := startServer(engine)
	if err != nil {
		return err
	}
	s, err := open(engine, "bench_check")
	if err != nil {
		return err
	}
	defer s.Close()
	if err := recordEnvironment(server, s, log); err != nil {
		return err
	}
	stores := []bool{false}
	if engine == "timescaledb" {
		stores = []bool{false, true}
	}
	for _, columnstore := range stores {
		for _, track := range []string{"a", "b"} {
			complete, refused, err := checkFixtures(s, track, columnstore)
			if err != nil {
				return err
			}
			if complete != 60 || (track == "b" && refused != 11) {
				return fmt.Errorf("%d complete and %d refused fixtures instead of 60 and 11", complete, refused)
			}
			log.Add("fixtures", map[string]any{"config": configName(engine, columnstore), "track": track, "equal": complete, "refused": refused})
			say("%s, track %s: %d fixtures equal M1, %d refused", configName(engine, columnstore), track, complete, refused)
		}
	}
	for _, track := range []string{"a", "b"} {
		if err := s.Create(Schema{Track: track, Class: "F"}); err != nil {
			return err
		}
		if _, err := s.Load(encodeAll(s, d.Rows, 1000)); err != nil {
			return err
		}
		for _, columnstore := range stores {
			if columnstore {
				if _, err := s.(*pg).Convert(); err != nil {
					return err
				}
			}
			if err := checkAll(s, d, track); err != nil {
				return err
			}
			log.Add("checked", map[string]any{"config": configName(engine, columnstore), "track": track, "rows": len(d.Rows)})
			say("%s, track %s: %d rows and all answers are right", configName(engine, columnstore), track, len(d.Rows))
		}
	}
	faults, err := checkFaults(s, d)
	if err != nil {
		return err
	}
	log.Add("faults", map[string]any{"engine": engine, "noticed": faults})
	say("%s: %d deliberate errors noticed", engine, len(faults))
	return server.Stop()
}

func checkAll(s Store, d *Dataset, track string) error {
	if _, err := checkStored(s, d.Rows, false); err != nil {
		return err
	}
	queries := allQueries
	if track == "b" {
		queries = append(append([]string{}, allQueries...), "q5")
	}
	return checkAnswers(s, d, queries)
}

func configName(engine string, columnstore bool) string {
	switch {
	case engine != "timescaledb":
		return engine
	case columnstore:
		return "timescale-col"
	}
	return "timescale-row"
}

func encodeAll(s Store, rows []Row, size int) [][]byte {
	var out [][]byte
	for _, batch := range batches(rows, size) {
		out = append(out, s.Encode(batch))
	}
	return out
}

// recordEnvironment also proves the isolation that the comparison needs (AC8).
func recordEnvironment(server *Server, s Store, log *Log) error {
	environment, err := server.Environment()
	if err != nil {
		return err
	}
	settings, err := s.Settings()
	if err != nil {
		return err
	}
	libraries, extension := settings["shared_preload_libraries"], settings["extension timescaledb"]
	switch server.Engine {
	case "postgres":
		if libraries != "" || extension != "" {
			return fmt.Errorf("plain PostgreSQL has %q and extension %q", libraries, extension)
		}
	case "timescaledb":
		if libraries != "timescaledb" || extension != "2.32.3" || settings["timescaledb.telemetry_level"] != "off" ||
			settings["timescaledb.max_background_workers"] != "0" {
			return fmt.Errorf("unexpected TimescaleDB settings: %v", settings)
		}
	}
	log.Add("environment", map[string]any{"engine": server.Engine, "host": environment, "settings": settings})
	return nil
}
