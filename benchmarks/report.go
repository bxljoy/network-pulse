package main

import (
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strings"
)

// report turns the raw lines in benchmarks/results into Markdown tables. It calculates
// nothing that is not in those files, so anybody can repeat it without a database.

var configs = []string{"postgres", "timescale-row", "timescale-col", "clickhouse"}

var configTitle = map[string]string{"postgres": "PostgreSQL", "timescale-row": "TimescaleDB rowstore",
	"timescale-col": "TimescaleDB columnstore", "clickhouse": "ClickHouse"}

type record map[string]any

func (r record) text(name string) string { s, _ := r[name].(string); return s }
func (r record) num(name string) float64 { n, _ := r[name].(float64); return n }
func (r record) sub(name string) record  { m, _ := r[name].(map[string]any); return m }
func (r record) ints(name string) []int64 {
	list, _ := r[name].([]any)
	out := make([]int64, len(list))
	for i, v := range list {
		out[i] = int64(v.(float64))
	}
	return out
}

// is compares text fields: r.is("kind", "load", "class", "F").
func (r record) is(pairs ...string) bool {
	for i := 0; i < len(pairs); i += 2 {
		if r.text(pairs[i]) != pairs[i+1] {
			return false
		}
	}
	return true
}

type records []record

func (all records) where(pairs ...string) records {
	var out records
	for _, r := range all {
		if r.is(pairs...) {
			out = append(out, r)
		}
	}
	return out
}

// series is one query in one configuration: all samples, and the median of each round.
type series struct {
	all    []int64
	rounds []float64
}

func (all records) series(pairs ...string) series {
	var s series
	for _, r := range all.where(pairs...) {
		samples := r.ints("samples_us")
		s.all = append(s.all, samples...)
		s.rounds = append(s.rounds, median(samples))
	}
	slices.Sort(s.all)
	return s
}

// rank is the nearest rank, the same definition as for the telemetry itself.
func rank(sorted []int64, percent int) int64 {
	return sorted[(percent*len(sorted)+99)/100-1]
}

// compare applies the rule of section 8.4: the ranges of the round medians must not overlap,
// and the medians of all samples must differ by a factor of 1.2.
func compareSeries(a, b series) (faster int, ratio float64) {
	x, y := median(a.all), median(b.all)
	if slices.Max(a.rounds) < slices.Min(b.rounds) && y/x >= 1.2 {
		return -1, y / x
	}
	if slices.Max(b.rounds) < slices.Min(a.rounds) && x/y >= 1.2 {
		return 1, x / y
	}
	return 0, max(x/y, y/x)
}

func ms(us float64) string {
	switch {
	case us < 10_000:
		return fmt.Sprintf("%.2f", us/1000)
	case us < 100_000:
		return fmt.Sprintf("%.1f", us/1000)
	}
	return fmt.Sprintf("%.0f", us/1000)
}

func mib(bytes float64) string { return fmt.Sprintf("%.1f", bytes/(1<<20)) }

// spread shows the median of three rounds and their range.
func spread(values []float64, show func(float64) string) string {
	if len(values) == 0 {
		return "–"
	}
	s := slices.Clone(values)
	slices.Sort(s)
	if len(s) == 1 {
		return show(s[0])
	}
	return fmt.Sprintf("%s (%s–%s)", show(s[len(s)/2]), show(s[0]), show(s[len(s)-1]))
}

func (all records) collect(value func(record) float64) []float64 {
	out := make([]float64, len(all))
	for i, r := range all {
		out[i] = value(r)
	}
	return out
}

type document struct{ strings.Builder }

func (d *document) p(format string, args ...any) { fmt.Fprintf(d, format+"\n\n", args...) }

func (d *document) table(head string, rows [][]string) {
	columns := strings.Split(head, "|")
	fmt.Fprintf(d, "| %s |\n|%s\n", strings.Join(columns, " | "), strings.Repeat("---|", len(columns)))
	for _, row := range rows {
		fmt.Fprintf(d, "| %s |\n", strings.Join(row, " | "))
	}
	d.WriteString("\n")
}

