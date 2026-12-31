// Package publish writes the input and manifest files without ever replacing an
// existing file.
package publish

import (
	"errors"
	"os"
	"path/filepath"
)

// Errors are fixed text. The os errors underneath contain paths, so they are not
// wrapped into messages that reach the user.
var (
	ErrSamePath = errors.New("both outputs name the same file")
	ErrPrepare  = errors.New("cannot write a temporary file next to an output")
	ErrPublish  = errors.New("cannot publish an output (it may already exist)")
	ErrCleanup  = errors.New("cannot remove a temporary file")
)

// File is one output.
type File struct {
	Path string
	Data []byte
}

// Publish writes both files, the manifest last. Exit 0 is the only sign that the
// pair is complete: this is not one atomic operation, and a kill between the two
// links leaves an input without its manifest.
func Publish(input, manifest File) error {
	return publish(input, manifest, os.Link)
}

// publish takes the link function as a parameter so tests can inject races and
// failures at the exact moment that matters.
func publish(input, manifest File, link func(oldname, newname string) error) (err error) {
	in, err := resolve(input.Path)
	if err != nil {
		return ErrPrepare
	}
	man, err := resolve(manifest.Path)
	if err != nil {
		return ErrPrepare
	}
	if in == man {
		return ErrSamePath
	}

	var temps []string
	defer func() {
		for _, t := range temps {
			if os.Remove(t) != nil && err == nil {
				err = ErrCleanup
			}
		}
	}()
	inTemp, err := writeTemp(in, input.Data)
	if err != nil {
		return ErrPrepare
	}
	temps = append(temps, inTemp)
	manTemp, err := writeTemp(man, manifest.Data)
	if err != nil {
		return ErrPrepare
	}
	temps = append(temps, manTemp)

	// os.Link fails if the target exists, even if it appeared a moment ago.
	// os.Rename would silently replace it.
	if link(inTemp, in) != nil {
		return ErrPublish
	}
	if link(manTemp, man) != nil {
		// Runs before the deferred removal, while inTemp still proves ownership.
		removeIfSame(in, inTemp)
		return ErrPublish
	}
	return nil
}

// resolve returns the real parent folder plus the file name, so that relative,
// absolute and symlinked spellings of one file compare equal. The target itself
// is not followed: a symlink there is an existing file.
//
// The path must reach EvalSymlinks as it was typed. filepath.Abs, Dir and Join
// first remove "link/.." as text, but the operating system follows the link and
// then goes up, which can be a different folder.
func resolve(path string) (string, error) {
	dir, name := filepath.Split(path)
	if name == "" || name == "." || name == ".." {
		return "", os.ErrInvalid
	}
	if !filepath.IsAbs(dir) {
		wd, err := os.Getwd()
		if err != nil {
			return "", err
		}
		dir = wd + string(filepath.Separator) + dir
	}
	dir, err := filepath.EvalSymlinks(dir)
	if err != nil {
		return "", err
	}
	return filepath.Join(dir, name), nil
}

// writeTemp creates a new file next to target; CreateTemp uses O_EXCL.
func writeTemp(target string, data []byte) (string, error) {
	f, err := os.CreateTemp(filepath.Dir(target), ".np-gen-*")
	if err != nil {
		return "", err
	}
	_, werr := f.Write(data)
	cerr := f.Close() // a full disk can show up only here
	if err := errors.Join(werr, cerr); err != nil {
		os.Remove(f.Name())
		return "", err
	}
	return f.Name(), nil
}

// removeIfSame deletes target only while it is still the file we linked. If
// another process has replaced it, that file is not ours to delete.
//
// Known limit: the check and the removal are two steps, and the system has no
// call that does both. A file that takes the name between them is removed too.
func removeIfSame(target, temp string) {
	a, aerr := os.Lstat(target)
	b, berr := os.Lstat(temp)
	if aerr == nil && berr == nil && os.SameFile(a, b) {
		os.Remove(target)
	}
}
