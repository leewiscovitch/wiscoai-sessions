#!/usr/bin/env bash
# Tests the Go lanex's store: setup on an empty remote, the write step under a race, reads and writes with the
# primary out of reach, a retry after a refused push.
# Usage: tests/go/store_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the write step is the one place a claim could be given twice (the plan's Review Focus 1).
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"

# setup_empty: the board made on the empty primary
new_board
[ "$(git --git-dir="$tmp/primary.git" show main:format)" = 1 ] || miss "setup_empty: format is not 1"
[ "$(git --git-dir="$tmp/primary.git" show main:primary)" = origin ] || miss "setup_empty: primary is not origin"
git --git-dir="$tmp/primary.git" log --format=%s main | grep -qx 'setup -' || miss "setup_empty: no 'setup -' commit"
is 0 "$lanex" setup --remote origin "$tmp/primary.git" --primary
has "board at $LANEX_HOME/board, primary origin"
# an empty remote without --primary: refused
git init -q --bare "$tmp/empty.git"
is 1 env LANEX_HOME="$tmp/home-e" "$lanex" setup --remote origin "$tmp/empty.git"
# a remote that is not there: exit 3
is 3 env LANEX_HOME="$tmp/home-x" "$lanex" setup --remote origin "$tmp/nowhere.git"

# claim: the author and the subject
is 0 "$lanex" claim tool-x --lane one --for "a test"
[ "$(board_kv claims/tool-x lane)" = one ] || miss "claim: claims/tool-x has no lane=one"
[ "$(board_kv claims/tool-x for)" = "a test" ] || miss "claim: for= not kept"
[ "$(board_kv claims/tool-x host)" = host-test ] || miss "claim: host= is not LANEX_HOST"
[ "$(git --git-dir="$tmp/primary.git" log -1 --format='%s|%an|%ae' main)" = "claim one tool-x|one|one@host-test" ] \
  || miss "claim: subject or author: $(git --git-dir="$tmp/primary.git" log -1 --format='%s|%an|%ae' main)"
is 1 "$lanex" claim tool-x --lane two
has "tool-x is held by one since"
has "for a test"
is 2 "$lanex" claim nothing-such --lane one
has "unknown thing 'nothing-such'"
is 0 "$lanex" claim --any pool1 --lane one
[ "$out" = host-a ] || miss "claim --any: printed '$out', wanted host-a"
is 0 "$lanex" claim --any pool1 --lane one
[ "$out" = host-b ] || miss "claim --any: printed '$out', wanted host-b"
is 1 "$lanex" claim --any pool1 --lane one
has "no free thing in pool pool1"
is 2 "$lanex" claim --any nopool --lane one
has "unknown pool 'nopool'"
is 2 "$lanex" claim host-a --any pool1 --lane one
is 2 "$lanex" claim host-a host-b --lane one
is 2 "$lanex" claim host-a --lane
is 2 env -u LANEX_LANE "$lanex" claim host-a
has "which lane? --lane <name>"
is 2 "$lanex" claim host-a --lane Bad_Name
has "bad lane name 'Bad_Name'"

# race_claim: a's claim lands between b's fetch and b's push; b is told who holds it
new_board
hb=$(second_home b)
is 0 env LANEX_HOME="$hb" LANEX_BEFORE_PUSH="LANEX_HOME=$LANEX_HOME $lanex claim host-a --lane one" \
  "$lanex" claim host-b --lane two
is 1 env LANEX_HOME="$hb" LANEX_BEFORE_PUSH="LANEX_HOME=$LANEX_HOME $lanex claim host-a --lane one --for first" \
  "$lanex" claim host-a --lane two
has "host-a is held by one"
[ "$(board_kv claims/host-a lane)" = one ] || miss "race_claim: host-a is not one's"
# retry_other_file: b's first push is refused (a wrote meanwhile), the retry claims host-b
new_board
hb=$(second_home b)
n=$(board_commits)
is 0 env LANEX_HOME="$hb" LANEX_BEFORE_PUSH="LANEX_HOME=$LANEX_HOME $lanex claim host-a --lane one" \
  "$lanex" claim host-b --lane two
