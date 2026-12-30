#!/usr/bin/env bash
# Tests bin/lanex's lanes and the board: open, state, show, the bare board, the lane found from the folder.
# Usage: tests/lanex_lanes_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
lanex="$PWD/bin/lanex"
fail=0
miss() { echo "MISS: $*"; fail=1; }
is() { # is <expected exit> <command...>: stdout and stderr kept in $out
  local want=$1 got
  shift
  out=$("$@" 2>&1)
  got=$?
  [ "$got" -eq "$want" ] || miss "'$*' exited $got, wanted $want ($out)"
}
tmp=$(mktemp -d)
# shellcheck disable=SC2329  # run by the trap
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT
# from the temp folder: a path left empty by a failed open (git -C "" ...) never reaches this repo's checkout
cd "$tmp" || exit 1
export GIT_CEILING_DIRECTORIES=$tmp
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export LANEX_HOME="$tmp/home"
mkdir -p "$LANEX_HOME"
unset LANEX_LANE
printf 'host-a pool1\nhost-b pool1\ntool-x tools\n' > "$LANEX_HOME/things"
repo="$tmp/proj"
git init -q -b main "$repo"
mkdir -p "$repo/.lanex"
# shellcheck disable=SC2016  # the hook's own $1
printf '#!/usr/bin/env bash\ntouch "$1/opened"\n' > "$repo/.lanex/open"
chmod +x "$repo/.lanex/open"
git -C "$repo" add -A
git -C "$repo" commit -q -m first

# open_makes_worktree
wt=$("$lanex" open pxe --repo "$repo" --task "an install" --model sonnet)
[ "$wt" = "$repo-pxe" ] || miss "open: printed '$wt', wanted $repo-pxe"
[ "$(git -C "$repo-pxe" branch --show-current)" = pxe ] || miss "open: branch is not pxe"
is 1 "$lanex" open pxe --repo "$repo"
git -C "$repo" branch other
is 1 "$lanex" open other --repo "$repo"
mkdir "$repo-folder"
is 1 "$lanex" open folder --repo "$repo"
is 2 "$lanex" open 'Bad Lane' --repo "$repo"
is 2 "$lanex" open nolane --repo "$tmp"
is 2 "$lanex" open nolane --repo "$wt"
[ -e "$LANEX_HOME/lanes/nolane" ] && miss "open: a refused open left a lane file"

# open_state: a new lane shows it has no session yet, not "stopped"
"$lanex" | grep -Eq '^pxe .* open ' || miss "open_state: the board does not show pxe as open"

# open_runs_repo_hook
[ -e "$wt/opened" ] || miss "open: .lanex/open did not run"

# lane_from_folder
(cd "$wt" && "$lanex" claim host-a --for x) || miss "claim from the worktree failed"
"$lanex" list | grep -Eq '^host-a +pxe ' || miss "lane_from_folder: host-a not held by pxe"
mkdir -p "$wt/sub/dir"
(cd "$wt/sub/dir" && "$lanex" claim host-b --for y) || miss "claim from below the worktree failed"
"$lanex" list | grep -Eq '^host-b +pxe ' || miss "lane_from_folder: host-b not held by pxe"
"$lanex" release host-b

# no_lane_outside
is 2 bash -c "cd / && '$lanex' claim host-b"
case $out in *"which lane?"*) ;; *) miss "no_lane_outside: message lacks 'which lane?': $out" ;; esac
is 2 bash -c "cd '$repo' && '$lanex' state waiting x"

