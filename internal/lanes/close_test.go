package lanes

import "testing"

func TestGlobAll(t *testing.T) {
	cases := []struct {
		pat, s string
		want   bool
	}{
		{"conf.local", "conf.local", true},
		{"cache/", "cache/", true},
		{"cache/*", "cache/a/b", true},
		{"*.pyc", "a/b/c.pyc", true},
		{"?.env", "a.env", true},
		{".env", "x.env", false},
		{"cache/", "cache/y", false},
	}
	for _, c := range cases {
		if got := globAll(c.pat, c.s); got != c.want {
			t.Errorf("globAll(%q, %q) = %v", c.pat, c.s, got)
		}
	}
}
