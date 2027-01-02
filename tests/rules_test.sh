#!/usr/bin/env bash
# Checks the rule files: they exist, name nothing of one project, stay short, and keep the rules they carry.
# Run from anywhere: tests/rules_test.sh (or ./test). Exits 0 when everything holds; otherwise names each miss and exits 1.
set -u
cd "$(dirname "$0")/.." || exit 1

rules=(rules/sessions.md rules/handover.md rules/models.md rules/working.md rules/memory.md rules/lanes.md)
template=(template/AGENTS.md template/docs/log/.gitkeep template/.lanex/check)
start=rules/handover-start.md   # not imported: read only by a closing session that can start sessions; counted apart
coord=rules/coordinator.md      # not imported: read by the coordinator session; counted apart
chains=rules/chains.md          # not imported: read by a session that writes, approves or runs a chain, and by the
                                # coordinator; counted apart
docs=rules/docs.md              # imported (every session writes docs), the seventh imported file; counted apart so
                                # the six stay at their limit
fail=0
miss() { echo "MISS: $*"; fail=1; }

# 1. The files exist
for f in "${rules[@]}" "$start" "$coord" "$chains" "$docs" "${template[@]}" README.md LICENSE; do
  [ -f "$f" ] || miss "$f does not exist"
done
[ ! -f template/.lanex/check ] || [ -x template/.lanex/check ] || miss "template/.lanex/check is not executable"

