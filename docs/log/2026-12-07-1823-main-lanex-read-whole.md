## 2026-12-07: `lanex` read whole before it runs

From the owner's admin host, model opus, the first coordinator (its last task).

- **Found** (lane `pxe-auto`'s report): `lanex merge` printed "line 508: unexpected EOF" after a good merge. `bin/lanex`
  has 504 lines: the hosts' hook had fast-forwarded this repo during the merge's long check, and bash, which reads a
  script as it runs, read on into the new version once the merge's function returned
- **Fix:** the dispatch at the end is one `{ ... exit; }` block, read whole before it runs. Test
  `replaced_while_running` (a check that appends to the running copy; it printed the appended line and the EOF error
  before the fix)
- Not checked: the other scripts here (`hooks/memory-sync`) run short, but any long-running script that the hook can
  fast-forward wants the same shape
- `./test` passes; `shellcheck` clean
