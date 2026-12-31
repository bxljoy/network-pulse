package publish

import (
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func files(dir string) (File, File) {
	return File{filepath.Join(dir, "in"), []byte("input")}, File{filepath.Join(dir, "man"), []byte("manifest")}
}

func write(t *testing.T, path, text string) {
	t.Helper()
	if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
		t.Fatal(err)
	}
}

// expect checks the folder's complete content, so a leftover temporary fails too.
func expect(t *testing.T, dir string, want map[string]string) {
	t.Helper()
	entries, err := os.ReadDir(dir)
	if err != nil {
		t.Fatal(err)
	}
	if len(entries) != len(want) {
		t.Errorf("folder holds %v, want %v", entries, want)
	}
	for name, text := range want {
		if b, err := os.ReadFile(filepath.Join(dir, name)); err != nil || string(b) != text {
			t.Errorf("%s: %q, %v; want %q", name, b, err, text)
		}
	}
}

func TestPublishBoth(t *testing.T) {
	dir := t.TempDir()
	in, man := files(dir)
	if err := Publish(in, man); err != nil {
		t.Fatal(err)
	}
	expect(t, dir, map[string]string{"in": "input", "man": "manifest"})
}

func TestExistingTargetIsKept(t *testing.T) {
	for _, name := range []string{"in", "man"} {
		dir := t.TempDir()
		in, man := files(dir)
		write(t, filepath.Join(dir, name), "old")
		if err := Publish(in, man); !errors.Is(err, ErrPublish) {
			t.Errorf("%s: got %v", name, err)
		}
		expect(t, dir, map[string]string{name: "old"})
	}
}

// The target appears after every check has passed, just before the link.
func TestTargetCreatedDuringPublish(t *testing.T) {
	for _, name := range []string{"in", "man"} {
		dir := t.TempDir()
		in, man := files(dir)
		race := func(from, to string) error {
			if filepath.Base(to) == name {
				write(t, to, "racer")
			}
			return os.Link(from, to)
		}
		if err := publish(in, man, race); !errors.Is(err, ErrPublish) {
			t.Errorf("%s: got %v", name, err)
		}
		expect(t, dir, map[string]string{name: "racer"})
	}
}

func TestSecondPublishFails(t *testing.T) {
	dir := t.TempDir()
	in, man := files(dir)
	fail := func(from, to string) error {
		if filepath.Base(to) == "man" {
			return errors.New("injected")
		}
		return os.Link(from, to)
	}
	if err := publish(in, man, fail); !errors.Is(err, ErrPublish) {
		t.Errorf("got %v", err)
	}
	expect(t, dir, nil)
}

func TestReplacedFirstTargetIsKept(t *testing.T) {
	dir := t.TempDir()
	in, man := files(dir)
	replace := func(from, to string) error {
		if filepath.Base(to) == "man" {
			other := filepath.Join(dir, "in")
			if err := os.Remove(other); err != nil {
				t.Fatal(err)
			}
			write(t, other, "someone else")
			return errors.New("injected")
		}
		return os.Link(from, to)
	}
	if err := publish(in, man, replace); !errors.Is(err, ErrPublish) {
		t.Errorf("got %v", err)
	}
	expect(t, dir, map[string]string{"in": "someone else"})
}

func TestAliasesAreRejected(t *testing.T) {
	dir := t.TempDir()
	real := filepath.Join(dir, "real")
	if err := os.Mkdir(real, 0o700); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink(real, filepath.Join(dir, "alias")); err != nil {
		t.Fatal(err)
	}
	t.Chdir(real)
	path := filepath.Join(real, "f")
	for name, other := range map[string]string{
		"equal":            path,
		"relative":         "f",
		"dot segments":     real + "/../real/f",
		"symlinked parent": filepath.Join(dir, "alias", "f"),
	} {
		if err := Publish(File{path, []byte("a")}, File{other, []byte("b")}); !errors.Is(err, ErrSamePath) {
			t.Errorf("%s: got %v", name, err)
		}
	}
	expect(t, real, nil)
}

func TestMissingFolder(t *testing.T) {
	dir := t.TempDir()
	in, _ := files(dir)
	if err := Publish(in, File{filepath.Join(dir, "none", "man"), nil}); !errors.Is(err, ErrPrepare) {
		t.Errorf("got %v", err)
	}
	expect(t, dir, nil)
}
