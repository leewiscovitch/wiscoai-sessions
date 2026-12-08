#!/usr/bin/env bash
# Tests the Go lanex's moving over: `migrate` (the script's files into the board), `primary` (the primary changed,
# and a host that follows by itself) and `doctor` (the remotes compared, merged when they touch different files).
# Usage: tests/go/migrate_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the plan's Task 8; the switch (Task 9) runs migrate once, and a primary moved during an outage must not
# split the board without the owner being told (commands.md "lanex primary", "lanex doctor", "lanex migrate").
# The old store is made by the bash script itself while bin/lanex is that script; after the switch (Task 9) the
# script is gone and this test needs its home written by hand in the same format.
old="$(cd "$(dirname "$0")/../.." && pwd)/bin/lanex"
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com

# put_on <bare repo> <file> <text>: a hand's commit writing the file on that repo's main
put_on() {
  local w=$tmp/hand
  rm -rf "$w"
  git clone -q "$1" "$w" || { miss "put_on: clone of $1 failed"; return; }
  mkdir -p "$w/$(dirname "$2")"
  printf '%s\n' "$3" > "$w/$2"
  git -C "$w" add -A
  git -C "$w" -c user.name=owner -c user.email=owner@hand commit -q -m "hand - $2" || miss "put_on: commit"
  git -C "$w" push -q origin HEAD:main || miss "put_on: push"
  rm -rf "$w"
}
# kv_on <bare repo> <file> <key>: a value on that repo's main
kv_on() { git --git-dir="$1" show "main:$2" 2>/dev/null | sed -n "s/^$3=//p" | head -n 1; }
head_of() { git --git-dir="$1" rev-parse main 2>/dev/null; }

# --- migrate ------------------------------------------------------------------------------------------------
# migrate_from_script: the script's home, two lanes (one open), one claim
export LANEX_HOME=$tmp/home-a
mkdir -p "$LANEX_HOME"
printf 'host-a pool1\nhost-b pool1\ntool-x tools\n' > "$LANEX_HOME/things"
repo="$tmp/proj"
git init -q -b main "$repo"
git -C "$repo" commit -q --allow-empty -m first
"$old" open one --repo "$repo" --task "first task" --model opus > /dev/null || miss "old open one"
"$old" open two --repo "$repo" --task 'a=b "quoted"' --model sonnet > /dev/null || miss "old open two"
"$old" state two running "busy now" || miss "old state"
"$old" claim host-a --lane two --for "the install" || miss "old claim"
old_since=$(sed -n 's/^since=//p' "$LANEX_HOME/claims/host-a")
old_repo=$(sed -n 's/^repo=//p' "$LANEX_HOME/lanes/one")
cp -r "$LANEX_HOME" "$tmp/home-a.before"
git init -q --bare "$tmp/primary.git"
"$lanex" setup --remote origin "$tmp/primary.git" --primary > /dev/null 2>&1 || miss "setup on the script's home"
is 0 "$lanex" migrate
has "migrated 3 thing(s), 1 claim(s), 2 lane(s)"
[ "$(git --git-dir="$tmp/primary.git" show main:things)" = $'host-a pool1\nhost-b pool1\ntool-x tools' ] ||
  miss "migrate: things differ: $(git --git-dir="$tmp/primary.git" show main:things)"
[ "$(board_kv claims/host-a lane)" = two ] || miss "migrate: claim's lane"
[ "$(board_kv claims/host-a for)" = "the install" ] || miss "migrate: claim's for"
[ "$(board_kv claims/host-a since)" = "$old_since" ] || miss "migrate: claim's since"
[ "$(board_kv claims/host-a host)" = host-test ] || miss "migrate: claim's host"
[ "$(board_kv lanes/one state)" = queued ] || miss "migrate: open is '$(board_kv lanes/one state)', wanted queued"
[ "$(board_kv lanes/two state)" = running ] || miss "migrate: running is '$(board_kv lanes/two state)'"
[ "$(board_kv lanes/two note)" = "busy now" ] || miss "migrate: note"
[ "$(board_kv lanes/two task)" = 'a=b "quoted"' ] || miss "migrate: task with = and quotes"
[ "$(board_kv lanes/one repo)" = proj ] || miss "migrate: repo= is '$(board_kv lanes/one repo)', wanted proj"
[ "$(board_kv lanes/one host)" = host-test ] || miss "migrate: lane's host"
[ "$(board_kv lanes/one model)" = opus ] || miss "migrate: model"
[ -z "$(board_kv lanes/one worktree)$(board_kv lanes/one branch)" ] || miss "migrate: worktree= or branch= kept"
grep -qx "proj $old_repo" "$LANEX_HOME/repos" || miss "migrate: repos lacks 'proj $old_repo'"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "migrate -" ] || miss "migrate: subject"
diff -r -x board -x remotes -x repos -x lock "$tmp/home-a.before" "$LANEX_HOME" > /dev/null ||
  miss "migrate: the old files changed"
