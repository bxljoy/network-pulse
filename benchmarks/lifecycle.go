package main

import (
	"fmt"
	"os"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
)

// --- E1: chunk size (specification, section 9) ---

func chunks() error {
	d, err := loadDataset(tiers["1m"])
	if err != nil {
		return err
	}
	log, err := newLog("chunks", map[string]any{"tier": "1m"})
	if err != nil {
		return err
	}
	server, err := startServer("timescaledb")
	if err != nil {
		return err
	}
	for _, variant := range []string{"hour", "", "week"} {
		say("E1: schema %q", variant)
		b := &Bench{server: server, data: d, log: log, variant: variant}
		if err := b.load("chunks", Schema{Track: "a", Class: "F"}, 10_000); err != nil {
			return err
		}
		for _, columnstore := range []bool{false, true} {
			if columnstore {
				if err := b.convert(); err != nil {
					return err
				}
			}
			config := configName("timescaledb", columnstore)
			if err := checkAll(b.store, d, "a"); err != nil {
				return err
			}
			if err := b.queries(config, "a", []string{"q1", "q2", "q3"}); err != nil {
				return err
			}
			for _, q := range []string{"q1", "q2", "q3"} {
				planning, err := b.planning(q)
				if err != nil {
					return err
				}
				log.Add("planning", map[string]any{"config": config, "variant": variant, "query": q, "planning_us": planning})
			}
		}
		if err := b.drop(); err != nil {
			return err
		}
	}
	if err := server.Stop(); err != nil {
		return err
	}
	return log.Save()
}

// planning returns the median planning time of ten runs, as the server reports it.
func (b *Bench) planning(query string) (float64, error) {
	var all []int64
	for i := 0; i < 10; i++ {
		plan, err := b.store.Plan(query, b.data.params(query, i))
		if err != nil {
			return 0, err
		}
		match := regexp.MustCompile(`Planning Time: ([0-9.]+) ms`).FindStringSubmatch(plan)
		if match == nil {
			return 0, fmt.Errorf("no planning time in the plan")
		}
		ms, _ := strconv.ParseFloat(match[1], 64)
		all = append(all, int64(ms*1000))
	}
	return median(all), nil
}

// --- E2 to E5: one story on one database. Data arrives, old chunks are converted, late rows
// follow, rollups are built and become old, and finally the raw data expires. ---

// policySQL is the contract for lateness, refresh and retention:
//
//	accepted lateness (2 days) <= start_offset (3 days) < drop_after (5 days) - one chunk (1 day)
var policySQL = []string{
	`SELECT add_continuous_aggregate_policy('hourly', start_offset => interval '3 days', end_offset => interval '1 hour',
		schedule_interval => interval '1 hour')`,
	`SELECT add_retention_policy('observations', drop_after => interval '5 days')`,
}

// story holds what the steps share.
type story struct {
	db   *pg
	conn *pgx.Conn
	data *Dataset
	log  *Log
	base int64
	mute bool // steps that only prepare the next one are not recorded twice
}

func (s *story) exec(sql string, args ...any) error {
	if _, err := s.conn.Exec(background, sql, args...); err != nil {
		return fmt.Errorf("%w in %.200s", err, sql)
	}
	return nil
}

func (s *story) timed(sql string, args ...any) (int64, error) {
	started := time.Now()
	err := s.exec(sql, args...)
	return micros(time.Since(started)), err
}

func (s *story) lines(sql string, args ...any) ([]string, error) {
	rows, err := s.conn.Query(background, sql, args...)
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowTo[string])
}

func (s *story) number(sql string, args ...any) (int64, error) {
	var n int64
	err := s.conn.QueryRow(background, sql, args...).Scan(&n)
	return n, err
}

func (s *story) note(experiment, step string, more map[string]any) {
	if s.mute {
		return
	}
	more["experiment"], more["step"] = experiment, step
	s.log.Add("lifecycle", more)
	keys := make([]string, 0, len(more))
	for key := range more {
		if key != "experiment" && key != "step" {
			keys = append(keys, key)
		}
	}
	sort.Strings(keys)
	text := ""
	for _, key := range keys {
		text += fmt.Sprintf(" %s=%v", key, more[key])
	}
	say("%s %s:%s", experiment, step, text)
}

