# wiscoai-sessions

How a set of AI coding sessions (Claude Code) work on the same projects: the rules they are given, the hooks that
keep their notes in step between machines, and `lanex`, which lets several sessions work on one repo at once
without colliding (lanes and claims). Plain markdown and bash, written for any project; no value of
any one lab in it.

## Files

| Path | What it is |
|---|---|
| `rules/sessions.md` `handover.md` `models.md` `working.md` `memory.md` `lanes.md` | the rule files a host's `CLAUDE.md` imports (`handover.md` with an offer to start the next session) |
| `rules/docs.md` | how a session reads and writes a repo's docs: the header's fields and three states, a big page read by `docsx map` and `docsx section`, `checked` and `stale` when a page is seen true or wrong, a section quoted as `` `path.md` "Heading" ``, the owner's decisions quoted where they are made, a block's place (`host=`); **imported** by a project that uses `docsx`, at most 200 words, counted apart from the six |
| `rules/handover-start.md` | how a closing session starts its successor and archives itself; **not imported**: read only at closing, by a session that can start sessions |
| `rules/coordinator.md` | the one session the owner drives lanes through: the board, starting lanes, reports, tidying, its own hand-over, and the owner's two commands ("let's talk about", "let's work on ... on ..."); **not imported**: read by the coordinator |
| `rules/chains.md` | tasks the owner approved once to run in a row, each checked by `bin/lanex-chain` (`show`, `approve`, `begin`, `end`, `stop`, `answer`, `cancel`, `status`); **not imported**: read by a session that writes, approves or runs a chain, and by the coordinator |
| `skills/whatsup/` | the command `/whatsup`, or "what's up?" asked of any session: how it stands (waiting on the owner, waiting on something else, in progress, stopped, done and saved), with the owner's open questions asked again, or an offer to report and archive itself; in the coordinator's session the overview of all lanes. `look` beside it gathers the facts and writes nothing (`--saved`: is anything unsaved; its head says all). Tests: `tests/whatsup_test.py`, by `tests/whatsup_test.sh` |
| `bin/lanex` | lanes, claims, the board, merge and close (one file; usage in its head) |
| `bin/lanex-chain` | the chain checker (usage and record in its head); `bin/lanex-watch` waits for a lane that needs the coordinator, `OVER` for a chain's task past its limit |
| `bin/jobx` | a plan's task, a chain or a script run as Slurm jobs, the owner's yes a held job released (Python, standard library; every rule it carries in its head); `rules/chains.md` "With a job runner". On a job runner a project installs it root's (a job must not change the tool that runs it) with its settings in `/etc/jobx/jobx.json`. A task's `Credit: yes|no` line and `submit --credit|--plan` say whether a job wants the API credit (kept in its `.job.json`; with a `credit` block in the settings a second rules file `<key>.credit.json` carries `apiKeyHelper`; with none nothing changes). At `run` such a job reserves its budget with the block's `reserve` command (between the claims and the gate), runs on `<key>.credit.json` when it is taken and on the plan with one line why when not, settles after, and goes on once on the plan when the API refuses it; the ledger says who paid (`paid`). The day's cap counts the plan's lines and only warns (`jobx pause|resume --words` is the owner's answer). `jobx ask "<what>"` is a question as a small read-only job, not held: `dontAsk` with the read tools, Claude Code's own read-only commands (git's among them; no `git ... *` line: `--output` writes), the queue, the lanes and the settings' exact `ask_allow` lines, `xargs` denied; in `<repo>-ask` at `origin/main`; 30 turns, 10 minutes, $1 / $3 / $5; the answer in `jobx show`. Tests: `tests/jobx_test.py`, by `tests/jobx_test.sh` |
| `bin/docsx` | a repo's docs read by their parts: `map` (a doc's headings with their line ranges), `section` (one section), `head` (the headers as a table); the header is five fields of YAML frontmatter, read by its own parser; a repo's facts in `.docsx.toml` (Python, standard library; every rule it carries in its head). `check` (`header`, `links`, `refs`, `gen`, against the known failures in `.docsx-known`, a list that may only shrink) and `gen` (the generated "Where things are" block, one line per doc). `propose` (a header proposed for each doc that has none, as a diff or `--write`: the migration). Its contract: `docs/docsx/commands.md`. Tests: `tests/docsx_test.py` (fixtures `tests/fixtures/docsx/repo/`, `tests/fixtures/docsx/check/`), by `tests/docsx_test.sh` |
| `hooks/memory-sync` | keeps the notes' folder in step between machines (`SessionStart`, `SessionEnd`) |
| `hooks/ps-guard` | refuses a tool call with PowerShell that defines a function named after a built-in alias (`function rd` would run `Remove-Item`), before it runs (`PreToolUse`); what it sees, switching it off: `docs/ps-guard.md`. Tests: `tests/ps_guard_test.py`, by `tests/ps_guard_test.sh` |
| `template/` | a new project's start: `AGENTS.md`, `docs/log/.gitkeep`, `.lanex/check` |
| `test`, `tests/*_test.sh` | the runner and one file per part |
| `AGENTS.md`, `CLAUDE.md` (`@AGENTS.md`), `README.md`, `docs/log/` | its own instructions and log |
| `docs/superpowers/` | designs and plans of this repo's own (the hand-over that starts the next session) |

