# 2026-12-16 · lane docsx · docs plan Task 12a: `decisions`, `stale`, `search` (docsx 6)

Model: opus, a session on the main controller (the lab's docs plan, `docs/superpowers/plans/2026-12-12-docs.md`
Task 12, Step 1 only; the owner's yes to the coordinator, 2026-12-16 about 17:30 UTC: "start the two that don't
need me while I decide").

## What was built

- **`bin/docsx` 6** (`--version` 6; the lab's `.docsx.toml` says `needs = 6` once it sets `[decisions]`):
  - `decisions [--json] [--near] [<words>...]`: `(<Name>, <date>[, <how>]: "<words>")` for each name of the new
    `[decisions] who` (a list), in every doc, records too, outside header and fences, wrapped within a paragraph,
    list item or table row; one line per entry, `<date>  <Name>: "<words>"  <path>:<line> "<Heading>"[; ...]`;
    the same name, date and words in several files is one entry, places by the file's first commit. `--json` adds
    each place's how and sentence. `--near`: `<Name>: "` with a date on the line, or `<Name>, <date>` before `,`
    or `:`, outside a full match.
  - `stale [--json]`: `<path>  <covers-path>  <commit>  <days>`, the most days first; always exit 0 (a refused
    `.docsx.toml` too, said on stderr).
  - `search [--status] [--kind] <words>...`: `<path> "<Heading>" <from>-<to>`; exit 1 when nothing is found.
- `docs/docsx/commands.md` "Decisions", "Stale pages", "Search" and three rows; the script's head; `AGENTS.md`.
  15 tests (`DecisionsTest`, `StaleTest`, `SearchTest`, a git repo made per test), seen failing first;
  `test_version` to 6.

## Calls made inside the task's words

- **One line per decision** (places on the same line, the sentence only in `--json`), so `docsx decisions | wc
  -l` counts decisions; `<words>` filter the words, a place's path, sentence and how.
- **"Oldest file first"** is the file's first commit (git's oldest add); a file git has not comes last.
- **`days`** is the commit's date less `checked` (how far the code ran ahead of the page), not today's age: the
  same repo gives the same list. The dates are the committer's (the day a change reached the branch); "after
  `checked`" is a later day. One line per page, its newest covering commit.
- **`--near`'s second form** is `<Name>, <date>` followed by `,` or `:` (the plan's `<Name>, <date>,`, and the
  unquoted `(<Name>, <date>: words)`); a bare `(<Name>, <date>)` is an attribution, not a near match (with it
  the lab gave 396 lines, without 186).
- **`search`**: a section is a heading's own text (a parent is not matched by its children's words); "a match in
  the heading" is any word in it; the range printed is the whole section, as `map` gives it. `--kind` is docsx's
  own kind (`doc`, `record`, `no_header`). A quote holding a `"` (the plan's "inside single quotes") is read up to
  the first `")`.

## Read only, against the lab (a throwaway clone, `needs = 6`, `[decisions] who = ["Lee"]`)

- `decisions`: **82 entries, 87 places** (the spec counted 88 by its grep), 2.2 s; `--near` 186 lines, 69 of them
  outside `docs/log/` and `docs/superpowers/`.
- `stale`: 1 line (every other current page's `checked` is still `# proposed`), 2.0 s; `search jellyfin iscsi`
  0.8 s.
- `docsx check` 9.0 s, as before: none of the new code runs in `check`.

## The checks

- `tests/docsx_test.py`: 209 tests `OK`; `tests/no_lab_values_test.sh`: `OK: no lab value`.
- `./test`: exit 0, 27 test files `pass` (docsx, jobx, the lanex tests, the Go build and its behaviour tests, the rules, no lab value).

## Next

Task 12b in the lab's lane `docs` (Steps 2 to 4: `[decisions] who`, `needs = 6`, the near matches on current
pages, the daily brief's two sources, `docs/docs.md`), model opus. The lane holds nothing; nothing is only on a host.