// All rollup queries answer with the same text as Q4, so they can be compared with np-eval.
const hourlyText = `SELECT concat_ws('|', region, (extract(epoch FROM bucket) * 1000000)::bigint, observations, bytes, sent, lost,
	samples, latency, coalesce(ranks[1]::text, 'null'), coalesce(ranks[2]::text, 'null')) FROM hourly ORDER BY region, bucket`

func rollupSQL() []string {
	return []string{`CREATE MATERIALIZED VIEW hourly WITH (timescaledb.continuous, timescaledb.materialized_only = true) AS
	SELECT region, time_bucket(interval '1 hour', interval_start, timestamptz '1970-01-01 00:00:00+00') AS bucket,
	       count(*) AS observations, sum(bytes_delta) AS bytes, sum(packets_sent) AS sent, sum(packets_lost) AS lost,
	       count(latency_us) AS samples, coalesce(sum(latency_us), 0) AS latency,
	       percentile_disc(ARRAY[0.95, 0.99]) WITHIN GROUP (ORDER BY latency_us) AS ranks
	FROM observations GROUP BY 1, 2 WITH NO DATA`,
		// Only sums and counts go up to the day. A percentile of a day cannot be made from
		// percentiles of its hours, so the daily rollup has none.
		`CREATE MATERIALIZED VIEW daily WITH (timescaledb.continuous, timescaledb.materialized_only = true) AS
	SELECT region, time_bucket(interval '1 day', bucket, timestamptz '1970-01-01 00:00:00+00') AS bucket,
	       sum(observations) AS observations, sum(bytes) AS bytes, sum(sent) AS sent, sum(lost) AS lost,
	       sum(samples) AS samples, sum(latency) AS latency
	FROM hourly GROUP BY 1, 2 WITH NO DATA`}
}

func lifecycle() error {
	// Policies compare with the current time, so this dataset ends today. Its base time is a
	// parameter of np-gen; the run is repeated by setting BENCH_BASE to the recorded day.
	today := time.Now().UTC().Truncate(24 * time.Hour)
	base := today.AddDate(0, 0, -7).UnixMicro()
	if day := os.Getenv("BENCH_BASE"); day != "" {
		t, err := time.Parse("2006-01-02", day)
		if err != nil {
			return err
		}
		base = t.UnixMicro()
	}
	tier := Tier{Name: "recent", PerNode: 1000, IntervalUS: hour / 6, Base: base}
	records, err := makeDataset(tier, true)
	if err != nil {
		return err
	}
	d, err := loadDataset(tier)
	if err != nil {
		return err
	}
	log, err := newLog("lifecycle", map[string]any{"tier": "recent", "base": formatTime(base)})
	if err != nil {
		return err
	}
	log.Add("input", map[string]any{"parts": records})
	server, err := startServer("timescaledb")
	if err != nil {
		return err
	}
	if err := pgClass("F"); err != nil {
		return err
	}
	store, err := open("timescaledb", "bench_lifecycle")
	if err != nil {
		return err
	}
	db := store.(*pg)
	if err := recordEnvironment(server, db, log); err != nil {
		return err
	}
	conn, err := db.conn(0)
	if err != nil {
		return err
	}
	s := &story{db: db, conn: conn, data: d, log: log, base: base}
	// The same start once more for wrongRefresh, without recording it twice.
	again := func() error {
		s.mute = true
		defer func() { s.mute = false }()
		if err := s.lateArrival(); err != nil {
			return err
		}
		return s.policies()
	}
	for _, step := range []func() error{s.lateRows, s.rollups, s.lateArrival, s.policies, s.strayRow, again, s.wrongRefresh} {
		if err := step(); err != nil {
			return err
		}
	}
	if err := db.Drop(); err != nil {
		return err
	}
	if err := server.Stop(); err != nil {
		return err
	}
	return log.Save()
}

// split holds back every hundredth row, which will arrive late.
func split(rows []Row) (punctual, late []Row) {
	for i, r := range rows {
		if i%100 == 37 {
			late = append(late, r)
		} else {
			punctual = append(punctual, r)
		}
	}
	return punctual, late
}

func (s *story) sizes() (map[string]any, error) {
	facts, err := s.db.Facts()
	if err != nil {
		return nil, err
	}
	return map[string]any{"rows": facts["rows"], "table_bytes": facts["table_bytes"], "index_bytes": facts["index_bytes"]}, nil
}