# 2. Nothing lab-specific in a rule file, the template or a hook script (case-sensitive). Words as whole words; address prefixes as
#    text.
words='Lee|wiscolabx|wisco[a-z0-9]+|tofu|[Aa]nsible|Proxmox|admin'
texts='10\.42\.|192\.168\.'
for f in "${rules[@]}" "$start" "$coord" "$chains" "$docs" "${template[@]}" hooks/*; do
  [ -f "$f" ] || continue
  grep -nwE "$words" "$f" | sed "s|^|MISS: $f names something lab-specific: |" | grep . && fail=1
  grep -nE "$texts" "$f" | sed "s|^|MISS: $f names a lab address: |" | grep . && fail=1
done

# 3. At most 1826 words, the six files together (1200 for the first five, raised by what lanes.md and the lanes'
#    lines in the others added, then by the hand-over start's bullet; 1625 until the message box: lanes.md's
#    "Report to" bullet now names `lanex msg send coordinator` and `lanex msg ack`, 28 more than the 1625 held,
#    msgbus plan Task 6 Step 3; 1653 until the question's rules: lanes.md's "Stopping" bullet now says plain
#    text, never a question box, and "As the coordinator relays" with `lanex msg read --answer`, 80 more than the
#    1653 held, msgbus flow plan Task 3 Step 4; 1733 until the cards: a line each in sessions.md, lanes.md and
#    working.md, 93 more). handover-start.md: at most 560, apart;
#    docs.md: at most 200, apart; coordinator.md: at most 980, apart (its two commands and the board's routine, 692 when written; the watch's
#    lines, the attach check, the reuse of an idle session and the state refresh on a re-sent task, about 850; the cards, 980)
present=()
for f in "${rules[@]}"; do [ -f "$f" ] && present+=("$f"); done
if [ "${#present[@]}" -gt 0 ]; then
  n=$(cat "${present[@]}" | wc -w)
  limit=1826
  [ "$n" -le "$limit" ] || miss "the rule files hold $n words (at most $limit)"
fi
if [ -f "$start" ]; then
  m=$(wc -w < "$start")
  [ "$m" -le 560 ] || miss "$start holds $m words (at most 560)"
fi
if [ -f "$coord" ]; then
  c=$(wc -w < "$coord")
  [ "$c" -le 980 ] || miss "$coord holds $c words (at most 980)"
fi

if [ -f "$chains" ]; then
  h=$(wc -w < "$chains")
  [ "$h" -le 600 ] || miss "$chains holds $h words (at most 600)"
fi
if [ -f "$docs" ]; then
  d=$(wc -w < "$docs")
  [ "$d" -le 200 ] || miss "$docs holds $d words (at most 200)"
fi

# 4. Each rule is still in its file
check() {
  local f=$1; shift
  [ -f "$f" ] || return 0
  for p in "$@"; do
    grep -qiF -- "$p" "$f" || miss "$f lacks: $p"
  done
}
check rules/sessions.md 'Then your card' 'cardx take' 'cardx ready' 'cardx done' 'The repo is the memory' 'newest three entries' 'Fresh sessions over long ones' \
  'One writer per worktree' 'one file per entry' 'new entry at the top' 'Force-push'
check rules/handover.md 'Every hand-over names the model' 'fenced code block' 'A question or a hand-over, never both' \
  'say so and stop' 'in lane' 'handover-start.md'
check "$start" 'Nothing open first' '90 seconds' 'Not now' 'archive nothing' 'does not return' 'lanex state' \
  'approval follows' 'started you'
check "$coord" 'standard first message' 'send_message' 'lanex state <lane> open' '300k tokens' \
  "Let's talk about" 'End recorded' "Let's work on" 'environment_id' 'Report back' 'approve / edit / cancel' \
  'open "starting"' 'PENDING' 'QUIET' '--quiet-until' 'fewer than three tasks' 'lanex-watch --carry' \
  'lanex msg send' '--owner-words' 'nudge' 'never a question box' 'As the coordinator relays' 'plain text' \
  'The open alerts' 'unasked' 'until it passes' 'cardx waits' 'order of Ready' 'typed on the page' 'never as an answer'
# the message box (msgbus plan, Task 6): the relay goes by the box, so the old way's words are gone
# shellcheck disable=SC2016 # backticks are the text looked for, not a command
if [ -f "$coord" ] && grep -qF -- 'after `interrupt_session`' "$coord"; then
  miss "$coord still holds: after \`interrupt_session\`"
fi
check rules/handover.md "what's up?" '/whatsup'
check "$coord" '/whatsup'
check rules/models.md 'A model per task' 'Model: sonnet|opus|fable' 'Needs:' 'One model per session' 'only where they pay' \
  'chains.md'
check "$chains" 'clear path' 'Expect:' 'Judge:' 'Allowed:' 'never changes a check' 'approve / edit / cancel' \
  'never run again by itself' 'OVER' \
  'jobx submit --chain' 'jobx queue --needs-owner' 'never inside a job' 'Jobs never merge' \
  'A file it runs that the task'
# shellcheck disable=SC2016 # backticks are the text looked for, not a command
check "$docs" 'carries the header' '`summary`' '`status`' '`checked`' '`covers`' '`hosts`' '`current`' '`record`' \
  '`stale`' 'docsx map' 'docsx section' 'never whole' 'seen wrong' '`why` at once' '`path.md` "Heading"' \
  'written where it is made' '(<owner>, <date>[, <how>]: "<the words>")' 'never retold' 'host=<place>'
check rules/working.md 'every edit a commit' 'Automate, and explain' 'comes with its commands' 'The CLI comes first' 'drift' \
  'secrets in plain text' 'Never let a command hang' 'Kill by name or pattern'
check rules/lanes.md 'cardx lane' 'cardx new' 'A lane is a stream of work' 'One writer per worktree' 'Claim before you touch' 'never taken' \
  'Any free host' 'lanex merge' 'stopped' 'waiting' 'lanex close' 'lanex msg send coordinator' 'lanex msg ack' \
  'never a question box' 'plain text' 'As the coordinator relays' 'lanex msg read --answer' '--quiet-until <time>'
check template/AGENTS.md 'This repo has lanes' 'docs/log/' 'Needs:' '.lanex/check'
check rules/memory.md 'how the owner works' 'never a secret' 'promoted' 'deleted'

# this repo'"'"'s own .lanex/disposable names build/ (./test builds the Go lanex there; close must not refuse for it)
grep -qx 'build/' .lanex/disposable 2>/dev/null || { echo "FAIL: .lanex/disposable lacks build/"; fail=1; }

if [ "$fail" -eq 0 ]; then
  echo "OK: the rule files hold (${n:-0} words)"
fi
exit "$fail"
