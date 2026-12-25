# Nitpick Built-in Reference

Nitpick provides a set of compiler intrinsics (built-ins) that are available globally without needing to `use` any external modules. These built-ins map directly to LLVM instructions or safe runtime shims.

> **Note on Data Structures:** Built-in collections (like stacks, lists, and hash tables) from early language prototypes are gone. The list is the prelude's `List<T>` (`list_init`, `list_push`), used with no import; there is no `collections` module (`use "collections.npk"` is `NITPICK-RESOLVE-005`).

---

> **The `Views` column (1.5.1b step 2, D-249, S-22):** `—` on every row but
> two, else the 1-based index of the ARGUMENT WHOSE STORAGE THE RESULT
> ALIASES, generated into `builtin_views` beside `builtin_pure`. `string_bytes`
> views its string (1); `string_from_bytes` views the bytes its pointer names
> (1); the `#`-sigil table, whose rows have no Views column, says it in a row's
> Description as `**Views: N**` -- `#wild_slice` views the bytes its pointer
> names (1), since landing 128 (D-341); every other row hands back an owned value or a scalar. The escape
> analysis treats a call whose row has an index as `@` written at that
> argument — a borrow rooted where the argument is rooted — so D-004 rule 2
> (a view of a local returned), rule 3 (stored into something longer-lived),
> rule A (laundered through a call) and rule B (a destination among the
> arguments) apply to it unchanged; the range-view `arr[lo...hi]` gets the
> same treatment by kind. This column is the ONE authority on aliasing for
> builtins: a builtin whose result aliased an argument while its row said `—`
> would be a wrong row, never a rule the analysis carries on its own.

> **What is a builtin, exactly.** The regions between
> `<!-- builtins:begin -->` and `<!-- builtins:end -->` markers define the
> BARE-NAME BUILTIN set — the names the resolver admits with no declaration and
> no import, generated into `src/frontend/builtins.npk` by `gen_tables.py`.
> That set is deliberately small (0.8.4): the **runtime floor** (§1, §2b), the
> **`sys` builtin** (§3, D-047/D-048), and the **comptime-foldable string
> names** (§2c) — magic because the compiler itself evaluates them. Everything
> else this reference documents — the string library, formatting, the memory
> helpers — is `nlibc`'s API: ordinary Nitpick functions, written over the
> floor, imported like any other module. The first draft of the generator
> scavenged every code-shaped token in the file, so `close(2)` in a sentence
> about POSIX became a "builtin" nobody could call; the markers are the fix
> that cannot un-fix itself. **One row per builtin, and nothing but rows**: the
> generator reads the marked regions' TABLE ROWS alone and hard-fails if a name
> it must know has none.
>
> `<!-- rtsyms:begin -->` … `<!-- rtsyms:end -->` (§2d) is the OTHER region, and
> a deliberately different one: the symbols the emitter calls that are not
> builtins and never resolve as names. They feed `ir_runtime.npk` only.

> **A builtin's name is the compiler's (D-294, 1.5.6b).** A bare-name builtin is
> declared in no module, so the resolver looks a name up in scope first and
> admits it as a builtin only when nothing binds it — and until D-294 a program's
> own `func:mono_now` silently won over the clock wherever its module's scope
> reached. A module-level function — plain, `pub`, `async`, `thread`, inside an
> inline module or out — whose name is a row's name in a `builtins` region is
> `NITPICK-RESOLVE-001` at the declaration; so is an `extern` block's METHOD of
> that name, because its generated stub is a module-level function (D-190). A
> METHOD is exempt (`w.write(…)` is reached through its receiver's type and can
> never be mistaken for the bare call), and a module-level BINDING cannot carry a
> function value at all (TYPE-035). INSIDE a function the same holds for every
> CALLABLE binding (D-296): a parameter, a local, a `for` binding or a `pick`
> pattern's binding whose TYPE is a function type may not take a row's name
> either — the same code, from the checker, decided by the type and never by
> the spelling; a binding of any other type may (`int64:read` cannot be
> called), and so may a function-typed FIELD, which is reached through its
> receiver. **So every row added to a marked region
> RESERVES A NAME in every program**: measure the name across the compiler tree,
> the libraries and the apps before adding it, and tell the library listener
> before it lands.

