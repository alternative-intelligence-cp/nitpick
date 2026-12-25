# Nitpick Operator Reference

This document provides a comprehensive list of all operators available in the Nitpick programming language, categorized by their primary function.

> **⚠️ FORMAL VERIFICATION RULE**: Operator overloading is strictly forbidden in Nitpick. The meaning of an operator is fixed at the language level, ensuring deterministic, highly-auditable code.

---

## 0. Precedence

Highest to lowest. Adopted from `FORMAL_DRAFT` 04 §4.2 with corrections.

| | Level | Operators |
|---|---|---|
| 1 | Postfix | `()` `[]` `.` `?.` (`++` / `--` struck, D-174) |
| **2** | **Result unary** *(right-assoc)* | **`raw` `_!`** · **`drop` `_?`** · **`await`** · **`relay` `_^`** |
| 3 | Pipeline — **struck (D-362)**: `\|>` `<\|` are `NITPICK-PARSE-014`, the call `f(x)` the one spelling |
| 4 | Cast | `=>` `=>!` |
| 5 | Unary | `!` `~` `-` `@` `<-` `$$i` `$$m` `..^` |
| 6 | Multiplicative | `*` `/` `%` `*%` |
| 7 | Additive | `+` `-` `+%` `-%` |
| 8 | Shift | `<<` `>>` |
| 9 | Range | `..` `...` |
| 10 | Relational | `<` `<=` `>` `>=` `<=>` |
| 11 | Equality | `==` `!=` |
| 12 | Bitwise AND | `&` |
| 13 | Bitwise XOR | `^` |
| 14 | Bitwise OR | `\|` |
| 15 | Logical AND | `&&` (short-circuiting) |
| 16 | Logical OR | `\|\|` (short-circuiting) |
| 17 | Null Coalescing / Emphatic Unwrap | `??` `??!` `?!` |
| 18 | Ternary / Fallback | `is`, `?\|` (bare `?` and `defaults` struck, D-175) |
| 19 | Assignment *(a statement: it does not chain)* | `=` `+=` `-=` `*=` `/=` `%=` `+%=` `-%=` `*%=` `&=` `\|=` `^=` `<<=` `>>=` |

> **Level 2 is new (D-081).** `raw`, `drop`, `await`, and `relay` previously
> appeared in **no** level, leaving their binding undefined — whether
> `raw a.eq(b)` takes the receiver or the call, whether `raw f() => int32` casts
> the `Result` or the value. The position is forced, not chosen: looser than
> Postfix so the operand is the whole call; tighter than Cast and Pipeline so it
> is the *value* that gets cast or piped, a `Result` being meaningless to either.
> `discard` / `_~` is absent because D-060 makes it a statement.

