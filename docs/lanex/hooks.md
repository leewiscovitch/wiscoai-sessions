# `lanex`: the session program's hooks, as read

Part of the contract (with `format.md` and `commands.md`): which events of the session program call
`lanex hook`, what each one's input holds, and what is missing. Read from the session program's own documentation
on 2026-12-07 (Claude Code: `https://code.claude.com/docs/en/hooks`, the whole page, and the status line's page
`.../statusline`), not from memory. "Not documented" below means those two pages do not say; Task 5 of the plan
tries each such point and writes what it saw here.

## What a hook is

A command the session program runs at an event. The event's data arrives as one JSON object on stdin.

- **Fields every event carries:** `session_id`, `transcript_path` (the conversation's file; written behind the
  conversation, it may lag), `cwd` (the session's folder now: it follows a `cd`), `hook_event_name`. Most also
  carry `permission_mode`. Inside a subagent the input also has `agent_id` and `agent_type` (`agent_type` alone is
  also there when the whole session runs as a named agent, so only `agent_id` marks a subagent; that `agent_id` is
  absent in the main session is not documented in so many words)
- **Where it runs:** in the session's current folder, with the session program's environment, in a session of its
  own without a terminal. `CLAUDE_PROJECT_DIR` is the folder the session started in and does not follow a `cd`.
  No variable holds the session's id: it is only in the input
- **Exit code 0:** done. JSON on stdout is read as the hook's answer; plain text on stdout becomes context for the
  model at `SessionStart` and `UserPromptSubmit` (so `lanex hook` prints nothing there). stderr is not shown to
  the model
- **Exit code 2:** on an event that can block, blocks it, stderr as the reason. `lanex hook` never exits 2
- **Any other code:** an error that blocks nothing; the session goes on
- **Timeouts:** 600 s by default for a command, 30 s at `UserPromptSubmit`, and **1.5 s for all `SessionEnd`
  hooks together** unless the hook's own `timeout` raises it (up to 60 s). A hook that times out blocks nothing
- **Several hooks of one event run in parallel.** `"async": true` runs a command hook in the background; not used
  here (two events of one session could then reach the board out of order)
- **Trust:** in an interactive session, hooks are held back until the folder is trusted. Sessions without a
  terminal (`-p`, the SDK) treat the folder as trusted; the documentation says the same events fire wherever the
  program runs
- **Where they are configured:** `hooks` in a settings file: the user's (`~/.claude/settings.json`), the
  project's (`.claude/settings.json`, `.claude/settings.local.json`), or the managed one. Entries of all levels
  are merged, none replaces another; the same handler in two files runs once

## The events `lanex` uses

| The spec's row | Event (matcher) | Calls | Fields used |
|---|---|---|---|
| a session starts | `SessionStart` (any `source`: `startup`, `resume`, `clear`, `compact`, `fork`) | `lanex hook start` | `session_id`, `cwd` |
| a session starts: whom to report to | `SessionStart` | `lanex coordinator --line`, or `hooks/coordinator-line` (the same, quiet and under a timeout when `lanex` is missing or slow) | none; prints `coordinator: <id> (since <time>)` into the session, nothing when none is set |
| a session enters a lane's folder later | `CwdChanged` | `lanex hook start` | `session_id`, `cwd` (also `old_cwd`, `new_cwd`) |
| the question dialog is about to open | `PreToolUse` (`AskUserQuestion`) | `lanex hook ask` | `tool_input.questions[].question` |
| the owner answers the dialog | `PostToolUse` (`AskUserQuestion`), `PostToolUseFailure` (`AskUserQuestion`) | `lanex hook prompt` | none |
| the owner sends a message | `UserPromptSubmit` | `lanex hook prompt` | none (`prompt` holds the text; not stored) |
| a turn ends | `Stop`, `StopFailure` | `lanex hook turn-end` | `stop_hook_active` |
| the session ends | `SessionEnd` | `lanex hook end` | `reason` (`clear`, `resume`, `logout`, `prompt_input_exit`, `other`) |

What the reading added to the spec's table, each decided here:

- **`CwdChanged` also calls `start`.** A session is often started in a folder above its lane and told to `cd`
  there; its `SessionStart` then sees no lane. `start` is therefore "this session is in this lane": it records
  the session when the lane's `session=` is not this one, and writes nothing otherwise
- **The dialog's answer is not a message.** While the question dialog is open the turn is inside a tool call; the
  answer comes back as the tool's result, and `UserPromptSubmit` does not fire. So `PostToolUse` and
  `PostToolUseFailure` on `AskUserQuestion` call `prompt` too. Whether a dialog the owner dismisses fires
  `PostToolUseFailure` is not documented; if it fires neither, the lane stays `waiting` until the next message or
  the turn's end (see `turn-end` in `commands.md`)
- **`UserPromptSubmit` is not only the owner:** it also fires for scheduled prompts, a background subagent's
  report and a message from another session. Each means the session works again, so `running` is right; a
  question set by `lanex ask` is cleared by them too. Accepted
- **`Stop` does not fire when the owner interrupts a turn,** and an error of the service fires `StopFailure`
  instead (which can block nothing; mapped to `turn-end`). After an interrupt the lane reads `running` until the
  next event. The notification `idle_prompt` (about a minute after the program finished, nobody typing) would
  cover it; whether it fires after an interrupt is not documented. Left out until Task 5 has tried it
- **`SessionEnd` with `reason` `clear`:** the same process goes on and a `SessionStart` (`source` `clear`)
  follows with a new `session_id`. `end` writes nothing for `clear`; the `start` that follows records the new id.
  Every other reason is the session's end
- **`SessionEnd` has 1.5 s:** its hook is given `"timeout": 5` in the settings, and `lanex hook` keeps its own
  deadline of 2 s whatever the event
- **Subagents:** the user's hooks also fire inside a subagent, with `agent_id` in the input. A subagent's end is
  its own event (`SubagentStop`), so `Stop` is always the main session's. `lanex hook` ignores an input that
  carries `agent_id`, but for `ask` (a subagent's question to the owner is still a question)

## Finding the lane

`lanex hook` reads the input, then looks in its local copy of the board, without fetching:

1. the lane whose `session=` is the input's `session_id` and whose `host=` is this host; else
2. the lane whose worktree on this host holds the input's `cwd` (the process's own folder when `cwd` is missing).

Neither: exit 0, nothing printed, no network touched. So a session that steps out of its lane's folder for a
command still reports to its lane, and a session that belongs to no lane costs one local look per event.

## The session's process

`pid=` and liveness need the session program's process id. **Not documented:** the pages do not say that the hook
is a child of the session program, and no input field holds a process id. `lanex hook start` takes the nearest
ancestor of the hook (up to eight up) whose command line is a session's own:

- **Seen on 2026-12-08**, on a host that serves sessions by remote control (from a session's own shell, reading
  `/proc/<pid>/cmdline` up the chain): the session's process is `<home>/.local/share/claude/versions/<version>
  --print --sdk-url ... --session-id ...`: its first word's last part is the version, not `claude`. Above it
  runs `claude remote-control ...`, the server every session of that host shares, and above that its keeper
  (a shell loop in `tmux`). The server must never be taken for the session: a lane would then read alive as long
  as the host serves anyone
- **The rule:** a command line whose first word's last part is `claude` or whose first word holds
  `/claude/versions/`, or node running the package's script; never one with the word `remote-control`. None found:
  `pid=` stays empty, and such a lane is judged by the boot id and by `SessionEnd` only (a session that crashed on a
  host that stayed up then reads `running` until someone looks; the beat says `no pid` in its note)
- **The seam** `LANEX_SESSION_PID` (commands.md) stands in for the search in tests
- **Not tried yet,** needing a live session with these hooks in its settings (the switch, plan Task 9, step 4):
  that the hook's chain does reach the session's process (a hook may be run through a shell of its own); that
  `agent_id` is absent in the main session; whether a dismissed dialog fires `PostToolUseFailure`; whether
  `idle_prompt` fires after an interrupt

## The cost so far

**No hook's input carries the session's cost.** (`SessionStart` on a resume has `context_tokens` and an estimate
of one cache write; a subagent's result has its own tokens. Neither is the session's total.) The transcript's
format is not documented; the examples only show that it is a `.jsonl` file.

The status line's input does carry it: `cost.total_cost_usd`, "estimated session cost in USD, computed
client-side at list price", beside `session_id`, `transcript_path` and `workspace.current_dir`. That is the
measure the spec's budget names. So:

- **The contract is `lanex spent <lane> <usd>`** (`commands.md`), called by whoever can read the cost. The
  `turn-end` hook reads no cost from its input
- **The stand-in to try in Task 14:** `lanex hook status`, set as the status line's command. It reads the status
  line's JSON, keeps `cost.total_cost_usd` in `$LANEX_HOME/cost/<session_id>` (a local file, no board write),
  and passes its stdin on to the command named after `--` (the owner's own status line), printing that command's
  output. `turn-end` then reads the file and updates `spent=` as the spec says. Whether a status line is run at
  all in a session without a terminal is not documented; where it is not, `spent=` is only what `lanex spent`
  was given, and the budget's stop does not fire by itself there

## At the budget

`turn-end`, at the lane's budget, sets `waiting` with the question and answers the `Stop` event on stdout with

```json
{"decision": "block", "reason": "lanex: budget of 5 reached. Ask the owner with the question dialog whether to go on, and stop if the answer is no."}
```

`decision: "block"` at `Stop` keeps the turn going with `reason` given to the model. The input's
`stop_hook_active` is `true` when the turn already goes on because of a stop hook: `turn-end` then answers
nothing, so it asks once per stop, never in a loop (the program itself stops after eight such turns in a row).
This is the only output `lanex hook` ever prints.

## The settings' lines

For the user's or the managed settings file of every host that runs sessions (Task 5 puts them in
`template/hooks-settings.json`). `lanex` must be on the path of the session program's environment.

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command", "command": "lanex hook start", "timeout": 5 } ] },
      { "hooks": [ { "type": "command", "command": "lanex coordinator --line", "timeout": 5 } ] }
    ],
    "CwdChanged": [
      { "hooks": [ { "type": "command", "command": "lanex hook start", "timeout": 5 } ] }
    ],
    "PreToolUse": [
      { "matcher": "AskUserQuestion",
        "hooks": [ { "type": "command", "command": "lanex hook ask", "timeout": 5 } ] }
    ],
    "PostToolUse": [
      { "matcher": "AskUserQuestion",
        "hooks": [ { "type": "command", "command": "lanex hook prompt", "timeout": 5 } ] }
    ],
    "PostToolUseFailure": [
      { "matcher": "AskUserQuestion",
        "hooks": [ { "type": "command", "command": "lanex hook prompt", "timeout": 5 } ] }
    ],
    "UserPromptSubmit": [
      { "hooks": [ { "type": "command", "command": "lanex hook prompt", "timeout": 5 } ] }
    ],
    "Stop": [
      { "hooks": [ { "type": "command", "command": "lanex hook turn-end", "timeout": 5 } ] }
    ],
    "StopFailure": [
      { "hooks": [ { "type": "command", "command": "lanex hook turn-end", "timeout": 5 } ] }
    ],
    "SessionEnd": [
      { "hooks": [ { "type": "command", "command": "lanex hook end", "timeout": 5 } ] }
    ]
  }
}
```

## The inputs, as the documentation shows them

What Task 5's tests feed `lanex hook` (paths shortened):

```json
{"session_id":"abc123","transcript_path":"/home/user/.claude/projects/x/abc123.jsonl","cwd":"/home/user/repo-one","hook_event_name":"SessionStart","source":"startup"}
{"session_id":"abc123","transcript_path":"...","cwd":"/home/user/repo-one","hook_event_name":"CwdChanged","old_cwd":"/home/user","new_cwd":"/home/user/repo-one"}
{"session_id":"abc123","transcript_path":"...","cwd":"/home/user/repo-one","permission_mode":"default","hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"Wipe host-c?","header":"Wipe","options":[{"label":"Yes","description":"..."},{"label":"No","description":"..."}],"multiSelect":false}]},"tool_use_id":"toolu_01"}
{"session_id":"abc123","transcript_path":"...","cwd":"/home/user/repo-one","permission_mode":"default","hook_event_name":"UserPromptSubmit","prompt":"go on"}
{"session_id":"abc123","transcript_path":"...","cwd":"/home/user/repo-one","permission_mode":"default","hook_event_name":"Stop","stop_hook_active":false,"last_assistant_message":"Done.","background_tasks":[],"session_crons":[]}
{"session_id":"abc123","transcript_path":"...","cwd":"/home/user/repo-one","hook_event_name":"SessionEnd","reason":"other"}
```

A dialog with several questions is stored as their texts joined by ` / `.

## Missing, and what stands in

| Wanted | Found | Then |
|---|---|---|
| the session's process id | not documented | tried in Task 5 (above); else no `pid=`, the boot id and `SessionEnd` only |
| the cost in a hook's input | not there | `lanex spent`; `lanex hook status` from the status line, tried in Task 14 |
| the transcript's format | not documented | not read by `lanex` |
| an event when the owner interrupts a turn | none | the lane reads `running` until the next event; `idle_prompt` tried in Task 5 |
| an event when the dialog is dismissed | not documented | the next message or turn end clears `waiting` |
| a question asked in plain text, no dialog | no event can know | `lanex ask "<question>"`, by the session |
| a session waiting on a permission prompt | the notification `permission_prompt` (after about 6 s) | not in the spec; not used. It would need a hook on every tool's result to clear it; the owner's to add later |