## How a host gets it

Clone it beside your projects, in the folder your sessions start in:

```
git clone https://github.com/leewiscovitch/wiscoai-sessions.git
```

and import the rule files, then your projects' own, from that folder's `CLAUDE.md`:

```
@wiscoai-sessions/rules/sessions.md
@wiscoai-sessions/rules/handover.md
@wiscoai-sessions/rules/models.md
@wiscoai-sessions/rules/working.md
@wiscoai-sessions/rules/memory.md
@wiscoai-sessions/rules/lanes.md
@wiscoai-sessions/rules/docs.md
@<project>/AGENTS.md
```

(`docs.md` only where a project's docs carry the header and are checked by `bin/docsx`.)

Link the command into the user's skills, so every session of that user has it (and follows this clone):

```
mkdir -p ~/.claude/skills
ln -s "$PWD/wiscoai-sessions/skills/whatsup" ~/.claude/skills/whatsup
```

Where `jobx` runs on another host, `~/.local/state/lanex/whatsup.conf` says how to ask it: `jobs=ssh <host> jobx queue`.

The rule files are read from disk when a session starts. A wrong path fails silently, so ask a new session which
instruction files it was given.

### Sharing the notes between machines

Claude Code keeps memory notes in a folder per project on each machine. To give every machine the same notes:

1. Make a **private** repository of your own for them (the notes are about you; never a public repo) and clone it
   on each machine, e.g. to `/home/you/memory`. Each machine needs push access to it.
2. Point Claude Code at the clone and run `hooks/memory-sync` as two hooks, in a settings file for the machine
   (`~/.claude/settings.json`, or the managed settings file, `/etc/claude-code/managed-settings.json` on Linux;
   `autoMemoryDirectory` is ignored in a project's own settings). Absolute paths:

   ```json
   {
     "autoMemoryDirectory": "/home/you/memory",
     "hooks": {
       "SessionStart": [{ "hooks": [{ "type": "command",
         "command": "/home/you/wiscoai-sessions/hooks/memory-sync start /home/you/memory" }] }],
       "SessionEnd": [{ "hooks": [{ "type": "command",
         "command": "/home/you/wiscoai-sessions/hooks/memory-sync end /home/you/memory" }] }]
     }
   }
   ```

3. Import `rules/memory.md`, so sessions know what belongs in a note.

`start` commits what a session left, pulls and pushes, prints the index lines its pull added (a hook's output
reaches the session), and fast-forwards this repo's clone in the background when nothing is being worked on in it;
`end` commits, pulls and pushes. Both always exit 0 and give up on the network after `MEMORY_SYNC_TIMEOUT` seconds
(default 5). Nothing is ever reset or force-pushed; a conflict leaves the local notes committed and tells the next
session one line starting `memory-sync: notes out of sync`. Point the setting at the clone only once it exists.

## What your project's own file must say

- **The owner's name**: the rules speak of "the owner"
- **The log's path**, if not `docs/log.md`
- **The places work runs**, if more than one, and which task runs where
- **Whether it has lanes** (`rules/lanes.md`), what is claimed there, and what the main checkout is for
- **Whether its docs carry the header** (`rules/docs.md`, a `.docsx.toml` at its root), and where `docsx check` runs

A new project starts from `template/`: copy its three files, fill in `AGENTS.md`'s `<...>` places, add a `./test`.

Your project's file wins where the two differ.

## Time display

Everything stored, logged, committed or configured is UTC. Times printed for a person (the board's SINCE column,
`silent since` and `reserved ... from` in the Go board, the clock in `lanex-chain begin` and `answer`) are shown in
`LANEX_DISPLAY_TZ`, default `America/New_York` (EST/EDT). Set it to `UTC` (or any zone name) in the environment to
change it; an unknown name falls back to UTC in the Go `lanex`.

## Updating

Hosts follow `main`: `git -C wiscoai-sessions pull` (the hook does it at every session start). A running session
keeps what it loaded; the next one picks up the change.

## Tests

`./test` runs every `tests/*_test.sh`; exit 0 only if all pass.

## Licence

MIT, see `LICENSE`.