> *[2026-11-30, the docs reads' A12:]* **`?!` is at level 17, and `+%=` `-%=` `*%=`
> are at level 19.** This table lacked all four, though §2 and §5 describe
> them. `?!` is read beside `??` and its twin `??!` (D-360). The three group
> left to right, and each takes a level-16 expression on its right:
> `a ?| f() ?! E` is `a ?| (f() ?! E)`, and `f() ?! E ?? d` is
> `(f() ?! E) ?? d`. Arithmetic and comparison bind tighter, so
> `1 + f() ?! E` is `(1 + f()) ?! E`, which is refused, since `+` takes no
> `Result`: inside one, the unwrap takes parentheses, `1 + (f() ?! E)`.
> `+%=` `-%=` `*%=` (D-312) are assignments as their trapping twins are:
> the value is the whole expression up to the `;`, and `x +%= a +%= b;` is
> refused as any chained assignment is (D-060).
>
> **An `is` that is an operand takes parentheses** (DEF-1050): it is at level 18, below every operator,
> so a range's bound is `0i64...(is (c) : a : b)`, and without them it is `NITPICK-PARSE-002` at the `is`.

> *[2026-12-09, D-387 (rulings l.58490; DEF-932 withdrawn, l.58433):]* **A cast binds
> tighter than a prefix operator** (level 4 above level 5), **and a bare `~` before a
> cast is refused** (`NITPICK-PARSE-015`, at the `~`). `~K => T` would be `~(K => T)`,
> the complement at the wide type, and it reads as `(~K) => T`; over an unsigned `K`
> widened those are two different values, so the writer spells one: `~(0u32 => uint64)`
> is 2^64 − 1 and `(~0u32) => uint64` is 2^32 − 1. The parenthesis holds the whole cast:
> `~(K) => T`, `~~K => T` and `~(K => T) => U` are bare too. The other prefix operators
> keep their binding unrefused. `-x => T` is `-(x => T)`: it negates after a widening,
> where it can't overflow, and after a narrowing `=>!`, where it can: with `x` an `int16`
> holding 128, `-x =>! int8` traps `IntOverflow`, and `(-x) =>! int8` is −128. A bare
> `!`, `@` or `<-` before a cast applies to the cast's result, so `@x => T` is
> `@(x => T)` and is refused (`NITPICK-TYPE-024`: a cast is no place).
> `tests/backend/programs/cast_binds_tighter_than_prefix.npk` holds the two spellings
> apart at every width, and `tests/frontend/parse_tilde_cast.npk` holds the refusal.


**Corrections against `FORMAL_DRAFT` 04 §4.2:**

- **`->` removed from level 1.** It was listed as a postfix member-access
  operator; `->` is type-position only, and `.` handles all member access with
  automatic dereference (D-006).
- **`=>!` added to the Cast level** (now level 4). Only `=>` was listed, but both
  are cast operators and they must share a precedence level (D-021).
- **`#` removed from the Unary level** (now level 5). It was the pin operator; pinning is obsolete
  without a collector, and `#` is now the compiler-directive sigil (D-020).
- **`..^` moved to the Unary level, and `..*` removed from level 9** (2026-11-30, the
  docs reads' A12, from the list of the parser's operators). The spread `..^xs`
  is a prefix on a call's argument, read at the Unary level. `..*` is the variadic
  marker of a parameter list (LEXICAL_REFERENCE §5.1, D-070): a declaration's
  token that no expression holds, so it has no level. Row 9 had listed both
  beside the ranges, as binary operators, where D-026's table gives each its site,
  `..^` at a call and `..*` at a declaration (D-026's note of 2026-12-01). The
  struck bare `?` (D-175) is read at level 17, where it is refused; row 18 names
  it beside `?|`, which replaced it.

### 0.1 Expression semantics

- **Assignment is a statement, not an expression** (D-060). It yields nothing, so
  `int32:y = (x = 5i32) + 2i32;` does not parse.
  > ⚠️ **Corrected.** A previous revision stated the opposite — *"assignment is an
  > expression and evaluates to the assigned value"* — and gave that example as
  > working. D-060 settled the statement/expression split against `FORMAL_DRAFT`
  > 04 §4.1 and made assignment a statement, which is also what the prototype
  > does.
  >
  > A consequence worth keeping: `if (x = 3)` needs no dedicated rule rejecting
  > it. It is **not expressible**, so `NITPICK-IF-002` describes a diagnostic for
  > a program that cannot be written. Conditions must still be a strict `bool`.
- **`&&` and `||` short-circuit** and require strictly boolean operands.
- **`<=>`** (spaceship) yields `int32`: `-1`, `0`, or `1`.
- **The `Result` fallback is `?|`, not a bare `?` (D-175, amends D-167).**
  `expr ?| fallback` yields `expr`'s value, or `fallback` if it errored. D-167
  struck `?|` and kept a bare `?` — the wrong survivor: a lone `?` reads as
  Rust's error-propagation, while Nitpick's fallback yields a value, and `?|` is
  the deliberate two-character `?`-family form (`?|` / `??` / `?!`). A bare `?`
  and the word `defaults` are refused by name (`NITPICK-PARSE-011`).
- **`++` / `--` are struck (D-174, 1.0.9d).** The prototype had the C increment (postfix yields the old value, prefix the new, both mutating). As a statement `x++` is just `x += 1`; the value form hides a write inside an expression — the blueprint philosophy forbids that, and it is pure comfort. `x += 1` / `x -= 1` are the spellings. The parser still reads the postfix form `x++` / `x--` and refuses it by name (`NITPICK-PARSE-010`); a prefix `++x` was never parsed (D-174) and is refused as a malformed expression (`NITPICK-PARSE-002`).

---

## 1. Arithmetic & Mathematical

| Operator | Name | Description | Example |
|---|---|---|---|
| `+` | Add | Safe addition. | `a + b` |
| `-` | Subtract | Safe subtraction. | `a - b` |
| `*` | Multiply | Safe multiplication. | `a * b` |
| `/` | Divide | Safe division, rounding toward zero: `-7 / 2` is `-3`. Divide-by-zero behavior is **type-directed** — see below. | `a / b` |
| `%` | Modulo | Remainder operation; the result takes the dividend's sign: `-7 % 2` is `-1`. Same divide-by-zero rule as `/`. | `a % b` |
| `**` | Power — **none** | There is no power operator: `2 ** 8` does not parse (`NITPICK-PARSE-002`). | — |
| `+%` | Add, wrapping | Addition **modulo 2^N**: it cannot trap (D-312). Plain integers and `simd` integer lanes only. | `h +% 1u64` |
| `-%` | Subtract, wrapping | Subtraction modulo 2^N. | `h -% 1u64` |
| `*%` | Multiply, wrapping | Multiplication modulo 2^N — a hash's mix step, a PRNG, a checksum. | `h *% 1099511628211u64` |

> **The wrapping family** (D-312, 1.5.8b step 4). `+ - *` TRAP on overflow
> (D-210), which is right where overflow is a mistake. Where the wrap IS the
> algorithm, the trapping operator is wrong twice over: it refuses a correct
> program, and a widen-compute-truncate workaround hides the intent behind three
> operations. `+% -% *%` say it in one: the result is the low N bits, always.
>
> The `%` was chosen because it DESCRIBES the operation — "add modulo 2^N" —
> rather than being a convention borrowed from another language. It carries no
> guard, no obligation row and no `failsafe` arm: nothing can go wrong, so
> nothing is checked. The kinds that own their own arithmetic refuse it by name
> (`NITPICK-TYPE-078`): a twisted value would have its ERR laundered into a
> number, the ternary kinds saturate at the balanced bound, `frac` is exact or
> ERR, `dim256` carries a unit, `complex` computes per component, and a float is
> IEEE. A constant wrap folds WITH the wrap, where the trapping twin would be
> `NITPICK-TYPE-076` (D-310).

### 1.1 Division by zero and overflow

Behavior is selected by **operand type**, not by context (D-007). The type is
written explicitly at every declaration, so which discipline applies is visible
at a glance.

**Divide by zero and overflow are different events and are not decided together**
(D-037). Overflow has a defined two's-complement result; division by zero has no
result at all.

| Operand type | **Overflow / underflow** | **Divide by zero** | Intended for |
|---|---|---|---|
| `tbb8`…`tbb256` | yields **ERR** — sticky, propagates, checkable | yields **ERR** | control loops, actuator paths, anything that must degrade rather than stop |
| `int32`, `uint64`, … | **traps `IntOverflow`** (D-210); the wrapping forms `+% -% *%` wrap modulo 2^N, no trap (D-312) | **traps to `failsafe`** | ordinary code, parsing, setup, tooling |
| `flt32`, `flt64` (`flt256`/`flt512` are reserved words, not types: `NITPICK-TYPE-001`, D-143) | **IEEE 754** — `inf` / `nan`, no trap | **IEEE 754** — `inf` / `nan` | numeric work |

> ⚠️ **Corrected.** A previous revision of this table gave one column for
> "divide by zero / overflow" and had plain integers **trapping on overflow**.
> That contradicts **D-037**, which struck exactly that reading: wrapping is
> *defined* behaviour in two's complement and is routinely what is wanted —
> hashing, checksums, PRNGs, modular arithmetic — so trapping there would make
> ordinary correct code unrunnable and leave no way to express wrapping at all.
> D-037 corrected `TYPE_REFERENCE.md` §1.2 and §1.3 at the time; this table was
> missed. The float row was wrong for the same reason — IEEE 754 produces `inf`
> and `nan` rather than trapping.
>
> **`tbb` is how you ask for overflow to be an error**, and that choice is made at
> the declaration, visible at every use.

> **Corrected again (D-210, 1.4.2b; the note written 2026-09-10 at 1.5.4b's
> close).** The plain-integer row above read "wraps" until 2026-12-11: `+ - *` on `intN`/
> `uintN` TRAP `IntOverflow` on overflow since 1.4.2b — the coverage audit's
> evidence, that silent wraparound under the type nobody opts into is the
> Therac 255→0 shape — and deliberate modular arithmetic, spelled
> widen–compute–truncate with `=>!` at the narrowing (TYPE_REFERENCE §1.2) until
> D-312, is the wrapping family `+% -% *%` (§1's table); the long spelling still works.
> The `tbb` row and the float row stand. A `simd` integer lane traps as its
> scalar does since 1.5.4e (D-284); it had wrapped, measured at 1.5.4b
> (DEF-38).

**A constant expression means what the run time means (D-310, D-311; 1.5.8b
step 2).**
- An integer `+ - *` or negation whose operands the compiler folds (literals,
  negated literals, `fixed` constants, `comptime` values) is computed EXACTLY
  at its type.
- **A value that does not fit is `NITPICK-TYPE-076`**, a certain overflow
  refused where it is written. An unsuffixed pair takes its width from the
  context, so `int8:x = 100 + 100;` is refused too.
- **A value that fits is emitted as the constant**, with no guard. `-1i32` is
  the constant −1 and not a checked `sub 0, 1`.
- A width past 64 bits folds inside the 64-bit window only; a result beyond it
  declines, and the run-time guard stays.
- Every other operation the folder evaluates is also the machine's answer:
  - `<<` loses the bits past its width (`1i8 << 7i8` is −128);
  - `~5u8` is 250;
  - a `uint64` divides, takes remainders, shifts right and orders UNSIGNED;
  - a constant `MIN / −1` or `MIN % −1` is refused as a constant division by
    zero is (TYPE-004), since the run time traps `DivOverflow` — WHEREVER the
    folder decides the pair (D-331, 1.6.1d step 4): a local's initialiser, an
    argument, any expression, as a constant `+ - *` overflow is (TYPE-076).
    Until that step the refusal reached only a `fixed` initialiser and a
    `comptime` body, where the folder was asked; `int32:x = 5i32 / 0i32;`
    compiled and trapped at run time (DEF-133's d7, the library listener's
    F-017; S-112).
- `uint64` values past 2^63−1 are built with bit operations, which never
  overflow: `~0u64`, `(1u64 << 63u64) | k`.

ERR is **absorbing and overrides identities**: `ERR * 0` is `ERR`, not `0`; so is
`ERR - ERR`. Once a value is ERR, no arithmetic yields a non-ERR result from it.
Only an explicit check (`is_err`) or a `pick` with an `ERR:` arm leaves the state;
the fallback `?|` takes a `Result`, not a `tbb` (`NITPICK-TYPE-007`).
*(`ok()` was listed here and is removed — D-097.)*

Because `bool` has exactly two values and cannot represent ERR, **comparing or
branching on an ERR value traps to `failsafe`**. ERR flows freely through data
and stops at control flow — which is where a tainted value would otherwise steer
a decision. Use `is_err(x)` to test without trapping, or a `pick` with an explicit
`ERR:` arm.

Bitwise operators (`&`, `|`, `^`, `~`, `<<`, `>>`) are **rejected on `tbb` types**:
they can fabricate the ERR sentinel out of valid operands (`~127i8` is `-128`) or
destroy it (`ERR & 0` is `0`). Cast to a plain integer first — which traps if the
value is ERR, so the taint cannot cross silently. See D-008.

---

## 2. Assignment

| Operator | Name | Description | Example |
|---|---|---|---|
| `=` | Assign | Standard assignment. | `x = 5i32;` |
| `+=` | Add & Assign | Add and assign in place. | `x += 5i32;` |
| `-=` | Subtract & Assign | Subtract and assign in place. | `x -= 5i32;` |
| `*=` | Multiply & Assign | Multiply and assign in place. | `x *= 5i32;` |
| `/=` | Divide & Assign | Divide and assign in place. | `x /= 5i32;` |
| `%=` | Modulo & Assign | Modulo and assign in place. | `x %= 5i32;` |
| `+%=` | Add wrapping & Assign | `x +%= v` IS `x = x +% v` (D-312). | `h +%= 1u64;` |
| `-%=` | Subtract wrapping & Assign | | `h -%= 1u64;` |
| `*%=` | Multiply wrapping & Assign | The mix step a hash states. | `h *%= 16777619u32;` |
| `&=` | Bitwise AND & Assign | `x &= m` IS `x = x & m`. | `flags &= mask;` |
| `\|=` | Bitwise OR & Assign | | `flags \|= bit;` |
| `^=` | Bitwise XOR & Assign | | `flags ^= bit;` |
| `<<=` | Shift left & Assign | The amount is held to `<<`'s rule (D-277, §4). | `x <<= 2i32;` |
| `>>=` | Shift right & Assign | | `x >>= 2i32;` |

**An assignment's order (DEF-571, DEF-572, 1.6.1e landing 177d2b2).** The target runs first (its index, its pointer, its bounds check), then the value, then the store; a compound assignment loads the old value before its value. **While the value runs, the names the target read stand still.** The value may not move one (`NITPICK-MOVE-001`) or free one (`NITPICK-MOVE-002`), and may not assign one or `$$m`-claim one (`NITPICK-ASSIGN-005`) unless it's an inline array or struct that can't drop; a compound's name counts as read, and a compound of a name that isn't assigned is `NITPICK-ASSIGN-001`. Each is refused where the value does it. The remedy is to bind the value first. **Why the exemption:** assigning or claiming an aggregate that can't drop frees nothing, so the address the target already formed stays good, and a pointer or an index it read out of the aggregate keeps the value it had, by this order. So `<-(s.p) = pick (n) { (*) { s = S{ p: @v }; give 7i64; } };` stores to the old pointee, on purpose; a pointee a `wild` pointer in the aggregate names, freed by a callee, is DEF-579's. **The rule's limit:** it stands for what the value moves, frees or assigns by name and for a `$$m` claim of a name the target read, and it says nothing of `@l` handed to a callee: a pointer a call returned, at the target, with the `List` grown in the value, is DEF-575. The prover doesn't read this order yet (DEF-573, a verified build only).

---

## 3. Comparison & Relational

| Operator | Name | Description | Example |
|---|---|---|---|
| `==` | Equality | Checks if two values are equal. | `a == b` |
| `!=` | Inequality | Checks if two values are not equal. | `a != b` |
| `<` | Less Than | Standard relational comparison. | `a < b` |
| `>` | Greater Than | Standard relational comparison. | `a > b` |
| `<=` | Less Than or Equal | Standard relational comparison. | `a <= b` |
| `>=` | Greater Than or Equal| Standard relational comparison. | `a >= b` |
| `<=>` | Spaceship | 3-way comparison. Returns `-1`, `0`, or `1`. | `a <=> b` |

---

## 4. Logical & Bitwise

| Operator | Name | Description | Example |
|---|---|---|---|
| `!` | Logical NOT | Inverts a boolean condition. | `!is_true` |
| `&&` | Logical AND | Short-circuiting logical AND. | `a && b` |
| `\|\|` | Logical OR | Short-circuiting logical OR. | `a \|\| b` |
| `~` | Bitwise NOT | Inverts the bits of an integer. Before a cast it takes parentheses (D-387): `~(K => T)` complements at the target's width, `(~K) => T` at `K`'s; the bare `~K => T` is `NITPICK-PARSE-015`. | `~a` |
| `&` | Bitwise AND | Bitwise AND operation. | `a & b` |
| `\|` | Bitwise OR | Bitwise OR operation. | `a \| b` |
| `^` | Bitwise XOR | Bitwise XOR operation. | `a ^ b` |
| `<<` | Left Shift | Shifts bits left. | `a << 2` |
| `>>` | Right Shift | Shifts bits right (arithmetic/logical based on sign). | `a >> 2` |

> **A shift's amount is defined for `0 ≤ n < width` and nothing else
> (D-277, 1.5.4b).** A known amount outside the range — a literal, a negated
> literal, a `fixed` constant the folder knows — is `NITPICK-TYPE-070` at the
> shift, both operators and the compound spellings `<<=`/`>>=`; a computed
> amount is checked at run time by one unsigned compare on its carrier (a
> negative amount reads as huge) and traps `ShiftRange` (−4115 in the trap: the
> prelude declares `4115i32` and a system code is stored negated, D-179), which the
> reach analysis arms wherever a computed shift exists and every `failsafe`
> must therefore name; the check is the `shift-range` obligation
> (VERIFICATION_REFERENCE §7b, §7c), elided into one `llvm.assume` where z3
> discharges it. Masking (`n mod width`) and saturating (`0`, or `−1` for a
> signed right shift) were rejected: each silently performs a different
> shift than the author wrote. The value of an in-range shift is unchanged —
> a bit operation, no overflow trap (D-210). A `simd` shift's amount is a
> vector and is checked any-lane. Before D-277 an amount at or past the
> width reached LLVM as `shl` POISON and the program ran on.

---

## 5. Result & Safety (Error Handling)

| Operator | Name | Description | Example |
|---|---|---|---|
| `?\|` | Result Fallback | Unwraps a **`Result`**. If error, evaluates to the right-hand-side default. | `val = fn() ?\| 0i32;` |
| `??` | Null Coalesce | Unwraps an **`Optional`**. If `NIL`, evaluates to right-hand side default. | `val = opt ?? 0i32;` |
| `??!` | Emphatic Coalesce | Unwraps an **`Optional`**. If `NIL`, calls `failsafe(err)` with the named `Error` identity -- `?!`'s twin at the other wrapper (D-360, 1.6.1e landing 120; S-137). **Takes exactly one argument**, an `Error` constant, as `?!` does. Lowers to `npk_raise` as `?!` does; the identity is an origin, as `!!!`'s is. | `T->:q = p ??! Absent;` |
| `?!` | Emphatic Unwrap | Unwraps a Result. If error, calls `failsafe(err)`. **Takes exactly one argument**, an `Error` constant (D-009's derivation, retyped by D-179). Lowers to `npk_raise`, the program's entry to the one trap route (D-285, 1.5.4e). | `val = fn() ?! Timeout;` |

> **`?\|` and `?!` take a `Result` and nothing else** (D-099's one-wrapper rule; D-144 resolved the earlier suggestion of a tbb fallback operator against it — an ERR is handled by `is_err` or a `pick` `ERR:` arm, never by `?\|`).
| `?.` | Safe Navigation | Reaches a field **through** an `Optional`. The result is an `Optional` of the field's type — the absence survives the access. **A struct's STORED field only (landing 175, DEF-408): a computed member through it — `o?.len`, `o?.value` — is `NITPICK-TYPE-102` until the emitter fix after landing 180; unwrap (`?? d`, `??! Ident`) or test (`!= NIL`) first (D-099's note).** | `val = obj?.field;` |
| `?` | ~~Safe Unwrap~~ | **Struck (D-175, amends D-167).** A bare `?` mirrors Rust's error-propagation; the `Result` fallback is `?\|`. Refused by name. | — |
| `_?` | Drop | Desugars to `drop expr` — the "void call" of a `never fails`, `NIL`-returning function (**D-163**; the `void` call of a `never fails`, `NIL` callee — refused otherwise, `TYPE-042`). | `_? my_func();` |
| `_!` | Raw | Desugars to `raw expr` — unwrap the value of a `never fails` call (**D-163**: a checked, zero-cost unwrap — refused unless the callee is `never fails`, `TYPE-042`). | `val = _! my_func();` |
| **`_^`** | **Relay** | Desugars to `relay expr` — **propagates the error to the caller, verbatim** (D-080). On error the enclosing function returns immediately with the same code; otherwise evaluates to `.value`. `defer` runs — it is a normal exit path, not a trap. Illegal in `main` / `failsafe`. | `val = _^ my_func();` |
| `_~` | Discard | **Two positions** (D-089). As a statement it desugars to `discard(expr)` and suppresses the unused-variable warning. At a **declaration site**, `Type:_~name` marks a parameter the body deliberately does not read — and reading it anyway is an error, not a warning. | `_~ unused;` / `cstring[]:_~argv` |
| `!!!` | Failsafe Shorthand | Immediately invokes `failsafe(err)` — through the trap route (`npk_raise`, D-285, 1.5.4e): the frozen flag, the driver kill and the re-entry rule apply as to any trap. Until then it called `failsafe` directly and had none of them (DEF-40). | `!!! errCode;` |

> ### One wrapper per unwrap operator (D-099)
>
> **`?\|` takes a `Result`. `??` takes an `Optional`. Neither takes a pointer.**
>
> The prototype overloaded both by operand type — its `?` accepted `Result<T>`,
> `Optional<T>` *or* `ptr T`, and its `??` accepted `Optional<T>` or `ptr T`,
> dereferencing the pointer to its pointee. The pointer half never ran: the test
> for it is a stub whose body is a comment waiting on `<-`.
>
> It is not carried across. An operator whose meaning is chosen by its operand's
> type is the context-dependence the blueprint philosophy forbids first, and a
> `??` that dereferences hides the read behind an operator whose job everywhere
> else is to unwrap a wrapper — `<-` exists precisely so that bringing a value
> back is visible. Both halves stay writable and are simply written down:
> `p == NULL` asks whether a pointer points anywhere, and `<-p` brings the value
> back.
>
> *(2026-10-16, D-355, 1.6.1e landing 119: `p == NULL` is a `wild` pointer's question
> now -- a plain `T->` always points at something, except DEF-470's unwritten `$$m` (open, 177d), so the comparison on a plain
> pointer is NITPICK-TYPE-096, and a pointer that may be absent is the Optional
> `T->?`, whose test is `== NIL` and whose read is `?? @d`. Both halves stay written
> down; the pointer half is written on `wild` storage.)*
>
> *(2026-10-16, D-360, 1.6.1e landing 120: the `Optional` gained its trapping unwrap, `??!` --
> `p ??! Ident` is the value, or a trap with the named identity -- so the four operators pair
> off: `?\|` and `?!` take a `Result`, `??` and `??!` an `Optional`. Still one wrapper per
> operator, still no constructor and no readable member.)*

> ### The two meanings of `!` (D-046)
>
> | Position | Meaning | Forms |
> |---|---|---|
> | **leading** | negation | `!x`, `!=` |
> | **trailing or repeated** | unchecked / emphatic | `?!`, `??!`, `=>!`, `_!`, `!!!` |
>
> The distinction is **lexical, not contextual** — which meaning applies is
> visible from the token itself, without knowing the operand types or the
> surrounding code. That is what separates it from the `->` problem D-006 fixed,
> where one token in one position meant different things depending on its operand.
>
> **`!!` no longer exists** and **macro invocation is `#name(args)`**, not
> `name!(args)` — that spelling was indistinguishable from an emphatic operation
> and carried no positional cue.

---

## 6. Pointers & Memory

> **Note:** Pointers exclusively use the `->` operator; C-style `*` pointer
> syntax is valid nowhere. (It was once permitted inside `extern` blocks to
> maintain C ABI definitions — that allowance died with in-process FFI, D-149:
> an `extern` block is a driver interface written entirely in Nitpick types.)

| Operator | Name | Description | Example |
|---|---|---|---|
| `@` | Address-Of | Takes the memory address of an l-value. **This is `@`'s only meaning** — it is never a builtin prefix (D-020). **Amended at 1.6.1e landing 176 (DEF-410 (c), DEF-413; D-286's dated amendment): a plain address is a write-capable ACCESS with a party of its own, and a `move`, `destroy` or free of its root while the address is live -- the call it is an argument of, the full expression of a call that returns it, the block of a binding that holds it -- is `NITPICK-BORROW-013`; writes and reassignments through the name stay legal. At 176b: the address inside a literal's value or chosen by a ternary, as an argument, has the bare argument's window, and under a literal initialiser's values the statement's; a `dalloc`, `ralloc` or `wildx_free` of the pointee or a part of it is a vacating access; and a `$$i`/`$$m` claim of the root conflicts with the held address too.** **1.6.1e landing 177c: `@` of a `wild` slot of pointer or slice type doesn't enter a plain slot, `=>!` included: a plain cast doesn't change whether a slot is `wild`. `NITPICK-BORROW-011`; the road is two named crossings, `((@w) =>! wild T->->) =>! T->->`. An `@` over a frame's `wild` slot is a frame address, and enters no `wild` slot uncast (DEF-423). `@p[k]` over a plain pointer is `NITPICK-TYPE-106` unless `k` is the constant 0, and `@x.ptr[i]` through any header always (DEF-425).** | `int32->:ptr = @val;` |
| `$$i` | Shared claim | The address of a place under a SHARED claim (D-286, 1.5.5): many readers may hold one, and no write-capable access of an overlapping place may happen while it lives. A pointer (`T->`) at the type level; the claim is the aliasing analysis's. | `int32->:p = $$i x;` |
| `$$m` | Exclusive claim | The address of a place under an EXCLUSIVE claim (D-286): no other access of an overlapping place — read or write, `@`, `$$i`, `$$m`, `move`, a pointer receiver — while it lives. `@` claims nothing (amended at landing 176: a plain address is an access with a party of its own against a vacating access of its root -- the `@` row); `$$i`/`$$m` state intent and are checked. | `int32->:p = $$m arr[i];` |
| `<-` | Dereference | Extracts the value FROM a pointer. **A `move` through it takes no owning place (1.6.1e landing 177b, DEF-416): `move(<-p)`, `move((<-p).s)` and `(move(<-p)).m()` through a plain pointer are `NITPICK-TYPE-104`, `pass <-p` and `return Result{value: <-p}` `NITPICK-TYPE-047`; through `wild`, a pointer from outside the frame (a parameter, a module binding, an allocator, a declared `wild` return over arguments from outside) admits one, or the declared-unchecked cast at the one expression, `move((<-(p =>! wild T->)).f)`, with its comment (what it moves out is of `wild` provenance, and where it enters a plain slot that asks it crosses back there, `move((<-(p =>! wild T->)).f) =>! F`: 1.6.1e landing 177d2m, DEF-850's b5c, rulings l.46894 item 2); a copy of plain data through `<-` is untouched, except a header's `.ptr` (I3, TYPE-106: `<-(x.ptr)`).** | `int32:val = <-ptr;` |
| `->` | Pointer To | In types: pointer declaration ONLY. | `type->:p` |
| `.` | Member Access | Unified member access (automatically dereferences if pointer). Handles **all** member access, including UFCS method calls. **A `Self->` method's receiver is a place the emitter forms ONCE (1.6.1e landing 176, DEF-414): a receiver that holds a call, a `move`, a claim, an address, a `pick`, an `await` or a spawn is `NITPICK-TYPE-103` until the emitter fix after landing 180 -- it was evaluated twice, the effect inside it run twice; evaluate that part into a local first. A pointer, a `dyn`, a by-value `Self` and a plain place are formed once and stay as they were.** **A member, a `?.` or an index read straight off a struct, array or `Result` literal, a `pick`, or an operator or cast with one as an arm is `NITPICK-TYPE-105` (1.6.1e landing 177a, DEF-419's closed alternative): the literal's other parts run and no analysis follows them through the read; bind the value first, plain data included.** | `my_struct.field` |

> **Claims (D-286, 1.5.5).** A `$$i`/`$$m` claim lives for the call it is
> an argument of, or for the whole scope of the pointer local that holds it
> (lexical; a holder is used, not copied); it stands only as a whole call
> argument or a pointer local's whole value — anywhere else is
> `NITPICK-BORROW-014`, and the fix is to spell `@`. An access that overlaps
> a live claim statically is `NITPICK-BORROW-013`; one through computed
> indices is guarded at run time (`BorrowOverlap`, −4116) and proven away by
> the verified build (the `disjoint` row, VERIFICATION §2.1). A `fixed`
> binding has no address at all (D-287, `NITPICK-TYPE-071`). A VIEW is a party
> too (D-325, 1.6.1 step 0): a view-maker's result, a range view, or a call
> result whose callee views what it was handed is a shared claim on its root
> for its holder's scope or its call, and a write-capable access of the viewed
> storage while it lives is `NITPICK-BORROW-015` (and a spawn's sanctioned crossing is
> LENT until the block's join, `NITPICK-BORROW-016`, DEF-148) — what a callee writes through
> `@x` is read off its own body, so `@x` handed to a function that writes
> nothing through it conflicts with no view of `x`.

> **`#` is no longer the pin operator.** Pinning existed to stop the garbage
> collector relocating memory; with no collector (D-003) nothing relocates
> implicitly, so the operator has no purpose. `#` is now exclusively the
> **compiler-directive sigil**: `#name<T>(...)` for builtins, `#[name]` for
> attributes (D-020).

> **Direction is semantic.** `->` points *to* a target, `<-` brings a value
> *back*, `=>` goes *from* one type *to* another. `->` was removed as a
> member-access operator because member access brings data *toward* the reader —
> the arrow pointed the wrong way, and the `->`-versus-`.` distinction bought
> nothing when the intent and outcome were identical.

---

## 7. Casting & Type Operations

| Operator | Name | Description | Example |
|---|---|---|---|
| `=>` | Safe Cast | Checked cast. **Compile-time error** if data loss is possible — not a runtime trap. | `val => int32` |
| `=>!` | Unchecked Cast | Direct bit-cast/truncation without checking. The explicit opt-out from the above. **`v =>! wild T->` is the one road a pointer, slice or view not of `wild` provenance has into a `wild` slot (1.6.1e landing 177c, DEF-423).** | `val =>! int32` |

> **Casts involving `tbb` are never straight bit operations.** The ERR sentinel is
> a different bit pattern at every width, so sign-extending `tbb8` ERR (`-128`)
> produces a *valid* `tbb32` value. Every `tbb` cast checks for the sentinel and
> maps it to the target's sentinel; `tbb`→plain-integer traps on ERR; and
> plain-integer→`tbb` traps on a source value that would forge one. `=>!`
> preserves the ERR *state*, not the bit pattern, so it cannot launder a taint.
> See D-008 §6.

> **For the twisted types, write `=>` first.** Between a plain integer and a `tbb`,
> `trit` or `nit`, `=>` is checked at run time: it traps `TbbErr` on an ERR
> operand and on a value the target can't hold. `=>!` doesn't trap on narrowing:
> out of range, it gives ERR. (Leaving the family, both spellings trap on ERR.)
>
> ```nitpick
> tbb32:t = 70000i32 => tbb32;       // checked: a value with no image traps TbbErr
> int32:i = t => int32;              // checked: ERR traps TbbErr
> nit:n   = 3i32 => nit;             // checked: 7i32 => nit traps TbbErr
> tbb32:s = 5000000000i64 =>! tbb32; // no trap: out of range becomes ERR
> ```

> **Integer→pointer casting is illegal.** It is suspended only by
> `#wild_ptr<T>(addr)` in `wild` context (D-019).
| `:` | Type Annotation | Used in variable declarations and ternary separators. | `int32:x` |
| `::<T>` | Turbofish | Explicit type arguments in **expression position** — the only form there (D-064). Bare `<T>` is type-position only. | `func::<int32>()` |
| `<T>?` | Optional Type | Declares a type as Optional. | `int64?` |

---

## 8. Control Flow & Pipelines

| Operator | Name | Description | Example |
|---|---|---|---|
| `is` | Ternary Conditional | Ternary branching. `is (cond) : then : else` — the parentheses are required (`NITPICK-PARSE-001` without them) | `is (x > 0) : 1 : -1` |
| `..` | Inclusive Range | Inclusive range `[a, b]`. Used in `for` and `pick`. | `0..10` |
| `...` | Exclusive Range | Exclusive range `[a, b)`. Used in `for` and `pick`. | `0...10` |
| `\|>` | Pipe Forward — **struck (D-362)** | Refused by name (`NITPICK-PARSE-014`): a pipe was a second spelling of a call. Until landing 133 this row read it as the first argument's insertion and TYPE_REFERENCE as `f(v)`; the compiler did neither everywhere (S-139). | write `func(val)` |
| `<\|` | Pipe Backward — **struck (D-362)** | Refused by name (`NITPICK-PARSE-014`); it never compiled in any shape. | write `func(val)` |
| `$` | Iteration Variable| Safe loop counter explicitly bound inside `till` and `loop`. | `x += $;` |

---

## 9. Literals & Strings

| Operator | Name | Description | Example |
|---|---|---|---|
| `""` | String Literal | Standard UTF-8 string literal. | `"Hello"` |
| `r""` | Raw String Literal| Raw string (no escape processing) useful for regex/paths. | `r"C:\Path"` |
| `""" """`| Triple Quote | Multi-line string literal, preserves indentation/newlines. | `"""Line 1..."""` |
| `''` | Char Literal | Single character literal. | `'A'` |
| ` `` ` | Template Literal | String template. | `` `Hello` `` |
| `&{ }` | Interpolation | Evaluates and interpolates an expression inside a template. | `` `x: &{x}` `` |
| `\` | Escape | Escape sequence character. | `\n`, `\t` |

---

## 10. Comments

| Operator | Name | Description | Example |
|---|---|---|---|
| `//` | Line Comment | Comments out the rest of the line. | `// this is a comment` |
| `/*` | Block Start | Begins a multi-line comment block. | `/* comment start` |
| `*/` | Block End | Ends a multi-line comment block. | `comment end */` |
