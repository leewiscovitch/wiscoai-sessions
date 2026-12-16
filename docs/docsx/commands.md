# `docsx`: the commands

The contract of `bin/docsx` (version 8): each command, what it prints, its exit codes, the repo's settings
(`.docsx.toml`), the known list (`.docsx-known`), how a section reference is read, how a table is held
against the code (`facts`), how a by-hand command is read (`commands`), the nightly's checks (`xrefs`, `web`, `--nightly`), the readers `decisions`, `stale` and
`search`, and the site's source (`site`). The script's head carries
the same rules in short; its tests are `tests/docsx_test.py`. The rule for sessions is `rules/docs.md`.

`docsx` is one Python file, standard library only, Python 3.11 or newer. It runs from anywhere inside a repo: the
repo's root is the nearest folder up with `.docsx.toml` or `.git`, a `<doc>` is a path from the current folder,
and every path it prints is from the root.

## The header

YAML frontmatter at the top of a doc, read by a parser of `docsx`'s own for the subset the header uses (plain and
quoted scalars, `[a, b]`, a block list of scalars, `# comments`):

```yaml
---
summary: "The web tier: proxies, ports and the cache"
status: current
checked: 2026-01-02
covers:
  - roles/web/
  - tools/deploy
hosts: [web1, web2]
---
```

| Field | When | What it is |
|---|---|---|
| `summary` | always | one line, at most `summary_max` (200) characters: what a session would look for; the doc's line in the generated block |
| `status` | always | `current` (what runs now), `record` (as it was on a date, never brought up to date), `stale` (known to be behind) |
| `checked` | `current` | the date the page was last held against its systems or code (not its last edit) |
| `covers` | `current` | the paths it describes, a folder ending in `/`; `[]` when it describes no code, said on purpose |
| `hosts` | optional | names the repo's `[names] hosts` command prints |
| `since` | `record` | the date from which it is a record |
| `why` | `stale` | one line: what is known to be wrong |

Anything else (another field, a tab, a nested map, a missing closing `---`, a bad date) is a malformed header. A
first line `---` followed by prose is a horizontal rule, not a header.

## The commands

