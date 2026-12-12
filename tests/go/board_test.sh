#!/usr/bin/env bash
# Tests the Go lanex's board: the spec's six example lanes printed exactly, the order, the cut at 80 and 40
# columns, no terminal, --wide, --json, an owner's claim with no lane record.
# Usage: tests/go/board_test.sh (or ./test; LANEX_BIN picks the binary). Exit codes: 0 all hold, 1 a miss.
# Why: the board is where the owner reads every lane at a glance, at any width (the plan's Review Focus 2 and 4).
# The lanes are written as records (queue, hold and reserve come with later tasks); the clock is fixed.
# shellcheck source=tests/go/lib.sh
. "$(dirname "$0")/lib.sh"
export LANEX_NOW=2026-12-08T15:00:00Z TZ=UTC LANEX_DISPLAY_TZ=UTC
new_board
board_put things $'host-a pool1\nhost-b pool1\nhost-d\nhost-e pool1\ncamera'
board_put lanes/pxe $'repo=proj\ntask=Task 4\nmodel=opus\nstate=running\nnote=Task 4: installs end to end\nsince=2026-12-08T13:00:00Z'
board_put lanes/layout $'repo=proj\ntask=layout work\nmodel=sonnet\nstate=waiting\nsince=2026-12-08T14:48:00Z\nquestion=wipe host-c?\nasked=2026-12-08T14:48:00Z'
board_put lanes/old $'repo=proj\ntask=old work\nmodel=opus\nstate=lost\nnote=host-a silent since 14:02\nsince=2026-12-08T12:00:00Z'
board_put lanes/console $'repo=proj\ntask=serial over the wire\nmodel=fable\nneeds=host-d\nstate=queued\nsince=2026-12-08T14:00:00Z'
board_put lanes/docs $'repo=proj\ntask=plan docs, Task 2\nmodel=sonnet\nstate=queued\nsince=2026-12-08T14:55:00Z\nhold=1'
board_put claims/host-b $'lane=pxe\nsince=2026-12-08T13:00:00Z'
board_put claims/host-a $'lane=old\nsince=2026-12-08T12:00:00Z'
board_put claims/host-d $'lane=owner\nfor=trying the panel keys\nsince=2026-12-07T15:00:00Z'
board_put reservations/r1 $'thing=host-d\nfor=console\nfrom=2026-12-08T18:00:00Z'

spec='LANE     STATE    AGE  MODEL   HOLDS   WHAT
pxe      running  2h   opus    host-b  Task 4: installs end to end
layout   waiting  12m  sonnet  -       ? wipe host-c?
old      lost     3h   opus    host-a  host-a silent since 14:02
console  queued   1h   fable   -       (needs host-d: held by owner) serial over the wire
docs     queued   5m   sonnet  -       (held) plan docs, Task 2
owner    held     1d   -       host-d  trying the panel keys

questions: layout (12m): wipe host-c?
free: host-e, camera     reserved: host-d for console from 18:00'

# spec_board: wide enough, the spec's board exactly
got=$(COLUMNS=100 "$lanex")
[ "$got" = "$spec" ] || miss "spec_board: got:
$got"

# cut_80: the one line wider than 80 is cut with …; the rest as the spec
got=$(COLUMNS=80 "$lanex")
want=${spec/serial over the wire/serial ove…}
[ "$got" = "$want" ] || miss "cut_80: got:
$got"

# no_tty: piped, COLUMNS unset: 80
got=$(env -u COLUMNS "$lanex" | cat)
[ "$got" = "$want" ] || miss "no_tty: not fitted to 80: $got"

# narrow_40: every line at most 40 cells, one line per lane
got=$(COLUMNS=40 "$lanex")
[ "$(printf '%s\n' "$got" | wc -l)" -eq "$(printf '%s\n' "$spec" | wc -l)" ] || miss "narrow_40: not one line per lane:
$got"
while IFS= read -r l; do
  n=$(printf '%s' "$l" | wc -m)
  [ "$n" -le 40 ] || miss "narrow_40: a line of $n cells: $l"
