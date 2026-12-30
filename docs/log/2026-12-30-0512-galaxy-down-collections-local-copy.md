# 2026-12-30 · lane galaxy-down · a job's collections from a local copy

Model: opus. Started by the coordinator on the owner's yes to it (2026-12-30, 04:35 UTC): "yes...and is galaxy really
down or a different bug?", to "changes `jobx` to use the copy already [there] when Galaxy is down and the versions match".

## Done

- The fault: `jobx run` installed the worktree's Ansible collections with `ansible-galaxy ... --force`; Ansible Galaxy
  is offline since 2026-12-26 (HTTP 503, a security incident), so every job in a fresh worktree failed in 4 s
- `bin/jobx`: the setting `collections_store`, a folder of built collections by version or by whole commit. An exact
  match (every name, version, commit, dependency range, and each file against its `FILES.json`) is copied into the
  worktree and the network is not asked. No match: what is missing is said, Galaxy is asked, and when that fails the
  job is refused with both reasons; never another version. Without the setting nothing changes
- `docs/jobx/collections.md`: the layout, what a match is, filling it by hand from the maker's git commit
- 12 tests, each seen failing first

Checked: `./test` on 4d33f2f, all passed but `tests/no_lab_values_test.sh`; the docs' wording changed after it. **That one
fails on main too, since e9f4102**: the entry `2026-12-24-0601-check-guard-check-guard.md` names the owner's project
in two lines. Not fixed: an old entry is never edited, and the guard is not loosened; the owner says which.
Not run: `./test` again after the wording.

## Next

The adopting project sets `collections_store` and fills it. Open: a way to forbid Galaxy altogether (today a version
the store lacks is still asked there), on the owner's word.

Next block: the owner's word on the old log entry's two lines, in a fresh lane of this repo, model sonnet.
