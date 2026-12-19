#!/usr/bin/env bash
# Tests hooks/msg-pre, the launcher of the tool-call hook (plan 2026-12-19-msgbus-stop-yes.md T3), and the
# template's PreToolUse line around it: a copy of the launcher in a temporary tree with a stand-in bin/lanex-msg
# beside it that records its call, a temporary LANEX_HOME. No database, no Python.
# Why: the line runs before every tool call of every session on a host that follows main; it must start nothing
# when nothing is held, and exit 0 whatever the launcher or the tool does (exit 2 would refuse the call).
# Usage: tests/msg_pre_test.sh. Prints nothing on success; the first failure prints FAIL and exits 1.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT

fail() { echo "FAIL $case: $*"; exit 1; }

# The template's line, read from the template itself
line=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hooks"]["PreToolUse"][0]["hooks"][0]["command"])' \
  "$here/template/msg-hooks-settings.json" 2>/dev/null) || line=""
input='{"session_id":"sess-1","cwd":"/w","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"date"}}'

# A tree: <root>/<case>/clone/hooks/msg-pre (the real one), clone/bin/lanex-msg (a stand-in), home/inbox
setup() {
  w=$root/$case
  mkdir -p "$w/clone/hooks" "$w/clone/bin" "$w/home/inbox" "$w/path"
  cp "$here/hooks/msg-pre" "$w/clone/hooks/msg-pre"
  cat > "$w/clone/bin/lanex-msg" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >> "$MARK"
cat >> "$MARK"
echo
EOF
  chmod +x "$w/clone/bin/lanex-msg"
  ln -s "$w/clone/hooks/msg-pre" "$w/path/msg-pre"
  export LANEX_HOME=$w/home MARK=$w/mark
}

run() { # the launcher with the input on stdin; sets rc and out
  out=$(printf '%s' "$input" | "$w/path/msg-pre" 2>"$w/err")
  rc=$?
}

case=nothing-held; setup
run
[ "$rc" = 0 ] || fail "exit $rc"
[ ! -e "$MARK" ] || fail "the tool was started: $(cat "$MARK")"
[ -z "$out" ] || fail "output: $out"
: > "$w/home/inbox/.fuse.sess-1"; : > "$w/home/inbox/lane-a"; : > "$w/home/inbox/.watch"
run
[ ! -e "$MARK" ] || fail "started for a fuse count, a flag or .watch"

case=a-stop; setup
: > "$w/home/inbox/.stop.lane-a"
run
[ "$rc" = 0 ] || fail "exit $rc"
[ "$(head -n 1 "$MARK")" = "hook PreToolUse" ] || fail "called as: $(head -n 1 "$MARK")"
[ "$(sed -n 2p "$MARK")" = "$input" ] || fail "its input: $(sed -n 2p "$MARK")"
[ "$(grep -c '^hook PreToolUse$' "$MARK")" = 1 ] || fail "called more than once"

case=an-approval; setup
: > "$w/home/inbox/.approved.lane-a"
run
[ "$(head -n 1 "$MARK")" = "hook PreToolUse" ] || fail "not called"

case=the-answer-passes; setup
: > "$w/home/inbox/.stop.lane-a"
printf '#!/usr/bin/env bash\ncat > /dev/null\necho "{\\"x\\": 1}"\n' > "$w/clone/bin/lanex-msg"
run
[ "$out" = '{"x": 1}' ] || fail "the tool's answer is not passed on: $out"

case=tool-exits-2; setup
: > "$w/home/inbox/.stop.lane-a"
printf '#!/usr/bin/env bash\ncat > /dev/null\necho broken >&2\nexit 2\n' > "$w/clone/bin/lanex-msg"
run
[ "$rc" = 0 ] || fail "exit $rc"
[ ! -s "$w/err" ] || fail "stderr: $(cat "$w/err")"

case=no-tool; setup
: > "$w/home/inbox/.stop.lane-a"
rm "$w/clone/bin/lanex-msg"
run
[ "$rc" = 0 ] || fail "exit $rc"

case=default-home; setup
unset LANEX_HOME
mkdir -p "$w/h/.local/state/lanex/inbox"
: > "$w/h/.local/state/lanex/inbox/.stop.lane-a"
out=$(printf '%s' "$input" | HOME=$w/h "$w/path/msg-pre" 2>/dev/null); rc=$?
[ "$rc" = 0 ] && [ -e "$MARK" ] || fail "the default home is not looked at (exit $rc)"

# The template's line, through sh -c as the session program runs a hook's command
case=template-line; setup
[ -n "$line" ] || fail "no PreToolUse line in the template"
printf '%s\n' '#!/usr/bin/env bash' 'echo "unclosed' > "$w/path/msg-pre.broken"
chmod +x "$w/path/msg-pre.broken"
rm "$w/path/msg-pre"; ln -s "$w/path/msg-pre.broken" "$w/path/msg-pre"
printf '%s' "$input" | PATH="$w/path:$PATH" sh -c "$line" > /dev/null 2>&1
rc=$?
[ "$rc" = 0 ] || fail "a broken launcher: exit $rc"
printf '%s' "$input" | PATH="/nowhere:/usr/bin:/bin" sh -c "$line" > /dev/null 2>&1
rc=$?
[ "$rc" = 0 ] || fail "no launcher on the PATH: exit $rc"

case=template-line-off; setup
printf '#!/usr/bin/env bash\ntouch "%s"\n' "$w/launched" > "$w/path/msg-pre.mark"
chmod +x "$w/path/msg-pre.mark"
rm "$w/path/msg-pre"; ln -s "$w/path/msg-pre.mark" "$w/path/msg-pre"
: > "$w/home/pre.off"
printf '%s' "$input" | PATH="$w/path:$PATH" sh -c "$line" > /dev/null 2>&1
rc=$?
[ "$rc" = 0 ] || fail "exit $rc"
[ ! -e "$w/launched" ] || fail "the launcher ran with pre.off"
rm "$w/home/pre.off"
printf '%s' "$input" | PATH="$w/path:$PATH" sh -c "$line" > /dev/null 2>&1
[ -e "$w/launched" ] || fail "the launcher did not run without pre.off"
exit 0
