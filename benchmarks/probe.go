package main

import "fmt"

// probe answers one question that came up while reading the plans. PostgreSQL cannot know how
// many groups date_bin or time_bucket makes. It guesses 100,000 instead of 1,670, and then
// believes that parallel workers would cost more than they save. How much does that matter?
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
	log, err := newLog("probe-parallel", map[string]any{"tier": "1m"})
	if err != nil {
		return err
	}
	for _, engine := range []string{"postgres", "timescaledb"} {
		server, err := startServer(engine)
		if err != nil {
			return err
		}
		b := &Bench{server: server, data: d, log: log, variant: tuning["1m"][engine]}
		if err := b.load("probe", Schema{Track: "a", Class: "F"}, 10_000); err != nil {
			return err
		}
		for _, columnstore := range []bool{false, true} {
			if columnstore && engine == "postgres" {
				break
			}
			if columnstore {
				if err := b.convert(); err != nil {
					return err
				}
			}
			for _, free := range []bool{false, true} {
				// Zero makes the planner believe that talking to a worker costs nothing.
				if free {
					err = b.store.Exec("SET parallel_setup_cost = 0; SET parallel_tuple_cost = 0")
				} else {
					err = b.store.Exec("RESET parallel_setup_cost; RESET parallel_tuple_cost")
				}
				if err != nil {
					return err
				}
				say("parallel workers cost nothing: %t", free)
				log.common["workers_cost_nothing"] = free
				if err := b.queries(configName(engine, columnstore), "a", []string{"q3", "q4"}); err != nil {
					return err
				}
				if err := b.plans(configName(engine, columnstore), "a", []string{"q3", "q4"}); err != nil {
					return err
				}
			}
		}
		if err := b.drop(); err != nil {
			return err
		}
		if err := server.Stop(); err != nil {
			return fmt.Errorf("%s: %w", engine, err)
		}
	}
	return log.Save()
}
