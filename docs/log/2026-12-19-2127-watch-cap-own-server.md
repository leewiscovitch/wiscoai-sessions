# watch-cap: lanex-watch counts this host's own server

Done: `full()` in `bin/lanex-watch` read the first `--capacity` in `/proc` glob order and counted every session
process on the host. On a host with two session servers (each under a tmux and a `bash -c` wrapper with the same
words) it printed the wrong server's capacity. Now it reads only real server processes (argv[0] is `claude`, the
args hold `remote-control`), picks the one whose `--name` is `--server <name>` (default `hostname -s`; one server
alone is taken whatever its name; several and none named so: nothing), and counts only the session processes whose
PPid (`/proc/<pid>/status`) is that server. The line's text is unchanged. Tests: a fake `/proc` with two servers,
wrappers and sessions under each; the right numbers; one server unchanged. shellcheck clean.

Next: nothing planned. Docs in the head of `bin/lanex-watch` describe `--server`.
