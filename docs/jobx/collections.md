# The collections' local copy (`collections_store`)

A job runs in its lane's worktree. Ansible collections are not in git, so `jobx run` puts them there before the work:
those `ansible/requirements.yml` names. With the setting `collections_store` it takes them from a folder on the
machine and asks the network for nothing: the folder is then the only source, and a job whose list it does not hold
exactly is refused. Without the setting it runs `ansible-galaxy collection install`.

Why: a job runner whose every job needs a public index is down when the index is. On 2026-12-26 Ansible Galaxy went
offline after a security incident, and from then on every job in a fresh worktree failed within seconds. And a
version number does not say what an index hands out for it: a git commit does, so a list whose every line is
`type: git` with a whole commit is the one to prefer.

## The layout

```
<store>/<namespace>.<name>/<version>/       a line with a name and a version
<store>/<namespace>.<name>/<commit>/        a line of `type: git`: the whole 40-character commit
```

Each of these holds a built collection: `MANIFEST.json`, `FILES.json` and the files, as `ansible-galaxy collection
build` packs them. Several versions may stand side by side, so lanes with different lists all find theirs. Keep the
store root's, so that a job (the clone's user) cannot change it.

## What an exact match is

- every line's version (or commit) is there; a line with no version, a range, a branch or a key other than `name`,
  `version`, `type` is no match
- the folder's `MANIFEST.json` says that name and version, and every file is what its `FILES.json` says: one changed,
  missing or extra is no match
- every dependency is there, in its range. One that `requirements.yml` does not name is the newest stored one in the
  range, and the job's output names it: write it into `requirements.yml` to pin it

A built collection does not say which commit it came from: for a git line the folder's name is the only record, and
whoever fills the store vouches for it.

Then the worktree's `ansible_collections` is replaced whole. No match: the job is refused, the line says what is
missing, and nothing begins; `ansible-galaxy` is not asked, and another version is never taken instead. So a new line
needs its folder in the store first.

`ansible-galaxy` run in that worktree by a script that installs for itself: with every line `type: git`, every
dependency's too, it asks the index for nothing (seen with a stand-in index that logs each request) and builds each
again from its repository. A dependency no line names is asked of the index.

## Filling it by hand

From the maker's git repository, at the commit that was read, never by a tag alone (a tag can be moved):

```sh
umask 022
work=$(mktemp -d)
git clone -q https://example.org/community.example "$work/src"
git -C "$work/src" checkout -q <commit>
git -C "$work/src" status --porcelain                # nothing: else it is not that commit
ansible-galaxy collection build "$work/src" --output-path "$work/out"     # asks the network nothing
sudo mkdir -p <store>/community.example/<version or commit>
sudo tar -xzf "$work"/out/*.tar.gz -C <store>/community.example/<version or commit> --no-same-owner   # keeps the modes: a role may copy them
```

Then its dependencies the same way (`dependencies:` in its `galaxy.yml`). A folder no `requirements.yml` in use names
may be removed.
