#!/usr/bin/env bash
# Tests the Go lanex's merge, close and log on the git board: a lane's commits onto main and pushed, a lane removed
# only when nothing would be lost (its record kept in closed/), the log entry's name. tests/lanex_merge_test.sh's
# cases, set up on a board.
# Usage: tests/go/merge_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the nine old commands keep their arguments, messages and exit codes (the plan's Global Constraints).
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
new_board
origin="$tmp/origin.git"
git init -q --bare -b main "$origin"
seed="$tmp/seed"
git init -q -b main "$seed"
printf 'one\ntwo\n' > "$seed/f"
git -C "$seed" add f
git -C "$seed" commit -q -m first
git -C "$seed" push -q "$origin" main
repo="$tmp/proj"
git clone -q "$origin" "$repo"
other="$tmp/other" # a second clone: someone else pushing to main
git clone -q "$origin" "$other"
omain() { git -C "$origin" rev-parse main; }
commit() { # commit <dir> <file> <text>
  echo "$3" > "$1/$2"
  git -C "$1" add "$2"
  git -C "$1" commit -q -m "$3"
}

# merge_fast_forwards
wt=$("$lanex" open one --repo "$repo" --task "a task")
commit "$wt" g "lane one's change"
commit "$other" h "someone else's change"
git -C "$other" push -q origin main
is 0 "$lanex" merge one
git -C "$origin" log --oneline main | grep -q "lane one's change" || miss "merge_fast_forwards: not on origin/main"
git -C "$origin" log --oneline main | grep -q "someone else's change" || miss "merge_fast_forwards: lost the other's commit"
[ "$(git -C "$repo" rev-parse main)" = "$(omain)" ] || miss "merge_fast_forwards: main checkout not at origin/main"
[ -z "$(git -C "$repo" status --porcelain)" ] || miss "merge_fast_forwards: main checkout dirty"

# close_removes (after the merge; no claim held)
is 0 "$lanex" close one
[ -e "$wt" ] && miss "close_removes: worktree still there"
git -C "$repo" show-ref --verify --quiet refs/heads/one && miss "close_removes: branch still there"
board_has lanes/one && miss "close_removes: lane record still there"
day=$(date -u +%F)
board_has "closed/$day-one" || miss "close_removes: no closed/$day-one"
[ -n "$(board_kv "closed/$day-one" ended)" ] || miss "close_removes: closed record has no ended="
[ "$(board_kv "closed/$day-one" task)" = "a task" ] || miss "close_removes: closed record lacks the task"
case $(board_kv "closed/$day-one" time) in *queued*) ;; *) miss "close_removes: time= lacks queued: $(board_kv "closed/$day-one" time)" ;; esac
[ "$(git --git-dir="$tmp/primary.git" log -1 --format=%s main)" = "close one" ] || miss "close_removes: subject"
is 2 "$lanex" close one

# merge_runs_check
wt=$("$lanex" open two --repo "$repo")
mkdir -p "$wt/.lanex"
printf '#!/usr/bin/env bash\necho check ran\nexit 1\n' > "$wt/.lanex/check"
chmod +x "$wt/.lanex/check"
git -C "$wt" add .lanex/check
git -C "$wt" commit -q -m "a failing check"
before=$(omain)
is 1 "$lanex" merge two
has "check" merge_runs_check
[ "$(omain)" = "$before" ] || miss "merge_runs_check: origin/main moved"
printf '#!/usr/bin/env bash\nexit 0\n' > "$wt/.lanex/check"
git -C "$wt" commit -q -am "a passing check"
is 0 "$lanex" merge two
[ "$(omain)" = "$(git -C "$wt" rev-parse HEAD)" ] || miss "merge_runs_check: a passing check did not merge"
is 0 "$lanex" close two

# merge_conflict_restores
wt=$("$lanex" open three --repo "$repo")
printf 'one\nlane\n' > "$wt/f"
git -C "$wt" commit -q -am "lane edits line two"
git -C "$other" pull -q --ff-only
printf 'one\nmain\n' > "$other/f"
git -C "$other" commit -q -am "main edits line two"
git -C "$other" push -q origin main
head=$(git -C "$wt" rev-parse HEAD)
before=$(omain)
is 1 "$lanex" merge three
has "f" merge_conflict_restores
[ -d "$(git -C "$wt" rev-parse --git-path rebase-merge)" ] && miss "merge_conflict_restores: rebase still in progress"
[ -d "$(git -C "$wt" rev-parse --git-path rebase-apply)" ] && miss "merge_conflict_restores: rebase still in progress"
[ "$(git -C "$wt" rev-parse HEAD)" = "$head" ] || miss "merge_conflict_restores: lane HEAD moved"
[ -z "$(git -C "$wt" status --porcelain)" ] || miss "merge_conflict_restores: worktree dirty"
[ "$(omain)" = "$before" ] || miss "merge_conflict_restores: origin/main moved"

