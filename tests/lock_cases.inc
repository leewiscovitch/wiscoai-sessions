# shellcheck shell=bash disable=SC2154,SC2016  # $lanex, $tmp: the caller's; the hooks' $ are theirs
# The merge lock's cases, sourced by tests/lanex_lock_test.sh (bin/lanex) and tests/go/lock_test.sh (the Go lanex),
# never run alone: a merge waits for another (or refuses with --no-wait), takes over a lock whose holder is gone,
# holds it through the check; `lanex push` takes it too; a push refused after the check is retried (at most 2).
# Needs from its caller: $lanex, $tmp, is, has, miss, and a board (LANEX_HOME) already set up.
# Why: two lanes (or a lane and a direct push) racing for main made one lose its 11-15 minute check, again and again
# (2026-12-12); the lock makes them queue instead (commands.md "lanex merge", "lanex push").
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export LANEX_DISPLAY_TZ=UTC
unset LANEX_CHECK_SINCE CHECK_HOOK
origin="$tmp/origin.git"
git init -q --bare -b main "$origin"
seed="$tmp/seed"
git init -q -b main "$seed"
printf 'one\ntwo\n' > "$seed/f"
mkdir -p "$seed/.lanex"
# the repo's check: whatever $CHECK_HOOK says (a case sets it), else passes
printf '#!/usr/bin/env bash\n[ -z "${CHECK_HOOK:-}" ] || exec "$CHECK_HOOK"\n' > "$seed/.lanex/check"
chmod +x "$seed/.lanex/check"
git -C "$seed" add -A
git -C "$seed" commit -q -m first
git -C "$seed" push -q "$origin" main
repo="$tmp/proj"
git clone -q "$origin" "$repo"
other="$tmp/other" # a second clone: a push that bypasses the lock (another host)
git clone -q "$origin" "$other"
lockf="$repo/.git/lanex-merge.lock"
omain() { git -C "$origin" rev-parse main; }
commit() { # commit <dir> <file> <text>
  echo "$3" > "$1/$2"
  git -C "$1" add "$2"
  git -C "$1" commit -q -m "$3"
}
other_push() { # other_push <file> <text>: a commit pushed to origin from the other clone
  git -C "$other" pull -q --rebase origin main
  commit "$other" "$1" "$2"
  git -C "$other" push -q origin main
}
# hold_lock <pid|dead> <lane>: a background process holds the lock's flock, the file names the lane, since 14:05
# UTC; its pid is $holder. "dead" writes the pid of a process that is gone (a holder that died, an orphan holds on)
hold_lock() {
  flock -o "$lockf" sleep 60 &
  holder=$!
  local i=0 pid=$holder
  while flock -n "$lockf" true && [ $i -lt 50 ]; do sleep 0.1; i=$((i + 1)); done
  if [ "$1" = dead ]; then
    true &
    pid=$!
    wait "$pid"
  fi
  printf 'pid=%s\nlane=%s\ncmd=merge\nsince=2026-12-12T14:05:00Z\n' "$pid" "$2" > "$lockf"
}
free_lock() { kill "$holder" 2> /dev/null; wait "$holder" 2> /dev/null; }

# lock_no_wait: the lock is held by a live merge: --no-wait refuses at once, nothing pushed
wt=$("$lanex" open one --repo "$repo")
commit "$wt" g "lane one"
hold_lock live zed
before=$(omain)
is 1 "$lanex" merge one --no-wait
has "merge of zed"
has "14:05 UTC"
[ "$(omain)" = "$before" ] || miss "lock_no_wait: origin/main moved"

# lock_waits: a merge without --no-wait waits, says so once, merges once the holder lets go
"$lanex" merge one > "$tmp/m.out" 2> "$tmp/m.err" &
m=$!
sleep 2
[ "$(omain)" = "$before" ] || miss "lock_waits: merged while the lock was held"
grep -q "waiting for the merge of zed (since 14:05 UTC)" "$tmp/m.err" || miss "lock_waits: no waiting line: $(cat "$tmp/m.err")"
free_lock
wait "$m" || miss "lock_waits: the merge exited $?: $(cat "$tmp/m.err")"
[ "$(grep -c waiting "$tmp/m.err")" = 1 ] || miss "lock_waits: the waiting line not once: $(cat "$tmp/m.err")"
git -C "$origin" log --oneline main | grep -q "lane one" || miss "lock_waits: not merged"
grep -q '^pid=' "$lockf" && miss "lock_waits: the lock file still names a holder: $(cat "$lockf")"
flock -n "$lockf" true || miss "lock_waits: the lock is still held after the merge"
is 0 "$lanex" close one

