# 2026-12-07: `lanex`: merge, close, the log entry's name

Lanes plan, Task 4; model opus.

- **Added to `bin/lanex`:** `merge`, `close`, `log` as the plan's Task 4 gives them; `tests/lanex_merge_test.sh`
  (the plan's cases, plus: a dirty lane, the main checkout on another branch or with unpushed commits, a merge with
  nothing to merge catching the main checkout up, a repo with no origin, `close` from inside the worktree)
- **`merge` pushes the lane to `main` first** (`refs/heads/<lane>:refs/heads/main`, never forced), then
  fast-forwards the main checkout: a push refused because `main` moved leaves the checkout as it was. `.lanex/check`
  is the lane's own copy (the code being merged), run in the worktree
- **The reviewer (Step 5) found four ways `close` could lose work**, all fixed with a test each: a worktree off its
  branch (detached, another branch, a stopped rebase); a tag named like the lane hiding the branch (git is now given
  `refs/heads/<lane>` everywhere); a hand-edited `worktree=` naming another lane's folder (it must be
  `<repo>-<lane>`, else exit 3); ignored files (`.env`, keys) deleted by `git worktree remove` without a word.
  Nothing found that frees a claim but `release`
- `./test` passes; `shellcheck` is clean

Next: the lanes plan's Task 5 (the notes' index is built, not edited), in a fresh session on the main host, model
sonnet. Before Task 6: the hand-over start (designed 2026-11-26 in the older rules repo) lined up with lanes, model
fable.
