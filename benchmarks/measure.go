package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"sync"
	"time"
)

const runsPerRound = 30

// order changes with the round, so that a slow drift of the machine does not always hit the
// same engine (specification, section 8.3).
var order = map[int][]string{
	1: {"postgres", "timescaledb", "clickhouse"},
	2: {"timescaledb", "clickhouse", "postgres"},
	3: {"clickhouse", "postgres", "timescaledb"},
}

// Bench is one engine in one round, with one dataset.
type Bench struct {
	server  *Server
	store   Store
	data    *Dataset
	log     *Log
	variant string
}

func micros(d time.Duration) int64 { return d.Microseconds() }

func microsAll(all []time.Duration) []int64 {
	out := make([]int64, len(all))
	for i, d := range all {
		out[i] = micros(d)
	}
	return out
}

func median(samples []int64) float64 {
	s := slices.Clone(samples)
	slices.Sort(s)
	n := len(s)
	return float64(s[(n-1)/2]+s[n/2]) / 2
}

// load creates a database, loads the rows and settles it. Everything is logged as one line.
func (b *Bench) load(name string, schema Schema, size int) error {
	schema.Variant = b.variant
	if b.server.Engine != "clickhouse" {
		if err := pgClass(schema.Class); err != nil {
			return err
		}
	}
	var err error
	// A new database every time. If an earlier run has failed, its database is still there.
	for attempt := 0; attempt < 2; attempt++ {
		if b.store, err = open(b.server.Engine, "bench_"+name); err != nil {
			return err
		}
		if attempt == 0 {
			if err := b.store.Drop(); err != nil {
				return err
			}
		}
	}
	if err := b.store.Create(schema); err != nil {
		return err
	}
	if b.server.Engine != "clickhouse" {
		if err := b.store.Exec("CHECKPOINT"); err != nil {
			return err
		}
	}
	return b.send(name, schema, b.data.Rows, size)
}

// send loads rows into the open database and settles it.
func (b *Bench) send(name string, schema Schema, rows []Row, size int) error {
	encoded := encodeAll(b.store, rows, size)
	sent := 0
	for _, batch := range encoded {
		sent += len(batch)
	}
	runtime.GC()
	before, err := b.store.Facts()
	if err != nil {
		return err
	}
	var batchTimes []time.Duration
	loading, err := b.server.Block(func() error { batchTimes, err = b.store.Load(encoded); return err })
	if err != nil {
		return err
	}
	var acknowledged time.Duration
	for _, t := range batchTimes {
		acknowledged += t
	}
	between, err := b.store.Facts()
	if err != nil {
		return err
	}
	var settled time.Duration
	settling, err := b.server.Block(func() error { settled, err = b.store.Settle(); return err })
	if err != nil {
		return err
	}
	after, err := b.store.Facts()
	if err != nil {
		return err
	}
	b.log.Add("load", map[string]any{"name": name, "config": configName(b.server.Engine, false), "track": schema.Track,
		"class": schema.Class, "variant": schema.Variant, "records": len(rows), "batch": size, "sent_bytes": sent,
		"acknowledged_us": micros(acknowledged), "settle_us": micros(settled), "batch_us": microsAll(batchTimes),
		"load_usage": loading, "settle_usage": settling, "facts_before": before, "facts_loaded": between, "facts": after})
	return nil
}

// convert moves the hypertable to the columnstore, settles again and checks again.
func (b *Bench) convert() error {
	store := b.store.(*pg)
	var took, settled time.Duration
	var err error
	usage, err := b.server.Block(func() error { took, err = store.Convert(); return err })
	if err != nil {
		return err
	}
	if settled, err = store.Settle(); err != nil {
		return err
	}
	facts, err := store.Facts()
	if err != nil {
		return err
	}
	if facts["hash_bytes"], err = store.convertedHashes(); err != nil {
		return err
	}
	b.log.Add("convert", map[string]any{"config": "timescale-col", "track": store.schema.Track, "variant": b.variant,
		"convert_us": micros(took), "settle_us": micros(settled), "usage": usage, "facts": facts})
	return nil
}

// ask times one question and compares the answer after the clock has stopped.
func (b *Bench) ask(worker int, query string, i int) (time.Duration, error) {
	p := b.data.params(query, i)
	started := time.Now()
	got, err := b.store.Ask(worker, query, p)
	took := time.Since(started)
	if err == nil {
		err = sameAnswer(got, b.data.answer(query, i))
	}
	if err == nil && took > 60*time.Second {
		err = fmt.Errorf("it took %s, the limit is 60 s", took)
	}
	if err != nil {
		err = fmt.Errorf("%s: %w", query, err)
	}
	return took, err
}

