package kv

import (
	"os"
	"path/filepath"
	"testing"
)

func TestParseKeepsValueAsIs(t *testing.T) {
	m := Parse([]byte("task=a=b \"c\" $(d)\nlane=one\nlane=two\nnoequals\n=empty\n"))
	if m["task"] != `a=b "c" $(d)` {
		t.Fatalf("task: %q", m["task"])
	}
	if m["lane"] != "one" {
		t.Fatalf("a key twice keeps the first: %q", m["lane"])
	}
	if len(m) != 2 {
		t.Fatalf("keys: %v", m)
	}
}

func TestFormatOrderEmptyAndUnknown(t *testing.T) {
	m := map[string]string{"z": "last", "since": "s", "lane": "one", "for": "", "a": "x\ny\tz"}
	got := string(Format([]string{"lane", "for", "since"}, m))
	want := "lane=one\nsince=s\na=x y z\nz=last\n"
	if got != want {
		t.Fatalf("got %q want %q", got, want)
	}
}

func TestSaveLoad(t *testing.T) {
	dir := t.TempDir()
	p := filepath.Join(dir, "claims", "host-a")
	if err := Save(p, []string{"lane"}, map[string]string{"lane": "one", "for": "a\nb"}); err != nil {
		t.Fatal(err)
	}
	m, err := Load(p)
	if err != nil || m["lane"] != "one" || m["for"] != "a b" {
		t.Fatalf("%v %v", m, err)
	}
	entries, _ := os.ReadDir(filepath.Dir(p))
	if len(entries) != 1 {
		t.Fatalf("a temporary file left: %v", entries)
	}
	if _, ok, err := LoadOrEmpty(filepath.Join(dir, "none")); ok || err != nil {
		t.Fatalf("missing: %v %v", ok, err)
	}
}
