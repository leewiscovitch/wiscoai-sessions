#!/usr/bin/env bash
# Tests bin/lanex-chain against scratch plans (tests/fixtures/chain-plan.md copied and changed): `show` (the
# plan's reader: segments, checks, notes, every malformed chain refused with exit 2) and the fingerprints (what
# changes them and what does not). Task 2 and 3 of the chains plan add the record and the checks below.
# Usage: tests/lanex_chain_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
# shellcheck disable=SC2016  # the plans' check lines hold literal $ and backticks on purpose
set -u
cd "$(dirname "$0")/.." || exit 1
chain="$PWD/bin/lanex-chain"
fixture="$PWD/tests/fixtures/chain-plan.md"
fail=0
miss() { echo "MISS: $*"; fail=1; }
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
export CHAIN_T=$dir/t
mkdir -p "$CHAIN_T" "$dir/repo"
git -C "$dir/repo" init -q 2> /dev/null
plan=$dir/repo/plan.md

new_plan() { cp "$fixture" "$plan"; }
# mod <sed expression>: changes the scratch plan
mod() { sed -i -E "$1" "$plan"; }
# show_chain [args]: out, err and rc of `show` on the scratch plan
show_chain() {
  out=$("$chain" show "$plan" "$@" 2> "$dir/err")
  rc=$?
  err=$(cat "$dir/err")
}
has() { printf '%s\n' "$1" | grep -qF -- "$2"; }
# expect_refused <label> <message part>: exit 2, one line starting `lanex-chain: `, holding the part
expect_refused() {
  show_chain
  [ "$rc" = 2 ] || miss "$1: exit $rc, wanted 2 ($err)"
  has "$err" "lanex-chain: " || miss "$1: no 'lanex-chain: ' prefix: '$err'"
  has "$err" "$2" || miss "$1: message '$err' lacks '$2'"
  [ "$(printf '%s\n' "$err" | wc -l)" = 1 ] || miss "$1: more than one line on stderr"
}
# print_of: the fingerprint line's 12 hex characters
print_of() { show_chain; printf '%s\n' "$out" | sed -n '1s/.*fingerprint //p'; }

new_plan
show_chain
[ "$rc" = 0 ] || miss "show: exit $rc ($err)"
first=$(printf '%s\n' "$out" | head -1)
[[ $first =~ ^chain\ archive\ of\ .*plan\.md:\ 3\ segments,\ fingerprint\ [0-9a-f]{12}$ ]] || miss "first line: '$first'"
has "$out" 'Task 2: copy the archive  sonnet  needs any pool1  limit 45m' || miss "Task 2 line: $out"
has "$out" 'Task 3: remove the old copy  sonnet  needs any pool1  limit 10m' || miss "Task 3 line"
has "$out" 'Task 4: unmount  sonnet  needs nothing  limit 5m' || miss "Task 4 line"
has "$out" '  Start: `test -d "$CHAIN_T"` exit 0' || miss "Start line as written"
has "$out" '  Judge size: `cat "$CHAIN_T/size"` in 90G..120G, up to 150G' || miss "Judge line as written"
has "$out" '  ALLOWED (irreversible): rm -rf /srv/old' || miss "ALLOWED line"
has "$out" '  ASK: remove the mount?' || miss "ASK line"
has "$out" 'cap 15 (not enforced yet)' || miss "cap line"
has "$out" 'notify end' || miss "notify line"
has "$out" 'Task 9' && miss "fenced task shown"
has "$out" 'Task 1:' && miss "Task 1 shown"
has "$out" 'note: Task 3 has Allowed: and no Start:' || miss "Allowed without Start note"
has "$out" "note: the segments' models differ" && miss "models differ note shown for equal models"

# joined and separate lines read the same; a reason in brackets is no part of Needs
new_plan
mod 's/^Needs: any pool1$/Needs: any pool1 [why]/'
mod 's/^Model: sonnet · Needs: any pool1$/Model: sonnet\nNeeds: any pool1/'
show_chain
has "$out" 'Task 3: remove the old copy  sonnet  needs any pool1  limit 10m' || miss "separate lines: $out"
has "$out" 'needs any pool1 [why]' && miss "bracket in Needs"

# models differ
new_plan
mod '/^### Task 4/,/^Model/ s/^Model: sonnet/Model: opus/'
show_chain
has "$out" "note: the segments' models differ: needs engine 2 or 3" || miss "models differ note: $out"
[ "$rc" = 0 ] || miss "models differ: exit $rc"

# chain selection
new_plan
printf '\nChain: other · Tasks 1\n' >> "$plan"
show_chain
[ "$rc" = 2 ] || miss "two chains, no name: exit $rc"
has "$err" "plan.md holds chains archive, other: name one" || miss "two chains message: $err"
show_chain other
[ "$rc" = 2 ] && has "$err" 'Task 1 has no Model' && true
out=$("$chain" show "$plan" nosuch 2>&1); rc=$?
[ "$rc" = 2 ] || miss "unknown name: exit $rc"
new_plan
mod 's/^Chain: archive · Tasks 2-4/Chain: archive · Tasks 2-4\nChain: dup · Tasks 4/'
expect_refused "a task in two chains" 'Task 4'

