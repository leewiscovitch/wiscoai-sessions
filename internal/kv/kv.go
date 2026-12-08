// Package kv reads and writes the board's records: files of key=value lines (format.md, "The rules for every
// file"). The key is up to the first "=", the value everything after it as it is; an empty value is left out; the
// known keys are written in the order given, any other key after them, sorted.
package kv

import (
	"bytes"
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// Clean turns every newline, carriage return and tab of a text into one space: a value never holds a newline.
func Clean(s string) string {
	return strings.Map(func(r rune) rune {
		switch r {
		case '\n', '\r', '\t':
			return ' '
		}
		return r
	}, s)
}

// Parse reads key=value lines; a line without "=" is skipped, a key given twice keeps its first value.
func Parse(data []byte) map[string]string {
	m := map[string]string{}
	for _, line := range strings.Split(string(data), "\n") {
		k, v, ok := strings.Cut(line, "=")
		if !ok || k == "" {
			continue
		}
		if _, seen := m[k]; !seen {
			m[k] = v
		}
	}
	return m
}

// Load reads a record. A missing file is an error that errors.Is(err, fs.ErrNotExist) finds.
func Load(path string) (map[string]string, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	return Parse(data), nil
}

// LoadOrEmpty reads a record; a missing file reads as empty (ok false).
func LoadOrEmpty(path string) (m map[string]string, ok bool, err error) {
	m, err = Load(path)
	if errors.Is(err, fs.ErrNotExist) {
		return map[string]string{}, false, nil
	}
	return m, err == nil, err
}

// Format writes the record's text: keys in the order given, then the others sorted; empty values left out.
func Format(keys []string, m map[string]string) []byte {
	var b bytes.Buffer
	done := map[string]bool{}
	put := func(k string) {
		if done[k] {
			return
		}
		done[k] = true
		v := Clean(m[k])
		if v == "" {
			return
		}
		b.WriteString(k)
		b.WriteByte('=')
		b.WriteString(v)
		b.WriteByte('\n')
	}
	for _, k := range keys {
		put(k)
	}
	var rest []string
	for k := range m {
		if !done[k] {
			rest = append(rest, k)
		}
	}
	sort.Strings(rest)
	for _, k := range rest {
		put(k)
	}
	return b.Bytes()
}

// Save writes the record atomically (a temporary file beside it, renamed), making its folder.
func Save(path string, keys []string, m map[string]string) error {
	dir := filepath.Dir(path)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	f, err := os.CreateTemp(dir, ".new-*")
	if err != nil {
		return err
	}
	if _, err := f.Write(Format(keys, m)); err != nil {
		f.Close()
		os.Remove(f.Name())
		return err
	}
	if err := f.Close(); err != nil {
		os.Remove(f.Name())
		return err
	}
	if err := os.Chmod(f.Name(), 0o644); err != nil {
		os.Remove(f.Name())
		return err
	}
	return os.Rename(f.Name(), path)
}