| Command | Prints | Exit |
|---|---|---|
| `docsx map <doc>` | one line per heading, indented two spaces a level: `<from>-<to>  <text>` (the file's own line numbers, so `sed -n '<from>,<to>p'` gives the section) | 0; 1 the file cannot be read; 3 no such file |
| `docsx section <doc> "<Heading>"` | the section's lines, its heading to the line before the next heading of the same or a higher level; `'"Parent" > "Heading"'` picks one of several | 0; 3 no such heading, or several (each listed on stderr with its lines and parent) |
| `docsx head [<doc>...]` | a markdown table `path \| status \| checked \| summary`; no argument: every doc with a header | 0; 1 a file cannot be read or a header is malformed (said on stderr, the rest printed) |
| `docsx check [--full \| --nightly] [--list] [--only <c>[,<c>]] [--write-known]` (the checks: `header`, `links`, `refs`, `gen`, `facts`, `commands`; with `--full` or `--nightly` also `xrefs`, `web`) | one line per failure, `<check> <path>: <what>`, only those not in `.docsx-known`; a fixed known line as `known <path>: fixed, take it out: <check> <what>`; then the warnings, `warning <check> <path>: <what>`; last `docsx check: ok (<m> known)` or `docsx check: failed: <n> new (<m> known)`, `, <w> warnings` inside the brackets when there are any | 0 nothing new; 1 a new failure or a fixed known line (`--full`, `--nightly`: any failure); a warning never; 2 `--nightly` with `--only` or `--write-known` |
| `docsx gen [--check]` | nothing; the block of `[gen] file` written between its markers, and each generated table (below) between its own. `--check`: a unified diff for each that differs | 0; 1 one differs (`--check`); 2 no `[gen] file` and no generated table, no markers, a `[[facts]]` entry that cannot be done |
| `docsx propose [--write] [--index <file> "<Heading>"] <doc>...` | for each doc with no header, a unified diff (`--- a/<path>`, `+++ b/<path>`) adding it; `--write`: written, one line `<path>: header written` each. A doc left as it is is a line on stderr | 0; 1 a doc cannot be read (the others still done); 3 a doc, the index file or its heading not there (nothing done) |
| `docsx decisions [--json] [--near] [<words>...]` | one line per decision (below, "Decisions"): `<date>  <Name>: "<words>"  <path>:<line> "<Heading>"[; ...]`, its places oldest file first; `<words>`: only entries holding each (case ignored; the words, a place's path, sentence or how). `--json`: a list of `{who, date, words, places: [{path, line, heading, how, sentence}]}`. `--near`: what almost matches, `<path>:<line> "<Heading>": <the line>` (`--json`: `{path, line, heading, text}`) | 0; 1 a file cannot be read (said on stderr, the rest printed); 2 no `[decisions] who` |
| `docsx stale [--json]` | one line per current page whose code changed after it was checked (below, "Stale pages"): `<path>  <covers-path>  <commit>  <days>`, the most days first. `--json`: `{path, covers, commit, date, checked, days}` | always 0 (a warning, never a failure: a refused `.docsx.toml`, a file that cannot be read, no git, each said on stderr) |
| `docsx search [--status <s>] [--kind <k>] <words>...` | one line per section holding every word, `<path> "<Heading>" <from>-<to>` (the section's lines as `map` gives them), ranked (below, "Search"). `--status`: `current`, `record` or `stale` (a record folder's file is `record`); `--kind`: `doc`, `record` (a record folder's) or `no_header` | 0 found; 1 nothing found; 2 no words |
| `docsx site --config <site.toml> --out <dir> [--no-fetch]` | the site's source written into `<dir>` (below, "The site"); one line per link it could not place, `<repo>/<path>: <target>: <why>`; last `docsx site: built <n> pages from <m> repos`, or `docsx site: <k> links not placed, left as text; built ...` | 0 built; 1 a link not placed (the tree is still written); 2 `site.toml` or a repo's `.docsx.toml` that cannot be read, a key it does not know, a git command that fails (said with git's last line), a repo with its own root `index.md`; 3 `site.toml` or a clone not there |
| `docsx --version` | a whole number (`8`) | 0 |

Every command: 2 for a command line it cannot do, a `.docsx.toml` it cannot read or one that `needs` a newer
`docsx`, a `[names] hosts` or `[commands] tags` command that fails, a `[commands]` key it does not know, or a `[[facts]]` entry that cannot be done (a bad key, its
command failing or printing no JSON, its doc, heading, table or column not there). A file that is not clean text (CRLF line ends, a BOM, bytes that
are not UTF-8, an empty file, a symlink) is one line naming it, never a traceback.

### `check`

| Check | Fails on |
|---|---|
| `header` | a doc (not a record by folder, not `no_header`) with no header or a malformed one; no `summary` or `status`, a status not one of the three; `checked` and `covers` missing on a current page, `since` on a record, `why` on a stale one; a date in the future; a summary over `summary_max` or of more than one line; a `covers` path not there, a folder without its `/`, a file with one; a `hosts` name the `[names] hosts` command does not print; a file that cannot be read. **With `--full` only:** a `checked` still marked `# proposed` |
| `links` | a relative link (`[x](path#anchor)`, `![x](path)`, a `[x]: path` definition) to a file or an anchor that is not there, or that leaves the repo. Any `scheme:` and `#` alone are skipped; a link in a fence or in inline code is none; an anchor is compared lower-cased and %-decoded with GitHub's anchors |
| `refs` | a quoted section reference (below) whose heading is not in that file, or whose file is not there |
| `gen` | the generated block differs from what the headers give |
| `facts` | a table held against the code (below): a name of the code with no row; a row whose name the code has not (`rule = "both"`); a value that differs from the row's `value_column` (`pairs`); a generated table that differs from what `gen` writes, or a row of it whose hand-written cells are all empty ("no account yet") |
| `commands` | with a `[commands]` table, on a current page only (below): a fence's `host=` that is no name of `[names] hosts` nor of `[names] places`; a fence with no `host=` under a heading with "by hand"; in a fence tagged with a place, a playbook, a `--limit` name, a `--tags` word or a tool that is not there |
| `xrefs` | **`--full` or `--nightly` only.** A reference into another repo (below, "The nightly's checks") whose file is not there in that repo's clone, or whose heading is not in it |
| `web` | **`--full` or `--nightly` only.** Never a failure: an `http(s)` link of a current page that answers 404 or 410 is a **warning** (below) |

In a record (a file of a `records` folder, or `status: record`) `refs` is not checked and `links` checks the file
only. `--list` prints the checks that would run, one a line with what each fails on. `--only` runs the named
checks and leaves the other checks' known lines alone. `--write-known` writes today's failures into the list
(those of the checks run; the other lines kept).

`--nightly` is the nightly job's form: every check (no `--only`), as `--full` (the known ones printed, exit 1 on
any failure), the warnings apart after the failures; never `--write-known` (a warning is never a known line).

The `# proposed` mark: `propose` writes `checked: <date> # proposed`. A merge's check never fails on it; the
nightly's `--full` counts each as `header <path>: checked: still as proposed ...`, so the pages nobody has held
against their systems are listed. A known line of that kind is not "fixed" in a check without `--full`.

### `propose`

A header for each doc that has none (the migration). A doc with a header (a malformed one too), a record by its
folder and a `no_header` doc are left, each said on stderr, so it can be run over every doc. It is a proposal: a
session reviews each (is the summary what a session would look for, is the status right, does `covers` name the
code and not every path mentioned).

| Field | Proposed from |
|---|---|
| `summary` | the doc's line in the `--index` section, the first list item that opens with its path (a page named only inside another item's text is not taken); the text after the path to the end of the item (its wrapped lines too), a leading `(...)` group before a `:` dropped, cut at its first clause (`: `, `; `, `. `, ` — `, ` – ` outside brackets and code). Else the first sentence of the first paragraph under the title (headings, fences, tables, HTML comments and quotes skipped). Else the title. Links become their words, `**` is dropped, the first letter upper case, cut at a word to `summary_max` |
| `status` | `record` when one of the first ten lines holds "the record", "removed" or "kept as the record" (case ignored) **in a notice**: a quote line (`> ...`) or a bold span. The same words in plain prose ("nothing of it is removed", "the files are the record") are no notice. Else `current` |
| `since` | a record's: a date in its notice's line, else the doc's last commit's (author date), else today |
| `checked` | a current page's: the author date of its last commit that touched at most 20 files (a mass edit says nothing about the page), else today; always followed by `# proposed` |
| `covers` | a current page's: the paths it names anywhere outside its header (fences too) that git has (tracked or untracked, not ignored) and that are no doc, from the root or the doc's folder; the five most named, ties by bytes; a folder with `/`; `[]` when none |
| `hosts` | the `[names]` names found as words in the first ten lines, in their order; the field left out when none |

A value YAML would read otherwise (one starting with an indicator, or holding `: ` or ` #`, or ending in `:`) is
double-quoted, `"` and `\` escaped. The header is followed by one blank line, then the doc as it was.

## `.docsx.toml`

At the repo's root; without it, every `*.md` is a doc and nothing else is set. An unknown key is refused (exit 2):
a typo would otherwise do nothing.

| Key | Value | Default |
|---|---|---|
| `needs` | the least `docsx` version the repo needs, a whole number; a newer need is refused rather than half-checked | `0` |
| `docs` | globs of the docs (`*` and `?` within a folder, `**` across, a trailing `/` everything under) | `["**/*.md"]` |
| `records` | folders or globs whose files are records: no header, links checked for the file only | `[]` |
| `skip` | never read (fixtures, vendored collections) | `[]` |
| `no_header` | docs checked without a header (an instruction file loaded into sessions as it is) | `[]` |
| `big` | the pages read by their parts only (for later checks and the site) | `[]` |
| `summary_max` | the longest `summary` | `200` |
| `[gen] file` | the file that holds the generated block | none: `gen` exits 2, `check` skips `gen` |
| `[gen] marker` | the block lies between `<!-- <marker> -->` and `<!-- /<marker> -->` | `docsx:where` |
| `[gen] extra` | hand-written lines, `[{ path = "...", line = "..." }]`, each sorted in by its `path`, the line as written | `[]` |
| `[names] hosts` | a command (run by the shell, once per run) printing JSON: every key but those starting with `_`, and every member of a `hosts` list, is a name | none: `hosts` not checked |
| `[names] cwd` | the folder the command runs in, from the root | the root |
| `[names] places` | the places a fence's `host=` may name beside the hosts and groups (`laptop`, `target`, `any`) | `[]` |
| `[[facts]]` | one entry per table held against the code: the keys in "Facts from code" | `[]` |
| `[commands]` | the check `commands` taken on, and how a tagged fence's lines are checked: the keys in "By-hand commands" | none: `commands` not checked |
| `[xrefs] repos` | the other repos a reference may name, a table of a repo's name to its clone's path from this root (`{ rules = "../rules" }`) | none: every reference skipped, said |
| `[web] skip` | host patterns (`*` and `?`, case ignored) whose links `web` never asks; a pattern holding `/` is matched against the host and the path (`git.example.org/owner/*`: a private repo's pages answer 404 to a stranger) | `[]` |
| `[decisions] who` | the names whose decisions `decisions` collects, a list (`["<owner>"]`) | none: `decisions` exits 2 |
| `[site] add` | globs gathered onto the site beside `docs` and `records` (the roles' READMEs, `rules/`) | `[]` |

## `.docsx-known`

At the root: today's failures, one line each, exactly as `check` prints them (`<check> <path>: <what>`, e.g.
`refs docs/a.md: docs/b.md "The address plan"`), sorted by bytes, no line numbers (an edit above a failure does
not change its line). Identical failures in one file are one line. A failure in the list passes; one that is not
fails; a line that no longer fails is itself a failure until it is taken out, so the list only shrinks. A file
renamed: its old lines are "fixed", its new ones "new".

## The generated block

Between the markers in `[gen] file`: one line per doc with a header, ``- `<path>`: <summary>``; `STALE: ` before
a stale page's summary, `(record since <date>) ` before a record's; and the `[gen] extra` lines. Sorted by the
bytes of the path (no locale), so two branches that each add a page change different lines and git's merge is
what `gen` writes. The summary comes through unchanged; `gen` run twice changes nothing.

## Section references

A reference is a path ending in `.md`, then on the same line or the next a name in double quotes:

- the path in backticks (`` `docs/a.md` "Name" ``), as a link's target (`[x](a.md) "Name"`), or bare
  (`docs/a.md "Name"`; not after `name:`, which is another repo's form, checked by `xrefs`);
- more names joined by `,` or `and` are each checked in the same file; `>` makes a parent
  (`"Parent" > "Name"`: the second under the first);
- inline code holding a `"` is no reference (a page that shows the form), nor anything in a fence;
- the path resolves from the root, then from the quoting file's folder (a link: its folder first).

A name stands for a heading when it is the heading as written (backticks count, spaces collapsed), or without a
trailing ` (...)` group, or with the dates taken out of that group (`## The checks (`x`, 2026-01-02)` quoted as
"The checks (`x`)"), or the heading's title before a subtitle (the heading goes on with `:`, ` (`, a dash or `,`:
"Two links" for "Two links: the second"). A **bold lead** (`**Name**` opening a paragraph or a list item) is
quoted like a heading, its parent the heading it sits under. A name that fits several headings passes. Why the
subtitle, date and bold-lead rules: on a real repo of about 500 docs, the plain rule left 515 failures, these
readings 258, and outside the records 14, which were real.

## The nightly's checks

`xrefs` and `web` reach outside the repo (other clones, the network) and take seconds to minutes, so they run only
with `--full` or `--nightly`: the merge check stays as fast as it was.

**`xrefs`.** A reference into another repo is `<repo>:<path>.md`, in backticks or bare (not after a letter,
`/`, `:`, `@` or `-`, so a URL is none), then the quoted names as in a section reference (`,`, `and`, `>`), e.g.
`` `rules:docs/a.md` "The retry" ``. The path is from that repo's root, its clone found by `[xrefs] repos`; the
names are read as in a section reference (subtitles, dates, bold leads). Fails: `xrefs <path>: <repo>:<file>
"<Name>"` (the heading is not there), `...: no such file` (not there, or leaving that clone). A repo that
`[xrefs] repos` does not name, or whose clone is not there, is skipped and said once on stderr, `docsx: xrefs:
<repo>: not in [xrefs] repos: <n> references skipped` or `...: no clone at <path>: ...`: a host with fewer
clones checks what it has. Records are not checked (as `refs`).

**`web`.** Each `http(s)` link of a page with `status: current` (a markdown link, a `[x]: url` definition,
`<url>`, a bare URL; not in a fence or inline code; the `#fragment` dropped; each URL asked once whatever pages
hold it), its host not matching `[web] skip`: one `HEAD`, then a `GET` when the `HEAD` gave no 2xx or 3xx
(redirects followed), 10 seconds each, at most 8 at once. A 404 or 410 is `warning web <path>: <url>: <code>`
for each page that holds it; anything else (a timeout, a refused connection, a 403 to a robot, a 500) is
nothing. Why a warning: an outside page moves without the repo changing, and a night's failure must be the
repo's own.

## Facts from code

A `[[facts]]` entry holds one table of a doc against the names the code has, so a row for a role that is gone, or
a role with no row, fails the merge. Only the names (and one value) are checked: what a row says about its thing
stays a person's sentence.

```toml
[[facts]]
name = "roles"                      # the entry's name; also the generated table's marker
doc = "docs/reference.md"
heading = "Roles"                   # the section; as a section reference reads it ("Roles" for "Roles (`roles/`)")
column = "Role"                     # the column that holds the name
glob = "roles/*/"                   # or: command = [...]

[[facts]]
name = "hosts"
doc = "docs/reference.md"
heading = "Hosts and addresses"
column = "Name"
command = ["cat", "hosts.json"]     # a list runs as it is; a string by the shell
pairs = true                        # a JSON object: name -> value
value_column = "Address"
rule = "rows"
match = '^[a-z][a-z0-9-]*'
name_format = "{}"
```

| Key | What | Default |
|---|---|---|
| `name`, `doc`, `heading`, `column` | the entry, its doc, the section (matched as written, else as a section reference's name: one heading only), the column with the names | required |
| `glob` | the code's names are the matches' last path part (files of git, or of the folder when no git); a pattern ending in `/` matches folders | one of `glob` and `command` |
| `strip` | a suffix taken off each match's name (`".yml"`) | none |
| `executable` | only the matches that are executable | `false` |
| `command`, `cwd` | run once per run from `cwd` (from the root); its output is JSON: a list of names, or an object whose keys are the names; keys starting with `_` are left out | |
| `key` | take this key of the printed object first (dotted for deeper: `vars.hosts`) | none |
| `pairs`, `value_column` | the object's values too: each held against the row's `value_column` cell (backticks out); a value that is not a string is compared as its JSON | `false` |
| `ignore` | names of the code left out | `[]` |
| `rule` | `both`: every name a row and every row a name; `rows`: every name a row (a table that also lists other things) | `both` |
| `match` | a regular expression each part of a name cell goes through: the name is its group 1, else the whole match; a part that does not match is no name | none: the part itself |
| `sort` | a generated table's order: `source` (the glob's by bytes, the command's as printed), `name`, `value` (numbers within compared as numbers) | `source` |
| `name_format`, `value_format` | how a generated table writes the name and value cells; one `{}` | `` `{}` `` |

**The table** is the first in the section (its subsections included) whose header row has `column` (backticks
out), so a small table above it does not count; when the section holds `<!-- docsx:table <name> -->` and
`<!-- /docsx:table <name> -->`, the table between them, which is then **generated**. A doc, heading, table or column
that is not there is exit 2: the entry is wrong, not the docs.

**A row's names:** the `column` cell with backticks taken out and `\|` read as `|`, split at `, `, each part
through `match`. `` `web`, `db` `` is two names; `` `tools/deploy up \| down`, `other words` `` with
`match = '^tools/(\S+)'` is one, `deploy`; `(reserved)` with a `match` for names is none, so a row that is not a
name of the code stays. **A placeholder:** a name with `<...>` in it (`vault_sql_<database>_password`) stands for
every name of the code it fits (each `<...>` one or more characters), so a family of files is one row; under
`rule = "both"` it must fit at least one. Not in a generated table, whose rows are the code's names.

**A generated table** keeps its header and separator lines and has one row per name of the code: the `column` cell
by `name_format`, the `value_column` cell by `value_format` (with `pairs`), every other cell kept from the row
that held that name (so the hand-written "What" survives the regeneration). A name gone takes its row with it; a
new name gets empty cells, and `facts` fails with `"<heading>": <name>: no account yet (its <columns> are empty)`
until a person writes them. Only the code's rows stand between the markers; other rows go in a table of their own.

The failures (`facts <doc>: ...`), one a line, with no line numbers:

```
facts docs/reference.md: "Roles": cache: no row, though the code has it
facts docs/reference.md: "Roles": db: a row, though the code has none
facts docs/reference.md: "Hosts and addresses": web1: Address is 10.0.0.1, the code says 10.0.0.7
facts docs/reference.md: "Hosts and addresses": the table differs from the code (docsx gen writes it)
facts docs/reference.md: "Hosts and addresses": web3: no account yet (its What is empty)
```

## By-hand commands

A code block a person is meant to run names its place in the fence's info, after the language:

````
```sh host=web1
cd ansible && ansible-playbook site.yml --limit web --check --diff
```
````

GitHub ignores the extra word. `host=none` marks a fence that is not run (output, a config file's text, a
diagram): it is not read. The check `commands` runs only in a repo whose `.docsx.toml` has a `[commands]` table
(an empty one: the place and the by-hand rule only), so a repo that takes a newer `docsx` is not failed by a check
it has not taken on yet. It reads current pages only (not a record, not a stale page, not a `no_header` doc):

- **The place.** A `host=` value other than `none` must be a name the `[names] hosts` command prints (a host or a
  group) or one of `[names] places`. No `[names] hosts` command: the value is not checked.
- **By hand.** A fence under a heading whose text holds "by hand" (case ignored), or under any heading below one,
  must carry `host=`. One line per section, however many of its fences lack it.
- **The lines** of a fence tagged with a place. A `\` at a line's end joins the next; a `#` at a line's start or
  after a blank ends it (a comment); a leading `$ ` (a prompt) is dropped; a line is split at `&&`, `||`, `;` and
  `|`, and each part read as words (shell quoting; unbalanced quotes: split at blanks). In each part, `sudo` (with
  its options) and leading `VAR=value` words are dropped. `cd <dir>` moves the folder the rest of the fence runs in
  (from the root at its start; `cd` out of the repo ends the reading). Then by the first word:
  - `ansible-playbook`: each argument ending in `.yml`/`.yaml` (not an option's value) is a file from the current
    folder or from `[commands] playbooks`; each `--limit`/`-l` name (split at `,` and `:`, `!` and `&` dropped; a
    name with `*`, starting with `@` or `~` skipped) is a name of `[names] hosts`; each `--tags`/`-t` word (split at
    `,`; `all`, `always`, `never`, `tagged`, `untagged` pass) is a tag the `[commands] tags` command prints for one
    of the line's playbooks.
  - a path (a word with `/`) under a folder of `[commands] tools`: the file is there.
  - a name of `[commands] names`: a file of that name in a folder of `tools`, or the name is in `elsewhere`.
  - anything else passes. A word with a `<placeholder>`, a `$` or `{{` is skipped (as a first word: the part is).

| Key of `[commands]` | Value |
|---|---|
| `playbooks` | the folder of the playbooks, from the root; none: a playbook is not checked |
| `tools` | folders (globs allowed: `roles/*/files/`) whose files are tools: a path under one must be there |
| `names` | the repo's own tools as typed on a `PATH` (first words checked) |
| `elsewhere` | the names of `names` that live in another repo (not looked for) |
| `tags` | a command (by the shell, from `playbooks`; `{}` the playbook's path from there, quoted) printing its tags: the words of every `TAGS: [...]` list (`ansible-playbook {} --list-tags`), else every word; run once per playbook in a run; none: `--tags` not checked |

The failures (`commands <doc>: ...`), one a line, the section's heading first:

```text
commands docs/run.md: "Setup by hand": a fence with no host= in a by-hand section (host=<place>, or host=none when it is not run)
commands docs/run.md: "Setup by hand": host=web9: no such host, group or place
commands docs/run.md: "Setup by hand": ansible-playbook gone.yml: no such playbook
commands docs/run.md: "Setup by hand": --limit web9: no such host or group
commands docs/run.md: "Setup by hand": --tags nope: no such tag of site.yml
commands docs/run.md: "Setup by hand": tools/gone: no such file
commands docs/run.md: "Setup by hand": netx: no such tool in tools/ nor elsewhere
```

The cost: the `[names] hosts` command is the header check's, run once; the lines themselves are read in a
fraction of a second. A `tags` command runs once per playbook named with `--tags`: an `ansible-playbook
--list-tags` takes seconds, so a repo with a tight budget leaves `tags` out.

## Decisions

An owner's decision is written where it is made, in one form: `(<Name>, <yyyy-mm-dd>[, <how>]: "<the words>")`,
`<Name>` one of `[decisions] who`, `<how>` anything without `:`, `"`, `(` or `)` (`with the coordinator`, `to
the coordinator`). The words run to the first `")`: a `)` inside them (`"keep it (for now)"`) or a `"` not followed
by `)` (`"call it 'the "box"' then"`) is part of them. Every doc is read, records and `no_header` docs too, outside
the header and the fences; a decision may wrap over lines within its paragraph, list item or table row, and its
words are kept with the whitespace collapsed. The same name, date and words in several places is one entry; its
places are sorted by the file's first commit (git's oldest add; a file git has not, last), then path and line; the
entries by date, name, then their first place. Each place has the nearest heading above it and the sentence it
stands in (from after the last `. `, `! ` or `? ` before it to the next such end, within its paragraph).

`--near` lists what almost matches, for a review: a line holding `<Name>: "` and a date elsewhere in it, or
`<Name>, <date>` followed by `,` or `:` (a how, or words without quotes), outside every full match. A bare
`(<Name>, <date>)` is an attribution with no words, not a near match. Why only these two: they are the forms a
session writes when it means a decision and slips; the list is a review's input, not a check.

## Stale pages

`git log` and no more. For each current page (a header with `status: current`, not in a record folder) whose
`checked` is a date not marked `# proposed`: the newest commit touching a path under its `covers` (a file as
written, a folder ending in `/` everything under it, deleted files too); listed when that commit's date (the
committer's, the day it reached the branch) is after `checked` and the commit is later than the page's own last
commit. `<days>` is the commit's date less `checked`: how far the code ran ahead of the page. A page changed after
the code is not listed (whoever changed it had the code in front of them); a page looked at and found right gets
today's `checked`, and leaves the list. Never a failure: code changes all day, and most changes leave the page true.

## Search

A section here is a heading's own text, up to the next heading of any level (so a parent does not match by its
children's words). It matches when its heading or its text holds every word (case ignored, as substrings; a quoted
argument is one word). Ranked: a word in the heading first; then a current page; then by how often the words
stand in it; then path and line. Records (a record folder's file or `status: record`) come last whatever else. The
printed range is the whole section, as `map` and `section` give it.

## The site

`docsx site` writes the source a static-site builder (Zensical, or Material for MkDocs with the same file) turns
into the site; the build and the publishing are the project's own (a script job). Nothing the site needs depends
on a builder's plugin: everything special happens here, before the builder runs. It runs from any folder.

**`site.toml`**: `name` (the site's name), `url` (its address, optional), and one `[[repo]]` per repo in the
site's order: `name` (its folder on the site: letters, digits, `.`, `_`, `-`), `clone` (its clone's path, from
`site.toml`'s folder), `branch` (default `main`), `url` (its web address, for links into code; `/blob/`,
`/tree/` and `/raw/` are put after it, as GitHub and Gitea serve them), `title` (default the name). An unknown key
is refused.

**Gather.** Each clone: `git fetch`, then `origin/<branch>` checked out into `<dir>/worktrees/<name>` (`git
worktree add --detach`; an old one removed first, so a run always reads what was pushed). `--no-fetch` reads the
clone's checkout as it is (no git, a plain folder too: the tests). The repo's files that its `.docsx.toml`'s
`docs`, `records` or `[site] add` match, less `skip`, are copied to `src/<name>/`, the tree kept; a repo with no
`.docsx.toml`: `docs/`, `README.md`, `AGENTS.md`. A symlink is not gathered (said on stderr); a `.md` that is not
clean text is copied as it is (said). So each repo has a folder of its own, and the same path in two repos (a
`docs/log.md` in each) are two pages.

**Rewrite**, a page at a time, outside fences and inline code:

- **A relative link** (`[x](path#anchor)`, `![x](path)`, a `[x]: path` definition) is resolved against the clone's
  place, so a link that leaves one repo for a sibling clone finds the other repo. A file gathered (of this repo or
  another) becomes the site's relative link, the anchor kept. A file not gathered becomes
  `<url>/blob/<branch>/<path>` (`/tree/` for a folder, `/raw/` for an image). With no `url`, a file that is not
  there, or a path outside every repo: the link is left as its text (an image as its alt text, a definition line
  dropped) and reported. Links with a scheme, `//` and `#` alone are left as they are.
- **A fence's `host=<x>`** becomes `title="on <x>"` (`host=none` is dropped).
- **The header** becomes the page's `tags` (its `hosts`, then its `status`) in a frontmatter of only that, and a
  line under the title: `*current, checked <date>*` (` (proposed)` after a `# proposed` date), a `!!! note
  "record since <date>"`, or a `!!! warning "STALE"` holding the `why`. A doc with no header (or a malformed one)
  keeps its top as it is: a repo that has not taken the header on is on the site with its titles.
- **The repo's root `README.md`** is its `index.md` on the site (a builder makes a folder's `README.md` its index,
  which the generated one would clash with), and links to it go there. A repo with its own root `index.md` is
  refused.

**Generate:**

- `src/<name>/index.md`: the README's page, then `## Pages`: the `head` table of the repo's pages with a header,
  the path a link, then the pages with none (`### Other pages`, by title). No README: `# <title>` and the same.
- `src/index.md`: the site's name, each repo's index, the decisions.
- `src/decisions.md`: every repo's decisions (`[decisions] who`), newest first, each with its places as links; a
  link inside the quoted words is its text (its target was the quoting page's).
- `src/llms.txt` and `src/<name>/llms.txt`: a title, then ``- [<path>](<page>.md): <summary>`` per doc (the pages,
  then the records), its title when it has no summary.
- `<dir>/md/`: a copy of each page of `src/` as written, so that the build, after the builder ran, copies it over
  the built site and `.../network.md` is served as markdown beside `.../network/` (a builder makes every `.md` under
  its `docs_dir` a page, so the copies cannot stand in `src/`).
- `<dir>/mkdocs.yml`: `site_name`, `site_url`, `docs_dir: "src"`, `strict: true`, `theme: material`, the
  extensions `admonition`, `attr_list`, `pymdownx.highlight`, `pymdownx.superfences` (the status notes and the
  fences' titles; extensions of the markdown, not plugins), and `nav`: Home; per repo its index and its pages by
  path, then `Records`: by year and month from a leading date in the file's name (newest first), else by folder;
  then Decisions. Block YAML whose every value is a JSON string: no quoting rule of YAML's to get wrong.

`src/` and `md/` are written anew on every run, every list sorted, nothing timed: two runs over the same commits
write the same tree.
