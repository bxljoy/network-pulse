package main

import (
	"bufio"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime/debug"
	"strconv"
	"strings"
	"sync"
	"time"
)

const project = "networkpulse-bench"

func run(name string, args ...string) (string, error) {
	out, err := exec.Command(name, args...).Output()
	var exit *exec.ExitError
	if errors.As(err, &exit) {
		err = fmt.Errorf("%s %s: %w: %.600s", name, args[0], err, exit.Stderr)
	}
	return strings.TrimSpace(string(out)), err
}

func compose(args ...string) (string, error) {
	return run("docker", append([]string{"compose", "-p", project, "-f", filepath.Join(root, "benchmarks", "compose.yaml")}, args...)...)
}

// password returns the secret of the benchmark databases. The first call creates it.
var password = sync.OnceValue(func() string {
	path := filepath.Join(root, "benchmarks", ".env")
	if _, err := os.Stat(path); os.IsNotExist(err) {
		secret := make([]byte, 24)
		rand.Read(secret)
		if err := os.WriteFile(path, []byte("BENCH_PASSWORD="+hex.EncodeToString(secret)+"\n"), 0o600); err != nil {
			panic(err)
		}
	}
	text, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	return strings.TrimPrefix(strings.TrimSpace(string(text)), "BENCH_PASSWORD=")
})

// preflight refuses to start if anything could disturb the numbers or the machine
// (specification, sections 8.1 and 10). It never stops a container of somebody else.
func preflight() error {
	names, err := run("docker", "ps", "--format", `{{.Names}} ({{.Image}}) {{.Label "com.docker.compose.project"}}`)
	if err != nil {
		return err
	}
	for _, line := range strings.Split(names, "\n") {
		if line != "" && !strings.HasSuffix(line, " "+project) {
			return fmt.Errorf("another container is running: %s", line)
		}
	}
	if err := mainsPower(); err != nil {
		return err
	}
	// The virtual machine returns the memory of a stopped container only after a while.
	for waited := 0; ; waited++ {
		free, err := availableMemory()
		if err != nil {
			return err
		}
		if free >= 8<<30 {
			break
		}
		if waited == 120 {
			return fmt.Errorf("only %d MiB of memory are available, 8192 are needed", free>>20)
		}
		time.Sleep(5 * time.Second)
	}
	disk, err := run("df", "-k", root)
	if err != nil {
		return err
	}
	if fields := strings.Fields(strings.Split(disk, "\n")[1]); mustInt(fields[3]) < 20<<20 {
		return fmt.Errorf("less than 20 GiB of disk are free")
	}
	return nil
}

func mainsPower() error {
	if power, err := run("pmset", "-g", "batt"); err != nil || !strings.Contains(power, "AC Power") {
		return fmt.Errorf("the Mac is not on mains power")
	}
	return nil
}

// availableMemory counts like M1's guard, plus the memory that np-bench itself already has:
// the reserve of 8 GiB is for the container and np-bench together.
func availableMemory() (int64, error) {
	debug.FreeOSMemory()
	own, err := run("ps", "-o", "rss=", "-p", strconv.Itoa(os.Getpid()))
	if err != nil {
		return 0, err
	}
	stats, err := run("vm_stat")
	if err != nil {
		return 0, err
	}
	pages := mustInt(own) * 1024 / int64(os.Getpagesize())
	for _, match := range regexp.MustCompile(`Pages (?:free|inactive|speculative):\s+(\d+)`).FindAllStringSubmatch(stats, -1) {
		pages += mustInt(match[1])
	}
	return pages * int64(os.Getpagesize()), nil
}

// Server is the one running benchmark container.
type Server struct {
	Engine, ID string
	started    time.Time
	mu         sync.Mutex
	samples    int
	own, cache int64 // highest values since the last reset, in bytes
	sampler    *exec.Cmd
}

func startServer(engine string) (*Server, error) {
	password()
	if _, err := compose("stop"); err != nil {
		return nil, err
	}
	if err := preflight(); err != nil {
		return nil, err
	}
	s := &Server{Engine: engine, started: time.Now()}
	return s, s.up()
}

func (s *Server) up() error {
	if _, err := compose("up", "-d", "--wait", s.Engine); err != nil {
		return err
	}
	id, err := compose("ps", "-q", s.Engine)
	if err != nil {
		return err
	}
	s.ID = id
	return s.sample()
}

// Stop also reports whether another container ran in the meantime, the power was unplugged, or
// the kernel killed a process. The numbers are then discarded.
func (s *Server) Stop() error {
	s.stopSampling()
	killed, err1 := s.file("memory.events")
	_, err2 := compose("stop")
	if err := errors.Join(err1, err2); err != nil {
		return err
	}
	if !strings.Contains(killed, "oom_kill 0") {
		return fmt.Errorf("the kernel killed a process for memory: %s", killed)
	}
	return s.alone()
}

func (s *Server) alone() error {
	if err := mainsPower(); err != nil {
		return err
	}
	events, err := run("docker", "events", "--since", s.started.Format(time.RFC3339), "--until", time.Now().Format(time.RFC3339),
		"--filter", "type=container", "--filter", "event=start", "--format", `{{index .Actor.Attributes "name"}}`)
	if err != nil {
		return err
	}
	for _, name := range strings.Fields(events) {
		if !strings.HasPrefix(name, project) {
			return fmt.Errorf("another container started during the measurement: %s", name)
		}
	}
	return nil
}

