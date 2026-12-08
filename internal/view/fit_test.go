package view

import "testing"

func TestCut(t *testing.T) {
	if got := Cut("abcdef", 4); got != "abc…" {
		t.Fatalf("Cut: %q", got)
	}
	if got := Cut("abc", 4); got != "abc" {
		t.Fatalf("Cut, fits: %q", got)
	}
	if got := Cut("abc", 0); got != "" {
		t.Fatalf("Cut 0: %q", got)
	}
}

// cut_multibyte: two-cell characters are never cut in half; the result is never wider than asked
func TestCutMultibyte(t *testing.T) {
	s := "日本語のテキスト"
	for n := 1; n <= 17; n++ {
		got := Cut(s, n)
		if Width(got) > n {
			t.Fatalf("Cut(%q, %d) = %q, %d cells", s, n, got, Width(got))
		}
		for _, r := range got {
			if r == '�' {
				t.Fatalf("a broken character in %q", got)
			}
		}
	}
	if got := Cut(s, 6); got != "日本…" {
		t.Fatalf("Cut(6) = %q", got)
	}
	if got := Cut("été", 3); got != "été" {
		t.Fatalf("combining marks take no cell: %q", got)
	}
}

func TestFit(t *testing.T) {
	cols := []Col{{Natural: 7, Cap: 16, Min: 5}, {Natural: 7, Min: 4}, {Natural: 3, Min: 3}, {Natural: 6, Min: 3},
		{Natural: 30, Cap: 24, Min: 3}, {Natural: 50}}
	w := Fit(cols, 80)
	if w[4] != 24 || w[5] != 80-(7+7+3+6+24)-10 {
		t.Fatalf("80: %v", w)
	}
	w = Fit(cols, 40)
	sum := 10
	for _, x := range w {
		sum += x
	}
	if sum > 40 || w[5] < LastMin {
		t.Fatalf("40: %v (%d)", w, sum)
	}
	w = Fit([]Col{{Natural: 70}, {Natural: 5}}, 50)
	if w[1] != LastMin {
		t.Fatalf("the last never under LastMin: %v", w)
	}
}
