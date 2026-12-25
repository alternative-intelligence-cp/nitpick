# Nitpick Traits, Generics, and Dispatch

Adopted from `FORMAL_DRAFT/13_traits_and_generics.md` with corrections applied for
D-001…D-031. Chapter 06's overlapping trait and generic material is superseded —
see `GRAMMAR_ADOPTION_CONFLICTS.md` Part F for why chapter 13's forms won.

---

## 1. Philosophy

Nitpick uses strict **composition over inheritance**. Classical class-based
inheritance is rejected outright in favour of interface definitions (traits) and
isolated data structures (structs). This avoids the brittle base-class problem
and keeps memory layouts predictable.

Because there is no inheritance, an AST-style class hierarchy is expressed as
**tagged enums over composable structs** rather than base/derived nodes.

## 2. Traits and Implementations

```nitpick
trait:Serializable = {
    func:to_bytes = buffer(Self:self);
};

struct:Message = {
    int32:id;
};

impl:Message:Serializable = {
    func:to_bytes = buffer(Message:self) {
        pass result;
    };
};
```

`Self` denotes the implementing type inside a `trait` or `impl` body, and is
invalid anywhere else.

> Chapter 06 §6.5–6.6 spells these `trait:Reader { … };` (no `=`) and
> `impl Reader for FileStream { … }` (space-separated). Both are **struck** — they
> are the only declarations in the language that would not follow the
> `keyword:name = value;` house form (D-030).
>
> Chapter 13's own `impl:Trait:for:Type` is also superseded. **`impl` takes no
> connector, and the type comes first** (D-031):
>
> ```ebnf
> ImplDeclaration ::= "impl" ":" TypeOrParam (":" TraitName)? "=" "{" ImplBody "}" ";"
> ```
>
> Slot 1 is always the type being implemented on, in every form. `for` was
> dropped because it already means "iterate over"; no replacement keyword was
> added because a connector carries no information that position does not already
> carry.

An impl's method must have the signature the trait declares — **including the
contract** (D-163, checked since 1.1.0): an impl may not drop a trait method's
`never fails` (`NITPICK-TYPE-041`), because a caller dispatching through the
trait relies on the trait's promise. The reverse is fine — an impl may be
`never fails` where its trait is not, and the guarantee is then visible on the
concrete receiver only. `#[derive]`-generated impls carry whatever the trait
declares. **And including each parameter's OWNERSHIP** (DEF-116, 1.6.1 step 0c):
an impl's parameter is `move` exactly where the trait's is, in both directions
(`NITPICK-TYPE-014`, naming the parameter and the direction), because `move
T:p` is a consuming parameter (D-183) and the caller spends its argument where
the TRAIT's declaration says `move` — a call through a bound or a `dyn` reads
nothing else. An impl that adds `move` to a lent parameter frees what the caller
still owns (a double free at the caller's drop); one that lends a parameter its
trait consumes leaks what the caller spent. **And a slice parameter's RIGHTS**
(D-348 (ii), D-350; 1.6.1e landing 103): `fixed T[]` is a type, so an impl's slice
parameter is `fixed` exactly where the trait's is and plain where the trait's is
plain -- the signatures differ by type otherwise (`NITPICK-TYPE-014`, the sentence
naming the slice) -- because a caller through a bound hands a read-only view where
the trait says `fixed T[]`, and an impl that dropped the word wrote the caller's
bytes (DEF-246's sixth face). The function type carries no
`move`, so the two declarations are compared, parameter by parameter.

### 2.1 Default Methods

A trait may supply a default body. Impls that omit the method inherit it; any impl
may override.

```nitpick
trait:Describable = {
    func:name     = string(Self:self);            // required
    func:describe = string(Self:self) {           // default
        pass("an object");
    };
};
```

> *[2026-11-03, 1.6.1e landing 177d2, DEF-490:]* **A default body holds no `wild` word.** `Self` in a default body is a type parameter, and the page doesn't show what it is. A member of a `trait` with a body may not hold `wild`, `=>!` or a `#` form that reads storage, a macro call included (`#size_of`, `#sqrt` and `#unreachable` aren't that): `NITPICK-TYPE-112` at the member, even for `=>!` over two integers, the mark being the one a generic's question reads. An argument mentioning an unbound `Self`, at a generic with the word or the view mark, is `NITPICK-TYPE-107`, whether the member is a call in a default body or a bodyless signature. The road for both: declare the method without a body here and write it in each impl, or give each type its own method, where the type is on the page. A signature saying `Self[]`, `Box<Self>` or `Self[2]` can't be written in an impl (TYPE-014, DEF-493), so a type's own method is the road there.

### 2.2 Supertraits

A trait may require that implementing types also satisfy other traits. Multiple
requirements combine with `&` (D-029).

```nitpick
trait:Ordered = Equatable & {
    func:compare = int32(Self:a, Self:b);
};
```

Requirements are enforced **transitively**: if `C` requires `B` and `B` requires
`A`, implementing `C` requires implementations of both.

### 2.3 Associated Types (`assoc`)

A trait may declare an associated type; an impl binds it to a concrete type.
The prelude's `Iterator` declares one (a program can't declare its own
`Iterator`: `NITPICK-RESOLVE-001`), and `next` takes the iterator by pointer,
since it moves the position, and gives `NIL` at the end:

```nitpick
trait:Iterator = {                     // the prelude's
    assoc:Item;
    func:next = Item?(Self->:self);
};

struct:Range = { int32:current; int32:stop; };

impl:Range:Iterator = {
    assoc:Item = int32;
    func:next  = int32?(Range->:self) {
        if (self.current >= self.stop) { pass NIL; }
        int32:v = self.current;
        self.current += 1i32;
        pass v;
    };
};
```

Associated types may carry defaults — `assoc:Error = string;` — inherited by any
impl that omits the binding.

> The keyword is **`assoc`**, not `Type` (D-028). `Type` used to declare a namespace
> (`FORMAL_DRAFT` 02 §2.7.4) and cannot also mean "associated type" inside a trait
> body — that is a construct changing meaning by context, and it made
> `Type:Foo = { … };` genuinely ambiguous between an associated type bound to an
> anonymous struct and a nested namespace. **D-088 has since removed the namespace
> construct outright** — `mod` already did that job and can additionally name a
> file — so `Type` is not a keyword at all any more.