# the board reads the migrated lanes as the old script did
"$lanex" show one 2> /dev/null | grep -q "state=queued" || miss "migrate: show one"
# migrate_twice: refused, nothing changed
n=$(board_commits)
is 1 "$lanex" migrate
has "the board is not empty; nothing migrated"
[ "$(board_commits)" = "$n" ] || miss "migrate twice: a commit was made"

# migrate_bad_worktree: a lane whose worktree= is not <repo>-<lane>: refused, naming it
mkdir -p "$tmp/old-b/lanes"
printf 'host-a pool1\n' > "$tmp/old-b/things"
printf 'repo=%s\nworktree=/elsewhere\nbranch=odd\nstate=open\n' "$repo" > "$tmp/old-b/lanes/odd"
git init -q --bare "$tmp/primary-b.git"
export LANEX_HOME=$tmp/home-b
"$lanex" setup --remote origin "$tmp/primary-b.git" --primary > /dev/null 2>&1 || miss "setup home-b"
is 1 "$lanex" migrate --from "$tmp/old-b"
has "odd"
[ "$(git --git-dir="$tmp/primary-b.git" rev-list --count main)" = 1 ] || miss "bad worktree: a commit was made"
is 3 "$lanex" migrate --from "$tmp/nothing-here"

# --- primary ------------------------------------------------------------------------------------------------
new_board
git clone -q --bare "$tmp/primary.git" "$tmp/other.git"
"$lanex" setup --remote other "$tmp/other.git" > /dev/null 2>&1 || miss "setup other in home-a"
home_b=$(second_home b)
LANEX_HOME=$home_b "$lanex" setup --remote other "$tmp/other.git" > /dev/null 2>&1 || miss "setup other in b"
home_c=$(second_home c)
LANEX_HOME=$home_c "$lanex" setup --remote other "$tmp/other.git" > /dev/null 2>&1 || miss "setup other in c"
"$lanex" thing add host-c pool1 || miss "a write before the switch"
is 2 "$lanex" primary nosuch
is 2 "$lanex" primary
# primary_unreachable: nothing changed
mv "$tmp/other.git" "$tmp/other.away"
n=$(board_commits)
is 3 "$lanex" primary other
mv "$tmp/other.away" "$tmp/other.git"
[ "$(board_commits)" = "$n" ] || miss "unreachable: a commit was made"
[ "$(git --git-dir="$tmp/primary.git" show main:primary)" = origin ] || miss "unreachable: primary changed"
# primary_switch: the old primary is out of reach (an outage); home-b fetched before it, home-c too
LANEX_HOME=$home_b "$lanex" list > /dev/null 2>&1
LANEX_HOME=$home_c "$lanex" list > /dev/null 2>&1
mv "$tmp/primary.git" "$tmp/primary.away"
is 0 "$lanex" primary other
has "the primary is now other"
has "warning: origin not updated"
[ "$(git --git-dir="$tmp/other.git" show main:primary)" = other ] || miss "switch: other's primary"
[ "$(git --git-dir="$tmp/other.git" log -1 --format=%s main)" = "primary - other" ] || miss "switch: subject"
git --git-dir="$tmp/other.git" show main:things | grep -q '^host-c pool1$' || miss "switch: other lacks host-c"
# primary_follow: home-b knew only origin as the primary and cannot reach it: it follows other
LANEX_HOME=$home_b is 0 "$lanex" claim host-a --lane one --for x
[ "$(kv_on "$tmp/other.git" claims/host-a lane)" = one ] || miss "follow: the claim is not on other"
LANEX_HOME=$home_b is 0 "$lanex" list
case $out in *"not reachable"*) miss "follow: the read says not reachable: $out" ;; esac
# primary_follow_rewritten: origin is back, and the switch reached it after all (doctor pushes it); home-c,
# whose copy names origin, follows the primary file it fetches there
mv "$tmp/primary.away" "$tmp/primary.git"
is 0 "$lanex" doctor
[ "$(git --git-dir="$tmp/primary.git" show main:primary)" = other ] || miss "doctor: origin not brought up"
LANEX_HOME=$home_c is 0 "$lanex" claim host-b --lane two
[ "$(kv_on "$tmp/other.git" claims/host-b lane)" = two ] || miss "follow rewritten: the claim is not on other"
# primary_back: switched back to origin while other was out of reach; home-b, following other, finds it gone and
# follows origin. Then other is back with its old history (its primary file still names other) and origin is out:
# other set that in a commit home-b has already seen, so it is not followed and the write is refused
mv "$tmp/other.git" "$tmp/other.away"
is 0 "$lanex" primary origin
LANEX_HOME=$home_b is 0 "$lanex" list
has "origin is the primary now, followed"
mv "$tmp/other.away" "$tmp/other.git"
mv "$tmp/primary.git" "$tmp/primary.away"
LANEX_HOME=$home_b is 3 "$lanex" claim host-c --lane one
has "origin is not reachable"
[ -z "$(kv_on "$tmp/other.git" claims/host-c lane)" ] || miss "primary back: the claim went to the stale other"
mv "$tmp/primary.away" "$tmp/primary.git"