> **A builtin's name is not a VALUE either (DEF-243, 2026-10-09, 1.6.1e landing 107; the library seat's O-N40).** The
> rows above type a builtin's CALLS (D-201); the bare name standing where a value stands — `func int64() never fails:f =
> mono_now;`, `call_it(mono_now)`, `Holder{ f: mono_now }`, `pass mono_now;`, `f = mono_now;` — passed the checker and died in
> the emitter as EMIT-002, because a builtin is the emitter's intrinsic and has no symbol to hand out. It is
> `NITPICK-TYPE-054` at the name now: write a function that calls the builtin and name that.

> **The Signature column is machine-read (D-201, 1.4.2).** Every row inside a
> marked region carries a signature in ONE syntax, and `gen_tables.py` hard-fails
> on a row it cannot parse — the checker types builtin calls from what it emits,
> so an unreadable row is a builtin nobody can call correctly rather than a
> cosmetic slip.
>
> ```
> signature ::= params "→" type
> params    ::= "(" [ param { "," param } ] ")" | param
> param     ::= [ "move" ] type [ ":" name ]
> ```
>
> The arrow is U+2192 and separates the parameters from the return; `->` inside a
> type is the pointer suffix. A memory qualifier (`wild`, `wildx`, `stack`) is
> DOCUMENTATION here, exactly as it is in source — qualifiers are not part of a
> type (`parse_type.npk`) — so `wild any->` and `any->` intern identically. The
> return states the LANGUAGE type: `Result<T>` appears exactly when the Fails
> column says the builtin may fail, and never on a `never fails` row, whose type
> is the bare value (D-201 §4). The generator refuses a row where the two columns
> disagree.
>
> **The `**ABI:**` note** closes a row's description where the SYMBOL departs from
> the language signature. Its whole vocabulary, values backticked:
>
> | Token | Meaning |
> |---|---|
> | `inline` | there is no floor symbol — the builtin lowers inline (`own_fd` is a no-op cast; `string_is_empty` is a length compare against zero) |
> | ``sym=`@memcpy` `` | the symbol is not `@npk_<name>` |
> | ``ret=`{ ptr, ptr, i64, i64, i64 }` `` | the LLVM return is not the one derived from the signature |
> | ``args=`ptr, i32, i64` `` | the LLVM arguments are not the ones derived from the signature |
> | `envelope` | a `never fails` builtin whose symbol still answers `{ T, i32 }`; the emitter extracts the value half at the call (D-201 §4) |
>
> Everything not noted is DERIVED, and `check_runtime_sigs_agree` diffs the
> result against `runtime/npkrt.ll`'s own defines on every harness run —
> so a wrong derivation and a wrong note fail the same way, loudly.

> **The `Pure` column (1.5.1, D-221, S-15):** `pure` or `effect`, on every
> row, generated into `builtin_pure` beside `builtin_never_fails` and
> classified by each row's IR body or inline lowering, never its prose —
> `pure` iff it allocates nothing, makes no syscall, stores nothing outside
> its own frame, suspends nothing, and reads no mutable shared state. A
> `pure` body (`NITPICK-TYPE-061`) and a contract expression
> (`NITPICK-TYPE-060`) admit the `pure` rows and refuse the rest by name.
> Five rows are `pure`: the string views and comparisons (`string_bytes`,
> `string_from_bytes`, `string_equals`, `string_byte_length`,
> `string_is_empty`). Everything that allocates (the allocator family,
> `string_concat`, `int_to_string`, `string_slice` — D-186's owned copy —
> `to_cstring`, `buffer_new`, the annotation-directed constructors), touches
> a descriptor, the clock, the environment or a registry, suspends, or
> manufactures an alias to a cell (`atomic_from_ptr`) is `effect`; the
> error-chain readers are `effect` conservatively (a chain lives outside the
> frame). A row's classification is a claim about its floor body; a
> disagreement found later is a finding, never a judgement call.

<!-- builtins:begin -->

## 1. Memory Management Built-ins (NitpickAlloc)

These intrinsics directly interface with the `NitpickAlloc` slab/VM allocator. They all return `wild` pointers — unmanaged memory outside RAII tracking, which the programmer must free. There is no garbage collector (D-003).
*Security constraint: every allocation carries a hidden 16-byte header — size plus a secret-keyed magic word, **not a CRC** (the "8-byte CRC32" an earlier revision claimed was wrong three ways — see `MEMORY_REFERENCE.md` §3). Double-free, corruption, and a foreign or misaligned pointer trap to `failsafe` with `-4102`; OOM with `-4103`; a malformed request (negative size, checked `calloc` multiply overflow, `ralloc(p, 0)`, bad alignment) with `-4104`. Double-free of a tracked binding is already a compile-time error (D-119); the runtime check covers what the analysis cannot follow.*

> *[2026-11-03, 1.6.1e landing 177d2, DEF-486:]* **`#wild_slice<T>`'s `T[]` is a plain view, and a plain view says live values are there.** At a `T` that holds a pointer or drops at all, a plain slot takes it by `=>! T[]`, or the slot is declared `wild T[]`, the road for room not yet written (MEMORY_REFERENCE §1.1d's note of this date).

> *[2026-11-02, 1.6.1e landing 177c, DEF-423 (D-223 amended):]* **Every `wild` parameter in this file is a `wild` slot, and a plain address doesn't enter one with no cast.** `mcpy(@a, @b, n)`, `memset(@i, 0, n)`, `dalloc(@h.f)` and `read(f, @x, n)` are `NITPICK-BORROW-011` at the value: hand it wild storage, or write `(@x) =>! wild T->`, which states that you accept the surrender of tracking (D-019). A header's `.ptr` enters uncast only at `string_from_bytes`, `write` and a `mcpy` or `mmov` source (reading), or `read`, `memset` and a `mcpy` or `mmov` destination (writing, a non-`fixed` slice or `buffer` alone), with that same header's own `.len` as the count, spelled twice, over bytes: `string_from_bytes(x.ptr, x.len)`; the `.ptr` is the argument itself, parentheses only, never an arm of a ternary or `??`. A writing slot's middle argument runs between the two reads, so it must be one the spelling test reads: an integer literal, a name, a path, `<-p`, an index, a two-operand operator, or a cast of those. A call, a ternary, a `pick` or a write there refuses, and the road is a local before the call (DEF-469). Everything else is a written cast, and `#ptr_add`, `#wild_slice` and `atomic_from_ptr` take their pointer operand under the same rule. MEMORY_REFERENCE's 177c note has the whole of it.

