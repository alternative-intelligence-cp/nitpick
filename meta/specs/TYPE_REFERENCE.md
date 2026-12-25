# Nitpick Type Reference — Memory Layouts & Behaviors

> **⚠️ FORMAL VERIFICATION RULE**: No C/C++ in any form. All types are defined either in
> handwritten LLVM IR (Tier 0) or in Nitpick source (Tier 1+). No libc, no C structs,
> no C calling conventions except where end-users explicitly opt into FFI.

This document defines every Nitpick type's:
1. **LLVM IR representation** — the exact `%struct`, `iN`, or `<N x T>` used
2. **Memory layout** — size, alignment, field offsets
3. **Tier** — 0 (handwritten LLVM IR) or 1+ (Nitpick source)
4. **Behavior summary** — what operations are valid and how they lower

---

## 1. Fundamental Scalars (Tier 0)

These map directly to LLVM primitive types. The compiler emits them as raw LLVM instructions.

### 1.1 Booleans

| Nitpick Type | LLVM IR Type | Size | Alignment | Notes |
|---|---|---|---|---|
| `bool` | `i1` (stored as `i8`) | 1 byte | 1 | `true` = 1, `false` = 0 |

**Behaviors:**
- Logical operators: `&&` (short-circuit AND), `||` (short-circuit OR), `!` (NOT)
- Comparison: `==`, `!=`
- No arithmetic operations
- Cast: `bool => int32` yields 0 or 1

**LLVM IR pattern:**
```llvm
; bool:x = true;
%x = alloca i8, align 1
store i8 1, ptr %x

; if (x) { ... }
%val = load i8, ptr %x
%cond = icmp ne i8 %val, 0
br i1 %cond, label %then, label %else
```

### 1.2 Signed Integers

| Nitpick Type | LLVM IR Type | Size | Alignment |
|---|---|---|---|
| `int8` | `i8` | 1 byte | 1 |
| `int16` | `i16` | 2 bytes | 2 |
| `int32` | `i32` | 4 bytes | 4 |
| `int64` | `i64` | 8 bytes | 8 |

**Behaviors:**
- Arithmetic: `+`, `-`, `*` — **overflow TRAPS** (D-210, 1.4.2b), through the
  D-142 route to `failsafe` with `IntOverflow` (−4110). The default integer is
  the checked one.
  - Lowers through `llvm.{s,u}{add,sub,mul}.with.overflow.iN`, the overflow bit
    branching to the trap. Signedness picks the family; the intrinsics are legal
    and legalized at every width the language has, `int8` through `int4096`.
    A `simd`'s integer lanes go through the vector form `.<N x iW>`, the
    overflow lanes folded to one any-lane test, and an integer `.sum()`
    traps per fold step (D-284, 1.5.4e).
- A `limit<Rules>` binding of an integer type is checked AFTER every write
  (D-251, 1.5.2): a value its rule refuses traps `LimitViolated` (−4111)
  through the same route. The integer families are the encoder's fragment,
  so their `limit` rows are decided by z3; a discharged one elides into one
  `llvm.assume` over the rule's range clauses.
  - **Unary `-` is `0 - x`** and so traps on the most negative value, whose
    negation has no representation — the `INT_MIN / -1` precedent exactly.
  - **`x += y` traps identically**: both spellings route through one arithmetic
    core (1.3.3), so the guard is inherited rather than written twice.
  - **Bit operations are unchanged** — `&`, `|`, `^`, `~`, `<<`, `>>` are bit
    operations, not arithmetic, and have nothing to overflow. **A shift's
    AMOUNT is checked** (D-277, 1.5.4b): `x << n` and `x >> n` are defined
    for `0 ≤ n < width(x)` only — a known amount outside it is TYPE-070 at
    the shift (both spellings), a computed one is guarded by one unsigned
    compare and traps `ShiftRange` (−4115 in the trap; the prelude declares
    `4115i32`, a system code stored negated, D-179), the `shift-range` obligation
    (VERIFICATION_REFERENCE §7b, §7c) eliding the guard where proven.
  - **`/` and `%` by zero still trap** (D-007), and signed `/` and `%` add the
    `INT_MIN / -1` and `INT_MIN % -1` case (`DivOverflow`). On `tbb` both yield ERR.
  - **There are no sub-byte widths.** `int1`/`int2`/`int4` and their unsigned
    twins were STRUCK at D-231 (1.4.7b): measured unused everywhere, with no
    layout, and with their meanings owned elsewhere — `bool`, `trit` and `nit`
    are the sub-byte types, and a range-limited byte is `limit<Rules>` (1.5).
    The ladder is `int8` … `int4096`, and `wide_ladder.npk` executes it —
    arithmetic including `/` and `%` at 1024, 2048 and 4096 bits, and the
    D-210 trap at 512.
- **Deliberate modular arithmetic is the wrapping family** (D-312, 1.5.8b step
  4): `+%`, `-%`, `*%`, with the compound forms `+%=`, `-%=`, `*%=`. The result
  is the low N bits, always; there is no guard, no obligation row and no
  `failsafe` arm, because nothing can go wrong.
  ```nitpick
  uint32:mixed = h *% 2654435761u32;      // the mix step, said once
  ```
  The family is the plain integers' (`intN`/`uintN`) and `simd` integer lanes'
  and nobody else's: `NITPICK-TYPE-078` names the kind and says why — a twisted
  value would have its ERR laundered into a number, the ternary kinds saturate
  at the balanced bound, `frac` is exact or ERR, `dim256` carries a unit,
  `complex` computes per component, and a float is IEEE. A constant wrap folds
  WITH the wrap, where the trapping twin is `NITPICK-TYPE-076` (D-310).

  > **[Until 1.5.8b step 4, D-210.3.]** This read "deliberate modular
  > arithmetic has no dedicated spelling", and the idiom was widen–compute–
  > truncate (`((h => uint64) * 2654435761u64) =>! uint32`), with a note that an
  > operator was a question for the language's author under D-143's
  > consumer-first rule. He asked it himself and settled it as D-312. Measured
  > at the landing: the prelude's FNV step went from a 128-bit multiply, an
  > `IntOverflow` guard that could never fire and a truncation — twelve lines of
  > IR and a retained `overflow` row — to one `mul i64` and no row.
- **`tbb` remains the saturate-to-ERR family** (D-037's split survives; only
  the default changed sides): where overflow is a VALUE the program inspects
  rather than a fault that stops it, `tbb` is still the type to declare.