### 2.4 Inherent Impls

Methods may attach to a type with no trait involved:

```nitpick
impl:Point = {
    func:magnitude = flt64(Point:self) {
        pass(flt64_sqrt(flt64(self.x * self.x + self.y * self.y)));
    };
};
```

Inherent methods dispatch **statically via UFCS** — `p.magnitude()` resolves to
`Point_magnitude(p)`. This is an independent confirmation that UFCS is part of the
language (D-006).

**A trait name is a namespace, so a method may be called qualified** (D-172):
`Ta.tag(p)` is `p.tag()` with the trait said out loud — it resolves `tag` in
`Ta` for `p`'s type, passes `p` as the receiver, and is refused by name when
`p`'s type does not implement `Ta`. This is how a call disambiguates when two
traits a type implements declare one name (`p.tag()` alone cannot choose, D-102),
and it reaches a method on a generic receiver through the receiver's bound. No
new syntax — a trait name in expression position takes members the way an enum or
a module does.

> **2026-10-18 (DEF-255, landing 131): the bound and pointer forms reach.** `Src.step(f)` with `F->:f` under
> `F: Src`, `Src.val(f)` with `F:f` under the bound and `Src.step(c)` with a concrete `Count->:c` were each
> NITPICK-TYPE-019 until landing 131: the call matched the receiver's type as written against the impls' targets.
> The receiver peels one pointer level as `.` does (a pointer to a pointer is TYPE-007: write `<-`), a generic
> parameter is answered from its bounds by the trait the call NAMES (so `Src.val(f)` chooses among two bounds that
> supply `val`), `Self` in a trait's own body from that trait, an `async` method is called under `await` or spawned
> with `drop` (TYPE-043, as `r.run()` is), and a call on a concrete family instance records the instance, as
> `bx.val()` does. The awaited form `await Trait.m(x)` is not reached yet (DEF-267): write `await x.m()`.

> **2026-10-18 (DEF-267, landing 137): the awaited and spawned forms reach.** `await Work.run(j)` was NITPICK-TYPE-007
> "`Work` is a trait, not a value" (the await typer probed the operand, the trait's name, as a value) and
> `drop Work.poke(j)` passed the checker and died in the emitter as EMIT-002; both reach now, a pointer receiver, a
> bound's parameter, `Self` in a trait's default and an inherited default alike, the receiver being argument 0.

> **A GENERIC subject has inherent impls now (D-171, 1.0.9b).**
> `impl:<T>:List<T> = { … }` names its target and is read as an inherent family
> impl — its methods are templates over the impl's `T`, one specialization per
> instance. An inherent family method may take its receiver **by pointer**
> (`List<T>->:self`), so a generic struct's methods can mutate it: `l.push(v)`
> beside the free `list_push(@l, v)`. (A *trait* method's by-pointer receiver is
> D-166's `Self->`, a separate question.) This was **T-7** — the segment rule
> could not tell `impl:<T>:List<T>` from a blanket impl of a trait named
> `List<T>`; D-171 settles it by making every impl name its target,
> `impl:<params>:Target(:Trait)?`.

### 2.5 Derive Attributes

```nitpick
#[derive(PartialOrd, ToString, Eq, Hash, Clone, Debug, Ord)]
struct:Config = {
    int32:priority;
    string:name;
};
```

Supported, and there are **eight** (D-123; `Copy` since D-327, 1.6.1c): `PartialOrd`,
`ToString`, `Eq`, `Hash`, `Clone`, `Debug`, `Ord`, `Copy`.

`Ord` compares **in declaration order**, so reordering a struct's fields is a
semantic change. `Hash` combines with **FNV-1a** — specified rather than left to
the implementation, because a derived hash that varies between builds is not
something a verified compiler can have. Real cryptography is `ncrypto`, a
separately audited artifact; this is a hash for a map.

A refusal **names the field that blocks it**, not the type.

**`Copy` is a MARKER** (D-327, 1.6.1c): no method. Deriving it writes
`impl:<T: Copy…>:Name<…>:Copy = { };` with `: Copy` on exactly the parameters a
member mentions, and the CHECKER judges every impl of `Copy`, derived or
hand-written, the same way — `NITPICK-TYPE-087` where a copy would be a second
owner: the target drops (a `string`, a `List`, a `dyn`, an owning struct or
enum), a named member does not implement `Copy` (`Point` chose not to be), or a
bare `T` member has no `: Copy` bound; a pointer, a `simd`, a slice, a function
value, a `cstring` or `any` member passes by kind, since none owns. An array or an
`Optional` holds its element by value, so where a parameter is in it the element
answers, at any depth: `T[2]` and `T?` need `T: Copy` as a bare `T` does
(DEF-447). The derive refuses at the declaration what no copy can be
written for — a `string`, an owning or erased spelling — naming the member
(`DERIVE-006`). The prelude implements `Copy` for every scalar in its generated
region and, by hand, for `Ordering`, `Duration`, `Whence`, `Fcmd`, `Advice`,
`LineEnding` and its numeric cores. A `Copy` type still clones, by returning
itself; no `never fails` clone exists for an owning type, since an allocation
can fail. What the marker BUYS is in §3.1: the bound `T: Copy` licenses a plain
copy of a `T`, and `list_get` reads a `List<T: Copy>` out by value.

**On a generic subject, derive writes the family form** (D-161, as corrected at
1.0.4c). `#[derive(Eq)]` on `struct:Box<T>` synthesizes `impl:<T>:Box<T>:Eq` —
what a person would write — rather than the bare `impl:Box:Eq`, which was
neither valid nor reportable against source the author could see.

**A derived body reaches every member through the trait it is deriving, and a
generic subject's derive carries that trait as a bound** (D-258, 1.5.2b; this
ended D-161's no-bound story and D-250's operator form for builtins). A builtin
scalar member is reached through the PRELUDE's impl (D-257: the prelude
implements the eight for every scalar it can name, as a generated region —
`raw`, the region's bodies being `never fails`), a named type or a parameter
through its own (`relay`), a `string` field through the prelude's four, a
`simd` by `.any()` under `Eq` and by copy under `Clone`, a pointer by address
under `Eq` and by copy under `Clone`. The head is `impl:<A: Eq, B>:Pair<A,
B>:Eq` — `: Eq` on exactly the parameters a member the body reaches mentions (a
named member's arguments are walked into; a pointer, a `simd`, an array or a
builtin stops the walk), so `Tagged<T> = { int32:id; }` derives `Eq` for every
`T`, and an enum's tag-only `Hash` and name-only `ToString`/`Debug` carry no
bound at all. The subject's own bounds are not copied: its instantiation
checks them. The bound is enforced where the impl is USED (D-256, §3.2):
`Box<Point>` is a fine type under `#[derive(Ord)]` until something calls `cmp`,
and then `Point: Ord` is asked at the call — refused naming the derive, the
parameter and the bound (TYPE-017). `Clone` is member-wise (`pass Box{ v: relay
self.v.clone() }`, the bare literal), so `Box<string>.clone()` owns a second
body; `Debug` reaches a member through its `debug`; `ToString` through
interpolation, which IS the member's `to_string`.

> The old story — "what a derived body asks of `T` is what the operators ask"
> — ended with the measurements in `meta/roadmap/done/1.5/1.5.2b.md` §4: the checker
> admitted `!=` on an opaque `T` and the emitter met it at `Box<Point>`
> (EMIT-002), a derived `partial_cmp` over a float answered `Equal` for `nan`,
> and a derived `Clone` over `Box<string>` aliased one body under two headers,
> freed twice.

### What each one is

The eight are declared in the **prelude** (D-132; `Copy` since D-327) — `src/prelude/prelude.npk`,
ordinary Nitpick that every module has bound into it the way `use "prelude.npk".*`
would bind it. They are not magic; they are an import nobody has to write, and a
program may not declare a name the prelude declares — at module scope, as an
associated type, or as a generic parameter (D-239, 1.4.8c: the nearer binding
would otherwise take the name over inside its own scope in silence), and the
compiler's own `Error` type (D-179) is protected the same way at every
declaration kind.

**And the prelude IMPLEMENTS them for every scalar it can name** (D-257,
1.5.2b): a generated region of `prelude.npk` (`scalar-impls:begin/end`, written
by `bootstrap/generator/gen_tables.py` from LEXICAL_REFERENCE's BuiltinType
production and held current by `--check` on every full run) gives every integer
width, the characters, `tfp`, the ternary family, `frac`, the floats, `tbb`,
`bool`, the kernel identifiers, the flag families, the four `complex`
instances and `dim256` over every distinct unit vector their `Eq`, their
`Clone`, the two orders where the kind is ordered (a float has `PartialOrd`
only, answering `NIL` for `nan` — the one place that answer lives), `Debug`
wherever a `ToString` row exists, and `Hash` for the mechanical rest of the
ladder (the value truncated to 64 bits; never the floats, `tfp`, `frac` or
`complex`); `string` has `Eq`, `Ord` (byte-lexicographic, the shorter prefix
`Less`), `PartialOrd`, `Clone` and `Hash` by hand. A twisted scalar's
`eq`/`cmp` trap on ERR as the operator does (D-008 §5). A program's own impl
of a pair the prelude covers was TYPE-013 with a note at the prelude's row, and
a pair it does not cover (`impl:bool:Ord`) was admitted, until D-359 (landing
124): an impl names at least one type or trait declared in its own manifest's
tree, so both are `NITPICK-TYPE-099` at the impl now — the orphan rule, §4.1b. The tier scalars' own method sets (`tfp`'s
`floor`/`trunc`, the ternary digits, `complex`'s five, `simd`'s five) come
first and the impl table second — a struct's inherent-then-trait order; until
1.5.2b those intercepts refused every other name, in the checker and in the
emitter, so an impl on a tier scalar could exist and never be called.

