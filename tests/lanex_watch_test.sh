#!/usr/bin/env bash
# Tests bin/lanex-watch against a fake `lanex` on the PATH (no real board): LEFT (running to stopped, waiting
# straight to stopped, gone), WAITING with its note, DEADLINE, usage errors, and PENDING, QUIET, FULL (fake
# conversation files and a fake /proc through the script's two seams).
# Usage: tests/lanex_watch_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
watch="$PWD/bin/lanex-watch"
fail=0
miss() { echo "MISS: $*"; fail=1; }
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/bin" "$dir/lanes"
cat > "$dir/bin/lanex" <<'F'
#!/usr/bin/env bash
# fake: lanes are files $FAKE/lanes/<lane> holding "<state> <since> <worktree> <note>"
if [ "${1:-}" = show ]; then
  read -r s si w n < "$FAKE/lanes/$2" || exit 1
  echo "worktree=$w"; echo "state=$s"; echo "note=$n"; echo "since=$si"
else
  echo "LANE STATE"
  for f in "$FAKE"/lanes/*; do [ -e "$f" ] && echo "$(basename "$f") x"; done
  echo "free: a"
fi
F
chmod +x "$dir/bin/lanex"
export FAKE=$dir PATH="$dir/bin:$PATH"
now_iso() { date -u -d "${1:-0} minutes ago" +%FT%TZ; }
# set_lane <lane> <state> [<note> [<minutes since> [<worktree>]]]
set_lane() { echo "$2 $(now_iso "${4:-0}") ${5:-/w/r-$1} ${3:-x}" > "$dir/lanes/$1"; }
# run <after-seconds> <lane> <new content or ->: changes the board a moment after the watch starts
run() {
  ( sleep 1; if [ "$3" = - ]; then rm -f "$dir/lanes/$2"; else echo "$3" > "$dir/lanes/$2"; fi ) &
  out=$(timeout 30 "$watch" --interval 1 --deadline "$1")
  wait
}
rm -f "$dir"/lanes/*
set_lane a running; set_lane b waiting
run 10 a "stopped 2026-01-01T00:00:00Z /w/r-a next task"
[ "$out" = "LEFT a: running -> stopped" ] || miss "running to stopped: '$out'"
set_lane a running
run 10 b "stopped 2026-01-01T00:00:00Z /w/r-b x"
[ "$out" = "LEFT b: waiting -> stopped" ] || miss "waiting to stopped: '$out'"
set_lane b waiting
run 10 a -
[ "$out" = "LEFT a: running -> gone" ] || miss "gone: '$out'"
set_lane a running
run 10 a "waiting 2026-01-01T00:00:00Z /w/r-a is it ok?"
[ "$out" = "WAITING a: is it ok?" ] || miss "newly waiting: '$out'"
set_lane a running
out=$(timeout 30 "$watch" --interval 1 --deadline 2)
[ "$out" = DEADLINE ] || miss "deadline: '$out' (b waiting at the start must not be reported)"
# ---- PENDING, QUIET, FULL
export LANEX_WATCH_TRANSCRIPTS=$dir/tr LANEX_WATCH_PROC=$dir/proc
mkdir -p "$dir/tr/p" "$dir/proc"
quick() { timeout 30 "$watch" --interval 1 --deadline 2 "$@"; }
rm -f "$dir"/lanes/*
set_lane a open starting 4
out=$(quick); [ "$out" = "PENDING a: 4 min" ] || miss "pending: '$out'"
set_lane a open starting 1
out=$(quick); [ "$out" = DEADLINE ] || miss "pending too young: '$out'"
set_lane a open "no place: told the owner" 4
out=$(quick); [ "$out" = DEADLINE ] || miss "pending with another note: '$out'"
set_lane a open starting 4
out=$(quick --pending 600); [ "$out" = DEADLINE ] || miss "--pending 600: '$out'"
# a conversation file: transcript <name> <cwd> <minutes ago>
transcript() {
  printf '{"type":"x","cwd":"/elsewhere"}\n{"type":"y","cwd":"%s"}\n' "$2" > "$dir/tr/p/$1.jsonl"
  touch -d "$3 minutes ago" "$dir/tr/p/$1.jsonl"
}
set_lane a running x 90 /w/r-a
transcript s1 /w/r-a/sub 31
out=$(quick); [ "$out" = "QUIET a: 31 min" ] || miss "quiet: '$out'"
transcript s1 /w/r-a/sub 1
out=$(quick); [ "$out" = DEADLINE ] || miss "quiet but fresh: '$out'"
transcript s1 /w/r-a/sub 40; transcript s2 /w/r-a 1
out=$(quick); [ "$out" = DEADLINE ] || miss "two files, newer fresh: '$out'"
rm -f "$dir"/tr/p/*; transcript s3 /w/r-ab 50
set_lane a running x 40 /w/r-a
out=$(quick); [ "$out" = "QUIET a: 40 min" ] || miss "no file, since stands in: '$out'"
set_lane a running x 0 /w/r-a
out=$(quick); [ "$out" = DEADLINE ] || miss "no file, young lane: '$out'"
rm -f "$dir"/tr/p/*
set_lane a running x 0 /w/r-a
# a fake /proc: proc <n> <words...>
proc() { local n=$1; shift; mkdir -p "$dir/proc/$n"; printf '%s\0' "$@" > "$dir/proc/$n/cmdline"; }
proc 100 claude remote-control --capacity 8
for i in 1 2 3 4 5; do proc "20$i" claude --sdk-url x --session-id "y$i"; done
proc 300 bash -c "sleep 1"
( sleep 1; proc 206 claude --sdk-url x --session-id y6 ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4); wait
[ "$out" = "FULL: 6 of 8 places" ] || miss "full: '$out'"
rm -rf "$dir/proc/206"
( sleep 1; proc 206 claude --sdk-url x --session-id y6 ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4 --spare 1); wait
[ "$out" = DEADLINE ] || miss "--spare 1 at six: '$out'"
out=$(quick); [ "$out" = DEADLINE ] || miss "already full at the start: '$out'"
rm -rf "$dir/proc/100"
( sleep 1; proc 207 claude --sdk-url x --session-id y7 ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4); wait
[ "$out" = DEADLINE ] || miss "no server: '$out'"
proc 100 claude remote-control
out=$(quick); [ "$out" = DEADLINE ] || miss "no --capacity: '$out'"
rm -rf "$dir"/proc/*
unset LANEX_WATCH_TRANSCRIPTS LANEX_WATCH_PROC
"$watch" --pending x 2> /dev/null; [ $? -eq 2 ] || miss "bad --pending exit"
"$watch" --bogus 2> /dev/null; [ $? -eq 2 ] || miss "usage exit"
"$watch" --deadline x 2> /dev/null; [ $? -eq 2 ] || miss "bad number exit"
exit $fail
