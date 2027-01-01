package produce

import "regexp"

// Options is the parsed command line.
type Options struct {
	Input, DatasetID, RunID, Brokers, Report string
}

// UsageError names a flag and the problem. It never repeats what the user typed.
type UsageError struct{ Flag, Problem string }

func (e *UsageError) Error() string { return "usage error: " + e.Flag + ": " + e.Problem }

var identifier = regexp.MustCompile(`\A[A-Za-z0-9_-]{1,64}\z`)

// ParseOptions reads `--flag value` pairs. Like np-gen, it refuses repeated, unknown and
// missing flags, which Go's flag package would accept.
func ParseOptions(args []string) (Options, error) {
	var o Options
	targets := map[string]*string{
		"--input": &o.Input, "--dataset-id": &o.DatasetID, "--run-id": &o.RunID,
		"--brokers": &o.Brokers, "--report": &o.Report,
	}
	for i := 0; i < len(args); i += 2 {
		target, known := targets[args[i]]
		switch {
		case !known:
			return Options{}, &UsageError{"(argument)", "unknown or repeated"}
		case i+1 == len(args) || args[i+1] == "":
			return Options{}, &UsageError{args[i], "missing value"}
		}
		*target = args[i+1]
		delete(targets, args[i]) // so a second use is unknown
	}
	for _, name := range []string{"--input", "--dataset-id", "--run-id", "--brokers", "--report"} {
		if _, unused := targets[name]; unused {
			return Options{}, &UsageError{name, "missing"}
		}
	}
	if !identifier.MatchString(o.DatasetID) {
		return Options{}, &UsageError{"--dataset-id", "not a valid identifier"}
	}
	if !identifier.MatchString(o.RunID) {
		return Options{}, &UsageError{"--run-id", "not a valid identifier"}
	}
	return o, nil
}