func load(names ...string) (records, error) {
	lines, err := readResults(names...)
	out := make(records, len(lines))
	for i, l := range lines {
		out[i] = l
	}
	return out, err
}

func report() error {
	d := &document{}
	d.p("# M4 results, generated from the raw measurements")
	d.p("Made by `np-bench report` from `benchmarks/results/*.jsonl`. Do not edit by hand. The reading of these numbers, and their limits, are in [the evidence](GATE_4_EVIDENCE.md).")
	d.p("Times are in milliseconds unless the header says otherwise. Percentiles are nearest ranks. A value like `1.2 (1.1–1.4)` is the median of the three rounds with the lowest and the highest round.")

	// Each tier on its own.
	for _, tier := range []string{"100k", "1m"} {
		all, err := load("round-"+tier+"-1", "round-"+tier+"-2", "round-"+tier+"-3")
		if err != nil {
			return err
		}
		if tier == "100k" {
			d.environment(all)
		}
		records := tiers[tier].Records()
		d.p("## %s records", thousands(records))
		d.latency(all, "a", allQueries, "Query time, track A, raw data, warm")
		d.statements(all)
		if tier == "1m" {
			d.throughput(all)
			d.restarts(all)
		}
		d.ingestion(all, tier)
		if err := d.sizes(all, tier); err != nil {
			return err
		}
		d.resources(all)
		if tier == "100k" {
			d.trackB(all)
		}
		d.stability(all)
	}
	if err := d.crash(); err != nil {
		return err
	}
	if err := d.tuning(); err != nil {
		return err
	}
	if err := d.probe(); err != nil {
		return err
	}
	if err := d.chunks(); err != nil {
		return err
	}
	if err := d.lifecycle(); err != nil {
		return err
	}
	path := filepath.Join(root, "docs", "reviews", "m4-impl", "M4_RESULTS.md")
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, []byte(strings.TrimSpace(d.String())+"\n"), 0o644)
}

func thousands(n int) string {
	s := fmt.Sprint(n)
	for i := len(s) - 3; i > 0; i -= 3 {
		s = s[:i] + "," + s[i:]
	}
	return s
}

func (d *document) environment(all records) {
	d.p("## Where the numbers come from")
	var rows [][]string
	for _, engine := range order[1] {
		r := all.where("kind", "environment", "engine", engine)[0]
		settings, host := r.sub("settings"), r.sub("host")
		version := settings.text("server_version")
		if extension := settings.text("extension timescaledb"); extension != "" {
			version += ", TimescaleDB " + extension
		}
		image := host.text("image")
		rows = append(rows, []string{engine, version, "`" + image[:strings.Index(image, "@")+20] + "…`"})
	}
	d.table("Service|Version|Image", rows)
	host := all.where("kind", "environment")[0].sub("host")
	container := host.sub("container")
	d.p("Each container: %.0f CPUs, %.0f GiB, no swap (memory and swap limits are equal: %t). Host: %s, macOS %s, Docker %s, virtual machine: %s. Client: %s.",
		container.num("NanoCpus")/1e9, container.num("Memory")/(1<<30), container.num("Memory") == container.num("MemorySwap"),
		host.text("cpu"), host.text("macos"), host.text("docker"), host.text("vm"), all[0].text("go"))
	d.p("All effective settings are in the `environment` lines of the raw files, and the commit is in every line.")
}