[ "$(board_kv claims/host-a lane)" = one ] || miss "retry_other_file: host-a is not one's"
[ "$(board_kv claims/host-b lane)" = two ] || miss "retry_other_file: host-b is not two's"
[ "$(board_commits)" -eq $((n + 2)) ] || miss "retry_other_file: $(board_commits) commits, wanted $((n + 2))"

# race_parallel: both at once, five times: exactly one wins each time
for i in 1 2 3 4 5; do
  new_board
  hb=$(second_home b)
  "$lanex" claim tool-x --lane one > "$tmp/ra" 2>&1 &
  pa=$!
  LANEX_HOME=$hb "$lanex" claim tool-x --lane two > "$tmp/rb" 2>&1 &
  pb=$!
  wait "$pa"; ea=$?
  wait "$pb"; eb=$?
  w=$(board_kv claims/tool-x lane)
  case "$ea$eb$w" in
    01one | 10two) ;;
    *) miss "race_parallel $i: exits $ea $eb, holder '$w' ($(cat "$tmp/ra" "$tmp/rb"))" ;;
  esac
done

# offline_read: the primary moved away, list still answers from the local copy
new_board
is 0 "$lanex" claim host-a --lane one
mv "$tmp/primary.git" "$tmp/away.git"
is 0 "$lanex" list
first=${out%%$'\n'*}
case $first in *"board as of"*"primary not reachable"*) ;; *) miss "offline_read: first line '$first'" ;; esac
has "host-a  one"
# offline_write: refused, exit 3, nothing in the local clone
is 3 "$lanex" claim host-b --lane one
has "the board's primary origin is not reachable; nothing written"
[ -e "$LANEX_HOME/board/claims/host-b" ] && miss "offline_write: claims/host-b in the local clone"
mv "$tmp/away.git" "$tmp/primary.git"

# list: padded names, free things, the holder's line
is 0 "$lanex" list
[ "$out" = "$(printf 'host-a  one  %s  -\nhost-b  free\ntool-x  free' "$(board_kv claims/host-a since)")" ] \
  || miss "list: got: $out"

# leftover_not_shown: the primary goes away between the commit and the push; the write fails and a read with no
# remote shows the board as last fetched, not the commit that never landed
new_board
is 3 env LANEX_BEFORE_PUSH="mv '$tmp/primary.git' '$tmp/away.git'" "$lanex" claim host-a --lane one
has "it may still be written"
is 0 "$lanex" list
has "host-a  free"
mv "$tmp/away.git" "$tmp/primary.git"
[ "$(git -C "$LANEX_HOME/board" log -1 --format=%s)" = "hand - test setup" ] || miss "leftover_not_shown: the clone kept a commit"

# untracked_cleaned: a file left untracked in the clone (a write that died) never stops a read or a write
printf 'lane=ghost\n' > "$LANEX_HOME/board/claims-host-b"
mkdir -p "$LANEX_HOME/board/claims" && printf 'lane=ghost\n' > "$LANEX_HOME/board/claims/host-b"
board_put claims/host-b $'lane=two\nsince=2026-01-01T00:00:00Z'
is 0 "$lanex" list
has "host-b  two"
is 0 "$lanex" claim tool-x --lane one

# push_timeout_landed: the primary takes the push after the push's timeout; the write is told it landed
new_board
printf '#!/bin/sh\ncat > /dev/null\nsleep 12\n' > "$tmp/primary.git/hooks/pre-receive"
chmod +x "$tmp/primary.git/hooks/pre-receive"
is 0 "$lanex" claim host-a --lane one
[ "$(board_kv claims/host-a lane)" = one ] || miss "push_timeout_landed: host-a not one's"
rm "$tmp/primary.git/hooks/pre-receive"

# format_newer: a board of a newer format is not read
board_put format 2
is 3 "$lanex" list
has "format 2"

finish
