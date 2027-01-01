package catchup

import (
	"context"
	"errors"
	"slices"
	"strings"
	"testing"
	"time"
)

type offsets = map[int32]int64

func same(value int64) offsets { return offsets{0: value, 1: value, 2: value} }

// fake answers from fixed values and writes down the order of the calls. Several ends are
// given out one after the other.
type fake struct {
	starts, committed offsets
	ends              []offsets
	calls             []string
}

var errDown = errors.New("down")

func (f *fake) answer(name string, values offsets) (offsets, error) {
	f.calls = append(f.calls, name)
	if values == nil {
		return nil, errDown
	}
	return values, nil
}

func (f *fake) LogStarts(context.Context) (offsets, error) { return f.answer("starts", f.starts) }
func (f *fake) Committed(context.Context) (offsets, error) { return f.answer("committed", f.committed) }
func (f *fake) LogEnds(context.Context) (offsets, error) {
	var now offsets
	if len(f.ends) > 0 {
		now, f.ends = f.ends[0], f.ends[1:]
	}
	return f.answer("ends", now)
}
func (f *fake) GroupState(context.Context) (string, error) {
	f.calls = append(f.calls, "group")
	return "Stable", nil
}

// AC8: every state, and never a false caught_up.
func TestStates(t *testing.T) {
	with := func(p int32, value int64) offsets { m := same(10); m[p] = value; return m }
	without := func(p int32) offsets { m := same(10); delete(m, p); return m }
	for name, test := range map[string]struct {
		starts, committed offsets
		ends              []offsets
		states            [3]string
		overall           string
	}{
		"all stored":            {same(0), same(10), []offsets{same(10)}, [3]string{CaughtUp, CaughtUp, CaughtUp}, CaughtUp},
		"empty log":             {same(0), same(0), []offsets{same(0)}, [3]string{CaughtUp, CaughtUp, CaughtUp}, CaughtUp},
		"one behind":            {same(0), with(1, 9), []offsets{same(10)}, [3]string{CaughtUp, Behind, CaughtUp}, Behind},
		"gap":                   {with(0, 5), with(0, 4), []offsets{same(10)}, [3]string{Gap, CaughtUp, CaughtUp}, Gap},
		"gap, log empty now":    {same(10), with(0, 4), []offsets{same(10)}, [3]string{Gap, CaughtUp, CaughtUp}, Gap},
		"gap beats unknown":     {same(5), offsets{0: 4, 1: None, 2: 10}, []offsets{same(10)}, [3]string{Gap, NoOffset, CaughtUp}, Gap},
		"no offset":             {same(0), with(2, None), []offsets{same(10)}, [3]string{CaughtUp, CaughtUp, NoOffset}, Unknown},
		"no offset, empty log":  {same(0), same(None), []offsets{same(0)}, [3]string{NoOffset, NoOffset, NoOffset}, Unknown},
		"unknown beats behind":  {same(0), offsets{0: None, 1: 9, 2: 10}, []offsets{same(10)}, [3]string{NoOffset, Behind, CaughtUp}, Unknown},
		"above the first end":   {same(0), with(1, 12), []offsets{same(10), same(12)}, [3]string{CaughtUp, CaughtUp, CaughtUp}, CaughtUp},
		"above both ends":       {same(0), with(1, 12), []offsets{same(10), same(11)}, [3]string{CaughtUp, InvalidOffset, CaughtUp}, Unknown},
		"second end unreadable": {same(0), with(1, 12), []offsets{same(10)}, [3]string{CaughtUp, Unavailable, CaughtUp}, Unknown},
		"second end incomplete": {same(0), with(1, 12), []offsets{same(10), without(1)}, [3]string{CaughtUp, Unavailable, CaughtUp}, Unknown},
		"no commits readable":   {same(0), nil, []offsets{same(10)}, [3]string{Unavailable, Unavailable, Unavailable}, Unknown},
		"no ends readable":      {same(0), same(10), nil, [3]string{Unavailable, Unavailable, Unavailable}, Unknown},
		"no starts readable":    {nil, same(10), []offsets{same(10)}, [3]string{Unavailable, Unavailable, Unavailable}, Unknown},
		"one start missing":     {without(0), same(10), []offsets{same(10)}, [3]string{Unavailable, CaughtUp, CaughtUp}, Unknown},
		"one end missing":       {same(0), same(10), []offsets{without(1)}, [3]string{CaughtUp, Unavailable, CaughtUp}, Unknown},
		"one commit missing":    {same(0), without(2), []offsets{same(10)}, [3]string{CaughtUp, CaughtUp, Unavailable}, Unknown},
		"no partitions":         {offsets{}, offsets{}, []offsets{{}}, [3]string{Unavailable, Unavailable, Unavailable}, Unknown},
		"four partitions":       {with(3, 0), with(3, 10), []offsets{with(3, 10)}, [3]string{CaughtUp, CaughtUp, CaughtUp}, Unknown},
	} {
		t.Run(name, func(t *testing.T) {
			sample := Take(t.Context(), &fake{starts: test.starts, ends: test.ends, committed: test.committed}, time.Now)
			if sample.Status != test.overall || len(sample.Partitions) != Partitions {
				t.Errorf("overall %s, want %s", sample.Status, test.overall)
			}
			for i, p := range sample.Partitions {
				if p.State != test.states[i] {
					t.Errorf("partition %d: %s, want %s", i, p.State, test.states[i])
				}
				judged := p.State == CaughtUp || p.State == Behind || p.State == Gap
				if judged != (p.Lag != nil) {
					t.Errorf("partition %d: a lag only where it is known", i)
				}
				if p.State == CaughtUp && *p.Lag != 0 {
					t.Errorf("partition %d: caught up with lag %d", i, *p.Lag)
				}
				if p.State == NoOffset && p.Committed != nil {
					t.Errorf("partition %d: -1 is not an offset", i)
				}
			}
		})
	}
}

// AC9: the order carries the meaning, so it is tested itself.
func TestOrderOfReads(t *testing.T) {
	f := &fake{starts: same(0), committed: same(12), ends: []offsets{same(10), same(12)}}
	clock := func() time.Time { f.calls = append(f.calls, "time"); return time.Now() }
	Take(t.Context(), f, clock)
	if want := strings.Fields("time starts ends committed ends group time"); !slices.Equal(f.calls, want) {
		t.Fatalf("got %v, want %v", f.calls, want)
	}
}

type silent struct{ fake }

func (*silent) LogStarts(ctx context.Context) (offsets, error) { <-ctx.Done(); return nil, ctx.Err() }

func TestKafkaGetsTwoSeconds(t *testing.T) {
	started := time.Now()
	sample := Take(t.Context(), &silent{}, time.Now)
	if sample.Status != Unknown || time.Since(started) > 3*time.Second {
		t.Fatal(sample.Status, time.Since(started))
	}
}