func (d *document) latency(all records, track string, queries []string, title string) {
	d.p("### %s", title)
	var rows [][]string
	for _, q := range queries {
		for _, config := range configs {
			s := all.series("kind", "latency", "track", track, "query", q, "config", config)
			if len(s.all) == 0 {
				continue
			}
			rows = append(rows, []string{strings.ToUpper(q), configTitle[config], ms(median(s.all)), ms(slices.Min(s.rounds)) + "–" + ms(slices.Max(s.rounds)),
				ms(float64(rank(s.all, 95))), ms(float64(s.all[0])), ms(float64(s.all[len(s.all)-1])), fmt.Sprint(len(s.all))})
		}
	}
	d.table("Query|Configuration|Median|Round medians|p95|Min|Max|Samples", rows)
	var pings []string
	for _, config := range configs {
		if s := all.series("kind", "ping", "track", track, "config", config); len(s.all) > 0 {
			pings = append(pings, fmt.Sprintf("%s %s", configTitle[config], ms(median(s.all))))
		}
	}
	d.p("Fixed cost, `SELECT 1`: %s ms.", strings.Join(pings, ", "))
}

// statements lists what the rule of section 8.4 allows to say, for every pair.
func (d *document) statements(all records) {
	d.p("### What the rule allows to say")
	d.p("The factor is stated only if the round medians do not overlap and it is at least 1.2. Otherwise: no difference shown.")
	var rows [][]string
	for i, a := range configs {
		for _, b := range configs[i+1:] {
			row := []string{configTitle[a] + " and " + configTitle[b]}
			for _, q := range allQueries {
				faster, ratio := compareSeries(all.series("kind", "latency", "track", "a", "query", q, "config", a),
					all.series("kind", "latency", "track", "a", "query", q, "config", b))
				switch faster {
				case -1:
					row = append(row, fmt.Sprintf("%s %.1f× faster", configTitle[a], ratio))
				case 1:
					row = append(row, fmt.Sprintf("%s %.1f× faster", configTitle[b], ratio))
				default:
					row = append(row, "no difference shown")
				}
			}
			rows = append(rows, row)
		}
	}
	d.table("Pair|Q1|Q2|Q3|Q4", rows)
}

func (d *document) throughput(all records) {
	d.p("### Throughput with 4 clients, 15 s each, track A")
	var rows [][]string
	for _, q := range []string{"q1", "q2"} {
		for _, config := range configs {
			found := all.where("kind", "throughput", "query", q, "config", config)
			counts := map[int64]int{}
			total := 0
			for _, r := range found {
				for key, n := range r.sub("counts_us") {
					counts[mustInt(key)] += int(n.(float64))
					total += int(n.(float64))
				}
			}
			p99 := "too few samples"
			if total >= 1000 {
				p99 = ms(float64(rankCounts(counts, total, 99)))
			}
			rows = append(rows, []string{strings.ToUpper(q), configTitle[config],
				spread(found.collect(func(r record) float64 { return r.num("answers") / r.sub("usage").num("wall_s") }), func(v float64) string { return fmt.Sprintf("%.0f", v) }),
				ms(float64(rankCounts(counts, total, 50))), ms(float64(rankCounts(counts, total, 95))), p99,
				spread(found.collect(func(r record) float64 { return r.sub("usage").num("cpu_s") / r.sub("usage").num("wall_s") }), func(v float64) string { return fmt.Sprintf("%.1f", v) })})
		}
	}
	d.table("Query|Configuration|Answers per second|p50|p95|p99|CPUs used", rows)
	d.p("Each client waits for its answer before it asks again, so this does not show how long requests would wait under overload. The client shares the Mac with the database.")
}

func rankCounts(counts map[int64]int, total, percent int) int64 {
	keys := make([]int64, 0, len(counts))
	for key := range counts {
		keys = append(keys, key)
	}
	slices.Sort(keys)
	wanted := (percent*total + 99) / 100
	for _, key := range keys {
		if wanted -= counts[key]; wanted <= 0 {
			return key
		}
	}
	return 0
}

func (d *document) restarts(all records) {
	d.p("### First query after a restart, track A")
	d.p("The database's own cache is empty. The caches of Linux and macOS may not be, so this is **not** a cold start from disk.")
	var rows [][]string
	for _, config := range configs {
		row := []string{configTitle[config]}
		for _, q := range []string{"q1", "q3"} {
			warm := all.series("kind", "latency", "track", "a", "query", q, "config", config)
			row = append(row, spread(all.where("kind", "after_restart", "query", q, "config", config).collect(func(r record) float64 { return r.num("us") }), ms), ms(median(warm.all)))
		}
		rows = append(rows, row)
	}
	d.table("Configuration|First Q1|Warm Q1|First Q3|Warm Q3", rows)
}

