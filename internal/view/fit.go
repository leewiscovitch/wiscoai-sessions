// Package view prints the board (commands.md, "The board"): fitted to a width, cut by display cells and never
// inside a character, --wide, --json.
package view

import (
	"sort"
	"strings"
	"unicode"
)

// RuneWidth is the cells a character takes on a terminal: 0 for marks that combine, 2 for East Asian wide and
// full-width characters and most emoji, else 1. A small table of the standard library's own: no library.
func RuneWidth(r rune) int {
	switch {
	case r == 0, unicode.Is(unicode.Mn, r), unicode.Is(unicode.Me, r), unicode.Is(unicode.Cf, r):
		return 0
	case r < 0x1100:
		return 1
	case r <= 0x115F, // Hangul Jamo
		r >= 0x2E80 && r <= 0xA4CF && r != 0x303F, // CJK ... Yi
		r >= 0xAC00 && r <= 0xD7A3,                // Hangul syllables
		r >= 0xF900 && r <= 0xFAFF,                // CJK compatibility
		r >= 0xFE30 && r <= 0xFE4F,                // CJK compatibility forms
		r >= 0xFF00 && r <= 0xFF60,                // full-width forms
		r >= 0xFFE0 && r <= 0xFFE6,
		r >= 0x1F300 && r <= 0x1F64F, // pictographs, emoticons
		r >= 0x1F900 && r <= 0x1F9FF,
		r >= 0x20000 && r <= 0x3FFFD:
		return 2
	}
	return 1
}

// Width is the cells a text takes.
func Width(s string) int {
	n := 0
	for _, r := range s {
		n += RuneWidth(r)
	}
	return n
}

// Cut fits a text into n cells: as it is when it fits, else as many whole characters as leave one cell, then "…".
func Cut(s string, n int) string {
	if Width(s) <= n {
		return s
	}
	if n <= 0 {
		return ""
	}
	var b strings.Builder
	used := 0
	for _, r := range s {
		w := RuneWidth(r)
		if used+w > n-1 {
			break
		}
		b.WriteRune(r)
		used += w
	}
	b.WriteString("…")
	return b.String()
}

// Pad fills a text with spaces to n cells (a wider one is left as it is).
func Pad(s string, n int) string {
	if w := Width(s); w < n {
		return s + strings.Repeat(" ", n-w)
	}
	return s
}

// Col is a column to fit: the widest of its values (its header too), its cap (0: none), the least it is cut to,
// and when it is cut: the highest Cut first (equal: the one listed last first).
type Col struct {
	Natural, Cap, Min, Cut int
}

// Gap is the spaces between two columns.
const Gap = 2

// LastMin is the least the last column gets.
const LastMin = 10

// Fit gives each column its width for a line of width cells: each its natural width up to its cap, the last what
// is left (never less than LastMin); when that is too little, the others are cut in their Cut order down to their
// Min, until the last has LastMin.
func Fit(cols []Col, width int) []int {
	n := len(cols)
	w := make([]int, n)
	if n == 0 {
		return w
	}
	used := Gap * (n - 1)
	for i := 0; i < n-1; i++ {
		w[i] = cols[i].Natural
		if cols[i].Cap > 0 && w[i] > cols[i].Cap {
			w[i] = cols[i].Cap
		}
		used += w[i]
	}
	idx := make([]int, 0, n-1)
	for i := n - 2; i >= 0; i-- {
		idx = append(idx, i)
	}
	sort.SliceStable(idx, func(a, b int) bool { return cols[idx[a]].Cut > cols[idx[b]].Cut })
	for _, i := range idx {
		if width-used >= LastMin {
			break
		}
		give := min(w[i]-cols[i].Min, LastMin-(width-used))
		if give > 0 {
			w[i] -= give
			used -= give
		}
	}
	w[n-1] = max(width-used, LastMin)
	return w
}
