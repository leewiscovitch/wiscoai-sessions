# 2026-12-07: the notes' index is built, not edited

Lanes plan, Task 5; model sonnet.

- **`hooks/memory-sync` builds `MEMORY.md`** from the notes' frontmatter: one line `- [<name>](<file>) — <description>`
  per `*.md` but `MEMORY.md`, sorted by file name (`LC_ALL=C`); no `name:` gives the file's name without `.md`, no
  `description:` ends the line at `)`. It is built before the commit and again after the pull; a different one is
  replaced, an equal one is not touched. A change after the pull is committed and pushed (one retry on a race)
- **Index conflicts are settled by a merge driver**, not by a rule in the repo: the hook writes
  `MEMORY.md merge=memoryindex` to the clone's `.git/info/attributes` and rebases with
  `-c merge.memoryindex.driver=true` (keeps the local copy), then the rebuild makes it right. A conflict on a note
  still stops with the "out of sync" line
- `start` prints the index lines the *pull* added (diff from before the pull to just after it), so its own rebuild
  is not printed as new; every new note now shows as a line, so `start` is no longer silent when a note arrives
- **Tests** (`tests/memory_sync_test.sh`): `index_built`, `index_two_machines`, `index_hand_edit_replaced`,
  `index_no_frontmatter`; the conflict tests now conflict on a note (a hand edit of the index is replaced, not a
  conflict). Ran the build on a copy of the real notes: 23 lines for 23 notes
- `MEMORY.md` stays tracked until every host runs this hook (Task 9 untracks it)
- `./test` passes; `shellcheck` is clean

Next: the lanes plan's Task 6 (the rules for lanes, and the template; the hand-over start lined up first), in a fresh
session on the main host, model fable.