func flushes(r record) (during, files float64) {
	before, loaded := r.sub("facts_before"), r.sub("facts_loaded")
	return loaded.num("wal_flushes") - before.num("wal_flushes"), loaded.num("file_flushes") + loaded.num("directory_flushes") -
		before.num("file_flushes") - before.num("directory_flushes")
}

func (d *document) loads(found map[string]records) {
	var rows [][]string
	for _, config := range configs {
		all := found[config]
		if len(all) == 0 {
			continue
		}
		n := all[0].num("records")
		rate := func(more string) []float64 {
			return all.collect(func(r record) float64 { return n / (r.num("acknowledged_us") + r.num(more)) * 1000 })
		}
		whole := func(v float64) string { return fmt.Sprintf("%.0f", v) }
		one := func(v float64) string { return fmt.Sprintf("%.2f", v) }
		var batches []int64
		for _, r := range all {
			batches = append(batches, r.ints("batch_us")...)
		}
		slices.Sort(batches)
		log := "–"
		if config != "clickhouse" {
			log = spread(all.collect(func(r record) float64 {
				return r.sub("facts").num("wal_position") - r.sub("facts_before").num("wal_position")
			}), mib)
		}
		rows = append(rows, []string{configTitle[config], spread(rate("none"), whole), spread(rate("settle_us"), whole),
			ms(median(batches)), ms(float64(rank(batches, 95))),
			spread(all.collect(func(r record) float64 { return r.sub("load_usage").num("cpu_s") }), one),
			spread(all.collect(func(r record) float64 {
				return r.sub("load_usage").num("disk_written_bytes") + r.sub("settle_usage").num("disk_written_bytes")
			}), mib), log,
			spread(all.collect(func(r record) float64 { wal, files := flushes(r); return wal + files }), whole)})
	}
	d.table("Configuration|Thousand rows per second, acknowledged|… and settled|Batch, median|Batch, p95|CPU, s|Disk written, MiB|WAL, MiB|Flushes while loading", rows)
}

func (d *document) ingestion(all records, tier string) {
	d.p("### Loading, track A, class F (flush requested), batches of 10,000")
	pick := func(name string) map[string]records {
		out := map[string]records{}
		for _, config := range configs {
			out[config] = all.where("kind", "load", "name", name, "config", config)
		}
		return out
	}
	d.loads(pick("main"))
	d.p("\"Settled\" includes `VACUUM (ANALYZE)` and `CHECKPOINT`, or the end of ClickHouse's merges. Flushes are WAL flushes, or flushed files and folders. \"Disk written\" counts what the container sent to the disk device; the WAL is part of it once it is flushed. ClickHouse has no WAL.")
	var rows [][]string
	for _, r := range all.where("kind", "convert", "track", "a") {
		rows = append(rows, []string{fmt.Sprint(r.num("round")), ms(r.num("convert_us")), ms(r.num("settle_us")),
			fmt.Sprintf("%.2f", r.sub("usage").num("cpu_s")), fmt.Sprintf("%.0f", r.sub("facts").num("chunks_converted"))})
	}
	d.p("The columnstore starts as a rowstore. This is the additional cost of converting it:")
	d.table("Round|Convert|Settle|CPU, s|Chunks", rows)
	if tier == "100k" {
		d.p("### Loading, track A, class F, batches of 1,000")
		d.loads(pick("small"))
		d.p("### Loading, track A, class W (written, no flush requested), batches of 10,000")
		d.loads(pick("written"))
		d.p("For PostgreSQL and TimescaleDB this is `fsync=off`, which is acceptable only in a database that may be thrown away. 0.0 MiB written does not mean that nothing was written: the data, and the WAL in the next column, were still in the memory of the operating system.")
	}
}

