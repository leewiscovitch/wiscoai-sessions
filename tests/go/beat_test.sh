#!/usr/bin/env bash
# Tests the Go lanex's beat: the ref pushed with no commit, a session gone or a host restarted written lost (the
# claim kept), the lane seen alive from another host, a silent host, a clock ahead, a lane never started, and the
# same check run by any writing command.
# Usage: tests/go/beat_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: after a crash or a power cut the board must be right again within minutes, by itself (Review Focus 5).
# A `sleep` stands for the session's process; it is killed by its recorded PID, never by a pattern.
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export LANEX_BOOT_ID=boot-1 LANEX_NOW=2026-12-08T15:00:00Z TZ=UTC LANEX_DISPLAY_TZ=UTC
new_board
repo="$tmp/proj"
git init -q -b main "$repo"
git -C "$repo" commit -q --allow-empty -m first
wt=$("$lanex" open one --repo "$repo" --task "a task" 2> /dev/null)
wt2=$("$lanex" open two --repo "$repo" --task "another" 2> /dev/null)
sleep 600 &
s1=$!
sleep 600 &
s2=$!
pids=("$s1" "$s2")
# shellcheck disable=SC2329  # run by the trap
stop_sleeps() { kill "${pids[@]}" 2> /dev/null; rm -rf "$tmp"; }
trap stop_sleeps EXIT
start() { # start <worktree> <session> <pid>
  (cd "$1" && printf '{"session_id":"%s","cwd":"%s","hook_event_name":"SessionStart"}' "$2" "$1" |
    LANEX_SESSION_PID=$3 "$lanex" hook start)
}
start "$wt" sess-1 "$s1"
start "$wt2" sess-2 "$s2"
"$lanex" claim tool-x --lane one > /dev/null 2>&1
[ "$(board_kv lanes/one pid)" = "$s1" ] || miss "setup: pid= not the sleep's"
st() { board_kv "lanes/$1" state; }

# beat: the ref names both lanes; no commit on the branch
n=$(board_commits)
is 0 "$lanex" beat
[ -z "$out" ] || miss "beat printed: $out"
beat=$(git --git-dir="$tmp/primary.git" cat-file blob refs/beats/host-test 2> /dev/null)
case $beat in *"lanes=one two"*) ;; *) miss "beat: the ref: '$beat'" ;; esac
case $beat in *"time=2026-12-08T15:00:00Z"*) ;; *) miss "beat: no time" ;; esac
[ "$(board_commits)" -eq "$n" ] || miss "beat: a commit on the branch"

# alive from another host
hb=$(second_home b)
out=$(LANEX_HOME=$hb LANEX_HOST=host-b "$lanex" show one)
case $out in *"alive=yes"*) ;; *) miss "alive from b: $out" ;; esac
LANEX_HOME=$hb LANEX_HOST=host-b "$lanex" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); a={l["lane"]: l["alive"] for l in d["lanes"]}; assert a == {"one": "yes", "two": "yes"}, a; assert d["beats"][0]["fresh"] is True' \
  || miss "alive in json"

# silent: the reader's clock 10 minutes on
out=$(LANEX_HOME=$hb LANEX_HOST=host-b LANEX_NOW=2026-12-08T15:10:00Z COLUMNS=100 "$lanex")
case $out in *"host-test silent since 15:00"*) ;; *) miss "silent: $out" ;; esac
# beat_future: the beat 3 minutes ahead of the reader: alive, not silent, no negative age
out=$(LANEX_HOME=$hb LANEX_HOST=host-b LANEX_NOW=2026-12-08T14:57:00Z COLUMNS=100 "$lanex")
case $out in *silent*) miss "beat_future: silent: $out" ;; esac
case $out in *" -"[0-9]*[smhd]" "*) miss "beat_future: a negative age: $out" ;; esac
printf '%s\n' "$out" | grep -Eq '^one +running +0s ' || miss "beat_future: one's line: $out"

# session gone: the sleep killed by its PID; beat writes lost, one commit, the claim kept
kill "$s1"
wait "$s1" 2> /dev/null
n=$(board_commits)
is 0 "$lanex" beat
[ "$(st one)" = lost ] || miss "gone: state '$(st one)'"
[ "$(board_kv lanes/one note)" = "session gone" ] || miss "gone: note '$(board_kv lanes/one note)'"
[ "$(board_commits)" -eq $((n + 1)) ] || miss "gone: $(($(board_commits) - n)) commits, wanted 1"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "lost one" ] || miss "gone: subject"
[ "$(board_kv claims/tool-x lane)" = one ] || miss "gone: the claim was freed"
[ "$(st two)" = running ] || miss "gone: two not running"
case $(git --git-dir="$tmp/primary.git" cat-file blob refs/beats/host-test) in *"lanes=two"*) ;; *) miss "gone: the beat still names one" ;; esac

# host restarted: the boot id changed; every running lane of the host lost
is 0 env LANEX_BOOT_ID=boot-2 "$lanex" beat
[ "$(st two)" = lost ] || miss "restart: state '$(st two)'"
[ "$(board_kv lanes/two note)" = "host restarted" ] || miss "restart: note '$(board_kv lanes/two note)'"

# never started: started= two minutes ago and no session=: lost by any writing command (the housekeeping)
"$lanex" open three --repo "$repo" > /dev/null 2>&1
board_put lanes/three "$(git --git-dir="$tmp/primary.git" show main:lanes/three | sed 's/^state=.*/state=running/'; echo 'started=2026-12-08T14:57:00Z')"
"$lanex" claim host-a --lane owner > /dev/null 2>&1
[ "$(st three)" = lost ] || miss "never started: state '$(st three)'"
[ "$(board_kv lanes/three note)" = "never started" ] || miss "never started: note"
[ "$(board_kv claims/host-a lane)" = owner ] || miss "never started: the command's own claim not made"
# another host's lanes are not its to write
board_put lanes/four $'repo=proj\nstate=running\nhost=host-b\nsession=s4\nboot=other\nsince=2026-12-08T14:00:00Z'
"$lanex" beat > /dev/null 2>&1
[ "$(st four)" = running ] || miss "another host's lane written: '$(st four)'"

# offline: exit 3
mv "$tmp/primary.git" "$tmp/away.git"
is 3 "$lanex" beat
mv "$tmp/away.git" "$tmp/primary.git"

finish
