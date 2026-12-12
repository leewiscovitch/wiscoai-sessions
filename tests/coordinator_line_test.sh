#!/usr/bin/env bash
# Tests hooks/coordinator-line: the line when a coordinator is set, nothing when none, no lanex, or a failing one.
# Usage: tests/coordinator_line_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss.
set -u
cd "$(dirname "$0")/.." || exit 1
hook=$PWD/hooks/coordinator-line lanex=$PWD/bin/lanex
fail=0
miss() { echo "MISS: $*"; fail=1; }
tmp=$(mktemp -d)
# shellcheck disable=SC2329  # run by the trap
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT
export LANEX_HOME=$tmp/home
mkdir -p "$LANEX_HOME"
: > "$LANEX_HOME/things"
quiet() { # quiet <label> <hook args...>: exit 0 and nothing printed
  local label=$1
  shift
  out=$("$hook" "$@") || miss "$label: exit $?"
  [ -z "$out" ] || miss "$label: '$out'"
}
quiet "none set" "$lanex"
"$lanex" coordinator set sess-one > /dev/null || miss "set"
out=$("$hook" "$lanex") || miss "set: exit $?"
case $out in "coordinator: sess-one (since "*")") ;; *) miss "set: '$out'" ;; esac
quiet "no lanex" no-such-lanex
printf '#!/bin/sh\necho oops >&2\nexit 3\n' > "$tmp/bad"
chmod +x "$tmp/bad"
quiet "failing lanex" "$tmp/bad"
printf '#!/bin/sh\nsleep 5\n' > "$tmp/slow"
chmod +x "$tmp/slow"
s=$SECONDS
COORDINATOR_LINE_TIMEOUT=1 quiet "slow lanex" "$tmp/slow"
[ $((SECONDS - s)) -le 3 ] || miss "slow lanex: took $((SECONDS - s)) s"
exit "$fail"
