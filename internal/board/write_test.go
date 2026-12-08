package board

import "testing"

func TestRejected(t *testing.T) {
	cases := map[string]bool{
		"To x\n!\tHEAD:refs/heads/main\t[rejected] (fetch first)\nDone":                        true,
		"To x\n!\tHEAD:refs/heads/main\t[rejected] (non-fast-forward)\nDone":                   true,
		"To x\n!\tHEAD:refs/heads/main\t[remote rejected] (incorrect old value provided)\n":    true,
		"To x\n!\tHEAD:refs/heads/main\t[remote rejected] (cannot lock ref 'refs/heads/main')": true,
		"To x\n!\tHEAD:refs/heads/main\t[remote rejected] (pre-receive hook declined)\nDone":   false,
		"": false,
		"To x\n \tHEAD:refs/heads/main\t1111..2222\nDone": false,
	}
	for out, want := range cases {
		if got := rejected(out); got != want {
			t.Errorf("rejected(%q) = %v, want %v", out, got, want)
		}
	}
}
