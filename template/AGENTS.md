# <project>: instructions for AI agents and humans

The one instruction file of this repo (`CLAUDE.md` holds `@AGENTS.md`). The shared rule files come first (the
host's `CLAUDE.md` imports them before this file); this file holds what is the project's own and wins where the
two differ. The owner they speak of is <name>.

<What this is, in two or three lines: what it does, for whom, what state it is in.>

## Where things are

- `docs/log/`: the log, one file per entry, named `<UTC date>-<HHMM>-<lane>-<slug>.md` (`lanex log <slug>` prints
  the name). The newest three are the last three names of `ls docs/log/`. A session adds a file; it never edits
  an old one
- `./test`: every check, exit 0 when all pass; run before every commit
- `.lanex/check`: what `lanex merge` runs in a lane's worktree before the lane reaches `main` (here: `./test`)
- <the code, the docs, the plans: one line each>
- <if the docs carry the header: `.docsx.toml` (the repo's settings for `docsx`), `.docsx-known` (the known
  failures, a list that only shrinks); a doc that describes what runs carries the header (`rules/docs.md`);
  `docsx check` runs in `./test`>

## Lanes

**This repo has lanes** (the rule file `lanes.md`): a session works in its lane's worktree, `<repo>-<lane>`,
never in the main checkout.

- The main checkout is for merges (`lanex merge`) and for: <what else, or "nothing else">
- What is claimed before it is touched (`lanex list` shows each with its pools): <the hosts and tools>
- Every task in a plan carries `Model:` and `Needs:` (`nothing`, `any <pool>`, or a name with its reason in
  brackets)
- <what `.lanex/open` sets up in a new worktree, if the repo has one>

## Where to run what

<The places work runs, if more than one, and which task runs where.>

## Never

- <what must never happen in this project, beyond the rule files' lists>
