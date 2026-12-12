#!/usr/bin/env bash
# Tests bin/lanex's merge lock, `lanex push` and the retry after a refused push (the cases: tests/lock_cases.inc,
# shared with tests/go/lock_test.sh).
# Usage: tests/lanex_lock_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
# Why: the script and the Go lanex keep one contract (docs/lanex/commands.md).
set -u
cd "$(dirname "$0")/.." || exit 1
lanex="$PWD/bin/lanex"
cases="$PWD/tests/lock_cases.inc"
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
export GIT_CEILING_DIRECTORIES=$tmp
export LANEX_HOME="$tmp/home"
mkdir -p "$LANEX_HOME"
unset LANEX_LANE
printf 'host-a pool1\n' > "$LANEX_HOME/things"
# shellcheck source=tests/lock_cases.inc
. "$cases"
exit "$fail"
