# Docs

How a session reads and writes a repo's docs (the tool is `docsx`; a repo that adopts it says so).

- **A doc that describes what runs carries the header**, YAML frontmatter, one line a field:
  - `summary`: one line, what a session would look for
  - `status`: `current` (what runs now), `record` (as it was, never brought up to date) or `stale` (known behind)
  - `checked`: the date the page was last held against its systems; `covers`: the paths it describes (`[]` on
    purpose)
  - `hosts`: optional; `since` on a record; `why` on a stale page
- **Read a big page by its parts:** `docsx map`, then `docsx section`; never whole.
- **A page seen true** against its systems gets today's `checked`; **one seen wrong** gets `status: stale` and a
  `why` at once, not a silent rewrite.
- **Quote a section** as `` `path.md` "Heading" ``: `docsx check` follows it.
- **The owner's decision is written where it is made**, as `(<owner>, <date>[, <how>]: "<the words>")`: quoted,
  never retold.
- **A block a person runs names its place** in its fence: ```` ```sh host=<place> ````.