// queries measures latency, and then the resources of each query on its own.
func (b *Bench) queries(config, track string, names []string) error {
	line := func(more map[string]any) map[string]any {
		more["config"], more["track"], more["variant"] = config, track, b.variant
		return more
	}
	pings := make([]int64, 200)
	for i := range pings {
		started := time.Now()
		if err := b.store.Ping(0); err != nil {
			return err
		}
		pings[i] = micros(time.Since(started))
	}
	b.log.Add("ping", line(map[string]any{"samples_us": pings}))
	for _, q := range names { // the unrecorded pass
		for i := 0; i < 10; i++ {
			if _, err := b.ask(0, q, i); err != nil {
				return err
			}
		}
	}
	runtime.GC()
	samples := map[string][]int64{}
	for i := 0; i < runsPerRound; i++ {
		for _, q := range names {
			took, err := b.ask(0, q, i)
			if err != nil {
				return err
			}
			samples[q] = append(samples[q], micros(took))
		}
	}
	for _, q := range names {
		// At least 1.5 seconds: long enough for several memory samples, and to make the cost of
		// reading the counters (about 15 ms of CPU) small.
		runs := 0
		usage, err := b.server.Block(func() error {
			for started := time.Now(); runs < 10 || time.Since(started) < 1500*time.Millisecond; runs++ {
				if _, err := b.ask(0, q, runs); err != nil {
					return err
				}
			}
			return nil
		})
		if err != nil {
			return err
		}
		b.log.Add("latency", line(map[string]any{"query": q, "samples_us": samples[q], "usage_runs": runs, "usage": usage}))
		say("  %-14s %s %s  %9.2f ms", config, track, q, median(samples[q])/1000)
	}
	return nil
}

func (b *Bench) plans(config, track string, names []string) error {
	for _, q := range names {
		plan, err := b.store.Plan(q, b.data.params(q, 0))
		if err != nil {
			return err
		}
		b.log.Add("plan", map[string]any{"config": config, "track": track, "query": q, "plan": plan})
	}
	return nil
}

// throughput keeps four clients busy for 15 seconds. Each waits for its answer before it asks
// again, so a slow server also gets fewer questions.
func (b *Bench) throughput(config string) error {
	const clients = 4
	for w := 0; w < clients; w++ {
		if err := b.store.Ping(w); err != nil { // opens the connections
			return err
		}
	}
	for _, q := range []string{"q1", "q2"} {
		for i := 0; i < 10; i++ {
			b.data.answer(q, i) // computed once, before the clients share it
		}
		runtime.GC()
		all := make([][]int64, clients)
		problems := make([]error, clients)
		usage, err := b.server.Block(func() error {
			var wait sync.WaitGroup
			end := time.Now().Add(15 * time.Second)
			for w := 0; w < clients; w++ {
				wait.Go(func() {
					for i := w; time.Now().Before(end) && problems[w] == nil; i++ {
						var took time.Duration
						took, problems[w] = b.ask(w, q, i)
						all[w] = append(all[w], micros(took))
					}
				})
			}
			wait.Wait()
			for _, err := range problems {
				if err != nil {
					return err
				}
			}
			return nil
		})
		if err != nil {
			return err
		}
		samples := slices.Concat(all...)
		// All samples are kept, as counts in steps of 10 microseconds.
		counts := map[int64]int{}
		for _, v := range samples {
			counts[v/10*10]++
		}
		b.log.Add("throughput", map[string]any{"config": config, "track": "a", "variant": b.variant, "query": q, "clients": clients,
			"answers": len(samples), "usage": usage, "counts_us": counts})
		say("  %-14s a %s  %9.0f answers per second", config, q, float64(len(samples))/usage.WallS)
	}
	return nil
}

// afterRestart times the first Q1, and after another restart the first Q3.
func (b *Bench) afterRestart(config string) error {
	for _, q := range []string{"q1", "q3"} {
		b.store.Close()
		if err := b.server.Restart(); err != nil {
			return err
		}
		if err := b.store.Ping(0); err != nil {
			return err
		}
		took, err := b.ask(0, q, 0)
		if err != nil {
			return err
		}
		b.log.Add("after_restart", map[string]any{"config": config, "track": "a", "variant": b.variant, "query": q, "us": micros(took)})
	}
	return nil
}

func (b *Bench) drop() error {
	volume, err := b.server.volumeBytes()
	if err != nil {
		return err
	}
	b.log.Add("volume", map[string]any{"engine": b.server.Engine, "bytes": volume})
	return b.store.Drop()
}