func (d *document) sizes(all records, tier string) error {
	d.p("### Size after settling, track A")
	input, err := inputBytes(tier)
	if err != nil {
		return err
	}
	n := float64(tiers[tier].Records())
	var rows [][]string
	for _, config := range configs {
		var found records
		if config == "timescale-col" {
			found = all.where("kind", "convert", "track", "a")
		} else {
			found = all.where("kind", "load", "name", "main", "config", config)
		}
		facts := found[len(found)-1].sub("facts")
		table, index := facts.num("table_bytes"), facts.num("index_bytes")
		// ClickHouse's table size already contains its small key and index files.
		hashes, how := facts.num("hash_bytes"), "measured"
		if config == "clickhouse" {
			// Not its own number: compact parts report 0 for each column. The two columns are
			// not compressed, so 64 bytes per row is exact.
			hashes, how = 64*n, "calculated"
		} else if hashes == 0 {
			hashes, how = facts.num("hash_bytes_calc"), "calculated"
		}
		total := table + index
		extra := fmt.Sprintf("%.0f chunks", facts.num("chunks"))
		if config == "clickhouse" {
			extra = fmt.Sprintf("%.0f parts", facts.num("parts"))
		} else if config == "postgres" {
			extra = ""
		}
		rows = append(rows, []string{configTitle[config], mib(table), mib(index), mib(total), fmt.Sprintf("%.0f", total/n),
			mib(hashes) + ", " + how, fmt.Sprintf("%.0f", (total-hashes)/n), fmt.Sprintf("%.1f×", input/total), extra})
	}
	d.table("Configuration|Table, MiB|Indexes, MiB|Total, MiB|Bytes per row|The two hash columns, MiB|Bytes per row without them|JSON input is larger by|", rows)
	r := all.where("kind", "load", "name", "main", "config", "clickhouse")
	d.p("The JSON input has %s MiB. ClickHouse's own columns without compression: %s MiB. TimescaleDB's rowstore is the uncompressed form of its columnstore.",
		mib(input), mib(r[len(r)-1].sub("facts").num("uncompressed_bytes")))
	return nil
}

func (d *document) resources(all records) {
	d.p("### CPU and memory of the queries, track A")
	var rows [][]string
	for _, q := range allQueries {
		for _, config := range configs {
			found := all.where("kind", "latency", "track", "a", "query", q, "config", config)
			usage := func(value func(record, float64) float64) []float64 {
				return found.collect(func(r record) float64 { return value(r.sub("usage"), r.num("usage_runs")) })
			}
			rows = append(rows, []string{strings.ToUpper(q), configTitle[config],
				spread(usage(func(u record, runs float64) float64 { return u.num("cpu_s") * 1e6 / runs }), ms),
				spread(usage(func(u record, _ float64) float64 { return u.num("cpu_s") / u.num("wall_s") }), func(v float64) string { return fmt.Sprintf("%.1f", v) }),
				spread(usage(func(u record, _ float64) float64 { return u.num("own_memory_bytes") }), mib),
				spread(usage(func(u record, _ float64) float64 { return u.num("page_cache_bytes") }), mib)})
		}
	}
	d.table("Query|Configuration|CPU per query, ms|CPUs used|Processes' own memory, MiB|Page cache, MiB", rows)
	d.p("Memory is the highest of the samples, one every 0.2 s, for the whole container. It contains what the server keeps from earlier work, so it is not the need of one query.")
	highest, volume := 0.0, 0.0
	for _, r := range all {
		for _, name := range []string{"usage", "load_usage", "settle_usage"} {
			highest = max(highest, r.sub(name).num("own_memory_bytes"))
		}
		if r.is("kind", "volume") {
			volume = max(volume, r.num("bytes"))
		}
	}
	d.p("Highest own memory of any container in any block: %s MiB of 3,072. Largest volume: %s MiB of 5,120.", mib(highest), mib(volume))
}

