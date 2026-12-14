# `lanex msg`: the message box between sessions

The contract of `bin/lanex-msg` (reached as `lanex msg`; the hooks call `lanex-msg hook <event>`): its settings,
each command, the exit codes, the table. Design `docs/superpowers/specs/2026-12-14-msgbus-design.md`, plan
`docs/superpowers/plans/2026-12-14-msgbus.md`. An implementation behaves exactly so; `tests/lanex_msg_test.py`
checks it. A change to a command changes this document in the same commit. Names are neutral (`lane-a`,
`host-a`, the service `box`).

Built so far: `init` and `status` (the plan's Task 1). `send`, `read`, `ack`, `list`, `coordinator`, `watch`,
`hook` and `wait` come in its Tasks 2 to 5, and this document with them.

## For every command

- **Exit codes** (as `lanex`): 0 done; 1 refused; 2 usage (an unknown command, a wrong argument); 3 its own state
  (no box here, `msg.conf` without `service=`, the database cannot be reached or refused a statement); 4 not shown
  in time (`send --wait`, Task 5)
- **An error is one line** on stderr, `lanex msg: <what>`, never a traceback. One that is about the database names
  the service: `lanex msg: the database cannot be reached (service box): <psql's last line>`
- **No box here.** With no `$LANEX_HOME/msg.conf` every command prints `lanex msg: no box here` and exits 3 (every
  hook will be silent): a project that does not adopt the box changes nothing
- **The database** is reached only through the `psql` client, run as `psql -X -q -At -v ON_ERROR_STOP=1` with
  `PGSERVICE` from the settings and `PGCONNECT_TIMEOUT=3` (a box that is down is said within about three seconds;
  the sender then uses the session tools' message). Every value reaches SQL as a `psql` variable (`-v
  name=value`, `:'name'` in the script on stdin), never by string formatting. Each query prints its rows as one
  JSON object a line. At its deadline the `psql` it started is killed by its PID
- **Python 3.11 or newer**, standard library only

## The settings: `msg.conf`

`$LANEX_HOME/msg.conf` (`LANEX_HOME` defaults to `~/.local/state/lanex`), `key=value` lines, `#` starts a comment:

| Key | What |
|---|---|
| `service` | needed: a PostgreSQL service name (`pg_service.conf`). The client's own files hold the host, the database, the user, the certificate check and the password (`.pgpass`); nothing of them is in `msg.conf` |
| `lanes` | optional, `lanes=lane-a,lane-b`: the hooks act for these lanes only (a trial on one lane); the commands act for all |

A `msg.conf` without `service=`: `lanex msg: <path> has no service= line`, exit 3.

## `lanex msg init`

Makes the box in the database the service names: the table `messages`, its two indexes, the trigger that sends
`NOTIFY lanex_msg` with the lane's name after each insert, and `msg_schema` holding the schema's version. In one
transaction; run again, it changes nothing. Prints the version:

```
$ lanex msg init
schema 1
```

The database and its role are the adopting project's to make; `init` needs a role that may create tables there.

## `lanex msg status`

Can the database be reached, and what is in it:

```
$ lanex msg status
service: box
database: reachable
schema: 1
watcher: none
unread: 0
```

- `schema: none (lanex msg init)` when the box has not been made yet (still exit 0)
- `watcher:` the age of the host's watcher's last round (`inbox/.watch`); `none` until the watcher is built (Task 3)
- `unread:` the unread messages per lane; `0` until `send` is built (Task 2)
- The database down: one line naming the service, exit 3

## The table

```sql
create table if not exists messages (
  id           bigint generated always as identity primary key,
  sent         timestamptz not null default now(),
  from_lane    text not null,
  from_session text not null default '',
  from_host    text not null,
  to_lane      text not null,
  kind         text not null default 'note' check (kind in ('note','question','answer','task','nudge')),
  urgency      text not null default 'next' check (urgency in ('next','later','stop')),
  body         text not null check (char_length(body) between 1 and 4000),
  reply_to     bigint references messages (id),
  owner_words  text not null default '' check (char_length(owner_words) <= 1000),
  shown        timestamptz, shown_by text, shown_to text,
  reshown      timestamptz,
  acked        timestamptz, ack_note text,
  expires      timestamptz
);
create index if not exists messages_unshown on messages (to_lane) where shown is null;
create index if not exists messages_unacked on messages (to_lane) where shown is not null and acked is null;
-- trigger messages_notify, after insert, for each row: perform pg_notify('lanex_msg', new.to_lane)
create table if not exists msg_schema (version int not null);   -- one row: 1
```

- `from_lane`, `to_lane`: a lane's name, or `coordinator`; `owner` only on rows the owner's own way writes (never
  `lanex msg send`, step 6)
- `shown`, `shown_by`, `shown_to`: when a hook or `read` first gave the message to a session, which event, which
  session; `reshown` the second showing of a message still waiting for its acknowledgement; `acked`, `ack_note`
  the session's acknowledgement
- Rows are kept for good: the box is also the record

## By hand

What `init` does, for a person at a shell (the service file and `.pgpass` in place):

```sh
psql "service=box" -c 'select 1'            # the database answers
lanex msg init                              # the box; prints schema 1
psql "service=box" -c '\d messages'         # the table as above
psql "service=box" -c 'listen lanex_msg'    # a notification arrives at this session's next statement
```

What goes wrong: `lanex msg: no box here` (no `msg.conf` in `$LANEX_HOME`); `... cannot be reached (service box):
...` (the service's host, the network, `pg_hba.conf` or the password: `psql "service=box"` by hand shows the
same line); `... refused ...: permission denied for schema public` (the role may not create tables there).