| Built-in | Signature | Description | Fails | Pure | Views |
|---|---|---|---|---|---|
| `alloc` | `int64:size → wild int8->` | Allocates `size` uninitialized bytes, 16-aligned. `alloc(0)` is a real, unique, freeable block (D-150). Triggers failsafe on OOM. | **never fails** (traps on misuse) | effect | — |
| `alloc_managed` | `int64:size → wild int8->` | **Prelude-only** (D-263, 1.5.2e). Allocates `size` uninitialized bytes, 16-aligned, from the managed heap's UNTRACKED entry — the storage a compiler-known owner frees in its generated drop (`List<T>`'s buffer; the same entry the emitter's `dyn` cells and a channel's ring use). D-151's exit check does not count it, which is exactly why only the prelude may call it: a hand-written `wild` container relies on that count as its enforcement of an unpaired free. `ralloc` keeps a block's role, so a grown list stays managed; `dalloc` frees either kind. From any other module the call is refused, TYPE-054. | **never fails** (traps on misuse) | effect | — |
| `aalloc` | `(int64:size, int64:align) → wild int8->` | Allocates with the requested power-of-two alignment (0.10.0); `align <= 16` is the ordinary path. | **never fails** (traps on misuse) | effect | — |
| `calloc` | `(int64:count, int64:size) → wild int8->` | Allocates `count*size` zero-initialized bytes. Prefer this over `alloc` + `memset`. | **never fails** (traps on misuse) | effect | — |
| `ralloc` | `(wild any->:ptr, int64:new_size) → wild int8->` | Resizes an allocation; grows in place where the class or mapping allows, else allocates, copies (bounded by the OLD size), and frees. The old pointer is invalid after calling. `ralloc(NULL, n)` is a fresh allocation; `ralloc(p, 0)` traps (`-4104`, D-150) — freeing is spelled `dalloc`. | **never fails** (traps on misuse) | effect | — |
| `dalloc` | `wild any->:ptr → NIL` | Deallocates a pointer, really (0.10.0): the slot is recycled. `dalloc(NULL)` **traps** (`-4102`, D-150) — `alloc` never returns null, so a null here is a state the author did not intend; there is no C-style free(NULL) cleanup idiom to serve. Double-free and foreign pointers trap deterministically. | **never fails** (traps on misuse) | effect | — |
| `mcpy` | `(wild any->:dst, wild any->:src, int64:n) → wild int8->` | Copies `n` bytes from `src` to `dst`. **NO overlap allowed**. Maps to `llvm.memcpy`. A negative `n`, or overlapping ranges, traps `HeapBadRequest` (`-4104`) before any byte moves (DEF-919). **ABI:** sym=`@memcpy` | **never fails** (traps on misuse) | effect | — |
| `mmov` | `(wild any->:dst, wild any->:src, int64:n) → wild int8->` | Copies `n` bytes from `src` to `dst`. **Overlap-SAFE**. Maps to `llvm.memmove`. A negative `n` traps `HeapBadRequest` (`-4104`) before any byte moves (DEF-919). **ABI:** sym=`@memmove` | **never fails** (traps on misuse) | effect | — |
| `memset` | `(wild any->:dst, int64:val, int64:n) → wild int8->` | Fills `n` bytes at `dst` with the byte value `val` (low 8 bits). Maps to `llvm.memset`. A negative `n` traps `HeapBadRequest` (`-4104`) before any byte moves (DEF-919). **ABI:** sym=`@memset` args=`ptr, i32, i64` | **never fails** (traps on misuse) | effect | — |

### Arenas, wild tracking, and W^X memory

Type-directed arena constructors (D-152, D-154), the wild-allocation counters the
controlled `exit`/`failsafe` path uses (D-062, D-151), and the W^X executable
memory the JIT is built on (`wildx`, W^X invariant — a page is never writable and
executable at once).

| Built-in | Signature | Description | Fails | Pure | Views |
|---|---|---|---|---|---|
| `arena_make` | `int64:cap → arena<T>` | A bump/slab arena for `T`, its element stride taken from the annotation the call is given (D-152) — type-directed, so the element type is never written as an argument. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** sym=`@npk_arena_make` ret=`{ ptr, ptr, i64, i64, i64 }` args=`i64, i64` | **never fails** (traps on misuse) | effect | — |
| `shared_arena_make` | `int64:cap → shared_arena<T>` | The atomically-shared arena (D-154), likewise type-directed. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** sym=`@npk_sarena_make` ret=`ptr` args=`i64, i64` | **never fails** (traps on misuse) | effect | — |
| `atomic_from_ptr` | `wild T-> → atomic<T>` | Aliases existing memory AS an atomic (D-033), rather than allocating storage (which `atomic<T>:x;` does) — spelled `atomic_from_ptr::<T>`: the element type comes from the **turbofish** (D-064's expression-position type-argument syntax; D-187). **`wild`-context only** (D-187): it fabricates an atomic view over an address the type system did not allocate, exactly as privileged as the `#wild_ptr` that produced the address. **Fused-only**: legal solely as an atomic method's receiver — load through `atomic_from_ptr::<int64>` directly — where the emitter dispatches through the pointer itself; a declaration or assignment storing the result is refused (TYPE-007), which makes "aliased atomics are never stored" structural rather than a discipline. **`T` is one of `atomic<T>`'s types** (D-182, DEF-1045): an integer up to 64 bits, `bool` or a kernel identifier (a pointer is refused before that, TYPE-097); any other is `NITPICK-TYPE-001`, at the call, or at the instance where `T` is a type parameter. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | **never fails** (traps on misuse) | effect | — |
| `wild_live_count` | `() → int64` | How many `wild` allocations are live — what the controlled `exit` checks so a leak traps rather than passing silently (D-062). | **never fails** (traps on misuse) | effect | — |
| `clone_exec` | `wild any->:blk → Result<int64>` | **Spawn a supervised child process** (D-206, 1.4.8 — the generalization of 1.1.13a's `driver_clone_exec`, which had the driver's descriptor map baked in): claim a registry slot, clone with SIGCHLD and CLONE_PIDFD, and in the child run the fixed allocation-free sequence — PDEATHSIG, the recorded-parent check, NO_NEW_PRIVS, the dup3 shuffle onto 0/1/2 and (when present) 3, execve — nothing else. `blk` is the TEN-word param block the caller prepares PRE-clone: path, argv, envp, the child's stdin/stdout/stderr sources (`[3..5]`, every one ≥ 4 — the runtime refuses `-EINVAL` before anything is claimed otherwise, because the dup3 shuffle must never clobber a source), an optional ctrl fd for slot 3 (`[6]`, negative for none), the recorded parent pid; `[8]`/`[9]` come back holding the registry slot and the pidfd. Returns the child pid; the registry entry is published BEFORE the clone and the kernel writes the pidfd INTO the slot, so a live child always has a killable entry — and ONE registry serves drivers and build tools alike, so the trap path kills both and a clean exit refuses to abandon either (D-188). `lib/nproc.npk`'s `proc_spawn` and `lib/nbridge.npk`'s `spawn_driver` are the two surfaces; calling this directly is nlibc-tier `wild` business. Named `clone_exec` because `spawn` is the task keyword (D-062). | may fail (a full registry is EAGAIN; a child-bound descriptor below 4 is EINVAL; the kernel's own clone failures ride through) | effect | — |
| `driver_retire` | `int64:slot → NIL` | Retire a registry slot — teardown's LAST step (v3 §4.2), after the process is dead and reaped — for a driver or, since 1.4.8, a build tool: one registry, one retire, and `driver` in the name is the registry's original tenant. Retiring a slot that is not active is the registry's double-free and traps (`-4102`), exactly as the allocator treats a foreign pointer. | **never fails** (traps on misuse) | effect | — |
| `wild_release_all` | `() → NIL` | Releases every live `wild` allocation at once; the cleanup `failsafe` may run before exiting positive (D-151). **The next statement in its block must be `exit`** (TYPE-062, 1.5.1b step 5): nothing may run after the release — not a drop, not an allocation, not the trap route — and what must be measured after it goes into `exit`'s operand. It unmaps every heap chunk and large block, managed bodies included — nothing allocated before it may be read after it; `argv` and `environ()`'s arrays live outside it (1.5.1b step 0) and stay readable. | **never fails** (traps on misuse) | effect | — |
| `wildx_alloc` | `int64:size → wildx int8->` | Allocates writable-not-executable pages for the JIT to fill. | **never fails** (traps on misuse) | effect | — |
| `wildx_seal` | `wildx any->:ptr → NIL` | Flips the pages to executable-not-writable — the one W^X transition, never the reverse. | **never fails** (traps on misuse) | effect | — |
| `wildx_call` | `(wildx any->:ptr, int64:arg) → int64` | Calls into sealed executable memory. | **never fails** (traps on misuse) | effect | — |
| `wildx_free` | `wildx any->:ptr → NIL` | Releases W^X pages. | **never fails** (traps on misuse) | effect | — |