func readTuning() (map[string]map[string]string, error) {
	out := map[string]map[string]string{}
	text, err := os.ReadFile(filepath.Join(root, "benchmarks", "tuning.json"))
	if os.IsNotExist(err) {
		return out, nil
	}
	if err != nil {
		return nil, err
	}
	return out, json.Unmarshal(text, &out)
}

// measure is one round of one tier.
func measure(tier string, round int) error {
	if order[round] == nil || (tier != "100k" && tier != "1m") {
		return fmt.Errorf("%s", usage)
	}
	tuning, err := readTuning()
	if err != nil {
		return err
	}
	if tuning[tier] == nil {
		return fmt.Errorf("the choices for %s are not frozen yet", tier)
	}
	d, err := loadDataset(tiers[tier])
	if err != nil {
		return err
	}
	log, err := newLog(fmt.Sprintf("round-%s-%d", tier, round), map[string]any{"tier": tier, "round": round})
	if err != nil {
		return err
	}
	if strings.HasSuffix(log.common["commit"].(string), "+changes") {
		return fmt.Errorf("commit the harness and the choices first, so that the numbers belong to a commit")
	}
	for position, engine := range order[round] {
		log.common["position"] = position + 1
		say("%s, round %d: %s, schema %q", tier, round, engine, tuning[tier][engine])
		if err := measureEngine(engine, tuning[tier][engine], d, round, tier == "1m", log); err != nil {
			return fmt.Errorf("%s: %w", engine, err)
		}
	}
	return log.Save()
}

// rehearse runs the whole procedure of both tiers on the small dataset and keeps nothing. It
// finds errors of the harness in two minutes instead of in the middle of a long round.
func rehearse() error {
	d, err := loadDataset(tiers["10k"])
	if err != nil {
		return err
	}
	log, err := newLog("rehearsal", map[string]any{"tier": "10k"})
	if err != nil {
		return err
	}
	for _, engine := range order[1] {
		for _, large := range []bool{false, true} {
			if err := measureEngine(engine, "", d, 1, large, log); err != nil {
				return fmt.Errorf("%s: %w", engine, err)
			}
		}
	}
	return nil
}

func measureEngine(engine, variant string, d *Dataset, round int, large bool, log *Log) error {
	server, err := startServer(engine)
	if err != nil {
		return err
	}
	b := &Bench{server: server, data: d, log: log, variant: variant}

	// I1 and the four queries on track A.
	if err := b.load("main", Schema{Track: "a", Class: "F"}, 10_000); err != nil {
		return err
	}
	if err := recordEnvironment(server, b.store, log); err != nil {
		return err
	}
	stores := []bool{false}
	if engine == "timescaledb" {
		stores = append(stores, true)
	}
	for _, columnstore := range stores {
		if columnstore {
			if err := b.convert(); err != nil {
				return err
			}
		}
		config := configName(engine, columnstore)
		if err := checkAll(b.store, d, "a"); err != nil {
			return err
		}
		if err := b.queries(config, "a", allQueries); err != nil {
			return err
		}
		if round == 1 {
			if err := b.plans(config, "a", allQueries); err != nil {
				return err
			}
		}
		if large {
			if err := b.throughput(config); err != nil {
				return err
			}
			if err := b.afterRestart(config); err != nil {
				return err
			}
		}
	}
	if err := b.drop(); err != nil {
		return err
	}
	if !large {
		// I2, small batches, and I3, the other durability class.
		for _, in := range []struct {
			name, class string
			size        int
		}{{"small", "F", 1_000}, {"written", "W", 10_000}} {
			if err := b.load(in.name, Schema{Track: "a", Class: in.class}, in.size); err != nil {
				return err
			}
			if err := checkAll(b.store, d, "a"); err != nil {
				return err
			}
			if err := b.drop(); err != nil {
				return err
			}
		}
		if engine != "clickhouse" {
			if err := pgClass("F"); err != nil {
				return err
			}
		}
		if err := b.retry(round); err != nil {
			return err
		}
	}
	return server.Stop()
}

