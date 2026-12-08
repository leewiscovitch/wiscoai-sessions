#!/usr/bin/env bash
# Tests the Go lanex's hooks: each event's JSON (as hooks.md shows it) fed to `lanex hook <event>` from a lane's
# worktree, the state it leaves; no lane, no board, no network, bad input: exit 0, nothing printed; pending
# writes sent later or dropped; `lanex ask`.
# Usage: tests/go/hook_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the board says what a session does only if its hooks never fail it and never block it (Review Focus 3).
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export LANEX_BOOT_ID=boot-1 LANEX_SESSION_PID=4242
new_board
repo="$tmp/proj"
git init -q -b main "$repo"
git -C "$repo" commit -q --allow-empty -m first
wt=$("$lanex" open one --repo "$repo" --task "a task" 2> /dev/null)
[ -d "$wt" ] || { miss "open failed"; finish; }

# ev <event name> <session> <cwd> [extra JSON fields]: an event's JSON
ev() { printf '{"session_id":"%s","transcript_path":"/x/%s.jsonl","cwd":"%s","hook_event_name":"%s"%s}' "$2" "$2" "$3" "$1" "${4:-}"; }
# hook <event> <json>: runs the hook from the worktree; its output in $out, its exit checked 0
hook() {
  out=$(cd "$wt" && printf '%s' "$2" | "$lanex" hook "$1" 2>&1)
  local e=$?
  [ "$e" -eq 0 ] || miss "hook $1 exited $e ($out)"
  [ -z "$out" ] || miss "hook $1 printed: $out"
}
st() { board_kv lanes/one state; }

# start: running, the session, host, boot, pid
hook start "$(ev SessionStart abc "$wt" ',"source":"startup"')"
[ "$(st)" = running ] || miss "start: state '$(st)'"
[ "$(board_kv lanes/one session)" = abc ] || miss "start: session="
[ "$(board_kv lanes/one host)" = host-test ] || miss "start: host="
[ "$(board_kv lanes/one boot)" = boot-1 ] || miss "start: boot="
[ "$(board_kv lanes/one pid)" = 4242 ] || miss "start: pid="
[ "$(git --git-dir="$tmp/primary.git" log -1 --format='%s|%an' main)" = "hook-start one|one" ] || miss "start: subject"
n=$(board_commits)
hook start "$(ev SessionStart abc "$wt")"
[ "$(board_commits)" -eq "$n" ] || miss "start again: a commit"

# ask: waiting, the dialog's questions joined
hook ask "$(ev PreToolUse abc "$wt" ',"tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"Wipe host-c?","header":"Wipe","options":[],"multiSelect":false},{"question":"And host-d?"}]}')"
[ "$(st)" = waiting ] || miss "ask: state '$(st)'"
[ "$(board_kv lanes/one question)" = "Wipe host-c? / And host-d?" ] || miss "ask: question '$(board_kv lanes/one question)'"
[ -n "$(board_kv lanes/one asked)" ] || miss "ask: asked="
# turn-end leaves waiting alone
hook turn-end "$(ev Stop abc "$wt" ',"stop_hook_active":false')"
[ "$(st)" = waiting ] || miss "turn-end on waiting: state '$(st)'"
# prompt: running, the question gone
hook prompt "$(ev UserPromptSubmit abc "$wt" ',"prompt":"go on"')"
[ "$(st)" = running ] || miss "prompt: state '$(st)'"
[ -z "$(board_kv lanes/one question)" ] || miss "prompt: question= kept"
# turn-end: idle; a second one makes no commit
hook turn-end "$(ev Stop abc "$wt" ',"stop_hook_active":false')"
[ "$(st)" = idle ] || miss "turn-end: state '$(st)'"
n=$(board_commits)
hook turn-end "$(ev Stop abc "$wt" ',"stop_hook_active":false')"
[ "$(board_commits)" -eq "$n" ] || miss "turn-end twice: a commit"
hook prompt "$(ev UserPromptSubmit abc "$wt")"
[ "$(st)" = running ] || miss "prompt on idle: state '$(st)'"

# found by session: the session's folder outside the worktree
hook turn-end "$(ev Stop abc /)"
[ "$(st)" = idle ] || miss "by session: state '$(st)'"
hook prompt "$(ev UserPromptSubmit abc /)"

# another session in the lane's folder is left alone (but for start)
n=$(board_commits)
hook turn-end "$(ev Stop xyz "$wt")"
[ "$(board_commits)" -eq "$n" ] || miss "another session: a commit"
[ "$(st)" = running ] || miss "another session: state '$(st)'"

# a subagent's turn-end is ignored; its question is not
hook turn-end "$(ev Stop abc "$wt" ',"agent_id":"sub1","agent_type":"x"')"
[ "$(st)" = running ] || miss "subagent turn-end: state '$(st)'"
hook ask "$(ev PreToolUse abc "$wt" ',"agent_id":"sub1","tool_input":{"questions":[{"question":"From a subagent?"}]}')"
[ "$(st)" = waiting ] || miss "subagent ask: state '$(st)'"
hook prompt "$(ev PostToolUse abc "$wt" ',"tool_name":"AskUserQuestion"')"