# merge_lane_dirty
echo stray > "$wt/stray"
is 1 "$lanex" merge three
has "stray" merge_lane_dirty
rm "$wt/stray"

# close_refuses (three's commit is not on main)
is 1 "$lanex" close three
has "unmerged" "close_refuses unmerged"
[ -d "$wt" ] || miss "close_refuses: worktree gone"
git -C "$wt" reset -q --hard "origin/main"
# merge_nothing_catches_up: main moved on origin from elsewhere; a merge with nothing to merge brings the checkout up
is 0 "$lanex" merge three
[ "$(git -C "$repo" rev-parse main)" = "$(omain)" ] || miss "merge_nothing_catches_up: main checkout behind"
echo stray > "$wt/stray"
is 1 "$lanex" close three
has "dirty" "close_refuses dirty"
rm "$wt/stray"
"$lanex" claim host-a --lane three --for x
is 1 "$lanex" close three
has "claim" "close_refuses claim"
has "host-a" "close_refuses claim"
[ -d "$wt" ] || miss "close_refuses: worktree gone"
board_has lanes/three || miss "close_refuses: lane record gone"
"$lanex" release host-a
is 0 "$lanex" close three

# close_refuses_elsewhere: commits on a detached HEAD would be on no branch
wt=$("$lanex" open six --repo "$repo")
git -C "$wt" checkout -q --detach
commit "$wt" d "detached work"
is 1 "$lanex" close six
has "elsewhere" close_refuses_elsewhere
[ -d "$wt" ] || miss "close_refuses_elsewhere: worktree gone"
git -C "$wt" checkout -q six

# close_refuses_ignored: an ignored .env would vanish
echo .env > "$wt/.gitignore"
git -C "$wt" add .gitignore
git -C "$wt" commit -q -m ignore
git -C "$wt" reset -q --hard origin/main
echo secret > "$wt/.env"
is 1 "$lanex" close six
has ".env" close_refuses_ignored
rm "$wt/.env"
is 0 "$lanex" close six