// retry is I4, Q5 and Q3b: load on track B, measure, send everything again in batches that
// do not line up with the first ones, and compare the answers three times.
func (b *Bench) retry(round int) error {
	schema := Schema{Track: "b", Class: "F"}
	clickhouse := b.server.Engine == "clickhouse"
	config := configName(b.server.Engine, false)
	names := []string{"q3", "q4", "q5"}
	if err := b.load("retry", schema, 10_000); err != nil {
		return err
	}
	if _, err := checkStored(b.store, b.data.Rows, false); err != nil {
		return err
	}
	if err := b.queries(config, "b", []string{"q3", "q5"}); err != nil {
		return err
	}
	if round == 1 {
		if err := b.plans(config, "b", []string{"q3", "q5"}); err != nil {
			return err
		}
	}
	count := func(moment string) error {
		stored, err := checkStored(b.store, b.data.Rows, clickhouse)
		if err != nil {
			return err
		}
		if err := checkAnswers(b.store, b.data, names); err != nil {
			return fmt.Errorf("%s: %w", moment, err)
		}
		b.log.Add("copies", map[string]any{"config": config, "track": "b", "moment": moment, "stored_rows": stored,
			"distinct_events": len(b.data.Rows)})
		say("  %-14s b %s: %d rows for %d events, same answers", config, moment, stored, len(b.data.Rows))
		return nil
	}
	if clickhouse {
		// Without merges, every copy is still there when the questions are asked.
		if err := b.store.Exec("SYSTEM STOP MERGES observations"); err != nil {
			return err
		}
	}
	schema.Variant = b.variant
	if err := b.send("replay", schema, b.data.Rows, 7_000); err != nil {
		return err
	}
	if clickhouse {
		if err := count("replayed, merges stopped"); err != nil {
			return err
		}
		if err := b.store.Exec("SYSTEM START MERGES observations"); err != nil {
			return err
		}
		if _, err := b.store.Settle(); err != nil {
			return err
		}
	}
	if err := count("replayed and settled"); err != nil {
		return err
	}
	// Two conflicting versions. They must be found, not hidden.
	rows, events := conflictRows(b.data)
	if _, err := b.store.Load([][]byte{b.store.Encode(rows)}); err != nil {
		return err
	}
	got, err := b.store.Ask(0, "q5", Params{})
	if err == nil {
		err = sameAnswer(got, events)
	}
	if err != nil {
		return fmt.Errorf("conflict check: %w", err)
	}
	b.log.Add("conflicts", map[string]any{"config": config, "track": "b", "sent": len(rows), "found": len(got)})
	return b.drop()
}

// --- Tuning (specification, section 4.4) ---

// tune decides for all engines. With an engine named, it repeats the decision for that one, in
// a file of its own, and only as long as no round of the tier is recorded.
func tune(tier, only string) error {
	tuning, err := readTuning()
	if err != nil {
		return err
	}
	_, started := os.Stat(filepath.Join(root, "benchmarks", "results", "round-"+tier+"-1.jsonl"))
	if tuning[tier] != nil && (only == "" || started == nil) {
		return fmt.Errorf("the choices for %s are frozen", tier)
	}
	engines, name := order[1], "tuning-"+tier
	if only != "" {
		engines, name = []string{only}, name+"-"+only+"-repeated"
	}
	d, err := loadDataset(tiers[tier])
	if err != nil {
		return err
	}
	log, err := newLog(name, map[string]any{"tier": tier})
	if err != nil {
		return err
	}
	if tuning[tier] == nil {
		tuning[tier] = map[string]string{}
	}
	for _, engine := range engines {
		server, err := startServer(engine)
		if err != nil {
			return err
		}
		medians := map[string]map[string]float64{}
		for _, variant := range append([]string{""}, variants[engine]...) {
			say("tuning %s %s: schema %q", tier, engine, variant)
			b := &Bench{server: server, data: d, log: log, variant: variant}
			from := len(log.lines)
			if err := b.load("tune", Schema{Track: "a", Class: "F"}, 10_000); err != nil {
				return err
			}
			if err := checkAll(b.store, d, "a"); err != nil {
				return err
			}
			if err := b.queries(configName(engine, false), "a", allQueries); err != nil {
				return err
			}
			if engine == "timescaledb" {
				if err := b.convert(); err != nil {
					return err
				}
				if err := checkAll(b.store, d, "a"); err != nil {
					return err
				}
				if err := b.queries("timescale-col", "a", allQueries); err != nil {
					return err
				}
			}
			if err := b.drop(); err != nil {
				return err
			}
			medians[variant] = map[string]float64{}
			for _, line := range log.lines[from:] {
				if line["kind"] == "latency" {
					medians[variant][line["config"].(string)+" "+line["query"].(string)] = median(line["samples_us"].([]int64))
				}
			}
		}
		if err := server.Stop(); err != nil {
			return err
		}
		chosen, best := "", 1.0
		for _, variant := range variants[engine] {
			score, least, most, ratios := judge(medians[variant], medians[""])
			accepted := score < 1 && least <= 1/1.2 && most <= 1.2
			if accepted && score < best {
				chosen, best = variant, score
			}
			log.Add("attempt", map[string]any{"engine": engine, "variant": variant, "score": score, "ratios": ratios, "accepted": accepted})
			say("  %s: score %.3f, best query %.2f, worst query %.2f, accepted: %t", variant, score, least, most, accepted)
		}
		tuning[tier][engine] = chosen
		log.Add("choice", map[string]any{"engine": engine, "variant": chosen})
	}
	if err := log.Save(); err != nil {
		return err
	}
	text, err := json.MarshalIndent(tuning, "", " ")
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(root, "benchmarks", "tuning.json"), append(text, '\n'), 0o644)
}

