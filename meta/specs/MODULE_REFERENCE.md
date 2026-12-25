# Nitpick-Next Module & FFI Reference

This document establishes the canonical module system, visibility rules, and Foreign Function Interface (FFI) for the `nitpick-next` compiler.

## 1. Modules (`mod`)

Modules allow the organization of code into hierarchical namespaces.

### 1.1 Defining Modules
Modules can be defined inline or exist in external files.

*   **Inline Modules**:
    ```nitpick
    mod:network = {
        pub func:connect = int32() { pass 0i32; };
        func:internal = int32() { pass 1i32; }; // Private
    };
    ```

*   **External File Modules**:
    ```nitpick
    mod:network;
    ```
    The compiler searches for `network.npk` or `network/mod.npk` relative to the declaring file.
    **The import's symbol carries the loaded file's scope (D-274, 1.5.4d):**
    `network.connect()` calls into the file, `network.MAX` reads its binding,
    `use network.*;` / `use network.{connect};` bind through the symbol as
    through any module symbol in scope (§2.2), and a `pub mod:network;` is
    re-exported WITH its scope by a wildcard import of the declaring file —
    one meaning with `use "./network.npk" as network;`, one `inner` field,
    one lookup (D-273 §4). The link is made when every module has been
    collected, before any import binds, so an earlier module's re-export
    never copies an empty scope. **An import means the same thing inside an
    inline module (D-276, 1.5.4d):** a `use` in any of its forms, a `pub use`
    and a `mod:name;` written inside `mod:m = { … }` bind into `m`'s scope
    and load relative to the FILE, under the same rounds and refusals as at
    file level, and `use m.*;` binds what `m` re-exports. An inline module is
    sealed from its file's imports (a module is a closed namespace), so a
    name reaches one by being imported INTO it.

*   **The header (D-248, 1.5.1b).** Every source file's FIRST declaration is its
    header, `mod:<basename>;` — `mod:<dir>;` for a `dir/mod.npk`, since the
    module a `mod.npk` supplies is named by its directory. The header binds
    nothing and loads nothing: it says what the file is. A file whose first
    declaration is anything else, or a `mod:` naming another module, is refused
    at that declaration (`NITPICK-RESOLVE-012`; a file with no declarations at
    all is refused at its first line). A module's name is an IDENTIFIER: `mod:error;`
    — a keyword — is `NITPICK-PARSE-001` at the keyword (DEF-103's rule, applied
    to modules at 1.6.1d step 4 for DEF-143; the header check adds no second
    sentence, where it once read "declares `mod:;` first" with the keyword
    rendered as nothing). A member-less `mod:name;` written AFTER
    the header is the external-file import above. Before this rule a header
    and an import written first were the same shape, so a header naming a
    sibling that existed loaded the sibling into the program — two `main`s at
    exit 0, refused only by `llc`.

*   **The entry points (D-248, 1.5.1b).** `main` and `failsafe` are declared in
    the ROOT module only — the file the compiler was given — at its top level.
    Declared in any other module of the program, or inside an inline module,
    either is refused (`NITPICK-RESOLVE-013`): the runtime calls both by name,
    the emitter names them by name alone, and a library must not be able to
    smuggle an entry point into every program that imports it.

*   **Nested Modules**: Modules can be arbitrarily nested (e.g., `mod:core = { mod:math = { … }; };`).
*   **Visibility**: Modules are private by default. Use `pub mod` to expose them to outer scopes.
*   **A module symbol means one thing wherever it stands (D-273, 1.5.4c).**
    An inline module's members are reached QUALIFIED — `network.connect()`
    is a direct call of the member (no receiver; the contract, purity, async
    and argument rules of any named call), `network.MAX` reads its binding,
    `network.E` names its error constant — through any depth of nesting
    (`core.math.sq(3i32)`), and IMPORTED with `use network.*;`, `use
    network.{connect, Point};`, `use network.connect;` or `use core.math as
    cm;` (§2.2), which is the only way an inline module's TYPES are named from
    outside. An alias (`use "./m.npk" as m;`) and a `pub mod` bound by a file
    import carry their module's scope the same way, so `m.f()` and
    `helpers.f()` work across files. A module in value position is refused
    ("`m` is a module, not a value"), as is a type reached through one; a
    member the module lacks is "module `m` has no member `x`".