<!-- builtins:end -->

*(Note: **`malloc` and `free` are not builtins and are not aliases.** They are C
functions, and since D-149 they are not reachable at all — in-process FFI does
not exist, so there is no `extern "libc"` to declare them in. The natives above are
the WHOLE allocator API — five natives since `aalloc` joined at 0.10.0
(D-150). An earlier draft of this line called `free` and
`realloc` "legacy aliases", carried over from the prototype's C/C++ era and
never true of the native API — the prototype's own type checker knows exactly
`alloc`, `calloc`, `ralloc` and `dalloc`. See D-119.)*

---

## 2. String Functions — `nlibc`'s tier, not builtins

> Everything in this section arrives as ordinary Nitpick functions in `nlibc`,
> written over the floor (§2b). They were listed as builtins while the
> prototype's design was carried over; 0.8.4 measured the truth — the compiler
> calls none of them, nothing could lower them, and the port plan
> (`STDLIB_PROMOTION_AUDIT.md`) already routes them through `nlibc` as code.
> The three exceptions the compiler DOES evaluate are in §2c.

The `nlibc` string surface as planned, by family — UNCLAIMED today: no library
in the ecosystem builds it (measured 2026-09-03). None of these names resolves
in a program today unless it also has a row in a marked table — `string_concat`,
`string_slice`, `string_bytes` and `string_from_bytes` in §2b, and §2c's three
comptime-foldable names — and the rest are the library's to write over those
(the workbench's O-N12 read this list as the builtin set: an earlier line here
called them "fast compiler intrinsics", which they never were).

### Length & Inspection
*   `string_length(str)`: Byte length of the string.
*   `string_byte_length(str)`: Explicit byte-length alias for Unicode clarity.
*   `string_char_count(str)`: UTF-8 codepoint count.
*   `string_is_empty(str)`: True if length is 0.
*   `string_is_valid_utf8(str)`: True if the string is well-formed UTF-8.

### Comparison & Searching
*   `string_equals(a, b)`: Byte-equal comparison.
*   `string_contains(str, needle)`: True if `needle` is found in `str`.
*   `string_starts_with(str, prefix)`: True if `str` starts with `prefix`.
*   `string_ends_with(str, suffix)`: True if `str` ends with `suffix`.
*   `string_index_of(str, needle)`: First byte index of `needle` (-1 if not found).
*   `string_last_index_of(str, needle)`: Last byte index of `needle` (-1 if not found).

### Manipulation
*   `string_concat(a, b)`: Concatenate two strings.
*   `string_substring(str, start, end)`: Returns a byte-indexed substring `[start, end)`.
*   `string_count(str, needle)`: Count non-overlapping occurrences.
*   `string_replace(str, needle, replacement)`: Replace all non-overlapping occurrences.
*   `string_repeat(str, n)`: Repeat the string `n` times.

### Formatting & Padding
*   `string_trim(str)`: Trim ASCII whitespace from both ends.
*   `string_trim_start(str)` / `string_trim_end(str)`: Trim leading or trailing whitespace.
*   `string_to_upper(str)` / `string_to_lower(str)`: ASCII uppercase/lowercase conversion.
*   `string_pad_left(str, len, char)` / `string_pad_right(str, len, char)`: Pad to total length using `char`.

### Conversion
*   `string_from_int(val)` / `string_to_int(str)`: Base 10 integer parsing/formatting.
*   `string_from_int_hex(val)`: Formats an integer to a hex string (without prefix).
*   `string_from_char(byte)`: Converts a single byte to a string.
*   `string_format_float(val, precision)`: Formats a `flt64` to a string with exact precision.

---

<!-- builtins:begin -->

## 2b. The Runtime Floor (bootstrap tier)

The functions `runtime/npkrt.ll` defines and every backend rung can
call — the set the compiler itself is written against until `nlibc` (cycle 0.8)
grows the library tier above it. They are ordinary bare-name builtins: declared in
no module, resolved by the compiler, callable everywhere. Three copies of this
signature set exist by necessity — the runtime defines, the seed declares for
stage 1, `src/backend/ir/ir_runtime.npk` declares for stage 2 — and
`check_runtime_sigs_agree` diffs all three on every harness run.