# state_and_board
"$lanex" state pxe waiting "wipe host-a?" || miss "state failed"
"$lanex" | grep -Eq '^pxe +an install +host-a +sonnet +waiting .* wipe host-a\?$' || miss "board: pxe line wrong: $("$lanex")"
"$lanex" | grep -Eq '^LANE +TASK +HOST +MODEL +STATE +SINCE +NOTE$' || miss "board: header wrong"
"$lanex" claim host-b --lane lee --for "trying things" || miss "claim as lee failed"
"$lanex" | grep -Eq '^lee +trying things +host-b +- +held ' || miss "board: lee line wrong: $("$lanex")"
"$lanex" | grep -Eq '^free: tool-x$' || miss "board: free line wrong"
(cd "$wt" && "$lanex" state running) || miss "state from the folder failed"
"$lanex" | grep -Eq '^pxe .* running ' || miss "state_from_folder: not running"
# display_tz: SINCE is shown in LANEX_DISPLAY_TZ (default America/New_York); the stored time stays UTC
sf="$LANEX_HOME/lanes/pxe"
sed -i 's/^since=.*/since=2026-12-12T04:08:00Z/' "$sf"
"$lanex" | grep -Eq '^pxe .* 12-11 23:08 ' || miss "display_tz: default not Eastern: $("$lanex")"
LANEX_DISPLAY_TZ=UTC "$lanex" | grep -Eq '^pxe .* 12-12 04:08 ' || miss "display_tz: UTC setting ignored"
grep -q '^since=2026-12-12T04:08:00Z$' "$sf" || miss "display_tz: stored time changed"
# state_open_queued: a lane queued ahead of time keeps state open with its condition in the note
"$lanex" state pxe open "after lane x" || miss "state open failed"
"$lanex" | grep -Eq '^pxe .* open .*after lane x' || miss "state_open_queued: not shown as open with its note"
"$lanex" state pxe running > /dev/null
is 2 "$lanex" state pxe flying
is 2 "$lanex" state nolane running
# quiet_until: a long run said so (bin/lanex-watch is silent on QUIET until then); any later state drops it
"$lanex" state pxe running "a long run" --quiet-until 90m || miss "quiet_until: 90m failed"
qu=$(sed -n 's/^quiet_until=//p' "$LANEX_HOME/lanes/pxe")
d=$(( $(date -d "$qu" +%s) - $(date +%s) ))
[ "$d" -gt 5300 ] && [ "$d" -le 5400 ] || miss "quiet_until: 90m is '$qu'"
grep -q '^note=a long run$' "$LANEX_HOME/lanes/pxe" || miss "quiet_until: note"
"$lanex" state pxe --quiet-until 2h running || miss "quiet_until: the flag first failed"
"$lanex" state pxe running --quiet-until 2026-12-31T10:00Z || miss "quiet_until: a time failed"
grep -q '^quiet_until=2026-12-31T10:00:00Z$' "$LANEX_HOME/lanes/pxe" || miss "quiet_until: a time stored: $(cat "$LANEX_HOME/lanes/pxe")"
"$lanex" show pxe | grep -q '^quiet_until=2026-12-31T10:00:00Z$' || miss "quiet_until: not in show"
"$lanex" state pxe running "back"
grep -q '^quiet_until=' "$LANEX_HOME/lanes/pxe" && miss "quiet_until: kept by a later state"
is 2 "$lanex" state pxe waiting "q?" --quiet-until 1h
case $out in *"--quiet-until goes with running"*) ;; *) miss "quiet_until with waiting: $out" ;; esac
is 2 "$lanex" state pxe running --quiet-until soon
case $out in *"bad time 'soon'"*) ;; *) miss "quiet_until bad time: $out" ;; esac
is 2 "$lanex" state pxe running --quiet-until
"$lanex" state pxe running > /dev/null

# show
"$lanex" show pxe | grep -q 'task=an install' || miss "show: no task line"
"$lanex" show pxe | grep -q 'host-a' || miss "show: no claim"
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

# lanes: a line a lane, tabs between; a lane with no worktree is left out
printf 'repo=%s\nworktree=-\nstate=open\n' "$repo" > "$LANEX_HOME/lanes/nowt"
out=$("$lanex" lanes) || miss "lanes: failed"
printf '%s\n' "$out" | grep -qxF "$(printf 'pxe\t%s\trunning' "$wt")" || miss "lanes: no pxe line ($out)"
[ "$(printf '%s\n' "$out" | wc -l)" -eq "$(grep -lE '^worktree=[^-]' "$LANEX_HOME"/lanes/* | wc -l)" ] || miss "lanes: the count ($out)"
case $out in *nowt*) miss "lanes: a lane with no worktree listed" ;; esac
rm "$LANEX_HOME/lanes/nowt"
is 2 "$lanex" lanes extra

# msg: the message box, passed through; no box here (no msg.conf) is exit 3
LANEX_HOME="$tmp/nobox" is 3 "$lanex" msg status
case $out in *"no box here"*) ;; *) miss "msg: no box here missing ($out)" ;; esac

# no_home
LANEX_HOME=/nonexistent is 3 "$lanex"

exit "$fail"
