#!/usr/bin/env bash
# Tests the Go lanex's things and claims on the git board: claim, claim --any, release, list, thing add|rm; the
# race, the claim that stays, the errors. tests/lanex_claims_test.sh's cases, set up on a board.
# Usage: tests/go/claims_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the nine old commands keep their arguments, messages and exit codes (the plan's Global Constraints).
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
fresh() {
  new_board
  board_put things ''
  "$lanex" thing add host-a pool1 > /dev/null 2>&1 || miss "thing add host-a"
  "$lanex" thing add host-b pool1 > /dev/null 2>&1 || miss "thing add host-b"
  "$lanex" thing add tool-x tools > /dev/null 2>&1 || miss "thing add tool-x"
}

# thing_add_rm
fresh
[ "$(git --git-dir="$tmp/primary.git" show main:things)" = "$(printf 'host-a pool1\nhost-b pool1\ntool-x tools')" ] \
  || miss "thing add: things is: $(git --git-dir="$tmp/primary.git" show main:things)"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "thing-add - tool-x" ] || miss "thing add: subject"
is 0 "$lanex" thing add host-b pool1 pool2
[ "$(git --git-dir="$tmp/primary.git" show main:things | sed -n 2p)" = "host-b pool1 pool2" ] || miss "thing add: pools not replaced in place"
is 0 "$lanex" thing add cam-1
is 0 "$lanex" thing rm cam-1
git --git-dir="$tmp/primary.git" show main:things | grep -q cam-1 && miss "thing rm: cam-1 still there"
"$lanex" claim tool-x --lane a > /dev/null 2>&1
is 1 "$lanex" thing rm tool-x
has "tool-x is held by a"
is 2 "$lanex" thing rm nothing-such
is 2 "$lanex" thing add 'Bad Thing'
is 2 "$lanex" thing
is 0 "$lanex" release tool-x

# claim_and_list
is 0 "$lanex" claim host-a --lane pxe --for "an install"
"$lanex" list | grep -Eq '^host-a +pxe +[0-9T:Z-]+ +an install$' || miss "claim_and_list: host-a not listed as claimed"
"$lanex" list | grep -Eq '^host-b +free$' || miss "claim_and_list: host-b not listed as free"

# claim_held: exit 1, stdout names the holder
is 1 "$lanex" claim host-a --lane layout
has pxe

# claim_any: first free of the pool, name alone on stdout
got=$("$lanex" claim --any pool1 --lane layout)
[ "$got" = host-b ] || miss "claim_any: got '$got', wanted host-b"
is 1 "$lanex" claim --any pool1 --lane console
is 2 "$lanex" claim --any nopool --lane console

# claim_unknown, bad name, no lane
is 2 "$lanex" claim host-z --lane pxe
is 2 "$lanex" claim 'Host A' --lane pxe
is 2 "$lanex" claim host-a --lane 'Bad Lane'
is 2 bash -c "cd / && '$lanex' claim tool-x"
has "which lane?"
LANEX_LANE=envlane "$lanex" claim tool-x > /dev/null || miss "LANEX_LANE not used"
"$lanex" list | grep -Eq '^tool-x +envlane ' || miss "LANEX_LANE claim not listed"
"$lanex" release tool-x > /dev/null

# claim_race: 8 at once from 4 homes, exactly one wins
hb=$(second_home b); hc=$(second_home c); hd=$(second_home d)
i=0
for h in "$LANEX_HOME" "$hb" "$hc" "$hd" "$LANEX_HOME" "$hb" "$hc" "$hd"; do
  i=$((i + 1))
  LANEX_HOME=$h "$lanex" claim tool-x --lane "l$i" > /dev/null 2>&1 &
done
wait
[ "$("$lanex" list | grep -c '^tool-x  *l')" -eq 1 ] || miss "claim_race: not exactly one holder: $("$lanex" list)"
# race on --any too: 4 at once for 2 things, exactly 2 win
fresh
hb=$(second_home b)
for i in 1 2; do
  "$lanex" claim --any pool1 --lane "m$i" > /dev/null 2>&1 &
  LANEX_HOME=$hb "$lanex" claim --any pool1 --lane "n$i" > /dev/null 2>&1 &
done
wait
[ "$("$lanex" list | grep -cE ' (m|n)[0-9]')" -eq 2 ] || miss "claim_race --any: not exactly two holders: $("$lanex" list)"

# claim_stays: nothing frees a claim but release, from any lane
fresh
"$lanex" claim tool-x --lane a > /dev/null
is 1 "$lanex" claim tool-x --lane a
is 0 "$lanex" release tool-x
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "release a tool-x" ] || miss "release: subject"
is 1 "$lanex" release tool-x
has "tool-x was not held"
is 2 "$lanex" release tool-z

# no_home
is 3 env LANEX_HOME=/nonexistent "$lanex" list
has "no board in /nonexistent; run lanex setup"

finish