| Built-in | Signature | Notes | Fails | Pure | Views |
|---|---|---|---|---|---|
| `string_concat` | `(string, string) → string` | The one string operation the compiler is built out of (~1,800 call sites in `src/` at 1.4.2); also comptime-folds. An empty result allocates nothing (DEF-25, 1.5.2i: until then a length-0 result was a real block with cap 0, which its drop never freed). **ABI:** envelope | **never fails** (audited at 1.1.1: the IR body only ever writes error 0 — OOM traps, D-150) | effect | — |
| `int_to_string` | `int64 → string` | Decimal rendering. **ABI:** envelope | **never fails** (audited at 1.1.1: one return, error always 0; OOM traps) | effect | — |
| `string_slice` | `(string, int64:lo, int64:hi) → Result<string>` | Byte-indexed, half-open — **an OWNED COPY** (D-186): a view here made `x = string_slice(x, …)` a silent use-after-free. An empty slice allocates nothing. `string_bytes`/`string_from_bytes` are the explicit view primitives. | `Result` — may fail | effect | — |
| `string_bytes` | `string → fixed uint8[]` | **The string→slice bridge** (D-185, 1.1.12c): the bytes as a borrowed VIEW — same pointer, same length, no copy. The slice is a borrow (D-070), so everything that stops a borrow escaping stops this one. **The view is READ-ONLY, `fixed uint8[]`** (D-348 (ii), D-351; 1.6.1e landing 103): a string's bytes are written by no string operation, so a write through the bridge was a write its invariants never saw — and over a `fixed string` module binding it was a store into a `constant` global, `MachineFault` in safe code (DEF-246). The view goes where a `fixed uint8[]` goes (`write`, a range, a `fixed` slot) and converts to no plain `uint8[]`. **ABI:** inline | **never fails** | pure | 1 |
| `string_from_bytes` | `(wild any->:ptr, int64:len) → string` | **Caller-length** — wraps existing bytes as a view (cap 0); the length is held to `[0, 2^47]` — D-308 §7's CEILING, the x86-64 user address space — by a guard the emitter writes at the call (one unsigned compare, so a negative length is refused too), trapping `OutOfBounds` outside it (1.5.8b step 6c); every other producer of a length gets it from a block the allocator holds at or below the ceiling, or from a source that is. | **never fails** (traps on misuse) | pure | 1 |
| `to_cstring` | `string → Result<cstring>` | An OWNED NUL-terminated copy (D-049, D-328): the result's `cap` is the block's size and the caller's scope exit drops it. | `Result` — may fail | effect | — |
| `read_file` | `cstring → Result<string>` | Whole file. | `Result` — may fail | effect | — |
| `read_stdin` | `() → Result<string>` | Whole stream. | `Result` — may fail | effect | — |
| `environ` | `() → cstring[]` | **The process environment** (D-206, 1.4.8): the `KEY=VALUE` entries as the kernel handed them over at `_start`, measured once beside `argv` by the same boundary code (D-049). D-089 keeps `main`'s signature to `argv` alone — the environment is the other half of the same stack, reached by asking. `npkg` reads `PATH` from it and passes it through to the tools it spawns (`lib/nproc.npk`); nothing else in the language consults the environment. The array is its own page mapping outside the releasable heap and is never freed — `wild_release_all` does not touch it (1.5.1b step 0: it was an internal heap block, and a program that released and then read its argv read unmapped memory); the entries' bytes are the kernel's, on the stack. | **never fails** | effect | — |
| `path_exists` | `cstring → bool` | Never fails: absence is an answer, not an error. | **never fails** (traps on misuse) | effect | — |
| `mono_now` | `() → int64` | `CLOCK_MONOTONIC` nanoseconds since an arbitrary epoch (D-176) — the deadline substrate's one clock. The impossible-failure branch traps (D-061). | **never fails** (traps on misuse) | effect | — |
| `hardware_concurrency` | `() → int64` | **The number of hardware threads the process may run on** (D-181 §4, D-293; 1.5.6b): the popcount of its `sched_getaffinity` mask — what the scheduler will actually give it, which a container or a `taskset` makes smaller than the machine — at least 1 (a failed or empty answer reads as 1) and at most 1024 (the mask the floor asks the kernel for). A pool sizes itself by it instead of by a literal (D-073's table names the prototype's hardcoded `4`). Asked at each call, never cached: an affinity mask can change under a running process. | **never fails** | effect | — |
| `buffer_new` | `int64 → buffer` | **The owning byte cell's constructor** (D-200/TYPE §23, 1.3.7): `n` zeroed bytes with `len == cap == n`; `n <= 0` is the empty non-owning buffer, not an error. The bytes are reached by index -- `b[i]`, a checked `uint8` place -- and by range -- `b[lo...hi]`, a checked `uint8[]` view of them (D-341, landing 128); `.ptr` cast `=>! wild uint8->`, with `#ptr_add<T>` + `<-`, is the access at another width (an uncast `.ptr` under `#ptr_add` is `NITPICK-BORROW-011`) *[corrected at landing 177d2v2's record, 2026-12-21: this row named the uncast `.ptr`]* -- and the cell drops at scope exit exactly as a string does — `cap == 0` is the same ownership bit. Allocation failure traps (D-150). **ABI:** envelope | **never fails** (traps on OOM) | effect | — |
| `channel` | `() → Result<Channel<T, LEVEL, CAP>>` | **The channel constructor** (D-072/D-182): reads its element, lock level and capacity from the ANNOTATION, exactly as `arena_make()` reads its element — the parameters live in the type, so the call takes none. Allocates, so it returns a `Result`. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | may fail (OOM) | effect | — |
| `mutex` | `T:initial → Result<Mutex<T, LEVEL>>` | **The mutex constructor** (D-056, 1.1.11): reads its element and lock level from the ANNOTATION, exactly as `channel()` does. The element moves in if it owns. Allocates the immortal cell, so it returns a `Result`. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | may fail (OOM) | effect | — |
| `rwlock` | `T:initial → Result<RwLock<T, LEVEL>>` | **The reader-writer lock constructor** (D-056, 1.1.11b): as `mutex()`, one writer or many readers. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | may fail (OOM) | effect | — |
| `condvar` | `() → Result<CondVar<LEVEL>>` | **The condition-variable constructor** (D-056, 1.1.11b): no element — it pairs with a `Mutex` at each `timedwait`. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | may fail (OOM) | effect | — |
| `barrier` | `() → Result<Barrier<N, LEVEL>>` | **The barrier constructor** (D-056, 1.1.11b): N arrivals per generation, read from the annotation. **SPECIAL** — typed by a bespoke `type_call` arm. **ABI:** inline | may fail (OOM) | effect | — |
| `suspend_until` | `int64:deadline → NIL` | **The suspension primitive** (D-071, 1.1.8): parks the TASK until an absolute monotonic timepoint and lets the executor run something else. Lowers INLINE — the park request goes to the executor, the state word advances, and the machine returns SUSPENDED — so it is legal only inside an `async` function, and not inside a `defer` body: `NITPICK-TYPE-043` at the call otherwise (1.6.1e step 3, DEF-168/DEF-169 — nothing held it to this sentence before: in a synchronous body it was EMIT-002, and a park inside `defer` trapped the compiler, whose wind-up exit lowered the defer body inside itself). Everything that blocks in the language is built from it, which is what makes "blocking is always task suspension" true rather than aspirational. **ABI:** inline | **never fails** | effect | — |
| `suspend_io` | `(int32:fd, int32:events, int64:deadline) → NIL` | **The I/O suspension primitive** (B-3a, 1.1.12a): registers `(fd, epoll-events)` one-shot in the executor's reactor and parks the task until readiness or the absolute deadline — the caller re-tries its syscall to learn which. Lowers INLINE like `suspend_until`, and is legal where it is: inside an `async` function and not inside `defer` (`NITPICK-TYPE-043` otherwise, 1.6.1e step 3); `io_ready` in the prelude is its `Result`-shaped face. **ABI:** inline | **never fails** | effect | — |
| `io_unwatch` | `int32:fd → NIL` | **Removes a descriptor from the executor's reactor** (B-3a, 1.1.12a): `io_ready` defers it so the registration lives exactly as long as the wait — a one-shot left armed past its frame would fire into freed memory. Removing an unwatched descriptor is a no-op, not an error — so it speaks for no task and is legal in any body, a synchronous one and a `defer` included (where it belongs). **ABI:** inline | **never fails** | effect | — |
| `io_watch` | `(int32:fd, int32:events) → NIL` | **The registration half of `suspend_io`, alone** (1.1.13b): arms `(fd, epoll-events)` one-shot with the CURRENT task as payload and does NOT park — so a task can watch several descriptors and park once, through the one `suspend_io` that follows (the Bridge's dispatch watches ctrl, pidfd and stderr this way). No deadline parameter: a registration carries none — the deadline belongs to the park. Every watched descriptor still owes its `io_unwatch` on every exit, exactly as `io_ready` defers it. `io_ready2` in the prelude is the two-descriptor `Result`-shaped face. Legal only inside an `async` function (`NITPICK-TYPE-043` at the call otherwise, 1.6.1e step 3, DEF-168): the payload is the current task, and called from a synchronous function where no task runs it faulted the machine (`MachineFault`, in safe code). It parks nothing, so a `defer` body may hold it. **ABI:** inline | **never fails** | effect | — |
| `own_fd` | `fd → OwnedFd` | **Takes ownership of a descriptor** (D-185, 1.1.12b): from here the value's scope closes it — the generated drop is the close, which is what IO_REFERENCE §6's "there is no `close` in the surface" lowers to. Move-only like every owner. **ABI:** inline | **never fails** | effect | — |
| `release_fd` | `move OwnedFd → fd` | **The inverse** (D-185): consumes the owner and returns the bare number, so a caller that must observe close's verdict can say `close(release_fd(move o))` — the move defuses the drop, so no double close is spellable. **ABI:** inline | **never fails** | effect | — |
| `chain_depth` | `() → int32` | How many sites the in-flight error's origin chain has passed (D-179, 1.1.6) — the depth keeps counting past the eight the ring keeps. | **never fails** | effect | — |
| `chain_site` | `int32:i → int32` | The i-th kept site id, oldest first; 0 outside the kept range (D-179). | **never fails** | effect | — |
| `site_line` | `int32:site → int32` | The source line a site id names, from the per-program table; 0 for the runtime's reserved site 0 (D-179). **ABI:** inline | **never fails** | effect | — |
| `site_path` | `int32:site → string` | The source path a site id names, a VIEW of the per-program table's constant (`cap` 0: never dropped, never freed -- it answered `cap == len`, an owned claim over a constant that a scope's exit freed, from 1.1.6 until 1.6.1e landing 126, DEF-263); empty for site 0 (D-179). **ABI:** inline | **never fails** | effect | — |
| `write_file` | `(cstring, string) → Result<NIL>` | Whole buffer to a path, replacing what was there — `read_file`'s mirror (0.8.3). A short kernel write is retried; a failed kernel close is a failed write. | `Result` — may fail | effect | — |
| `open` | `(cstring, int64:flags, int64:mode) → Result<fd>` | One openat at AT_FDCWD. Raw kernel words — the floor is the syscall surface (D-051), as `sys` is: the flag FAMILIES (`oflags`, `fmode`; D-044/D-230, 1.4.8) cross to it with the explicit `=> int32` at the call, the one outbound crossing a flag set has, and every caller in the tree spells its families that way. The typed surface is the library's — the prelude's `byte_reader_open`/`byte_writer_create`, `lib/nfs.npk`'s `open_beneath` — and calling this directly is nlibc-tier business. Kept on `int64` deliberately: the signature table is part of the compiler, so a typed row would need a transitional rule and its own snapshot refresh, and it would close nothing `sys` leaves open. | `Result` — may fail | effect | — |
| `close` | `fd → Result<NIL>` | A failed close is reported, never swallowed. | `Result` — may fail | effect | — |
| `read` | `(fd, wild any->:ptr, int64:cap) → Result<int64>` | ONE kernel read; bytes delivered. Zero asked is zero delivered; end-of-input is the error code E_EOF, never a zero in the value channel (D-075). | `Result` — may fail | effect | — |
| `write` | `(fd, wild any->:ptr, int64:len) → Result<int64>` | ONE kernel write; bytes taken, short counts included — the write-all loop is the library's. Replaced 0.8.3's write_raw (D-141). | `Result` — may fail | effect | — |

