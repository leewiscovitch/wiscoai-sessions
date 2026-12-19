#!/usr/bin/env bash
# Tests bin/lanex-watch against a fake `lanex` on the PATH (no real board): LEFT (running to stopped, waiting
# straight to stopped, gone), WAITING with its note, DEADLINE, usage errors, --once with its state file, and PENDING, QUIET, FULL (fake
# conversation files and a fake /proc through the script's two seams), a failed `lanex` as no change, --carry, --log,
# a WAITING told once for a lane new to the carry, a QUIET told once (--carry, --quiet-remind) and quiet_until=.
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
# fake: lanes are files $FAKE/lanes/<lane> holding "<state> <since> <worktree> <note>"; $FAKE/qu-<lane>, when
# there, is its quiet_until=
if [ "${1:-}" = show ]; then
  [ -e "$FAKE/fail-$2" ] && exit 1
  read -r s si w n < "$FAKE/lanes/$2" || exit 1
  echo "worktree=$w"; echo "state=$s"; echo "note=$n"; echo "since=$si"
  if [ -e "$FAKE/qu-$2" ]; then echo "quiet_until=$(cat "$FAKE/qu-$2")"; fi
else
  [ -e "$FAKE/fail-list" ] && exit 1
  echo "LANE STATE"
  for f in "$FAKE"/lanes/*; do [ -e "$f" ] && echo "$(basename "$f") x"; done
  echo "free: a"
fi
F
chmod +x "$dir/bin/lanex"
cat > "$dir/bin/lanex-msg" <<'F'
#!/usr/bin/env bash
# fake: with no $FAKE/msg folder, no box (exit 3); `list <lane> --unread` prints $FAKE/msg/list-<lane>, `status`
# prints $FAKE/msg/status; $FAKE/msg/rc, when there, is the exit code of every call
[ -d "$FAKE/msg" ] || { echo "lanex msg: no box here" >&2; exit 3; }
echo "$*" >> "$FAKE/msg/calls"
case ${1:-} in
  list) [ "${3:-}" = --unread ] && cat "$FAKE/msg/list-$2" 2> /dev/null ;;
  status) cat "$FAKE/msg/status" 2> /dev/null ;;
esac
[ -e "$FAKE/msg/rc" ] && exit "$(cat "$FAKE/msg/rc")"
exit 0
F
chmod +x "$dir/bin/lanex-msg"
export FAKE=$dir PATH="$dir/bin:$PATH"
export LANEX_WATCH_TRANSCRIPTS=$dir/tr LANEX_WATCH_PROC=$dir/proc
mkdir -p "$dir/tr/p" "$dir/proc"
now_iso() { date -u -d "${1:-0} minutes ago" +%FT%TZ; }
# set_lane <lane> <state> [<note> [<minutes since> [<worktree>]]]
set_lane() { echo "$2 $(now_iso "${4:-0}") ${5:-/w/r-$1} ${3:-x}" > "$dir/lanes/$1"; }
# run <deadline> <lane> <new content or -> [<flags>]: changes the board a moment after the watch starts
run() {
  ( sleep 1; if [ "$3" = - ]; then rm -f "$dir/lanes/$2"; else echo "$3" > "$dir/lanes/$2"; fi ) &
  local d=$1
  shift 3
  out=$(timeout 30 "$watch" --interval 1 --deadline "$d" "$@")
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
# two servers on one host, each under tmux and bash -c wrappers carrying the same words; sessions by PPid in status
status() { printf 'Name:\tx\nPPid:\t%s\n' "$2" > "$dir/proc/$1/status"; }
proc 90 tmux new-session -d "claude remote-control --name other --capacity 4"
proc 91 bash -c "while true; do claude remote-control --name other --capacity 4; done"
proc 92 tmux new-session -d "claude remote-control --name own --capacity 12"
proc 93 bash -c "while true; do claude remote-control --name own --capacity 12; done"
proc 100 /usr/bin/claude remote-control --name other --capacity 4
proc 101 claude remote-control --name own --capacity 12
for i in 1 2 3; do proc "20$i" claude --sdk-url x --session-id "o$i"; status "20$i" 100; done
for i in 4 5 6 7 8 9 10 11 12 13; do proc "2$i" claude --sdk-url x --session-id "w$i"; status "2$i" 101; done
out=$(timeout 30 "$watch" --once --state "$dir/st2" --server own 2>&1; rm -f "$dir/st2"); [ "$out" = "FULL: 10 of 12 places" ] || miss "two servers, own: '$out'"
out=$(timeout 30 "$watch" --once --state "$dir/st2" --server other 2>&1; rm -f "$dir/st2"); [ "$out" = "FULL: 3 of 4 places" ] || miss "two servers, other: '$out'"
out=$(timeout 30 "$watch" --once --state "$dir/st2" --server none 2>&1; rm -f "$dir/st2"); [ -z "$out" ] || miss "two servers, none named so: '$out'"
rm -rf "$dir"/proc/*
# one server, any name: unchanged
proc 100 claude remote-control --name elsewhere --capacity 3
proc 201 claude --sdk-url x --session-id a; proc 202 claude --sdk-url x --session-id b
out=$(timeout 30 "$watch" --once --state "$dir/st2" 2>&1; rm -f "$dir/st2"); [ "$out" = "FULL: 2 of 3 places" ] || miss "one server, other name: '$out'"
rm -rf "$dir"/proc/*
# ---- QUIET reads the right conversation file (the fault of 2026-12-09: 218 min for a lane 30 min old)
# tline <name> <cwd> <minutes ago>: appends a line as the session program writes it, with its time
tline() { printf '{"type":"y","cwd":"%s","timestamp":"%s"}\n' "$2" "$(date -u -d "$3 minutes ago" +%FT%T.000Z)" >> "$dir/tr/p/$1.jsonl"; }
rm -f "$dir"/tr/p/* "$dir"/lanes/*
set_lane a running x 35 /w/r-a
transcript old /w/r-a 218
tline new /w/r-a 34; tline new /w/r-a 10; tline new /w/main 3; tline new /w/main 1
out=$(quick); [ "$out" = DEADLINE ] || miss "the session's last lines name the main checkout (its merge): '$out'"
rm -f "$dir/tr/p/new.jsonl"
out=$(quick); [ "$out" = "QUIET a: 35 min" ] || miss "an earlier session's file, older than since: '$out'"
set_lane a running x 5 /w/r-a
out=$(quick); [ "$out" = DEADLINE ] || miss "an earlier session's file and a young lane: '$out'"
rm -f "$dir"/tr/p/*
set_lane a running x 40 /w/r-a
tline other /w/r-a 60; tline other /w/elsewhere 1
out=$(quick); [ "$out" = "QUIET a: 40 min" ] || miss "another session that was in the worktree before since: '$out'"
rm -f "$dir"/tr/p/*
# ---- a failed lanex is no change
rm -f "$dir"/lanes/*
set_lane a running; set_lane b running
( sleep 1; touch "$dir/fail-a" ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4); wait
[ "$out" = DEADLINE ] || miss "a failed show: '$out'"
rm -f "$dir/fail-a"
( sleep 1; touch "$dir/fail-list" ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4); wait
[ "$out" = DEADLINE ] || miss "a failed board: '$out'"
rm -f "$dir/fail-list"
# ---- --carry: what the last watcher saw, so a lane that left while none ran is reported
cy=$dir/carry; rm -f "$cy"
rm -f "$dir"/lanes/*
set_lane a running; set_lane b running; set_lane c running
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, first run: '$out'"
[ "$(cat "$cy")" = "$(printf 'a running\nb running\nc running')" ] || miss "carry, the file: '$(cat "$cy" 2>&1)'"
set_lane a stopped; rm -f "$dir/lanes/c"; set_lane b waiting "is it ok?"
set_lane d running
out=$(quick --carry "$cy"); [ "$out" = "LEFT a: running -> stopped" ] || miss "carry, left while no watcher ran: '$out'"
[ "$(cat "$cy")" = "$(printf 'b running\nc running\nd running')" ] || miss "carry, after a line (a gone, d new): '$(cat "$cy" 2>&1)'"
rm -f "$dir/lanes/d"
out=$(quick --carry "$cy"); [ "$out" = "LEFT c: running -> gone" ] || miss "carry, a new lane that left at once: '$out'"
out=$(quick --carry "$cy"); [ "$out" = "LEFT d: running -> gone" ] || miss "carry, the third one: '$out'"
out=$(quick --carry "$cy"); [ "$out" = "WAITING b: is it ok?" ] || miss "carry, waiting while no watcher ran: '$out'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, all told: '$out'"
out=$(quick --carry "$dir/nodir/carry"); [ "$out" = DEADLINE ] || miss "carry, unwritable: '$out'"
# ---- --log: every round, to read a miss afterwards
lg=$dir/log; rm -f "$lg" "$dir"/lanes/*
set_lane a running; set_lane b running
run 10 a "stopped 2026-01-01T00:00:00Z /w/r-a done" --log "$lg"
[ "$out" = "LEFT a: running -> stopped" ] || miss "log, the line: '$out'"
grep -q '^20[0-9T:-]*Z [0-9]* start ' "$lg" || miss "log, no start line: $(cat "$lg" 2>&1)"
grep -q ' round 1: a=running b=running' "$lg" || miss "log, no first round: $(cat "$lg" 2>&1)"
grep -q ' round [0-9]*: a=stopped b=running' "$lg" || miss "log, no round with the change"
grep -q ' printed: LEFT a: running -> stopped$' "$lg" || miss "log, the printed line"
rm -f "$lg"; touch "$dir/fail-b"
LANEX_WATCH_LOG=$lg quick > /dev/null
grep -q 'lanex show b failed' "$lg" || miss "log by the environment, a failed show: $(cat "$lg" 2>&1)"
rm -f "$dir/fail-b" "$lg"
# ---- --once
st=$dir/state; rm -f "$st"
once() { timeout 30 "$watch" --once --state "$st" "$@"; }
rm -f "$dir"/lanes/*
set_lane a open starting 4; set_lane b running x 90 /w/r-b
transcript sb /w/r-b 50
out=$(once --pending 180 --quiet 1800); rc=$?
[ "$out" = "$(printf 'PENDING a: 4 min\nQUIET b: 50 min')" ] && [ $rc -eq 0 ] || miss "once, both lines: '$out' rc=$rc"
out=$(once); [ -z "$out" ] || miss "once, second round: '$out'"
set_lane a running x 0 /w/r-a; transcript sa /w/r-a 1
out=$(once); [ "$out" = "CLEAR PENDING a:" ] || miss "once, clear pending: '$out'"
set_lane a waiting "is it ok?"
out=$(once); [ "$out" = "WAITING a: is it ok?" ] || miss "once, waiting: '$out'"
out=$(once); [ -z "$out" ] || miss "once, waiting again: '$out'"
set_lane a stopped "done"
out=$(once); [ "$out" = "CLEAR WAITING a:" ] || miss "once, clear waiting: '$out'"
rm -f "$dir"/lanes/* "$st"
proc 100 claude remote-control --capacity 8
for i in 1 2 3 4 5 6; do proc "20$i" claude --sdk-url x --session-id "y$i"; done
out=$(once); [ "$out" = "FULL: 6 of 8 places" ] || miss "once, full at the start: '$out'"
out=$(once); [ -z "$out" ] || miss "once, full again: '$out'"
proc 207 claude --sdk-url x --session-id y7
out=$(once); [ -z "$out" ] || miss "once, full with another count: '$out'"
rm -rf "$dir"/proc/20*
out=$(once); [ "$out" = "CLEAR FULL:" ] || miss "once, clear full: '$out'"
grep -q '^server=' "$st" || miss "once, server start not recorded"
sleep 1; rm -rf "$dir/proc/100"; proc 100 claude remote-control --capacity 8
out=$(once); case $out in "RESTARTED: the session server started 20"*) ;; *) miss "once, restarted: '$out'" ;; esac
out=$(once); [ -z "$out" ] || miss "once, restarted again: '$out'"
rm -f "$st"; rm -rf "$dir/proc/100"; proc 100 claude remote-control --capacity 8
out=$(once); [ -z "$out" ] || miss "once, first round records the start only: '$out'"
"$watch" --once 2> /dev/null; [ $? -eq 2 ] || miss "once without state exit"
set_lane a waiting "q?"; rm -f "$st"; once > /dev/null; before=$(cat "$st")
touch "$dir/fail-a"; out=$(once); rc=$?; rm -f "$dir/fail-a"
[ -z "$out" ] && [ $rc -eq 4 ] && [ "$(cat "$st")" = "$before" ] || miss "once, a failed show: '$out' rc=$rc"
touch "$dir/fail-list"; out=$(once); rc=$?; rm -f "$dir/fail-list"
[ -z "$out" ] && [ $rc -eq 4 ] && [ "$(cat "$st")" = "$before" ] || miss "once, a failed board: '$out' rc=$rc"
set_lane a waiting "q?"
out=$("$watch" --once --state "$dir/nodir/state"); rc=$?
[ "$out" = "WAITING a: q?" ] && [ $rc -eq 3 ] || miss "unwritable state: '$out' rc=$rc"
rm -rf "$dir"/proc/*
"$watch" --pending x 2> /dev/null; [ $? -eq 2 ] || miss "bad --pending exit"
"$watch" --bogus 2> /dev/null; [ $? -eq 2 ] || miss "usage exit"
"$watch" --deadline x 2> /dev/null; [ $? -eq 2 ] || miss "bad number exit"
# ---- OVER (a chain's segment past its limit: the record chains/<lane> through the seam LANEX_WATCH_CHAINS)
export LANEX_WATCH_CHAINS=$dir/chains
mkdir -p "$dir/chains"
rm -f "$dir"/lanes/* "$st" "$dir"/tr/p/* "$dir"/chains/*
over_rec() { # <lane> <segment> <minutes ago the limit ended>
  printf 'chain=c\nsegment=%s\nuntil.%s=%s\n' "$2" "$2" "$(date -u -d "$3 minutes ago" +%FT%TZ)" > "$dir/chains/$1"
}
set_lane a running x 0 /w/r-a; transcript sa /w/r-a 1
over_rec a 2 7
out=$(quick); [ "$out" = "OVER a: 7 min past its limit" ] || miss "over, waiting mode: '$out'"
out=$(once); [ "$out" = "OVER a: 7 min past its limit" ] || miss "over, once: '$out'"
out=$(once); [ -z "$out" ] || miss "over, once again: '$out'"
over_rec a 2 -5
out=$(once); [ "$out" = "CLEAR OVER a:" ] || miss "over, clear when the limit is ahead: '$out'"
out=$(quick); [ "$out" = DEADLINE ] || miss "limit ahead: '$out'"
over_rec a 2 7; rm -f "$st"; once > /dev/null
set_lane a waiting "q?"
out=$(once); [ "$out" = "$(printf 'WAITING a: q?\nCLEAR OVER a:')" ] || miss "over, the lane left running: '$out'"
out=$(quick); [ "$out" = DEADLINE ] || miss "over, the lane waiting: '$out'"
set_lane a running x 0 /w/r-a
rm -f "$dir/chains/a"
out=$(quick); [ "$out" = DEADLINE ] || miss "no record: '$out'"
printf 'chain=c\nsegment=\nuntil.2=%s\n' "$(date -u -d '7 minutes ago' +%FT%TZ)" > "$dir/chains/a"
out=$(quick); [ "$out" = DEADLINE ] || miss "no segment: '$out'"
printf 'chain=c\ngarbage\nsegment=2\nuntil.2=not a time\n' > "$dir/chains/a"
out=$(quick); [ "$out" = DEADLINE ] || miss "a record that cannot be read: '$out'"
head -c 100 /dev/urandom > "$dir/chains/a"
out=$(quick); [ "$out" = DEADLINE ] || miss "a binary record: '$out'"
rm -f "$dir/chains/a"
# ---- MESSAGE, UNREAD, WATCHER (the message box, through the stand-in lanex-msg)
rm -rf "$dir"/lanes/* "$dir"/chains/* "$dir"/tr/p/* "$dir"/proc/* "$st" "$dir/msg"
mkdir "$dir/msg"
msgline() { # <id> <seconds ago> <to> [<state>]: a line as `lanex msg list` prints it
  echo "$1 $(date -u -d "$2 seconds ago" '+%F %H:%M') lane-x -> $3 note next ${4:-unshown} hello"
}
status_ok() { printf 'service: box\ndatabase: reachable\nschema: 1\nwatcher: %s\nunread: 0\n' "$1" > "$dir/msg/status"; }
status_ok "12 s ago"
set_lane a running x 0 /w/r-a; transcript sa /w/r-a 1
out=$(quick); [ "$out" = DEADLINE ] || miss "box, nothing: '$out'"
msgline 7 10 coordinator > "$dir/msg/list-coordinator"; msgline 8 5 coordinator >> "$dir/msg/list-coordinator"
msgline 6 10 coordinator shown >> "$dir/msg/list-coordinator"
out=$(quick); [ "$out" = "MESSAGE coordinator: 2 unread" ] || miss "message: '$out'"
rm -f "$dir/msg/list-coordinator"
msgline 3 200 a > "$dir/msg/list-a"
out=$(quick); case $out in "UNREAD a: 3 "[23]" min") ;; *) miss "unread 200 s: '$out'" ;; esac
msgline 3 60 a > "$dir/msg/list-a"
out=$(quick); [ "$out" = DEADLINE ] || miss "unread 60 s: '$out'"
msgline 3 150 a > "$dir/msg/list-a"
out=$(quick --unread 30); case $out in "UNREAD a: 3 "[12]" min") ;; *) miss "--unread 30: '$out'" ;; esac
msgline 3 200 a shown > "$dir/msg/list-a"
out=$(quick); case $out in "UNREAD a: 3 "[23]" min") ;; *) miss "unread, shown not acked: '$out'" ;; esac
set_lane a stopped x 0 /w/r-a
out=$(quick); [ "$out" = DEADLINE ] || miss "unread for a stopped lane: '$out'"
set_lane a running x 0 /w/r-a; rm -f "$dir/msg/list-a"
status_ok "dead (5 min)"
out=$(quick); [ "$out" = "WATCHER $(hostname): 5 min" ] || miss "watcher: '$out'"
status_ok "none"
out=$(quick); [ "$out" = DEADLINE ] || miss "watcher none: '$out'"
# the order: WAITING, MESSAGE, UNREAD, PENDING, QUIET, OVER, WATCHER, FULL
status_ok "2 s ago"; msgline 3 200 a > "$dir/msg/list-a"
set_lane b running x 0 /w/r-b; transcript sb /w/r-b 1
mv "$dir/msg/list-a" "$dir/msg/list-a.away"
( sleep 1; echo "waiting 2026-01-01T00:00:00Z /w/r-b q?" > "$dir/lanes/b"; msgline 7 10 coordinator > "$dir/msg/list-coordinator" ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 10); wait
[ "$out" = "WAITING b: q?" ] || miss "order, waiting first: '$out'"
mv "$dir/msg/list-a.away" "$dir/msg/list-a"
status_ok "dead (5 min)"
rm -f "$dir/lanes/b"
out=$(quick); [ "$out" = "MESSAGE coordinator: 1 unread" ] || miss "order, message: '$out'"
rm -f "$dir/msg/list-coordinator"
set_lane p open starting 4
out=$(quick); case $out in "UNREAD a: 3 "[23]" min") ;; *) miss "order, unread before pending: '$out'" ;; esac
rm -f "$dir/msg/list-a"
out=$(quick); [ "$out" = "PENDING p: 4 min" ] || miss "order, pending before watcher: '$out'"
rm -f "$dir/lanes/p"
over_rec a 2 7
out=$(quick); [ "$out" = "OVER a: 7 min past its limit" ] || miss "order, over before watcher: '$out'"
rm -f "$dir/chains/a"
proc 100 claude remote-control --capacity 2
( sleep 1; proc 201 claude --sdk-url x --session-id y1 ) &
out=$(timeout 30 "$watch" --interval 1 --deadline 4); wait
[ "$out" = "WATCHER $(hostname): 5 min" ] || miss "order, watcher before full: '$out'"
rm -rf "$dir"/proc/*
# --once: WATCHER stands, MESSAGE and UNREAD never
rm -f "$st"
msgline 7 10 coordinator > "$dir/msg/list-coordinator"; msgline 3 200 a > "$dir/msg/list-a"
out=$(once); [ "$out" = "WATCHER $(hostname): 5 min" ] || miss "once, watcher: '$out'"
out=$(once); [ -z "$out" ] || miss "once, watcher again: '$out'"
status_ok "3 s ago"
out=$(once); [ "$out" = "CLEAR WATCHER $(hostname):" ] || miss "once, watcher cleared: '$out'"
# --carry: told once
rm -f "$cy" "$dir/msg/list-a" "$dir/msg/list-coordinator"; status_ok "3 s ago"
msgline 7 10 coordinator > "$dir/msg/list-coordinator"
out=$(quick --carry "$cy"); [ "$out" = "MESSAGE coordinator: 1 unread" ] || miss "carry, message: '$out'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, the same count: '$out'"
grep -qx 'a running' "$cy" || miss "carry, the lanes kept: '$(cat "$cy")'"
msgline 8 5 coordinator >> "$dir/msg/list-coordinator"
out=$(quick --carry "$cy"); [ "$out" = "MESSAGE coordinator: 2 unread" ] || miss "carry, a higher count: '$out'"
rm -f "$dir/msg/list-coordinator"
msgline 3 200 a > "$dir/msg/list-a"
out=$(quick --carry "$cy"); case $out in "UNREAD a: 3 "[23]" min") ;; *) miss "carry, unread: '$out'" ;; esac
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, the same id: '$out'"
msgline 4 200 a > "$dir/msg/list-a"
out=$(quick --carry "$cy"); case $out in "UNREAD a: 4 "[23]" min") ;; *) miss "carry, a new id: '$out'" ;; esac
status_ok "dead (4 min)"
out=$(quick --carry "$cy"); [ "$out" = "WATCHER $(hostname): 4 min" ] || miss "carry, watcher: '$out'"
status_ok "dead (5 min)"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, watcher standing: '$out'"
transcript sa /w/r-a 40; set_lane a running x 50 /w/r-a
out=$(quick --carry "$cy"); [ "$out" = "QUIET a: 40 min" ] || miss "carry, quiet behind them: '$out'"
transcript sa /w/r-a 1; set_lane a running x 0 /w/r-a
status_ok "2 s ago"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, watcher cleared: '$out'"
status_ok "dead (6 min)"
out=$(quick --carry "$cy"); [ "$out" = "WATCHER $(hostname): 6 min" ] || miss "carry, watcher back: '$out'"
# a message told while a lane's LEFT was printed first is still told by the next run
rm -f "$cy" "$dir/msg/list-a"; status_ok "2 s ago"
set_lane b running x 0 /w/r-b; transcript sb /w/r-b 1
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry, start: '$out'"
set_lane b stopped; msgline 9 10 coordinator > "$dir/msg/list-coordinator"
out=$(quick --carry "$cy"); [ "$out" = "LEFT b: running -> stopped" ] || miss "carry, left first: '$out'"
out=$(quick --carry "$cy"); [ "$out" = "MESSAGE coordinator: 1 unread" ] || miss "carry, the message after: '$out'"
rm -f "$dir/lanes/b" "$dir/msg/list-coordinator"
# no box: exit 3, or lanex-msg missing; nothing said
msgline 3 200 a > "$dir/msg/list-a"; status_ok "dead (5 min)"
echo 3 > "$dir/msg/rc"
out=$(quick 2>&1); [ "$out" = DEADLINE ] || miss "box exit 3: '$out'"
rm -f "$dir/msg/rc"
mv "$dir/bin/lanex-msg" "$dir/lanex-msg.away"
out=$(PATH="$dir/bin:/usr/bin:/bin" quick 2>&1); [ "$out" = DEADLINE ] || miss "no lanex-msg: '$out'"
mv "$dir/lanex-msg.away" "$dir/bin/lanex-msg"
rm -rf "$dir/msg"
"$watch" --unread x 2> /dev/null; [ $? -eq 2 ] || miss "bad --unread exit"
# ---- --carry: a lane new to the carry that waits is told once (the double WAITING of 2026-12-16: carried() and the
# WAITING branch both added "<lane> waiting", and two lines are not "waiting")
rm -f "$cy" "$dir"/lanes/* "$dir"/tr/p/*
set_lane a running x 0 /w/r-a; transcript sa /w/r-a 1
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry waiting, start: '$out'"
set_lane b waiting "q?" 0 /w/r-b
out=$(quick --carry "$cy"); [ "$out" = "WAITING b: q?" ] || miss "carry waiting, a new lane: '$out'"
[ "$(grep -c '^b ' "$cy")" = 1 ] || miss "carry waiting, b once in the carry: '$(cat "$cy")'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry waiting, told twice: '$out'"
# a new lane that waits while a LEFT is printed first is told by the next run, not lost
set_lane c running x 0 /w/r-c; transcript sc /w/r-c 1
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry left+waiting, start: '$out'"
set_lane c stopped; set_lane d waiting "d?" 0 /w/r-d
out=$(quick --carry "$cy"); [ "$out" = "LEFT c: running -> stopped" ] || miss "carry left+waiting, left first: '$out'"
out=$(quick --carry "$cy"); [ "$out" = "WAITING d: d?" ] || miss "carry left+waiting, the waiting after: '$out'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "carry left+waiting, all told: '$out'"
# ---- QUIET is told once with --carry: again when the file changed and went quiet again, or after --quiet-remind
rm -f "$cy" "$dir"/lanes/* "$dir"/tr/p/*
set_lane a running x 90 /w/r-a; transcript sa /w/r-a 40
out=$(quick --carry "$cy"); [ "$out" = "QUIET a: 40 min" ] || miss "quiet told, first: '$out'"
grep -q '^told QUIET a [0-9]* [0-9]*$' "$cy" || miss "quiet told, the carry: '$(cat "$cy")'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "quiet told, the same file: '$out'"
out=$(quick); [ "$out" = "QUIET a: 40 min" ] || miss "quiet told, without --carry: '$out'"
transcript sa /w/r-a 35
out=$(quick --carry "$cy"); [ "$out" = "QUIET a: 35 min" ] || miss "quiet told, the file changed: '$out'"
sed -i "s/^\(told QUIET a [0-9]*\) [0-9]*$/\1 $(($(date +%s) - 7300))/" "$cy"
out=$(quick --carry "$cy"); [ "$out" = "QUIET a: 35 min" ] || miss "quiet told, the 2 h reminder: '$out'"
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "quiet told, after the reminder: '$out'"
out=$(quick --carry "$cy" --quiet-remind 0); [ "$out" = "QUIET a: 35 min" ] || miss "quiet told, --quiet-remind 0: '$out'"
transcript sa /w/r-a 1
out=$(quick --carry "$cy"); [ "$out" = DEADLINE ] || miss "quiet told, fresh: '$out'"
grep -q '^told QUIET' "$cy" && miss "quiet told, kept after it cleared: '$(cat "$cy")'"
transcript sa /w/r-a 40
out=$(quick --carry "$cy"); [ "$out" = "QUIET a: 40 min" ] || miss "quiet told, quiet again: '$out'"
"$watch" --quiet-remind x 2> /dev/null; [ $? -eq 2 ] || miss "bad --quiet-remind exit"
# ---- quiet_until=: no QUIET for the lane until then (a long run said so with `lanex state ... --quiet-until`)
rm -f "$cy" "$st"
date -u -d '30 minutes' +%FT%TZ > "$dir/qu-a"
out=$(quick); [ "$out" = DEADLINE ] || miss "quiet_until ahead: '$out'"
out=$(once); [ -z "$out" ] || miss "quiet_until ahead, once: '$out'"
date -u -d '1 minute ago' +%FT%TZ > "$dir/qu-a"
out=$(quick); [ "$out" = "QUIET a: 40 min" ] || miss "quiet_until passed: '$out'"
out=$(once); [ "$out" = "QUIET a: 40 min" ] || miss "quiet_until passed, once: '$out'"
echo "not a time" > "$dir/qu-a"
out=$(quick); [ "$out" = "QUIET a: 40 min" ] || miss "quiet_until unreadable: '$out'"
rm -f "$dir/qu-a" "$dir"/lanes/* "$dir"/tr/p/*
exit $fail
