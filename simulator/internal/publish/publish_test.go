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

// Audit finding D-08. ".." after a symlink means the parent of the folder it points to,
// as it does for the operating system, and not the folder that holds the symlink.
func TestParentOfSymlink(t *testing.T) {
	dir := t.TempDir()
	here, there := filepath.Join(dir, "here"), filepath.Join(dir, "there")
	if err := errors.Join(os.Mkdir(here, 0o700), os.MkdirAll(filepath.Join(there, "nest"), 0o700)); err != nil {
		t.Fatal(err)
	}
	link := filepath.Join(here, "link")
	if err := os.Symlink(filepath.Join(there, "nest"), link); err != nil {
		t.Fatal(err)
	}
	in, man := File{link + "/../in", []byte("input")}, File{link + "/../man", []byte("manifest")}
	if err := Publish(in, man); err != nil {
		t.Fatal(err)
	}
	if entries, err := os.ReadDir(here); err != nil || len(entries) != 1 {
		t.Errorf("files beside the symlink: %v, %v", entries, err)
	}
	for _, f := range []File{in, man} {
		if b, err := os.ReadFile(f.Path); err != nil || string(b) != string(f.Data) {
			t.Errorf("%s: %q, %v", f.Path, b, err)
		}
	}
	// Two spellings of one file.
	if err := Publish(File{link + "/../x", nil}, File{filepath.Join(there, "x"), nil}); !errors.Is(err, ErrSamePath) {
		t.Errorf("alias: got %v", err)
	}
	// The working folder itself was entered through the symlink.
	t.Chdir(link)
	if err := Publish(File{"../in2", []byte("input")}, File{"man2", []byte("manifest")}); err != nil {
		t.Fatal(err)
	}
	for _, path := range []string{filepath.Join(there, "in2"), filepath.Join(there, "nest", "man2")} {
		if _, err := os.Stat(path); err != nil {
			t.Error(err)
		}
	}
}

func TestPathWithoutFileName(t *testing.T) {
	dir := t.TempDir()
	for _, path := range []string{"", ".", "..", "/", dir + "/", dir + "/x/", dir + "/.."} {
		if err := Publish(File{path, nil}, File{filepath.Join(dir, "man"), nil}); !errors.Is(err, ErrPrepare) {
			t.Errorf("%q: got %v", path, err)
		}
	}
	expect(t, dir, nil)
}

func TestMissingFolder(t *testing.T) {
	dir := t.TempDir()
	in, _ := files(dir)
	if err := Publish(in, File{filepath.Join(dir, "none", "man"), nil}); !errors.Is(err, ErrPrepare) {
		t.Errorf("got %v", err)
	}
	expect(t, dir, nil)
}