> An earlier revision of this section specified wrapping here, and recorded a
> still earlier one that had specified checked arithmetic and struck it (D-037:
> "it would make ordinary correct code unrunnable and would leave no way to
> express wrapping at all"). D-210 reversed that on the coverage audit's
> evidence: silent wraparound under the type nobody has to opt into is the
> Therac 255→0 shape, correct code does not overflow, and wrapping is still
> expressible — explicitly, at the width where it is meant. Since 1.5.8b step 4
> it is expressible in ONE operator (D-312's `+% -% *%`) rather than three, and
> the reading is the same: the wrap is written where it is meant.
- Arithmetic, wrapping: `+%`, `-%`, `*%` (and `+%=`, `-%=`, `*%=`) → `add`,
  `sub`, `mul` with no flags and no guard (D-312)
- Comparison: `==`, `!=`, `<`, `>`, `<=`, `>=` → `icmp eq/ne/slt/sgt/sle/sge`
- Bitwise: `&`, `|`, `^`, `~`, `<<`, `>>` → `and`, `or`, `xor`, `shl`, `ashr` (a computed shift amount behind `icmp ult n, W` → `ShiftRange`; D-277)
- Casting: explicit only (`x => int64`, `y =>! int32`)
- Literal suffixes: `42i32`, `-1i8`, `0FFhexi64`

**LLVM IR pattern:**
```llvm
; int32:result = a + b;      — traps on overflow (D-210)
%p = call { i32, i1 } @llvm.sadd.with.overflow.i32(i32 %a, i32 %b)
%val = extractvalue { i32, i1 } %p, 0
%ovf = extractvalue { i32, i1 } %p, 1
br i1 %ovf, label %ovf.trap, label %ovf.ok

; int32:q = a / b;           — divide-by-zero still traps
%is_zero = icmp eq i32 %b, 0
br i1 %is_zero, label %failsafe_trap, label %do_div
do_div:
  %q = sdiv i32 %a, %b
```

*(`tbb` saturates to ERR through a `select` rather than trapping — see §6: `+`
and `-` are a plain `add`/`sub` with the overflow read from the sign bits, `*`
keeps `llvm.smul.with.overflow`, and each tests both operands against ERR.)*

### 1.3 Unsigned Integers

| Nitpick Type | LLVM IR Type | Size | Alignment |
|---|---|---|---|
| `uint8` | `i8` | 1 byte | 1 |
| `uint16` | `i16` | 2 bytes | 2 |
| `uint32` | `i32` | 4 bytes | 4 |
| `uint64` | `i64` | 8 bytes | 8 |

**Behaviors:**
- Same operations as signed integers, but:
  - Division/modulo use `udiv`/`urem` instead of `sdiv`/`srem`
  - Comparisons use `ult`/`ugt`/`ule`/`uge` instead of `slt`/`sgt`/`sle`/`sge`
  - Right shift uses `lshr` (logical) instead of `ashr` (arithmetic)
  - Overflow TRAPS, as with signed types (D-210) — through `uadd`/`usub`/`umul`
    rather than the signed families. An unsigned type has no negative side to
    wrap into, so its overflow is the 255→0 shape exactly.
- Literal suffixes: `42u32`, `0FFhexu8`
- **A `uint64` prints with no cast**: `raw x.to_string()` gives its decimal
  digits, at and above 2^63 too (the prelude's `impl:uint64:ToString`), so no
  `=>!` to `int64` comes first:

  ```nitpick
  uint64:big = (1u64 << 63u64) + 9u64;
  string:s = raw big.to_string();      // "9223372036854775817"
  ```

> **Note:** `uint8` and `char8` share the same LLVM IR type (`i8`) but are **semantically distinct**. The type checker enforces different operation sets. See §2 for char types.

### 1.4 IEEE Floating Point (final form: D-143, 0.9.4)

| Nitpick Type | LLVM IR Type | Size | Alignment | Provides |
|---|---|---|---|---|
| `flt32` | `float` | 4 bytes | 4 | everything |
| `flt64` | `double` | 8 bytes | 8 | everything |
| `flt128` | `fp128` | 16 bytes | 16 | **storage only** — holds, moves, crosses FFI; no literals, arithmetic, or comparison (each is a soft-float libcall with no verified provider) |

`flt256`/`flt512` are **reserved words, not types** (D-143): LLVM has no
fp256/fp512, and a soft-float that wide has no consumer. The resolver refuses
them — `NITPICK-TYPE-001` at the spelling, in every position a type stands in (a
binding, a parameter, a field, a return, a cast's target, a generic argument, a
pointee, `#size_of`), one report per spelling — and the `f256`/`f512` literal
suffixes are gone (`NITPICK-LEX-009`, LEXICAL_REFERENCE §6.2).

> *[2026-09-30, 1.6.1e step 3 — a dated note (the library listener's `ty0176`).]*
> "The resolver refuses them" was a sentence the resolver did not keep until this
> step: the generated scalar table answers both words as floats of 256 and 512
> bits, so `flt256:x = y => flt256;` type-checked and died in the emitter
> (`NITPICK-EMIT-002`, the compiler confessing a defect about a program's mistake).
> The refusal is asked ahead of the table now; the words stay lexed. And the `f512`
> suffix was gone only from the suffix table: `1.5f512` compiled as `1.5`, the tail
> never looked at (DEF-166).

**The integer-form float literal** (DEF-199, 1.6.1e). `TypeSuffix` is one production
for both literal forms (LEXICAL_REFERENCE §6.2), so `3f64` and `7f32` are literals: the
float whose value is the integer written, as `5tfp64` is the fixed-point value 5
(D-195). The checker typed them floats and the emitter wrote `double 3`, which is not
LLVM grammar, so no program with one ever linked; and the `flt32` digit count read the
integer payload as an intern index, so `100000000f32` trapped the checker. Both lower
now (`3f64` is the double 3.0).

**A float literal is the nearest value of its type to the number written** (DEF-203, DEF-209;
1.6.1e): round to nearest, ties to even, ONE rounding, at the width the literal was given. At
both widths the constant is the compiler's own conversion of the decimal (`float_round`,
`numeric.npk`: the digits halved and doubled as decimal runs, a window of the format's
precision and one more bit, and a sticky bit — exact, no wide integer) and is written into
the IR as its BITS: `1.5f64` is `double 0x3FF8000000000000`, and a `flt32` is the bits of the
double holding the float. No decimal a program writes is handed to LLVM to convert. The
conversion is held to the exact answers at both formats (`tests/frontend/float_round.npk`:
2,076 vectors computed with exact rationals by
`bootstrap/generator/float_vectors.py`) and through the whole compiler
(`tests/backend/programs/float_literal_kat.npk`: 505 `flt32` and 504 `flt64`
literals read back as their bits at both legs). Every road a constant takes — a literal in a
body, under a sign, with no suffix in a float slot, the integer form, `comptime(…)`, an
aggregate's member, a `simd` lane, a `complex` component, a rule's or a contract's bound, a
module binding's initialiser — is one writer.

> *[2026-10-01, 1.6.1e, landing 88 — what this replaced.]* A `flt32` literal lowered as
> `fptrunc double <text> to float` on every compiler before landing 88: LLVM's rounding to
> a double and then the instruction's to a float. D-143 held the two equal to one "exactly
> when the decimal has ≤ 15 significant digits"; that is false. Where the decimal lies
> within half a double's unit of the midpoint between two floats, the double IS the midpoint
> and the tie rounds to even, whichever side the decimal was on:
> `9.51125303839185e-19f32` compiled to `0x218C5C80`, and the nearest float is
> `0x218C5C7F`. About one written number in 2³⁰, by one unit in the last place, in silence
> (`7.99248255789280e-2f32` is another). The solver's term had mirrored the two roundings on
> purpose and changed with the emitter (VERIFICATION_REFERENCE §7c).

> *[2026-10-01, 1.6.1e, landing 89 — what this replaced at `flt64`.]* A `flt64` literal was
> emitted as `double <text>` on every compiler before landing 89, and LLVM's decimal parser
> decided its bits. That parser is correctly rounded on the pinned toolchain for every text
> whose exponent is within 24,000 — measured against exact rationals: 8,890 adversarial texts
> at landing 88, and at this one every distinct decimal the tree's and the libraries' programs
> emitted (593 texts within the cap, none read as another double) — and WRONG past that: it caps the
> exponent it reads, so `0.<24000 zeros>1e24001`, the number 1.0, was the double 0.1,
> `1<24001 zeros>.0e-24001` was 10.0, and a longer such text zero (DEF-209: a literal of some
> 24 KB, in silence, at both legs, while the solver's term was the number written; no file of
> the tree, the libraries, the applications or the fuzzer's corpus writes one).
> `bootstrap/generator/float_vectors.py --llvm` remains as the measurement of that parser,
> outside every gate.

**A float literal fits its type** (D-148; D-346, DEF-205; landing 91): the number written,
rounded once to the type, is finite, and is zero only where zero was written. A literal that
rounds to infinity (`1.0e39f32`, `1.0e999f64`, and at the edge `3.40282357e38f32`: half-way
from the largest value to the next power of two rounds to the even neighbour, which is the
power of two) and a nonzero literal that rounds to zero (`1.0e-60f32`, `1.0e-999f64`,
`7.0e-46f32`: half the smallest subnormal or less) are `NITPICK-TYPE-031` at the literal — a
limit that limits nothing, an epsilon that divides by zero. A subnormal result is ordinary
rounding and stays; an infinity is computed, never written. The rule follows the literal
whatever gave it its width — its suffix, the float slot it sits in, `comptime(…)` of a
fraction with no suffix — and whoever reads it: a literal under a `comptime(…)` operand is
never typed by the checker, so the compile-time evaluator asks the same question in the same
sentence (`float_fit_refusal`, `numeric.npk`), and a literal both read is one report. The
emitter holds the promise: a literal that does not fit has no constant, and one that arrived
would be `NITPICK-EMIT-002`, never an infinity or a zero written in silence.

> *[2026-10-01, 1.6.1e, landing 91 — what this replaced.]* Until this landing a float literal
> past its type's range was infinity and a nonzero one below its smallest value was zero, in
> silence, at both widths and on every road (measured: a body literal, an unsuffixed one, a
> `comptime(…)`, a module constant — eight of eight). D-148's "a literal must fit its type"
> had handed the floats to D-143, which had no range rule. And a `flt32` literal carried "at
> most 15 significant digits" (`NITPICK-TYPE-030`): the reason D-143 gave — two roundings
> equal to one below sixteen digits — was false (DEF-203), the constant has been the nearest
> float whatever is written since landing 88, and D-346 lifted the rule: `flt32` and `flt64`
> literals are free in length.

**Behaviors (flt32/flt64):**
- Arithmetic: `+`, `-`, `*`, `/`, `%` → `fadd`, `fsub`, `fmul`, `fdiv`, `frem`
  (`frem` lowers to the runtime floor's hand-written, exact `fmod`/`fmodf`)
- **Total, no traps**: division by zero yields ±inf/nan per IEEE — defined
  behavior, the reason infinities exist — unlike the integer trap row (D-007's
  float row was corrected by D-143)
- Negation is `fneg` (sign-bit exact: `-(0.0)` is `-0.0`)
- Comparison: `fcmp` ordered predicates, except `!=` which is `une` so that
  NaN ≠ NaN is true and `!=` stays the negation of `==`
- Literal suffixes: `3.14f32`, `2.718f64` (this section once said `3.14flt32`;
  `flt32` is a type's name and not a suffix, and the spelling is
  `NITPICK-LEX-009` — until 1.6.1e step 3 it compiled as `3.14`, its tail
  ignored, DEF-166). A literal with a fraction takes a float or fixed-point
  suffix and no other: `2.5i32`, `1.5u8`, `2.5tbb8` and `2.5char8` are
  `NITPICK-TYPE-031` at the literal, whatever the value (DEF-167; they were
  typed as the integer, the value read from the intern index of the literal's
  text, and died as EMIT-002). A float literal's rules — it fits its type, and
  `flt128` has none — are one rule for every way a literal gets a width: its
  suffix, the float slot an unsuffixed fraction sits in, or the slot a
  `comptime(…)` of one lands in (`flt128:x = 1.0;` passed the checker and died in the
  emitter: DEF-206).
- Math functions (sin, cos, sqrt, …) arrive with the library tier, wrapping
  LLVM intrinsics

> **To the verifier (D-281, 1.5.4b step 3).** A `flt32`/`flt64` value is a
> term of the IEEE sort and every operation the emitter's instruction under
> SMT-LIB's IEEE semantics (tier 1), with a Real-interval twin asked when
> tier 1 exhausts its budget (tier 2, under three soundness conditions) —
> VERIFICATION_REFERENCE §7c. Floats never trap, so no obligation row is a
> float's; what the terms buy is that a `limit`, a contract, an `invariant`
> or a `prove` over floats is decided. **A float `/` or `%` arms no
> `DivByZero`/`DivOverflow`** in the reach analysis (DEF-37, 1.5.4b step 4b;
> the emitter writes a bare `fdiv`/`frem`) — a `failsafe` names the two only
> where an integer division exists. `#sqrt` is `fp.sqrt`; `%` (`frem`) and a
> cast out of a float stay opaque until 1.5.8's `cast-range` rows.

---

## 2. Character Types (Tier 0 layout, Tier 1 operations) — NEW

> **Design rationale:** Characters are semantically distinct from unsigned integers.
> `char8:c = 65char8;` is the letter 'A', not the number 65. Math operations on
> characters are nonsensical and are rejected at compile time. This eliminates the
> C-inherited confusion that caused extensive workarounds in the current compiler.

### 2.1 Character Widths

| Nitpick Type | LLVM IR Type | Size | Alignment | Encoding |
|---|---|---|---|---|
| `char8` | `i8` | 1 byte | 1 | UTF-8 code unit / ASCII byte |
| `char16` | `i16` | 2 bytes | 2 | UTF-16 code unit |
| `char32` | `i32` | 4 bytes | 4 | Unicode scalar value (full codepoint) |

**Behaviors — FORBIDDEN operations (compile-time error):**
- Arithmetic: `+`, `-`, `*`, `/`, `%` — **ERROR**: "cannot perform arithmetic on char type"
- Bitwise: `&`, `|`, `^`, `~`, `<<`, `>>` — **ERROR**: "cannot perform bitwise operations on char type"

**Behaviors — PERMITTED operations:**
- Comparison: `==`, `!=`, `<`, `>`, `<=`, `>=` → `icmp eq/ne/ult/ugt/ule/uge` (unsigned comparison for Unicode ordering)
- Assignment: `char8:c = 'A';` or `char8:c = 65char8;`
- Indexing into char arrays: `char8[]:arr; char8:c = arr[0];`

**Behaviors — CONVERSION functions (Tier 1, written in Nitpick) — PLANNED: none of
these twelve names resolves today (`NITPICK-RESOLVE-002`):**

| Function | Signature | Description |
|---|---|---|
| `toUpper` | `char8 → char8` | Convert to uppercase (ASCII range only for char8) |
| `toLower` | `char8 → char8` | Convert to lowercase (ASCII range only for char8) |
| `isAlpha` | `char8 → bool` | Is alphabetic character |
| `isDigit` | `char8 → bool` | Is decimal digit |
| `isAlphaNumeric` | `char8 → bool` | Is alpha or digit |
| `isWhitespace` | `char8 → bool` | Is space, tab, CR, LF |
| `isUpper` | `char8 → bool` | Is uppercase letter |
| `isLower` | `char8 → bool` | Is lowercase letter |
| `toUint` | `char8 → uint8` | Reinterpret as unsigned integer |
| `fromUint` | `uint8 → char8` | Reinterpret unsigned integer as char |
| `toChar16` | `char8 → char16` | Widen (zero-extend) |
| `toChar32` | `char8 → char32` | Widen (zero-extend) |

> **Implementation priority:** `char8` and all its functions first. `char16` and `char32`
> functions are structurally identical (same pattern, wider types) and can be filled in
> later without any architectural changes.

**LLVM IR pattern:**
```llvm
; char8:c = 'A';
; Under the hood this is just i8, but the type checker prevents arithmetic
%c = alloca i8, align 1
store i8 65, ptr %c

; Comparison is permitted (unsigned)
%val = load i8, ptr %c
%is_upper = icmp uge i8 %val, 65    ; >= 'A'
%is_upper2 = icmp ule i8 %val, 90   ; <= 'Z'
%result = and i1 %is_upper, %is_upper2
```

### 2.2 Character Literals

```nitpick
char8:a = 'A';           // Single character literal
char8:newline = '\n';    // Escape sequences
char8:tab = '\t';
char8:null = '\0';
char8:backslash = '\\';
char8:quote = '\'';
char8:hex = '\x41';      // Hex escape (= 'A')
char32:emoji = '\u{1F600}';  // Unicode escape (char32 only)
char32:wide = '😀';          // a source character above U+00FF is char32 too
```

A character literal has a width (DEF-145, 1.6.1e step 1): the `\u{…}` escape is
`char32` whatever its value (`'\u{41}'` in a `char8` slot is `NITPICK-TYPE-007`,
as any mismatch is), a source character whose code point exceeds 0xFF is `char32`,
and a plain character, a `\x` escape or a one-character escape is `char8`
(`'é'`, 233, is a byte as it has been since 1.0.8). A `char16` literal has no
spelling; the numeric form with its suffix (`128512char32`) is the other spelling
of every width. Until this step every character literal was `char8` and
`'\u{1F641}'` was `'A'`, its low byte.

### 2.3 Character Arrays

```nitpick
// char arrays do NOT implicitly add a null byte
char8[5]:hello = ['H', 'e', 'l', 'l', 'o'];

// To create a C-compatible string, use the cstring type (D-049):
cstring:cs = "Hello";                        // literal — checked at compile time
Result<cstring>:r = to_cstring(some_string);  // runtime — fails on an interior NUL
// NOT char8[] — an ordinary char array carries no termination guarantee

// char arrays are NOT strings. This is a compile error:
// string:s = hello;  // ERROR: cannot assign char8[] to string
```

### 2.4 Advanced Native Primitives (Hardware/Optimization Targets)

Nitpick includes several domain-specific native primitives designed for aggressive LLVM IR optimization, specifically targeting nonary logic simulation and high-performance tensor/matrix operations without the overhead of library abstractions.

| Type | Description | Optimization Target |
|---|---|---|
| `trit` | A base-3 unit of information (values: -1, 0, 1 or 0, 1, 2). | Bit-packed arrays, ternary logic gates. |
| `tryte` | A block of 10 trits (GRAMMAR_ADOPTION_CONFLICTS Part Q corrected the earlier 6). | Registers and nonary byte equivalents. |
| `nit` | Base-9 primitive (values: 0-8). | Nonary wave processing emulation. |
| `nyte` | A block of 2 nits (values: 0-80). | Compact nonary data streams. |
| `tensor` | N-dimensional array primitive. | Emits LLVM vector/SIMD intrinsics. |
| `matrix` | 2D data primitive. | Hardware-accelerated dot products / SGEMM. |

---

## 3. String Types (Tier 1 — Written in Nitpick)

### 3.1 String Layout

| Nitpick Type | Alias For | LLVM IR Struct | Size | Alignment |
|---|---|---|---|---|
| `string` | `string<char8>` | `{ptr, i64, i64}` | 24 bytes | 8 |
| `string<char16>` | — | `{ptr, i64, i64}` | 24 bytes | 8 |
| `string<char32>` | — | `{ptr, i64, i64}` | 24 bytes | 8 |
| `cstring` | — | `{ptr, i64, i64}` | 24 bytes | 8 |

> **Superseded claim.** `FULL_specs.txt` §15.1.3 states that *"the `string` type
> guarantees internal null-termination for zero-cost abstraction when interfacing
> with C."* **That is prototype-era text and does not hold here.** `string` is
> `{ptr, len, cap}` as above and is not NUL-terminated; `to_cstring` (D-049)
> exists precisely because it is not. The same passage calls `int8->` a *"Fat
> Pointer containing bounds metadata"*, which D-038 settled the other way —
> pointers are thin. Both claims are superseded; see `PROTOTYPE_DELTA.md` §4.
>
> Note that D-049 would survive either way: a `string` may carry an interior NUL
> regardless of whether it also carries a trailing one, so the poison-NUL check
> is needed under both readings. Only the conversion cost differs — a copy rather
> than a scan.

**Struct fields:**
```llvm
; %String = type { ptr, i64, i64 }
;   Field 0: ptr   — pointer to char8[] (heap-allocated data buffer)
;   Field 1: i64   — length (number of char units, NOT bytes for char16/32)
;   Field 2: i64   — capacity (allocated char units)
```

**Offset map:**
| Offset | Size | Field | Type |
|--------|------|-------|------|
| 0 | 8 | data | `ptr` (to `char8[]` / `char16[]` / `char32[]`) |
| 8 | 8 | length | `i64` |
| 16 | 8 | capacity | `i64` |

### 3.2 String Behaviors

**FORBIDDEN operations:**
- Arithmetic: `+` is **concatenation**, NOT addition. No `-`, `*`, `/`, `%`.

**PERMITTED operations:**
- Concatenation: `string:c = a + b;` → allocates new buffer, copies both
- Comparison: `a.eq(b)` (the prelude's `string: Eq`) or `string_equals(a, b)` →
  byte-by-byte. **`==` and `!=` are REFUSED on a `string`** (`NITPICK-TYPE-034`;
  D-169, D-250: an owning or named type compares by call, never by operator) —
  the table read `==` here until 1.5.3's doc-sync, found by the library
  workbench (`nitpick-time`, 2026-09-05).
- Ordering: `a.cmp(b)` (the prelude's `string: Ord`, D-257) → lexicographic;
  the operators `<` `<=` `>` `>=` are refused, `NITPICK-TYPE-008` (`string` has
  no ordering) — not `==`'s TYPE-034.
- Indexing: `uint8:b = string_bytes(s)[0i64];` → the byte at that index
  (bounds-checked through the byte slice, D-070); a `string` is not indexed
  directly, and a character is a decoding question the prelude answers
- Length: `int64:len = s.len;` → the sealed header field (D-313); `s.length`
  is no member (the two rows above read `s[0]` and `s.length` until 1.6.1d step
  4 — DEF-133, the library listener's F-017)

**Standard functions (Tier 1, written in Nitpick)** — `nlibc`'s PLANNED
surface, not the prelude's: none of these names but `to_cstring` is a builtin or
a prelude function today (1.6.1d step 4, DEF-133; each other is
`NITPICK-RESOLVE-002`); `to_cstring` is a builtin (BUILTIN_REFERENCE §2b). Of
BUILTIN_REFERENCE §2's 28 `string_*` names four resolve — `string_concat`
(§2b), `string_equals`, `string_byte_length` and `string_is_empty` (§2c) — and
the traits of TRAITS_REFERENCE are the rest of the string surface.

| Function | Signature | Description |
|---|---|---|
| `charAt` | `(string, int64) → char8` | Get character at index (bounds-checked) |
| `substring` | `(string, int64, int64) → string` | Extract substring (start, length) |
| `split` | `(string, char8) → string[]` | Split by delimiter |
| `trim` | `(string) → string` | Remove leading/trailing whitespace |
| `trimLeft` | `(string) → string` | Remove leading whitespace |
| `trimRight` | `(string) → string` | Remove trailing whitespace |
| `contains` | `(string, string) → bool` | Substring search |
| `startsWith` | `(string, string) → bool` | Prefix check |
| `endsWith` | `(string, string) → bool` | Suffix check |
| `indexOf` | `(string, char8) → int64` | First occurrence (-1 if not found) |
| `toUpper` | `(string) → string` | Uppercase (ASCII) |
| `toLower` | `(string) → string` | Lowercase (ASCII) |
| `toCharArray` | `(string, char8[]:dest) → Result<int64>` | Copy into a caller-owned destination; returns elements written. *(Previously `(string) → char8[]`, which is ill-formed under D-070 — the copy needs an owner and a `T[]` view cannot be one.)* |
| `fromCharArray` | `(char8[]) → string` | Convert char array to string (copy) |
| `to_cstring` | `(string) → Result<cstring>` | **Builtin**: NUL-terminated `cstring` (D-049). **Fails on an interior NUL** |

### 3.2.1 `cstring` — the kernel-bound string type (D-049)

`string` is `{ptr, len, cap}` and is **not NUL-terminated**, so it cannot be
handed to a syscall. `cstring` is the type that can.

```
cstring   { ptr: wild char8->, len: int64, cap: int64 }
```

**String-shaped since D-328 (1.6.1d step 3b):** `cap == 0` is a body the value does
not own — a literal in `cstring` position, an element of `argv` or `environ()` —
and `cap > 0` (`len + 1`, the block's size) is the copy `to_cstring` made, which
the value OWNS: dropped at its scope's exit like a `string`, move-only (a
binding-to-binding copy is `TYPE-046`; `.clone()` makes an owned copy, `move`
transfers), a plain parameter of it a loan. Until that step it was `{ ptr, len }`,
a view with no owner anywhere, and every path conversion leaked its block
(DEF-122). The buffer is `len + 1` bytes with `buf[len] == 0u8`. **The length is retained**,
so `nlibc` never calls `strlen` — the unbounded "scan until NUL" read is absent
from every path and name in the library, which is what makes these calls
tractable for the analyzers of the evidence campaign (D-233).

**`to_cstring` fails on an interior NUL.** A `string` may contain `0u8` anywhere;
a NUL-terminated form silently truncates there, so a validator inspecting the
`string` and a kernel reading the bytes would be examining *different strings* —
the poison-NUL bypass (`"avatar.png\0.sh"`). Rejecting it once at the boundary
replaces a check every validator would otherwise have to repeat.

Two ways to obtain one:

| Source | Checked | Cost |
|---|---|---|
| string literal in `cstring` position | compile time — interior NUL is `NITPICK-TYPE-092` at the literal (live since 1.6.1d step 3b; the literal is `cap == 0`, its constant NUL-terminated) | zero |
| `to_cstring(s)` on a runtime `string` | runtime — interior NUL is `Result.err` | one scan |

This literal-checked-at-compile-time mechanism was shared with `fmt` (D-045)
until D-053 removed that type; `cstring` is now its only consumer.

`cstring` is immutable: mutation could break the terminator invariant, and
construction is `string`'s job. `cstring` → `string` has no `to_string`
(`NITPICK-RESOLVE-002`; as a method, `NITPICK-TYPE-019`): `string_from_bytes(c.ptr,
c.len)` wraps the bytes as a view, cap 0, with no cast, and `string_concat` of
that view and `""` is the owned copy.

**A derived `Clone` copies a `cstring` member** (D-385, the author's decision of
2026-12-09, amending D-384 and D-258; D-328 read with it): member-wise, through
the prelude's `impl:cstring:Clone`, as it copies a `string` and a `buffer` -- a
field, a payload (bound by the lending `pick` as a view, D-266) or a type
argument of a generic subject. The copy is OWNED (`cap == len + 1`) whether the
original owns its body or borrows it at `cap == 0`, and it is a body of its own.
The prelude's clone reads the bytes through `string_from_bytes`, so a program
that clones a `cstring`, by hand or by a derive, names `(OutOfBounds)` in its
`failsafe` (REACH-002), and it relays `to_cstring`'s `Result`, which a
`cstring`'s own bytes cannot make fail (no interior NUL, by construction). No
other trait derives over a `cstring` (DERIVE-006).

### 3.3 String Literals & LLVM IR Emission

```nitpick
string:greeting = "Hello, world!";
```

```llvm
; String literal "Hello, world!" (13 chars)
@.str.0 = private unnamed_addr constant [13 x i8] c"Hello, world!", align 1

; string:greeting = "Hello, world!";
; Emitted as a String struct with pointer to constant data
%greeting = alloca {ptr, i64, i64}, align 8
%data_ptr = getelementptr [13 x i8], ptr @.str.0, i64 0, i64 0
store ptr %data_ptr, ptr %greeting, align 8                    ; .data
%len_ptr = getelementptr {ptr, i64, i64}, ptr %greeting, i32 0, i32 1
store i64 13, ptr %len_ptr, align 8                            ; .length
%cap_ptr = getelementptr {ptr, i64, i64}, ptr %greeting, i32 0, i32 2
store i64 13, ptr %cap_ptr, align 8                            ; .capacity
```

---

## 4. Large Integers — native `iN` (D-011; corrected 0.9.3)

> **The LBIM section this replaces was the dead reading.** An earlier draft
> represented wide integers as limb-structs "working around LLVM backend bugs";
> D-011 settled the opposite with measurements, and cycle 0.9.3 confirmed them
> on the shipping toolchain (LLVM 20.1.2): `add i128` is five instructions with
> no libcall, i128 division emits the four `__divti3`-family libcalls — which
> the runtime floor provides as hand-written IR — and division at every wider
> width, through an executed `udiv i4096` probe, expands inline. Wide integers
> ARE the LLVM types; nothing is limbed.

| Nitpick Type | LLVM IR Type | Size | Alignment |
|---|---|---|---|
| `int128` / `uint128` / `tbb128` | `i128` | 16 bytes | **16** |
| `int256` / `uint256` / `tbb256` | `i256` | 32 bytes | **16** |
| `int512` / `uint512` | `i512` | 64 bytes | **16** |
| `int1024` / `uint1024` | `i1024` | 128 bytes | **16** |
| `int2048` / `uint2048` | `i2048` | 256 bytes | **16** |
| `int4096` / `uint4096` | `i4096` | 512 bytes | **16** (cryptographic modular arithmetic) |

**The alignment column is measured, not assumed** (0.9.3): the x86-64
datalayout aligns `i128` at 16 and every wider integer inherits that cap — an
executed probe put `{i8, i128}` at 32 bytes and `{i8, i256}` at 48. Three
sources previously disagreed (this document said 8; the frontend computed
bits/8, i.e. 32 for `i256`); the frontend now stores exactly this column
(`tt_int`/`tt_tbb` cap at 16), because a frontend struct offset that is not
LLVM's is memory corruption wearing a type annotation.

**Behaviors:** ordinary integer semantics at every width — overflow TRAPS
(`IntOverflow`, D-210, at every width; the wrapping family `+% -% *%` is the
modular spelling, D-312 — this sentence read "D-037 wrapping" until 1.6.1d
step 4, DEF-133), D-092 explicit widening, the D-142 division guards (zero
divisor and the structural INT_MIN/−1 check, which is width-independent by
construction).

---

## 5. Twisted Fixed-Point Types (Tier 0 layout, Tier 1 operations)

> **Deterministic arithmetic** — no floating-point non-determinism. Ideal for
> safety-critical applications (aerospace, medical, financial, navigation).
> **Twisted Fixed Point (`tfp`)** reserves a specific value (the most negative value)
> as a sticky error state. Operations resulting in undefined behavior or overflow
> resolve to this error state rather than crashing.

| Nitpick Type | LLVM IR Type | Size | Format | Alignment | Notes |
|---|---|---|---|---|---|
| `tfp32` | `i32` | 4 bytes | Q16.16 | 4 | 16-bit integer + 16-bit fraction |
| `tfp64` | `i64` | 8 bytes | Q32.32 | 8 | 32-bit integer + 32-bit fraction |
| `tfp128` | `i128` | 16 bytes | Q64.64 | 16 | native carrier (D-195; the word-struct rows were pre-D-011) |
| `tfp256` | `i256` | 32 bytes | Q128.128 | 16 | native carrier (D-195) |

**Literal syntax:** Suffix the numeric literal with the type name:
```nitpick
tfp256:pi = 3.14159265358979323846tfp256;
tfp64:half = 0.5tfp64;
tfp32:ratio = 1.5tfp32;
```

**Operations (all `tfp*` types):**
- Add/sub: same as integer add/sub on the raw representation (no shift needed)
- Mul: `(a * b) >> FRAC_BITS` (multiply raws, shift right by fractional bit count)
- Div: `(a << FRAC_BITS) / b` (shift left by fractional bits, then divide)
- Comparison: `==`, `!=`, `<`, `<=`, `>`, `>=`, `<=>` (spaceship)
  - **ERR-aware semantics (corrected at 1.3.2, D-195):** operations that
    overflow produce the `ERR` sentinel (most negative value) and it is
    STICKY; a comparison on an ERR operand TRAPS to `failsafe` (D-008 §5 —
    the NaN-style "always false/true" this row once described was rejected
    there for breaking trichotomy). `is_err(x)` is the test that looks
    without trapping.
- Remainder: `%` — the same-scale remainder, under the ERR discipline
- Unary negation: `-val` (total: the balance excludes the one overflowing value)
- ~~Shift / bitwise on the raw representation~~ — STRUCK at 1.3.2 (D-195):
  `ERR << 1` is zero, a one-instruction ERR laundry; the raw bits are not
  the value's API. Scaling is multiplication by a power-of-two constant.

**`floor` and `trunc` are METHODS on every width** (D-195 struck the
`tfp256_*` free-function family — one mechanism):
```nitpick
tfp256:x = 3.7tfp256;
tfp256:floored = x.floor();   // -> 3.0tfp256 (toward -inf)
tfp256:trunced = x.trunc();   // -> 3.0tfp256 (toward zero)
```

**Cast support:**
```nitpick
tfp32:g = 42.5tfp32;
flt64:fl  = g => flt64;         // OK — 32 raw bits fit a 53-bit mantissa exactly
tfp256:f = 42.5tfp256;
flt64:f2  = f =>! flt64;        // Q128.128 into 52 mantissa bits LOSES (corrected at 1.3.2)
int64:i   = f => int64;         // COMPILE ERROR — drops the fractional part
int64:i2  = f =>! int64;        // OK — explicit opt-in, truncates toward zero, yields 42; a truncation int64 can't hold traps CastRange (D-374)
tfp64:f64 = f =>! tfp64;        // narrowing: precision loss, so =>! is required
tfp128:w  = 1.5tfp64 => tfp128; // widening keeps every value; ERR maps to ERR
```

> A cast OUT of the family TRAPS on an ERR operand under BOTH spellings
> (D-195): `=>!` acknowledges precision loss, and ERR is not a value —
> no acknowledgment converts a taint.

> A cast out to a PLAIN INTEGER (D-374) checks ERR first (`TbbErr`), truncates toward
> zero, and traps `CastRange` (4117) when the truncation lies outside the target: never a
> wrap. The guard stands only where the truncation can leave: every unsigned target (a
> negative truncation is below it; -0.5 truncates to 0 and fits), and a signed target
> narrower than the whole part (N/2 bits for `tfpN`). `tfp32 =>! int16` and every wider
> signed target hold every value, and carry none.

**Rounding.** Every point where a `tfp` value is rounded, with its rule and its standing (rulings l.57811, l.57882):

- **Narrowing `tfpM =>! tfpN` (N < M):** to nearest, ties to even (D-386), by integer arithmetic at the source's width.
  ERR gives ERR. A value that rounds past the target's range gives ERR: +max + ½ LSB rounds to +max + 1, and −max − ½ LSB
  to its even neighbour −max − 1, which is the ERR raw value.
- **`*`:** the floor of the exact product (Mul's `>>`). Today's rule; open under DEF-802 (ii).
- **`/`:** toward zero. Today's rule; open under DEF-802 (iii).
- **`%`:** the dividend's sign (`-1.25 % 1` is −0.25, `1.25 % -1` is 0.25), following `/`. Today's rule; open under DEF-802 (iii).
- **Float entry `flt64 =>! tfpN`:** toward zero, so `0.1f64 =>! tfp32` isn't `0.1tfp32`. Today's rule; open under DEF-802 (v).
- **A literal, and `-` on a literal:** to nearest, ties to even, by exact compile-time arithmetic (D-195).
- **`tfp =>! flt32` and `tfp =>! flt64`:** to nearest, ties to even, rounded once (IEEE; rulings l.28205). `tfp64` and `tfp256`
  `=>! flt32` round once since 177d2q (DEF-770's `tfp` face); a `tfp128` ⇄ float cast doesn't link (DEF-764), and its `flt32`
  road stays open under DEF-770.
- **The integer exit `tfp =>! intN` / `uintN`** (and `frac`'s, by its whole)**:** toward zero; ERR traps `TbbErr` first, and a truncation the target can't
  hold traps `CastRange` at the pairs that can leave (every unsigned target; a signed one narrower than the whole part): D-374.

`=>` is a **compile-time error** wherever data loss is possible — not a runtime
trap and not a warning. `=>!` is the sole opt-out, and it is deliberately
greppable so an auditor can find every place a conversion was allowed to lose
information.

---

### 5a. Dimensional Analysis Type (`dim256<Unit>`)

> **Dimensional analysis is a `dim256`-exclusive feature.** Only `dim256` supports
> the `<Unit>` annotation. Narrower fixed-point types do NOT support dimensional annotations.

**A unit is an exponent vector** (D-196, 1.3.3) over the seven SI base
dimensions — mass, length, time, current, temperature, amount, luminous
intensity. A unit NAME is a name for a vector; the algebra runs on the
vectors themselves and is TOTAL, so `force * dist` IS the Joules vector
whether or not anything names it. Two `dim256` types are the same type
exactly when their vectors are equal. The DIMENSIONLESS vector is not a
`dim256` at all: it IS `tfp256`, which is why `dist / dist` is a bare
`tfp256` and why bare `dim256` (as an annotation or a literal suffix) is
refused — the dimensionless type already has a name.

**Syntax:**
```nitpick
dim256<Joules>:energy = 1000.0dim256<Joules>;
dim256<Meters>:dist   = 5.0dim256<Meters>;
dim256<Seconds>:time  = 2.0dim256<Seconds>;
```

**Named units.** The seven SI base units are compiler-declared
(`Kilograms`, `Meters`, `Seconds`, `Amperes`, `Kelvin`, `Moles`,
`Candela`); the standard derived names (`Newtons`, `Joules`, `Hertz`,
`Pascals`, `Watts`, `MetersPerSecond`, …) are PRELUDE declarations of the
same form any program can write (D-196, user-ratified — the grammar's
`unit:` production):

```nitpick
unit:Hertz = 1 / Seconds;
unit:Newtons = Kilograms * Meters / (Seconds * Seconds);
pub unit:Furlongs = Meters;   // a name is a name for a VECTOR — this one
                              // equals Meters' vector; declare it only to
                              // write it in annotations
```

The right-hand side is unit algebra only — unit names, `1`, `*`, `/`,
parentheses — evaluated at compile time. An annotation position takes a
single NAME, never an inline expression: compose in the declaration, name
the result, annotate with the name.

> **Runtime representation:** `dim256<Joules>` is IDENTICAL to bare `tfp256` at the
> LLVM IR level. The unit annotation is purely compile-time metadata — there is NO
> runtime overhead, and every D-195 `tfp256` rule (ERR discipline, saturation,
> exact literals, `.floor()`/`.trunc()`) applies unchanged.

**Dimensional algebra enforcement (compile time):**
```nitpick
// Units are tracked through arithmetic:
dim256<Meters>:dist  = 10.0dim256<Meters>;
dim256<Seconds>:time = 5.0dim256<Seconds>;
dim256<Meters>:speed = dist / time;      // ERROR: Meters/Seconds != Meters
                                          // Compiler: "dimensional mismatch: expected
                                          //   Meters, got Meters*Seconds^-1"

// Multiply creates compound units — the algebra is total, no registration:
dim256<Joules>:work = force * dist;      // OK: Newtons * Meters IS the Joules vector
```

**Rules:**
- Adding/subtracting/`%` same unit: ✅ result has same unit
- Adding/subtracting different units: ❌ compile-time error, both units shown
- Multiplying/dividing: ✅ vectors add/subtract; a bare `tfp256` operand is the
  zero vector, so scaling needs no special case; a canceled result IS `tfp256`
- Comparing different units: ❌ compile-time error (same vector: full ordering —
  a `dim256` is a number)
- `dim256<U> => tfp256`: ✅ drops the unit — always safe, a no-op at IR; ERR
  RIDES (the crossing never leaves the twisted family, so the D-144 leaving
  trap does not apply)
- `tfp256 =>! dim256<U>`: the acknowledged unit ASSERTION; without `=>!` it
  refuses — a silent unit-gain is how unit bugs are born (this replaced the
  pre-D-196 "warning" row: Nitpick has no warnings)
- `dim256<U> => dim256<V>`, `dim256<U>` ⇄ anything else: ❌ CAST_IMPOSSIBLE —
  a relabel is spelled as its two honest halves, `=> tfp256` then
  `=>! dim256<V>`
- Rendering: a dimensioned value has no `ToString` BY DESIGN — rendering drops
  the unit and drops are explicit: `&{x => tfp256}`

**In functions:**
```nitpick
func:velocity = dim256<Meters>(dim256<Meters>:d, dim256<Seconds>:t) {
    pass(d / t);    // Type error: d/t is Meters*Seconds^-1, not Meters
                    // Must declare return as dim256<MetersPerSecond> or bare tfp256
}
```

**In structs:**
```nitpick
pub struct:PhysicsBody = {
    dim256<Meters>:position;
    dim256<MetersPerSecond>:velocity;
    dim256<Kilograms>:mass;
};
```

**Type system:**
```llvm
; dim256<Joules> at LLVM IR level — identical to tfp256:
%tfp256 = type { i64, i64, i64, i64 }
; No IR difference — unit is purely a compile-time annotation on the type node
```

**Codegen note:** The dimensional annotation is attached to the AST type node.
Type checker verifies dimensional algebra. Codegen ignores it entirely.

---



## 6. TBB Types — Twisted Balanced Binary (Tier 0 layout, Tier 1 operations)

The most negative two's-complement value is **reserved as the ERR sentinel** and
excluded from the numeric range. What remains is symmetric about zero — the
"balanced" in Twisted Balanced Binary.

| Nitpick Type | LLVM IR Type | Size | Alignment | ERR sentinel | Valid numeric range |
|---|---|---|---|---|---|
| `tbb8` | `i8` | 1 byte | 1 | `-128` | `-127 .. 127` |
| `tbb16` | `i16` | 2 bytes | 2 | `-32768` | `-32767 .. 32767` |
| `tbb32` | `i32` | 4 bytes | 4 | `INT32_MIN` | `-(2^31-1) .. 2^31-1` |
| `tbb64` | `i64` | 8 bytes | 8 | `INT64_MIN` | `-(2^63-1) .. 2^63-1` |
| `tbb128` | `i128` | 16 bytes | 16 | `INT128_MIN` | `-(2^127-1) .. 2^127-1` |
| `tbb256` | `i256` | 32 bytes | 16 | `INT256_MIN` | `-(2^255-1) .. 2^255-1` |

*(A previous revision listed `tbb8` as `-128..127 (balanced)`. That is the
asymmetric two's-complement range and contradicted the sentinel rule stated
immediately below it. Corrected per D-008.)*

**Why balanced.** Excluding the most negative value makes negation and absolute
value **total**: `-x` and `x * -1` are representable for every valid `x` (there
is no `abs` function: `abs(x)` is `NITPICK-RESOLVE-002`), and
`INT_MIN / -1` — which faults in hardware on x86 — cannot arise, because
`INT_MIN` is ERR and rejected by the operand pre-check. An entire family of
asymmetry bugs is eliminated structurally.

**Behaviors:**
- **Any operation on an ERR value yields ERR.** This overrides mathematical
  identities: `ERR * 0` is `ERR`, not `0`; so is `ERR - ERR`. If an identity
  could erase ERR, sticky propagation would be defeated by ordinary algebra.
- Overflow **saturates to ERR** rather than wrapping. Out-of-range results land
  on the sentinel bit pattern naturally (`-127 + -1 = -128`).
- Division or modulo by zero yields ERR (D-007).
- **Comparison or branching on ERR traps to `failsafe`** — `bool` has exactly two
  values and cannot represent ERR, so the total rule cannot apply there. ERR
  flows through data and stops at control flow. Use `is_err(x)` to test without
  trapping, or a `pick` with an explicit `ERR:` arm.
- **Bitwise operators are rejected** on `tbb` — they can fabricate the sentinel
  (`~127i8` is `-128`) or destroy it (`ERR & 0` is `0`).
- **Casts are never straight bit operations.** The sentinel differs at every
  width, so sign-extending `tbb8` ERR yields a *valid* `tbb32` value. See
  D-008 §6. `FORMAL_DRAFT` 2.3.1 names a `tbb_widen<T>()` intrinsic for this;
  none exists (`tbb_widen` is `NITPICK-RESOLVE-002`).
- **A cast OUT of the family traps on an ERR operand under BOTH spellings**
  (D-144 as amended at 1.3.2, one rule with `tfp`): `=>!` acknowledges the
  VALUE's loss, and ERR is not a value — no acknowledgment converts a taint.
  The value itself is range-classified like any numeric pair, so `tbb64 =>
  int8` and `tbb32 => uint32` are compile errors and take the bang, exactly
  as the plain matrix spells `int64 => int8` and `int32 => uint32`. Entering,
  `=>` traps on a value with no image (the sentinel bit pattern, or out of
  range) and `=>!` saturates it to ERR — the family's own discipline, the
  reason entering is a runtime question while leaving is a compile-time one.
- **No implicit default value.** Definite-assignment analysis rejects
  read-before-write at compile time, which is stronger than any default (D-010).
  Assignment *replaces* a value, so an ERR taint is cleared by `x = 5i32`;
  stickiness governs computation, not storage.
- Used for any arithmetic that must degrade rather than trap. Function error
  codes and `failsafe`'s parameter are `Error` since D-179: a `Result`'s `err`
  read as `tbb32` is `NITPICK-TYPE-007`, and `failsafe(tbb32:e)` is
  `NITPICK-TYPE-044`.

> **To the verifier (D-278, 1.5.4b step 2; one model for `tbb`, `tfp`,
> `dim256` and the ternary kinds).** A twisted value is an unbounded `Int`
> in the carrier's range whose ERR is the carrier's most negative value — a
> VALUE the terms carry, never a side condition: `is_err(x)` is `(= x MIN)`,
> every operation is the emitter's own saturate-to-ERR `ite`, and the one
> trap the family has (`TbbErr` at a comparison or a cast out) is the
> `err-exit` obligation, one row per guard, elided where proven. A twisted
> division has no row: a zero divisor is ERR. VERIFICATION_REFERENCE §7c.


---

## 7. Exotic Types — Ternary/Nonary (Tier 0 layout, Tier 1 operations)

**What they are**, which is the part that does not depend on the machine:

| Nitpick Type | Base | States |
|---|---|---|
| `trit` | base-3 | −1, 0, 1 |
| `tryte` | base-3 | 10 trits |
| `nit` | base-9 | −4 … 4 |
| `nyte` | base-9 | 5 nits |

> `tryte` and `nyte` hold the SAME 59049 states (3^10 = 9^5), which is why
> both lower to `i16` below. An earlier revision said `nyte` = "2 nits" — a
> carry-over defect fixed at 1.3.0, along with a "(Part Q)" annotation on
> `tryte` that had no referent.

**How the BINARY rung lowers them**, which is a fact about a target and not about
the type:

| Nitpick Type | LLVM IR Type | Size | Alignment |
|---|---|---|---|
| `trit` | `i8` | 1 byte | 1 |
| `tryte` | `i16` | 2 bytes | 2 |
| `nit` | `i8` | 1 byte | 1 |
| `nyte` | `i16` | 2 bytes | 2 |

> **The two tables are separate on purpose, and the separation is load-bearing.**
>
> A `trit` is a three-state value. That it currently arrives as an `i8` is how the
> binary rung emulates one — **not what a `trit` is** — and a compiler that treated
> the two as the same thing would have baked the emulation into the type.
>
> That matters because **ternary/nonary hardware is a direction this project has**,
> not a hypothetical: a native backend would lower `trit` to a ternary machine word
> and never see an `i8`. If the representation were the identity, that backend would
> be a retrofit rather than a second lowering — which is the "bolt everything on
> afterwards" this separation exists to prevent.
>
> Practically: ternary arithmetic is checked as **ternary** in the frontend, and the
> binary emulation lives in the rung that lowers it. Nothing above the backend may
> assume `i8`.
>
> It is the same argument the escape analysis makes for writing rules ahead of the
> constructs they govern — groundwork laid before the evidence campaign closes
> (D-233) is far cheaper than groundwork added after it, since a language change
> then re-opens every touched obligation.

**The binary rung stores the VALUE** (D-197, 1.3.4): a `tryte` is its balanced
value −29524..29524 in the carrier, so balanced order IS numeric order and the
ERR sentinel is the carrier's most-negative (−128 / −32768), sticky per D-144.
The prototype's packed-trit LUT emulation is deliberately NOT carried — it is
the emulation-as-identity this section warns against. On ternary hardware both
choices dissolve: the value IS the digit string.

**Operations** (D-197):

- `+ - *` at all four types; **`/ %` at `tryte`/`nyte` only** — a three-state
  division is not an operation anyone writes, refused by name (TYPE-051).
- **Overflow past the BALANCED bound → ERR** at every width — `1 + 1` at
  `trit` is ERR exactly as `MAX + 1` is at `tbb`. (The prototype clamped a
  trit sum to ±1 while its own multiply erred; D-197's uniform rule is
  ratified and the clamp is overruled.)
- Division by zero yields ERR (D-007's twisted row); comparisons at all four
  in balanced order, with the twisted taint discipline (ERR at a bare
  comparison traps; `is_err` looks; the `pick` `ERR:` arm handles — and a
  ternary `pick` selector demands that arm exactly as a `tbb`'s does).
- **The Kleene pair, user-ratified**: on `trit`/`nit`, `&` is three-valued
  AND (min) and `|` is OR (max) — True=1, Unknown=0, False=−1, ERR sticky —
  and NOT is `0 - x`, which in balanced ternary IS logical negation. On the
  multi-digit types the operators stay refused: a digit string is not a
  truth value.
- **Digit access**: `t.trit(i)` / `n.nit(i)` — each base's own name (a
  `tryte` has trits, not nits), one integer index, bounds-checked like an
  array's (OUT_OF_BOUNDS); an ERR receiver yields an ERR digit. Index 0 is
  the least significant digit: `t.trit(i)` is the digit of weight 3^i and
  `n.nit(i)` the digit of weight 9^i, so a `tryte` holding 60 has
  `trit(0)` 0, `trit(1)` −1 and `trit(2)` 1. `.len` is the digit count
  (10/5/1) as an `int64`.
- **Literals are contextual, any base**: a ternary-typed slot takes an
  unsuffixed integer literal — `tryte:t = 42;` and `tryte:t = 1TTT0t;` are
  one value spelled two ways (D-147 folds balanced digits at scan) —
  range-checked EXACTLY against the balanced bound. `ERR` takes the slot's
  type.
  A worked example of a `trit` and a `nit` binding, with the `tri` and `non`
  suffixes (LEXICAL_REFERENCE's `TernaryLiteral` and `NonaryLiteral`):

  ```nitpick
  trit:yes = 1tri;      // 1
  trit:no  = 0Ttri;     // -1: the digit T is -1
  nit:hi   = 4non;      // 4
  nit:lo   = 0Dnon;     // -4: the digits A to D are -1 to -4
  int32:sum = (yes => int32) + (no => int32) + (hi => int32) + (lo => int32);   // 0
  ```
- **Casts**: one family within itself — value-preserving, the sentinel maps,
  a smaller-bound target trap-or-saturates (`=>` / `=>!`), and
  `tryte ⇄ nyte` (the same 59049 values) is a pure relabel. Leaving to
  int/float: ERR traps under BOTH spellings (D-144 as amended), the value
  range-classified. Entering: out-of-range traps under `=>`, absorbs as ERR
  under `=>!`. Another twisted family (`tbb`, `tfp`, `dim256`) is reached
  through the plain integer — cross-family casts do not exist.
- **`ToString`** renders the VALUE ("ERR" or the number); the balanced digit
  string is what the digit methods are for.

---


## 8. Flag Types — the bitflag families as types (D-044, D-230; landed 1.4.8)

A kernel flag word is not a number: `PROT_READ` where an `oflags` belongs
compiles as an `int32` and fails at run time as an unrelated-looking bug — the
error class D-042 closed for descriptors. D-044 settled that each family is a
**distinct type**; D-230 implemented it as **one kind, `TY_FLAGS`**, the family
carried in the type's operand window exactly as `fd`/`pid`/`tid`/`uid`/`gid`
share `TY_KERNEL`. Every family lowers to `i32`.

**Operations.** `|` combines, `&` tests, `~` complements — within ONE family,
and the result is that family. `==`/`!=` compare. There is no arithmetic, no
ordering, no `^` and no shifts (a flag set is a set of named bits, not a word
to compute with), and two families never meet: `oflags | prot` refuses
(`NITPICK-TYPE-058`), as does `O_RDONLY | 1i32` — an integer is not a member.

**Crossings.** `flags => int32` is the one outbound conversion — lossless, the
word the kernel takes, confined to syscall wrappers by being the only one.
`int32 =>! flags` is the read-back direction and an ASSERTION (the bits belong
to this family), so it takes the bang. Nothing else enters or leaves, and a
family never converts to another.

**Members.** The named bits are **prelude constants**, `pub fixed
oflags:O_RDONLY = 0i32 =>! oflags;` and so on — GENERATED into
`src/prelude/prelude.npk`'s marked region from the table below by
`gen_tables.py`, the same generator that emits the family indices
(`src/frontend/flags_families.npk`) and the builtin-type table. One
authority; a member added here exists everywhere the prelude is bound, which
is every module. A derived set is an ordinary module binding: `fixed
oflags:CREATE_RW = (O_RDWR | O_CREAT) | O_CLOEXEC;` folds (D-165).

**Families.** The four that are bitmasks by nature. D-044 listed seven;
`whence` is the prelude enum `Whence` (exactly one value per call, never
OR-ed — a flags type would admit `SEEK_SET | SEEK_END`), and `fcmd`/`advice`
are enumerations of the same shape, decided with the user's families answer
(1.4.7b's question). The family INDEX is the type's `a` operand and the order
of first appearance below; the values are Linux x86_64's.

<!-- flags:begin -->

| Family | Member | Value | Meaning |
|---|---|---|---|
| `oflags` | `O_RDONLY` | 0 | open for reading — the empty set, so `f & O_RDONLY == O_RDONLY` always |
| `oflags` | `O_WRONLY` | 1 | open for writing |
| `oflags` | `O_RDWR` | 2 | open for both |
| `oflags` | `O_CREAT` | 64 | create if absent (the `fmode` argument applies) |
| `oflags` | `O_EXCL` | 128 | with `O_CREAT`: fail if present — the atomic create |
| `oflags` | `O_NOCTTY` | 256 | never become the controlling terminal |
| `oflags` | `O_TRUNC` | 512 | truncate to zero on open |
| `oflags` | `O_APPEND` | 1024 | every write goes to the end |
| `oflags` | `O_NONBLOCK` | 2048 | non-blocking — the language's default for streams (D-071) |
| `oflags` | `O_DSYNC` | 4096 | synchronised data writes |
| `oflags` | `O_DIRECTORY` | 65536 | refuse unless a directory (`dir_list` opens with it) |
| `oflags` | `O_NOFOLLOW` | 131072 | refuse a symlink at the last component (D-054's containment) |
| `oflags` | `O_CLOEXEC` | 524288 | close on exec — every descriptor is born with it (v3 §4.3) |
| `oflags` | `O_SYNC` | 1052672 | synchronised writes, data and metadata |
| `oflags` | `O_PATH` | 2097152 | a handle to the path, not the file |
| `prot` | `PROT_NONE` | 0 | no access — the empty set |
| `prot` | `PROT_READ` | 1 | pages readable |
| `prot` | `PROT_WRITE` | 2 | pages writable |
| `prot` | `PROT_EXEC` | 4 | pages executable — W^X (MEMORY_REFERENCE) never grants it with `PROT_WRITE` |
| `mflags` | `MAP_SHARED` | 1 | writes visible to other mappers |
| `mflags` | `MAP_PRIVATE` | 2 | copy-on-write |
| `mflags` | `MAP_FIXED` | 16 | exactly this address, replacing what is there |
| `mflags` | `MAP_ANONYMOUS` | 32 | no file behind the mapping (D-044 wrote the BSD alias `MAP_ANON`; the kernel's name is this one) |
| `mflags` | `MAP_NORESERVE` | 16384 | no swap reservation |
| `mflags` | `MAP_POPULATE` | 32768 | prefault the pages |
| `mflags` | `MAP_FIXED_NOREPLACE` | 1048576 | exactly this address, refusing if occupied |
| `fmode` | `S_NONE` | 0 | no permission bits — NITPICK'S name, the kernel has none: what an open without `O_CREAT` passes (the kernel ignores it), and the empty set every `&` test compares against |
| `fmode` | `S_IXOTH` | 1 | others may execute |
| `fmode` | `S_IWOTH` | 2 | others may write |
| `fmode` | `S_IROTH` | 4 | others may read |
| `fmode` | `S_IRWXO` | 7 | others: all three |
| `fmode` | `S_IXGRP` | 8 | group may execute |
| `fmode` | `S_IWGRP` | 16 | group may write |
| `fmode` | `S_IRGRP` | 32 | group may read |
| `fmode` | `S_IRWXG` | 56 | group: all three |
| `fmode` | `S_IXUSR` | 64 | owner may execute |
| `fmode` | `S_IWUSR` | 128 | owner may write |
| `fmode` | `S_IRUSR` | 256 | owner may read |
| `fmode` | `S_IRWXU` | 448 | owner: all three — D-213's 0700 directory default |
| `fmode` | `S_ISVTX` | 512 | the sticky bit |
| `fmode` | `S_ISGID` | 1024 | set-group-id |
| `fmode` | `S_ISUID` | 2048 | set-user-id |

<!-- flags:end -->

The lowering is pinned in `tests/backend/ir_types.npk` (`i32`), the rules in
`tests/types/rejection/flags_rules.npk`, and the executed semantics — combine,
test, complement, compound assignment, both crossings, a folded module
binding, all four families — in `tests/backend/programs/flags_basic.npk`.

---


## 9. Composite Types (Tier 0 layout)

### 9.1 Structs

```nitpick
struct:MyStruct = { int32:x; int64:y; bool:flag; };
```

```llvm
%MyStruct = type { i32, i64, i8 }
; Offset 0:  i32 x      (4 bytes)
; Offset 4:  padding     (4 bytes for alignment)
; Offset 8:  i64 y      (8 bytes)
; Offset 16: i8  flag   (1 byte)
; Offset 17: padding    (7 bytes for alignment)
; Total: 24 bytes, alignment 8
```

**Field access:**
```llvm
; val = obj.y      (obj a MyStruct->: the struct is loaded whole)
%s   = load %MyStruct, ptr %obj
%val = extractvalue %MyStruct %s, 1
```

### 9.1.1 Who may touch a field: `sealed` and `hidden` (D-313, D-314; 1.5.8b step 1)

A field may say which code touches it. **"Outside" is the line a private member
draws** (MODULE_REFERENCE §3): code whose scope is not within the module that
declares the struct. A generic struct's qualifiers, and its module, are its
template's.

```nitpick
mod:bank = {
    pub struct:Acct = {
        sealed int64:bal;     // read anywhere; written only inside `bank`
        hidden int64:pin;     // neither read nor written outside `bank`
        int64:note;           // anyone
    };
    pub func:deposit = NIL(Acct->:a, int64:n) never fails { a.bal += n; pass NIL; };
};
```

- **`sealed`** refuses every WRITE from outside, `NITPICK-TYPE-079`. The write
  forms are:
  - an assignment through any path, including a part of a sealed value
    (`h.inner.x`) and a sealed field reached through a pointer;
  - a compound assignment;
  - a struct literal naming the field -- ONE report per literal, naming every
    sealed field it writes (D-337: the literal is the mistake, constructing the
    type outside the module that owns its invariants; the fix is one action,
    the owning module's constructor), where every other form is one report per
    write;
  - a `move` or `pass` out of an OWNING sealed field (the vacant value it leaves
    is a write, D-254);
  - `@` and `$$m`;
  - a call through a `Self->` receiver;
  - any operation on a stateful value, which writes through its address
    (D-266).

  A read, a copy out, a `$$i` claim (D-286 holds it read-only) and a write
  THROUGH a sealed pointer field all pass. The last is a write to the pointee,
  not to the field's own bytes; `hidden` is how a pointee is kept out of reach.
- **`hidden`** refuses every touch from outside, read or write,
  `NITPICK-TYPE-080`: a member access in any position, a struct literal naming
  it, a struct pattern binding it, and a call through a function-valued one in
  either spelling.
- **Only a field carries either.** On a local, a parameter, a module binding or
  a cast target, or both on one field, the qualifier is `NITPICK-TYPE-081`. A
  `for` binding takes no qualifier at all.
- **Sealed by definition, in every module, the prelude's included:**
  - `ptr`, `len` and `cap` of a `string`, a `cstring`, a slice and a `buffer`.
    These are the header words that say where the storage is and how much of it
    the value may touch.
  - An `OwnedFd`'s `.value`, the descriptor its drop closes.

  No module declares them, so every write form above is TYPE-079 wherever it
  appears. A header is written where its value is made, by the floor or the
  emitter. Before this rule, `s.len = 4096i64` on a six-byte string made
  `string_slice` read 96 bytes past the storage (DEF-72).
- **An `RGuard`'s `.value` is read-only at every write form** (D-056,
  `NITPICK-TYPE-007`). A shared hold is read, never written, including any part
  of the element, its address, and an exclusive claim (DEF-77).

### 9.1.2 A field's own rule: `limit<Rules>` (D-308; 1.5.8b step 6)

A field may carry a `limit<Rules>`, written where a local's is — after the
qualifiers, before the type:

```
Rules<int64>:r_level = { $ >= 0i64, $ <= 100i64 };

struct:Tank = {
    sealed limit<r_level> int64:n;
    int64:serial;
};
```

The rule is about THAT ONE FIELD: its clauses mention `$` alone, and `$` is the
field's value. Struct-wide relational rules (`$.count <= $.cap`) are decided
OUT — a write to one field would re-check a rule over the others, so a
two-field update would pass through a state the rule refuses, which is the
known type-invariant problem. Single-field rules do not have it.

- **The subject is the field's type by identity** (`NITPICK-TYPE-059`, the rule
  a limited binding already obeys): no widening and no type parameter, so a
  limited field of a generic struct's `T` refuses.
- **The rule must hold of the field's VACANT value** (`NITPICK-TYPE-077`).
  A declared-uninitialised aggregate holds the vacant value (D-225) and a
  `move` or `pass` out of the field leaves it (S-26); neither passes a write
  point, so no check would ever see that value. (D-225 writes the vacant value
  only so that a drop of the slot is safe, for a type that drops. It doesn't
  make the binding assigned: an element or field write, or a read, before the
  aggregate is assigned whole is `NITPICK-ASSIGN-001`, D-010's "no default
  value", whatever the type. `bool[4]:a; a[0i64] = true;` is refused at the
  element write; assign it whole at its declaration,
  `bool[4]:a = [false, false, false, false];`.) The constant folder decides
  the rule at the declaration with `$` bound to it — 0 for a plain integer,
  `false` for a `bool` — and a rule it cannot decide there is refused too,
  since nothing decides it later. Only a plain integer, a `bool` or a `char`
  field has a vacant value the folder holds; any other subject refuses with
  that reason.
- **The write points**, each checked after the write in EVERY build, trapping
  `LimitViolated`:
  - a struct literal's value for the field;
  - an assignment to the field through ANY path — `s.f = v`, and through a
    pointer `p.f = v`, since the rule is the field's wherever its struct lives;
  - a compound assignment, `s.f += v`.
- **A limited field has no address** (`NITPICK-TYPE-063`, the limited binding's
  rule extended): `@s.f`, `$$i`/`$$m` of it and a pointer-receiver call on it
  refuse, through a pointer to the struct as well — a write through an alias is
  one no write point sees. A write through `wild` storage is the author's
  opt-out, as for every checked property.
- **Every read is a fact**: the rule over the read's term is a hypothesis for
  every row after it. That is what the feature is FOR — to the solver a field
  read is otherwise an opaque term, so a row over `t.n + 1` could not be decided
  however the program was written.

The verified build elides a write point's check where its `limit` row
discharges, exactly as for a binding.

### 9.2 Arrays (Fixed)

> **Design Note:** Fixed arrays are **Value Types**, not references. Passing `int32[4]` to a function copies all 16 bytes. They do NOT implicitly decay to pointers like in C. If you want to mutate an array inside a function or avoid copying, you must explicitly pass a pointer to it (`int32[4]->`).

```nitpick
int32[4]:arr = [1i32, 2i32, 3i32, 4i32];
```

```llvm
%arr = alloca [4 x i32], align 4
; Element access (bounds-checked):
; val = arr[idx]
; First: bounds check idx < 4
%in_bounds = icmp ult i64 %idx, 4
br i1 %in_bounds, label %access, label %failsafe_oob
access:
  %elem_ptr = getelementptr [4 x i32], ptr %arr, i64 0, i64 %idx
  %val = load i32, ptr %elem_ptr
```

**A zero-length fixed array `T[0]` is a supported type** (stated 2026-09-25 at the
library listener's request, measured at 1.6.0 step 3g): accepted wherever `T[N]`
is, zero bytes wide (`[0 x T]`), and OWNING when `T` owns — a struct with a
`hidden string[0]` field is move-only (TYPE-046 on a copy) at no cost in bytes,
while `int64[0]` copies freely. That is how a library marks a struct move-only
without paying for a field.

`arr.len` is the count the type carries — an `int64` constant, no load
(DEF-22, 1.5.2e: the checker typed it since the array kind existed and the
emitter had no arm for it, so a local `uint8[20]` asking its length was an
internal-defect refusal where a slice asking the same compiled).

**`[]` is the zero array, where zero is a value** (D-139, bounded by D-379; landing 177d2i). An empty literal where a
fixed array type is expected is that array zeroed, lowered as `zeroinitializer`. It is legal only where all-zero bytes are a
value of the element type at every depth, by D-379's closed list. Elsewhere it is `NITPICK-TYPE-118`, one report per
construction, naming the path to the first kind whose zero is no value, and why:

```
NITPICK-TYPE-118 …: `[]` builds a `Hp[1]` from all-zero bytes, and its `[0].p` is a `int64->`, a plain pointer, which is never null (D-355) (D-379) -- write a literal with every element, or use a `T->?` element
```

The legal spellings are a literal with every element, a `T?` or `T->?` element, or, where a field is `sealed` or `hidden`
by another module, that module's own constructor. A generic is judged at each instance, from the module its body's
construction is written in. An instance's report names that construction, as `file:L:C` when it is in another file:

```
NITPICK-TYPE-118 …: this instance of `fillf` builds, at the zero construction at tests/types/rejection/zero_construction_lib_fill.npk:4:48, a `T[1]` from all-zero bytes, and its `[0]` is a `Cs`, whose `num` is `sealed` by the module `zero_construction_lib_client`, which declares `Cs` (D-313, D-314): its zero is a value that module never made (D-379) -- …
```

`tools/check` misses an instance that only another generic's body forms, which the compiler's emitter worklist refuses
(`tests/backend/rejection/zero_construction_transitive.npk`), as with TYPE-107. A known over-refusal, DEF-837: an instance
walks every type argument of the generic, so `f<T, U>`, zero-filling only `T`, is refused at `f<int64, int64->>`.

**An array's length reads no size of a type that holds a type parameter** (D-383; landing 177d2p). The size of a type that
holds a type parameter, an unbound `Self` or a projection is not a constant: an array's length, a `comptime` value or an
`assert_static` that reads one is `NITPICK-TYPE-004` (`NITPICK-TYPE-069` for `assert_static`) at the size expression, since the
generic's body is checked once with `T` unbound and the size would be 0 there. A pointer or a slice of `T` has its own size.
Read the size at run time instead, in an `if` or a variable: `#size_of<T>()` as a run-time value is right at every instance.
The sentence printed is D-222's for now; D-383's own sentence is open (rulings l.56123 item 4, l.56663 item 4):

```
NITPICK-TYPE-004 …: an array size must be an integer constant expression; a name folds only if it is a module-level `fixed` binding (D-222)
```

**A size is read laid out, in any order** (DEF-920; landing 177d2p). `#size_of` of a concrete type lays the type out before it
folds, so a struct or an enum declared later, an enum declared first and a generic instance first met in a signature or a
pointer field read their true size. A size that depends on itself, directly or through a type it holds or measures, is
`NITPICK-TYPE-004` with its own sentence, and so is a layout nested past 64 sizes (D-064).

### 9.2.1 Slices (Unsized Arrays)

`T[]` is a **slice** — a non-owning view of contiguous elements (D-070).

```llvm
%slice = type { ptr, i64 }    ; data, element count — 16 bytes, align 8
```

- **Indexing is bounds-checked against the runtime `len`**, trapping to
  `failsafe` exactly as a fixed array's static check does. This is where
  out-of-bounds detection comes from, and it is why pointers carry no bounds
  metadata (D-038).
- **An index is an integer of at most 64 bits** (a wider one is `NITPICK-TYPE-007`), and it
  widens to 64 bits by its own signedness: a `uint8` 200 is element 200, an `int8` -56 is out
  of bounds. The same holds for a range's bounds, and for every indexed type (DEF-440, DEF-457).
- **`.len`** is available on every slice.
- **Every built-in length lies in `[0, 2^47]`, and the verifier knows it**
  (D-308 §7; landed 1.5.8b step 6c). A `string`'s, a `cstring`'s, a slice's
  and a `buffer`'s `.len` (and `.cap`) come from a block the allocator holds at
  or below the CEILING (MEMORY_REFERENCE §3), from a source that is, or — for
  the two producers that take the length FROM THE CALLER, `string_from_bytes`
  and `#wild_slice` — from a guard the emitter writes at the call (`0 <= len <=
  2^47`, one unsigned compare, trapping `OutOfBounds` outside it; a narrow count
  is widened by its sign first). Because no program may write a header (§9.1.1,
  D-313), the fact is sound, and the encoder pushes it at every read — so
  `s.len + 1` cannot overflow an `int64` and its row discharges where an opaque
  field read left it open. The prelude's `List` carries the same bound as a
  field rule, `limit<ListLen>` on `count` and `cap` (D-308 §6), checked after
  every write inside the prelude and a fact at every read; a program that
  reaches those writes names `(LimitViolated)` in its `failsafe`.
- **A slice is a second-class borrow** (D-004): it passes down the call stack,
  and up only when rooted at a parameter (D-138 (2); a slice of a local
  returned is `NITPICK-BORROW-001`); it cannot outlive the storage it views,
  and cannot cross a thread spawn (`NITPICK-BORROW-004`), though it may be held
  across an `await` or passed to an awaited call (D-180).
- **`fixed T[]` is the READ-ONLY VIEW** (D-348 (ii), D-350, D-351; 1.6.1e landing
  103): the same `{ ptr, i64 }`, the same borrow, fewer rights. A plain `T[]`
  converts to it wherever one is expected -- an argument, a field, a return, a
  `List<fixed T[]>` element -- and it converts back to nothing (`NITPICK-TYPE-007`
  naming the rule; a cast in either spelling `NITPICK-TYPE-032`). A write through
  it is `NITPICK-TYPE-086` and the address of its element `NITPICK-TYPE-071` in
  whatever slot it sits: the type carries the promise the binding's `fixed` made
  (§26). It is PRODUCED by a `fixed` binding of slice type, by ranging `fixed`
  storage (`ARR[lo...hi]` over a `fixed` array, a slice held in a `fixed`
  aggregate, a `fixed` `List` or -- since landing 128, D-341 -- a `fixed`
  `buffer`), by reading a slice off a `fixed` struct, and by `string_bytes`
  (always: a string's bytes are read through the bridge and written by nothing).
  In a bare type position -- a type argument, a function type's parameter, a return
  type, a grouped element `(fixed T[])[]` -- `fixed` precedes a slice type and
  nothing else (`NITPICK-PARSE-013`). An impl's slice parameter is `fixed` exactly
  where its trait's is (`NITPICK-TYPE-014`, TRAITS_REFERENCE §3): a caller through
  the bound reads the trait's signature.

Constructed by ranging a fixed array or another slice — `arr[0...n]` — a
`List` (`l[lo...hi]`, D-314 §2) or a `buffer` (`b[lo...hi]`, a `uint8[]`; D-341,
landing 128), or from a raw pointer and a length with
**`#wild_slice<T>(ptr, len)`**. That form is deliberately parallel to
`#wild_ptr<T>(addr)` (D-019): an unverifiable extent is as privileged as an
unverifiable address, and as greppable. *[2026-10-17, landing 128 (D-341): a
`#wild_slice` VIEWS the storage its pointer names, as `string_from_bytes` does
(the reference's Views marker on its row, D-249) -- over a managed header's
`.ptr` (`#wild_slice<uint8>(x.ptr, n)`) it is a borrow of `x`, frozen while it
lives (D-325) and refused at a `pass` out of `x`'s frame; over a bare `wild`
pointer it views the pointee and freezes nothing of the frame. The words "in
`wild` context only" were struck by D-315.]* *[1.6.1e landing 177c, DEF-423's W3: the operand takes its written cast now, `#wild_slice<uint8>(x.ptr =>! wild uint8->, n)`,
and the view stays rooted at `x` through it (BORROW-015 at an assignment over `x`).]*

*[2026-12-23, DEF-808:]* **A range view's twisted end holding ERR traps `TbbErr`**, asked before the
fit, as a `for`'s end is (CONTROL_REFERENCE §2.3). It trapped `OutOfBounds`, the fit's own error, read
off the carrier.

`T[]` **never owns**. Growable owning sequences are a library concern, per D-041.

A slice does not cross an `extern` boundary as a view — nothing
address-shaped crosses a driver interface at all (D-149). A byte-slice
parameter in an `extern` block means a SIZED PAYLOAD the Bridge copies into
the ring outbound and copies-then-validates inbound.

### 9.3 Enums (Tagged)

```nitpick
pub enum:Color = { Red = 0i32; Green = 1i32; Blue = 2i32; };
```

```llvm
; Enum values are plain i32 constants
; Color.Red = 0, Color.Green = 1, Color.Blue = 2

; Tagged enums with payloads:
; enum Shape = { Circle(flt64); Rect(flt64, flt64); };
%Shape = type { i32, [2 x i64] }  ; tag + payload slot: [N x iK], K = the WIDEST
; payload's alignment in bits, N covering the widest size (0.9.2) — making the
; element BE the alignment is what keeps an 8-byte payload off odd addresses;
; the earlier [4 x i8]+[16 x i8] example had struct align 4 and was misaligned.
; `enum =>! intN` reads the TAG (slot 0) at every shape. The other direction is
; SCOPED BY SHAPE (D-140; scoped here 2026-09-25, DEF-101): a TAG-ONLY enum takes
; `intN =>! enum`, which manufactures a tag (an assertion, hence the bang; `=>`
; is TYPE-009), while a PAYLOAD-CARRYING enum like this `Shape` admits neither
; spelling (TYPE-032) -- there is no payload to manufacture.
; Note: The compiler explicitly inserts padding arrays to ensure that 
; payload extraction does not cause unaligned reads/segfaults on strict architectures.
```

**A variant's explicit value (DEF-193, 2026-10-01).** A variant's tag is the integer LITERAL its
declaration gives — `Late = 9i32;` — and its POSITION among the enum's members where it gives none:
`enum:Flat = { A = 0i32; B = 1i32; Late = 9i32; };` is 0, 1, 9, and `enum:Plain = { A; B; C; };` is
0, 1, 2 (a mix of the two spellings is refused: below). The declaration is held to that rule, and
what it cannot honour is `NITPICK-TYPE-093`, at the value:

- **a value that is not a bare integer literal** — `X = 7i32 + 1i32`, `X = BASE`, `X = -3i32`,
  `X = 'a'`. Nothing evaluates an expression there, and until this check the variant silently took
  its position (`X` above was 0). Parentheses build no node, so `(5i32)` is the literal; a macro
  invocation that EXPANDS to a literal is one; the literal's own suffix is not read — the tag is an
  `int32` whatever the suffix says.
- **a value outside `[0, 2^31 − 1]`** — the tag is an `i32`, and a larger literal was truncated into
  it.
- **a tag another variant of the enum already has**, reported at the LATER variant and naming the
  earlier — two valued variants, or a valued one and an unvalued one whose position it equals
  (`{ A; B = 0i32; }`, and `{ A = 1i32; B; }`, whose `B` is its position, 1). The two were one value
  to `==`, and a `pick` naming both reached `llc` as a duplicate case.

- **a mix of valued and unvalued variants** (D-342 R1, 2026-10-01; landing 106) — `{ A = 5i32; B; }`
  makes `B` 1 (its position) where a reader from C or Rust expects 6, the look-alike trap the
  language's renaming rule exists to remove. AN ENUM VALUES EVERY VARIANT OR NONE: the first variant
  whose spelling differs from the first variant's is refused, once, and a mixed enum's unvalued
  variants take no part in the tag table (the position they would get is the mistake already
  reported). An enum with a payload variant can value none, since a payload variant takes no value.

A refused value takes no part in the duplicate check (one mistake, one report — D-240); a variant
that carries a payload takes no value at all (`Some(T) = 4i32;` does not parse). What a value may be
beyond a bare literal — a constant expression, a negative tag — was **S-122**, settled by D-342 as
R1: a bare non-negative `int32` literal and nothing else (R2, constant-expression values, is a
feature nothing in the tree, the libraries or the applications needed among 455 existing values).

**A generic enum is a family, exactly as a generic struct is (D-261, 1.5.2c).**
`enum:Opt<T> = { Some(T); None; };` is a template; `Opt<int32>` and
`Opt<string>` are instances, each with its own identity (D-090), its own
header (`%"…Opt<int32>" = type { i32, [1 x i32] }`), its own layout and its own
owning bit — `Opt<string>` owns and drops its payload, `Opt<int32>` is a tag
and four bytes — because EVERY read of a variant's payload type binds the
instance's arguments to the declaration's parameters through the one binding a
struct's field walk uses (`bind_instance`): the layout, the pattern bindings, the
constructor's payload checks and the emitter's payload slots, which
construction, `pick` binding and the generated drop body read from one function.
**The instance of a constructor or a bare variant reference** (`Opt.Some(3i32)`,
`Opt.None`) is the EXPECTED type when that is an instance of the same
declaration — an annotated binding, a parameter, a return, a payload, a field,
a `give` — else INFERRED from the payload arguments by the generic call's own
unifier (`Some(T)` against an `int64` teaches `T`; an argument that takes its
type from context, an unsuffixed literal say, teaches nothing — D-108's rule),
else refused: `NITPICK-TYPE-022` naming the parameter, with the advice to
annotate. A payload-less variant of a generic enum therefore takes its
instance from the annotation — `Opt<int32>:o = Opt.None;` — having nothing to
infer from. An inferred instance is recorded and judged exactly as an
annotated one (TRAITS_REFERENCE §3.3: `Opt<Point>` under `enum:Opt<T: Pr>` is
TYPE-017 where `Point` lacks `Pr`). In pattern position a bare variant is read
against the selector and is never typed as a value. A non-generic enum binds an
empty window, so nothing about it changed. Until 1.5.2c the form parsed and
meant nothing (OPEN_DECISIONS DEF-20).

---

## 10. Pointer & Reference Types (Tier 0)

| Nitpick Syntax | LLVM IR | Description |
|---|---|---|
| `T->` | `ptr` | Pointer to T |
| `any->` | `ptr` | Type-erased pointer |

> **Pointer Syntax Rule:** Nitpick exclusively uses the `->` operator for pointer types (`int32->`). The C-style `*` pointer syntax (e.g. `void*`, `char*`) is **forbidden everywhere** — the former `extern`-block allowance died with in-process FFI (D-149): an `extern` block is a driver interface written entirely in Nitpick types, and there is no C ABI to maintain.
> - `@var` = address of
> - `<-ptr` = dereference pointer
> - `ptr.field` = unified member access (automatically dereferences if pointer)

All pointers are **thin** — a single machine word, LLVM opaque `ptr` at the IR
level, carrying **no bounds metadata** (D-038). The distinction between wild and
borrow pointers is enforced entirely by the type checker; the LLVM IR is
identical.

> `FORMAL_DRAFT` 15 §15.1.3 claims `int8->` is a *fat* pointer carrying bounds
> metadata. **Struck.** Second-class borrows (D-004) and generation-counted
> `Handle<T>` already close the dangling and use-after-free classes statically, so
> runtime metadata would pay twice — at the cost of C ABI compatibility, two to
> three words per pointer on the numeric hot path, and turning part of
> `--verify-memory` into a runtime guarantee rather than a static one.
> No `--guard-pages` option exists for overrun detection around `wild`
> allocations: `npkc` refuses the argument (`unknown argument`).

**Indexing a pointer** (`p[i]`) is the i-th `T` in memory from `p`: pointer
arithmetic, unchecked, since a thin pointer carries no bound. **So it belongs to
`wild` (D-038, D-355; 1.6.1e landing 177c, DEF-425):** a plain
pointer's `p[k]` and `@p[k]` are refused unless `k` is the constant 0
(`NITPICK-TYPE-106`), and a pointer of `wild` provenance keeps them. Indexing agrees now: a plain pointer's `p[k]` past 0 is TYPE-106. A plain pointer left null by an unwritten `$$m` claim still reads with no bound (DEF-470, 177d). **It is refused
where the pointee is itself indexed** (1.5.8b step 1b, `NITPICK-TYPE-082`).
That covers an array (`int64[8]->`), a slice (`T[]->`) and a `List<T>->`. For
those, `p[i]` has a second reading, the pointee's own element, which is almost
always the one meant, and a slip between the two was an unchecked wild access
that type-checked. D-098 auto-dereferences only where there is one reading
(`.`). Here the element is spelled `(<-p)[i]`, one level brought back.

**A header's `x.ptr[i]`** (`x` a `string`, `cstring`, `buffer` or slice, in a `wild` slot or not, or a pointer to one;
1.6.1e landing 177c, DEF-425; one predicate, `header_ptr_read`, since the rebuild's R3): a READ is the header's own checked index, with no source
change. The index is evaluated first, then `len` and `ptr` are loaded, as a `List`'s
element is, and past the bound it traps `OutOfBounds`. The bound is per kind: a
`cstring` is `i <= len`, because it has a terminator; a `string`, a `buffer` and a
slice are `i < len`. It carries a `bounds` row, the proof `x[i]` uses. A WRITE FORM OR AN ADDRESS, whatever
the path below the element: `x.ptr[i] = v`, `@x.ptr[i]`, `$$i` and `$$m` of it, a pointer receiver, a `move` or a `pass` out, is `NITPICK-TYPE-106`: write `x[i]` (a `string`'s bytes
are written by nothing). A header in a `wild` slot is no exception: `w.ptr[i]` and `w[i]` are the same checked read, so an empty or null block traps.
When `i` makes a call, or is anything else but an integer literal, a name, a path, `<-p`, an index, a two-operand operator or a cast of those, `x.ptr[i]` stands only over a header whose own storage can't die under
the index: a by-value local, parameter or module binding, or a field or frame-array element of one, no node of the path of pointer type. Anywhere else, behind a pointer, a `List`'s or slice's element, a `pick`'s binding or a value no name holds, it is TYPE-106:
by the time it loads the header can be gone, and loading it first reads a freed block if the index re-assigns the string. A name doesn't help inside a callee. Compute the index first, `int64:i = ...;`. With a constant index every header stays legal.

**A header's `.ptr` has five uses** (I3, 1.6.1e landing 177c's rebuild; DEF-425, DEF-264). With no cast, and `x.ptr` in that position with only parentheses around it, it is:
(1) the base of an index; (2) an operand of a comparison (`==`, `!=`; an ordering is TYPE-008 as any pointer's); (3) the operand of `=>!`;
(4) an argument the `wild` door's W3 admits (MEMORY_REFERENCE's 177c note); (5) an argument of `sys`, a kernel register, when the header isn't `fixed`:
a `fixed` header's `.ptr` there is the write D-287 refuses, spelled `fv.ptr =>! uint8->`. **Anything else is `NITPICK-TYPE-106`,** unless the slot's own code comes first: `<-x.ptr` read or written,
`x.ptr.f` read or written, a receiver, a checked cast's operand, an arm of a ternary, `??` or `?|`, `move`, `give`, `discard(x.ptr)`. A header's own write forms keep TYPE-079: `x.ptr = v`, `@x.ptr`, `$$m x.ptr`, one report each.
A user struct's field named `ptr` isn't a header. So a `fixed` header's `.ptr` enters no write form without a written `=>!`.
*[The sentence "A pointer to a scalar or a struct keeps its indexing", here from 1.5.8b
step 1b, came out at landing 177c (management_14's rulings §2). It let a plain pointer
run over the stack with nothing written. The rebuild changed more than this paragraph's two sentences, I2's "not in a `wild` slot" and "Over a header in a `wild` slot, `.ptr[i]` is `wild`'s index, unchecked", which came out at R3: this paragraph gained its write forms, R14's sentence and I3's five uses; the D-038 sentence above lost "the only unbounded road" and gained "Indexing agrees now" with DEF-470's clause; and W3's text gained "the argument itself, parentheses only" at R1 (BUILTIN_REFERENCE above §1's table, MEMORY_REFERENCE's 177c note, D-223's note). W2's text stands as first written, W2 (e) true since R1 stopped W3's role at every transparent form.]*

---

## 11. Optional & Result Types (Tier 1 — Written in Nitpick)

### 11.1 Optional\<T\> (T?)

```llvm
; T? = { i1 has_value, T value }
; Example: int32?
%Optional_i32 = type { i8, i32 }   ; i8 for has_value (padded from i1)
; .has_value at offset 0 (1 byte)
; padding: 3 bytes
; .value at offset 4 (4 bytes)
; Total: 8 bytes

; int32?:a = NIL;    = { i8 0, i32 0 }      ; zeroinitializer -- the value half is ZEROED, never undef
; int32?:b = 42i32;  = { i8 1, i32 42 }
```

> **Lowered at 1.0.7, compiler-known exactly as `Result<T>` is.** `ll_type`
> answers `{ i8, T }`; `NIL` where an `Optional` is expected lowers to
> `zeroinitializer` (the earlier comment's `undef` is struck — a defined byte is
> what the `fail` desugar already chooses for a `Result`'s value half, and what
> a verifier can reason about); the wrap from `T` is built at every slot by the
> emitter's one slot helper (`emit_fit`, 1.0.6e); `== NIL`/`!= NIL` is a tag
> test in either operand order; `??` evaluates its default only on the empty
> path; `?.` yields `zeroinitializer` of the result type when empty and wraps
> the field when present — or stores it as it is when the field is itself an
> `Optional`, the flattening rule below. No library struct declares it: D-099
> strikes its readable members, and a struct whose fields are not members would
> be the kind of special case the blueprint rule forbids.

**There is no constructor, and none is needed (D-099).** An `Optional<T>` is built
by writing the value; it is emptied by writing `NIL`. That is the pair the
language has always had — **`NULL` is no pointer, `NIL` is no value** — and §27 is
the authority on both.

| Written | Is |
|---|---|
| `int32?:a = NIL;` | empty |
| `int32?:b = 42i32;` | holding `42i32` |
| `a == NIL`, `a != NIL` | the test |
| `a ?? d` | the value, or `d` |
| `a ??! Ident` | the value, or a trap with the named identity (D-360, 1.6.1e landing 120; S-137): `?!`'s twin at the other wrapper, through `npk_raise`, so `failsafe` names the identity as it names `?!`'s |
| `a?.f` | the field, still wrapped |
| `int32->?:p = NIL;`, `p = @x;`, `p ?? @d`, `p?.v` | **the pointer that may be absent (D-355, 1.6.1e landing 119)**: a plain `T->` always points at something, except DEF-470's unwritten `$$m` (open, 177d), so "maybe no pointer" is `T->?` -- `NIL` when empty, `== NIL` the test, `?? @d` the pointer or a default, `p?.v` a field of the pointee, still wrapped (`?.` reaches a field, never a method: a `Self->` method on the pointee is called on `p ?? @d` or, with no default to offer, on `p ??! Ident` -- the pointer, or a trap with the named identity: D-360, landing 120, which settled S-137). Lowers as `{ i8, ptr }`; the escape analysis sees a borrow inside it as it sees the bare pointer's. `NULL` into a `T->?` is NITPICK-TYPE-096 (it built a present optional holding a null pointer until landing 119). |
| `pick (a ?? d) { … }` | the arms, over the value or the default — a `pick` never selects on the `Optional` itself (D-260, TYPE-065) |

> *[2026-10-31, 1.6.1e landing 175, DEF-408:]* **`a?.f` is a struct's STORED field, and a member the compiler COMPUTES is `NITPICK-TYPE-102` through `?.`** -- `o?.len`, `o?.cap`, `o?.ptr`, `o?.value`, `o?.err`, `o?.is_error`, `o?.num`, a `Guard`'s or an `OwnedFd`'s `o?.value`. The emitter typed every such read by the `?.` node's own `Optional` type and stored the raw member at the Optional's base, so a present `string?`'s `o?.len` read a wrong value on every compiler before 175 (twelve kinds; a `frac32?`'s `o?.num` emitted IR `llc` refuses). Unwrap first (`?? d`, `??! Ident`) or test (`!= NIL`), then read the member. A TEMPORARY restriction (D-099's dated note), lifted by DEF-408's emitter fix after landing 180; a struct's field through `?.`, by value or through a pointer, is right and stays open.

> *[2026-11-01, 1.6.1e landing 177a, DEF-419:]* `?.` off a value built where it stands -- a `pick`, or an operator with one as an arm -- is `NITPICK-TYPE-105`, as `.` and an index are there (`?.` needs an `Optional`, so off a literal it is `NITPICK-TYPE-007` first). MEMORY_REFERENCE's "What reaches a move slot" has the rule and what a lent `string?` parameter can still do.

**No `pick` selects on an `Optional` (D-260, 1.5.2c; `NITPICK-TYPE-065`).** An
`Optional` has no arms of its own — no constructor, no readable members, one
implicit wrap — so `pick (o) { (Ordering.Less) { … } }` over an `Ordering?` is
refused by name at the selector, in the statement form and in the expression
form, before the arms are read. The value is reached with `??` (`pick (o ??
Ordering.Equal) { … }`) or tested with `== NIL`. Until 1.5.2c the checker
admitted the bare form and the emitter met it as an internal defect
(OPEN_DECISIONS DEF-19).

`T?` and `Optional<T>` are **one type with two spellings**, so every rule below
applies to both — a rule written at one of them could be stepped around by using
the other.

The wrap from `T` to `Optional<T>` is the **one implicit conversion in the
language**. It applies wherever a value meets a slot — a declaration's
initialiser, a call argument, `pass`, a `Result{…}` field, an unwrap's default —
and nothing else is coerced: no implicit widening (D-092), no numeric conversion,
no pointer decay. A `NIL`-**typed value**, which is what `drop f()` yields, is
deliberately *not* accepted; `drop` produces `NIL` precisely so that using a
discarded outcome as a value is an error.

> ⚠️ **`Some(42)` was struck (D-099).** It appeared in this IR comment and
> **nowhere else** — no grammar production, no keyword, no AST node, and no trace
> in the prototype. A replacement literal form `Optional{…}` was then drafted and
> **also struck**, for the same reason: it was an invention arrived at by symmetry
> with `Result{…}` rather than by looking for what already built an `Optional`.
> `tests/special/test_nil_optional.npk` in the prototype had the answer.

**An `Optional` has no readable members.** `.has_value` and `.value` are IR field
names, not source-level members — neither exists in the prototype's source
surface. `.has_value` duplicates `== NIL`, and `.value` is the unchecked read the
wrapper exists to prevent; `??`, `??!` and `?.` are the accessors that cannot be wrong (`??!`'s absence is a trap with a named identity, never a read, D-360).

**Two inner types are refused**, both naming a state nobody can write down:

- **`NIL?`** — `NIL?:x = NIL;` is ambiguous between empty and holding `NIL`'s one
  value.
- **`Optional<Optional<T>>`** — the inner absence is unreachable, since `x = NIL`
  sets the outer tag. The postfix form cannot even be lexed: `??` is one token, so
  `int32??` reads as `int32` followed by the null-coalesce operator. **`?.`
  flattens** rather than manufacturing the type behind the rule's back.

### 11.2 Result\<T\>

> **EVERY function in Nitpick returns `Result<T>`** except `pub func:main` and
> `pub func:failsafe` (which return raw `int32` and use `exit()`).
> This is NOT optional — the compiler enforces it. `<T>` is implied from the
> function's declared return type.

**Struct definition (canonical field names):**
```nitpick
struct<T>:Result = {
    T:value;        // Success value (zero-initialized if error — see fail desugar)
    Error:err;      // 0 = no error. The DOMAIN is typed now (D-179): the prelude declares system, users declare their own, the sign is an encoding detail.
};
```

**LLVM IR layout:**
```llvm
; Result<T> = { T value, i32 error }
; Example: Result<int32>
%Result_i32 = type { i32, i32 }
; .value at offset 0
; .err at offset 4 (Error, 4 bytes)
; Total: 8 bytes, align 4
```

**Creating Results — `pass` / `fail` / explicit `return`:**

| Syntax | Desugars to | Notes |
|---|---|---|
| `pass(retVal);` | `return Result{value: retVal};` | Success path (`err` omitted = the zero) |
| `fail(errCode);` | `return Result{err: errCode};` | Error path — `errCode` must be non-zero and non-ERR (`value` omitted = the zero) |

> **A literal writes ONE field: the both form is retired (2026-10-30, landing 171, DEF-373).** A third row stood here,
> `return Result{err: errCode, value: retVal};` -- "(literal, no desugar) | Special: return both value AND error" --, and the
> `fail` row's desugar named both fields (`Result{err: errCode, value: zero}`). The author retired the both form on 2026-10-30
> (relayed by management_7 at 06:03): a `Result` literal writes `value` or `err`, never both, and the long form stays only as the
> literal spelling of `pass` and `fail`. A literal naming both is `NITPICK-TYPE-101` at the literal. What it did before: the value
> was copied into a `Result` whose error no caller can read past (`NITPICK-TAINT-001`, `NITPICK-TYPE-042`) and which nothing
> dropped -- a LEAK of an owner on every caller error road (peak_live 44 -> 4,004 at N = 1000 in a loop cell, `t171/both/`; no
> trap, no wrong read), and a named value's copy there was DEF-371's dangling copy. The case it served, a fallback that carries
> a notice, is a success value carrying its own warning field. The row is removed and the `fail` desugar respelt.

> **The suffixes here read `0i32` in an earlier revision**, from before D-069
> settled the field as a `tbb32`, and then `0tbb32`. D-179 typed the field
> `Error` (the struct definition above), so neither suffix is the zero: the rows
> omit `err` for it, and a `tbb32` reading `.err` is `NITPICK-TYPE-007`.

**Either field may be omitted**, and each defaults to the zero for its side. That
is not a convenience: it is what makes the two desugars above expressible as
literals, since `pass` writes only `value` and `fail` writes only `error`. **Field
order is free** — the names are matched, so `Result{value: v, err: e}` and
`Result{err: e, value: v}` are the same node.
[2026-10-30, landing 171: a literal writes ONE field since DEF-373 retired the both form -- `NITPICK-TYPE-101`
for `Result{value: v, err: e}` in either order --, so the order sentence describes the retired form; the parser still reads
both fields in either order and forwards them, and the typer refuses them.]
[2026-12-03, landing 177d2i: leaving BOTH fields out makes an OK carrying `T`'s zero, which is D-379's zero construction, so
`Result{}` is `NITPICK-TYPE-118` where all-zero bytes are no value of `T` at some depth (§9.2). `Result{err: e}` is not a zero
construction and is unaffected: its value half is neither read nor dropped.]

**There is no `is_error` field to write** (D-069). It is derived on every read.

> ### The error state is stored once (D-069)
>
> `is_error` was previously a **stored** `bool` alongside `error`, encoding the
> same fact twice with no invariant relating them — `{err: 0, is_error: true}`
> and `{err: 5, is_error: false}` were both constructible and neither had a
> defined meaning. The field is removed.
>
> **`r.is_error` remains valid source** as a derived accessor for
> `r.err != 0i32`, so existing `pick(r.is_error)` code is unaffected. The fact
> is now computed rather than stored, and so cannot contradict the field it
> summarises.
>
> The error field's value space is total: `0` is success, positive codes are user
> errors, negative codes are system errors, and `INT32_MIN` — `tbb32`'s ERR
> sentinel — is **unconstructible**. Building a `Result` whose code is ERR, or
> whose code is `0` on a failure path, traps to `failsafe` where it would be
> built: an error the caller cannot identify defeats the discipline that forces
> the caller to handle it.

**Unwrapping / accessing Result values:**

The compiler WILL NOT allow accessing `.value` without first checking `.is_error`
(or using one of the bypass operators). Available strategies:

| Operator | Syntax | Shorthand | Behavior |
|---|---|---|---|
| Fallback | `expr ?\| defaultVal` | — | If error, use default value (a bare `?` is `NITPICK-PARSE-011`, D-175) |
| Null coalesce | `expr ?? defaultVal` | — | **On an `Optional`, not a `Result`** — if it is `NIL`, use the default (D-099) |
| Emphatic unwrap | `expr ?! errCode` | — | If error, triggers failsafe (Layer 3) |
| Emphatic coalesce | `expr ??! Ident` | — | **On an `Optional`** -- if it is `NIL`, triggers failsafe with the named identity (D-360, 1.6.1e landing 120) |
| Raw unwrap | `raw(expr)` or `raw expr` | `_!` | Extract `.value` of a `never fails` call; on a may-fail call it is `NITPICK-TYPE-042` (D-163) |
| Drop | `drop(expr)` or `drop expr` | `_?` | Run a `never fails` call for its effect; on a may-fail call it is `NITPICK-TYPE-042` (D-163) |
| Discard | `discard(param)` | `_~` | For unused variables/params — semantically different from `drop` |

> **`raw` vs `drop` vs `discard`:** These are three DISTINCT concepts:
> - `raw` = unwrap a `Result<T>`'s value. **D-163 (settled; the licence is ON — `NITPICK-TYPE-042`)**: licensed only
>   on a call whose callee is `never fails` — a checked, zero-cost unwrap, not a
>   bypass. A may-fail call uses `relay` / `?!` / `?| d` / `is_err`.
> - `drop` = the "void call": run a `never fails` function whose success type is
>   `NIL` (D-163). It no longer discards an error — a may-fail call is `relay`ed,
>   `?!`-trapped, or `?| NIL`-swallowed; a never-failing VALUE is `discard(raw f())`.
> - `discard` = "I have this value/param and will not use it" — takes a VALUE,
>   never a `Result` (D-089/D-163).
>
> Everything above is CURRENT: the contract, the statement closed list
> (`TYPE-039`), the `defer` rule (`TYPE-040`), and the licence itself —
> an unlicensed `raw`/`drop` is refused with `TYPE-042` since 1.1.2.

**Driver-interface (`extern`) behavior (D-149):**
```nitpick
extern:"storage_driver" = {
    func:db_open = int64(Bridge->:b, int8[]:path, Duration:within);
};
```
A method takes `Bridge->` first and its `Duration` deadline last (D-055), and
returns `NIL`, `int32` or `int64`, the v1 wire vocabulary (D-190). The `opaque`
wire-handle tier is reserved (`NITPICK-EXTERN-001`), and a builtin's name, such
as `open`, cannot name a method (`NITPICK-RESOLVE-001`).

> **ALL functions (including `extern` driver methods), except `main` and
> `failsafe`, return `Result<T>`** — and for driver methods no per-function
> contract is written, because the WIRE has a universal failure convention:
> every dispatch returns status plus payload, and timeouts, driver death,
> and protocol violations arrive as uniform negative codes in the D-141
> error space. In-process C FFI does not exist; the history below explains
> the shape this section used to have.

> ### The D-002 era, kept for the record
>
> When in-process C linkage was still the plan, a C call's failure could not
> be inferred from its type (C has no universal failure convention), so
> D-002 required every `extern` declaration to state its own contract —
> `fails on result < 0i32 with errno`, `never fails` — and made omitting it
> a compile error, so silence never became a silent `Ok`. D-149 removed
> in-process FFI entirely; the contracts went with it, their PRINCIPLE (a
> foreign failure always arrives as an errored `Result`) now delivered by
> the wire protocol itself. The contract grammar remains parsed and is
> refused by the checker with D-149 named.

---

## 12. Handle & Arena Types (Tier 0 layout, Tier 1 operations)

### 12.1 Handle\<T\>

```llvm
; Handle<T> = { u64 index, u32 generation }
%Handle = type { i64, i32 }
; .index at offset 0 (8 bytes)
; .generation at offset 8 (4 bytes)
; padding: 4 bytes
; Total: 16 bytes, alignment 8
```

### 12.2 arena\<T\>->

```llvm
; arena<T> is made by arena_make(cap), its element taken from the annotation
; (BUILTIN_REFERENCE §1): arena<int64>:a = arena_make(4i64);
; the runtime returns the arena by value:
declare { ptr, ptr, i64, i64, i64 } @npk_arena_make(i64, i64)   ; (stride, cap)
```

---

## 13. Atomic Types (Tier 0 — Native LLVM IR)

`atomic<T>` emits native LLVM atomic IR — no C shims, per the zero-dependency constraint. All high-level methods enforce **SeqCst** ordering (D-016); weaker orderings are reachable only through low-level compiler intrinsics.

| Operation | LLVM IR |
|---|---|
| `a.load()` | `load atomic i32, ptr %a seq_cst` |
| `a.store(v)` | `store atomic i32 %v, ptr %a seq_cst` |
| `a.swap(v)` | `atomicrmw xchg ptr %a, i32 %v seq_cst` |
| `a.fetch_add(v)` | `atomicrmw add ptr %a, i32 %v seq_cst` |
| `a.fetch_sub(v)` | `atomicrmw sub ptr %a, i32 %v seq_cst` |
| `a.compare_exchange(exp, des)` | `cmpxchg ptr %a, i32 %exp, i32 %des seq_cst seq_cst` |

---

## 14. SIMD Types (Tier 0 — LLVM Vector Types)

For example (the rule for every instance is the note below the table):

| Nitpick Type | LLVM IR Type | Size | Alignment |
|---|---|---|---|
| `simd<flt32, 4>` | `<4 x float>` | 16 bytes | 16 |
| `simd<flt64, 2>` | `<2 x double>` | 16 bytes | 16 |
| `simd<int32, 8>` | `<8 x i32>` | 32 bytes | 32 |

> **Implemented at 1.3.1 (D-194).** Elements: the integer widths 8..64,
> signed and unsigned (`int8`…`int64`, `uint8`…`uint64`), `flt32`/`flt64`,
> and `bool` (comparison results must be bindable); lanes
> 2..64, total ≤ 64 bytes; alignment = next power of two ≥ size, capped 64.
> `simd(…)` constructs annotation-directed — N components, or ONE that
> splats. The annotation is the declared `simd<T, N>` type of the slot the
> value fills (a binding's, an assigned binding's, a parameter's), which gives
> the element and the lane count:
> `simd<flt32, 4>:v = simd(1.0f32, 2.0f32, 3.0f32, 4.0f32);` is N components,
> `simd<flt32, 4>:h = simd(0.5f32);` one, splatted. With no such type,
> `simd(…)` is `NITPICK-TYPE-001`.
> Operations are elementwise on identical types (`+ - * / %`; and
> `& | ^ << >>` on integer lanes); comparisons yield `simd<bool, N>`;
> `v[i]` is a bounds-checked lane place; `.len` is the lane count. Integer
> vector division carries D-007 as ANY-LANE checks (zero → DivByZero,
> INT_MIN/−1 → DivOverflow). Reductions are methods — `.sum()/.min()/.max()`
> on numeric lanes, `.all()/.any()` on `bool` lanes — lowered as ordered
> extract-and-fold chains: float `.sum()` is deterministic BY CONSTRUCTION,
> and nothing lowers to a libcall. Casts are elementwise under the scalar
> rules and never change N. Shuffles are OUT by decision (D-194): no
> consumer in evidence.

> **To the verifier (D-282, 1.5.4b step 4).** A `simd<T, N>` value is N
> scalar terms under its element's theory and no term of its own; a
> division's any-lane guard is ONE `div-zero` row (and one `div-min` for a
> signed element) over the lanes' conjunction, a shift's one `shift-range`
> row — VERIFICATION_REFERENCE §7c. A `simd` division arms `DivByZero` by
> its ELEMENT's kind (DEF-37, 1.5.4b step 4b): integer lanes do, float lanes
> do not. **Since 1.5.4e (D-284):** an integer lane's `+ - *` and an
> integer `.sum()` trap `IntOverflow` as their scalars do — the vector
> overflow intrinsics any-lane, the fold through the scalar `+` — where a
> bare vector `add` had wrapped since 1.3.1 (DEF-38); and the compound
> spelling `v op= w` lowers through the same vector path with its guards
> (DEF-39: it was EMIT-002).

---

## 15. Vector / Matrix / Tensor Types (Tier 1 — **library**, not keywords)

| Nitpick Type | Backing | Layout |
|---|---|---|
| `vec2` | `simd<flt64, 2>` | 16 bytes |
| `vec3` | `simd<flt64, 3>` | 32 bytes |
| `vec4` | `simd<flt64, 4>` | 32 bytes |
| `matrix<T>` | `{buffer, int64, int64}` (cells, rows, cols; `lib/ntensor.npk`, §25) | 40 bytes |
| `tensor<T>` | `{buffer, int64, int64[9]}` (cells, ndims, dims; `lib/ntensor.npk`, §25) | 104 bytes |

> **These are LIBRARY types and are not keywords** (D-135). They were keywords, and
> `vec2` was backed by a **struct** `{flt64, flt64}` — which is the shape that does
> *not* reach an LLVM vector register, so the keyword form was the slower one. §14's
> `simd<T, N>` is the primitive and these are built on it.
>
> A library cannot declare a type whose name is a keyword, so the removal is what
> makes them writable at all rather than a tidying-up.
>
> `matrix<T>` and `tensor<T>` are heap-backed containers — a pointer, a shape — with
> nothing SIMD about them, so they were library types by construction whatever the
> spelling said.

---

## 16. Function Types (Tier 0)

```llvm
; func:add = int32(int32:a, int32:b) { ... };
define { i32, i32 } @add(i32 %a, i32 %b) {   ; D-069: {value, error} — the stored is_error flag was removed; .is_error derives as error != 0
  ; Returns Result<int32> by default
  ; {value, error} — error is tbb32 (i32), NOT a pointer payload.
  ; The stored is_error flag was removed by D-069; r.is_error is derived.
  ; See §11.2; the {T, void*, i8} form is rejected (D-005).
}

; A `never fails` function keeps the same return: no Result elision is emitted.
; func:add_nf = int32(int32:a, int32:b) never fails { ... };
define { i32, i32 } @add_nf(i32 %a, i32 %b) {
}
```

---

## 17. Future\<T\> — **internal lowering artifact, not a user type (D-058)**

> **Not surface syntax.** Nothing in the language produces a `Future<T>`:
> `await f()` yields `T` directly, and spawning via `drop work()` discards the
> result. It cannot be named in a signature or held in a variable. The IR shape
> below is documented in `CONCURRENCY_REFERENCE.md` §2.4, where the `@llvm.coro`
> lowering is described; it is retained here only so the layout has one
> authoritative statement.
>
> Making it user-visible would require committing to composition, cancellation,
> polling, and a lifetime story for a suspended coroutine frame — and would force
> an answer to `Future<Result<T>>` versus `Result<Future<T>>`, which staying
> internal avoids entirely.


```llvm
; future<T> is a coroutine handle + result slot
%Future = type { ptr, ptr }  ; {coroutine_handle, result_slot}
```

---

## 18. dyn Trait — Dynamic Dispatch (Tier 1)

**One data word and ONE VTABLE WORD PER TRAIT** — `(N+1) x 8` bytes (D-159).
The 16-byte shape below is the single-bound case, not the general one; a
multi-bound `dyn` built at 16 bytes leaves every vtable pointer after the first
with nowhere to live.

```llvm
; `dyn A` — the fat pointer: {data_ptr, vtable_ptr}
%DynTrait = type { ptr, ptr }

; `dyn A & B & C` — one vtable word per bound, 32 bytes
%DynABC = type { ptr, ptr, ptr, ptr }

; Vtable: function pointers in TRAIT DECLARATION ORDER (D-158), one per
; declared method, each an adapter thunk compiled against the concrete type
%Describable_vtable = type { ptr }  ; one method → one fn ptr
```

The bounds are **canonically ordered by trait name at type interning**, so
`dyn A & B` and `dyn B & A` are one type with one layout and every vtable
word's slot is a compile-time constant. Widening (`dyn A & B` → `dyn A`) is a
value rebuild copying the data word plus the retained bounds' words; there are
no runtime tables and no prefix/subview scheme. `TRAITS_REFERENCE.md` §5.3 is
the fuller statement.

---

## 19. Dimensional Types (Tier 1)

Dimensional analysis types carry unit metadata at compile time only.
At runtime they are the same as their base numeric type.

```nitpick
// (An earlier draft showed `int32<Meters>` unit-annotations here; D-036
// rejected value-generic units on plain integers — this section awaits the
// dimensional types' own design.)
// At LLVM IR level: just i32
```

Supported unit dimensions (compile-time annotations only):
- `Joules`, `Meters`, `Seconds`, `Newtons`, `Kelvin`
- Arithmetic across dimensions is validated at compile time (e.g., `Meters/Seconds` = velocity)

---

## 20. frac<N> — Rational Fraction Types (Tier 1)

> **Missing from earlier docs, recovered from codebase.** Fraction types with
> whole number, numerator, and denominator components. Useful for exact arithmetic
> without floating-point rounding.

| Type | Whole | Numer | Denom | Total Size |
|---|---|---|---|---|
| `frac8` | int8 | int8 | uint8 | 3 bytes |
| `frac16` | int16 | int16 | uint16 | 6 bytes |
| `frac32` | int32 | int32 | uint32 | 12 bytes |
| `frac64` | int64 | int64 | uint64 | 24 bytes |

```llvm
; frac32 LLVM IR layout: struct { i32 whole, i32 numer, i32 denom }
%frac32 = type { i32, i32, i32 }
```

**The function family above became OPERATORS at ratification** (D-196 batch's
D-198, landed 1.3.5) — the blueprint's one-mechanism rule — and normalization
is AUTOMATIC after every operation, never a call:

- **Operators are `+ - * /` and the comparisons, exactly** — no `%`, no
  bitwise. Same-width only. Negation is unary `-` (through the same core).
- **The invariants hold after every operation** (D-347, landing 97): denom >
  0; |num| < denom; gcd(|num|, denom) = 1, and denom = 1 when num = 0;
  **whole and num never have opposite signs** (one may be zero); and **the
  value is whole + num/denom in every case** — so whole is the value
  truncated toward zero, the fraction carries the value's sign as well, and
  one value has ONE form: −1 3/8 is {−1, −3, 8}, −3/8 is {0, −3, 8} however
  it was computed. "Call `frac_simplify` yourself" was a latent-ERR
  generator and is gone. *[Until landing 97 this read "num ≥ 0 when whole ≠
  0; the sign rides whole (or num when whole = 0)" — the floor form, in which
  −1 3/8 was {−2, 5, 8} and printed "-2 5/8", and −3/8 had two stored forms
  (DEF-231).]*
- **ERR** is `{minN, minN, 0}` canonically, and `is_err` answers the
  disjunction — whole or num at the width's most-negative, or denom 0 — so a
  partially-forged state reads as ERR too. Sticky, D-144 discipline;
  division by an exact zero yields ERR (D-007's twisted row); a tainted
  operand at a comparison traps (−4100); overflow during normalization — a
  reduced form that still exceeds the width — is ERR: the family's promise
  is "exact or ERR", never "rounded".
- **No literals** — `int => frac` is the lossless entry (`{v, 0, 1}`) when the
  integer is narrower than the `frac`, and a ratio is division. A SAME-WIDTH
  `intN => fracN` is `NITPICK-TYPE-009`, unless its operand is a constant whose
  value fits, because a `frac`'s whole is balanced and the width's most negative
  value has no place in it; `=>!` is the road, and turns that value into ERR
  (D-380). *[The same-width rule added at landing 177d2v2's record,
  2026-12-21; D-380 landed with 177d2o.]* No `pick` selectors — ERR is the only nameable case,
  and `is_err` is the look.
- **Members `.whole` / `.num` / `.denom`** are read-only component views
  (values, not places — the invariants cannot be broken through them), and
  they are the READABLE parts (D-347): `.whole` is the value truncated
  toward zero, `.num` is signed like it, so `whole + num/denom` is the value
  with no special case — −1 3/8 answers −1, −3, 8. A member standing where a
  place is needed — `f.num = …`, `f.whole += …`, `@f.denom`, `$$m`/`$$i`,
  `move(f.num)` — is `NITPICK-TYPE-024` by name (DEF-238, 1.6.1e landing 111):
  a frac is written whole, by its arithmetic or a cast.
- **Casts**: widths widen `=>`, narrow `=>!` (absorbing as ERR when the
  reduced form does not fit); `frac =>! flt64` rounds (the acknowledged
  form — this section's old `frac_to_flt64` implied a checked conversion,
  corrected at ratification); `frac =>! intN` truncates toward zero (the whole)
  and traps `CastRange` when the whole doesn't fit the target (D-374: every
  unsigned target, and a signed target narrower than the `frac`'s width); ERR
  traps under BOTH spellings on any exit; a float never enters, and the
  other twisted families are reached through the plain integer.
- **`ToString`**: the mixed number, the sign shown ONCE — "3 1/3", "-2 5/8"
  (which is −2.625, as a reader takes it), "-3/8", "0", "ERR": the whole
  carries the sign and the fraction beside a nonzero whole is printed as its
  magnitude (D-347); a fraction with no whole carries its own. `Debug` prints
  the same. *[Until landing 97 the stored parts were printed as they were, so
  −1 3/8 printed "-2 5/8" (DEF-231).]*
- **The implementation is the PRELUDE's** (1.3.5): one `int256` core —
  `npk_gcd256`, `npk_frac_norm`, the four operations, `cmp` — with the
  width's bounds as parameters; the emitter unpacks, calls, and repacks.
  The arithmetic a verifier reads is Nitpick source, not hand IR.

---

## 21. complex<T> — Generic Complex Number (Tier 1)

Generic complex number type with real and imaginary components.

```nitpick
complex<flt64>:z = complex(3.0f64, 4.0f64);  // 3 + 4i (this line spelled `3.0flt64` until landing 116: a type's name is no suffix, LEX-009)
```

```llvm
; complex<flt64> layout: struct { double real, double imag }
%complex_flt64 = type { double, double }
```

**The function family above became OPERATORS AND METHODS at ratification**
(D-199, landed 1.3.6):

- `T` ∈ {`flt32`, `flt64`, `tfp32`, `tfp64`} exactly, gated at resolution.
- **Construction is `complex(re, im)`**, type-directed from a `complex<T>`
  slot (the `simd(…)` shape); there are no literals and NO CASTS in either
  direction — element conversions happen at the components.
- **Operators `+ - * /`, same-type only.** Float division is SMITH'S
  algorithm — the naive formula's denominator c² + d² overflows at
  |denominator| ≈ √max, a silent-wrong-answer class — and flt32 computes in
  flt32 (no double-rounding through a wider width). tfp elements use the
  direct formulas THROUGH the language's own tfp operators, and any
  component ERR canonicalizes to BOTH components ERR after every operation.
- **No order** — the complex numbers have none (mathematics, not policy);
  `==`/`!=` are per-component, IEEE on floats (a NaN component makes `==`
  false, `!=` true) and taint-trapping on tfp (D-008 §5). No `pick`
  selectors; `is_err` reads the pair disjunction on tfp elements and
  refuses on float elements (a float carries NaN, not ERR).
- **Methods**: `.re()` `.im()` `.conj()` `.abs2()` on every element type;
  `.abs()` on FLOAT elements only (`llvm.sqrt` is an instruction there; a
  fixed-point square root has no consumer). `.abs2()` is the total
  magnitude-squared everywhere.
- **`ToString`**: "3.0+4.0i" / "3.0-4.0i" for `complex<flt64>`, via the element's own rendering; a tfp
  ERR pair renders "ERR".
- **The arithmetic is the PRELUDE'S**, per element type, in Nitpick — the
  tfp bodies get Q scaling, saturation and stickiness from the operators
  themselves, and Smith's branches read as source, not hand IR.

---

> **Memory Model Note (string, buffer):**
> Nitpick supports multiple memory spaces: managed/`stack` (default, scope-determined), `wild` (unmanaged C-like memory), and `wildx` (JIT executable memory). There is no `gc` space and no collector (D-003).
> By default, `string` and `uint8[]`-backed storage are scope-managed (stack-allocated where escape analysis permits, otherwise arena- or `wild`-backed with a determined owner). A `buffer` is MANAGED heap storage (1.3.7): its scope-exit drop is the reclaim, and there is no `buffer_free` — manual release is the `wild` regime's spelling, not this type's. No pin operator is needed: nothing relocates memory implicitly, so a pointer taken for FFI stays valid for the lifetime its owner guarantees (D-020).

## 22. binary — **REMOVED (D-074)**

`binary` was `{ ptr, i64 length }` — an immutable, zero-copy-sliceable blob.

**D-070 defines a slice as `{ ptr, i64 len }`.** Identical layout, identical
non-owning behaviour, identical sub-ranging. The remaining difference was
immutability, and that is a **binding** property in Nitpick rather than a type
property, so an immutable byte view is `fixed uint8[]`.

> **Note (2026-10-08, 1.6.1e landing 98 — D-348 (i), DEF-230):** it is one now. Until this landing `fixed` on a
> slice fixed the view's HEADER and not the bytes (D-287's reading: the storage a slice views is not the binding's
> own), so a callee declaring `fixed uint8[]:v` wrote `v[0] = 9` into its caller's bytes in silence (the library
> listener's F-047). A write through a `fixed` slice — an element, a compound assignment, a sub-range's element, a
> slice held in a `fixed` aggregate or declared a `fixed` field — is `NITPICK-TYPE-086`, and `@`, `$$i`/`$$m` or a
> pointer-receiver call on an element is `NITPICK-TYPE-071`, each with the view's own sentence (§26). What step (i)
> left — a `fixed uint8[]` handed to a PLAIN `uint8[]` parameter whose callee writes — step (ii) closed at landing 103
> (D-350, D-351): `fixed T[]` is a TYPE a plain view converts to and never back (§9.2.1), so the immutable byte view
> this decision promised is one the compiler keeps on every road a view takes.

Redundant twice over. `binary` and its seven `binary_*` operations are removed;
use `uint8[]`. `buffer` (§23) is retained, because a slice cannot own and the
owning byte container is what a read fills and a write drains.

> §24 is absent. It is where `stream` presumably belonged — a `BuiltinType`
> keyword that was never defined. D-074 returns it to userland along with
> `process`, `pipe`, `debug`, and `log`; the I/O model is `IO_REFERENCE.md`.

---

## 23. buffer — The Managed Owning Byte Cell (Tier 0) — as landed, 1.3.7 (D-200)

The **owning** byte container — mutable heap storage with exactly one owner. A
slice (`uint8[]`) cannot own, which is why this type survives D-074's removal
of `binary`. It landed in 1.3.7 as the mechanism D-200's containers presume:
`matrix<T>`/`tensor<T>` own their cells through a `buffer` field, and the 1.2
managed regime reclaims it at scope exit.

```llvm
; buffer layout: struct { ptr data, i64 length, i64 capacity }
; Same layout as string — but typed differently (no encoding assumption)
%buffer = type { ptr, i64, i64 }
```

```nitpick
buffer:buf = buffer_new(1024i64);          // 1024 zeroed bytes, len == cap
<-(#ptr_add<int32>(buf.ptr =>! wild int32->, 0i64)) = 42i32; // a typed write, the general way; the cast is W3's (DEF-423)
int32:back = <-(#ptr_add<int32>(buf.ptr =>! wild int32->, 0i64));
uint8:b0 = buf.ptr[0i64];                  // the header's own checked read (DEF-425, §10): `OutOfBounds` past `len`
buf[1i64] = 7u8;                           // the CHECKED byte place (D-341, landing 128): bounds-checked against len
uint8[]:head = buf[0i64...4i64];           // the CHECKED byte view: lo <= hi <= len, a borrow of buf (D-249), frozen (D-325)
```

The surface, exactly (1.3.7 landed this MINIMALLY):

- `buffer_new(n)` — `int64 → buffer`, **never fails**: `n` zeroed bytes with
  `len == cap == n`; `n <= 0` is the EMPTY non-owning buffer (null ptr,
  `cap == 0`), an answer rather than an error (the header's `ptr` is a wild
  place: `b.ptr != NULL` is a wild pointer's question and stands under D-355,
  landing 119; `b.len`/`b.cap` are the emptiness a program reads). Allocation failure traps
  (D-150). The count is `int64` by declaration — a signature-less builtin
  adopts nothing (the `sys` rule).
- Members `.ptr` (`uint8->`, of WILD provenance: the allocator's block pointer, so it
  enters a plain binding only as `b.ptr =>! uint8->`, D-361, landing 121; that provenance is for `NULL` and the plain slots: a `wild` slot takes it uncast only by DEF-423's W3, MEMORY_REFERENCE's 177c note; its five uses are §10's), `.len`, `.cap` — the string's trio with the
  string's meanings; `cap == 0` is the same ownership bit, so the drop body
  is SHARED with the string's.
- The **scope-exit drop is the reclaim** (D-183): a buffer is move-only
  (TYPE-046), rides a channel whole under the send's `move`, and needs no
  `free`.
- **Checked byte access (D-341, landing 128):** `b[i]` is the `uint8` PLACE --
  readable, writable (`b[i] = v`, `b[i] += v`), claimable (`$$m b[i]`) --
  bounds-checked against `len` with the slice's guard (`OutOfBounds`, one
  unsigned compare) and the slice's `bounds` row (a length read off a binding is
  one term, so a loop over `b.len` proves its accesses); `b[lo...hi]` is the
  `uint8[]` VIEW of bytes `lo…hi-1`, checked `lo <= hi && hi <= len` (the
  inclusive `b[lo..hi]` views bytes `lo…hi`, and its `hi` must be below `len`),
  borrowing the buffer (D-249) and freezing it for the
  view's lifetime (D-325); a `fixed` buffer's range is the read-only view
  `fixed uint8[]` (§9.2.1) and its element is written by nothing (TYPE-086); a
  plain by-value `buffer` parameter is lent, so its element is not written
  either (TYPE-085); `p[i]` on a `buffer->` is refused as a pointer's index is
  for an array, a slice or a `List` (TYPE-082: write `(<-p)[i]`). Every rule
  follows the `List`'s (D-314 §2); the element is the byte, never a wider type.
- Typed access at another width is `#ptr_add<T>` + `<-` — the general mechanism the Bridge
  already exercises (D-187). The result stays in the manual regime (D-361, 1.6.1e
  landing 121): dereferenced in place as above, or stored in a `wild` binding, it
  needs nothing; written into a PLAIN pointer binding, parameter or field it is
  `NITPICK-TYPE-097` unless spelled `#ptr_add<T>(…) =>! T->`, the crossing. Its operand
  is a `wild` slot, so a header's `.ptr` takes its written cast there, `buf.ptr =>! wild T->`
  (`NITPICK-BORROW-011` otherwise; 1.6.1e landing 177c, DEF-423's W3: it has no count, so the
  header's `.len` can't bound it); a view over the cast stays rooted at the header.
- `==` refuses as the string's does (D-169): the trio would compare the
  address, not the bytes.
- **`.clone()` is the explicit second owner** (DEF-921; the author's decision
  of 2026-12-08, amending D-258): the prelude's `impl:buffer:Clone`, beside the
  string's (D-183), makes a fresh `buffer_new(self.len)` and copies the `len`
  bytes by one `mcpy` into the fresh header's own `.ptr` with its own `.len` as
  the count, checked equal to `self.len` first (a disagreement traps), so it
  writes nothing past the fresh body and reads nothing past the original's.
  The copy owns its own body (setting its byte leaves the original's); the
  empty buffer clones to the empty buffer, and an allocation failure traps as
  `buffer_new`'s does (D-150). No failure reaches the caller beyond those
  traps, so a program that clones names no new `failsafe` arm. A derived
  `Clone` copies a `buffer` field or payload member-wise by it, as it does a
  `string`'s; no other trait derives over a `buffer` (DERIVE-006).

**Deliberately NOT landed** (the earlier draft rows, superseded by decision):
the per-width `buffer_write_i8/…/read_i64` verb family (a second copy of
`#ptr_add`), `buffer_free` (the managed drop IS the free; manual reclaim is
the `wild` regime's spelling), `buffer_resize`, and `buffer_bytes` (a borrow
of the body — nothing needs it yet; add by decision when a consumer exists).
*[2026-10-17, landing 128 (D-341): the borrow of the body landed as the range,
`b[lo...hi]` (`b[0i64...b.len]` is the whole body), when nitpick-time's byte sink
became its consumer; the verb family, `buffer_free` and `buffer_resize` stay
struck.]*

---

## 25. The Library Tier: nvec / ntensor (Tier 1 — Written in Nitpick) — as landed, 1.3.7 (D-200)

None of these are compiler types. D-200 ratified them as LIBRARIES —
`lib/nvec.npk` and `lib/ntensor.npk`, ordinary Nitpick over `simd<T, N>`
(1.3.1) and `buffer` (§23) — and 1.3.7 landed them exactly so.

### vec2 / vec3 / vec4 — `lib/nvec.npk`

Structs of one `simd<flt64, N>` field, with constructor FUNCTIONS
`vec2_of/vec3_of/vec4_of` (D-185 — the language has no static methods; the
bare names are the structs'). Methods, all `never fails`: lane reads
`.x()/.y()/.z()/.w()`, `.dot(o)` (the elementwise product's `.sum()` — the
1.3.1 ordered reduction), `.length2()`, `.length()` (`#sqrt` — the
square-root instruction on `flt32`/`flt64`, `#` being the compiler-directive
sigil (BUILTIN_REFERENCE §4, D-020); the instruction because a hand-rolled
Newton iteration computes a subtly DIFFERENT number), and `.cross(o)` on `vec3` alone — the one dimension where
it means what it says.

### vec9 — nine named fields

```nitpick
pub struct:vec9 = {
    flt64:m00; flt64:m01; flt64:m02;
    flt64:m10; flt64:m11; flt64:m12;
    flt64:m20; flt64:m21; flt64:m22;
};
```

Matrix SEMANTICS, not a lane vector (D-200): `mRC` = row R, col C, with
`vec9_id()` and `.mul(o)` — the 3×3 product, the one operation the semantics
name.

### matrix\<T\> / tensor\<T\> — `lib/ntensor.npk`

`matrix<T>` is `{ buffer:cells; int64:rows; int64:cols; }` with
`mat_of::<T>(rows, cols)` (zeroed birth) and bounds-checked `.get(r, c)` /
`.set(r, c, v)` — the bounds are LIBRARY refusals (`fail BadIndex` /
`BadShape`, ntensor's own declared errors); the buffer body is in-bounds by
construction. `tensor<T>` is `{ buffer:cells; int64:ndims; int64[9]:dims; }`
— ONE allocation, **rank capped at 9** (Nikola's manifold by construction),
dims INLINE, row-major strides computed on access, shapes handed to
`tensor_of::<T>(dims)` as an `int64[]` slice. Dimensions are `int64` (D-200:
Nikola-scale tensors against a 2^31 ceiling is a foreseeable regret). Both
containers OWN their cell through the buffer field, so the 1.2 managed
regime reclaims them with no code in the library.

### tmatrix / ttensor — instances, not types

D-200's own words: "the same containers over `tryte`". `matrix<tryte>` and
`tensor<tryte>` are the spellings; the ternary family's twisted semantics
(ERR on overflow, D-197) ride through the container unchanged.

---

## 26. `fixed` — the immutability keyword

> There is **one**, and it is `fixed`. `const` was retired from the language at
> 1.4.2c; the history is at the end of this section because `const` is what a
> reader arriving from another language will look for.

`fixed` means **this value is written once and never again.** The write may
happen at compile time or at run time — that is the point of it, and the half
most languages make hard.

**Every position, one meaning:**

```nitpick
// A module binding. Its initialiser is the only place it can be written
// (D-165), it must be a compile-time constant, and D-211 requires the keyword.
pub fixed int32:MAX_SIZE = 1024i32;
pub fixed string:VERSION = "1.0.0";

// A local, written where it is declared...
func:f = NIL() never fails {
    fixed int32:cap = 100i32;
    // cap = 200i32;        // NITPICK-ASSIGN-002
    pass NIL;
};

// ...or written ONCE, LATER, from a value nothing knew at compile time.
// This is the case other languages make you work around.
func:g = int32(int32:seed) never fails {
    fixed int32:derived;
    derived = raw compute(seed);   // the one write, at run time
    // derived = 0i32;             // NITPICK-ASSIGN-002
    pass derived;
};

// A struct field, written when the aggregate is constructed and never after —
// including through a pointer.
pub struct:Config = {
    fixed string:name;
    int32:value;
};

// A parameter the callee may not reassign.
func:greet = NIL(fixed string:name) { pass NIL; };
```

**Diagnostic:** every one of these is `NITPICK-ASSIGN-002` — one question, one
code, whatever the position. A reader filtering a log is asking the same thing
each time.

> **Note (2026-10-08, 1.6.1e landing 102 — DEF-248):** the parameter position was promised here and enforced by nothing until
> this landing: `func:g = int32(fixed int32:n) never fails { n = 2i32; pass n; };` compiled and answered 2. A whole-binding or
> compound assignment to a `fixed` parameter is `NITPICK-ASSIGN-002` now; a plain or `move` parameter may be re-assigned
> (DEF-124). A `fixed` view parameter's bytes are D-348's (landing 98; step (ii) makes `fixed T[]` a type).

**Through a slice** (D-348 (i), 1.6.1e landing 98): a `fixed` slice binding, a
slice declared a `fixed` field, or a slice held in a `fixed` aggregate is
READ-ONLY THROUGH IT — the bytes it views are written by no path that spells
`fixed`. An element write, a compound assignment and a sub-range's element are
`NITPICK-TYPE-086` (the code a write into a part of a `fixed` binding carries,
DEF-106); the address of an element — `@`, `$$i`/`$$m`, the implicit address a
pointer-receiver call takes — is `NITPICK-TYPE-071` (D-287's: an address of fixed
storage). Reading, ranging and passing the view on are free.

**And the view's TYPE carries the rights** (D-348 (ii), D-350; 1.6.1e landing
103): a `fixed` binding of slice type has the type `fixed T[]`, the read-only
view (§9.2.1), so the bytes stay unwritable wherever the view goes -- a plain
`T[]` parameter refuses it (`NITPICK-TYPE-007`), a plain field or return refuses
it, a `List<fixed T[]>` element or a generic cell holding it is written through by
nobody (`NITPICK-TYPE-086`), and an impl of a trait whose method takes `fixed
uint8[]` declares the parameter `fixed` too (`NITPICK-TYPE-014`). The reading is
D-074's completed: for a scalar `fixed` says the value never changes; for a view
the value is the view, its header and the bytes it shows, and the type says the
second half. A `fixed` parameter of any other type keeps its type and may not be
reassigned (`NITPICK-ASSIGN-002`, DEF-248). What R1 does not spell is a
RE-POINTABLE binding of a read-only view: walk a view by an offset, or with a
`for`. `fixed` before a slice type in a bare position (`List<fixed uint8[]>`, `func
NIL(fixed uint8[])`, `= fixed uint8[](…)`) is the type's spelling; before any other
type there, `stack` on a return, and `fixed` on a cast target are
`NITPICK-PARSE-013`.

**And the value need not be known at compile time.** Where you want to say it
*is*, wrap the initialiser: `comptime(…)` refuses an expression that does not
fold (`NITPICK-TYPE-004`), so the claim is checked where you wrote it.

```nitpick
fixed int32:ok = comptime(2i32 * 3i32);        // accepted
fixed int32:no = comptime(raw runtime_val());  // refused: does not fold
```

**IR representation.** A local `fixed` is an ordinary `alloca` + `store`; the
immutability is the checker's, and no LLVM attribute is needed because nothing
can emit a second write. A module binding lowers to `@"npk.<module>.name" =
constant <T> <v>` — read-only memory, since D-165 already requires the
initialiser to be a compile-time constant and D-211 requires the keyword, so
every module binding qualifies. The keyword is required with or without an
initialiser: a bare `int64:counter;` is NITPICK-TYPE-055 (DEF-250, 1.6.1e landing
114 -- until it landed the check was asked only of a binding WITH an initialiser,
and the bare one lowered to a `constant` the program then wrote: a fault at -O0, a
deleted store at -O2).

**What the initialiser may be, by the binding's type** (D-165; DEF-179 and DEF-197,
1.6.1e):

| The binding's type | The initialiser |
|---|---|
| a plain integer, `bool`, `char`, `string`, a flag family | any constant expression the compiler computes: literals, the operators, other module bindings, `comptime(…)`, a `comptime func:` |
| `flt32`, `flt64`, a `tfp` width, `dim256<U>`, a `tbb` width, the ternary family | a **written** value: a literal, a negated literal, `ERR`, another module binding of that type, or `comptime(…)` of one of those (a `flt32` since landing 88: LLVM spells a `float` constant by its bits unless the decimal is exact, and the compiler makes the bits itself now, DEF-203) |
| a non-generic enum | a payload-less variant (`Ordering.Less`), `comptime(…)` of one, or another module binding of that type -- the variant's TAG, the declared literal where one is given (D-356, landing 123; NITPICK-TYPE-035 from D-338's landing until then). A generic enum's variant is not folded (its instance is not in the expression) and is not a constant |
| a struct, an array | a literal whose every member is one of the above, or another module binding of that type (followed to its initialiser: DEF-202, landing 108 -- until then a reference to an aggregate binding was refused, by the sentence that listed it as legal) |
| an `Optional`, a pointer | `NIL`; `NULL` for a `wild` pointer only (`fixed wild int64->:P = NULL;`, D-355); or another module binding of that type (DEF-202) |

The second row is the rule's point. The compiler computes constants in the plain
integers, exactly at the width (D-310); a float's arithmetic rounds, a fixed-point
value's and a `tbb`'s and a ternary's saturate to a sticky ERR, and those are the
RUN TIME's operations — so a constant of one of those families is the number its
literal is, carried as the literal's text to the one conversion a literal in a
function body goes through (`float_round` for a float, `tfp_q_decimal` for a
fixed-point value), and an expression over them is
`NITPICK-TYPE-035`: "written, not computed". `fixed flt64:TAU = 6.283185307179586f64;`
is the spelling; `2.0f64 * PI` is computed in a function. Whether the compiler should
ever compute in these families is **S-125**.

A folded name has its binding's declared type (DEF-198): `fixed int64:BIG = 5000000000;`
read as `comptime(BIG)` is an `int64`, and an `int32` slot refuses it as it refuses
the plain read (`NITPICK-TYPE-007`); an untyped `comptime(…)` value takes its slot's
width only if it fits there (`NITPICK-TYPE-031`).

---

### Why `const` is not in this language

`const` was Nitpick's first deliberate rename (see `rename` in DECISIONS). The
objection was never the concept, it was that the word means something different
in every language that has it — the reference, the referent, both, or neither —
and yields spellings like `const const T`. `fixed` was introduced to mean one
flat thing: **the value never changes, ever**, nothing qualified.

`const` survived for a while as a C-interop spelling inside `extern { }` blocks,
and then as an unenforced module-scope alias for `fixed`. Both justifications
are gone: **D-149 removed in-process FFI entirely**, so there is no C ABI to be
compatible with (`extern` returned at 1.1.13c as driver-wire stubs, which carry
no C types), and the module-scope alias was one meaning with two spellings
chosen by context — the blueprint rule's own target.

**Giving it a second, real meaning was considered and declined** (1.4.2c). The
candidate was "the value is known at COMPILE time", C++'s `constexpr`. It was
declined for two reasons: the claim already has a checked spelling —
`comptime(…)` around the initialiser — and naming that keyword `const` would be
exactly the C collision the rename principle exists to prevent, since it would
carry C++'s meaning rather than C's. The general rule that decided it: **let an
author declare intent the compiler cannot infer; do not add a keyword for
structure it already derives and already lets them assert.**

`const` is not a reserved word. Following D-088's precedent — "a reserved word
naming nothing costs a user an identifier and gives a reader a keyword they
cannot look up" — it is an ordinary identifier again.

---

## 27. Special Values: void / any / NULL / NIL / unknown


> **These are frequently confused. This section is the authoritative reference.**

### `NIL` — No Value

**`NIL` and `NULL` are a designed pair: `NULL` is no pointer, `NIL` is no value.**
Everything below follows from that one sentence, and nothing beyond it is part of
`NIL`'s meaning.

- Represents "nothing" at the type level (like `void` in C, but as a value)
- Return type annotation for functions that produce no meaningful value: `func:f = NIL(...)`
- "void functions" DO NOT EXIST in Nitpick — they return `Result<NIL>` instead
- `pass(NIL)` desugars to `return Result{value: NIL}` [corrected 2026-10-30, landing 171: written `return Result{ value:
  NIL, err: 0i32 }` -- the both form DEF-373 retired (`NITPICK-TYPE-101`), with a pre-D-179 integer error]
- To call a `never fails` NIL-returning function: `drop(myFunc());` — on a
  may-fail one `drop` is `NITPICK-TYPE-042` (D-163); swallow its error with
  `myFunc() ?| NIL;`
- **`NIL` is zero-sized** (D-084). Its only value carries no information, so it
  occupies nothing: a `NIL` struct field takes no space and `pass(NIL)` moves
  nothing. In an aggregate the emitter lowers a `NIL` member as the zero-sized
  `{}` -- nothing is stored into it and a read of it is the `NIL` value -- and an
  enum whose payloads are all `NIL` carries a zero-sized payload slot (DEF-232,
  1.6.1e landing 112; before it such a program reached `llc` and was refused there).
- **`NIL` is also the empty `Optional<T>`** (D-099): `int32?:a = NIL;`, and
  `a == NIL` is how an `Optional` is tested. That is not a second meaning — "no
  value" is what it says in both positions, which is what lets one spelling do
  both without breaking the rule that a construct means the same thing everywhere.
- Consequently `NIL` **reads its context**, exactly as `NULL` does: where an
  `Optional<T>` is expected it is the empty one, and anywhere else it is the unit
  value. The two differ in one way, and it is forced — **`NULL` with no context is
  an error and `NIL` is not**, because `NULL` has no type of its own to fall back
  to and `NIL` does.
- `NIL?` is refused: it would be empty in two ways with no way to tell them apart.
- IR: `Result<NIL>` is therefore `{ i32 }` — **4 bytes, align 4, returned in a
  single register.** Since void functions do not exist, this is the most common
  return type in the language.
  *(Two previous revisions were wrong here. One gave `{ ptr undef, ptr null, i8 0 }`,
  typing the error field as a pointer against the canonical layout in §11
  (corrected per D-069); the replacement gave `{ i8 undef, i32 0 }`, which is
  8 bytes after padding to carry no information, because `NIL`'s size had never
  been stated (corrected per D-084).)*

### `NULL` — No Pointer

- Represents address zero — the null pointer
- ONLY valid in a **`wild` pointer context** (D-355, 1.6.1e landing 119): the
  initialiser of a `wild`/`wildx` binding (`wild int32->:p = NULL;`, a module-level
  `fixed wild int64->:P = NULL;`), a store into a `wild` place (a `wild` binding,
  parameter or field, an element of one), a `wild` parameter's argument (the
  builtins' `wild any->` among them: `dalloc(NULL)` still traps, `ralloc(NULL, n)`
  is a fresh allocation), a `pass` from a `wild`-returning function, a `wild` field
  in a struct literal, an `=>! wild T->` cast's operand, and a comparison against a
  wild place (`w == NULL`) -- the allocator's and the floor's shapes, where a
  dereference is the author's responsibility under the TOS. The compiler-known
  headers' `ptr` (a `string`'s, `cstring`'s, slice's or `buffer`'s) is such a place:
  the allocator's block pointer, null for an empty body (§23), the shape the
  prelude's `List` declares as `hidden wild T->:items` -- so `b.ptr != NULL` stands.
  *[1.6.1e landing 177c: for `NULL`'s question and TYPE-097 alone. At a `wild` slot a header's `.ptr` isn't of `wild`
  provenance: DEF-423's W3, MEMORY_REFERENCE's 177c note.]*
- **A plain `T->` always points at something (D-355), except DEF-470's unwritten `$$m` (open, 177d).** `NULL` written where a plain
  pointer is expected -- a local's or a module binding's initialiser, an assignment,
  a plain parameter's argument, a plain field in a literal, `pass NULL` from a plain
  `T->()`, a comparison (`p == NULL` is a question a plain pointer always answers
  `false`), an array literal's element -- and where an `Optional` is expected
  (`int32->?:p = NULL;`, which built a PRESENT optional holding a null pointer until
  landing 119) is `NITPICK-TYPE-096` at the literal, once. A pointer that may be
  absent is the Optional `T->?` (§11.1): `NIL` when empty, `== NIL` the test,
  `?? d` the pointer or a default, `p ??! Ident` the pointer or a trap with the named identity (D-360, landing 120), `p?.f` a field of the pointee, still wrapped.
  (This section read "ONLY valid in pointer contexts: `int32->:p = NULL;`" until
  landing 119; S-136, the library seats' report of 2026-10-12, was settled as D-355.)
- The plain pointer's invariant is kept by the checker and holds for every READABLE
  value: a pointer declared without an initialiser holds its vacant bits (address
  zero, D-225) and is unreadable until assigned (ASSIGN-001); an `=>!` cast of a null
  `wild` or `any->` pointer to a plain `T->` is the author's assertion, as every `=>!`
  is (D-095).
  A `=>!` or `=>` between two PLAIN pointer types with unrelated pointees (`hp =>! S->` over an `H2->`) is refused in safe code,
  `NITPICK-TYPE-032` (D-365, landing 167, the author's ruling of 2026-10-29): a pointer is retyped only to its own type, to or from
  `any->`, or across the wild boundary.
- *[2026-11-03, 1.6.1e landing 177d2, DEF-484, DEF-486, `z36`, the projection:]* **An address inside manual storage and a plain view over it are of `wild` provenance too:** MEMORY_REFERENCE §1.1d's note of this date has the rule and its roads. TYPE-097 at the plain slot; TYPE-107 at an instance of a generic that forms such a view at an unknown `T`.
- **A value of wild provenance enters a plain pointer slot only through `=>! T->`
  (D-361, 1.6.1e landing 121; S-138 option (a)).** `wild` is a place qualifier and no
  part of the pointer type, so until landing 121 a `wild` binding's value, a
  `#ptr_add` or allocator result, an `=>! wild` cast and a compiler-known header's
  `ptr` each flowed into a plain pointer binding, parameter, field or return in
  silence. Now `NITPICK-TYPE-097` at the value, once, wherever the slot is a plain
  pointer (or an `Optional` of one): a local's or a module binding's initialiser, an
  assignment (a binding, a field through any path, an element), a `pass` or a
  `Result{ value: … }` from a plain `T->()`, a call's argument (a user function's, a
  builtin's, a function value's, a prelude generic's such as `list_push`'s), a variant's
  payload, a struct literal's field (a generic instance's included), a `for`'s binding over
  a `wild` array or view; through a ternary's arms, both sides of `??` and `?|`, `?!`, `??!`,
  `raw`, `await`, `relay`, `move`, a spread, `?.` over a `wild` field, a dereference of a `wild`
  place, an element of a value no binding holds, a `wild` view's `.ptr[i]`; a fixed array
  literal's elements, and a whole `wild` array into a slot whose elements are plain pointers.
  A value too deep to read is refused the same way, past the parser's own depth (no tree that
  parses reaches it). A function with a `wild` return is no value (TYPE-100): a function type
  carries no qualifier. NOT ASKED YET: a `Result<T->>` slot (DEF-479); an arena's, a
  `shared_arena`'s, a `Mutex`'s and a `RwLock`'s pointer element (DEF-481); an atomic's
  (DEF-391); an address or view through a `wild` pointer, freed through a copy (DEF-482). The crossing `v =>! T->` is the
  author's assertion that the pointer points at something a program may read (the
  TOS marker, as every `=>!` is), and a `wild` slot takes the value as it is. Also a pick
  expression's `give` in a plain slot, judged as a ternary's arm is; a `wild` value as a
  method's receiver over a plain parameter (`c.get()` on a `wild Cell->`); a method's declared
  `wild` return; a checked cast whose target is `wild` or whose operand has `wild` provenance; and
  a slice whose element holds a pointer, over a `wild` place or from `#wild_slice<T>` (a view of
  bytes stays legal). *[This read "NOT covered, listed for the fuzzer's family: a pick expression's
  `give`, and a method call's receiver", and named no `?|` left side, `?!`, dereference or `for`, until 1.6.1e landing 177c's rebuild: DEF-477, DEF-423, D-361's note.]*
- NOT valid as a general "no value" — that's `NIL`
- IR: `ptr null`
- A store through a `NULL` pointer (a `wild` one, since landing 119), or a load from one
  whose value HAS AN OBSERVABLE EFFECT -- the value decides a branch the run takes, an
  exit, a trap-checked operation, or any result the program observes -- is a hardware
  fault that reaches `failsafe` as `MachineFault` (D-307) at BOTH legs: every emitted
  function carries LLVM's `null_pointer_is_valid` attribute (DEF-251, 1.6.1e landing 115),
  so the optimiser never reads the dereference as undefined and never folds the body that
  holds it. A load whose value HAS NO OBSERVABLE EFFECT -- one nothing uses, or one used
  only where the use decides nothing (a branch the run does not take, a callee that
  ignores the argument, a copy never read, `v - v`, `v != v`) -- is no read at -O2
  (dead-code elimination removes it from valid memory, as it may of any load, and no
  attribute keeps one) and faults at -O0: the legs' one permitted disagreement, narrow to
  a load through a `wild` `NULL` pointer whose value has no observable effect (D-364,
  2026-10-22, amended 2026-10-25 for F-053; DEF-273/F-051 was the value never read, F-053
  the value read but semantically dead; the fuzz corpus records both as that
  disagreement). This bullet said "a store through or a load from a `NULL` pointer … at
  BOTH legs" from landing 115 until landing 142, and spoke of a load whose value the
  program "USES" vs. one "NOTHING uses" until F-053's ruling read "USES" as observable
  effect (2026-10-25, the author through `nitpick-fuzz_4`: "if option b doesn't actually
  allow anything unsafe to occur then that seems the best option").

### `void` — not a type

- **Valid nowhere.** Outside an `extern` block there is no type named `void`
  (`NITPICK-TYPE-001`): write `NIL` for a function returning nothing.
- Inside an `extern` block a driver method returns `NIL`, `int32` or `int64`
  (the v1 wire vocabulary, D-190), so `void` there is `NITPICK-EXTERN-001`.
  In-process C FFI does not exist (the `extern` note above).

### `any` — Type-Erased Pointer

- Nitpick's equivalent of C's `void*`
- MUST be used with the pointer suffix: `any->`  (NOT bare `any`)
- Bare `any` without `->` is a type error:
  `"'any' must be used as a pointer type: 'any->'. Bare 'any' is not a valid type."`
- IR: `ptr` (opaque pointer — same as all other pointers in LLVM opaque pointer mode)
- Cast to concrete type via **`p =>! T`** before dereferencing

  > ⚠️ **Corrected (D-095).** This read `p => T`. `=>` means *nothing can be lost
  > and the compiler proved it*, and nothing is proven here: an `any->` is
  > type-erased, so giving it a type is an assertion about memory the checker
  > cannot see. Spelling it `=>` misreports which of the two forms is doing the
  > work, and hides the most consequential unchecked operation in the language
  > from the audit that exists to find it.

### Auto-dereference is one level (D-098)

`.` dereferences a pointer once. `p.x` where `p` is `T->` reaches the field;
`pp.x` where `pp` is `T->->` is an error telling the reader to write `(<-pp).x`.

Peeling until a struct appears would make the number of indirections invisible at
the use site — `pp.x` and `p.x` would read identically while doing different
amounts of work, and widening a declaration from `T->` to `T->->` would leave
every use compiling. The same rule applies to UFCS: `q.method()` peels exactly one
level, because `q.x` does.

`any->` has no members at any level.

### `unknown` — Layer 2 Safety Taint

- Not a type the user can write directly — it's a compiler-assigned taint
- Assigned to the `value` field when `fail(errCode)` is used
- Propagates through operations: `unknown + 1` → result is also `unknown`
- Must be cleared by checking `Result.is_error` first

  > ⚠️ **Corrected (D-097).** This read "cleared via `ok(val)` or by checking
  > `Result.is_error` first". `ok` tested the **user-writable** `unknown` that
  > D-007 removed, so it was an operator whose subject no longer existed, and it
  > has been removed from the language. Checking `is_error` is the remaining
  > route, and it was always the one that composed with the `Result` discipline.

  The check is read BY BRANCH (D-121): the arm the test proves safe may read
  `value`, and so may the code after an `if` whose error arm LEAVES — by `pass`,
  `fail`, `return`, `exit`, `!!!`, `break`, `continue`, `fall`, or a bare
  `#unreachable();` (DEF-225, landing 93: it traps, so the arm contributes nothing
  to the merge; under another expression the statement completes and the taint
  stands). The same early exit through `pick (r.is_error) { … }` is not carried
  out of the `pick` (DEF-226, open): the refinement there holds inside the arm.

  > *[2026-12-23, DEF-552:]* **A `pick` arm's label holds only while no guard has
  > run for its value.** `pick (r.is_error)` reads its selector once, at the top,
  > and a `where` guard runs after it. So where an earlier guarded arm can match
  > the same value (`(false) where (…)`, `(*) where (…)`, a value list naming it),
  > a later `(false)` arm doesn't license `r.value`, and a later `(true)` arm
  > doesn't license `r.err`: the guard may have assigned `r`, and the read is
  > `NITPICK-TAINT-001`. It's the same when the guard writes nothing. Test again in
  > the arm, or before the `pick`. An earlier guard on the other value changes
  > nothing.
- IR: uses `undef` value with taint metadata in debug builds

---

## 28. Operator Reference

> Complete listing of all Nitpick operators and their lowering.

### Arithmetic
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `+` | add | `llvm.sadd.with.overflow` / `llvm.uadd.with.overflow` + `br` to `npk_trap` / `fadd` | an overflow traps `IntOverflow` (D-210) |
| `-` | subtract | `llvm.ssub.with.overflow` / `llvm.usub.with.overflow` + `br` / `fsub` | as `+` |
| `*` | multiply | `llvm.smul.with.overflow` / `llvm.umul.with.overflow` + `br` / `fmul` | as `+` |
| `/` | divide | `sdiv`/`udiv`/`fdiv` | div-by-zero → failsafe |
| `%` | remainder | `srem`/`urem`/`frem` | |
| `**` | power — **none** | — | `2 ** 8` does not parse (`NITPICK-PARSE-002`) |
| `<=>` | spaceship | `icmp`+select | Returns -1/0/1 (`int32`). Lowered since 1.6.1d step 4 (DEF-131: every form was EMIT-002 before) for an integer, a `char` and the twisted kinds but `tbb` (`NITPICK-TYPE-008` on a `tbb`: D-093, it compares and does not sort) — the operands evaluated once, `<` and `>` composed, a twisted pair's ERR guard once (`err-exit`); the folder folds a constant pair and the encoder reads `(ite (< a b) -1 (ite (> a b) 1 0))`. **Refused on floats** (`NITPICK-TYPE-088`, D-330: no total order — NaN is neither below, above nor equal, and `0` would say "equal") and on a frac (its order is the exact core's); `<`, `==` and `>` stay. |

### Bitwise
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `&` | bitwise AND | `and` | |
| `\|` | bitwise OR | `or` | |
| `^` | bitwise XOR | `xor` | |
| `~` | bitwise NOT | `xor %v, -1` | Before a cast, `~(K => T)` or `(~K) => T`; the bare `~K => T` is `NITPICK-PARSE-015` (D-387). |
| `<<` | left shift | `shl` | The amount is defined for `0 ≤ n < width` only (D-277, 1.5.4b): TYPE-070 for a known amount outside it, one `icmp ult` and `ShiftRange` for a computed one — the `shift-range` obligation |
| `>>` | right shift | `ashr` / `lshr` | Arithmetic on a SIGNED operand, logical on an UNSIGNED one — the operand's signedness decides (`ir_expr.npk`'s one shift arm), so there is no separate logical-shift spelling. This table listed a `>>>` row until 1.5.1b (the workbench's O-N12): it never lexed, and a reader who saw `>>` called "signed" reached for the spelling that did not exist. Its amount is checked as `<<`'s (D-277). |

### Comparison
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `==` | equal | `icmp eq`/`fcmp oeq` | Scalars, pointers, and an `Optional` against `NIL`. **A struct, array, `Result`, `string` or `dyn` does not compare with `==`** (D-169; refused at the checker from 1.0.9c, a named rung until then) — implement `Eq` and call `a.eq(b)`; `string_equals` for strings. |
| `!=` | not equal | `icmp ne`/`fcmp une` | `une`, not `one`: `!=` is the negation of `==` (whose `oeq` is false on NaN), so NaN != NaN is TRUE — §1.4's rule, 0.9.4/D-143; the row read `one` until 1.6.1d step 4 (DEF-133) |
| `<` | less than | `icmp slt`/`icmp ult`/`fcmp olt` | |
| `<=` | less or equal | `icmp sle`/`icmp ule`/`fcmp ole` | |
| `>` | greater than | `icmp sgt`/`icmp ugt`/`fcmp ogt` | |
| `>=` | greater or equal | `icmp sge`/`icmp uge`/`fcmp oge` | |

### Logical
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `&&` | logical AND | `and i1` (short-circuit) | Both sides bool |
| `\|\|` | logical OR | `or i1` (short-circuit) | Both sides bool |
| `!` | logical NOT | `xor i1 %v, true` | |

### Pointer / Address / Dereference
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `@val` | address-of | returns alloca ptr | val must be lvalue; a `fixed` binding has no address (D-287, TYPE-071) |
| `$$i val` / `$$m val` | shared / exclusive claim | the same address | the claim is checked by the aliasing analysis (D-286, VERIFICATION §2.1); one pointer type, no mutability in it |
| `<-ptr` | dereference | `load T, ptr %ptr` | ptr must be pointer type |
| `ptr.field` | member via ptr | `load` of the struct + `extractvalue` | ptr must be struct ptr; `(<-ptr).field` is the same read; `ptr->field` is `NITPICK-PARSE-001` |
| `val.field` | direct member | `extractvalue` | val must be struct value |

### Result / Safety
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `?\|` | fallback | branch on the error field, the value merged | `res ?\| default`; a bare `?` is `NITPICK-PARSE-011` (D-175) |
| `?!` | emphatic unwrap | branch → failsafe | No default |
| `??` | null coalesce | branch on the tag, the value merged; the default is evaluated only on the `NIL` side | `opt ?? default` |
| `??!` | emphatic coalesce | branch → failsafe | `opt ??! Ident` (D-360): the tag tested, `npk_raise` on the empty path |
| `?.` | safe navigation | branch on the tag, the field read on the present side | `opt?.field`; `?.\|` is `NITPICK-PARSE-001` |
| `\|>` | pipe forward — **struck (D-362)** | — | `NITPICK-PARSE-014`: write the call `f(v)` |
| `<\|` | pipe backward — **struck (D-362)** | — | `NITPICK-PARSE-014`: write the call `f(v)` |

### Cast / Conversion
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `expr => T` | checked cast | `sext`/`zext`/`trunc`/`sitofp`/... | Bounds checked |
| `expr =>! T` | unchecked cast | same but no bounds check | TOS auditable. Beside `=>!` and `wild`, `sys` is a road no rule checks: its arguments are kernel registers, with no bound and no direction, and nothing on the page but the word `sys` says so (D-048's note, DEF-478) |

### Range
| Operator | Meaning | Notes |
|---|---|---|
| `a..b` | inclusive range [a, b] | Used in `for`, `pick` patterns |
| `a...b` | exclusive range [a, b) | Used in `for`, `pick` patterns |

### Ternary
| Operator | Meaning | IR | Notes |
|---|---|---|---|
| `is (cond) : then : else` | ternary/conditional | branches: `br` on the condition, ONLY the chosen arm evaluated, the value merged (the encoder reads each arm under its condition, VERIFICATION §1.2) — this row read `select i1 %cond, %then, %else` until 1.6.1d step 4 (DEF-133's d4), which evaluates both arms and is not what the emitter writes | NOT `? :` syntax |

### String / Template
| Operator | Meaning | Notes |
|---|---|---|
| `` `text &{expr}` `` | template literal | Interpolation via `&{ }` |
| `r"raw"` | raw string | No escape processing |
| `"""triple"""` | triple-quoted string | Multiline, preserves indentation |

---

## Type Implementation Priority

| Priority | Types | Cycle |
|---|---|---|
| **P0 — Bootstrap** | bool, int8/16/32/64, uint8/16/32/64, char8, string, ptr | 0-1 |
| **P1 — Core** | flt32/flt64, arrays, structs, enums, Result\<T\>, Optional | 2-3 |
| **P2 — Advanced** | Handle\<T\>, arena\<T\>->, tbb8/16/32/64, tfp32/64 | 4-5 |
| **P3 — Specialized** | int128+, tfp128/256, dim256, char16/32, string\<char16/32\>, simd, atomic | 6 |
| **P4 — Extended** | vec/matrix/tensor/vec9/tmatrix/ttensor, trit/tryte/nit/nyte, dyn Trait, Future | 6-7 |
| **P5 — Scientific** | frac8/16/32/64, complex\<T\>, buffer | 7+ |

