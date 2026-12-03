# `CLAUDE.md`'s moved text, read on demand

Moved out of `CLAUDE.md` by its second trim (177d2h2; W66 and W66b, 2026-12-02; management_104's ruling, rulings l.39402). Every block below is verbatim. Part 1 is closed detail and history, each block under the `CLAUDE.md` section it stood in, with the reason it moved above it: nothing in part 1 is a live rule.

## Part 1: closed detail and history

### From `CLAUDE.md`'s "Gotchas — one line each; the full text is in meta/BUILDING_AND_TESTING.md"

Closed, a fixed fault: DEF-212 is FIXED (landing 151; `meta/roadmap/OPEN_DECISIONS.md` line 7505): a value an earlier unguarded arm already matches is `NITPICK-PICK-004` now, so the shape this line warned against no longer reaches `llc`.

- Never repeat a value arm in a test of something else (DEF-212, OPEN) — see "Two value arms with one value reach `llc`"

### From `CLAUDE.md`'s "Reserved words that read like ordinary names"

History: a directory removed before cycle 1.4; the tree block in `CLAUDE.md` keeps the pointer to `meta/LAYOUT.md`.

**`src/inc/` is gone.** It was listed as "shared headers / includes"; Nitpick has
modules, not headers. See `meta/LAYOUT.md` for that and the four other departures
from the `npkc-native` decomposition, each with the decision that forced it.

### From `CLAUDE.md`'s "Memory model"

History: how the table read before cycle 0.5.3; the table and D-003's paragraph above it stay in `CLAUDE.md`.

This table listed `gc` as a fifth regime until cycle 0.5.3, and the default row
read "implicit GC / RAII" — both carried over from the prototype, both
contradicting a decision settled long before.

### From `CLAUDE.md`'s "Reserved words that read like ordinary names"

*2026-12-02 (management_104, rulings l.39402 item 4).* Superseded: the set is complete (`CLAUDE.md`'s status) and D-003 settled the memory model.

`meta/specs/` holds ten `.md` reference documents carried over from
`../ARCHIVE/nitpick-next/meta/specs/` (the Gemini experiment), plus two written here:

- `PROTOTYPE_DELTA.md` — what changed between the prototype's specs and these,
  and which questions the carried-over set leaves open.
- `PRE_PLANNING_REVIEW.md` — safety concerns, cross-document contradictions,
  missing specs, and a suggested decision order. **Read this before planning
  implementation work.**

⚠️ **The carried-over specs contradict each other in several places** and have
not yet been reconciled — they were written for a separate experiment and some
content came from a verbal retelling of prototype-vs-new differences. Do not
treat any single one as authoritative without checking `PRE_PLANNING_REVIEW.md`
Part 3 first. Notably, the memory model (GC vs RAII) is **an open decision**, not
settled fact, despite `SPEC_GAPS_AND_AMBIGUITIES.md` reading as resolved.
