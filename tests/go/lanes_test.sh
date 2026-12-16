#!/usr/bin/env bash
# Tests the Go lanex's lanes on the git board: open, state, show, log, the lane found from the folder, odd texts.
# tests/lanex_lanes_test.sh's cases, set up on a board; the board's own columns are tests/go/board_test.sh's.
# Usage: tests/go/lanes_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the nine old commands keep their arguments, messages and exit codes (the plan's Global Constraints).
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
new_board
repo="$tmp/proj"
git init -q -b main "$repo"
mkdir -p "$repo/.lanex"
# shellcheck disable=SC2016  # the hook's own $1
printf '#!/usr/bin/env bash\ntouch "$1/opened"\n' > "$repo/.lanex/open"
chmod +x "$repo/.lanex/open"
git -C "$repo" add -A
git -C "$repo" commit -q -m first

# open_makes_worktree, open_path
wt=$("$lanex" open pxe --repo "$repo" --task "an install" --model sonnet)
[ "$wt" = "$repo-pxe" ] || miss "open: printed '$wt', wanted $repo-pxe"
[ "$(git -C "$repo-pxe" branch --show-current)" = pxe ] || miss "open: branch is not pxe"
[ "$(board_kv lanes/pxe repo)" = proj ] || miss "open_path: repo= is '$(board_kv lanes/pxe repo)', wanted proj"
[ "$(board_kv lanes/pxe state)" = queued ] || miss "open: state is '$(board_kv lanes/pxe state)', wanted queued"
[ "$(board_kv lanes/pxe host)" = host-test ] || miss "open: host= is not this host"
[ "$(board_kv lanes/pxe task)" = "an install" ] || miss "open: task="
grep -qx "proj $repo" "$LANEX_HOME/repos" || miss "open_path: repos lacks 'proj $repo': $(cat "$LANEX_HOME/repos")"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format='%s|%an' main)" = "open pxe|pxe" ] || miss "open: subject or author"
is 1 "$lanex" open pxe --repo "$repo"
git -C "$repo" branch other
is 1 "$lanex" open other --repo "$repo"
mkdir "$repo-folder"
is 1 "$lanex" open folder --repo "$repo"
is 2 "$lanex" open 'Bad Lane' --repo "$repo"
is 2 "$lanex" open nolane --repo "$tmp"
is 2 "$lanex" open nolane --repo "$wt"
is 2 "$lanex" open nolane --repo nosuchrepo
board_has lanes/nolane && miss "open: a refused open left a lane record"
# a repo by its name, once repos knows it
wt2=$("$lanex" open byname --repo proj --task "by name")
[ "$wt2" = "$repo-byname" ] || miss "open by name: printed '$wt2'"

# open_runs_repo_hook
[ -e "$wt/opened" ] || miss "open: .lanex/open did not run"

# lane_from_folder
(cd "$wt" && "$lanex" claim host-a --for x) || miss "claim from the worktree failed"
[ "$(board_kv claims/host-a lane)" = pxe ] || miss "lane_from_folder: host-a not held by pxe"
mkdir -p "$wt/sub/dir"
(cd "$wt/sub/dir" && "$lanex" claim host-b --for y) || miss "claim from below the worktree failed"
[ "$(board_kv claims/host-b lane)" = pxe ] || miss "lane_from_folder: host-b not held by pxe"
"$lanex" release host-b

# no_lane_outside
is 2 bash -c "cd / && '$lanex' claim host-b"
has "which lane?"
is 2 bash -c "cd '$repo' && '$lanex' state waiting x"

# state: every state, open stored as queued, the note and since
is 0 "$lanex" state pxe waiting "wipe host-a?"
[ "$(board_kv lanes/pxe state)" = waiting ] || miss "state: not waiting"
[ "$(board_kv lanes/pxe note)" = "wipe host-a?" ] || miss "state: note"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "state pxe waiting" ] || miss "state: subject"
(cd "$wt" && "$lanex" state running) || miss "state from the folder failed"
[ "$(board_kv lanes/pxe state)" = running ] || miss "state_from_folder: not running"
[ -z "$(board_kv lanes/pxe note)" ] || miss "state: a state without a note keeps the old note"
"$lanex" state pxe open "after lane x" || miss "state open failed"
[ "$(board_kv lanes/pxe state)" = queued ] || miss "state open: not stored as queued"
[ "$(board_kv lanes/pxe note)" = "after lane x" ] || miss "state open: note"
for st in running waiting idle paused stopped lost 'done' queued; do
  is 0 "$lanex" state pxe "$st"
  [ "$(board_kv lanes/pxe state)" = "$st" ] || miss "state $st: not stored"
