#!/usr/bin/env bash
# Tests the Go lanex's coordinator on the git board: set, print, --history, --line, and a second host reading it.
# tests/lanex_coordinator_test.sh's cases, on a board; the files are coordinator and coordinators/<since>-<n>.
# Usage: tests/go/coordinator_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
new_board

is 1 "$lanex" coordinator
has "no coordinator"
is 0 "$lanex" coordinator --line
[ -z "$out" ] || miss "--line with none set printed: $out"

LANEX_NOW=2026-12-12T10:00:00Z is 0 "$lanex" coordinator set sess-one --note "first one"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "coordinator - sess-one" ] || miss "subject"
[ "$(board_kv coordinator session)" = sess-one ] || miss "the board's coordinator is not sess-one"
is 0 "$lanex" coordinator
has "session=sess-one"
has "since=2026-12-12T10:00:00Z"
has "host=host-test"
has "note=first one"
is 0 "$lanex" coordinator --line
[ "$out" = "coordinator: sess-one (since 2026-12-12T10:00:00Z)" ] || miss "--line: '$out'"

# another host reads it from the board
h2=$(second_home b)
LANEX_HOME=$h2 is 0 "$lanex" coordinator --line
[ "$out" = "coordinator: sess-one (since 2026-12-12T10:00:00Z)" ] || miss "second host --line: '$out'"

LANEX_HOST=host-b LANEX_NOW=2026-12-12T11:30:00Z is 0 "$lanex" coordinator set sess-two
LANEX_HOME=$h2 is 0 "$lanex" coordinator
has "session=sess-two"
has "host=host-b"
case $out in *"first one"*) miss "the old note shows in the current record" ;; esac
LANEX_NOW=2026-12-12T11:30:00Z is 0 "$lanex" coordinator set sess-three
is 0 "$lanex" coordinator --history
n=$(printf '%s\n' "$out" | grep -c .)
[ "$n" -eq 3 ] || miss "--history has $n lines, wanted 3 ($out)"
[ "$(printf '%s\n' "$out" | sed -n 1p | cut -d' ' -f2)" = sess-three ] || miss "--history: newest not first ($out)"
[ "$(printf '%s\n' "$out" | sed -n 3p | cut -d' ' -f2)" = sess-one ] || miss "--history: oldest not last ($out)"
has "first one"

is 0 "$lanex" coordinator set sess-four --note $'a\nb\tc'
is 0 "$lanex" coordinator
has "note=a b c"

is 2 "$lanex" coordinator set
is 2 "$lanex" coordinator set 'bad id'
is 2 "$lanex" coordinator set sess-x --note
is 2 "$lanex" coordinator set sess-x extra
is 2 "$lanex" coordinator --nope
is 2 "$lanex" coordinator sess-x
finish