done <<< "$got"
printf '%s\n' "$got" | grep -q '^console ' || miss "narrow_40: the console line lost its name"

# wide: a 200-character task whole
long=$(printf 'x%.0s' $(seq 200))
board_put lanes/docs "$(printf 'repo=proj\ntask=%s\nmodel=sonnet\nstate=queued\nsince=2026-12-08T14:55:00Z\nhold=1' "$long")"
COLUMNS=80 "$lanex" --wide | grep -q "(held) $long$" || miss "wide: the long task not whole"
COLUMNS=80 "$lanex" | grep -q "$long" && miss "wide: the plain board did not cut the long task"

# multibyte: a note of two-cell characters cut whole, the line never wider than asked
board_put lanes/pxe $'repo=proj\nmodel=opus\nstate=running\nnote=日本語のテキストがとても長い説明文になっています日本語のテキストがとても長い\nsince=2026-12-08T13:00:00Z'
line=$(COLUMNS=60 "$lanex" | grep '^pxe ')
[ "${line: -1}" = "…" ] || miss "multibyte: not cut: $line"
cells=$(python3 -c 'import sys,unicodedata; s=sys.argv[1]; print(sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s))' "$line")
[ "$cells" -le 60 ] || miss "multibyte: $cells cells: $line"

# json: parses, has the contract's keys, the lanes in the board's order
out=$("$lanex" --json)
printf '%s' "$out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
top = ["format", "as_of", "stale", "primary", "host", "lanes", "things", "reservations", "questions", "beats", "limits"]
lane = ["lane", "state", "reason", "since", "age_s", "repo", "task", "model", "needs", "note", "holds", "host",
        "session", "alive", "question", "asked", "plan", "task_id", "after", "hold", "priority", "budget", "spent",
        "where", "array", "pushed"]
thing = ["thing", "pools", "lane", "for", "since", "host", "lender", "until"]
res = ["id", "thing", "for", "from", "until", "why"]
assert list(d) == top, list(d)
for l in d["lanes"]:
    assert list(l) == lane, list(l)
for t in d["things"]:
    assert list(t) == thing, list(t)
for r in d["reservations"]:
    assert list(r) == res, list(r)
assert [l["lane"] for l in d["lanes"]] == ["pxe", "layout", "old", "console", "docs", "owner"], [l["lane"] for l in d["lanes"]]
c = [l for l in d["lanes"] if l["lane"] == "console"][0]
assert c["reason"] == "needs host-d: held by owner" and c["age_s"] == 3600 and c["hold"] is False, c
assert [l for l in d["lanes"] if l["lane"] == "docs"][0]["hold"] is True
assert d["questions"] == [{"lane": "layout", "question": "wipe host-c?", "asked": "2026-12-08T14:48:00Z"}], d["questions"]
assert d["format"] == 1 and d["stale"] is False and d["primary"] == "origin" and d["host"] == "host-test"
' || miss "json: $out"

# odd_values in json: a task with = quotes $( ) whole
# shellcheck disable=SC2016  # the $(d) is the text itself, in both lines
board_put lanes/docs $'repo=proj\ntask=a=b "c" $(d)\nstate=queued\nsince=2026-12-08T14:55:00Z'
# shellcheck disable=SC2016
"$lanex" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); assert [l for l in d["lanes"] if l["lane"]=="docs"][0]["task"] == "a=b \"c\" $(d)"' \
  || miss "odd_values json: the task not whole"

# ages: a since ahead of the clock is 0s, never negative
board_put lanes/docs $'repo=proj\ntask=later\nstate=queued\nsince=2026-12-08T15:03:00Z'
COLUMNS=100 "$lanex" | grep -Eq '^docs +queued +0s ' || miss "age ahead: $(COLUMNS=100 "$lanex" | grep '^docs')"
is 2 "$lanex" --tall

finish
