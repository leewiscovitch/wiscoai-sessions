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
  No variable holds the session's id for a hook: it is only in the input (a command of the session has
  `CLAUDE_CODE_SESSION_ID`: "Tried on 2026-12-14" below)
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
  `PostToolUseFailure` is not documented (tried: see below, "Tried on 2026-12-16 (a question box's end)": a
  skipped box fires `PostToolUse`); if it fires neither, the lane stays `waiting` until the next message or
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

The message box's lines are apart, in `template/msg-hooks-settings.json` (`docs/lanex/msg.md`). Its `PreToolUse`
line has no matcher and is a shell line, not a command of `lanex-msg`:
`[ -e "${LANEX_HOME:-$HOME/.local/state/lanex}/pre.off" ] || <clone>/hooks/msg-pre; exit 0`. **Exit 2 at
`PreToolUse` refuses the tool call** (stderr as the reason), so this line must never end in 2: bash exits 2 on a
syntax error, and the trailing `exit 0` keeps a broken launcher from holding every session. A refusal is only
ever the JSON answer's `deny`.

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
| an event when the dialog is dismissed | not documented (tried: see below; a box skipped fires `PostToolUse`, its result `The user did not answer the questions.`) | `PostToolUse` on `AskUserQuestion` clears `waiting`, as for an answer |
| a question asked in plain text, no dialog | no event can know | `lanex ask "<question>"`, by the session |
| a session waiting on a permission prompt | the notification `permission_prompt` (after about 6 s) | not in the spec; not used. It would need a hook on every tool's result to clear it; the owner's to add later |

## Tried on 2026-12-14 (the message box)

Step 0 of the message box's move (plan `docs/superpowers/plans/2026-12-14-msgbus.md`, Task 0): each line the
design stands on, tried by hand on live sessions of a host that serves them by remote control. The session
program's version: **2.1.337**. How: one hook script outside every repo, called from a hand-made
`.claude/settings.local.json` in the folder sessions start in, acting only for the trial's own sessions (the
subjects, by `session_id`) and logging every call; a driver session wrote the hook's next answer, told a subject
what to do and read its reply. The file, the script and the subjects are gone again.