# lock_held_through_check: during the check the lock is held and names the lane
wt=$("$lanex" open two --repo "$repo")
commit "$wt" g2 "lane two"
printf '#!/usr/bin/env bash\ncp "%s" "%s/seen"\nif flock -n "%s" true; then echo free; else echo held; fi >> "%s/seen"\n' \
  "$lockf" "$tmp" "$lockf" "$tmp" > "$tmp/hook-seen"
chmod +x "$tmp/hook-seen"
CHECK_HOOK=$tmp/hook-seen is 0 "$lanex" merge two
grep -q '^lane=two$' "$tmp/seen" || miss "lock_held_through_check: the lock file lacks lane=two: $(cat "$tmp/seen")"
grep -q '^held$' "$tmp/seen" || miss "lock_held_through_check: not held during the check: $(cat "$tmp/seen")"
is 0 "$lanex" close two

# lock_taken_over: the file's holder is gone (an orphan still holds the flock): taken over, merged, said so
wt=$("$lanex" open three --repo "$repo")
commit "$wt" g3 "lane three"
hold_lock dead zed
is 0 "$lanex" merge three --no-wait
has "gone"
git -C "$origin" log --oneline main | grep -q "lane three" || miss "lock_taken_over: not merged"
free_lock
is 0 "$lanex" close three

# retry_once: main moves during the check (a push that bypassed the lock): rebased, checked again with
# LANEX_CHECK_SINCE=<the origin/main checked before>, pushed
wt=$("$lanex" open four --repo "$repo")
commit "$wt" g4 "lane four"
rm -f "$tmp/runs"
printf '#!/usr/bin/env bash\necho "run since=${LANEX_CHECK_SINCE:-}" >> "%s/runs"\n[ "$(wc -l < "%s/runs")" -gt 1 ] || %s\n' \
  "$tmp" "$tmp" "(git -C '$other' pull -q --rebase origin main && echo x4 > '$other/x4' && git -C '$other' add x4 && git -C '$other' commit -q -m 'bypass four' && git -C '$other' push -q origin main)" > "$tmp/hook-once"
chmod +x "$tmp/hook-once"
before=$(omain)
CHECK_HOOK=$tmp/hook-once is 0 "$lanex" merge four
git -C "$origin" log --oneline main | grep -q "lane four" || miss "retry_once: not merged"
git -C "$origin" log --oneline main | grep -q "bypass four" || miss "retry_once: lost the bypassing commit"
[ "$(wc -l < "$tmp/runs")" = 2 ] || miss "retry_once: the check ran other than twice: $(cat "$tmp/runs")"
[ "$(sed -n 1p "$tmp/runs")" = "run since=" ] || miss "retry_once: the first check had LANEX_CHECK_SINCE: $(cat "$tmp/runs")"
[ "$(sed -n 2p "$tmp/runs")" = "run since=$before" ] || miss "retry_once: the second check's since is not $before: $(cat "$tmp/runs")"
[ "$(git -C "$repo" rev-parse main)" = "$(omain)" ] || miss "retry_once: main checkout not at origin/main"
is 0 "$lanex" close four

# retry_gives_up: main moves during every check: three checks, then the old message, exit 1
wt=$("$lanex" open five --repo "$repo")
commit "$wt" g5 "lane five"
rm -f "$tmp/runs"
printf '#!/usr/bin/env bash\necho run >> "%s/runs"\ngit -C "%s" pull -q --rebase origin main && date +%%s%%N > "%s/x5" && git -C "%s" add x5 && git -C "%s" commit -q -m bypass && git -C "%s" push -q origin main\n' \
  "$tmp" "$other" "$other" "$other" "$other" "$other" > "$tmp/hook-always"
chmod +x "$tmp/hook-always"
CHECK_HOOK=$tmp/hook-always is 1 "$lanex" merge five
has "was refused (main moved?); run lanex merge again"
[ "$(wc -l < "$tmp/runs")" = 3 ] || miss "retry_gives_up: the check ran other than 3 times: $(cat "$tmp/runs")"
git -C "$origin" log --oneline main | grep -q "lane five" && miss "retry_gives_up: merged"
flock -n "$lockf" true || miss "retry_gives_up: the lock is still held"

