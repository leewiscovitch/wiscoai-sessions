#!/usr/bin/env bash
# The Go lanex's behaviour tests' helpers: sourced by tests/go/*_test.sh, never run alone.
# What it gives: `is <exit> <cmd...>` (stdout and stderr in $out), `has "<text>"` (in $out), `new_board` (a bare
# repo as the primary, LANEX_HOME=$tmp/home-a set up on it), `second_home <name>` (another LANEX_HOME on the same
# primary, its path printed), `board_kv <file> <key>` (a value read from the primary's main), `board_put <file>
# <text>` (a hand's commit on the primary), `board_commits` (the primary's commit count), `miss`, `finish`.
# Usage: . "$(dirname "$0")/lib.sh" at a test's head; `finish` at its end (exit 0 all held, 1 a miss).
# Why: the tests run whatever `lanex` is given (${LANEX_BIN:-build/lanex}) against throw-away repos, so another
# implementation can be held to the same contract (the plan's Global Constraints).
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 1
lanex=${LANEX_BIN:-$PWD/build/lanex}
case $lanex in /*) ;; *) lanex=$PWD/$lanex ;; esac
[ -x "$lanex" ] || { echo "MISS: no lanex at $lanex (build it: go build -o build/lanex ./cmd/lanex)"; exit 1; }
tmp=$(mktemp -d)
# shellcheck disable=SC2329  # run by the trap
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT
# Run from the temp folder, git never looking above it: a path left empty by a failed step (git -C "" ...) then
# hits nothing, never this repo's own checkout (seen 2026-12-08: a reset --hard in the lane's worktree)
cd "$tmp" || exit 1
export GIT_CEILING_DIRECTORIES=$tmp
fail=0
export LANEX_HOST=host-test GIT_CONFIG_NOSYSTEM=1 HOME=$tmp/user
mkdir -p "$HOME"
git config --global init.defaultBranch main
unset LANEX_LANE LANEX_NOW LANEX_BOOT_ID LANEX_BEFORE_PUSH

miss() { echo "MISS: $*"; fail=1; }

# is <expected exit> <command...>: runs it, stdout and stderr kept in $out
is() {
  local want=$1 got
  shift
  out=$("$@" 2>&1)
  got=$?
  [ "$got" -eq "$want" ] || miss "'$*' exited $got, wanted $want ($out)"
}

# has <text>: $out holds the text
has() {
  case $out in *"$1"*) ;; *) miss "no '$1' in: $out" ;; esac
}

# new_board: a bare primary at $tmp/primary.git (remote name origin), LANEX_HOME=$tmp/home-a set up with things
# host-a and host-b in pool1, tool-x in tools
new_board() {
  rm -rf "$tmp/primary.git" "$tmp/home-a"
  git init -q --bare "$tmp/primary.git"
  export LANEX_HOME=$tmp/home-a
  "$lanex" setup --remote origin "$tmp/primary.git" --primary > /dev/null 2>&1 || miss "new_board: setup failed"
  board_put things $'host-a pool1\nhost-b pool1\ntool-x tools'
}

# second_home <name>: another LANEX_HOME on the same primary; prints its path
second_home() {
  local h=$tmp/home-$1
  rm -rf "$h"
  LANEX_HOME=$h "$lanex" setup --remote origin "$tmp/primary.git" > /dev/null 2>&1 || miss "second_home $1: setup failed"
  echo "$h"
}

# board_kv <file> <key>: the key's value in the file on the primary's main (empty when either is missing)
board_kv() {
  git --git-dir="$tmp/primary.git" show "main:$1" 2>/dev/null | sed -n "s/^$2=//p" | head -n 1
}

# board_has <file>: the file exists on the primary's main
board_has() { git --git-dir="$tmp/primary.git" cat-file -e "main:$1" 2>/dev/null; }

# board_commits: how many commits the primary's main has
board_commits() { git --git-dir="$tmp/primary.git" rev-list --count main 2>/dev/null || echo 0; }

# board_put <file> <text>: a hand's commit on the primary writing the file (a newline added)
board_put() {
  local w=$tmp/hand
  rm -rf "$w"
  git clone -q "$tmp/primary.git" "$w" || { miss "board_put: clone failed"; return; }
  mkdir -p "$w/$(dirname "$1")"
  printf '%s\n' "$2" > "$w/$1"
  git -C "$w" add -A
  git -C "$w" -c user.name=owner -c user.email=owner@hand commit -q -m "hand - test setup" || miss "board_put: commit"
  git -C "$w" push -q origin HEAD:main || miss "board_put: push"
  rm -rf "$w"
}

finish() {
  [ "$fail" -eq 0 ] && echo "OK: $(basename "$0")"
  exit "$fail"
}