func (d *document) trackB(all records) {
	d.latency(all, "b", []string{"q3", "q5"}, "Query time, track B (retry-safe), warm. Q3 here is Q3b")
	d.p("### Loading, track B, class F")
	for _, name := range []string{"retry", "replay"} {
		out := map[string]records{}
		for _, config := range configs {
			out[config] = all.where("kind", "load", "name", name, "config", config)
		}
		if name == "retry" {
			d.p("First load, batches of 10,000:")
		} else {
			d.p("The same rows again, batches of 7,000:")
		}
		d.loads(out)
	}
	var rows [][]string
	for _, r := range all.where("kind", "copies") {
		rows = append(rows, []string{fmt.Sprint(r.num("round")), configTitle[r.text("config")], r.text("moment"), thousands(int(r.num("stored_rows"))), thousands(int(r.num("distinct_events")))})
	}
	slices.SortFunc(rows, func(a, b []string) int { return strings.Compare(a[1]+a[2]+a[0], b[1]+b[2]+b[0]) })
	d.p("Stored rows and events after the second load. Q3, Q4 and Q5 gave the same answers each time:")
	d.table("Round|Configuration|Moment|Stored rows|Distinct events", rows)
	found := 0
	for _, r := range all.where("kind", "conflicts") {
		if r.num("sent") == r.num("found") {
			found++
		}
	}
	d.p("In %d of %d runs the conflict check found both conflicting versions: one with another value, one in which only the time differs.", found, len(all.where("kind", "conflicts")))
}

// stability applies the stop rule of section 10.
func (d *document) stability(all records) {
	worst, where := 1.0, ""
	seen := map[string]bool{}
	for _, r := range all.where("kind", "latency") {
		key := r.text("config") + ", track " + r.text("track") + ", " + r.text("query")
		if seen[key] {
			continue
		}
		seen[key] = true
		s := all.series("kind", "latency", "config", r.text("config"), "track", r.text("track"), "query", r.text("query"))
		if ratio := slices.Max(s.rounds) / slices.Min(s.rounds); ratio > worst {
			worst, where = ratio, key
		}
	}
	d.p("**Stability:** the largest factor between the round medians of one query is %.2f (%s). The stop rule is 2.", worst, where)
}

func (d *document) crash() error {
	all, err := load("crash")
	if err != nil {
		return err
	}
	d.p("## SIGKILL right after the last confirmation")
	var rows [][]string
	for _, r := range all.where("kind", "crash") {
		rows = append(rows, []string{configTitle[r.text("config")], r.text("class"), thousands(int(r.num("confirmed_rows"))), thousands(int(r.num("found_rows"))), ms(r.num("killed_after_us"))})
	}
	d.table("Configuration|Class|Confirmed rows|Found rows|Killed after, ms", rows)
	d.p("This shows that a dead database process loses nothing in either class. It says nothing about a power loss, or a crash of the virtual machine or the Mac.")
	return nil
}

func (d *document) tuning() error {
	all, err := load("tuning-100k", "tuning-1m", "tuning-1m-clickhouse-repeated")
	if err != nil {
		return err
	}
	d.p("## Tuning attempts")
	d.p("Score: geometric mean of the ratios to the baseline, below 1 is faster. Accepted: score below 1, one query at least 1.2 times faster, none more than 1.2 times slower.")
	d.p("ClickHouse appears twice for 1m. The Mac was unplugged while the first skip index attempt ran, so all three were repeated on mains power, before the first recorded round.")
	var rows [][]string
	for _, r := range all.where("kind", "attempt") {
		ratios := []string{}
		for q, v := range r.sub("ratios") {
			ratios = append(ratios, fmt.Sprintf("%s %.2f", strings.TrimPrefix(strings.TrimPrefix(q, "timescale-"), r.text("engine")+" "), v.(float64)))
		}
		sort.Strings(ratios)
		rows = append(rows, []string{r.text("tier"), r.text("engine"), r.text("variant"), fmt.Sprintf("%.3f", r.num("score")), strings.Join(ratios, ", "), fmt.Sprint(r["accepted"])})
	}
	d.table("Tier|Engine|Alternative|Score|Ratio for each query|Accepted", rows)
	return nil
}