*   **An error constant declared inside an inline module is the FILE's
    identity (D-179, D-275, 1.5.4d).** A constant's code is the hash of
    `file.Name` — the basename of the declaring file, however deep the
    inline module it sits in — so its qualified arm is `(file.Name)`, and
    `use m.{Name};` then `(Name)` is the bare spelling. EVERY ARM OVER AN
    `Error` SELECTOR IS CHECKED, in `failsafe` and in any other `pick`: an
    arm is `(*)`, an identifier bound to an error constant, or a two-segment
    bind-free identity, or (D-363, landing 151) a comma list of those, each
    alternative checked as an arm of its own; an identity no loaded file's constant hashes to —
    `(m.Name)` with an inline module `m`, `(file.Nosuch)`, `(nosuch.Name)`,
    `(x.DivByZero)` (a system constant's code is explicit, never a hash) —
    is refused at the arm (`NITPICK-RESOLVE-002`, naming the file that
    declares the constant, or the `use` spelling), and any other shape — a
    literal, a global, a range, a destructure with a binding or with one or
    three-plus segments, `ERR:` — is `NITPICK-TYPE-007` at the arm. Before
    this rule a mis-qualified arm hashed to a code no constant has and
    matched nothing, silently.
*   **An arm's `(file.Name)` and a value's `m.Name` are two rules (2026-11-30,
    D-179's dated note).** The arm is the identity: it names the declaring
    FILE, reads no scope and needs no import. The value is the member read
    of the bullet above: `m` is a module symbol in scope (an alias, a
    `mod:name;` file import or an inline module), and with none it is
    `NITPICK-RESOLVE-002` at `m`. So `Error:e = digits.NotADigit;` needs
    `use "./digits.npk" as digits;` (or `use "./digits.npk".{NotADigit};`
    and the bare name), where `(digits.NotADigit)` in a `pick` needs
    neither; and under `use "./digits.npk" as dg;` the value is
    `dg.NotADigit` while the arm stays `(digits.NotADigit)`.

## 2. Imports (`use`)

The `use` keyword brings symbols from other modules into the current scope.

### 2.1 File-Based Imports
The canonical syntax imports directly from an `.npk` file path:

*   **Wildcard** (All `pub` symbols): `use "path/module.npk".*;`
*   **Single-Name**: `use "path/module.npk".square;`
    > *[2026-10-16, 1.6.1e landing 125 — a dated note (DEF-234 (b)).]* The single-name form of a LOGICAL path
    > — `use network.connect;`, `use core.math.sq;`, `use helpers.f;` below — binds the one member since this
    > landing. Until it the parser's path walk took the last `.name` as a module segment, and the loader refused
    > it as "not a module" (`NITPICK-RESOLVE-002`) on every compiler since D-273; the file-path form always worked
    > because the quoted path ends the walk. A `.*`, a `.{…}` and an `as` end the walk as before.
*   **Selective**: `use "path/module.npk".{square, pi};`
*   **Namespace (Alias)**: `use "path/module.npk" as math;`

> *[2026-10-17, 1.6.1e landing 129 — a dated note (DEF-244).]* A FILE IS ONE MODULE WHATEVER SPELLING NAMES IT. The
> path in a `use` is resolved against the importing file's directory and the loader keys the module by the FILE's
> identity -- its absolute normalised path -- so a root named `a.npk` from its own directory and the same file imported
> back from a sibling as `../b/../a/a.npk` are one module, loaded once. Until this landing the key was the spelling after
> a textual collapse of `.` and `..`, which cannot know that `../a` is the directory the root stands in: the file was read
> twice, and the reader met `NITPICK-RESOLVE-010` at its one error constant ("an FNV collision") and `NITPICK-RESOLVE-013`
> at its `main` -- two symptoms of one double load, now impossible. No import cycle is involved, and none is refused: the
> import rounds settle a cycle (§2.4, D-273's fixpoint).

### 2.2 Logical Path Imports
```nitpick
use std.math.*;
use std.collections.{HashMap, HashSet};
use nested.*;                 // an inline module of this file
use core.math.{sq};           // a nested path
use core.math as cm;          // an alias over one
use helpers.f;                // a `pub mod` a file import bound
```

A logical path is resolved in exactly one way, decided by its FIRST segment
(D-273, 1.5.4c). `std` is the standard library's, resolved by the driver. Any
other first segment must name a MODULE SYMBOL the importing file's scope
holds — an inline `mod`, a `use "…" as name;` alias, or a `pub mod` an earlier
import bound — and every later segment a module the one before exports; the
last module's public names are then bound through the same binders the file
forms use, in every form the file forms have. A first segment naming no module
symbol in scope is refused by name (`NITPICK-RESOLVE-002`: a typo is never
silent); one naming a function or a binding "is not a module"; a later segment
the module lacks is `NITPICK-RESOLVE-007` and a private one
`NITPICK-RESOLVE-003`, exactly as for a named file import. Order never matters
(§2.4): the loader applies imports to a fixed point, so `use lib.*;` may stand
above or below the `use "./lib.npk" as lib;` that binds `lib`. `std` is a name
no program declares as a module (`NITPICK-RESOLVE-001`, D-239's table): a
module of that name could never be reached by the path that spells it. The
same code refuses a module-level FUNCTION — or an `extern` method, whose stub
is one — named after a bare-name builtin (D-294, 1.5.6b): the resolver admits a
builtin only when nothing in scope binds the name, so the declaration would
take `alloc(…)` or `mono_now()` over wherever the module's scope reaches,
imports of it included. Methods are exempt; inside a function the same code
refuses a CALLABLE binding of that name — a parameter, a local, a `for` or a
`pick` pattern binding whose type is a function type (D-296). BUILTIN_REFERENCE's
preamble has the rule and what adding a builtin therefore owes.

### 2.3 Search Paths & Transitivity
*   **Transitivity**: `use` imports are strictly **not transitive**. Symbols imported into a module are not automatically re-exported. You must explicitly wrap or use `pub use` to expose them. A `pub use` of a path the module has already imported plain re-exports it all the same — the two lines mean the same in either order (1.5.1b step 3c; until then the later `pub use` was silently downgraded to the earlier plain `use`).
*   **Search paths.** This heading previously promised search paths and defined
    only transitivity. A `use` path resolves in exactly one way, decided by its
    first character:

    | Form | Resolves against |
    |---|---|
    | `use "./util.npk"`, `use "../x/y.npk"` | the **importing file's** directory |
    | `use "nfs/path.npk"` | the **dependency roots** |
    | `use std.math.*` | the standard library |

    A dependency named `nfs` declared at `../nfs` roots at **`../nfs/src/`**, so
    `use "nfs/path.npk"` is `../nfs/src/path.npk`.

    **An ambiguous path is an error, not a first match.** If two dependencies both
    supply `x/y.npk` the build fails and names both, because resolution order must
    never be something a reader has to know the manifest's declaration order to
    predict. See `BUILD_REFERENCE.md` §3.

### 2.4 Cycles

**A `use` cycle among modules is legal** (D-086). Two modules may import each
other, and so may any longer ring.

`use` names a namespace and imports **no initialisation order**. That is the
whole reason it is safe. A cyclic import is a hazard in languages where importing
a module *runs* it, because a cycle then has to pick a first module and some names
are observably unbound while it runs. Nitpick has no module-level execution: a
module is a set of declarations, globals are compile-time-initialised, and there
is nothing to sequence.

The language itself forces the cases. `pick` is both a statement and an
expression (D-059), so the statement and expression parsers must reach the same
arm-parsing code; a cast holds a type while an array size holds an expression, so
the type and expression parsers each need the other. No ordering of files removes
these, and no third file factors them out that is not the union of the two.

The loader must therefore:

1. **Collect every declaration in every module in the graph before resolving any
   body** — the same two-phase load that already lets a function refer to one
   declared below it in the same file.
2. **Report a cycle only when it is genuinely unresolvable** — a struct whose size
   depends on itself other than through a pointer, or a `const` whose initialiser
   depends on itself. The diagnostic names the members in the order they refer to
   each other; "circular import" is not something a reader can act on.
   > **Note (DEF-971):** a struct's size depends on what its fields hold by value, and so
   > on a generic's argument where the generic holds that parameter by value: with
   > `struct:W<U> = { U:v; };`, `struct:A = { W<A>:x; };` is `NITPICK-RESOLVE-006`. The same
   > holds through a fixed array, an optional, `Result<T>` and an enum's payload, and in an
   > inline module. A parameter that stands only behind a `->`, in a slice or in a `List`
   > breaks the cycle: `W<A->?>` is fine.
   > **Note (2026-10-09, 1.6.1e landing 113 — DEF-234 (c)):** kept for a constant
   > cycle at last: ONE `NITPICK-RESOLVE-006`, at the first member in source order,
   > reading "`A` is initialised from itself, so its value cannot be computed: `A`
   > reads `B` reads `C` reads `A`". Until then every member was a report of its own
   > and none said through what.
3. **Never make resolution order-dependent.** The same module graph must produce
   the same program regardless of which member the loader entered first. This is
   a reproducibility requirement before it is a convenience: a build that depends
   on entry order differs between the stage-1 and stage-2 compilers, and the
   bootstrap fixpoint check would then fail for a reason unrelated to
   correctness (D-078, D-085).

Legal is not encouraged. A cycle that exists because two modules each grew a
function belonging in the other is still a decomposition mistake; this says only
that the language does not forbid it, so the fix is moving the function rather
than inventing a file to satisfy a rule.

### 2.5 A name two imports supply

A bare name that two imports could mean is refused at the later `use`, the
loader's ambiguity (D-159's note): neither is picked, and the build stops. The
code follows the later `use`'s form: `NITPICK-RESOLVE-008` where a wildcard
brings the name, `NITPICK-RESOLVE-001` where the `use` names it. An import of a
name the file declares itself is refused the same way. Today RESOLVE-008 prints
as a `warning` whose text says the earlier import or the local declaration is
bound, which it isn't (DEF-723).

```nitpick
use "./x.npk".*;
use "./y.npk".*;               // NITPICK-RESOLVE-008: both export `sq`
```

To use both, import the name from one module by name and reach the other
through an alias (§2.1):

```nitpick
use "./x.npk".{sq};            // `sq` is x's
use "./y.npk" as y;            // y's is `y.sq`

if ((raw sq(3i32)) != 9i32)    { exit 10i32; }
if ((raw y.sq(3i32)) != 27i32) { exit 11i32; }
```

## 3. Visibility (`pub`)

Nitpick uses a strict binary visibility model: **Public** or **Private**.

*   **Private (Default)**: Symbols are accessible only within the same module/file. Intra-module access to private symbols is always permitted.
*   **From either spelling (D-273, 1.5.4c)**: a private member reached by a
    qualified path from outside its module (`nested.internal()`,
    `nested.SECRET`, a hop through a private nested module), or named by a
    `use` over its module (`use nested.internal;`), is `NITPICK-RESOLVE-003`,
    "`internal` is private to `nested`", with a note at the declaration — one
    mistake, one code, whichever spelling reaches it.
*   **Public (`pub`)**: Prefix declarations with `pub` to export them.
    ```nitpick
    pub func:compute = int32() { ... };
    pub struct:Point = { ... };
    pub const int32:MAX = 100i32;
    pub mod:utils = { ... };
    ```

## 4. Functions (`func:`)

### 4.1 Strict Syntax
To simplify the parser and enforce readability, `nitpick-next` strictly requires the canonical syntax. Legacy C-style/Rust-style `func name() -> type` is banned.

```nitpick
func:add = int32(int32:a, int32:b) {
    pass (a + b);
};
```
*   **Return Type**: The type declared (e.g., `int32`) is the *success* type. The compiler automatically wraps this in a `Result<int32>` at the semantic level.

## 5. Driver Interfaces (`extern`)

**In-process FFI does not exist in Nitpick (D-149).** All foreign code runs
in a separate, supervised **driver process** (D-055's architecture, detailed
in `meta/roadmap/audit-0.8-close/driver_architecture_plan_v3.md`), and an
`extern` block declares the INTERFACE to one. The word means what it says:
outside the process. The FFI barrier and the process boundary are the same
line — past it, a segfault, a hang, or a scribbled heap in the foreign code
arrives in the Nitpick process as **a value** (a closed socket, a reaped
child, an errored `Result<T>`), never as an uninterceptable fault.

### 5.1 Syntax

```nitpick
extern:"cuda_driver" = {
    opaque struct:KernelHandle;
    func:load_kernel = KernelHandle(int8[]:image);
    func:dispatch    = NIL(KernelHandle:k, int8[]:args);
};
```

The string names the driver; the functions are its methods. The compiler
lowers each method to a **Bridge stub** — marshal into the sealed
shared-memory ring, dispatch with a mandatory deadline, unmarshal or return
the error (lowering lands at 1.1). An `opaque struct` declared here is a
**typed wire handle**: an opaque value with a generation counter, minted by
the driver, type-safe on this side, dead after a driver restart (D-066 as
narrowed by D-149).

### 5.2 `Result<T>` and the wire's failure convention

All driver methods return `Result<T>` like every other function. There are
**no per-method error contracts**: the wire has a universal failure
convention — every dispatch returns status plus payload — so timeouts,
driver death, and protocol violations arrive as uniform negative codes in
the D-141 error space. (D-002's `fails on` / `with errno` / `never fails`
contracts existed because in-process C had no such convention; they are not
written anymore. The grammar remains parsed and is refused by the checker
with D-149 named.)

### 5.3 The wire vocabulary is closed

Fixed-width scalars, POD structs of them, sized byte payloads, and typed
handles. Payloads are **copied out of shared memory before validation** —
the shared region is an I/O device whose every byte is untrusted input, not
memory. Nothing address-shaped crosses in either direction: no pointers, no
slices-as-views, no `void*` (which is now valid nowhere in the language).

> *[2026-10-16, 1.6.1e landing 125 — a dated note (DEF-234 (a)).]* A method taking a sized byte payload
> (`int8[]:data`, `uint8[]:data`) compiles since this landing. From 1.5.8c until it, the stub the compiler
> generates for such a method carried a byte-copy `while` stating no `decreases` and was refused by the
> compiler's own loop rule (`NITPICK-TYPE-072` at `<bridge-1>`, D-304) — so no driver method could carry
> bytes, the listener's F-034 (a). The generated loop states `decreases data.len - ci` now.

### 5.4 What makes a driver valid

Two layers. At **connect**: a handshake carrying magic, protocol version,
and an **interface hash derived from the `extern` block's signatures** — a
driver built against a stale interface is refused before any call. In
**Nitpick**: the generated stub implements the `Driver` trait with D-055's
obligations (deadline on every dispatch, no partial results, supervised
child, `failsafe`-reachable registry). The driver side is built against the
**C SDK header** — the wire protocol and ring layout as a C header plus a
reference event loop; the contract is the protocol, not a language binding,
so SDKs in other languages are alternative implementations of the same
wire.

```nitpick
int32:n = raw some_query(name); 
// OR
int32:x = _! some_query(name);
```

### 5.3 ABI Pointers
*   **Strings**: Do not pass native `string` types directly to C functions expecting `char*` — a `string` is `{ptr, len, cap}` and is **not** NUL-terminated. Use **`cstring`** (D-049): a string literal converts at compile time, and `to_cstring(s)` converts a runtime `string`, failing if it contains an interior NUL. Do not use `char8[]` for this — an ordinary char array carries no termination guarantee.
*   **Pointers**:
    *   `int32->`: Scalar pointer (`int32_t*`).
    *   `MyStruct->`: Struct pointer (`struct MyStruct*`).
    *   `any->`: Erased/Opaque pointer (`void*`).