func (s *story) sumUS(batches [][]byte) (int64, error) {
	times, err := s.db.Load(batches)
	var total int64
	for _, t := range times {
		total += micros(t)
	}
	return total, err
}

// E2: late rows and a replay meet chunks that are already in the columnstore.
func (s *story) lateRows() error {
	punctual, late := split(s.data.Rows)
	lateBatch := [][]byte{s.db.Encode(late)}
	replay := [][]byte{s.db.Encode(s.data.Rows[:10_000])}
	// First the price without a columnstore, then the same with one.
	for _, columnstore := range []bool{false, true} {
		if err := s.db.Create(Schema{Track: "b", Class: "F"}); err != nil {
			return err
		}
		if _, err := s.db.Load(encodeAll(s.db, punctual, 10_000)); err != nil {
			return err
		}
		if _, err := s.db.Settle(); err != nil {
			return err
		}
		state := "rowstore"
		if columnstore {
			state = "columnstore"
			took, err := s.db.Convert()
			if err != nil {
				return err
			}
			if _, err := s.db.Settle(); err != nil {
				return err
			}
			sizes, err := s.sizes()
			if err != nil {
				return err
			}
			sizes["convert_us"] = micros(took)
			s.note("E2", "converted", sizes)
		}
		took, err := s.sumUS(lateBatch)
		if err != nil {
			return err
		}
		sizes, err := s.sizes()
		if err != nil {
			return err
		}
		sizes["late_rows"], sizes["insert_us"] = len(late), took
		s.note("E2", "late rows into the "+state, sizes)
		if err := checkAll(s.db, s.data, "b"); err != nil {
			return err
		}
		if took, err = s.sumUS(replay); err != nil {
			return err
		}
		stored, err := checkStored(s.db, s.data.Rows, false)
		if err != nil {
			return err
		}
		s.note("E2", "replay of 10,000 rows into the "+state, map[string]any{"insert_us": took, "rows": stored})
	}
	mixed, err := s.median("q3")
	if err != nil {
		return err
	}
	took, err := s.db.Convert()
	if err != nil {
		return err
	}
	if _, err := s.db.Settle(); err != nil {
		return err
	}
	if err := checkAll(s.db, s.data, "b"); err != nil {
		return err
	}
	converted, err := s.median("q3")
	if err != nil {
		return err
	}
	sizes, err := s.sizes()
	if err != nil {
		return err
	}
	sizes["convert_us"], sizes["q3_before_us"], sizes["q3_after_us"] = micros(took), mixed, converted
	s.note("E2", "converted again", sizes)
	return nil
}

func (s *story) median(query string) (float64, error) {
	var all []int64
	for i := 0; i < 12; i++ {
		started := time.Now()
		got, err := s.db.Ask(0, query, Params{})
		took := micros(time.Since(started))
		if err == nil {
			err = sameAnswer(got, s.data.answer(query, i))
		}
		if err != nil {
			return 0, err
		}
		if i >= 2 {
			all = append(all, took)
		}
	}
	return median(all), nil
}

// hourlyCheck compares the rollup with np-eval.
func (s *story) hourlyCheck() error {
	got, err := s.lines(hourlyText)
	if err != nil {
		return err
	}
	return sameAnswer(got, s.data.answer("q4", 0))
}

func difference(err error) string {
	if err == nil {
		return "equal"
	}
	return err.Error()
}