Error slots across the floor carry the kernel's own negative codes, exactly as
the syscall returned them (ENOENT is −2). Conditions the floor detects itself
reuse that vocabulary — an interior NUL is −22, a slice out of range −34 — and
end-of-input is E_EOF = −4096, the first code past the kernel's error space
(errno stops at 4095), so no collision is possible. Runtime trap codes continue
that region: −4097 DIV_BY_ZERO, −4098 INT_MIN_OVERFLOW, −4099 OUT_OF_BOUNDS
(a slice or array index past the end, D-070), and −4100 TBB_ERR (an ERR value
at a bare comparison or a checked cast out of tbb, D-144) reach `failsafe`
through the runtime's trap route rather than through any Result. Positive codes
belong to programs. The full statements are D-141 and D-142.

## 2c. Comptime-foldable string builtins

The three string names the compiler EVALUATES during `comptime` folding
(`fold_string_builtin`, 0.6.4) — magic by definition, so they stay builtins:

| Built-in | Signature | Notes | Fails | Pure | Views |
|---|---|---|---|---|---|
| `string_equals` | `(string, string) → bool` | Folds at comptime; the runtime provides the body, `npk_string_equals` in `npkrt`. | **never fails** (traps on misuse) | pure | — |
| `string_byte_length` | `string → int64` | Folds at comptime. **ABI:** inline | **never fails** (traps on misuse) | pure | — |
| `string_is_empty` | `string → bool` | Folds at comptime. **ABI:** inline | **never fails** (traps on misuse) | pure | — |