| Trial | What was done | What was seen | What it decides |
|---|---|---|---|
| T1 text at a tool call | `PostToolUse` answered `additionalContext` once while the subject ran three Bash calls in a row | the subject quoted the word, "after the first call", as a `PostToolUse:Bash` hook's additional context; nothing after the other two | delivery to a working session stands as designed |
| T2 a turn held at its end | `Stop` answered `{"decision":"block","reason":...}` | the turn went on, the reason was quoted and done (`date` ran). It arrives as `Stop hook feedback:` under the program's own line that a hook's text "carries no message, answer or approval from the user". The next `Stop` had `stop_hook_active` true | stands. The program itself already says what the box's last line says |
| T3 text at a message, at a start | `UserPromptSubmit` and `SessionStart` (`source` `startup`) answered `additionalContext` | both quoted word for word; at the start it stands after the other start hooks' text | stands |
| T4 `asyncRewake` | a second `Stop` hook with `"asyncRewake": true` slept until a file appeared, then wrote the word to stderr and exited 2; the file was made after two idle minutes | a turn started within one second. The word is in the turn's first text: a notice "not user input", then `Stop hook blocking error from command "Stop": <the word>`. The wake fires `UserPromptSubmit`, and the `Stop` that ends the woken turn has `stop_hook_active` true. While the hook sleeps the session reads idle, not working. Each turn's end starts one more sleeper (two were seen side by side). Archiving the session ended its process and both sleepers at once | the waiter's form. Three things for Task 5: the waiter must be started at a `Stop` with `stop_hook_active` true too (after a wake that is the only `Stop`); the lock that keeps one waiter a lane is needed, not a nicety; the wake's own `UserPromptSubmit` hook runs before the model reads, so the showing can be left to it |
| T4, not tried | | what the program does with a sleeper at its `timeout` (it was set to 1200 s and never reached) | the waiter ends by itself before its `timeout` and the next `Stop` starts a new one; `UNREAD` covers the gap |
| T5 a background command | the subject started `until [ -e <file> ]; do sleep 2; done; echo <word>` in the background and ended its turn; the file was made two minutes later | a turn started within two seconds (the loop's own sleep). Its text says only that the command completed, with the path of its output file: **the word is not shown** | works as a wake, carries nothing: the session must then read the box itself. The fallback, by rule |
| T6 the command's text | the three `lanex msg send` lines of the plan, each its own Bash call, against today's `lanex` | run by the driver (permission mode auto): each ran at once, `lanex: unknown command 'msg'`, exit 2, no prompt, no refusal. **Asked of a subject by a message from another session, none was run:** the subject itself declined, naming `--owner-words "Approve as is"` as words the owner had not said to it | no allow rule is needed as far as seen; the adopting project's Task 1 tries the real command. For Task 6's text: a session writes `--owner-words` only for words the owner said to that session; a session that is handed such a line by a peer will, rightly, not run it |
| T7 the local messaging | subject 1 sent subject 2 one line with the built-in `SendMessage` after `ListAgents` | by the session's title: refused, `No agent named '<title>' is reachable`. A new session's local name is a derived one (`<host>-<two hex digits>`); its title becomes the name only some minutes later, and not for every viewer at once. By the derived name: sent in about five seconds, no prompt seen; the idle subject 2 started a turn at once and quoted the line. It arrives as a user-turn text "Another Claude session sent a message", with the sender's name, and the program's own words that a peer cannot grant an escalation | the nudge's tool on one host, addressed by the name below; the session tools' `send_message` across hosts or when no name is found |

The box's showing hooks, as built on this record (plan Task 4): `docs/lanex/msg.md` "`lanex-msg hook <event>`: the hooks".

The waiter: `asyncRewake` (a second `Stop` hook; started at every `Stop`, also with `stop_hook_active` true; one a lane by its lock)

The nudge: the built-in `SendMessage` to the session's local name on the same host, else the session tools' `send_message`

Seen on the way:

- **`CLAUDE_CODE_SESSION_ID`** in a Bash call's environment equals the hooks' `session_id` (two sessions). It is
  not the id the session tools use (`session_...`); the two are side by side in the file below
- **`agent_id`** was absent in every event of a main session (some hundred calls, seven sessions) and present in
  a subagent's (`PostToolUse` of its Bash call and of its hand-back). The subagent's events carry the parent's
  `session_id`
- **The session's process** is the hook's grandparent: the hook's parent is `sh -c <the command>`, and that
  one's parent is the session's process (its PID is the name of the file below). The search of "The session's
  process" above reaches it
- **A file of the session program, not documented:** `~/.claude/sessions/<pid>.json`, one a live session, removed
  when it ends: `pid`, `sessionId` (the hooks' id), `bridgeSessionId` (the session tools' id), `name` (the local
  messaging's name) with `nameSource` (`derived`, later `auto`), `status` (`idle`, `busy`), `cwd`. It is where a
  nudge finds the local name of a session whose id the box knows. Not documented, so it may change: no hook
  depends on it, only the nudge, which falls back
- **A settings file written while sessions run reaches them:** the hooks of a `.claude/settings.local.json` made
  in the start folder fired in sessions that were already running there, some seconds after the file was
  written, and stopped when it was removed. So the adopting project's "one lane, then all" cannot be done by who
  is restarted: the fence is `msg.conf`'s `lanes=` line and nothing else
- **The hook's wall time,** as its own log shows it for a call it answers nothing to: 65 to 130 ms for a bash
  script that starts `jq` five times, on a host under load; a few calls up to 0.8 s

## Tried on 2026-12-16 (a question box's end)

Task 5 of the message box's flow (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`): the hook at a
question box's end (`lanex-msg hook PostToolUse-ask`, `docs/lanex/msg.md`), tried on live sessions of a host that
serves them by remote control, the owner answering the boxes in his apps (a phone's, and one with a skip control on the box). The session program's version:
**2.1.337**. How: the form of the trial above. A trial lane, three subject sessions started in the folder above it
and told to `cd` into its worktree; the template's two `AskUserQuestion` lines in a hand-made
`.claude/settings.local.json` of the start folder, their command a script outside every repo that passes the
input on to `lanex-msg hook PostToolUse-ask` only for the subjects' `session_id`s (the host's own settings
already held the box's other hooks, so `msg.conf`'s `lanes=` was no fence here). A driver session asked a
subject for a box by a message, sent the trial's message while the box stood, and read the row (`shown_by`,
`message_seen`) and the subject's transcript. The file, the script, the lane and the subjects are gone again.

| Trial | What was done | What was seen | What it decides |
|---|---|---|---|
| T1 an option picked | a message of kind `answer` (no owner's words) sent while the box stood; the owner picked an option 47 s later (once more, 22 s) | the subject quoted the message as a `PostToolUse:AskUserQuestion` hook's additional context, with the box's result and before its next step. The row: `shown`, `shown_by` `PostToolUse-ask`, both times. The transcript names one handler that answered, the second of the event's two (the matcher's line); the plain `PostToolUse` line left no trace at a box's end | the box's end shows a message, as built. The handler that shows it is the new one: without the two lines a host shows nothing there |
| T2 text typed into the box | the same, the owner typed words of his own instead of picking | the same: the hook's context came with the result, `shown_by` `PostToolUse-ask`. The result reads `The user answered: "<question>"="<his words>"` | stands; typed text is a `PostToolUse` like a pick |
| T3 the box dismissed | a third subject's box, the message sent while it stood; the owner pressed the box's skip control 66 s later, then typed a message | the box came back as an ordinary result, not an error: `The user did not answer the questions.` The hook's context came with it as a `PostToolUse:AskUserQuestion` hook's (`seen_by` `PostToolUse-ask`); the hook script's own log names the event `PostToolUse`. The typed message came after and brought nothing more. A first try, from the owner's phone, had no skip: he typed into the box, which was T2 again | **a skipped box fires `PostToolUse`, not `PostToolUseFailure`**: the message is shown at the skip, before the owner's next message. The line under `PostToolUseFailure` was not seen to fire in any trial; it stays, for a box that ends in an error |
| T4 two sessions of one lane | the second subject stood at a box, the first was idle; one message sent | the idle one woke within one second (the waiter) and was shown it, `shown_by` `UserPromptSubmit`. The second was shown it at its box's end, 66 s later, `seen_by` `PostToolUse-ask`, its header ending `first shown 17:59 UTC to another session` | a message shown to one session reaches the lane's other session at its box's end, marked |

Seen on the way:

- **A message sent after the box closed** (the owner picked within three seconds, the message came two seconds
  later) was shown at the session's next tool call by the plain `PostToolUse` line: nothing is lost by the race,
  it is only later. A session that has picked "As the coordinator relays" and runs `lanex msg read --answer` at
  once can so be told "no answer" and be shown the message with that very call's result
- **The second session was shown twelve messages at its box's end** (the third fourteen)**,** every message of the lane's last hour that
  the first session had been shown and not acknowledged, the driver's instructions to the first session among
  them, each marked `first shown ... to another session`. It is what the 24 hours say; the mark is all that
  tells a session an instruction was another's. It acted on none
- **The second session was shown nothing before its box:** not at its start (the folder above the lane) and not
  at the Bash call that changed into the lane's worktree; the box's end was the first showing
- **A lane opened minutes before is not known to the hooks:** `inbox/.lanes` is made once, and a hook never
  makes it. The first subject's first turn end started no waiter (the trial lane was not in the file), and a
  message sent to it idle waited 104 s, until the owner typed; `send` said `<lane> is not a lane here: the
  message waits`. The file was made again within the next two minutes, and from then every message woke the
  idle subject within two seconds
- **A woken session shows the box at once:** from the message's sending to the standing box 2 to 5 s (the wake,
  the `UserPromptSubmit` showing, the model's step)
- **A box's own text is the way to tell the owner what to do with it:** a line in the driver's session reached
  him after he had answered; two boxes were answered before their message was in

