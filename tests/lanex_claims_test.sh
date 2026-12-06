#!/usr/bin/env bash
# Tests bin/lanex's things and claims: claim, claim --any, release, list; the race, the claim that stays, the errors.
# Usage: tests/lanex_claims_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
lanex="$PWD/bin/lanex"
fail=0
miss() { echo "MISS: $*"; fail=1; }
# is <expected exit> <command...>: runs it, stdout and stderr kept in $out
is() {
  local want=$1 got
  shift
  out=$("$@" 2>&1)
  got=$?
  [ "$got" -eq "$want" ] || miss "'$*' exited $got, wanted $want ($out)"
}
homes=()
fresh() {
  LANEX_HOME=$(mktemp -d)
  homes+=("$LANEX_HOME")
  export LANEX_HOME
  unset LANEX_LANE
  printf 'host-a pool1\nhost-b pool1\ntool-x tools\n' > "$LANEX_HOME/things"
}
# shellcheck disable=SC2329  # run by the trap
cleanup() { [ "${#homes[@]}" -gt 0 ] && rm -rf "${homes[@]}"; }
trap cleanup EXIT

# claim_and_list
fresh
is 0 "$lanex" claim host-a --lane pxe --for "an install"
"$lanex" list | grep -Eq '^host-a +pxe +[0-9T:Z-]+ +an install$' || miss "claim_and_list: host-a not listed as claimed"
"$lanex" list | grep -Eq '^host-b +free$' || miss "claim_and_list: host-b not listed as free"

# claim_held: exit 1, stdout names the holder
is 1 "$lanex" claim host-a --lane layout
case $out in *pxe*) ;; *) miss "claim_held: output does not name pxe: $out" ;; esac

# claim_any: first free of the pool, name alone on stdout
got=$("$lanex" claim --any pool1 --lane layout)
[ "$got" = host-b ] || miss "claim_any: got '$got', wanted host-b"
is 1 "$lanex" claim --any pool1 --lane console
is 2 "$lanex" claim --any nopool --lane console

# claim_unknown, bad name, no lane
is 2 "$lanex" claim host-z --lane pxe
is 2 "$lanex" claim 'Host A' --lane pxe
is 2 "$lanex" claim host-a --lane 'Bad Lane'
is 2 "$lanex" claim tool-x
case $out in *"which lane?"*) ;; *) miss "no lane: message lacks 'which lane?': $out" ;; esac
LANEX_LANE=envlane "$lanex" claim tool-x >/dev/null || miss "LANEX_LANE not used"
"$lanex" list | grep -Eq '^tool-x +envlane ' || miss "LANEX_LANE claim not listed"
"$lanex" release tool-x >/dev/null

# claim_race: 20 at once, exactly one wins
for i in $(seq 20); do "$lanex" claim tool-x --lane "l$i" >/dev/null 2>&1 & done
wait
[ "$("$lanex" list | grep -c '^tool-x  *l')" -eq 1 ] || miss "claim_race: not exactly one holder"
# race on --any too: 6 at once for 2 things, exactly 2 win
fresh
for i in $(seq 6); do "$lanex" claim --any pool1 --lane "m$i" >/dev/null 2>&1 & done
wait
[ "$("$lanex" list | grep -c ' m[0-9]')" -eq 2 ] || miss "claim_race --any: not exactly two holders"

# claim_stays: nothing frees a claim but release, from any lane
fresh
"$lanex" claim tool-x --lane a >/dev/null
is 1 "$lanex" claim tool-x --lane a
is 0 "$lanex" release tool-x
is 1 "$lanex" release tool-x
is 2 "$lanex" release tool-z

# no_home
is 3 env LANEX_HOME=/nonexistent "$lanex" list
fresh
rm "$LANEX_HOME/things"
is 3 "$lanex" list

[ "$fail" -eq 0 ] && echo "OK: lanex claims"
exit "$fail"