// E3: rollups, what they cost, and why a percentile cannot be rolled up again.
func (s *story) rollups() error {
	for _, sql := range rollupSQL() {
		if err := s.exec(sql); err != nil {
			return err
		}
	}
	hourlyUS, err := s.timed("CALL refresh_continuous_aggregate('hourly', NULL, NULL)")
	if err != nil {
		return err
	}
	dailyUS, err := s.timed("CALL refresh_continuous_aggregate('daily', NULL, NULL)")
	if err != nil {
		return err
	}
	if err := s.hourlyCheck(); err != nil {
		return fmt.Errorf("the hourly rollup differs from np-eval: %w", err)
	}
	daily, err := s.lines(`SELECT concat_ws('|', region, bucket, observations, bytes, sent, lost, samples, latency) FROM daily ORDER BY region, bucket`)
	if err != nil {
		return err
	}
	raw, err := s.lines(`SELECT concat_ws('|', region, bucket, n, bytes, sent, lost, samples, latency) FROM (
		SELECT region, date_trunc('day', interval_start) AS bucket, count(*) AS n, sum(bytes_delta) AS bytes, sum(packets_sent) AS sent,
		       sum(packets_lost) AS lost, count(latency_us) AS samples, sum(latency_us) AS latency
		FROM observations GROUP BY 1, 2) d ORDER BY region, bucket`)
	if err != nil {
		return err
	}
	if err := sameAnswer(daily, raw); err != nil {
		return fmt.Errorf("the daily rollup differs from the raw data: %w", err)
	}
	var rawTimes, rollupTimes []int64
	for i := 0; i < 32; i++ {
		started := time.Now()
		if _, err := s.db.Ask(0, "q4", Params{}); err != nil {
			return err
		}
		a := micros(time.Since(started))
		started = time.Now()
		if _, err := s.lines(hourlyText); err != nil {
			return err
		}
		if i >= 2 {
			rawTimes, rollupTimes = append(rawTimes, a), append(rollupTimes, micros(time.Since(started)))
		}
	}
	rollupBytes, err := s.number("SELECT hypertable_size(format('%I.%I', materialization_hypertable_schema, materialization_hypertable_name)::regclass) FROM timescaledb_information.continuous_aggregates WHERE view_name = 'hourly'")
	if err != nil {
		return err
	}
	s.note("E3", "hourly and daily rollups are right", map[string]any{"hourly_windows": len(s.data.answer("q4", 0)), "daily_windows": len(daily),
		"refresh_hourly_us": hourlyUS, "refresh_daily_us": dailyUS, "q4_raw_us": rawTimes, "q4_rollup_us": rollupTimes, "rollup_bytes": rollupBytes})

	// The counterexample: the true p95 of a day next to two tempting shortcuts.
	shortcuts, err := s.lines(`WITH truth AS (
		SELECT region, date_trunc('day', interval_start) AS day, percentile_disc(0.95) WITHIN GROUP (ORDER BY latency_us) AS p95
		FROM observations GROUP BY 1, 2),
	shortcut AS (
		SELECT region, date_trunc('day', bucket) AS day, avg(ranks[1])::bigint AS average, max(ranks[1]) AS highest FROM hourly GROUP BY 1, 2)
	SELECT concat_ws('|', region, day::date, p95, average, highest) FROM truth JOIN shortcut USING (region, day) ORDER BY region, day`)
	if err != nil {
		return err
	}
	wrongAverage, wrongHighest := 0, 0
	for _, line := range shortcuts {
		f := strings.Split(line, "|")
		if f[2] != f[3] {
			wrongAverage++
		}
		if f[2] != f[4] {
			wrongHighest++
		}
	}
	if wrongAverage == 0 || wrongHighest == 0 {
		return fmt.Errorf("no counterexample was found")
	}
	s.note("E3", "a percentile of percentiles", map[string]any{"days": len(shortcuts), "average_is_wrong": wrongAverage,
		"maximum_is_wrong": wrongHighest, "example (region|day|true p95|average of p95|highest p95)": shortcuts[0]})
	return nil
}

