# Analysis rejection

Whole programs that **load, resolve and type-check** and are refused by a **static
analysis**. Driven by `tools/check.npk`, which is the real frontend.

## Why this is its own suite

Four rejection suites, four stages, and collapsing any two would make "correctly
refused" mean less — a file that stopped earlier would satisfy a test written about
a later stage.

| Suite | Refused by | Gets that far? |
|---|---|---|
| `tests/modules/rejection/` | the **loader** | no |
| `tests/types/rejection/` | the **type checker** | loads and resolves |
| `tests/analysis/rejection/` | a **static analysis** — this suite | and type-checks |
| `tests/rejection/` | the **backend**, at a rung it cannot lower (D-085) | and passes every analysis |

The split is load-bearing here rather than tidy: **the analyses run only over a
program the type checker accepted**, so a case written for `NITPICK-BORROW-001`
that failed to type would never reach the rule it was written for. That is not
hypothetical — 0.5.3 had to move four cases into `types/rejection/places.npk` for
exactly that reason, because a `NITPICK-TYPE-024` in the same file stopped the
program before the move rules ran.

The counterweight is `tests/accept/`, which is **one** suite for all four stages.
Silence has no stage.

## What every code is tested by

| Code | Rule | Case |
|---|---|---|
| `BORROW-001` | D-004 rule 2 — a borrow may not travel up | `borrows.npk`, five forms |
| `BORROW-002` | D-004 rule 3 — nor be stored in something longer-lived: a field, a local aggregate, or (DEF-42, 1.5.5 step 0) a local holder declared outside the block that declares the borrowed local, directly, through a copy of a holder, through a literal or through a call's result, or (DEF-252, 1.6.1e landing 116) by a CALLEE whose store matrix stores its argument into the holder's pointee -- a local or a by-value parameter holder, the latter bound by the body's block -- and a destination reached through a pointer (`@(<-p)`; `@lp.f`, `@((<-lp)[i])` since DEF-272, landing 138, which also reads a callee's store through an explicit `<-` -- `(<-a)[0i64] = …` -- as the store it is) | `borrows.npk`; `view_reseat_call.npk` (sixteen sites, seven controls); `view_through_deref.npk` (eleven sites, four controls) |
| `BORROW-013` | D-286 (1.5.5 step 1) — an access conflicts with a live claim: a read or a write-capable access under `$$m`, a write-capable access under `$$i`, a claim on storage a held `@` reaches, a write through a shared claim's holder, a call's arguments among themselves, a `defer` body against its block's claims; a STATIC overlap (a computed one is the `BorrowOverlap` guard's, 1.5.5 step 2) | `aliasing.npk` |
| `REACH-002` | D-286 (1.5.5 step 2) — a guard site arms `BorrowOverlap`, which `failsafe` must name | `reach_alias.npk` |
| `REACH-002` | D-306 (1.5.8 step 1) — a float's `=>!` cast to an integer arms `CastRange`, which `failsafe` must name | `reach_cast_range.npk` |
| `BORROW-014` | D-286 (1.5.5 step 1) — a claim where the analysis cannot follow it: a literal, a `pass` value, a nested expression, a non-local assignment target, an argument of a pointer-carrying call (rule A), a copy of a holder | `aliasing.npk` |
| `BORROW-015` | D-325 (1.6.1 step 0) — a write-capable access of storage a live VIEW names: the root reassigned, `@d` handed to a callee that writes through it, `$$m d`, a `List` pushed while a range view of it lives, a view through a call that views its pointee, a view moved through a call, a view assigned into an outer local inside a loop, a field written while another field views it, a view pushed into a `List` | `view_freeze.npk`, with `BORROW-002` (a view of the storage a store overwrites), `BORROW-001` (a by-value parameter's address returned, DEF-109) and `BORROW-012` (a temporary handed to a callee that views it); `view_through_deref.npk` (a write through an explicit `<-` under a live view, in a callee and in one function; DEF-272); `view_through_pointer_value.npk` (a pointer LOCAL's value handed to a writer under a view through it -- the whole pointee, an element, a move out, a function value; and the kept limit, a view of a List element's body across a push; DEF-275) |
| `BORROW-016` | DEF-148 (1.6.1e step 1; D-180, D-207) — a write-capable access of a binding a SPAWN lent until its block's join: `destroy()`, an assignment over the root, a `move` out, `$$m`, `@s` to a callee that stores over the pointee, a lock moved, and the spawned task's own body storing over what it was lent (refused at the spawn); the kind's concurrent operations, `$$i`, a second spawn, a helper that only allocates and `destroy` after the block are the controls | `spawn_lent.npk` |
| `BORROW-003` | D-004 rule 4 — nor cross an `extern` call | `borrows.npk`, `path_shapes.npk` |
| `BORROW-007` | a walk ran out of fuel: `target_handed`'s holder chain, eight holders or a cycle (1.6.1e landing 177a, DEF-415, N); the derivation walk's own is an internal belt behind the tree bound (`AST_DEPTH_MAX`) | `assign_target_handed.npk` (`dt_chain10`), `borrow_pair_plain.npk` (a holder cycle); `too_deep.npk` retired at 1.6.1e step 2: its shape is a PARSER refusal now (PARSE-012), tested in `tests/frontend/parse_decls.npk`, because a file the parser refuses cannot sit in the tree (D-085) |
| `BORROW-009` | a borrow reaches a binding the analysis cannot follow — a `for` binding, when the iterated element type can carry a pointer (a range's integers or a `uint8[]`'s bytes cannot, whatever the bound's operands hold; 1.5.1b step 2) | `borrows.npk` |
| `BORROW-010` | the marking fixpoint did not settle | `unsettled.npk` |
| `BORROW-011` | D-223 — a borrow entering a `wild` slot | `wild_store.npk` |
| `BORROW-012` | D-249 — a view of a temporary (1.5.1b step 2) | `view_escape.npk` |
| `BORROW-001`, `BORROW-002` | D-249 — a view (`string_bytes`, `string_from_bytes`, `arr[lo...hi]`) returned, held in a literal, or stored through a pointer parameter, as `@` of its operand (1.5.1b step 2; the workbench's DEF-3 contrast set) | `view_escape.npk` |
| `BORROW-001`, `BORROW-002` | D-223 read in the closed direction for a `dyn` holder and a type parameter (DEF-113), a by-value parameter that holds (DEF-114), a lent `dyn`'s cell (DEF-115), and a trait's method as the union of its impls (1.6.1 step 0): a `dyn` local written by its impl and returned, a bound call in a generic body, a trait method with a default body, a lent `dyn` written with a local's address, a `move dyn` and a `move` struct written through a method and returned | `dyn_dest.npk` |
| `BORROW-001` | D-223's counterweight, read both ways since D-325: an UNKNOWN callee (a function value) by the shape rule, where the plain slot decides; a KNOWN callee by its body, which launders a borrow of one parameter's pointee into the other's through a returned pointer | `borrow_pair_plain.npk` |
| `ASSIGN-001` | D-010 — read before written | `definite_assignment.npk`, ten forms |
| `ASSIGN-002` | `fixed` / `const` assigned twice | `definite_assignment.npk`; `spliced_fixed_field.npk` (a `fixed` field a macro spliced is `fixed`: the qualifier travels, 1.6.1e step 3) |
| `ASSIGN-003` | the walk ran out of depth | `jump_road_past_the_depth_bound.npk`: a jump and the `defer` bodies it runs, each under the parser's bound and together past the walk's (landing 177d2b2); a single path stays an internal belt behind the tree bound (`AST_DEPTH_MAX`): `too_deep.npk` retired, its shape a PARSER refusal since 1.6.1e step 2 (PARSE-012), tested in `tests/frontend/parse_decls.npk`, because a file the parser refuses cannot sit in the tree (D-085) |
| `ASSIGN-005` | an assignment's value assigns or `$$m`-claims a name its target read, unless an inline array or struct that can't drop (DEF-571, landing 177d2b2) | `assignment_target_runs_before_its_value.npk`, `compound_assignment_reads_its_name.npk`, `target_generic_may_drop.npk`, `assign_target_window.npk` |
| `MOVE-001` | D-065 — use after move | `moves.npk`, `path_shapes.npk` |
| `MOVE-002` | use after free, and double free | `moves.npk`, `path_shapes.npk` |
| `MOVE-003` | `nodrop` with no drop to suppress | `moves.npk` |
| `PICK-001` | D-008 — a case left uncovered | `exhaustiveness.npk` |
| `PICK-002` | D-008 §5.1 — a `tbb` with no `ERR:` arm | `exhaustiveness.npk` |
| `PICK-003` | a selector that cannot be covered by listing, and a struct `pick` whose every arm has a guard (DEF-545 with DEF-472, landing 177d2b) | `exhaustiveness.npk`, `struct_pick_guarded_not_exhaustive.npk` |
| `PICK-004` | an arm, or one value of an arm's list, nothing can reach (D-363, landing 151: the paths and bare names here; the checker's half, the folded constants, in `tests/types/rejection/pick_values_rules.npk`) | `exhaustiveness.npk`, `pick_values_dead.npk` |
| `PICK-005` | the walk ran out of depth | none since 1.6.1e step 2: an internal belt behind the tree bound (`AST_DEPTH_MAX`); `too_deep.npk` retired: its shape is a PARSER refusal now (PARSE-012), tested in `tests/frontend/parse_decls.npk`, because a file the parser refuses cannot sit in the tree (D-085) |
| `TAINT-001` | D-007 — `.value` of an unchecked `Result` | `taint.npk`, `path_shapes.npk` |
| `LOCK-001` | D-056 — acquiring downward | `lock_levels.npk`, `path_shapes.npk` |
| `LOCK-001` | D-056 (1.6.1e step 3) — a `send` or a `recv` is a WAIT at its channel's level: downward or at the held level, through a callee and a spawned task, under `?!`, the defaulting unwrap, `relay`, a binding and `discard`; a hold that comes back through a call, and a wait that does not lower it; an upward `send`, `close`, a wait after its guard's block, and what a waiting function returned bound and followed by another wait are the controls | `chan_levels.npk` |
| `LOCK-001` | D-056 (1.6.1e step 3) — every form a call is written in is followed: a pointer receiver, a free function reached as a method, `Trait.method(recv)`, a pipe; with `LOCK-002` for a default body's call on `self` | `lock_calls.npk` |
| `LOCK-001` | D-056 (DEF-476) — a lock is held as long as what holds its guard: by assignment, inside a literal, in a holder of an outer block, through a pointer or a callee, over a loop's second trip, and a lease the same way | `def476_hold_by_storage.npk` |
| `LOCK-002` | an implementation above its trait's bound | `lock_levels.npk` |
| `LOCK-002` | D-056, D-113 (1.6.1e step 3) — an undeclared dynamically dispatched method may not acquire at all: an impl, a default body, a typed `acquire` and a channel `send` under a trait method with no `acquires` clause, transitively; an impl above its trait method's exact `acquires N`; with `LOCK-001` for an implementation named directly under a held level (the ceiling is checked and does not stand in for the body) and `LOCK-003` alone for a clause that is written and refused; an impl within a declared bound, an inherent impl, bodies that acquire nothing and a call through the undeclared method under a held level are the controls | `lock_undeclared.npk` |
| `LOCK-003` | an `acquires` level that is not constant | `lock_levels.npk` |
| `LOCK-004` | the walk ran out of depth | none since 1.6.1e step 2: an internal belt behind the tree bound (`AST_DEPTH_MAX`); `too_deep.npk` retired: its shape is a PARSER refusal now (PARSE-012), tested in `tests/frontend/parse_decls.npk`, because a file the parser refuses cannot sit in the tree (D-085) |
| `REACH-001` | D-179 — a `failsafe` with no `pick` over its `Error` parameter names nothing | `failsafe_nopick.npk` |
| `REACH-002` | D-179 — a `failsafe` whose `pick` does not name an error that can reach it (`(*)` counts for nothing) | `failsafe_reach.npk` |
| `REACH-003` | D-013 — a root that declares `main` and no `failsafe`, refused at `main` with the identities the absent handler owes (1.5.1b step 1b, the workbench's DEF-5) | `missing_failsafe.npk` |
| `FLOW-001` | D-323 (DEF-108, 1.6.0 step 5c) — a function body that can reach its own closing brace without `pass`, `fail`, `exit` or a trap | `falls_off.npk` |
| `FLOW-001` | D-323 asked of an ARM (DEF-284, landing 152) — an arm of a `pick` used as a value that can reach its end without `give` (the pick would yield its slot's zero) | `pick_arm_falls_off.npk` |

### The five with no test, and why they cannot have one

**Three are rules whose construct does not exist.** They are written, walked and
unreachable — deliberately, because a rule added after the analysis is verified is
a re-verification this project cannot afford:

- `BORROW-004` — a borrow crossing a **thread spawn**. There is no spawn;
  concurrency lowers in cycle 1.1.
- `BORROW-005` — a borrow held across an **`await`**. Same cycle.
- `BORROW-006` — a **closure** capturing a borrow. Closures are removed (D-018), so
  there is no capture list to inspect.

**Two fire only if the compiler is broken.** `ASSIGN-004` and `BORROW-008` report a
node kind the walk has no entry for — there is nothing a programmer can write to
produce one, and a test would have to break the compiler to reach it. Both were hit
during development and behaved correctly, which is the only evidence available.

## Path-shape coverage

An analysis can visit every node and still be wrong about a **path**.
`path_shapes.npk` is the cross-product, worked through by hand because no script
can tell whether a merge was handled *correctly* — only whether it was reached.

| Analysis | branch | zero-iteration loop | `pick` arm | early exit | `defer` |
|---|---|---|---|---|---|
| escape (D-004) | `path_shapes` | `borrows` | `path_shapes` | `borrows` | `path_shapes` |
| assignment (D-010) | `definite_assignment` | `definite_assignment` | `definite_assignment` | `definite_assignment` | `definite_assignment` |
| moves (D-065) | `moves` | `moves` | `path_shapes` | — *(see below)* | `path_shapes` |
| taint (D-007) | `taint` | `path_shapes` | `taint` | `taint` | — *(see below)* |
| locks (D-056) | `path_shapes` | `path_shapes` | `path_shapes` | `path_shapes` | — *(see below)* |
| exhaustiveness (D-008) | *(not applicable — the shape is the `pick`)* | | | | |

Three cells are empty and each is a judgement rather than an omission:

- **moves × early exit** — an exit removes an arm from the merge, and `moved`
  unions, so an exit can only ever *reduce* what is considered moved. There is no
  case where an early `pass` makes a use-after-move appear, which is what a test
  would have to show.
- **taint × `defer`** and **locks × `defer`** — a `defer` body is walked with the
  state at its registration, so both analyses see it exactly as they see any other
  block. `escape` and `moves` have `defer` cases because for them the deferred body
  runs at a point that *matters*; for these two it does not.

**The early-exit case in `path_shapes.npk` is a positive one**, and deliberately:
an early `pass` before a lower acquisition is *correct* code, and an analysis
treating an exit as ordinary flow would refuse it. It is in this file rather than
`tests/accept/` because it belongs beside the shapes it is contrasted with.

## Writing one

Expectations live in the file, assert on **codes and spans, never on message text**
(`BUILD_REFERENCE.md` §7.1), and a file with no `// expect-error:` is a fixture.

**Every case here must type-check.** A type error stops the program before any
analysis runs, so the test would fail for a reason unrelated to what it guards —
and if the case you want genuinely does not type, it belongs in
`tests/types/rejection/`.