done
"$lanex" state pxe running > /dev/null 2>&1
is 2 "$lanex" state pxe flying
has "bad state 'flying'"
is 2 "$lanex" state nolane running
has "unknown lane 'nolane'"
is 2 "$lanex" state
has "usage: lanex state [<lane>] <state>"
# quiet_until: a long run said so (bin/lanex-watch is silent on QUIET until then); any later state drops it
is 0 "$lanex" state pxe running "a long run" --quiet-until 90m
qu=$(board_kv lanes/pxe quiet_until)
d=$(( $(date -d "$qu" +%s) - $(date +%s) ))
[ "$d" -gt 5300 ] && [ "$d" -le 5400 ] || miss "quiet_until: 90m is '$qu'"
[ "$(board_kv lanes/pxe note)" = "a long run" ] || miss "quiet_until: note"
is 0 "$lanex" state pxe --quiet-until 2h running
is 0 "$lanex" state pxe running --quiet-until 2026-12-31T10:00Z
[ "$(board_kv lanes/pxe quiet_until)" = 2026-12-31T10:00:00Z ] || miss "quiet_until: a time stored"
"$lanex" show pxe | grep -q '^quiet_until=2026-12-31T10:00:00Z$' || miss "quiet_until: not in show"
is 0 "$lanex" state pxe running "back"
[ -z "$(board_kv lanes/pxe quiet_until)" ] || miss "quiet_until: kept by a later state"
is 2 "$lanex" state pxe waiting "q?" --quiet-until 1h
has "--quiet-until goes with running"
is 2 "$lanex" state pxe running --quiet-until soon
has "bad time 'soon'"
is 2 "$lanex" state pxe running --quiet-until
"$lanex" state pxe running > /dev/null 2>&1

# odd_values: = quotes $( ) and a newline, whole in show
# shellcheck disable=SC2016  # the $(d) is the text itself
odd='a=b "c" $(d) second line'
"$lanex" state pxe waiting $'a=b "c" $(d)\nsecond line' || miss "odd_values: state failed"
[ "$(board_kv lanes/pxe note)" = "$odd" ] || miss "odd_values: stored as '$(board_kv lanes/pxe note)'"
"$lanex" show pxe | grep -qxF "note=$odd" || miss "odd_values: show: $("$lanex" show pxe)"
"$lanex" state pxe running > /dev/null 2>&1

# show
out=$("$lanex" show pxe)
case $out in *"task=an install"*) ;; *) miss "show: no task line" ;; esac
case $out in *"worktree=$repo-pxe"*) ;; *) miss "show: no worktree line" ;; esac
case $out in *"branch=pxe"*) ;; *) miss "show: no branch line" ;; esac
case $out in *"repo=proj"*) ;; *) miss "show: repo= not the name" ;; esac
case $out in *"host-a is held by pxe"*) ;; *) miss "show: no claim" ;; esac
echo change > "$wt/f"
git -C "$wt" add f
git -C "$wt" commit -q -m "a lane commit"
mkdir -p "$wt/docs/log"
: > "$wt/docs/log/2026-01-01-0900-pxe-old.md"
: > "$wt/docs/log/2026-01-02-0900-pxe-new.md"
: > "$wt/docs/log/2026-01-03-0900-other-x.md"
out=$("$lanex" show pxe)
case $out in *"a lane commit"*) ;; *) miss "show: lane commit missing" ;; esac
case $out in *pxe-new.md*) ;; *) miss "show: newest log entry missing" ;; esac
case $out in *pxe-old.md* | *other-x.md*) miss "show: wrong log entry listed" ;; esac
is 2 "$lanex" show nolane
(cd "$wt" && "$lanex" show > /dev/null) || miss "show from the folder failed"

# log
got=$(LANEX_NOW=2026-02-03T04:05:06Z "$lanex" log pxe-a-slug --lane pxe)
[ "$got" = "$wt/docs/log/2026-02-03-0405-pxe-a-slug.md" ] || miss "log: printed '$got'"
is 2 "$lanex" log 'Bad Slug' --lane pxe

# no_home
is 3 env LANEX_HOME=/nonexistent "$lanex" show pxe

finish
