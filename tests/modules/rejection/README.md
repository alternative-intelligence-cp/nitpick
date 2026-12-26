# `tests/modules/rejection/` — refused by the LOADER

Every file here is a whole program that **loads, or tries to, and is refused**.
`tools/resolve_check.npk` runs it and the harness asserts the codes.

## Why this is a separate suite from `tests/rejection/`

`tests/rejection/` holds files that **parse cleanly and are refused later**, by
the checker, with `NITPICK-RUNG-001` — that is D-085's rule, and the whole point
of that suite is that the parser never restricts.

The failures here happen **earlier**. A file that names a module which does not
exist, or a symbol that is private, never reaches a checker at all. Running both
kinds through one tool would make the two sorts of "correctly refused"
indistinguishable, and telling them apart is exactly what `tests/rejection/`
exists to demonstrate.

## What each file covers

| File | Code |
|---|---|
| `duplicate.npk` | `NITPICK-RESOLVE-001` — two declarations, one name |
| `unknown_name.npk` | `NITPICK-RESOLVE-002` — a name that is nowhere |
| `private_name.npk` | `NITPICK-RESOLVE-003` — importing a private symbol |
| `mod_ambiguous.npk` | `NITPICK-RESOLVE-004` — `name.npk` **and** `name/mod.npk` |
| `no_such_file.npk` | `NITPICK-RESOLVE-005` — a `use` naming nothing |
| `global_cycle.npk` | `NITPICK-RESOLVE-006` — a `const` initialised from itself |
| `def722_cycle_across_files.npk` (+ `def722_peer.npk`) | `NITPICK-RESOLVE-006` — a constant cycle through two files, and one inside an inline module (DEF-722) |
| `def642_long_ring.npk` | `NITPICK-RESOLVE-006` — a constant cycle of 70 members, and constants that measure themselves (DEF-642) |
| `no_such_name.npk` | `NITPICK-RESOLVE-007` — importing a name the module lacks |
| `shadowed.npk` | `NITPICK-RESOLVE-008` — a wildcard colliding with a local |
| `owned_names.npk` | `NITPICK-RESOLVE-001` — a name the compiler (`Error`) or the prelude owns, declared by the program: at module scope, as an associated type, as a generic parameter (D-239) |
| `limit_names.npk` | `NITPICK-RESOLVE-002` and `NITPICK-RESOLVE-011` — a `limit<name>` naming nothing (on a local, on a parameter, in a `Rules` refinement) and one naming a function or a struct instead of a `Rules` block (D-220, 1.5.1) |
| `rule_cycle.npk` | `NITPICK-RESOLVE-006` — a `Rules` block refining itself, directly or through a chain (D-220, 1.5.1) |
| `header_missing.npk` | `NITPICK-RESOLVE-012` — a file with no header: its first declaration is not `mod:<basename>;` (D-248, 1.5.1b) |
| `header_mismatch.npk` (+ `header_sibling.npk`) | `NITPICK-RESOLVE-012` — a header naming a SIBLING that exists: refused at the header, and the sibling is NOT loaded (the workbench's DEF-2; D-248) |
| `entry_in_module.npk` (+ `entry_lib.npk`) | `NITPICK-RESOLVE-013` — `main`/`failsafe` declared in an imported module, and in an inline module of the root: entry points are the root's top level alone (D-248) |
| `mod_private_use.npk` | `NITPICK-RESOLVE-003` — `use nested.internal;` over an inline module: a private member is private from either spelling (D-273 §3, 1.5.4c; the qualified call's refusal is the checker's, in `tests/types/rejection/mod_private_qualified.npk`) |
| `mod_use_unknown.npk` | `NITPICK-RESOLVE-002` and `NITPICK-RESOLVE-007` — a `use` path whose first segment names no module symbol in scope, or a function; a later segment the module lacks, or one naming a function (D-273 §2, R-1); `use std.…` beside them binds nothing and says nothing |
| `std_declared.npk` | `NITPICK-RESOLVE-001` — `mod:std = { … };`: `std` is the standard library's root and joins D-239's owned names (D-273 §2) |
| `inline_import_unknown.npk` | `NITPICK-RESOLVE-005` — a `use "./nosuch.npk".*;` and a `mod:nosuch2;` written INSIDE an inline module: an import means the same thing there (D-276, 1.5.4d), so each is the loader's refusal — where before this decision both were silent no-ops |
| `inline_use_unknown.npk` | `NITPICK-RESOLVE-002` — a `use nosuch3.*;` inside an inline module names no module symbol in the module's own scope (D-276 with D-273 §2's R-1); in its own file because the loader's errors stop the pipeline before the import pass |

Ten codes, nineteen files (RESOLVE-001 has two: the plain duplicate, and the
owned name — one code, because each is "this name already means something
here"; two of the fourteen are fixtures another file imports). A code with no
test is a diagnostic nobody has ever seen produced.