# close_disposable: ignored files the repo names in .lanex/disposable (what its .lanex/open makes) go with the
# worktree; any other ignored file still refuses
wt=$("$lanex" open ten --repo "$repo")
printf '.env\nconf.local\ncache/\n' > "$wt/.gitignore"
printf '# made by .lanex/open\nconf.local\ncache/\n' > "$wt/.lanex-disposable.tmp"
mkdir -p "$wt/.lanex"
mv "$wt/.lanex-disposable.tmp" "$wt/.lanex/disposable"
git -C "$wt" add .gitignore .lanex/disposable
git -C "$wt" commit -q -m disposable
is 0 "$lanex" merge ten
echo x > "$wt/conf.local"
mkdir -p "$wt/cache"
echo x > "$wt/cache/y"
echo secret > "$wt/.env"
is 1 "$lanex" close ten
has ".env" close_disposable_other_refuses
case $out in *conf.local* | *cache/*) miss "close_disposable: listed a disposable file: $out" ;; esac
rm "$wt/.env"
is 0 "$lanex" close ten
[ -d "$wt" ] && miss "close_disposable: worktree left"

# close_pushed_branch: a lane branch a session pushed (it tracks origin/<lane>), rebased by merge onto a main that
# moved: close removes it, here and on origin
wt=$("$lanex" open eleven --repo "$repo")
commit "$wt" e11 "lane eleven"
git -C "$wt" push -q -u origin eleven
git -C "$other" pull -q --rebase origin main
commit "$other" o11 "main moved meanwhile"
git -C "$other" push -q origin main
is 0 "$lanex" merge eleven
is 0 "$lanex" close eleven
git -C "$repo" show-ref --verify --quiet refs/heads/eleven && miss "close_pushed_branch: local branch left"
git -C "$origin" show-ref --verify --quiet refs/heads/eleven && miss "close_pushed_branch: origin branch left"

# close_pushed_unmerged: origin/<lane> holds a commit that is not on main: refused, nothing removed
wt=$("$lanex" open twelve --repo "$repo")
commit "$wt" t12 "only on origin"
git -C "$wt" push -q -u origin twelve
git -C "$wt" reset -q --hard main
is 1 "$lanex" close twelve
has "origin/twelve" close_pushed_unmerged
[ -d "$wt" ] || miss "close_pushed_unmerged: worktree removed"
git -C "$origin" show-ref --verify --quiet refs/heads/twelve || miss "close_pushed_unmerged: origin branch removed"
git -C "$repo" push -q origin --delete twelve
is 0 "$lanex" close twelve

# close_pushed_superseded: origin/<lane> holds pre-rebase copies whose content main holds under other commits (taken
# in one commit, then edited later): git cherry counts them, but nothing would be lost; close says so and removes it
# (lane netbox, 2026-12-16: 10 such commits, the branch deleted by hand)
wt=$("$lanex" open supa --repo "$repo")
commit "$wt" a13 "v1"
commit "$wt" b13 "v1"
git -C "$wt" push -q -u origin supa
git -C "$other" pull -q --rebase origin main
printf 'v1\n' > "$other/a13"
printf 'v1\n' > "$other/b13"
git -C "$other" add a13 b13
git -C "$other" commit -q -m "supa's work, taken in one"
commit "$other" a13 "v2, edited later"
git -C "$other" push -q origin main
git -C "$wt" fetch -q origin
git -C "$wt" reset -q --hard origin/main
git -C "$repo" pull -q --ff-only origin main  # as lanex merge leaves it
is 0 "$lanex" close supa
has "superseded" close_pushed_superseded
has "2 commit(s)" close_pushed_superseded
git -C "$origin" show-ref --verify --quiet refs/heads/supa && miss "close_pushed_superseded: origin branch left"

# close_pushed_superseded_and_real: one copy superseded, one commit whose content main never held: refused, the real
# one named with its files, the commands for the owner; nothing removed
wt=$("$lanex" open supb --repo "$repo")
commit "$wt" a14 "v1"
commit "$wt" b14 "only here"
git -C "$wt" push -q -u origin supb
git -C "$other" pull -q --rebase origin main
printf 'v1\n' > "$other/a14"
printf 'x\n' > "$other/c14"
git -C "$other" add a14 c14
git -C "$other" commit -q -m "a14 taken with more"
git -C "$other" push -q origin main
git -C "$wt" fetch -q origin
git -C "$wt" reset -q --hard origin/main
git -C "$repo" pull -q --ff-only origin main  # as lanex merge leaves it
real=$(git -C "$origin" rev-parse --short supb)
is 1 "$lanex" close supb
has "pushed: 1 commit(s) of origin/supb not on main" close_pushed_superseded_and_real
has "$real (b14)" close_pushed_superseded_and_real
has "1 superseded" close_pushed_superseded_and_real
has "push origin --delete supb" close_pushed_superseded_and_real
git -C "$origin" show-ref --verify --quiet refs/heads/supb || miss "close_pushed_superseded_and_real: origin branch removed"
[ -d "$wt" ] || miss "close_pushed_superseded_and_real: worktree removed"
git -C "$repo" push -q origin --delete supb
is 0 "$lanex" close supb

# tag_does_not_hide_branch: a tag named like the lane
wt=$("$lanex" open seven --repo "$repo")
git -C "$repo" update-ref refs/tags/seven main
commit "$wt" t7 "lane seven"
is 1 "$lanex" close seven
has "unmerged" tag_does_not_hide_branch
is 0 "$lanex" merge seven
has "lanex close seven" merge_names_close
git -C "$origin" log --oneline main | grep -q "lane seven" || miss "tag_does_not_hide_branch: not merged"
is 0 "$lanex" close seven
git -C "$repo" update-ref -d refs/tags/seven

# other_host: merge and close are refused on a host that is not the lane's; nothing removed
wa=$("$lanex" open eight --repo "$repo")
is 1 env LANEX_HOST=host-other "$lanex" merge eight
has "host-test" other_host
is 1 env LANEX_HOST=host-other "$lanex" close eight
has "host-test" other_host
[ -d "$wa" ] || miss "other_host: worktree removed"
is 0 "$lanex" close eight

# merge_main_dirty
wt=$("$lanex" open four --repo "$repo")
commit "$wt" k "lane four"
echo stray > "$repo/loose"
before=$(omain)
is 1 "$lanex" merge four
has "loose" merge_main_dirty
[ "$(omain)" = "$before" ] || miss "merge_main_dirty: origin/main moved"
rm "$repo/loose"

# merge_main_not_on_main
git -C "$repo" checkout -q -b side
is 1 "$lanex" merge four
has "side" merge_main_not_on_main
git -C "$repo" checkout -q main
git -C "$repo" branch -q -D side

# merge_main_ahead: the main checkout holds a commit origin does not: refused, nothing pushed
commit "$repo" m "unpushed on main"
before=$(omain)
is 1 "$lanex" merge four
has "unpushed" merge_main_ahead
[ "$(omain)" = "$before" ] || miss "merge_main_ahead: origin/main moved"
git -C "$repo" reset -q --hard origin/main
is 0 "$lanex" merge four

# merge_no_origin: a repo with no remote merges into its own main
solo="$tmp/solo"
git init -q -b main "$solo"
commit "$solo" a "solo first"
wt=$("$lanex" open five --repo "$solo")
commit "$wt" b "solo lane"
(cd "$wt" && "$lanex" merge > /dev/null 2>&1) || miss "merge_no_origin: merge from the worktree failed"
git -C "$solo" log --oneline main | grep -q "solo lane" || miss "merge_no_origin: not on main"
(cd "$wt" && "$lanex" close 2> /dev/null) && miss "close_from_inside: removed the worktree it stands in"

# log_name
out=$(cd "$wt" && "$lanex" log pxe-first-run)
[[ $out =~ /docs/log/[0-9-]{10}-[0-9]{4}-five-pxe-first-run\.md$ ]] || miss "log_name: '$out'"
case $out in "$wt"/*) ;; *) miss "log_name: not in the worktree: $out" ;; esac
[ -d "$wt/docs/log" ] || miss "log_name: docs/log not made"
[ -e "$out" ] && miss "log_name: made the file"
# log_slug_without_lane: a slug that starts with the lane's name does not name it twice
out=$("$lanex" log five-first-run --lane five)
[[ $out =~ -five-first-run\.md$ ]] && [[ ! $out =~ -five-five- ]] || miss "log_slug_without_lane: '$out'"
is 2 "$lanex" log 'Bad Slug' --lane five
is 2 "$lanex" log
is 0 "$lanex" close five

# merge_ff_after_local_commit: a commit lands on the main checkout (no lock guards a plain commit) while the check
# runs; after the push the fast-forward to the lane cannot happen. The merge goes on: main is rebased onto
# origin/main (it holds the lane), the local commit kept on top, the lane merged.
fx="$tmp/fx"
git clone -q "$origin" "$fx"
wt=$("$lanex" open fixa --repo "$fx" --task "a task")
commit "$wt" fa "lane fixa's change"
mkdir -p "$wt/.lanex"
cat > "$wt/.lanex/check" << CHECK
#!/usr/bin/env bash
echo local > "$fx/local-note"
git -C "$fx" add local-note
git -C "$fx" commit -q -m "a local commit on main"
CHECK
chmod +x "$wt/.lanex/check"
git -C "$wt" add .lanex/check
git -C "$wt" commit -q -m "check"
is 0 "$lanex" merge fixa
git -C "$origin" log --oneline main | grep -q "lane fixa's change" || miss "merge_ff_after_local_commit: lane not on origin/main"
git -C "$fx" merge-base --is-ancestor refs/heads/fixa main || miss "merge_ff_after_local_commit: main lacks the lane"
git -C "$fx" log --oneline main | grep -q "a local commit on main" || miss "merge_ff_after_local_commit: lost the local commit"
[ -z "$(git -C "$fx" status --porcelain)" ] || miss "merge_ff_after_local_commit: main checkout dirty"
[ ! -d "$fx/.git/rebase-merge" ] && [ ! -d "$fx/.git/rebase-apply" ] || miss "merge_ff_after_local_commit: rebase left"
in_fx() { (cd "$fx" && "$@"); }
is 0 in_fx "$lanex" push
[ "$(git -C "$fx" rev-parse main)" = "$(omain)" ] || miss "merge_ff_after_local_commit: push did not take the local commit"
is 0 "$lanex" close fixa

# merge_rebase_refused: the rebase of a retry is refused by an untracked file the check left (not a conflict): exit 1,
# the file named, the lane where it was, no rebase half-done
wt=$("$lanex" open fixb --repo "$fx" --task "a task")
commit "$wt" fb "lane fixb's change"
mkdir -p "$wt/.lanex"
cat > "$wt/.lanex/check" << CHECK
#!/usr/bin/env bash
[ ! -e "$tmp/fixb-ran" ] || exit 0
touch "$tmp/fixb-ran"
echo mine > in-the-way
echo theirs > "$other/in-the-way"
git -C "$other" pull -q
git -C "$other" add in-the-way
git -C "$other" commit -q -m "theirs in-the-way"
git -C "$other" push -q origin main
CHECK
chmod +x "$wt/.lanex/check"
git -C "$wt" add .lanex/check
git -C "$wt" commit -q -m "check"
before=$(git -C "$wt" rev-parse HEAD)
is 1 "$lanex" merge fixb
has in-the-way "merge_rebase_refused"
case $out in *conflicts*) miss "merge_rebase_refused: called a refusal a conflict: $out" ;; esac
[ "$(git -C "$wt" rev-parse HEAD)" = "$before" ] || miss "merge_rebase_refused: the lane moved"
git -C "$wt" status | grep -qi "rebase in progress" && miss "merge_rebase_refused: rebase left"
git -C "$origin" log --oneline main | grep -q "lane fixb's change" && miss "merge_rebase_refused: merged anyway"
rm "$wt/in-the-way"
is 0 "$lanex" merge fixb
is 0 "$lanex" close fixb

finish
