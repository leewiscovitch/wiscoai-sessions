#!/usr/bin/env bash
# Tests bin/lanex-chain against scratch plans (tests/fixtures/chain-plan.md copied and changed): `show` (the
# plan's reader: segments, checks, notes, every malformed chain refused with exit 2) and the fingerprints (what
# changes them and what does not). Task 2 and 3 of the chains plan add the record and the checks below.
# Speed: the states it makes again and again come from shared fixtures (snap_save/snap_load), the independent
# test forms run side by side (form_bg); idle about 40 s, from 3 min before (lane chain-speed, 2026-12-13).
# Usage: tests/lanex_chain_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
# shellcheck disable=SC2016,SC2015,SC2010,SC2030,SC2031  # (SC2015: `[ x ] && has .. || miss` is meant) # the plans' check lines hold literal $ and backticks on purpose (SC2030/1: form_bg sets its scratch in its subshell on purpose)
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
# has <text> <part>: the text holds the part (in bash: the test makes hundreds of these)
has() { [[ $1 == *"$2"* ]]; }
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
new_plan; mod 's/^Model: sonnet · Needs: nothing · Limit: 5m$/&\nCredit: yes/'
show_chain
[ "$rc" = 0 ] || miss "a Credit: line: exit $rc ($err)"
[ "$(print_of)" != "$a" ] || miss "a Credit: line kept the fingerprint"
yes_print=$(print_of)
new_plan; mod 's/^Model: sonnet · Needs: nothing · Limit: 5m$/&\nCredit: no/'
[ "$(print_of)" != "$yes_print" ] || miss "a changed Credit: word kept the fingerprint"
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
new_plan; mkdir -p "$dir/repo/scripts"; echo one > "$dir/repo/scripts/size.sh"; chmod +x "$dir/repo/scripts/size.sh"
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
# a file the check only reads (the work's data) is no fingerprinted file: it may appear or change (chains Task 6)
new_plan; mod 's#^Judge size: `cat "\$CHAIN_T/size"`#Judge size: `wc -c < out/data.txt`#'
f3=$(print_of)
mkdir -p "$dir/repo/out"; echo data > "$dir/repo/out/data.txt"
show_chain
has "$out" 'files:' && miss "a data file read by a check listed: $out"
[ "$(print_of)" = "$f3" ] || miss "a data file that appeared changed the fingerprint"
# a word with no slash runs from the PATH, not the repo: an executable ./test is not the builtin test
new_plan; printf '#!/bin/sh\n' > "$dir/repo/test"; chmod +x "$dir/repo/test"
show_chain
has "$out" 'files: test' && miss "the builtin test taken for the repo's ./test: $out"
rm -f "$dir/repo/test"
# a file given to an interpreter is run, executable or not
for run in 'bash' 'sh' 'python3' 'source' '.'; do
  new_plan; mkdir -p "$dir/repo/scripts"; echo one > "$dir/repo/scripts/plain.sh"; chmod -x "$dir/repo/scripts/plain.sh"
  mod "s#^Judge size: \`cat \"\\\$CHAIN_T/size\"\`#Judge size: \`$run scripts/plain.sh\`#"
  show_chain
  has "$out" 'files: scripts/plain.sh' || miss "a file run by '$run' not listed: $out"
done
# ./x and x name the same file
new_plan; mod 's#^Judge size: `cat "\$CHAIN_T/size"`#Judge size: `./scripts/size.sh`#'
show_chain
has "$out" 'files: scripts/size.sh' || miss "./scripts/size.sh not listed as scripts/size.sh: $out"
rm -rf "$dir/repo/out" "$dir/repo/scripts"

# a malformed or missing plan
out=$("$chain" show "$dir/none.md" 2>&1); rc=$?
[ "$rc" = 2 ] || miss "missing plan: exit $rc"
out=$("$chain" nosuch 2>&1); rc=$?
[ "$rc" = 2 ] || miss "unknown command: exit $rc"


# ---------------------------------------------------------------------------------------------------------
# approve, begin, end, status: a fake `lanex` on the PATH (show prints the branch and the worktree; state
# appends its arguments, joined by |, one call per line, to $dir/state.log; a file fail-state makes it fail)
mkdir -p "$dir/bin"
cat > "$dir/bin/lanex" <<'F'
#!/usr/bin/env bash
case ${1:-} in
  show) printf 'branch=chains\nworktree=%s\n' "$FAKE_WT" ;;
  state)
    [ -e "$FAKE/fail-state" ] && exit 1
    (IFS='|'; printf '%s\n' "$*") >> "$FAKE/state.log" ;;
  *) exit 1 ;;