func (d *document) probe() error {
	all, err := load("probe-statistics")
	if err != nil {
		return err
	}
	d.p("## Side check: a better estimate for PostgreSQL, 1,000,000 records")
	d.p("Made after the recorded rounds, in one pass, and **not** part of the comparison above. PostgreSQL guesses 100,000 groups instead of 1,670, so it does not use parallel workers for Q3. Extended statistics (`CREATE STATISTICS`) correct the guess.")
	var rows [][]string
	for _, r := range all.where("kind", "latency") {
		rows = append(rows, []string{strings.ToUpper(r.text("query")), fmt.Sprint(r["statistics"]), ms(median(r.ints("samples_us"))),
			fmt.Sprintf("%.1f", r.sub("usage").num("cpu_s")/r.sub("usage").num("wall_s"))})
	}
	d.table("Query|With extended statistics|Median|CPUs used", rows)
	return nil
}

func (d *document) chunks() error {
	all, err := load("chunks")
	if err != nil {
		return err
	}
	d.p("## E1: chunk size, 1,000,000 records, TimescaleDB only, one pass")
	title := map[string]string{"hour": "1 hour", "": "1 day", "week": "7 days"}
	var rows [][]string
	for _, config := range []string{"timescale-row", "timescale-col"} {
		for _, variant := range []string{"hour", "", "week"} {
			facts := all.where("kind", "load", "variant", variant)[0]
			if config == "timescale-col" {
				facts = all.where("kind", "convert", "variant", variant)[0]
			}
			f := facts.sub("facts")
			row := []string{configTitle[config], title[variant], fmt.Sprintf("%.0f", f.num("chunks")), mib(f.num("table_bytes") + f.num("index_bytes"))}
			for _, q := range []string{"q1", "q2", "q3"} {
				s := all.series("kind", "latency", "config", config, "variant", variant, "query", q)
				planning := all.where("kind", "planning", "config", config, "variant", variant, "query", q)[0]
				row = append(row, fmt.Sprintf("%s, planning %s", ms(median(s.all)), ms(planning.num("planning_us"))))
			}
			rows = append(rows, row)
		}
	}
	d.table("State|Chunk|Chunks|Size, MiB|Q1|Q2|Q3", rows)
	return nil
}

func (d *document) lifecycle() error {
	all, err := load("lifecycle")
	if err != nil {
		return err
	}
	d.p("## E2 to E5: TimescaleDB lifecycle, 100,000 records, base time %s", all[0].text("base"))
	d.p("Rollup times are never mixed with the raw query times above. Times here are single runs, except where a median is named.")
	skip := map[string]bool{"experiment": true, "step": true, "kind": true, "at": true, "commit": true, "go": true, "tier": true, "base": true}
	var rows [][]string
	seen := map[string]bool{} // the recorded run noted two steps twice, with the same result
	for _, r := range all.where("kind", "lifecycle") {
		var facts []string
		for key, value := range r {
			if skip[key] {
				continue
			}
			text := fmt.Sprint(value)
			switch v := value.(type) {
			case float64:
				text = thousands(int(v))
				if name, ok := strings.CutSuffix(key, "_us"); ok {
					key, text = name, ms(v)+" ms"
				} else if name, ok := strings.CutSuffix(key, "_bytes"); ok {
					key, text = name, mib(v)+" MiB"
				}
			case []any:
				key, text = strings.TrimSuffix(key, "_us")+", median of 30", ms(median(r.ints(key)))+" ms"
			}
			facts = append(facts, strings.ReplaceAll(strings.ReplaceAll(key, "_", " ")+": "+text, "|", " / "))
		}
		sort.Strings(facts)
		row := []string{r.text("experiment"), r.text("step"), strings.Join(facts, "<br>")}
		if key := strings.Join(row, "|"); !seen[key] {
			seen[key] = true
			rows = append(rows, row)
		}
	}
	d.table("|Step|Result", rows)
	return nil
}
