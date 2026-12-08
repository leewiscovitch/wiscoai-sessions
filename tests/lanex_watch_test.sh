#!/usr/bin/env bash
# Tests bin/lanex-watch against a fake `lanex` on the PATH (no real board): LEFT (running to stopped, waiting
# straight to stopped, gone), WAITING with its note, DEADLINE, usage errors.
# Usage: tests/lanex_watch_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
watch="$PWD/bin/lanex-watch"
fail=0
miss() { echo "MISS: $*"; fail=1; }
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/bin" "$dir/lanes"
cat > "$dir/bin/lanex" <<'F'
#!/usr/bin/env bash
# fake: lanes are files $FAKE/lanes/<lane> holding "<state> <note>"
if [ "${1:-}" = show ]; then
  read -r s n < "$FAKE/lanes/$2" || exit 1
  echo "state=$s"; echo "note=$n"
else
  echo "LANE STATE"
  for f in "$FAKE"/lanes/*; do [ -e "$f" ] && echo "$(basename "$f") x"; done
  echo "free: a"
fi
F
chmod +x "$dir/bin/lanex"
export FAKE=$dir PATH="$dir/bin:$PATH"
set_lane() { echo "$2" > "$dir/lanes/$1"; }
# run <after-seconds> <lane> <new content or ->: changes the board a moment after the watch starts
run() {
  ( sleep 1; if [ "$3" = - ]; then rm -f "$dir/lanes/$2"; else set_lane "$2" "$3"; fi ) &
  out=$(timeout 30 "$watch" --interval 1 --deadline "$1")
  wait
}
rm -f "$dir"/lanes/*
set_lane a running; set_lane b waiting
run 10 a "stopped next task"
[ "$out" = "LEFT a: running -> stopped" ] || miss "running to stopped: '$out'"
set_lane a running
run 10 b "stopped x"
[ "$out" = "LEFT b: waiting -> stopped" ] || miss "waiting to stopped: '$out'"
set_lane b waiting
run 10 a -
[ "$out" = "LEFT a: running -> gone" ] || miss "gone: '$out'"
set_lane a running
run 10 a "waiting is it ok?"
[ "$out" = "WAITING a: is it ok?" ] || miss "newly waiting: '$out'"
set_lane a running
out=$(timeout 30 "$watch" --interval 1 --deadline 2)
[ "$out" = DEADLINE ] || miss "deadline: '$out' (b waiting at the start must not be reported)"
"$watch" --bogus 2> /dev/null; [ $? -eq 2 ] || miss "usage exit"
"$watch" --deadline x 2> /dev/null; [ $? -eq 2 ] || miss "bad number exit"
exit $fail