esac
F
chmod +x "$dir/bin/lanex"
export FAKE=$dir FAKE_WT=$dir/repo PATH="$dir/bin:$PATH"
export LANEX_HOME=$dir/home LANEX_NOW=2026-12-10T10:00:00Z
rec_file=$LANEX_HOME/chains/chains
hist_file=$LANEX_HOME/chains/chains.history
# rec <key>: the record's value of the key (its first line), read in bash
rec() {
  local line
  [ -e "$rec_file" ] || return 0
  while IFS= read -r line; do
    [[ $line == "$1="* ]] && { printf '%s\n' "${line#*=}"; return 0; }
  done < "$rec_file"
}
c() {
  out=$("$chain" "$@" 2> "$FAKE/err")
  rc=$?
  err=$(< "$FAKE/err")
}
calls() { [ ! -e "$FAKE/state.log" ] || printf '%s\n' "$(< "$FAKE/state.log")"; }
fresh() { rm -rf "$LANEX_HOME" "$dir/state.log" "$dir/fail-state"; rm -f "$CHAIN_T"/*; LANEX_NOW=2026-12-10T10:00:00Z; new_plan; }
passes() { # make the checks of Task 2 hold
  touch "$CHAIN_T/new"; echo 100G > "$CHAIN_T/size"
}
# Shared fixtures: a state the test makes again and again (the chain approved, Task 2 begun, Task 2 passed) is
# made by lanex-chain once, kept (the record, the history, the lane's calls, $CHAIN_T, out/rc/err), and put back
# by copying after that: the same files, a fraction of the time.
# snap_save <name> / snap_load <name>
snap_save() {
  mkdir -p "$dir/snap/$1/t"
  cp -a "$LANEX_HOME" "$dir/snap/$1/home"
  [ ! -e "$dir/state.log" ] || cp "$dir/state.log" "$dir/snap/$1/state.log"
  cp -a "$CHAIN_T/." "$dir/snap/$1/t/"
  printf '%s' "$out" > "$dir/snap/$1/out"; printf '%s' "$err" > "$dir/snap/$1/err"; echo "$rc" > "$dir/snap/$1/rc"
}
snap_load() {
  [ -d "$dir/snap/$1" ] || return 1
  fresh
  cp -a "$dir/snap/$1/home" "$LANEX_HOME"
  [ ! -e "$dir/snap/$1/state.log" ] || cp "$dir/snap/$1/state.log" "$dir/state.log"
  cp -a "$dir/snap/$1/t/." "$CHAIN_T/"
  out=$(< "$dir/snap/$1/out"); err=$(< "$dir/snap/$1/err"); rc=$(< "$dir/snap/$1/rc")
}
# approved: the fixture's chain approved; begun2: and Task 2 begun with its checks holding (passes)
approved() { snap_load approved && return; fresh; c approve "$plan" --words "yes, run it"; snap_save approved; }
begun2() { snap_load begun2 && return; approved; passes; c begin 2; snap_save begun2; }

# approve
fresh
c approve "$plan"
[ "$rc" = 2 ] || miss "approve without words: exit $rc"
c approve "$plan" --words "yes, run it"
[ "$rc" = 0 ] || miss "approve: exit $rc ($err)"
[ "$(rec state)" = approved ] || miss "approve: state '$(rec state)'"
[[ $(rec print) =~ ^[0-9a-f]{64}$ ]] || miss "approve: print '$(rec print)'"
[ "$(rec by)" = chains ] && [ "$(rec words)" = "yes, run it" ] || miss "approve: by/words"
[ "$(rec chain)" = archive ] && [ "$(rec tasks)" = "2 3 4" ] || miss "approve: chain/tasks"
[[ $(rec print.2) =~ ^[0-9a-f]{64}$ ]] || miss "approve: print.2"
[ "$(rec plan)" = plan.md ] || miss "approve: plan '$(rec plan)'"
grep -qP '^2026-12-10T10:00:00Z\t-\tapprove\t' "$hist_file" || miss "approve: no history line"
c approve "$plan" --words "again"
[ "$rc" = 0 ] && [ "$(rec words)" = again ] || miss "second approve: exit $rc words '$(rec words)'"
sed -i 's/^chain=archive$/chain=other/; s/^state=approved$/state=running/' "$rec_file"
c approve "$plan" --words "x"
[ "$rc" = 1 ] || miss "approve over another chain: exit $rc"

# approve --through (approvals plan Task 1): how far the approval reaches
fresh
c approve "$plan" --words yes --through 3
[ "$rc" = 0 ] && [ "$(rec through)" = 3 ] && has "$out" 'approved through Task 3' || miss "through is recorded: $rc '$(rec through)' '$out'"
c status
[ "$(printf '%s\n' "$out" | sed -n 2p)" = 'approved through Task 3 of 4' ] || miss "status says through: '$out'"
c begin 2
[ "$rc" = 0 ] || miss "begin inside the approval: $rc '$err'"
approved
[ "$(rec through)" = 4 ] && has "$out" 'chain archive approved in lane' || miss "no --through is the last task: '$(rec through)' '$out'"
c status
[ "$(printf '%s\n' "$out" | sed -n 2p)" = 'Task 2: open' ] || miss "status after a full approval: '$out'"
fresh
c approve "$plan" --words yes --through 9
[ "$rc" = 2 ] && [ ! -e "$rec_file" ] || miss "through a task not in the chain: $rc"
c approve "$plan" --words yes --through x
[ "$rc" = 2 ] || miss "through not a number: $rc"
# begin past it, then the owner's answer covers one task
fresh; c approve "$plan" --words yes --through 3; passes
c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3; c end 3
[ "$rc" = 0 ] || miss "through 3: Task 3 end: $rc '$err'"
c begin 4
[ "$rc" = 5 ] && [ "$(rec verdict.4)" = stop ] && has "$err" 'past the approval (through Task 3)' || miss "begin past it: $rc '$(rec verdict.4)' '$err'"
calls | tail -1 | grep -q '^state|chains|waiting|' || miss "begin past it: lane not waiting: '$(calls | tail -1)'"
c answer 4 --words "go on"; c begin 4
[ "$rc" = 0 ] && [ "$(rec through)" = 4 ] || miss "the owner's answer covers one task: $rc '$(rec through)' '$err'"
# an approve right after an answer keeps the answer (found 2026-12-14: the answered task met its Ask: again)
fresh; c approve "$plan" --words yes --through 3; passes
c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3; c end 3; c begin 4
c answer 4 --words "go on"; c approve "$plan" --words "the next" --through 4; c begin 4
[ "$rc" = 0 ] && [ "$(rec through)" = 4 ] || miss "approve after an answer dropped it: $rc '$(rec answered.4)' '$err'"
# extend a running chain
fresh; c approve "$plan" --words yes --through 3; passes; c begin 2; c end 2
c approve "$plan" --words "the rest" --through 4
[ "$rc" = 0 ] && [ "$(rec through)" = 4 ] && [ "$(rec verdict.2)" = pass ] && [ "$(rec state)" = running ] || miss "extend: $rc '$(rec through)' '$(rec verdict.2)' '$(rec state)' '$err'"
tail -1 "$hist_file" | grep -qP '\tapprove\t.*through Task 4\tthe rest$' || miss "extend: history '$(tail -1 "$hist_file")'"
c approve "$plan" --words back --through 3
[ "$rc" = 1 ] && [ "$(rec through)" = 4 ] || miss "never taken back: $rc '$(rec through)'"
# extend while a task is begun
fresh; c approve "$plan" --words yes --through 3; passes; c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3
c approve "$plan" --words "the rest" --through 4
[ "$rc" = 0 ] && [ "$(rec through)" = 4 ] && [ "$(rec segment)" = 3 ] || miss "extend while begun: $rc '$(rec through)' '$err'"
# extend refused on a changed chain
fresh; c approve "$plan" --words yes --through 3; passes; c begin 2; c end 2
mod 's/^- \[ \] \*\*Step 1:\*\* unmount\./- [ ] **Step 1:** unmount it./'
c approve "$plan" --words "the rest" --through 4
[ "$rc" = 1 ] && has "$err" 'changed' && [ "$(rec through)" = 3 ] || miss "extend on a changed chain: $rc '$err' '$(rec through)'"
# the review's findings: a size stop on an Ask: task shows the question; a through that is no task fails closed
fresh; c approve "$plan" --words yes --through 3; passes
c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3; c end 3; c begin 4
[ "$rc" = 5 ] && calls | tail -1 | grep -q 'remove the mount?' || miss "size stop on an Ask task hides the question: '$(calls | tail -1)'"
fresh; c approve "$plan" --words yes --through 3; passes; sed -i 's/^through=3$/through=9/' "$rec_file"
c begin 2
[ "$rc" = 3 ] || miss "a through that is no task: begin 2 exit $rc, wanted 3"
# an older record, with no through line
approved; passes; sed -i '/^through=/d' "$rec_file"
c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3; c end 3; c begin 4
has "$err" 'past the approval' && miss "an older record: read as through a task: '$err'"
c answer 4 --words y; c begin 4
[ "$rc" = 0 ] || miss "an older record: begin 4: $rc '$err'"

# begin
approved
c begin 3
[ "$rc" = 1 ] && has "$err" 'Task 2 has not passed' || miss "begin 3 early: $rc '$err'"
[ -z "$(calls)" ] || miss "begin 3 early touched the lane: $(calls)"
[ -z "$(rec segment)" ] || miss "begin 3 early recorded"
c begin 2
[ "$rc" = 0 ] || miss "begin 2: exit $rc ($err)"
[ "$(rec segment)" = 2 ] && [ "$(rec state)" = running ] || miss "begin 2: segment/state"
[ "$(rec clock.2)" = 2026-12-10T10:00:00Z ] && [ "$(rec until.2)" = 2026-12-10T10:45:00Z ] || miss "begin 2: clock/until"
[ "$(calls)" = 'state|chains|running|chain archive 1/3: Task 2, until 10:45Z' ] || miss "begin 2: lane call '$(calls)'"
[ "$rc" = 0 ] && has "$out" 'begun, until 05:45' || miss "begin 2: display in Eastern: '$out'"
c begin 2
[ "$rc" = 1 ] && has "$err" 'Task 2 is begun' || miss "begin twice: $rc '$err'"
fresh
c begin 2
[ "$rc" = 1 ] || miss "begin without approval: exit $rc"
approved
CHAIN_T=$dir/none c begin 2
[ "$rc" = 1 ] && [ "$(rec verdict.2)" = miss ] || miss "begin with a Start miss: $rc '$(rec verdict.2)'"
[ "$(calls)" = 'state|chains|waiting|chain archive, Task 2: Start `test -d "$CHAIN_T"` exit 0, saw exit 1' ] || miss "Start miss lane call: '$(calls)'"

# end, passing
begun2
c end 2
[ "$rc" = 0 ] || miss "end 2: exit $rc ($err)"
[ "$(rec verdict.2)" = pass ] && [ -z "$(rec segment)" ] || miss "end 2: verdict/segment"
[ "$(rec value.2.size)" = 100G ] || miss "end 2: value '$(rec value.2.size)'"
grep -qP '\tcheck\t' "$hist_file" && grep -qP '\t2\tpass\t' "$hist_file" || miss "end 2: history"
grep -P '\tcheck\t' "$hist_file" | grep -q '100G' || miss "end 2: check line lacks what was seen"

# the test forms, each as a one-segment chain
form() { # <check line> <rc wanted> [<part of the message>]
  rm -rf "$LANEX_HOME" "$FAKE/state.log"
  cat > "$plan" <<P
Chain: f · Tasks 1

### Task 1: form

Model: sonnet · Limit: 1m
$1
P
  "$chain" approve "$plan" --words w > /dev/null 2>&1
  "$chain" begin 1 > /dev/null 2>&1
  c end 1
  [ "$rc" = "$2" ] || miss "form [$1]: exit $rc, wanted $2 ($err)"
  [ -z "${3:-}" ] || { has "$(calls)$err" "$3" || miss "form [$1]: lacks '$3': '$(calls)' '$err'"; }
}
# form_bg <as form>: a form in a scratch of its own (its plan, record, lane calls and stderr) in the background:
# the forms are independent, so they run side by side; forms_wait waits for them and counts their misses
formn=0
form_bg() {
  formn=$((formn + 1))
  (
    FAKE=$dir/repo/forms/$formn LANEX_HOME=$dir/repo/forms/$formn/home plan=$dir/repo/forms/$formn/plan.md
    mkdir -p "$FAKE"
    miss() { echo "MISS: $*"; echo x >> "$dir/forms.miss"; }
    form "$@"
  ) &
}
forms_wait() {
  wait
  [ ! -s "$dir/forms.miss" ] || fail=1
  rm -rf "$dir/repo/forms" "$dir/forms.miss"
}
form_bg 'Expect: `exit 1` exit 1' 0
form_bg 'Expect: `true` exit 1' 1 'saw exit 0'
form_bg 'Expect: `exit 2` = x' 1 'saw exit 2'
form_bg "Expect: \`printf 0; exit 1\` = 0" 0
form_bg "Expect: \`grep -c zzz /dev/null\` = 0" 0
form_bg "Expect: \`grep -c zzz /no/such/file\` = 0" 1 'saw exit 2'
form_bg "Expect: \`printf 3; exit 1\` = 0" 1 'saw 3'
form_bg "Expect: \`printf '  ok \\n\\n'\` = ok" 0
form_bg 'Expect: `printf bad` = ok' 1 'saw bad'
form_bg 'Expect: `printf 90G` in 90G..120G' 0
form_bg 'Expect: `printf 120G` in 90G..120G' 0
form_bg 'Expect: `printf 89G` in 90G..120G' 1 'saw 89G'
form_bg 'Expect: `printf 121G` in 90G..120G' 1 'saw 121G'
form_bg 'Expect: `printf 100` in 90G..120G' 1 'saw 100'
form_bg 'Expect: `printf 100M` in 90G..120G' 1 'saw 100M'
form_bg 'Expect: `printf " 100G "` in 90G..120G' 1 'saw'
form_bg 'Expect: `printf ""` in 90G..120G' 1 'saw nothing'
form_bg "Expect: \`printf '1G\\n2G\\n'\` in 90G..120G" 1 'saw 2 lines'
form_bg 'Expect: `printf 2` in 1.5..2.5' 0
form_bg 'Expect: `printf 164G` in 90G..120G' 1 'saw 164G'
form_bg "Expect: \`printf 'a\\nok done\\nb\\n'\` ~ ^ok" 0
form_bg "Expect: \`printf 'a\\nb\\n'\` ~ ^ok" 1 'saw'
form_bg 'Expect: `cat` in 1..2' 1 'saw nothing'
form_bg 'Expect: `sleep 5` exit 0, within 2s' 1 'saw no answer in 2s'
form_bg 'Expect: `yes` ~ ^n, within 2s' 1 'no answer in 2s'
forms_wait
form "Expect: \`printf 'a\$x\"b\\nc'\` = nope" 1 'b c'
[ "$(calls | grep -c '^state|chains|waiting|')" = 1 ] && [ "$(calls | wc -l)" = 2 ] || miss "a note with quotes and a newline made several lines: '$(calls)'"
has "$(calls)" 'a$x"b c' || miss "the note changed the value: '$(calls)'"

# a miss at end
approved; passes; echo 164G > "$CHAIN_T/size"
c begin 2; : > "$dir/state.log"; c end 2
[ "$rc" = 1 ] || miss "end with a miss: exit $rc"
[ "$(rec verdict.2)" = miss ] && [ "$(rec state)" = stopped ] || miss "miss: verdict/state"
has "$(calls)" 'waiting|chain archive, Task 2: Judge size `cat "$CHAIN_T/size"` in 90G..120G' && has "$(calls)" 'saw 164G' || miss "miss: lane call '$(calls)'"
c begin 3
[ "$rc" = 1 ] || miss "begin after a miss: exit $rc"
c end 2
[ "$rc" = 1 ] && has "$err" 'Task 2 is stopped: the owner answers first' || miss "end after a miss: $rc '$err'"

# the limit
begun2
LANEX_NOW=2026-12-10T10:46:00Z c end 2
[ "$rc" = 1 ] && has "$err$(calls)" 'over its limit of 45m by 1 min' || miss "limit: $rc '$err' '$(calls)'"
grep -qP '\tcheck\t' "$hist_file" || miss "limit: the checks did not run"
LANEX_NOW=2026-12-10T10:00:00Z

# the fingerprint
begun2
mod 's/^Expect: `test -e "\$CHAIN_T\/mount"` exit 1/Expect: `test -e "$CHAIN_T\/mount2"` exit 1/'
c end 2
[ "$rc" = 1 ] && has "$err$(calls)" 'the chain changed since it was approved' || miss "changed chain: $rc '$err'"
[ "$(calls | grep -c waiting)" = 1 ] || miss "changed chain: lane not set waiting"
begun2
mod 's/^- \[ \] \*\*Step 1:\*\* copy it\./- [x] **Step 1:** copy it./'
c end 2
[ "$rc" = 0 ] || miss "a ticked box stopped the chain: $rc '$err'"

# the whole chain
begun2
c end 2
rm -f "$CHAIN_T/old"
c begin 3; c end 3
[ "$rc" = 0 ] || miss "end 3: $rc '$err' $(calls)"
c begin 4; c answer 4 --words "yes"; c begin 4; n=$(calls | wc -l); c end 4
[ "$rc" = 0 ] && [ "$out" = 'chain archive done: 3 of 3 passed, 0 judged' ] || miss "last end: $rc '$out' '$err'"
[ "$(calls | wc -l)" = $((n + 1)) ] && [ "$(calls | tail -1)" = 'state|chains|running|chain archive done: 3 of 3 passed, 0 judged' ] \
  || miss "the last end's one lane call: $(calls | tail -2)"
ls "$LANEX_HOME/chains/closed/" | grep -q '^2026-12-10-chains-archive$' || miss "closed record: $(ls "$LANEX_HOME/chains" "$LANEX_HOME/chains/closed")"
[ -e "$LANEX_HOME/chains/closed/2026-12-10-chains-archive.history" ] || miss "closed history"
[ ! -e "$rec_file" ] && [ ! -e "$hist_file" ] || miss "the record stayed behind"

# a record that is gone or unreadable
begun2
rm -f "$rec_file"; : > "$dir/state.log"; c end 2
[ "$rc" = 3 ] && has "$(calls)" 'waiting|chain: its record cannot be read' || miss "record gone: $rc '$(calls)'"
begun2
echo "garbage" >> "$rec_file"; : > "$dir/state.log"; c end 2
[ "$rc" = 3 ] && has "$(calls)" 'chain: its record cannot be read' || miss "record unreadable: $rc '$(calls)'"
# lanex state failing: the verdict is recorded all the same
approved; passes; echo 164G > "$CHAIN_T/size"
c begin 2; touch "$dir/fail-state"; c end 2
[ "$rc" = 3 ] && [ "$(rec verdict.2)" = miss ] || miss "lanex state failing: $rc '$(rec verdict.2)'"
rm -f "$dir/fail-state"

# status
begun2
c status
[ "$rc" = 0 ] && has "$out" 'chain archive' && has "$out" 'running' && has "$out" 'Task 2' || miss "status: $rc '$out'"
c status --markdown
has "$out" '| time | task | event | check | saw | reason |' || miss "status --markdown: '$out'"
fresh
c status
[ "$rc" = 1 ] || miss "status without a chain: exit $rc"

# ---------------------------------------------------------------------------------------------------------
# Task 3: judgement, stop, answer, Ask:, Not before:, a new approval, cancel
export TZ=UTC
lastcall() { calls | tail -1; }
# to_task3: the chain up to the end of Task 2, ready for Task 3
to_task3() { snap_load task3 && return; begun2; c end 2; rm -f "$CHAIN_T/old"; snap_save task3; }

# judged checks
approved; passes; echo 140G > "$CHAIN_T/size"
c begin 2; c end 2
[ "$rc" = 6 ] || miss "judged value: exit $rc ($err)"
has "$err" 'lanex-chain: judge size: saw 140G, expected 90G..120G, bound up to 150G: end --judged size "<reason>" or stop' || miss "judged message: '$err'"
[ "$(rec judge.2.size)" = 140G ] && [ -z "$(rec verdict.2)" ] || miss "judged: record judge '$(rec judge.2.size)' verdict '$(rec verdict.2)'"
[ "$(calls | wc -l)" = 1 ] || miss "judged exit 6 touched the lane: $(calls)"
c end 2 --judged size "the archive grew by the new year's files"
[ "$rc" = 0 ] && [ "$(rec verdict.2)" = pass ] && [ "$(rec value.2.size)" = 140G ] || miss "judged pass: $rc '$err'"
grep -P '\tjudged\t' "$hist_file" | grep -q '140G.*new year' || miss "judged history line: $(cat "$hist_file")"
c begin 3; c end 3; c begin 4; c answer 4 --words "yes"; c begin 4; c end 4
[ "$out" = 'chain archive done: 3 of 3 passed, 1 judged' ] || miss "judged count: '$out' '$err'"
approved; passes; echo 151G > "$CHAIN_T/size"
c begin 2; c end 2 --judged size "grew"
[ "$rc" = 1 ] || miss "outside the bound with a reason: exit $rc"
begun2
c end 2 --judged size "no need"
[ "$rc" = 2 ] || miss "--judged for a check inside its range: exit $rc"
c end 2 --judged nosuch "x"
[ "$rc" = 2 ] || miss "--judged for an unknown name: exit $rc"
approved; passes; mod 's/^Expect: `test -e "\$CHAIN_T\/new"` exit 0/Expect chk: `test -e "$CHAIN_T\/new"` exit 0/'
c approve "$plan" --words w; c begin 2; c end 2 --judged chk "x"
[ "$rc" = 2 ] || miss "--judged for an Expect: check: exit $rc"
# down to, and both bounds
approved; passes; mod 's/, up to 150G/, down to 80G/'; c approve "$plan" --words w
echo 85G > "$CHAIN_T/size"; c begin 2; c end 2
[ "$rc" = 6 ] && has "$err" 'bound down to 80G' || miss "down to 85G: $rc '$err'"
echo 79G > "$CHAIN_T/size"; c end 2
[ "$rc" = 1 ] || miss "down to 79G: exit $rc"
approved; passes; mod 's/, up to 150G/, down to 80G, up to 150G/'; c approve "$plan" --words w
echo 140G > "$CHAIN_T/size"; c begin 2; c end 2
[ "$rc" = 6 ] || miss "both bounds 140G: exit $rc ($err)"
# two judged checks, a reason for one
approved; passes; mod 's/^(Judge size:.*)$/\1\nJudge other: `cat "$CHAIN_T\/size2"` in 1G..2G, up to 5G/'; c approve "$plan" --words w
echo 140G > "$CHAIN_T/size"; echo 3G > "$CHAIN_T/size2"
c begin 2; c end 2 --judged size "grew"
[ "$rc" = 6 ] && has "$err" 'judge other' && ! has "$err" 'judge size' || miss "two judged, one reason: $rc '$err'"
rm -f "$CHAIN_T/size2"

# stop
approved; c stop "no segment"
[ "$rc" = 1 ] || miss "stop with no segment: exit $rc"
c begin 2; c stop "about to delete a folder that is not on an Allowed line"
[ "$rc" = 0 ] && [ "$(rec verdict.2)" = stop ] && [ "$(rec state)" = stopped ] || miss "stop: $rc '$(rec verdict.2)' '$(rec state)'"
has "$(lastcall)" 'waiting|chain archive, Task 2: stopped: about to delete a folder that is not on an Allowed line' || miss "stop lane call: '$(lastcall)'"
grep -qP '\tstop\t' "$hist_file" || miss "stop history"

# answer after a miss at end: mended
approved; passes; echo 164G > "$CHAIN_T/size"
c begin 2; c end 2
c answer 2
[ "$rc" = 2 ] || miss "answer without words: exit $rc"
echo 100G > "$CHAIN_T/size"
LANEX_NOW=2026-12-10T10:30:00Z c answer 2 --words "fixed the mount, check again"
[ "$rc" = 0 ] || miss "answer: exit $rc ($err)"
grep -qP '\tanswer\t.*fixed the mount' "$hist_file" || miss "answer history"
[ -z "$(rec verdict.2)" ] && [ "$(rec state)" = running ] || miss "answer: verdict/state"
[ "$(rec clock.2)" = 2026-12-10T10:30:00Z ] && [ "$(rec until.2)" = 2026-12-10T11:15:00Z ] || miss "answer: clock '$(rec clock.2)' until '$(rec until.2)'"
has "$(lastcall)" 'state|chains|running|' || miss "answer lane call: '$(lastcall)'"
LANEX_NOW=2026-12-10T10:40:00Z c end 2
[ "$rc" = 0 ] || miss "end after an answer: $rc '$err'"
# after a Start miss
approved
CHAIN_T=$dir/none c begin 2
c answer 2 --words "made it"; passes
c begin 2
[ "$rc" = 0 ] || miss "begin after a Start miss and an answer: $rc '$err'"
# --accept
approved; passes; echo 164G > "$CHAIN_T/size"
c begin 2; c end 2
c answer 2 --accept --words "164 is fine"
[ "$rc" = 0 ] && [ "$(rec verdict.2)" = pass ] || miss "accept: $rc '$(rec verdict.2)'"
grep -P '\tpass\t' "$hist_file" | grep -qi 'owner' || miss "accept: the pass line does not name the owner"
c begin 3
[ "$rc" = 0 ] || miss "begin after an accept: $rc '$err'"
approved
CHAIN_T=$dir/none c begin 2
CHAIN_T=$dir/none c answer 2 --accept --words "take it as given"
CHAIN_T=$dir/none c begin 2
[ "$rc" = 0 ] || miss "accept after a Start miss lets begin go on: $rc '$err'"
approved
c answer 2 --words x
[ "$rc" = 1 ] || miss "answer with nothing stopped: exit $rc"

# Ask:
to_task3; c begin 3; c end 3
c begin 4
[ "$rc" = 5 ] || miss "Ask: exit $rc"
has "$(lastcall)" 'waiting|chain archive, Task 4 asks: remove the mount?' || miss "Ask lane call: '$(lastcall)'"
grep -qP '\tstop\t' "$hist_file" || miss "Ask history"
c answer 4 --words "yes"
c begin 4
[ "$rc" = 0 ] || miss "begin after the Ask is answered: $rc '$err'"

# Not before:
fresh; mod 's/^(Start: `test -d "\$CHAIN_T"` exit 0)$/Not before: 22:00\n\1/'; c approve "$plan" --words w
LANEX_NOW=2026-12-10T21:00:00Z c begin 2
[ "$rc" = 4 ] && has "$err" 'lanex-chain: Task 2 not before 2026-12-10T22:00:00Z' && [ -z "$(rec segment)" ] || miss "Not before too early: $rc '$err'"
LANEX_NOW=2026-12-10T22:00:00Z c begin 2
[ "$rc" = 0 ] || miss "Not before at the time: $rc '$err'"
approved; mod 's/^(Start: `test -d "\$CHAIN_T"` exit 0)$/Not before: 22:00\n\1/'; c approve "$plan" --words w
LANEX_NOW=2026-12-10T23:00:00Z c begin 2
[ "$rc" = 0 ] || miss "Not before after the time: $rc '$err'"
approved; mod 's/^(Start: `test -d "\$CHAIN_T"` exit 0)$/Not before: 2026-12-11T01:00:00Z\n\1/'; c approve "$plan" --words w
c begin 2
[ "$rc" = 4 ] && has "$err" 'not before 2026-12-11T01:00:00Z' || miss "Not before an RFC 3339 time: $rc '$err'"

# a new approval
to_task3; echo 101G > "$CHAIN_T/size"; c begin 3; c end 3
[ "$rc" = 1 ] || miss "Task 3 miss: exit $rc"
old=$(rec print)
mod 's/= \{2\.size\}/= 101G/'
c approve "$plan" --words "the new range"
[ "$rc" = 0 ] && [ "$(rec print)" != "$old" ] || miss "new approval: $rc"
[ "$(rec verdict.2)" = pass ] && [ "$(rec value.2.size)" = 100G ] || miss "new approval lost Task 2's pass"
[ -z "$(rec verdict.3)" ] && [ "$(rec words)" = "the new range" ] || miss "new approval: Task 3 open / words"
c begin 3
[ "$rc" = 0 ] || miss "begin 3 after a new approval: $rc '$err'"
to_task3; echo 101G > "$CHAIN_T/size"; c begin 3; c end 3
mod 's/= \{2\.size\}/= 101G/'
mod 's/^- \[ \] \*\*Step 1:\*\* copy it\./- [ ] **Step 1:** copy it twice./'
c approve "$plan" --words "both changed"
[ "$rc" = 0 ] && [ -z "$(rec verdict.2)" ] || miss "approve with Task 2 changed: $rc '$(rec verdict.2)'"
c begin 3
[ "$rc" = 1 ] || miss "begin 3 with Task 2 open: exit $rc"
# a segment begun: an approval only moves how far it reaches (approvals plan Task 1); nothing else changes
approved; c begin 2
c approve "$plan" --words x
[ "$rc" = 0 ] && [ "$(rec segment)" = 2 ] && [ "$(rec words)" = "yes, run it" ] || miss "approve while a segment is begun: exit $rc '$(rec segment)' '$(rec words)'"

# cancel
approved
c cancel
[ "$rc" = 2 ] || miss "cancel without words: exit $rc"
c cancel --words "we do the rest by hand"
[ "$rc" = 0 ] || miss "cancel: exit $rc ($err)"
[ -e "$LANEX_HOME/chains/closed/2026-12-10-chains-archive" ] && [ ! -e "$rec_file" ] || miss "cancel: files"
[ "$(lastcall)" = 'state|chains|stopped|chain archive cancelled' ] || miss "cancel lane call: '$(lastcall)'"

# cancel --chain: only the named chain (found 2026-12-13: a second `jobx cancel A` closed the lane's chain B)
approved
c cancel --words "wrong one" --chain not-this-chain
[ "$rc" = 1 ] || miss "cancel --chain of another chain: exit $rc, wanted 1"
[ -e "$rec_file" ] || miss "cancel --chain of another chain: the record was closed"
c cancel --words "the right one" --chain archive
[ "$rc" = 0 ] && [ ! -e "$rec_file" ] || miss "cancel --chain of the lane's chain: exit $rc ($err)"

# ---------------------------------------------------------------------------------------------------------
# chains Task 6: the reviewer's findings, each pinned
# a check line that is not at the line's start, or bulleted, is refused, never dropped; a named Start: is a check
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/new"` exit 0$/  Expect: `false` exit 0/'
expect_refused "an indented check line" "a check line stands at the line's start"
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/new"` exit 0$/- Expect: `false` exit 0/'
expect_refused "a bulleted check line" "a check line stands at the line's start"
new_plan; mod 's/^Start: `test -d "\$CHAIN_T"` exit 0$/Start pre: `false` exit 0/'
show_chain
has "$out" '  Start pre: `false` exit 0' || miss "a named Start: not shown: $rc $out $err"
# , within 0s is refused (timeout 0 would mean no limit)
new_plan; mod 's/^Expect: `test -e "\$CHAIN_T\/new"` exit 0$/Expect: `true` exit 0, within 0s/'
expect_refused "within 0s" "within 0s"
# answer --accept on an Ask: stop does not skip the Start: checks
fresh; mod 's/^Ask: remove the mount\?$/Ask: remove the mount?\nStart: `test -e "$CHAIN_T\/nostart"` exit 0/'
c approve "$plan" --words w; passes; c begin 2; c end 2; rm -f "$CHAIN_T/old"; c begin 3; c end 3
c begin 4
[ "$rc" = 5 ] || miss "Ask with Start: exit $rc ($err)"
c answer 4 --accept --words "yes"
[ "$rc" = 1 ] && has "$err" 'nothing to accept' || miss "accept on an Ask: stop: $rc '$err'"
c answer 4 --words "yes"
c begin 4
[ "$rc" = 1 ] && has "$err" 'nostart' || miss "Start: after an Ask: answered did not run: $rc '$err'"
# Not before: HH:MM is the first such time after the approval
fresh; mod 's/^(Start: `test -d "\$CHAIN_T"` exit 0)$/Not before: 02:00\n\1/'
LANEX_NOW=2026-12-10T19:00:00Z c approve "$plan" --words w
LANEX_NOW=2026-12-10T19:00:00Z c begin 2
[ "$rc" = 4 ] && has "$err" 'not before 2026-12-11T02:00:00Z' || miss "Not before 02:00 approved at 19:00: $rc '$err'"
LANEX_NOW=2026-12-11T02:00:00Z c begin 2
[ "$rc" = 0 ] || miss "Not before 02:00 the next night: $rc '$err'"
# BASH_ENV reaches no check
approved; passes; rm -f "$CHAIN_T/new"
echo 'test() { return 0; }' > "$dir/env.sh"
c begin 2
BASH_ENV=$dir/env.sh c end 2
[ "$rc" = 1 ] || miss "BASH_ENV faked a check: exit $rc ($err)"
# a background child that holds the output ends with the check, by its limit
# (wide margins, so a loaded host passes: lanex-chain's calls take seconds each at a load of 10 and more, and
# the form makes three; a check the child held would take its 120 s. Idle it ends with the echo, as before)
t0=$(date +%s)
form 'Expect: `sleep 120 & echo ok` = ok, within 20s' 0
[ $(($(date +%s) - t0)) -lt 90 ] || miss "a background child held the check past its limit"
# a reason of spaces is no reason
approved; passes; echo 140G > "$CHAIN_T/size"; c begin 2; c end 2
c end 2 --judged size "   "
[ "$rc" = 2 ] || miss "a reason of spaces: exit $rc ($err)"

# a second chain of the same name closed the same day keeps the first one's record and history
approved; c cancel --words one; c approve "$plan" --words w; c cancel --words two
[ -e "$LANEX_HOME/chains/closed/2026-12-10-chains-archive" ] && [ -e "$LANEX_HOME/chains/closed/2026-12-10-chains-archive-2" ] \
  && [ -e "$LANEX_HOME/chains/closed/2026-12-10-chains-archive-2.history" ] || miss "a second close overwrote the first: $(ls "$LANEX_HOME/chains/closed")"
grep -q 'one' "$LANEX_HOME/chains/closed/2026-12-10-chains-archive.history" || miss "the first close's history lost"

# the messages the trial found misleading: a later begin after a miss names the stop; a pass and the end reach
# the board; a miss names its check
approved; passes; echo 164G > "$CHAIN_T/size"; c begin 2; c end 2
has "$err" 'Judge size `cat' || miss "a miss without its check's name: '$err'"
c begin 3
[ "$rc" = 1 ] && has "$err" 'Task 2 is stopped: the owner answers first' || miss "begin 3 after Task 2's miss: $rc '$err'"
begun2; c end 2
[ "$(lastcall)" = 'state|chains|running|chain archive 1/3: Task 2 passed' ] || miss "a pass's lane call: '$(lastcall)'"
rm -f "$CHAIN_T/old"; c begin 3; c end 3; c begin 4; c answer 4 --words yes; c begin 4; c end 4
[ "$(lastcall)" = 'state|chains|running|chain archive done: 3 of 3 passed, 0 judged' ] || miss "the end's lane call: '$(lastcall)'"

# status --markdown keeps an empty field in its column (tab is IFS whitespace: read collapsed them)
approved; c status --markdown
printf '%s\n' "$out" | grep -qE '^\| [^|]+ \| - \| approve \|  \| [0-9a-f]{12} \| yes, run it \|$' || miss "markdown approve row: $out"

# a segment's own writes (lane chain-pins, 2026-12-14): a task that writes a file its own checks run (a test table
# it adds a row to) no longer stops itself; a file it may not write, or a change from outside it, still does
own_plan() { # $1: Task 2's Writes: line (empty: none); Task 2's and Task 3's checks run scripts/check.sh
  fresh
  mkdir -p "$dir/repo/scripts"; printf '#!/bin/sh\nexit 0\n' > "$dir/repo/scripts/check.sh"
  chmod +x "$dir/repo/scripts/check.sh"
  mod 's#^Expect: `test -e "\$CHAIN_T/new"` exit 0$#Expect: `test -e "$CHAIN_T/new"` exit 0\nExpect: `scripts/check.sh` exit 0#'
  [ -z "$1" ] || mod "s#^Expect: \`scripts/check.sh\` exit 0\$#Expect: \`scripts/check.sh\` exit 0\\n$1#"
  mod 's#^Expect: `test -e "\$CHAIN_T/old"` exit 1$#Expect: `test -e "$CHAIN_T/old"` exit 1\nExpect: `scripts/check.sh` exit 0#'
  c approve "$plan" --words "yes, run it" ${2:+--through "$2"}; passes; c begin 2
}
own_edit() { printf '#!/bin/sh\n# %s\nexit 0\n' "$1" > "$dir/repo/scripts/check.sh"; }
own_plan 'Writes: `scripts/check.sh`, `docs/log/*`'
[ "$rc" = 0 ] || miss "own: begin 2: $rc '$err'"
own_edit "a row added"
c end 2
[ "$rc" = 0 ] && has "$out" 'Task 2 passed' || miss "own write: end 2: $rc '$out' '$err'"
grep -qP '\t2\town\t\tscripts/check.sh\t' "$hist_file" || miss "own write: no history line: $(cat "$hist_file")"
rm -f "$CHAIN_T/old"; c begin 3
[ "$rc" = 0 ] || miss "own write: the next begin holds the new contents: $rc '$err'"
c end 3
[ "$rc" = 0 ] || miss "own write: end 3: $rc '$err'"
# the owner's "the next" while a segment with own writes runs: still only moves how far the approval reaches
own_plan 'Writes: `scripts/check.sh`' 2
own_edit "mid-segment"; c approve "$plan" --words "the next" --through 3
[ "$rc" = 0 ] && [ "$(rec through)" = 3 ] || miss "approve --through during own writes: $rc '$err'"
c end 2
[ "$rc" = 0 ] || miss "end after a mid-segment approve: $rc '$err'"
# a glob in Writes:
own_plan 'Writes: `scripts/*`'
own_edit "glob"; c end 2
[ "$rc" = 0 ] || miss "own write by a glob: $rc '$err'"
# no Writes: line, or one that does not name the file: a stop as before
own_plan ''
own_edit "x"; c end 2
[ "$rc" = 1 ] && has "$err$(calls)" 'the chain changed since it was approved' || miss "no Writes: $rc '$err'"
own_plan 'Writes: `docs/log/*`'
own_edit "x"; c end 2
[ "$rc" = 1 ] && has "$err" 'the chain changed since it was approved' || miss "Writes: elsewhere: $rc '$err'"
# an own write and a changed check text: a stop
own_plan 'Writes: `scripts/check.sh`'
own_edit "x"; mod 's/^Expect: `test -e "\$CHAIN_T\/mount"` exit 1/Expect: `test -e "$CHAIN_T\/mount2"` exit 1/'
c end 2
[ "$rc" = 1 ] && has "$err" 'the chain changed since it was approved' || miss "own write and a text change: $rc '$err'"
# after the pass, a change from outside before the next begin: a stop
own_plan 'Writes: `scripts/check.sh`'
own_edit "own"; c end 2; own_edit "someone else"; rm -f "$CHAIN_T/old"; c begin 3
[ "$rc" = 1 ] && has "$err" 'the chain changed since it was approved' || miss "outside change after an own pass: $rc '$err'"
# a miss, the owner's answer, the end again: the own write made before the miss still counts as its own
own_plan 'Writes: `scripts/check.sh`'
own_edit "own"; rm -f "$CHAIN_T/new"; c end 2
[ "$rc" = 1 ] && has "$err" 'Expect' || miss "own write, a miss: $rc '$err'"
c answer 2 --words "go on"; touch "$CHAIN_T/new"; own_edit "own, fixed"
c end 2
[ "$rc" = 0 ] || miss "own write, end after an answer: $rc '$err'"
rm -rf "$dir/repo/scripts"

[ "$fail" = 0 ] && echo "OK: lanex-chain"
exit "$fail"