// judge compares an attempt with the baseline. Ratios below 1 are faster. The geometric mean
// gives a query that takes 1 ms the same weight as one that takes 1 s.
func judge(attempt, baseline map[string]float64) (score, least, most float64, ratios map[string]float64) {
	ratios, least = map[string]float64{}, math.Inf(1)
	sum := 0.0
	for q, base := range baseline {
		r := attempt[q] / base
		ratios[q] = r
		sum += math.Log(r)
		least, most = min(least, r), max(most, r)
	}
	return math.Exp(sum / float64(len(baseline))), least, most, ratios
}

// --- May the large tier start? (specification, section 10) ---

func projection() error {
	lines, err := readResults("round-100k-1", "round-100k-2", "round-100k-3")
	if err != nil {
		return err
	}
	var size, load, query float64
	for _, l := range lines {
		switch l["kind"] {
		case "load":
			facts := l["facts"].(map[string]any)
			index, _ := facts["index_bytes"].(float64)
			size = max(size, facts["table_bytes"].(float64)+index)
			load = max(load, l["acknowledged_us"].(float64)+l["settle_us"].(float64))
		case "latency":
			for _, v := range l["samples_us"].([]any) {
				query = max(query, v.(float64))
			}
		}
	}
	say("ten times the largest values of the 100k tier: %.2f GiB, load %.0f s, query %.1f s", size*10/(1<<30), load*10/1e6, query*10/1e6)
	if size*10 > 5<<30 || load*10 > 600e6 || query*10 > 60e6 {
		return fmt.Errorf("the 1m tier would not stay inside the limits")
	}
	return nil
}

func readResults(names ...string) ([]map[string]any, error) {
	var out []map[string]any
	for _, name := range names {
		text, err := os.ReadFile(filepath.Join(root, "benchmarks", "results", name+".jsonl"))
		if err != nil {
			return nil, err
		}
		for _, line := range strings.Split(strings.TrimSpace(string(text)), "\n") {
			var fields map[string]any
			if err := json.Unmarshal([]byte(line), &fields); err != nil {
				return nil, err
			}
			out = append(out, fields)
		}
	}
	return out, nil
}

// --- The crash test (specification, section 6.3) ---

func crash() error {
	d, err := loadDataset(tiers["100k"])
	if err != nil {
		return err
	}
	log, err := newLog("crash", map[string]any{"tier": "100k"})
	if err != nil {
		return err
	}
	for _, engine := range order[1] {
		server, err := startServer(engine)
		if err != nil {
			return err
		}
		for _, class := range []string{"F", "W"} {
			if engine != "clickhouse" {
				if err := pgClass(class); err != nil {
					return err
				}
			}
			s, err := open(engine, "bench_crash")
			if err != nil {
				return err
			}
			if err := s.Create(Schema{Track: "a", Class: class}); err != nil {
				return err
			}
			if _, err := s.Load(encodeAll(s, d.Rows, 10_000)); err != nil {
				return err
			}
			confirmed := time.Now()
			if err := server.Kill(); err != nil {
				return err
			}
			killed := time.Since(confirmed)
			s.Close()
			started := time.Now()
			if err := server.up(); err != nil {
				return err
			}
			back := time.Since(started)
			if err := checkAll(s, d, "a"); err != nil {
				return fmt.Errorf("%s, class %s, after SIGKILL: %w", engine, class, err)
			}
			settings, err := s.Settings()
			if err != nil {
				return err
			}
			log.Add("crash", map[string]any{"config": configName(engine, false), "class": class, "confirmed_rows": len(d.Rows),
				"found_rows": len(d.Rows), "killed_after_us": micros(killed), "healthy_after_us": micros(back), "fsync": settings["fsync"]})
			say("%s, class %s: all %d confirmed rows survived SIGKILL (%d ms after the last confirmation)", engine, class, len(d.Rows), killed.Milliseconds())
			if err := s.Drop(); err != nil {
				return err
			}
		}
		if engine != "clickhouse" {
			if err := pgClass("F"); err != nil {
				return err
			}
		}
		if err := server.Stop(); err != nil {
			return err
		}
	}
	return log.Save()
}
