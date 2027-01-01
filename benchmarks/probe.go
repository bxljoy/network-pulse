package main

// probe answers one question that came up while reading the plans: why does PostgreSQL use one
// CPU for Q3, although it may use four? It cannot know how many groups date_bin makes, and
// guesses 100,000 instead of 1,670. Merging so many partial groups from several workers looks
// too expensive, so it works alone. Extended statistics correct the guess.
//
// This is a side check after the recorded rounds. Its numbers are never mixed with them, and
// it changes no choice of the tuning step.
func probe() error {
	d, err := loadDataset(tiers["1m"])
	if err != nil {
		return err
	}
	tuning, err := readTuning()
	if err != nil {
		return err
	}
	log, err := newLog("probe-statistics", map[string]any{"tier": "1m"})
	if err != nil {
		return err
	}
	server, err := startServer("postgres")
	if err != nil {
		return err
	}
	b := &Bench{server: server, data: d, log: log, variant: tuning["1m"]["postgres"]}
	if err := b.load("probe", Schema{Track: "a", Class: "F"}, 10_000); err != nil {
		return err
	}
	for _, statistics := range []bool{false, true} {
		say("extended statistics: %t", statistics)
		log.common["statistics"] = statistics
		if statistics {
			if err := b.store.Exec(`CREATE STATISTICS windows ON region,
				(date_bin(interval '3600000000 microseconds', interval_start, timestamptz '1970-01-01 00:00:00+00')) FROM observations`); err != nil {
				return err
			}
			if err := b.store.Exec("ANALYZE observations"); err != nil {
				return err
			}
		}
		if err := b.queries("postgres", "a", []string{"q3", "q4"}); err != nil {
			return err
		}
		if err := b.plans("postgres", "a", []string{"q3", "q4"}); err != nil {
			return err
		}
	}
	if err := b.drop(); err != nil {
		return err
	}
	if err := server.Stop(); err != nil {
		return err
	}
	return log.Save()
}