func (s *Server) Restart() error {
	s.stopSampling()
	if _, err := run("docker", "restart", s.ID); err != nil {
		return err
	}
	return s.up()
}

// Kill ends all processes of the container at once, without a chance to write anything.
func (s *Server) Kill() error {
	s.stopSampling()
	_, err := run("docker", "kill", "--signal", "KILL", s.ID)
	return err
}

func (s *Server) file(name string) (string, error) {
	return run("docker", "exec", s.ID, "cat", "/sys/fs/cgroup/"+name)
}

// sample reads the memory of the container five times a second, in one long docker exec.
// "anon" and "shmem" are the memory of the processes; the rest of "file" is the page cache.
func (s *Server) sample() error {
	s.sampler = exec.Command("docker", "exec", s.ID, "sh", "-c", `while :; do
		while read -r k v; do case $k in anon|file|shmem) printf '%s ' "$v";; esac; done </sys/fs/cgroup/memory.stat
		echo; sleep 0.2; done`)
	out, err := s.sampler.StdoutPipe()
	if err != nil {
		return err
	}
	if err := s.sampler.Start(); err != nil {
		return err
	}
	go func(out io.Reader) {
		for lines := bufio.NewScanner(out); lines.Scan(); {
			var anon, file, shmem int64
			if n, _ := fmt.Sscan(lines.Text(), &anon, &file, &shmem); n == 3 {
				s.mu.Lock()
				s.samples++
				s.own, s.cache = max(s.own, anon+shmem), max(s.cache, file-shmem)
				s.mu.Unlock()
			}
		}
	}(out)
	return nil
}

func (s *Server) stopSampling() {
	if s.sampler != nil {
		s.sampler.Process.Kill()
		s.sampler.Wait()
		s.sampler = nil
	}
}

// Usage is what a block of work cost the container.
type Usage struct {
	WallS         float64 `json:"wall_s"`
	CPUS          float64 `json:"cpu_s"`
	OwnBytes      int64   `json:"own_memory_bytes"`
	CacheBytes    int64   `json:"page_cache_bytes"`
	MemorySamples int     `json:"memory_samples"`
	WrittenBytes  int64   `json:"disk_written_bytes"`
}

func (s *Server) counters() (cpu, written int64, err error) {
	text, err := s.file("cpu.stat")
	if err != nil {
		return 0, 0, err
	}
	for _, line := range strings.Split(text, "\n") {
		if value, ok := strings.CutPrefix(line, "usage_usec "); ok {
			cpu = mustInt(value)
		}
	}
	text, err = s.file("io.stat")
	for _, match := range regexp.MustCompile(`wbytes=(\d+)`).FindAllStringSubmatch(text, -1) {
		written += mustInt(match[1])
	}
	return cpu, written, err
}

func (s *Server) Block(work func() error) (Usage, error) {
	cpu, written, err := s.counters()
	if err != nil {
		return Usage{}, err
	}
	s.mu.Lock()
	s.samples, s.own, s.cache = 0, 0, 0
	s.mu.Unlock()
	started := time.Now()
	if err := work(); err != nil {
		return Usage{}, err
	}
	wall := time.Since(started)
	cpu2, written2, err := s.counters()
	s.mu.Lock()
	defer s.mu.Unlock()
	return Usage{wall.Seconds(), float64(cpu2-cpu) / 1e6, s.own, s.cache, s.samples, written2 - written}, err
}

// Environment describes where the numbers come from.
func (s *Server) Environment() (map[string]any, error) {
	out := map[string]any{}
	text, err := run("docker", "inspect", s.ID)
	if err != nil {
		return nil, err
	}
	var inspect []struct {
		Config     struct{ Image string }
		HostConfig struct {
			NanoCpus, Memory, MemorySwap, ShmSize int64
			PortBindings                          map[string][]struct{ HostIp, HostPort string }
		}
	}
	if err := json.Unmarshal([]byte(text), &inspect); err != nil {
		return nil, err
	}
	out["image"], out["container"] = inspect[0].Config.Image, inspect[0].HostConfig
	for name, command := range map[string][]string{
		"docker": {"docker", "version", "--format", "{{.Server.Version}}"}, "macos": {"sw_vers", "-productVersion"},
		"cpu": {"sysctl", "-n", "machdep.cpu.brand_string"}, "load": {"sysctl", "-n", "vm.loadavg"},
		"vm": {"docker", "info", "--format", "{{.NCPU}} CPUs, {{.MemTotal}} bytes, {{.KernelVersion}}"},
	} {
		if out[name], err = run(command[0], command[1:]...); err != nil {
			return nil, err
		}
	}
	return out, nil
}

// volumeBytes is the size of the database's volume, for the limit of 5 GiB.
func (s *Server) volumeBytes() (int64, error) {
	path := "/var/lib/postgresql"
	if s.Engine == "clickhouse" {
		path = "/var/lib/clickhouse"
	}
	text, err := run("docker", "exec", s.ID, "du", "-sk", path)
	if err != nil {
		return 0, err
	}
	kib, err := strconv.ParseInt(strings.Fields(text)[0], 10, 64)
	if err == nil && kib > 5<<20 {
		err = fmt.Errorf("the volume of %s is larger than 5 GiB", s.Engine)
	}
	return kib << 10, err
}
