## 2026-12-07: `lanex` as a tool: the design and the plan

From the owner's main host, model fable, lane `lanex-design` (the adopting lab's roadmap row for this tool),
started by the coordinator. Design and plan only: no code, `bin/lanex` unchanged.

- **The owner's decisions** (each asked as approve / edit / cancel): git is the store (a state repo; a claim is a
  pushed commit); Go, kept easy to leave ("don't make it so Go-centric that porting is hard": the contract is two
  documents and the behaviour tests stay shell tests); the dispatcher starts released work only (lanes are born
  held; listing first, starting later). Then the design as played back, and the written design, approved as is
- **The design:** `docs/superpowers/specs/2026-12-07-lanex-tool-design.md`. A reviewer read it as a builder;
  its three contradictions and eight questions were settled in it as the session's calls, shown to the owner
  with the document: writes go only to one primary remote, changed by the owner's one command (no claim given
  twice; an outage of the primary stops writes, not reads); no dispatcher leader (every host ticks for itself,
  `start`'s first commit keeps two hosts off one lane); a lane moves between hosts by its pushed branch; every
  caller trusted as today; a lane that needs the owner is always started by hand
- **The plan:** `docs/superpowers/plans/2026-12-07-lanex-tool.md`, nineteen tasks in three parts (to the switch,
  the queue, the dispatcher), each with `Model:`, `Lane:`, `After:` and `Needs:` lines, written in the form the
  tool will read (Task 16 queues this very plan as its check). The owner has not read the plan itself yet
- **For the adopting project:** Task 2 needs a Go toolchain on the host that develops; Task 7's first tag is a
  public release (the owner's yes); Task 9 (the switch) and Task 18 (`tick` on) carry blocks for its own lane
- `./test` passes

Next: Task 1 of the plan (the contract's three documents, the session program's hooks as read) in lane `lanex-design`, model fable.
