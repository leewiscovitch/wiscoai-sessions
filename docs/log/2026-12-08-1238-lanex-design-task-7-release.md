## 2026-12-08: `lanex` as a tool, Task 7: the release and the launcher

Lane `lanex-design`, model sonnet, unattended; the owner approved the tag in this session.

- **Built:** `bin/lanex-launch` (fetch, sha256 check against `checksums`, install under `$LANEX_HOME/bin/lanex-<version>`,
  run; exit 3 on a wrong or unlisted sum, nothing installed; the old binary runs with `not fetched` on stderr when
  the fetch fails); `version` 0.1.0; `.github/workflows/test.yml` and `release.yml`; `docs/lanex/commands.md` "A
  release". `tests/launch_test.sh` written first. The live `bin/lanex` is untouched.
- **Published:** tag `v0.1.0` pushed over git (`gh` is not logged in on `admin`, and was not needed: the workflow
  built and published the release; the public API read its state). Assets `lanex-linux-amd64` and
  `lanex-linux-arm64`; downloaded and the sums equal the release notes; `checksums` committed with them. The
  launcher was run against the real release (installed `lanex-0.1.0`, ran it).
- **Found:** `git tag` here needs `-a -m` (no editor); the release is a public repo's, so no token is needed to read it.
- `./test` passes.

Next block: Task 8 of the plan (moving over, in code) in lane `lanex-design`, model opus.