// E4: late rows make a rollup old, and only a refresh of their hours repairs it.
func (s *story) lateArrival() error {
	punctual, late := split(s.data.Rows)
	hours := map[int64]bool{}
	for _, r := range late {
		hours[r.Start/hour] = true
	}
	// The newest six hours stay out of the first refresh.
	newest := s.data.Rows[len(s.data.Rows)-1].Start/hour*hour - 5*hour
	if err := s.exec("DROP MATERIALIZED VIEW daily"); err != nil {
		return err
	}
	if err := s.exec("DROP MATERIALIZED VIEW hourly"); err != nil {
		return err
	}
	if err := s.db.Create(Schema{Track: "b", Class: "F"}); err != nil {
		return err
	}
	if _, err := s.db.Load(encodeAll(s.db, punctual, 10_000)); err != nil {
		return err
	}
	for _, sql := range rollupSQL() {
		if err := s.exec(sql); err != nil {
			return err
		}
	}
	if err := s.exec("CALL refresh_continuous_aggregate('hourly', NULL, $1::timestamptz)", time.UnixMicro(newest).UTC()); err != nil {
		return err
	}
	shape := func() (windows, observations int64, err error) {
		if windows, err = s.number("SELECT count(*) FROM hourly"); err != nil {
			return
		}
		observations, err = s.number("SELECT sum(observations)::bigint FROM hourly")
		return
	}
	windows, observations, err := shape()
	if err != nil {
		return err
	}
	s.note("E4", "materialized only, newest hours not refreshed", map[string]any{"windows": windows, "observations": observations})
	if err := s.exec("ALTER MATERIALIZED VIEW hourly SET (timescaledb.materialized_only = false)"); err != nil {
		return err
	}
	windows, observations, err = shape()
	if err != nil {
		return err
	}
	if observations != int64(len(punctual)) {
		return fmt.Errorf("the real-time rollup has %d observations instead of %d", observations, len(punctual))
	}
	s.note("E4", "real-time, newest hours come from raw data", map[string]any{"windows": windows, "observations": observations})

	if _, err := s.db.Load([][]byte{s.db.Encode(late)}); err != nil {
		return err
	}
	_, observations, err = shape()
	if err != nil {
		return err
	}
	stale := s.hourlyCheck()
	if stale == nil || observations >= int64(len(s.data.Rows)) {
		return fmt.Errorf("the rollup is not old after late rows")
	}
	s.note("E4", "late rows arrived, before the refresh", map[string]any{"late_rows": len(late), "hours_with_late_rows": len(hours),
		"observations": observations, "raw_rows": len(s.data.Rows), "compared with np-eval": difference(stale)})
	took, err := s.timed("CALL refresh_continuous_aggregate('hourly', NULL, NULL)")
	if err != nil {
		return err
	}
	if err := s.hourlyCheck(); err != nil {
		return fmt.Errorf("the rollup is still wrong after the refresh: %w", err)
	}
	s.note("E4", "after the refresh", map[string]any{"refresh_us": took, "compared with np-eval": "equal"})
	again, err := s.timed("CALL refresh_continuous_aggregate('hourly', NULL, NULL)")
	if err != nil {
		return err
	}
	s.note("E4", "refresh without any change", map[string]any{"refresh_us": again})
	return nil
}

func (s *story) runJobs(procedure string) error {
	ids, err := s.lines("SELECT job_id::text FROM timescaledb_information.jobs WHERE proc_name = $1", procedure)
	if err != nil {
		return err
	}
	if len(ids) != 1 {
		return fmt.Errorf("%d jobs %s instead of 1", len(ids), procedure)
	}
	return s.exec("CALL run_job(" + ids[0] + ")")
}

// E5: raw data expires, the rollup stays, and two ways to damage it.
func (s *story) policies() error {
	for _, sql := range policySQL {
		if err := s.exec(sql); err != nil {
			return err
		}
	}
	// Two late rows arrive: one inside the accepted lateness, which the refresh must pick up.
	accepted := s.data.Rows[len(s.data.Rows)-1]
	accepted.Seq = 1_000_001
	accepted.Event = hash{1}
	accepted.Start = time.Now().Add(-47 * time.Hour).UnixMicro()
	accepted.Observed = accepted.Start + accepted.Interval
	accepted.Payload = accepted.payloadHash()
	acceptedHour := accepted.Start / hour * hour
	if _, err := s.db.Load([][]byte{s.db.Encode([]Row{accepted})}); err != nil {
		return err
	}
	before, err := s.rollupHour(accepted.Region, acceptedHour)
	if err != nil {
		return err
	}
	if err := s.runJobs("policy_refresh_continuous_aggregate"); err != nil {
		return err
	}
	after, err := s.rollupHour(accepted.Region, acceptedHour)
	if err != nil {
		return err
	}
	if after != before+1 {
		return fmt.Errorf("the refresh policy did not pick up the late row: %d, then %d", before, after)
	}
	if err := s.exec("DELETE FROM observations WHERE event_id = $1", accepted.Event[:]); err != nil {
		return err
	}
	if err := s.runJobs("policy_refresh_continuous_aggregate"); err != nil {
		return err
	}
	s.note("E5", "a row 47 hours late reaches the rollup through the policy", map[string]any{"observations_before": before, "observations_after": after})

	rawBefore, _, oldestBefore, err := s.count()
	if err != nil {
		return err
	}
	if err := s.runJobs("policy_retention"); err != nil {
		return err
	}
	if err := s.runJobs("policy_refresh_continuous_aggregate"); err != nil {
		return err
	}
	raw, windows, oldest, err := s.count()
	if err != nil {
		return err
	}
	if raw >= rawBefore {
		return fmt.Errorf("the retention policy dropped nothing")
	}
	// Both policies have run, and every hour is still right, also those without raw data.
	if err := s.hourlyCheck(); err != nil {
		return fmt.Errorf("the contract did not protect the rollup: %w", err)
	}
	s.note("E5", "both policies ran, the contract holds", map[string]any{"raw_before": rawBefore, "raw_after": raw, "oldest_chunk_before": oldestBefore,
		"oldest_chunk_after": oldest, "windows": windows, "compared with np-eval": "equal"})

	return nil
}

