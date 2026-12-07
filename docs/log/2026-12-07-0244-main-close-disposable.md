## 2026-12-07: `lanex close` takes the repo's own ignored files with it

From the owner's admin host, model opus, during the lanes plan's Task 9 (the first lanes, by hand).

- **Found:** the first real lane of a project could not be closed: its `.lanex/open` makes ignored files (inventory
  links, a local config, a cache), and `close` refuses every ignored file. No lane of such a project could ever close
- **Fix:** `.lanex/disposable` in the project, one glob a line (`#` comments; `*` crosses `/`): ignored files that
  match go with the worktree. Any other ignored file (an `.env`, a key) still refuses. Test `close_disposable`
- `./test` passes; `shellcheck` clean

Next: the lanes plan's Task 9 goes on in the project's own session (the project adds its `.lanex/disposable`).
