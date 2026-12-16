# 2026-12-16 · lane docsx · `commands` only with a `[commands]` table (a slip, put right)

Model: opus, the same session as `2026-12-16-0735-docsx-commands.md`. The fix is the commit that adds this entry.

## What happened

Role `docsx` put docsx 5 on both controllers at 07:47, and the lab's `docsx check` on main failed at once: 55
by-hand sections, since the by-hand rule ran with no `[commands]` table (the read-only try of that entry had one). Lab
merges touching docs would have failed `docs_check` meanwhile; the coordinator was told at 07:52. The fix: the
check `commands` runs only in a repo whose `.docsx.toml` has a `[commands]` table (empty: only `host=` and the
by-hand rule), as `facts` runs only with `[[facts]]`; with it the lab's check is `ok (0 known)` again. Task 11's
Step 1 writes `[commands]` and `--write-known` in one commit.

## The checks

- `./test`: exit 0, 27 test files `pass`; `tests/docsx_test.py` 194 tests `OK` (`test_no_commands_table_no_check` new).
- The patched docsx against the lab main checkout: `docsx check: ok (0 known)`.