(`string_concat` also folds, and is already floor.)

<!-- builtins:end -->

## 2d. Runtime symbols the emitter calls directly

Not builtins, and deliberately so: no program names them, the resolver admits
none of them, and they have no language signature to state. They are the
symbols the LOWERING reaches for — an arena's element accessors (the `arena<T>`
methods lower to these), the shared arena's, and the controlled `exit` — so the
only fact about them worth recording is their ABI, and `ir_runtime.npk`'s table
needs it for the declare block every emitted module opens with.

<!-- rtsyms:begin -->

| Key | Symbol | Returns | Arguments |
|---|---|---|---|
| `arena_alloc` | `@npk_arena_alloc` | `{ i64, i32 }` | `ptr, i64` |
| `arena_at` | `@npk_arena_at` | `ptr` | `ptr, i64, i64, i32` |
| `arena_free` | `@npk_arena_free` | `i32` | `ptr, i64, i64, i32` |
| `arena_reset` | `@npk_arena_reset` | `void` | `ptr, i64` |
| `arena_destroy` | `@npk_arena_destroy` | `void` | `ptr` |
| `sarena_bump` | `@npk_sarena_bump` | `i64` | `ptr, i64` |
| `sarena_slot` | `@npk_sarena_slot` | `ptr` | `ptr, i64, i64` |
| `sarena_destroy` | `@npk_sarena_destroy` | `void` | `ptr` |
| `exit` | `@npk_exit` | `void` | `i32` |

<!-- rtsyms:end -->

`arena_alloc`'s `{ i64, i32 }` is a `Handle<T>`, NOT a `Result` (0.10.2) — the
two shapes coincide, which is why the wrapped bit is stored rather than sniffed
out of the return text.

---

<!-- builtins:begin -->

## 3. Syscalls

Direct access to operating system syscalls. 