# end: clear writes nothing; any other reason stops it; stopped is left alone by prompt
n=$(board_commits)
hook end "$(ev SessionEnd abc "$wt" ',"reason":"clear"')"
[ "$(board_commits)" -eq "$n" ] || miss "end clear: a commit"
hook end "$(ev SessionEnd abc "$wt" ',"reason":"other"')"
[ "$(st)" = stopped ] || miss "end: state '$(st)'"
[ "$(board_kv lanes/one note)" = "session ended" ] || miss "end: note"
[ -z "$(board_kv lanes/one session)" ] || miss "end: session= kept"
hook prompt "$(ev UserPromptSubmit abc "$wt")"
[ "$(st)" = stopped ] || miss "prompt on stopped: state '$(st)'"
# start on a stopped lane: running again, the new session
hook start "$(ev SessionStart def "$wt")"
[ "$(st)" = running ] || miss "start on stopped: state '$(st)'"
[ "$(board_kv lanes/one session)" = def ] || miss "start on stopped: session="
"$lanex" state one 'done' > /dev/null 2>&1
hook end "$(ev SessionEnd def "$wt" ',"reason":"other"')"
[ "$(st)" = 'done' ] || miss "end on done: state '$(st)'"
"$lanex" state one running > /dev/null 2>&1

# hook_no_lane: from a folder of no lane, nothing at all
n=$(board_commits)
out=$(cd "$tmp" && ev Stop zzz "$tmp" | "$lanex" hook turn-end 2>&1)
e=$?
[ "$e" -eq 0 ] && [ -z "$out" ] || miss "no lane: exit $e, printed '$out'"
[ "$(board_commits)" -eq "$n" ] || miss "no lane: a commit"
# no board, bad input, no input, an unknown event: exit 0, nothing printed
for c in "env LANEX_HOME=$tmp/none $lanex hook start" "$lanex hook prompt" "$lanex hook flying"; do
  out=$(cd "$wt" && echo 'not json {' | $c 2>&1)
  e=$?
  [ "$e" -eq 0 ] && [ -z "$out" ] || miss "'$c': exit $e, printed '$out'"
done
out=$(cd "$wt" && "$lanex" hook start < /dev/null 2>&1)
[ -z "$out" ] || miss "no input: printed '$out'"

# hook_offline: the primary away: exit 0 within 2 s, a line in pending; back, list sends it
mv "$tmp/primary.git" "$tmp/away.git"
t0=$(date +%s%N)
hook turn-end "$(ev Stop def "$wt")"
ms=$((($(date +%s%N) - t0) / 1000000))
[ "$ms" -lt 2000 ] || miss "offline: took $ms ms"
[ -s "$LANEX_HOME/pending" ] || miss "offline: nothing in pending"
mv "$tmp/away.git" "$tmp/primary.git"
"$lanex" list > /dev/null 2>&1
[ "$(st)" = idle ] || miss "offline: not sent by list: state '$(st)'"
[ -s "$LANEX_HOME/pending" ] && miss "offline: pending not emptied: $(cat "$LANEX_HOME/pending")"

# pending_stale: set stopped by hand before the flush: the pending write is dropped
hook prompt "$(ev UserPromptSubmit def "$wt")"
mv "$tmp/primary.git" "$tmp/away.git"
hook turn-end "$(ev Stop def "$wt")"
mv "$tmp/away.git" "$tmp/primary.git"
board_put lanes/one "$(git --git-dir="$tmp/primary.git" show main:lanes/one | sed 's/^state=.*/state=stopped/')"
"$lanex" list > /dev/null 2>&1
[ "$(st)" = stopped ] || miss "pending_stale: state '$(st)'"
[ -s "$LANEX_HOME/pending" ] && miss "pending_stale: pending not emptied"

# the lock held by another lanex: the hook gives up in time and leaves its write in pending
"$lanex" state one running > /dev/null 2>&1
exec 9> "$LANEX_HOME/lock"
flock 9
t0=$(date +%s%N)
hook turn-end "$(ev Stop def "$wt")"
ms=$((($(date +%s%N) - t0) / 1000000))
flock -u 9
exec 9>&-
[ "$ms" -lt 2500 ] || miss "locked: took $ms ms"
[ -s "$LANEX_HOME/pending" ] || miss "locked: nothing in pending"
"$lanex" list > /dev/null 2>&1
[ "$(st)" = idle ] || miss "locked: not sent later: state '$(st)'"

# lanex ask: waiting with the question; no text, exit 2
is 0 "$lanex" ask "a question in plain text" --lane one
[ "$(st)" = waiting ] || miss "ask: state '$(st)'"
[ "$(board_kv lanes/one question)" = "a question in plain text" ] || miss "ask: question"
is 2 "$lanex" ask --lane one

finish