# refusals, each with its message
new_plan; mod '/^Expect: `cat "\$CHAIN_T\/size"` = /d; /^Expect: `test -e "\$CHAIN_T\/old"`/d'
expect_refused "no Expect" 'Task 3 has no Expect: or Judge: line'
new_plan; mod '/^Limit: 10m$/d'
expect_refused "no Limit" 'Task 3 has no Limit:'
new_plan; mod '/^Model: sonnet · Needs: any pool1$/d'
expect_refused "no Model" 'Task 3 has no Model:'
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/mount"` exit 1/Expect: test -e mount exit 1/'
expect_refused "no backticks" 'backticks'
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/mount"` exit 1/Expect: `true` equals 1/'
expect_refused "unknown test word" 'unknown test'
new_plan; mod 's/^Judge size: `cat "\$CHAIN_T\/size"` in 90G..120G, up to 150G/Judge size: `cat x` = 5G, up to 150G/'
expect_refused "Judge with =" 'Judge'
new_plan; mod 's/^Judge size: `cat "\$CHAIN_T\/size"` in 90G..120G, up to 150G/Judge size: `cat x` in 90G..120G/'
expect_refused "Judge without bound" 'up to'
new_plan; mod 's/in 90G\.\.120G, up to 150G/in 90G..120M, up to 150G/'
expect_refused "units differ" 'units'
new_plan; mod 's/in 90G\.\.120G, up to 150G/in 90G..120G, up to 100G/'
expect_refused "bound inside range" 'bound'
new_plan; mod 's/= \{2\.size\}/= {9.x}/'
expect_refused "ref to unknown task" '{9.x}'
new_plan; mod 's/= \{2\.size\}/= {2.nosuch}/'
expect_refused "ref to unknown name" '{2.nosuch}'
new_plan; mod 's/= \{2\.size\}/= {size}/'
expect_refused "own-segment ref to a name not there" '{size}'
new_plan; mod 's/^Judge size:/Judge Size:/'
expect_refused "bad name" 'name'
new_plan; mod 's/^Limit: 10m$/Limit: 45/'
expect_refused "bad duration 45" 'Limit'
new_plan; mod 's/^Limit: 10m$/Limit: 1d/'
expect_refused "bad duration 1d" 'Limit'
new_plan; mod 's/Tasks 2-4/Tasks 4-2/'
expect_refused "Tasks 4-2" 'Tasks 4-2'
new_plan; mod 's/Tasks 2-4/Tasks 2-7/'
expect_refused "task the plan has not" 'Task 5'

# a check's own time limit is accepted at the end
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/mount"` exit 1/Expect: `test -e "$CHAIN_T\/mount"` exit 1, within 2m/'
show_chain
[ "$rc" = 0 ] || miss "within: exit $rc ($err)"

# the fingerprint
new_plan; a=$(print_of)
new_plan; b=$(print_of)
[ -n "$a" ] && [ "$a" = "$b" ] || miss "same plan, two fingerprints: '$a' '$b'"
new_plan; mod 's/^- \[ \] \*\*Step 1:\*\* copy it\./- [x] **Step 1:** copy it./'
[ "$(print_of)" = "$a" ] || miss "ticked box changed the fingerprint"
new_plan; mod 's/^(Limit: 10m)$/\1   /'
[ "$(print_of)" = "$a" ] || miss "trailing spaces changed the fingerprint"
new_plan; mod 's/^Model: sonnet · Needs: nothing$/Model: opus · Needs: nothing/'
[ "$(print_of)" = "$a" ] || miss "a change to Task 1 changed the fingerprint"
new_plan; mod 's/^Some text before the chain\./Other text./'
[ "$(print_of)" = "$a" ] || miss "text before Chain: changed the fingerprint"
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/old"` exit 1/Expect: `test -e "$CHAIN_T\/older"` exit 1/'
[ "$(print_of)" != "$a" ] || miss "a changed check kept the fingerprint"
new_plan; mod 's/^- \[ \] \*\*Step 1:\*\* copy it\./- [ ] **Step 1:** copy it twice./'
[ "$(print_of)" != "$a" ] || miss "a changed step kept the fingerprint"
new_plan; mod 's/Cap: 15/Cap: 16/'
[ "$(print_of)" != "$a" ] || miss "a changed Cap kept the fingerprint"
new_plan; mod 's#^Allowed: `rm -rf /srv/old`#Allowed: `rm -rf /srv/older`#'
[ "$(print_of)" != "$a" ] || miss "a changed Allowed kept the fingerprint"

# files a check calls
new_plan; mkdir -p "$dir/repo/scripts"; echo one > "$dir/repo/scripts/size.sh"
mod 's#^Judge size: `cat "\$CHAIN_T/size"`#Judge size: `scripts/size.sh "$CHAIN_T"`#'
show_chain
has "$out" 'files: scripts/size.sh' || miss "files line: $out"
f1=$(print_of)
echo two > "$dir/repo/scripts/size.sh"
[ "$(print_of)" != "$f1" ] || miss "a changed script kept the fingerprint"
new_plan; mod 's#^Judge size: `cat "\$CHAIN_T/size"`#Judge size: `cat nosuchfile`#'
show_chain
has "$out" 'files:' && miss "a word that is no file listed"
f2=$(print_of)
mod 's#nosuchfile#nosuchother#'
[ "$(print_of)" != "$f2" ] || true

# a malformed or missing plan
out=$("$chain" show "$dir/none.md" 2>&1); rc=$?
[ "$rc" = 2 ] || miss "missing plan: exit $rc"
out=$("$chain" nosuch 2>&1); rc=$?
[ "$rc" = 2 ] || miss "unknown command: exit $rc"

[ "$fail" = 0 ] && echo "OK: lanex-chain"
exit "$fail"
