# 2026-12-16 · lane docsx · docs plan Task 13a: `xrefs`, `web`, `check --nightly` (docsx 7)

Model: opus, a session on the main controller (the lab's docs plan, `docs/superpowers/plans/2026-12-12-docs.md`
Task 13, Step 1 only; the owner's yes to the coordinator, 2026-12-16 about 18:28 UTC: "Yes").

## What was built

- **`bin/docsx` 7** (`--version` 7; a repo that sets `[xrefs]` or `[web]` says `needs = 7`):
  - `xrefs`: a reference `<repo>:<path>.md` "Name" (backticks or bare; `,`, `and`, `>` as in `refs`) checked in
    the clone `[xrefs] repos` names (a repo's name to its path from this root), read as a section reference
    (subtitles, dates, bold leads). A repo not named there, or whose clone is not there: skipped, said once on
    stderr with its count. Records not checked.
  - `web`: each http(s) link of a `status: current` page (links, definitions, `<url>`, bare; not in code; the
    fragment dropped; each URL asked once), its host not matching `[web] skip`: `HEAD`, then `GET` when no 2xx or
    3xx, 10 s, at most 8 at once (`WEB_JOBS`, `WEB_TIMEOUT`). 404 or 410: `warning web <path>: <url>: <code>`;
    anything else nothing.
  - `check --nightly`: every check as `--full`, then the warnings, `warning <line>`; the last line gains
    `, <n> warnings` inside its brackets; exit 1 only for failures. With `--only` or `--write-known`: exit 2. A
    warning is never a known line.
  - `xrefs` and `web` are `NIGHTLY_ONLY`: they run with `--full` or `--nightly`, never in the merge's check.
- `docs/docsx/commands.md` "The nightly's checks", the `check` rows, `.docsx.toml`'s two keys; the script's head;
  `AGENTS.md`. 19 tests (`XrefsTest` with a second repo beside the copy, `WebTest` with a local
  `http.server`, `WebPartsTest`), seen failing first; the check fixture's `.docsx.toml` skips `example.org`, so
  no test reaches the network.

## Calls made inside the task's words

- **A `[web] skip` pattern holding `/`** is matched against host and path. Why: tried on the lab, four of the five
  warnings were links into a private GitHub repo, which answers 404 to a stranger; a host pattern would skip all
  of GitHub. `github.com/<owner>/<private repo>/*` skips just those.
- **"A repo not there"** is both a name `[xrefs] repos` does not hold and a clone that is not at its path: one
  stderr line per repo, `docsx: xrefs: <repo>: not in [xrefs] repos: <n> references skipped` or `...: no clone at
  <path>: ...`, so stdout stays failures and warnings.
- **`--full` runs `xrefs` and `web` too** (the plan's "every check with `--full`"); `--nightly` is `--full` with
  every check and nothing left out. The HEAD's code stands when the GET gives no answer.

## Read only, against the lab (a throwaway clone, `[xrefs] repos = { wiscoai-sessions = ... }`, a `[web] skip` of
the lab's own names and the example domains)

- `docsx check` (plain, the main checkout): 9.2 s, `ok (2 known)`, as before (12a: 9.0 s); none of the new code
  runs there.
- `docsx check --nightly`: 43 s, exit 1: 62 `# proposed` lines (the nightly's count, as the plan wants: until
  they are held, every night's run fails), 3 `refs` into `ansible/collections/` (not installed in the clone:
  13b's job worktree must install the collections first, as `tools/full-check` does, or those refs fail), the 2
  known `commands` lines; `xrefs` 0 failures; 5 warnings: 4 links into the private vendor repo, 1 dead outside
  page (`docs/satellite.md`, circuitpython.org).

## The checks

- `tests/docsx_test.py`: 228 tests `OK`; `tests/no_lab_values_test.sh`: `OK: no lab value`.
- `./test`: every test file `pass` but `tests/lanex_msg_test.sh`, whose hooks failed on time twice, different tests each run (a hook at 1.22 s against its 1.2 s budget, a database "no answer in time"; load about 3): not touched by this change.

## Next

Task 13b in the lab's lane `docs` (Steps 2 to 5: `tools/docs-nightly`, `[xrefs]`/`[web]` and `needs = 7` in the
lab's `.docsx.toml`, the timer and its standing yes), model opus. The lane holds nothing; nothing is only on a host.