func (s *story) rollupHour(region string, at int64) (int64, error) {
	return s.number("SELECT coalesce(sum(observations), 0)::bigint FROM hourly WHERE region = $1 AND bucket = $2", region, time.UnixMicro(at).UTC())
}

func (s *story) count() (raw, windows int64, oldest string, err error) {
	if raw, err = s.number("SELECT count(*) FROM observations"); err != nil {
		return
	}
	if windows, err = s.number("SELECT count(*) FROM hourly"); err != nil {
		return
	}
	err = s.conn.QueryRow(background, "SELECT min(range_start)::text FROM timescaledb_information.chunks WHERE hypertable_name = 'observations'").Scan(&oldest)
	return
}

// refreshAll is the mistake the Master Plan asks to show: a refresh that also covers days
// whose raw data is gone. Dropping a chunk counts as a change of its hours.
func (s *story) refreshAll(step, options string) error {
	_, before, oldest, err := s.count()
	if err != nil {
		return err
	}
	if err := s.exec("CALL refresh_continuous_aggregate('hourly', NULL, NULL" + options + ")"); err != nil {
		return err
	}
	_, left, _, err := s.count()
	if err != nil {
		return err
	}
	days, err := s.lines("SELECT concat_ws(' ', date_trunc('day', bucket)::date, count(*)) FROM hourly GROUP BY date_trunc('day', bucket) ORDER BY 1")
	if err != nil {
		return err
	}
	damage := s.hourlyCheck()
	if damage == nil || left >= before {
		return fmt.Errorf("%s: the expected loss did not happen", step)
	}
	s.note("E5", step, map[string]any{"oldest_raw_chunk": oldest, "windows_before": before, "windows_after": left,
		"windows per day": strings.Join(days, ", "), "compared with np-eval": difference(damage)})
	return nil
}

func (s *story) wrongRefresh() error {
	return s.refreshAll("wrong: refresh of everything after the drop", "")
}

// strayRow inserts one row whose chunk is gone. It is stored in a new chunk, and the rollup
// ignores it, until somebody refreshes that hour by hand.
func (s *story) strayRow() error {
	stray := s.data.Rows[0]
	stray.Seq = 1_000_002
	stray.Event = hash{2}
	stray.Payload = stray.payloadHash()
	strayHour := stray.Start / hour * hour
	complete, err := s.rollupHour(stray.Region, strayHour)
	if err != nil {
		return err
	}
	if _, err := s.db.Load([][]byte{s.db.Encode([]Row{stray})}); err != nil {
		return err
	}
	if err := s.runJobs("policy_refresh_continuous_aggregate"); err != nil {
		return err
	}
	ignored, err := s.rollupHour(stray.Region, strayHour)
	if err != nil {
		return err
	}
	if ignored != complete {
		return fmt.Errorf("the policy changed an hour without raw data: %d, then %d", complete, ignored)
	}
	from, to := time.UnixMicro(strayHour).UTC(), time.UnixMicro(strayHour+hour).UTC()
	if err := s.exec("CALL refresh_continuous_aggregate('hourly', $1::timestamptz, $2::timestamptz)", from, to); err != nil {
		return err
	}
	damaged, err := s.rollupHour(stray.Region, strayHour)
	if err != nil {
		return err
	}
	if damaged != 1 {
		return fmt.Errorf("the refreshed hour has %d observations instead of the single late one", damaged)
	}
	s.note("E5", "one row, seven days late", map[string]any{"rollup_hour": complete, "after the policy": ignored, "after a refresh by hand": damaged})
	// A refresh without a start works in batches from the oldest chunk that exists. The late row
	// has brought one back, so now the loss has another shape than in wrongRefresh.
	if err := s.refreshAll("wrong: refresh of everything after that row, default batches", ""); err != nil {
		return err
	}
	return s.refreshAll("wrong: the same in one pass", `, force => true, options => '{"buckets_per_batch": 0}'`)
}
