# wiscoai-sessions: instructions for AI agents and humans

How the owner's AI sessions work: the rule files a host's `CLAUDE.md` imports (`rules/`), the hooks (`hooks/`), and
`lanex` (lanes and claims, from the lanes plan's Tasks 2 to 4). It replaces the older rules repo, which stays
read-only; this repo follows its own rules.

- **Read the log first**: `docs/log/`, one file per entry, named `<UTC date>-<HHMM>-<lane>-<slug>.md`. The newest
  three entries are the last three names of `ls docs/log/`. A session adds a new file; it never edits an old one
- **No value of any lab.** The repo is public and shared by every project that adopts it: no host name, address,
  user or repo name of the owner's but this repo's own. "The owner", not a name; neutral examples.
  `tests/no_lab_values_test.sh` guards it; `tests/rules_test.sh` guards the rule files and `template/` (their key
  phrases, the six rule files at most 1828 words, nothing of one project). `rules/handover-start.md` is a seventh
  file, not imported (a closing session that can start sessions reads it): at most 560 words, counted apart;
  `rules/coordinator.md` an eighth, not imported (the coordinator session reads it): at most 980, apart;
  `rules/chains.md` a ninth, not imported (a session that writes, approves or runs a chain reads it, and the
  coordinator): at most 600, apart. `rules/docs.md` is imported by a project that uses `docsx` (the seventh
  imported file): at most 200 words, counted apart, so the six stay at 1828. `bin/lanex-chain` (beside
  `bin/lanex-watch`, which gains `OVER` for it) checks a chain: `show`, `approve`, `begin`, `end`, `stop`, `answer`, `cancel`, `status`; its tests are
  `tests/lanex_chain_test.sh`, plan `docs/superpowers/plans/2026-12-10-chains.md`. `bin/jobx` (the chains design's
  engine 5: tasks, chains and scripts as Slurm jobs; Python, standard library, its head the rules it carries) came
  from the owner's lab repo, where its plan made it; its tests are `tests/jobx_test.py`, run by `tests/jobx_test.sh`
  (not inside a Slurm job: it refuses there by design). A run's place is the lane's worktree at `origin/<lane>`,
  or at `origin/main` when `origin/<lane>` is all on main by content (a rebase-merge, or a tree main already holds;
  a run that commits then deletes that stale branch, by lease, as `lanex close` does, and pushes its head as a new
  one: no `merge -s ours`, whose stale commits `lanex merge`'s rebase would replay); either way it holds
  `origin/main` (a lane with work of its own gets main merged in, a conflict refused at submit and at the run). The older names `--needs-lee`, `Needs: lee` and the setting
  `lee_licence` are still read, so a host's settings need no change; new text says the owner. A task's head line
  `Credit: yes|no` and `jobx submit --credit|--plan` say whether a job wants the API credit; the settings' `credit`
  block (its `key_helper`) makes `submit` write a second rules file, `<key>.credit.json`; with no block nothing
  changes. At `run` (the lab plan's Task 7) a job that wants it reserves through the block's `reserve`, `settle`
  and `exhausted` commands (any failure: the plan, one line why), and goes on once on the plan when the API refuses
  it; the day's cap counts the plan's lines only and warns, never holds (`jobx pause|resume --words`, the owner's).
  `jobx ask "<what>"` (the lab plan's Task 9) is a question as a small read-only job, not held, in `<repo>-ask`
  detached at `origin/main`: `dontAsk`, the read tools, Claude Code's own read-only commands, the queue, the lanes and the settings'
  `ask_allow` lines (exact commands of plain words only); no lane, claim, gate or push; the answer in `jobx show` (`--json` for a program).
  With `ask_wall` (words before its `claude`) it runs behind a wall of the operating system's: its head, "An ask's wall"
  An approval has a size (`jobx approve <chain> --through <n> | --next`, `lanex-chain approve --through <n>`),
  every approve and cancel is a line in the approvals log (`approvals_log`, `jobx history --approvals`), `jobx
  queue` shows a chain as one block with the commands that answer it (`--flat`: a line a job), and a task of
  `Model: none` is script jobs only (its `Allowed:` lines). A chain's submit writes its manifest (`chains_dir`, root's;
  its hash without the commit is the approval id the comments and the log name), refuses what a chain may not run
  (`forbidden`, a playbook with no `--limit` or one no `Touches: host` names, the tofu wrapper beyond `tofu_verbs`),
  and `jobx preview` shows the same without submitting; each job's step 0 checks the manifest, its step, the pinned
  paths (the whole folders of `pinned_live` only for a chain that reaches a host; a file an earlier step's
  `Writes:` names is the chain's own, in jobx and lanex-chain alike: `docs/jobx/pins.md`) and its guests (`guest_check`), exit 7 a stop; a denial, a commit outside `Writes:`, a failed command or a
  playbook's recap beyond `Touches:` is a stop on the way out. `jobx gate` is what an approval page may do and nothing else: one JSON request on its
  input, one JSON answer (`list`, `show`, `approve`, `cancel` for the addresses in `gate_clients`, only what waits
  for the owner now and only by the id `list` gave; `token`, one-time, for a notification's button)
- **`web/jobx-page`** is the owner's approval page in front of `jobx gate` (one Python file, standard library and
  the `ssh` client; the board, a chain's steps with the gate's sizes and words, a job's text, the approvals log): it
  serves only the proxy in front, takes the client from `X-Forwarded-For`'s right-most entry that is not a proxy,
  passes it to the gate as `from`, and words no release itself. Its settings are environment variables (its head);
  its tests `tests/jobx_page_test.py` (a fake gate), run by `tests/jobx_page_test.sh`
- **`bin/docsx`** reads a repo's docs by their parts (`map`, `section`, `head`; a header of five fields in YAML
  frontmatter, read by a parser of its own; a repo's facts in `.docsx.toml`) and checks them (`check`: `header`,
  `links`, `refs`, `gen`, `facts` (a table held against the code's names, `[[facts]]`), `commands` (a fence's
  `host=`, by-hand sections tagged, a tagged fence's playbooks, `--limit`, `--tags` and tools there); with `--full`
  or `--nightly` also `xrefs` (`<repo>:<path>.md` "Heading" into the clones of `[xrefs] repos`) and `web` (a current
  page's http(s) link answering 404 or 410: a warning, never a failure), a failure in `.docsx-known` passing; `gen` writes the generated block and the tables between `docsx:table` markers; `propose` a header
  for a doc that has none, its `checked` marked `# proposed`, which only `check --full` fails; the readers
  `decisions` (the owner's `(<Name>, <date>: "<words>")`, one entry per decision with its places; `--near`),
  `stale` (current pages whose `covers` changed after `checked`; always exit 0) and `search` (sections by words,
  ranked); `site` (several repos' docs gathered from their clones into a site's source, rewritten, and the
  builder's `mkdocs.yml`, the index pages, `decisions.md`, `llms.txt` generated; fixtures `tests/fixtures/docsx/site/`)): one Python file,
  standard library, Python 3.11 or newer, its head the rules it carries, no value of any lab. Its tests are
  `tests/docsx_test.py` (fixtures `tests/fixtures/docsx/repo/` and `check/`), run by `tests/docsx_test.sh`. Its
  contract is `docs/docsx/commands.md` (each command, exit codes, `.docsx.toml`, `.docsx-known`, references). Its
  plan is in the owner's lab repo (Part 1 of the docs plan, Tasks 1 to 3 done; Task 9a, `facts`, docsx 4; Task 10, `commands`, docsx 5; Task 12a, `decisions`, `stale`, `search`, docsx 6; Task 13a, `xrefs`, `web`, `--nightly`, docsx 7; Task 14, `site`, docsx 8)
- **`bin/lanex-msg`** (reached as `lanex msg`) is the message box between sessions in a PostgreSQL database: `init`,
  `status`, `send`, `read`, `ack`, `list`, `coordinator`, `watch` (its unit `template/lanex-msg-watch.service`), `wait`. A lane reports and answers through it (`rules/lanes.md`: `lanex msg send coordinator`, `lanex msg ack`; its question
  to the owner is plain text, never a question box, and a box shown all the same carries "As the coordinator
  relays", which is `lanex msg read --answer`: the newest unacknowledged answer with the owner's words, in full), the
  coordinator relays the owner's answer and writes to lanes through it (`rules/coordinator.md`: `--kind answer
  --owner-words`, only for words the owner said to that session); the session tools stay for the nudge, for safety
  and for a box that is down. **The hooks** (`hook <event>`, their lines `template/msg-hooks-settings.json`) show a
  lane's messages at a session's start, a prompt, a tool call's end and a turn's end, within a second or not at all;
  at a question box's end the hook `PostToolUse-ask` (the template's two lines, `"matcher": "AskUserQuestion"`) asks
  the database whatever the flag says; a mark per session (`message_seen`, schema 2) shows an answer, a question, a task or a
  stop once to each session of a lane, for 24 hours from its first showing and never once acknowledged; a note or a
  nudge is shown whole to one session of a lane, the next gets a count once and `lanex msg read --notes`;
  the hook `Stop-wait` (`asyncRewake`) is the idle session's waiter, `send --wait` tells the sender whether it was
  shown. **A `stop`** (`send --urgency stop`) stands in the lane's stop file (`inbox/.stop.<lane>`); the template's
  `PreToolUse` line runs the launcher `hooks/msg-pre` (`#!/bin/bash`: nothing held, no Python, about 9 ms; its test
  `tests/msg_pre_test.sh`), and `hook PreToolUse` refuses every tool call of a lane `msg.conf`'s `stop=` names but a
  plain `lanex msg ack|read|list|status|send`, from the file alone; the kill file `pre.off`, the fuse at 20
  refusals; plan `docs/superpowers/plans/2026-12-19-msgbus-stop-yes.md`. **The watcher** (`watch`, one a host) turns a new row into the flag the hooks look at. **The watch's lines:**
  `bin/lanex-watch` reads the box for `MESSAGE` (the coordinator's own box), `UNREAD` (a lane's message not read in
  time: the nudge) and `WATCHER` (a host's watcher is dead), and its head says what the coordinator does with every
  line (plans `docs/superpowers/plans/2026-12-14-msgbus.md`, the rules its Task 6, and
  `docs/superpowers/plans/2026-12-16-msgbus-flow.md`; Python, standard library, its head
  the rules it carries). Its contract is `docs/lanex/msg.md`; its tests
  `tests/lanex_msg_test.py` (a throwaway cluster by `initdb`), run by `tests/lanex_msg_test.sh`. With no `msg.conf` it
  changes nothing
- **`skills/whatsup/`** is the command `/whatsup` ("what's up?" to a session): `SKILL.md`, the five situations and
  what is said in each (at most 900 words), and `look`, the read-only facts it starts from (Python, standard library, its head the
  rules it carries; it lists the box and marks nothing). A change to the text is tried on real sessions, as
  `tests/behaviour.md` "What's up?" says; tests `tests/whatsup_test.py`, run by `tests/whatsup_test.sh`. A host links the
  folder into `~/.claude/skills/`
- **`docs/superpowers/`**: this repo's own designs and plans. The hand-over that starts the next session (design
  of 2026-11-26, its plan) is there; its design's last section lines it up with lanes
- **`docs/lanex/`**: the contract of `lanex` as a tool (`format.md`, `commands.md`, `hooks.md`), written before
  its code (plan `docs/superpowers/plans/2026-12-07-lanex-tool.md`). Today's `bin/lanex` is still the bash script;
  the Go `lanex` (`cmd/`, `internal/`, `go.mod`) is built by `./test` to `build/lanex` (ignored by git) and is on
  no path until the plan's switch (Task 9). Its behaviour tests are `tests/go/*_test.sh` (helpers `tests/go/lib.sh`,
  any binary by `LANEX_BIN`), its inner ones `go test ./...`
- **`./test` before every commit**: it runs every `tests/*_test.sh` and, when `go` is on the PATH, `gofmt`, `go vet`,
  the build, `go test` and `tests/go/*_test.sh`; it must exit 0. `shellcheck` on every script. The Go version is
  `go.mod`'s `go` line, installed by the adopting project (pinned to the same)
- **Every script's head** says what it does, its usage, its exit codes, and which rule it carries and why. bash for
  hooks, the launcher and tests, two-space indents; Go for `lanex` (standard library, `gofmt`; a package's head
  says what it is for, an exported name's comment what it does and why)
- **`hooks/memory-sync`** keeps a folder of memory notes (a git clone) in step between machines, as the
  `SessionStart` and `SessionEnd` hooks, and fast-forwards this repo's clone in the background when it is clean.
  Its offline test: `tests/memory_sync_test.sh`
- **`hooks/ps-guard`** (with `ps-guard.py`) is a `PreToolUse` hook in front of every Bash, Monitor, PowerShell, Write
  and Edit call: it refuses PowerShell that defines a function named after a built-in alias. It may never hold a
  session up: exit 0 whatever happens, an unclear case passes, its switch is the file `ps-guard.off`
  (`docs/ps-guard.md`). Its tests give it its input over a socket, as the session program does
- Hosts follow `main`: every push reaches their next session. Keep `main` working
