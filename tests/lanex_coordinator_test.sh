#!/usr/bin/env bash
# Tests bin/lanex's coordinator: set, print, --history, --line (the SessionStart hook's one line).
# Usage: tests/lanex_coordinator_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
lanex="$PWD/bin/lanex"
fail=0
miss() { echo "MISS: $*"; fail=1; }
is() { # is <expected exit> <command...>: stdout and stderr kept in $out
  local want=$1 got
  shift
  out=$("$@" 2>&1)
  got=$?
  [ "$got" -eq "$want" ] || miss "'$*' exited $got, wanted $want ($out)"
}
has() { case $out in *"$1"*) ;; *) miss "no '$1' in: $out" ;; esac; }
tmp=$(mktemp -d)
# shellcheck disable=SC2329  # run by the trap
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT
cd "$tmp" || exit 1
export LANEX_HOME="$tmp/home" LANEX_HOST=host-a
mkdir -p "$LANEX_HOME"
: > "$LANEX_HOME/things"
unset LANEX_LANE

# none set: exit 1 and says so; --line is quiet and exits 0
is 1 "$lanex" coordinator
has "no coordinator"
is 0 "$lanex" coordinator --line
[ -z "$out" ] || miss "--line with none set printed: $out"
is 1 "$lanex" coordinator --history
has "no coordinator"

# set, then print
LANEX_NOW=2026-12-12T10:00:00Z is 0 "$lanex" coordinator set sess-one --note "first one"
is 0 "$lanex" coordinator
has "session=sess-one"
has "since=2026-12-12T10:00:00Z"
has "host=host-a"
has "note=first one"
is 0 "$lanex" coordinator --line
[ "$out" = "coordinator: sess-one (since 2026-12-12T10:00:00Z)" ] || miss "--line: '$out'"

# a second one replaces the first, which stays as history
LANEX_HOST=host-b LANEX_NOW=2026-12-12T11:30:00Z is 0 "$lanex" coordinator set sess-two
is 0 "$lanex" coordinator
has "session=sess-two"
has "host=host-b"
case $out in *"first one"*) miss "the old note shows in the current record" ;; esac
is 0 "$lanex" coordinator --history
n=$(printf '%s\n' "$out" | grep -c .)
[ "$n" -eq 2 ] || miss "--history has $n lines, wanted 2 ($out)"
[ "$(printf '%s\n' "$out" | sed -n 1p | cut -d' ' -f2)" = sess-two ] || miss "--history: newest not first ($out)"
has "sess-one"
has "first one"

# the same second twice keeps both
LANEX_NOW=2026-12-12T11:30:00Z is 0 "$lanex" coordinator set sess-three
is 0 "$lanex" coordinator --history
n=$(printf '%s\n' "$out" | grep -c .)
[ "$n" -eq 3 ] || miss "--history has $n lines after a set in the same second, wanted 3 ($out)"

# newlines and tabs in a note become spaces
is 0 "$lanex" coordinator set sess-four --note $'a\nb\tc'
is 0 "$lanex" coordinator
has "note=a b c"

# usage
is 2 "$lanex" coordinator set
is 2 "$lanex" coordinator set 'bad id'
is 2 "$lanex" coordinator set sess-x --note
is 2 "$lanex" coordinator set sess-x extra
is 2 "$lanex" coordinator --nope
is 2 "$lanex" coordinator sess-x

# the name: default kord, set, shown, refused when bad
is 0 "$lanex" coordinator name
[ "$out" = kord ] || miss "default name is '$out'"
is 0 "$lanex" coordinator
has "name=kord"
is 0 "$lanex" coordinator name orc-2
is 0 "$lanex" coordinator name
[ "$out" = orc-2 ] || miss "set name reads '$out'"
is 0 "$lanex" coordinator
has "name=orc-2"
is 2 "$lanex" coordinator name 'bad name'
is 2 "$lanex" coordinator name -x
is 2 "$lanex" coordinator name a b
is 0 "$lanex" coordinator name
[ "$out" = orc-2 ] || miss "a refused name changed it to '$out'"

exit "$fail"
