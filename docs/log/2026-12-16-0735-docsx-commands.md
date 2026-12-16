# 2026-12-16 · lane docsx · docs plan Task 10: `host=` and the check `commands` (docsx 5)

Model: opus, a session on the main controller (the lab's docs plan, `docs/superpowers/plans/2026-12-12-docs.md` Task
10; the owner's yes to the overnight lineup, relayed by the coordinator). Commit `fa93ea4`.

## What was built

- **`bin/docsx` 5** (`--version` 5; the lab's `.docsx.toml` says `needs = 5` once it sets `[commands]`): the check
  `commands` (after `facts`), on current pages only (not a record, a stale page or a `no_header` doc):
  - a fence's `host=` (any word of its info with `=`, so ```` ```host=x ```` counts too) must be a `[names] hosts`
    name or one of the new `[names] places`; `host=none` is never read;
  - a fence under a heading holding "by hand" (case ignored, that heading or a parent) must carry `host=`: one
    failure line per section, however many fences;
  - a fence tagged with a place, line by line: `ansible-playbook` (playbooks from the current folder or `[commands]
    playbooks`, `--limit`/`-l` names, `--tags`/`-t` words against the `[commands] tags` command's output for that
    playbook), a path under a `[commands] tools` folder, a name of `[commands] names` (a file in a tools folder, or
    in `elsewhere`). `[commands]` keys are checked at load (exit 2 on an unknown one); a `tags` command that fails
    is exit 2, as `[names] hosts`.
- `docs/docsx/commands.md` "By-hand commands" (the rules, the keys, the failure lines), the script's head,
  `AGENTS.md`'s bullet. 29 tests in `CommandsTest`, 193 in all.

## Calls made inside the task's words

- **`cd` holds for the fence**, as in a shell (the plan says "`cd x &&` followed"): a later line runs in that
  folder too; `cd` out of the repo ends the reading of that fence.
- **Split at `&&`, `||`, `;`, `|`**, so `echo x | tools/gone` is read; `VAR=value` words dropped beside `sudo` (the
  lab writes `ANSIBLE_DISPLAY_OK_HOSTS=false ansible-playbook ...`).
- **Skipped words** beyond the plan's `<placeholder>` and `*`: a `$` or `{{` (variables), a `--limit` starting with `@`
  (a file) or `~` (a regex); the tags `all`, `always`, `never`, `tagged`, `untagged` pass.
- **`tags`**: a shell command with `{}` for the playbook's path from `playbooks`, run there; the words of every
  `TAGS: [...]` list (`--list-tags`' form), else every word. `--skip-tags` is not checked (not in the task).
- **`tools` entries may be globs** (`ansible/roles/*/files/`): the spec says a tool may live in a role's files.

## Read only, against the lab (a throwaway clone, `[commands] playbooks = "ansible/"`, `tools = ["tools/"]`)

- 55 failures, every one a by-hand section with an untagged fence (the plan counted 61 sections; Task 11 tags
  them). The fences already tagged (`docs/ad.md`, `docs/atuin.md`, ...) pass.
- **The cost**: `commands` alone 0.16 s beyond the `[names] hosts` command, which the header check already runs
  once per process (shared). The whole `docsx check` 9.37 s without `commands`, 9.44 s with it, at load about 2.
  A `tags` command would add an `ansible-playbook --list-tags` per playbook named with `--tags` (seconds each): with
  9.4 s of a 10 s budget, Task 11 leaves `tags` out unless it is cached.

## The checks

- `tests/docsx_test.py`: `Ran 193 tests`, `OK`; `tests/no_lab_values_test.sh`: `OK: no lab value`.
- `./test` on `fa93ea4`: exit 0, 27 test files `pass` (docsx, jobx, the lanex tests, the Go build and its behaviour tests, the rules, no lab value).

## Next

The merge, the lab's role `docsx` on the two controllers (dry run first) so both have docsx 5; then Task 11 in lane
`docs` of the lab's repo (model sonnet). The lane holds nothing; nothing is only on a host.