# retry_conflict: what moved main conflicts with the lane: the rebase is aborted, exit 1
git -C "$wt" reset -q --hard origin/main
printf 'one\nlane\n' > "$wt/f"
git -C "$wt" commit -q -am "lane five edits line two"
printf '#!/usr/bin/env bash\ngit -C "%s" pull -q --rebase origin main && printf "one\\nmain\\n" > "%s/f" && git -C "%s" commit -q -am "main edits line two" && git -C "%s" push -q origin main\n' \
  "$other" "$other" "$other" "$other" > "$tmp/hook-conflict"
chmod +x "$tmp/hook-conflict"
CHECK_HOOK=$tmp/hook-conflict is 1 "$lanex" merge five
has "conflicts"
[ -d "$(git -C "$wt" rev-parse --git-path rebase-merge)" ] && miss "retry_conflict: rebase still in progress"
[ -z "$(git -C "$wt" status --porcelain)" ] || miss "retry_conflict: worktree dirty"
git -C "$wt" reset -q --hard origin/main
is 0 "$lanex" merge five
has "nothing to merge"
is 0 "$lanex" close five

# push_rebases: a direct commit in the main checkout, main moved on origin meanwhile: rebased and pushed
git -C "$repo" pull -q --ff-only
other_push o1 "someone else's doc"
commit "$repo" doc "a log entry"
is 0 bash -c "cd '$repo' && '$lanex' push"
has "pushed"
git -C "$origin" log --oneline main | grep -q "a log entry" || miss "push_rebases: not pushed"
git -C "$origin" log --oneline main | grep -q "someone else's doc" || miss "push_rebases: lost the other's commit"
[ "$(git -C "$repo" rev-parse main)" = "$(omain)" ] || miss "push_rebases: main checkout not at origin/main"
flock -n "$lockf" true || miss "push_rebases: the lock is still held"
# push_nothing: nothing to push
is 0 bash -c "cd '$repo' && '$lanex' push HEAD"
has "nothing to push"
is 2 bash -c "cd '$repo' && '$lanex' push some-branch"

# push_dirty: a file beyond the commit: refused, nothing pushed
commit "$repo" doc2 "another entry"
echo stray > "$repo/stray"
before=$(omain)
is 1 bash -c "cd '$repo' && '$lanex' push"
has "stray"
[ "$(omain)" = "$before" ] || miss "push_dirty: pushed"
rm "$repo/stray"

# push_waits_for_merge: the lock held: --no-wait refuses; without it, waits and pushes
hold_lock live zed
is 1 bash -c "cd '$repo' && '$lanex' push --no-wait"
has "merge of zed"
[ "$(omain)" = "$before" ] || miss "push_waits_for_merge: pushed while held"
(cd "$repo" && "$lanex" push 2> "$tmp/p.err") &
p=$!
sleep 2
[ "$(omain)" = "$before" ] || miss "push_waits_for_merge: pushed while held"
free_lock
wait "$p" || miss "push_waits_for_merge: exited $?: $(cat "$tmp/p.err")"
grep -q "waiting for the merge of zed" "$tmp/p.err" || miss "push_waits_for_merge: no waiting line: $(cat "$tmp/p.err")"
git -C "$origin" log --oneline main | grep -q "another entry" || miss "push_waits_for_merge: not pushed"

# push_conflict: the direct commit conflicts with what moved main: aborted, the commit kept, exit 1
other_push f2 "x"
printf 'one\nmain-o\n' > "$other/f"
git -C "$other" commit -q -am "other edits f"
git -C "$other" push -q origin main
printf 'one\nmain-r\n' > "$repo/f"
git -C "$repo" commit -q -am "repo edits f"
head=$(git -C "$repo" rev-parse HEAD)
is 1 bash -c "cd '$repo' && '$lanex' push"
has "conflicts"
[ "$(git -C "$repo" rev-parse HEAD)" = "$head" ] || miss "push_conflict: the commit moved"
[ -d "$repo/.git/rebase-merge" ] && miss "push_conflict: rebase still in progress"
git -C "$repo" reset -q --hard origin/main

# push_in_worktree: refused outside a main checkout
wt=$("$lanex" open six --repo "$repo")
is 1 bash -c "cd '$wt' && '$lanex' push"
has "main checkout"
is 0 "$lanex" close six