# --- doctor -------------------------------------------------------------------------------------------------
new_board
rm -rf "$tmp/other.git" && git clone -q --bare "$tmp/primary.git" "$tmp/other.git"
"$lanex" setup --remote other "$tmp/other.git" > /dev/null 2>&1 || miss "doctor: setup other"
is 0 "$lanex" doctor
has "origin  "
has "  primary"
has "other  "
has "  same"
# doctor_behind: other is pushed up to date
put_on "$tmp/primary.git" claims/tool-x $'lane=one\nsince=2026-12-08T10:00:00Z'
is 0 "$lanex" doctor
has "behind 1"
[ "$(head_of "$tmp/other.git")" = "$(head_of "$tmp/primary.git")" ] || miss "doctor behind: other not updated"
# doctor_apart_merged: different files on each side: merged, both pushed
put_on "$tmp/primary.git" claims/host-a $'lane=one\nsince=2026-12-08T11:00:00Z'
put_on "$tmp/other.git" claims/host-b $'lane=two\nsince=2026-12-08T11:01:00Z'
is 0 "$lanex" doctor
has "apart"
has "merged 1 commit(s) from other"
[ "$(head_of "$tmp/other.git")" = "$(head_of "$tmp/primary.git")" ] || miss "doctor apart: not the same commit"
[ "$(board_kv claims/host-a lane)" = one ] && [ "$(board_kv claims/host-b lane)" = two ] ||
  miss "doctor apart: the primary lacks a claim"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "doctor -" ] || miss "doctor: subject"
# doctor_conflict: the same thing claimed on both: exit 1, both holders, nothing changed
put_on "$tmp/primary.git" claims/host-c $'lane=one\nsince=2026-12-08T12:00:00Z'
put_on "$tmp/other.git" claims/host-c $'lane=two\nsince=2026-12-08T12:05:00Z'
a=$(head_of "$tmp/primary.git") b=$(head_of "$tmp/other.git")
is 1 "$lanex" doctor
has "claims/host-c differs: origin has one since 2026-12-08T12:00:00Z, other has two since 2026-12-08T12:05:00Z"
[ "$(head_of "$tmp/primary.git")" = "$a" ] && [ "$(head_of "$tmp/other.git")" = "$b" ] ||
  miss "doctor conflict: something changed"
# doctor_checks: a missing repo path and pending lines are said, exit 1
rm -rf "$tmp/other.git" && git clone -q --bare "$tmp/primary.git" "$tmp/other.git"
printf 'gone %s/no-such-repo\n' "$tmp" > "$LANEX_HOME/repos"
printf '2026-12-08T09:00:00Z\tstart\tone\thost-test\tqueued\n' > "$LANEX_HOME/pending"
is 1 "$lanex" doctor
has "repo gone: $tmp/no-such-repo is missing"
has "1 pending write(s), the oldest from 2026-12-08T09:00:00Z"
# doctor_unreachable: a remote out of reach is said, exit 1
rm -f "$LANEX_HOME/repos" "$LANEX_HOME/pending"
mv "$tmp/other.git" "$tmp/other.away"
is 1 "$lanex" doctor
has "not reachable"
finish