| Built-in | Signature | Description | Fails | Pure | Views |
|---|---|---|---|---|---|
| `sys` | `(int64:NR, ..*int64[]) → Result<int64>` | **SPECIAL** — the only syscall form, and the language's one variadic builtin. Reaches any OS syscall; the kernel's own negative returns land in the error slot (D-141). Beside `=>!` and `wild`, a road no rule checks: its arguments are kernel registers, with no bound and no direction, and nothing on the page but the word `sys` says so (D-048's note, DEF-478). A header's `.ptr` enters uncast unless the header is `fixed`, TYPE-106 (D-287). **ABI:** inline | `Result` — may fail | effect | — |

> ### The contract is CHECKED (D-192, the 1.1 interlude)
>
> The call TYPES as `Result<int64>` — not the bare-builtin unknown — so a
> `?|` default, a `discard`, or a wrong annotation over a `sys` call is
> refused like any other typed `Result`. Every argument must fit a kernel
> register: integer-family at 64 bits or below, a kernel identifier
> (`fd`, `pid`, …), or a pointer (the one place an address becomes a
> number, at the trampoline). The syscall number comes first and at most
> six register arguments follow. An argument whose type the checker cannot
> resolve (a nested bare-builtin call) is refused with "bind it to a typed
> name first". At the trampoline a signed integer sign-extends and an
> unsigned one or a kernel identifier ZERO-extends into its register.

> ### There is one syscall form, not three (D-048)
>
> The original three tiers were a danger ladder along two axes — how many
> syscalls are reachable, and whether the result is wrapped:
>
> | Tier | Reachable | Wrapped |
> |---|---|---|
> | `sys` | curated whitelist | **no** |
> | `sys!!` | everything | yes |
> | `sys!!!` | everything | **no** |
>
> The whitelist was small **because `sys` was unwrapped** — restricting the call
> set compensated for the missing error wrapping. D-001 removed `sys!!!` and made
> everything wrapped, so that justification disappeared, leaving two tiers
> separated only by an arbitrary list of which calls are common enough.
>
> Restricting which syscalls a binary may make is **`--seccomp`**'s job: a
> kernel-enforced allowlist that cannot be bypassed by choosing a different
> spelling in source. Argument-level constraints belong in the **typed API** —
> a typed call has no slot for an arbitrary `ioctl` request code (the example
> this note named, `io_set_nonblocking`, does not exist: `NITPICK-RESOLVE-002`), which is a stronger guarantee than a primitive that rejects one
> at runtime.
>
> `--extra-picky=no-sys` bans direct syscalls in high-level application code, the
> way `no-wild` bans manual memory.
>
> **`asm!!` is spelled `asm`** (D-046) — it is the only assembly form left.
> `!!` no longer exists in the language.
>
> **`sys!!!` is removed** (D-001). The raw tier returned a bare `int64`, bypassing
> `Result<T>` entirely, and permitted an arbitrary expression as the syscall
> number — an unchecked failure in the place it is most likely to be
> catastrophic. Both remaining tiers are `Result`-wrapped, so the rule "every
> function returns `Result<T>` except `main` and `failsafe`" has no exceptions.
> `raw` / `_!` remains the single explicit, greppable bypass.

---

<!-- builtins:end -->

## 4. Compiler Macros

`#` is the **compiler-directive sigil** — it marks something addressed to the
compiler rather than the runtime (D-020). Two syntactic positions, one meaning:

| Form | Purpose |
|---|---|
| `#name<T>(...)` | builtin producing a value |
| `#name(...)` | **macro invocation** (D-046) — replaces `name!(args)` |
| `#[name(...)]` | attribute annotating a declaration |

> **`@` is never a builtin prefix.** `@` is the address-of operator and nothing
> else. Forms such as `@sizeof`, `@typeof`, and `@derive` appear in older
> material and are **wrong** — `@cast<T>(x)` reads as "the address of `cast<T>`
> of x". Rewrite any such usage to the `#name<T>(...)` form.
>
> **Except casting**, which has no builtin form at all: `@cast<T>` and
> `@cast_unchecked<T>` become the operators **`=>`** and **`=>!`** (D-021), not
> `#cast<T>`. A cast is an operation on a value, not a directive to the compiler,
> so it does not belong under `#`.

<!-- builtins:begin -->
| Macro | Return | Description |
|---|---|---|
| `#size_of<T>` | `int64` | Returns the size in bytes of the type `T` at compile time. |
| `#wild_ptr<T>(addr)` | `wild T->` | Constructs a pointer from an integer address. **Legal only in `wild` context** — the single suspension of the general prohibition on integer→pointer casting (D-019). Exists because the allocator must turn an `mmap` result into a `wild int8->`. |
| `#wild_slice<T>(ptr, len)` | `T[]` | **Caller-length** — constructs a slice from a raw pointer and an element count. **Views: 1** — the slice is a VIEW of whatever its pointer reaches (D-341, landing 128): over a managed header's `.ptr` (`#wild_slice<uint8>(x.ptr =>! wild uint8->, n)`, the written cast since 1.6.1e landing 177c, DEF-423's W3) it is rooted at `x` exactly as `string_from_bytes(x.ptr, n)` is -- `x` is frozen while the view lives (D-325: an assignment over it, a `move` out of it, `@x` handed to a writer are `NITPICK-BORROW-015`), a view of a LOCAL's bytes cannot leave its frame (`NITPICK-BORROW-001` at the `pass`), and one taken through a pointer parameter travels up and freezes the caller's; over a bare `wild` pointer it views the pointee and freezes nothing of the frame, as before. The count, any integer by the checker, is widened by its sign and held to `[0, 2^47]` — D-308 §7's CEILING — by a guard the emitter writes at the call, trapping `OutOfBounds` outside it (1.5.8b step 6c; DEF-87: a narrow variable count reached `llc` as a type error until then). ~~Legal only in `wild` context (D-070)~~ — STRUCK by D-315 (2026-09-23): nothing ever enforced or defined it; the `#wild_` spelling is the acknowledgement, TYPE-061 keeps it out of `pure` bodies, and the ceiling bounds the length. Deliberately parallel to `#wild_ptr` — an extent the compiler cannot verify is exactly as privileged as an address it cannot verify. This is how a slice is laid over memory the type system did not allocate — a `sys`-returned mapping, a `wild` region — now that nothing address-shaped crosses an `extern` boundary at all (D-149). |
| `#ptr_add<T>(ptr, offset)` | `wild T->` | Pointer arithmetic — the ONLY form (D-033). `offset` is in **ELEMENTS of T** (D-187): it lowers to `getelementptr T`, so `#ptr_add<int64>(p, 1)` advances eight bytes; byte arithmetic is `T = int8`. ~~**Legal only in `wild` context** — pointer arithmetic is the manual regime's, like `#wild_ptr`.~~ *(STRUCK 2026-10-17 at landing 128 (D-341's plan, question (d)), as D-315 struck the twin sentence on `#wild_slice`: it was never the code's rule -- no context rule exists or existed, TYPE_REFERENCE §23's own example dereferences the result in a plain body, and thirty-one sites of the three trees spell it so (`lib/ntensor.npk`, nitpick-time's host, nitpick-regex) -- and the fuzz corpus's `bi0419b`, which expected the refusal the sentence promised, is overturned by the correction. What IS the manual regime's is the RESULT, enforced 2026-10-16, D-361, 1.6.1e landing 121 -- the user's approval of 07:42:02 -- at the result's DESTINATION: the result is of wild provenance, so it enters a plain pointer slot (a binding, a parameter, a field, a return) only through the explicit crossing `… =>! T->`, `NITPICK-TYPE-097` otherwise, with a sentence naming this builtin; dereferenced in place (`<-(#ptr_add<T>(p, k))`), handed to a `wild` slot or cast `=>! wild`, it needs no cast -- the in-place dereference IS the manual regime's read, and a named wild binding before it would be the same operation spelled twice.)* |
| `#sqrt(x)` | *(operand's type)* | The square-root INSTRUCTION (D-200, 1.3.7): `flt32`/`flt64` only, by refusal — it lowers to `llvm.sqrt.f32`/`f64`, which codegens to the machine instruction (`sqrtss`/`sqrtsd`), never a libcall. IEEE semantics: a negative operand yields NaN, no error channel. Exposed as a `#` form because it is a compiler-lowered instruction, not a library function — the same line `#ptr_add` sits on. |
| `#unreachable()` | *(any)* | Marks a point the program can never reach — the arm of a `pick` a stricter analysis has already excluded (D-061, the replacement for the removed `(!)`). It **traps** through D-142's route (`UNREACHABLE`, −4102) if control ever reaches it, so a wrong exclusion is a controlled stop, not undefined behaviour. Takes no arguments; as an expression it has whatever type its position expects, because it produces no value. |
<!-- builtins:end -->

---

## 5. Inline Assembly

**Not built.** D-046 named an inline-assembly form for `x86_64` and `aarch64`;
none exists today: `asm<T>(…)` does not parse (`NITPICK-PARSE-002`). The table
and example below are the design, not a working form.

| Built-in | Return | Description |
|---|---|---|
| `asm<T>(arch, code, constraints, args)` | `Result<T>` | Executes assembly and wraps the output in `Result<T>`. Negative integer returns are implicitly treated as errors. |

> **`asm!!!` is removed** (D-001), for the same reason as `sys!!!` — raw inline
> assembly returning an unwrapped value is precisely where an unchecked failure
> is most dangerous. The surviving form is spelled **`asm`** (D-046).

**Example (the design — refused today, `NITPICK-PARSE-002`):**
```nitpick
// Executing x86_64 assembly, returning a Result<int32>
Result<int32>:val = asm<int32>(
    "x86_64", 
    "mov %1, %0\nadd $1, %0", 
    "=r,r", 
    input_var
);
```
