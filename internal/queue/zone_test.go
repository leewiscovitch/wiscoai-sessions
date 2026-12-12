package queue

import (
	"testing"
	"time"
)

func TestClockUsesDisplayZone(t *testing.T) {
	at := time.Date(2026, 12, 12, 4, 8, 0, 0, time.UTC)
	t.Setenv("LANEX_DISPLAY_TZ", "")
	if got := Clock(at); got != "23:08" {
		t.Errorf("default zone: got %s, want 23:08", got)
	}
	t.Setenv("LANEX_DISPLAY_TZ", "UTC")
	if got := Clock(at); got != "04:08" {
		t.Errorf("UTC: got %s, want 04:08", got)
	}
	t.Setenv("LANEX_DISPLAY_TZ", "No/Such")
	if got := Clock(at); got != "04:08" {
		t.Errorf("unknown zone: got %s, want UTC 04:08", got)
	}
}