| Trait | Method |
|---|---|
| `Eq` | `func:eq = bool(Self:self, Self:other);` |
| `Ord` | `func:cmp = Ordering(Self:self, Self:other);` |
| `PartialOrd` | `func:partial_cmp = Ordering?(Self:self, Self:other);` |
| `Clone` | `func:clone = Self(Self:self);` |
| `Hash` | `func:hash = uint64(Self:self);` |
| `ToString` | `func:to_string = string(Self:self);` |
| `Debug` | `func:debug = string(Self:self);` |

`Ordering` is a prelude enum — `Less`, `Equal`, `Greater`. An ordering is **not an
integer**: the prototype returned `int32` meaning less, equal or greater by sign,
which is three meanings in one number and the shape D-036 rejects for `bool` and
`char`.

**`PartialOrd` is not a second spelling of `Ord`.** It answers a different question,
and floats make it a real one: they are IEEE 754 with `nan` and no trap
(`OP_REFERENCE` §4), so two `flt64`s genuinely may not compare and a total `cmp`
over one would have to lie.

### What is generated today, and what is refused

All eight derivable traits generate for a struct and for an enum (D-123, D-250,
D-258; `Copy`, the eighth, is D-327's marker and is described below): a
struct's derives read its fields; an enum's `Eq`, `Ord`, `PartialOrd` and
`Clone` compare or rebuild the payloads of equal tags through a lending `pick`
per variant (the tag first, in declaration order) whose bindings are VIEWS of
the payloads in place (D-266, 1.5.2h), the comparison and the clone taking
their operands by value — the lend — so a `string` payload and a bare `T`
payload derive the seven that have bodies, `enum:Opt<T> = { Some(T); None; }` included; its
`Hash` is the tag's and its `ToString`/`Debug` the variant's name. (From D-250
to D-266 a lending binding was a COPY, and the four that bind refused a
`string` or a `T` payload as DERIVE-006 — the second owner the checker refuses
in hand-written code; D-264 had narrowed D-261 to the three that bind
nothing.) What refuses, by name
at the user's declaration:

- **DERIVE-005** — a `simd` field under anything but `Eq` (which collapses the
  lane verdicts with `.any()`) and `Clone` (a copy): an order over a vector has
  no scalar verdict, a hash and a rendering have no impls to call (D-194).
- **DERIVE-006** — a member no derived body can be written for (D-258): an
  owning or erased builtin (`dyn`, `List<…>`, `OwnedFd`, an arena, a sync
  primitive, a `Channel`, an `Optional`, a `Result`, `any`, a
  function type, `complex` over a parameter), and a `buffer` under anything but
  `Clone` (a `buffer` member derives `Clone` through the prelude's
  `impl:buffer:Clone`, as a `string` field does: DEF-921, D-258 as amended by
  the author's decision of 2026-12-08), and a `cstring` likewise under anything
  but `Clone` (a `cstring` member derives `Clone` through the prelude's
  `impl:cstring:Clone`: D-385, the author's decision of 2026-12-09); a `string` PAYLOAD under the four
  that bind it (a `pick` cannot bind an owning payload without consuming it —
  D-216's is the only binding form; a `string` FIELD derives through the
  prelude's impls); a pointer under anything but `Eq`, `Clone` and `Copy`
  (identity and nothing else: it compares and copies by address); an array
  under anything but `Clone` and `Copy` over scalar elements; a `string` member
  under `Copy` (it owns its bytes: it clones, it does not copy). The message
  names the member, its spelling, the reason, and what a hand-written impl
  decides.

`Copy` (D-327, 1.6.1c) is a MARKER: the derive generates an impl with an empty
body whose head carries `: Copy` on exactly the type parameters a member
mentions, and the checker judges it as it judges a hand-written one
(`NITPICK-TYPE-087` where a member is not `Copy`). A scalar, a pointer, a
`simd` value, an array of scalars and a named type that is itself `Copy` are
copyable members — each copies bit for bit and makes no second owner; a
`string`, an owning or erased builtin and an array of anything else are refused
at the declaration (DERIVE-006, above). (Until landing 89 this section said
"all seven" and its DERIVE-006 list had no `Copy` — the library seat's
documentation note, measured: `#[derive(Copy)]` over an `int64->` member and
over an `int64[4]` member compiles and runs.)

What only the checker can know — a named type that lacks the trait, a builtin
the prelude has no impl for under it (`bool` under `Ord`, a float under `Ord`, a
`tfp` under `Hash`) — is the checker's own verdict, RE-HOMED to the derive's
declaration with the derive and the member named (D-259): "in the `Ord` that
`#[derive(Ord)]` generates for `Flags` (at the field `lit`): `bool` has no
method `cmp`". No diagnostic ever points into a `<derived-N>` file, and both
runners fail a unit that reports one (BUILD_REFERENCE §7.1).

> Until 1.0.9d this section listed `Ord`/`PartialOrd` on an enum and `Hash` as
> refused; both have generated since (D-123), and the text stood stale until
> 1.5.2b's doc pass.

> **`Default` and `Display` were listed here and are removed (D-123).**
>
> **`Default`** would have the compiler choose values that carry meaning, and
> several obvious choices are false in this language: `fd` zero is *stdin*, not "no
> descriptor" (D-042); `tbb32` zero claims "no error"; a pointer zero is `NULL`. It
> reintroduces through an explicit door exactly what D-010 removed — a value
> appearing that nobody chose. If a type wants a default, someone writes one.
>
> **`Display`** was a second name for `ToString`'s job. Both would generate a
> function returning `string`, since D-053 moved formatting to `&{ }`
> interpolation, and two spellings for one thing is the cost the blueprint
> philosophy exists to avoid.

> Chapter 13 writes this `@derive(…)`. **Wrong** — `@` is address-of and nothing
> else, so `@derive` reads as "the address of derive". `derive` annotates a
> declaration, so it takes the attribute form `#[…]` (D-020).

### 2.6 Blanket Impls

A blanket impl implements a trait for every type satisfying a bound:

```nitpick
impl:<T: Printable>:T:Loggable = {
    func:log_str = string(T:self) { pass("[LOG]"); };
};
```

The target is the bare parameter `T` (D-171): a blanket impl names it where a
concrete impl names a type. `T` is substituted with each concrete type
implementing `Printable`. **Concrete
impls take priority** over blanket-generated ones — expressed as the *order* the
method lookup asks its question, so there is never a moment at which two
candidates exist and something has to choose (D-111).

Three rules complete the form, all D-111:

- **At most one blanket impl per trait.** The language has no negative bounds, so
  nothing stops a type satisfying two different bounds — `impl:<T: A>:T:Loggable`
  and `impl:<T: B>:T:Loggable` genuinely overlap, and with no specialization
  (D-064 §7) there is no rule to choose by. Both are named in the diagnostic. A
  blanket impl beside a *concrete* one is not a conflict: overlapping is the point.
- **A blanket impl must name a trait.** `impl:<T: Bound>:T = { … };` names its
  target but no trait, and would add methods to every type satisfying a bound —
  methods on types the writer does not own; it is refused for that.
- **A blanket impl does not apply to itself.** Otherwise
  `impl:<T: Loggable>:T:Loggable` would be true of everything by circular reasoning.

`Self` inside the block is the parameter, and the block is checked for
completeness, supertraits and duplicate names exactly as a concrete impl is.

> Chapter 13 spells this `impl:Loggable:for:T:where:Printable = { … };`, making
> `where` a colon-separated path segment — a second, unrelated syntactic role for
> a keyword that otherwise guards `pick` arms as a parenthesized expression. The
> bound form above applies the same `<T: Bound>` rule used everywhere else
> (D-030), and the type-first ordering of D-031.

### 2.7 Data Hiding and Opaque Types

Struct fields follow module visibility — private by default, exported with `pub`.
That is the mechanism for hiding a representation written in Nitpick.

`opaque` is a **different thing and is not a second way to do it**: it declares a
type whose representation belongs to a DRIVER, and it is legal **only inside an
`extern` block** (D-066, as narrowed by D-149) — a typed wire handle the Bridge
round-trips by value, minted and honoured on the driver's side of the process
boundary.

> **Note (2026-10-09, 1.6.1e landing 113 — DEF-236 (e)):** one at module level is
> `NITPICK-RESOLVE-014` at the declaration now; it was accepted in silence (the
> parser never restricts, D-085, and the loader's refusal had never been written).
> Inside a block the wire-handle tier is still the reserved one (EXTERN-001,
> D-190), so no program declares an `opaque struct` today.

```nitpick
extern:"storage_driver" = {
    opaque struct:DbHandle;
    func:db_open = DbHandle(int8[]:path);
    func:db_rows = int64(DbHandle:h);
}
```

**Opaque values have no value semantics** — they cannot be copied, because a copy
would have to know the size, which is exactly what the type withholds:

```nitpick
Handle:h  = handle_create();     // initialization from a call — fine
Handle:h2 = h;                   // rejected — OPAQUE-COPY-001
```

Passing borrows (D-004); transferring ownership is `move(h)` (D-065), for which an
opaque handle is the canonical case.

> The standalone `opaque:DatabaseHandle;` form previously shown here is **struck**
> (conflict 49, D-066). It has zero occurrences in the prototype, while
> `opaque struct:` has its own test directory, a negative test, and a K-semantics
> `loadStructs` rule.

---

## 3. Generics

Zero-cost generic programming via **monomorphization**. Type parameters are
declared in angle brackets **after** the name.

```nitpick
struct:Container<T> = {
    T:value;
};

func:extract_value<T> = T(move Container<T>:c) {
    pass move(c.value);
};
```

A bare `T` is move-only (§3.1), so the function takes the container by `move`
and moves the value out.

A generic struct's literal names the struct alone, and the binding's type gives
`T`. Type arguments on the literal (`Container<int32>{value: 5i32}`) are
`NITPICK-PARSE-002`:

```nitpick
Container<int32>:c = Container{value: 5i32};
```

### 3.1 Bounds

Bounds attach with `:` inside the brackets; multiple bounds combine with `&`
(D-029).

```nitpick
func:process<T: Renderable & Serializable> = NIL(T:item) {
    item.render();
};
```

> Chapter 06 §6.3 places parameters **before** the name — `func<T: …>:process` —
> which no other declaration in the language does. Struck (D-030). Chapter 13
> never shows a bounded generic at all, so the form above is written rather than
> adopted.

**A bound licenses what the body may do with a `T`** (D-064), and one bound
licenses a COPY (D-327, 1.6.1c): under `T: Copy` a plain copy of a `T` is a copy —
`T:x = (<-l)[i];`, no `move`, no `.clone()` — where a bare `T` is move-only
(D-264, `NITPICK-TYPE-046`). The prelude's `list_get<T: Copy>(l, i)` reads a
`List<T>` element out by value, `never fails`, the index checked as `l[i]`'s is;
a `List<string>` handed to it is `NITPICK-TYPE-017` at the call, naming `Copy`.
`Self` in a trait's default body is not licensed (a later question).

### 3.1.1 Value parameters

Parameters may carry a compile-time **value** as well as a type, marked
`comptime` (D-064). D-056's lock levels are the motivating case.

> **RESERVED (D-353, 2026-10-15; 1.6.1e landing 117).** A user-declared value
> parameter — `struct:Lock<T, comptime int32:LEVEL>`, `func:scale<comptime
> int32:K>` — parses and is refused at the parameter's declaration, once, by
> `NITPICK-TYPE-095`; its uses say nothing more (D-240), so the four D-109 rules
> below are the live form's and stand here for the day it is designed. The
> compiler accepted the form and the emitter stopped on a call of it with
> EMIT-002 (it monomorphises by type argument alone, D-191; DEF-236 (a), the
> fuzzer's `as0062`). D-056's lock levels never needed it: `Mutex<T, LEVEL>`,
> `RwLock<T, LEVEL>`, `CondVar<LEVEL>`, `Barrier<N, LEVEL>` and
> `Channel<T, LEVEL, CAP>` are compiler-known and take their constants through
> their own gate (D-072), as a `simd` lane count and an array size do. A
> compile-time value a program needs is a `fixed` module binding or a macro
> parameter (MACRO_REFERENCE §4). The dedicated code is what lets D-336's frozen
> corpus record the form RESERVED (D-354). No file of the tree, the libraries or
> the applications declared one (measured 2026-10-15).

```nitpick
struct:Mutex<T, comptime int32:LEVEL> = { … };

Mutex<Config, 2>:cfg_lock;          // use site supplies type and value
```

> `comptime` is required rather than a bare `int32:LEVEL` because `<T: Renderable>`
> and `<int32:LEVEL>` would otherwise put the newly introduced name on opposite
> sides of the same colon — unreadable without already knowing whether the other
> identifier is a trait or a type.

Four rules govern the argument, all D-109:

- **A value argument stops below the binary operators.** Inside `<…>` a `>`
  *closes the list*, so a comparison must be parenthesized: `Mutex<Config, (A > B)>`.
  A literal, a name, or a unary expression needs no parentheses.
- **An identifier is parsed as a type.** `Mutex<Config, LEVEL>` cannot be told
  apart at the parser, so which kind it means is decided where the parameter list
  is known — and supplying the wrong kind says *which kind was wanted*.
- **Only an integer literal is constant at this rung.** The same rule and the same
  sentence `int32[N]` uses; general constant folding is `comptime`'s, in cycle 0.6.
- **An unsuffixed literal takes the parameter's declared type; a suffixed one must
  already be it.** `Mutex<Config, 2i64>` against `comptime int32:LEVEL` is a
  mismatch somebody wrote, not a width to be adjusted — there is no implicit
  widening anywhere else either.

Two values are two arguments and therefore two types: `Mutex<T, 2>` and
`Mutex<T, 3>` are different lock levels, which is what D-056 exists to keep apart.

### 3.2 Checking happens at the definition

> **A bare type parameter is move-only in the body that names it (D-264,
> 1.5.2f).** A generic body is checked once for every type it will be
> instantiated at, some of which own storage, so the move-only rule (D-183,
> TYPE-046) treats a `T` — and `Self` in a trait's default body — as owning: a
> copy of a `T` place is spelled `move(...)`, a plain copy at a scalar, or
> `.clone()` under a `Clone` bound, the same at every instantiation. A by-value
> `T:v` parameter stored into an element, a field, a payload or a channel is
> the second owner the rule exists to refuse; the spelling is `move T:v` and
> `move(v)`. Until 1.5.2f the rule asked what drops, which nothing knows of an
> unsubstituted `T`, and `T:x = s[i]` at an owning `T` compiled into two owners
> of one heap body (the library workbench's O-N19).

**A generic body is type-checked once**, treating each parameter as an opaque type
satisfying exactly its declared bounds and nothing else. Instantiation checks only
that the concrete arguments satisfy those bounds; the body is not re-checked
(D-064).

The consequence to know: **a body may not use any capability its bounds do not
declare.** There is no duck typing. That restriction is what makes the body
checkable once rather than once per instantiation — which matters directly,
because the evidence campaign (D-233) analyses the emitted IR — monomorphized
output — and a body correct for the instantiations that happen to exist may
still be wrong in general.

Three rules follow, all D-107:

- **A bound set is transitively closed.** `T: Ordered` where `Ordered = Equatable
  & { … }` guarantees `Equatable`, because §2.2 makes a supertrait a requirement
  on the implementing type — so the body may use `Equatable`'s methods.
- **UFCS does not reach a free function through a parameter.** `p.magnitude()`
  and `magnitude(p)` are the same call for a concrete receiver (D-006), but a
  free function taking a `T` is not a capability `T` declares. Reaching it would
  be duck typing arrived at by omission, and it would break at an instantiation
  rather than at the definition — reported against a caller who supplied a
  perfectly reasonable type.
- **A `comptime` value parameter is not a type.** `LEVEL:x` is as wrong as
  `MAX:x`; the marker is what makes the two kinds of parameter readable apart.
  (Silent since D-353: the parameter's own declaration carries the one report,
  `NITPICK-TYPE-095`; the sentence stands for the day the form is designed.)

A parameter **shadows** a module-level type of the same name, being the inner
binding. The diagnostic for an undeclared capability **names the bounds the
parameter does declare**, because the fix is either the call or the bound list and
the compiler already knows which are possible.

**A FAMILY impl's bounds are enforced where the impl is used** (D-256, 1.5.2b).
`impl:<T: Ord>:Box<T>:Ord` applies to an instance only when its target PATTERN
unifies with the instance — a pattern argument that is one of the impl's own
parameters binds the instance's argument and binds ONE type wherever it recurs
(`Pair<T, T>` does not match `Pair<int32, int64>`), a concrete pattern argument
must be identical (`Pair<int32, T>` matches `Pair<int32, _>` and nothing else),
a nested instance or container unifies element-wise — and every bound of a
bound parameter holds for what it bound. An impl that does not apply is not a
candidate, in method lookup and in bound satisfaction alike; the same unifier
binds the impl's parameters for the call and for the emitter's specialization,
so `Pair<U, T>` and `Box<Pair<T, int32>>` are family targets that work (they
were admitted at their declaration and refused at every call before 1.5.2b,
the parameters having been bound positionally). Decided where the impl is
USED, never eagerly: an instantiation is never refused for an impl it does not
reach (`Box<flt64>` under a derived `Ord` is a fine type until something calls
`cmp`), which is what lets one derived impl per trait carry its own bound. The
call site's report is TYPE-017 naming the impl (or the derive that wrote it),
the parameter and the bound. From 1.0.4b to 1.5.2b the match was declaration
identity alone and the bound was never read (OPEN_DECISIONS DEF-15: the
checker accepted `Box<Point>.cmp` with `Point` implementing nothing, and `llc`
refused the module).

### 3.3 Instantiation

Type arguments are **inferred** at the overwhelming majority of call sites, and
nothing is written:

```nitpick
int32:val = extract_value(my_container) ?| 0i32;
```

Where inference cannot decide, explicit type arguments in **expression position
are always the turbofish** (D-064):

```nitpick
int32:val = extract_value::<int32>(my_container) ?| 0i32;
```

An argument is read at its parameter's type as soon as that type is known: from the
turbofish, or from an earlier argument. `f::<int64>(Op.Non, 7i64)` over `o: Op<T>` reads
`Op.Non` as an `Op<int64>` (D-261's "a parameter"); it was refused, NITPICK-TYPE-022, until
DEF-854. Inference goes left to right, so a bare variant before the argument that would
settle its instance is still refused.

| Position | Form |
|---|---|
| Type | bare brackets — `Handle<Node<int64>>:h;`, `struct:Container<T>` |
| Expression | turbofish, always — `extract_value::<int32>(c)` |
| `#`-builtin | bare brackets — `#size_of<int32>()`, `#wild_ptr<T>(addr)` (D-020) |

**An enum instance is judged exactly as a struct's is (D-261, 1.5.2c).**
`enum:Opt<T: Pr> = { Some(T); None; }` instantiated as `Opt<Point>` — at an
annotation, or INFERRED from a constructor's payload (`Opt.Some(q)` with `q: Point`
where nothing is expected) — is recorded like any other instantiation and judged
by the same walk: `Point` without `Pr` is refused at the instance, TYPE-017
naming the argument, the bound and the parameter. A variant constructor's
instance is the expected type when that is an instance of the declaration, else
inferred from its payload by the same unifier a generic call uses, else refused
naming the parameter (TYPE-022) — TYPE_REFERENCE §9.3.

> The earlier form — implicit `f<int32>(x)` with the turbofish as a *"fallback
> where ambiguous"*, resolved by unspecified *"lookahead"* — is **struck**. A
> fallback spelling requires the author to know whether this particular call site
> is ambiguous before knowing which of two forms to write, and "lookahead" names
> a technique rather than a rule. `#`-builtins keep bare brackets because the `#`
> sigil is itself the disambiguator, visible in the token — the same principle
> D-046 settled for `!`.

### 3.4 Nested Generics

Closing brackets need no separating space — the lexer splits `>>`.

```nitpick
Handle<Node<int64>>:my_handle;
```

> `>>` is also the right-shift operator. A type-argument list is opened by a type
> position or by `::<`, and nowhere else, so `>>` splits **only** inside one and is
> a right-shift everywhere outside. No lookahead, no speculative parse, no third
> case (D-064, narrowing the D-030 note).

### 3.5 Monomorphization

Instantiation depth is capped at **64**; exceeding it is a compile error with the
instantiation stack printed, never a silent truncation. Instantiations are
deduplicated by mangled name, a generic's body is exported with its module so
using modules can instantiate it, and **mangled names are readable and
reversible** — no hash — because an auditor reading a verification report has to
map a symbol back to its declaration by inspection (D-064).

> **Note (2026-10-08, 1.6.1e landing 96 — DEF-229, the library listener's F-041):** the cap bounded the
> resolver's recursion through nested type ARGUMENTS alone until this landing, and the emitter's transitive
> monomorphization expanded `deep<T>` → `deep<Box<T>>` → … without end (no exit, 4.4 GB). Now a function's direct
> self-call at a type built from its own parameter is `NITPICK-TYPE-018` at the call (every instance would ask for
> one nested a level deeper), and an indirect cycle through another function is refused by the emitter when the
> requested type nests past 64, under the same code; "the instantiation stack printed" is the requested type's own
> nesting, which is the chain of instances behind it. A cycle that closes at a concrete type instantiates finitely
> and is fine.

There is **no specialization**: one instantiation cannot be given a different body
from another.

### 3.4 Arenas Embedded in Generic Structs

Generic structs may embed `arena<T>` fields, with chained UFCS access. The
compiler resolves the arena field offset from the struct's type information at
code-generation time.

```nitpick
struct:Header<T> = {
    arena<Node<T>>:node_arena;
};

Header<int64>:hdr;
Handle<Node<int64>>:h1 = hdr.node_arena.alloc(my_node);
```

> Chapter 13 §13.3.3 additionally shows pointer access as
> `ptr->node_arena.alloc(…)`. **Struck** — `.` handles all member access and
> auto-dereferences when the operand is a pointer; `->` is type-position only
> (D-006). The pointer case is written identically to the value case.

---

## 4. Coherence and Object Safety

### 4.1 Coherence

There is **at most one implementation** of a given trait for a given type.
Overlapping implementations are a compile error, reported **at the second
impl** — not at a call. A library holding an overlap that nothing inside it
calls must not compile clean and hand the error to its consumer.

"A given type" means a given **declaration**, not a given interned type
(D-090). That distinction is the whole content of the rule, because
`Box<T>` and `Box<int32>` are different types and one declaration:

| Pair | Verdict |
|---|---|
| `impl:Item:T` twice | overlap — the plain case |
| `impl:<T>:Box<T>:S` and `impl:Box<int32>:S` | **overlap** — the family covers every instance, and the instance is one of them |
| `impl:<T>:Box<T>:S` and `impl:<U>:Box<U>:S` | **overlap** — both cover every instance; they intern as different types only because the parameter's declaration is part of a type's identity |
| two blanket impls of one trait | overlap (§2.6, D-111) |
| a blanket impl and a concrete one | **not** an overlap (§2.6) — overlapping is the point, and D-111 defines the lookup order |
| impls of *different* traits on one type | not an overlap — overlapping is per (type, trait) |

The last two rows are the ones that look inconsistent and are not. A blanket
impl is bound-driven and D-111 gives it a defined lookup ORDER — concrete
first, blanket second — so there is never a moment at which two candidates
exist and something has to choose. **Nothing defines such an order for a family
impl against an instance of its own family**, and defining one would be exactly
the specialization D-064 §7 rejected: `Box<int32>` would mean one impl or the
other depending on what else was in scope, which breaks the rule that a
construct does not change meaning with context.

The diagnostic names both impls and says which covers the family and which
covers the member — read off the impls themselves, never off which was written
first.

**Every overlap report carries a NOTE at the earlier impl** (D-257's rider,
1.5.2b), because "at line N" is a line of a file the sentence does not name —
the prelude's, once a program writes `impl:int32:Ord` beside the prelude's
generated one. Since D-359 (landing 124) a program's impl of a prelude pair is
refused before coherence sees it — the orphan rule, §4.1b, `NITPICK-TYPE-099` at
the impl, `impl:int32:Ord` and `impl:bool:Ord` alike — so the prelude's row is
named in an overlap report only against an impl its tree may write. S-37, the
library era's question, is closed by it.

**The prelude's generated impls cost a program only what it reaches** (D-262,
1.5.2d). 1.5.2b's 348 scalar impls were emitted into every program and typed by
every compile: the library workbench measured a floor-only program at +388,765
bytes of IR, 0.10 s → 0.85 s and 21 MB → 102 MB (OPEN_DECISIONS S-38). The
frontend's share was three scaling defects, fixed as engineering (the bindings
analysis's program-sized state, the type table's and the interner's linear
dedup: 0.72 s → 0.07 s on that probe, the compiler's own build 242 s → 20 s);
the emission's share is the trim of BUILD_REFERENCE §4 — an impl's methods and
vtable are emitted only where the program references them.

### 4.1b The orphan rule (D-359)

**An impl names at least one type or trait declared in its own manifest's tree.**
`impl:bool:Ord` names a builtin and the prelude's trait, neither its tree's: two
libraries could each write it and collide under coherence (§4.1) in the program
that imports both, with no impl of the program's own at fault. Settled as D-359
(the user, 2026-10-15; S-37, the library era's question since 1.5.2b) and landed
at 1.6.1e landing 124; `NITPICK-TYPE-099` at the impl, once.

- **A file's tree** is the directory holding the nearest `nitpick.toml` above it
  (the walk the driver makes for the main file, D-236), else the program's root
  (the driver's fallback: the main file's directory). The prelude is its own tree,
  and so is any file nothing opened — a derive's generated impl names its subject
  by construction and is never asked.
- **A type of the tree** is named by the target's own declaration or by ANY named
  type among its type arguments or element types, recursively: `impl:List<Pt>:ToString`
  names `Pt` and stands; `impl:List<int32>:ToString` and `impl:<T>:List<T>:ToString`
  name nothing of the tree and are refused. A generic parameter and a builtin
  name nothing.
- **A trait of the tree** is named by the trait segment's declaration:
  `impl:bool:Own` stands for a trait `Own` of the tree.
- **An inherent impl's target** must be the tree's own (`impl:string = { … }` is
  refused: methods added to a type the writer does not own collide at the call);
  **a blanket impl** (`impl:<T: B>:T:Trait`) has a parameter for its target, so
  its trait must be the tree's own.
- **One report.** A refused impl is `NITPICK-TYPE-099` and nothing else: it stays
  in the impl table so a call through it finds its method and reports nothing
  more (D-240), and the coherence and completeness walks skip it — `impl:int32:Ord`
  is TYPE-099, not the TYPE-013 against the prelude's row it was; `impl:string:Copy`
  is TYPE-099, not TYPE-087.

| Impl, in a tree declaring `Pt`, `Box<T>`, `Own` | Verdict |
|---|---|
| `impl:Pt:ToString`, `impl:<T>:Box<T>:ToString`, `impl:List<Pt>:ToString` | stands — a type of the tree |
| `impl:bool:Own`, `impl:Ordering:Own`, `impl:<T: Own>:T:Own2` | stands — a trait of the tree |
| `impl:bool:Ord`, `impl:int32:Ord`, `impl:Ordering:ToString`, `impl:string:Copy` | TYPE-099 — a builtin or the prelude's type, the prelude's trait |
| `impl:List<int32>:ToString`, `impl:<T>:List<T>:ToString`, `impl:<T: Own>:T:ToString` | TYPE-099 — no type of the tree in the target, the prelude's trait |
| `impl:string = { … }` | TYPE-099 — an inherent impl on a builtin |

The sentence names each side — "`bool`, a builtin and `Ord`, the prelude's" —
and the two spellings that stand: your own trait for the type, or the trait for
a type of your own.

### 4.2 Object Safety

A trait may be used as `dyn Trait` only if (D-157, restated from three
earlier contradictory phrasings):

1. every method takes a `self` parameter — no static methods;
2. **`Self` appears nowhere but the receiver** — not in a later parameter,
   not in the return, not NESTED anywhere in a type tree (`Optional<Self>`,
   `Self[]`, `Handle<Self>` all disqualify): behind a vtable the erased
   value would be read at the wrong layout, and the rule admits no
   size-based exceptions. **The receiver itself may be `Self` or `Self->`**
   (amended at 1.1.12d, D-185): one pointer level exactly — the data
   pointer IS the erased-safe form, and `Self->->` nests like anything
   else;
3. **no generic methods** — type parameters and comptime parameters alike: a
   vtable slot holds one address, and a generic method is a family of them;
4. **an `async` method requires a `Self->` receiver** (amended at 1.1.12d,
   D-185 — the blanket async ban lifted): the vtable carries the concrete
   coroutine's frame SIZE in a tail after the method slots and its RESUME
   in the method's slot, so the caller builds the frame from the TRAIT's
   shape — which works because a pointer receiver is one word whoever
   implements. A by-value `Self` receiver is the one part of an async
   signature whose layout stays concrete, so it alone still disqualifies.

A method whose signature mentions an **associated type** also disqualifies
the trait (D-160) — the projection's layout is unknowable behind erasure,
the same argument as rule 2.

Non-object-safe traits cannot be used with `dyn`.

---

## 5. Dispatch

### 5.1 Static (Monomorphization)

The default. Trait implementations resolve at compile time, which keeps the
abstraction zero-cost and lets LLVM inline aggressively.

A call through a bound names the impl of the receiver's TYPE, a pointer receiver's
pointee: `func:drive<F: Src> = int32(F->:f) never fails { pass (raw f.step()); }`
called at `Count` reaches `impl:Count:Src`'s `step`, whether `step` takes `Self` or
`Self->`, is the impl's own or the trait's default, or the impl is a family's (DEF-253,
1.6.1e landing 118: until it landed the `Self->` form through a bound named a symbol
spelled with the pointer, which nothing defined -- `llc` refused the module).

### 5.2 Dynamic (`dyn`)

> **A bare trait is not a value type** — `Shape:x` as a parameter, field, local
> or return annotation is refused at the checker (`NITPICK-TYPE-002`, 1.0.9);
> `dyn Shape` is the type of a value that implements it, and `T: Shape` bounds
> a parameter by it. A trait name resolves to a trait only where a trait is
> asked for: a `dyn` operand, a bound, an impl's trait segment, a supertrait, a
> projection.

Explicit opt-in to runtime polymorphism, constructing a fat pointer
(`{ data_ptr, vtable_ptr }`, 16 bytes on 64-bit — that is the SINGLE-bound
shape; §5.3 gives the general one). Dispatch (D-158): a call
through a `dyn` reaches the methods DECLARED BY THE NAMED TRAITS — own
lists only; supertrait methods are not reachable (construct a `dyn Super`
from the concrete value instead), and two named traits declaring one method
name is a compile-time ambiguity. The vtable is per (impl, trait), indexed
by trait declaration order, and its entries are per-impl adapter thunks —
the caller passes the data pointer, the thunk loads the concrete receiver:

```nitpick
Message:msg = Message{ id: 1i32 };
dyn Serializable:obj = msg;
```

> *[2026-11-20, D-370:]* **A coercion to `dyn` is a transfer.** It moves the value into the `dyn`'s heap cell (D-183), so
> `msg` above, a copyable struct, is copied, and a method's writes stay in the copy. A place that owns memory is coerced only by
> `move(x)` at every site -- a local, a literal, an assignment, a cast, a return (`NITPICK-TYPE-046`, `NITPICK-TYPE-047`), and an
> argument to a `dyn` parameter that isn't `move`, a method call's receiver included (`NITPICK-TYPE-116`); a part of a temporary
> is bound first, and its part moved out of the binding. Hand a copy with `x.clone()`, or hold the value as a
> `dyn` from the start and pass that (a loan of your own cell, DEF-115). To change the caller's concrete value in place, take a
> pointer, `T->` or `<T: Tr>` with `T->` (§5.1), and pass `@x`.

### 5.3 Multi-bound `dyn`

```nitpick
dyn Drawable & Serializable:obj = msg;
```

`dyn A & B` is assignable to `dyn A` — widening by dropping bounds. Each trait
must be object-safe. The ABI (D-159): `dyn` over N traits is
`{ data, vt_1 … vt_N }` — (N+1)×8 bytes — with the bounds CANONICALLY
ORDERED (sorted by trait name) at type interning, so every vtable word has a
statically known slot and the widening is a value rebuild copying the data
word plus the retained traits' words. No runtime tables.

> Chapter 13 uses `+` here while using `&` for supertraits and bounds. Unified on
> `&` (D-029).

> **`dyn` obscures the control-flow graph**, so it raises warnings under strict
> safety auditing profiles. Prefer static dispatch on any path where verification
> matters — which, for robotics-facing code, is most of them.

---

## 6. Relationship to other documents

- **Casting** was documented in chapter 13 §13.6 and is **not** reproduced here.
  `=>` and `=>!` are the only cast forms (D-021); `@cast<T>` and
  `@cast_unchecked<T>` are removed. `=>` is a **compile-time error** where data
  loss is possible, not a warning. Integer-to-pointer casting is illegal outside
  `#wild_ptr<T>(addr)` in `wild` context (D-019). See `OP_REFERENCE.md` §7.
- **Closures** (chapter 06 §6.4) are removed (D-018). Lambdas without capture
  remain as function values.
- `TYPE_REFERENCE.md` §18 documents the `dyn Trait` fat-pointer layout.
