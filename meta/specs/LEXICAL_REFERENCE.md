# Nitpick Lexical Grammar

Adopted from `FORMAL_DRAFT/01_lexical_analysis.md` with corrections applied for
D-001…D-024. See `GRAMMAR_ADOPTION_CONFLICTS.md` for what changed and why.

Grammar is written in **W3C EBNF** (the XML 1.0 dialect), chosen for clean Unicode
character-class support. Lexical rules begin with an uppercase letter; the tokens
they produce are the terminal symbols of the syntactic grammar.

---

## 1. Source Text

Nitpick source is a sequence of Unicode code points encoded in UTF-8. Characters
not forming part of a valid token are a lexical error.

```ebnf
SourceCharacter ::= #x0000 - #x10FFFF
```

## 2. Whitespace and Comments

Discarded by the lexer; they separate tokens and do not appear in the token
stream. Block comments do **not** nest.

```ebnf
WhiteSpace   ::= [ \t\r\n]+
Comment      ::= LineComment | BlockComment
LineComment  ::= "//" (SourceCharacter - "\n")*
BlockComment ::= "/*" (SourceCharacter - "*/")* "*/"
```

## 3. Identifiers

ASCII-bounded, beginning with a letter or underscore.

```ebnf
Identifier      ::= IdentifierStart IdentifierPart*
IdentifierStart ::= [a-zA-Z_]
IdentifierPart  ::= [a-zA-Z0-9_]
```

> The lexer resolves `_?`, `_!`, and `_~` as distinct operators **before**
> evaluating identifiers that begin with an underscore.

## 4. Keywords

```ebnf
Keyword ::= MemoryQualifier | MemoryOrdering | ControlFlow | AsyncKeyword
          | ModuleKeyword | TypeKeyword | VerificationKeyword | BuiltinHelper

MemoryQualifier     ::= "wild" | "wildx" | "stack" | "defer"

MemoryOrdering      ::= "relaxed" | "acquire" | "release" | "acq_rel" | "seq_cst"

ControlFlow         ::= "if" | "else" | "while" | "for" | "loop" | "till"
                      | "when" | "then" | "end" | "pick" | "fall" | "where"
                      | "give" | "break" | "continue" | "return" | "pass"
                      | "fail" | "exit" | "raw" | "drop" | "nodrop"
                      | "defaults" | "discard" | "move" | "relay"

VerificationKeyword ::= "prove" | "assert_static" | "requires" | "ensures"
                      | "acquires" | "gives"
                      | "invariant" | "fails" | "on" | "with" | "never"
                      | "old" | "result" | "pure"
                      | "decreases" | "unbounded"

; the contract position after a parameter list (D-163, D-181, D-221):
;   Contracts ::= ( "requires" Expr | "ensures" Expr
;                 | "acquires" ["<="] Expr | "never" "fails"
;                 | "joins" Expr | "pure" | "decreases" Expr )*
; `decreases Expr` on a FUNCTION (D-304 (5), 1.5.8c) is the measure a recursive
; call compares -- at most once, a plain integer of at most 64 bits, checked at
; every call inside the function's recursive group; on a `while`/`when` LOOP the
; clause is part of the loop head, before `invariant` (`while (c) decreases E`,
; `while (c) unbounded` -- exactly one of the two, TYPE-072).
; `pure` is a marker clause (1.5.1, D-221): the body is a function of its
; arguments and nothing else -- no allocation, no I/O, no suspension, no
; store the caller can see -- checked in the body, and read by name at a
; call site inside a contract, which admits only `never fails` `pure` callees.
; `joins <fixed Duration>` states a THREAD's join deadline where its executor
; is created (D-083/D-181) — one greppable, reviewable place per thread.
; `never fails` is also legal after a function TYPE's parameter list.

AsyncKeyword        ::= "async" | "await" | "thread" | "joins"

ModuleKeyword       ::= "use" | "mod" | "pub" | "extern" | "cfg" | "as"
                      | "comptime" | "inline" | "noinline" | "macro" | "derive"
                      | "sealed" | "hidden"

; `sealed` and `hidden` are FIELD qualifiers (D-313, D-314): a sealed field is
; read anywhere and written only by code in the module that declares its
; struct; a hidden field is neither read nor written outside that module.

TypeKeyword         ::= "struct" | "enum" | "assoc" | "opaque" | "error"
                      | "unit"
                      | "trait" | "impl" | "Self"
                      | "Rules" | "limit" | "fixed" | BuiltinType

BuiltinType         ::= "int8" | "int16" | "int32"
                      | "int64" | "int128" | "int256" | "int512" | "int1024"
                      | "int2048" | "int4096"
                      | "uint8" | "uint16"
                      | "uint32" | "uint64" | "uint128" | "uint256" | "uint512"
                      | "uint1024" | "uint2048" | "uint4096"
                      | "tbb8" | "tbb16" | "tbb32" | "tbb64" | "tbb128" | "tbb256"
                      | "frac8" | "frac16" | "frac32" | "frac64"
                      | "tfp32" | "tfp64" | "tfp128" | "tfp256" | "dim256"
                      | "flt32" | "flt64" | "flt128" | "flt256" | "flt512"
                      | "bool" | "char8" | "char16" | "char32" | "string"
                      | "cstring"
                      | "fd" | "pid" | "tid" | "uid" | "gid"
                      | "oflags" | "prot" | "mflags" | "fmode"
                      | "dyn" | "any" | "Result" | "Optional"
                      | "Handle" | "arena" | "shared_arena" | "atomic" | "Future"
                      | "Channel"
                      | "Mutex" | "Guard" | "RwLock" | "RGuard"
                      | "CondVar" | "Barrier" | "OwnedFd"
                      | "simd" | "complex" | "array" | "func"
                      | "range"
                      | "trit" | "tryte" | "nit" | "nyte"
                      | "buffer" | "NIL"

BuiltinHelper       ::= "is" | "in" | "is_err"
```

> **The compiler's keyword table holds 170 words** (`src/frontend/keywords.npk`,
> generated from this section by `bootstrap/generator/gen_tables.py`): the 166
> above, and §6.1's literal words `true`, `false`, `NULL` and `ERR`, which are
> spelled like keywords and recognised like them. `NIL`, §6.1's fifth, is counted
> among the 166, as a `BuiltinType`.

> **Note (2026-10-09, 1.6.1e landing 113 — DEF-235, DEF-103):** no keyword is a
> declared name of ANY kind — a function, a type, a trait, a module, an error, a
> unit, a rule, a macro, a local or module binding, a parameter, a `for` binding, a
> field or a variant — and the parser refuses the declaration (`NITPICK-PARSE-001`
> naming the keyword) where it is written. `acquire`, `any`, `trit` and `nit` were
> exempt for method names from DEF-103 (1.6.0) until landing 113; the exemption
> could never work (a keyword token in declaration position carries no intern, so
> such a method was never found) and let `func:any`, `struct:any` and `mod:trit`
> through at module level. The dotted spellings `m.acquire()`, `v.any()`,
> `t.trit(i)` and `n.nit(i)` are the compiler's own intercepts, declared nowhere.

> **`vec2`, `vec3`, `vec9`, `matrix`, `tmatrix`, `tensor` and `ttensor` were
> keywords and are not** (D-135). They are **library types** now, built on
> `simd<T, N>`, and a library cannot declare a type whose name is a keyword — so
> keeping them reserved would have made the library that defines them unwritable.
>
> `simd` stays, because it is the primitive the rest are built from. So do `trit`,
> `tryte`, `nit` and `nyte`: no hardware implements balanced ternary, every
> operation on one is emulation, and the compiler is the only place that can be done
> well. The argument for keeping those primitive does not transfer to the vectors,
> which is why the two groups were decided separately.

### Corrections applied

| Change | Reason |
|---|---|
| `gc` removed from `MemoryQualifier` | D-003 — no collector |
| `fails`, `on`, `with`, `never` added | D-002 — FFI error contracts. `with` binds the error source (`with errno`) and was missed in the first pass. |
| `is_err` added | D-008 — non-trapping ERR test |
| **`ok` removed** | D-097 — it tested user-writable `unknown`, which D-007 removed. `is_err` is the non-trapping test for `tbb`; `.is_error` covers `Result`. |
| `discard` added to `ControlFlow` | it is a statement keyword and was absent |
| `tbb128`, `tbb256` added | `TYPE_REFERENCE.md` §6 defines them |
| `fix256` → `dim256` | D-036 — `dim256` has dimensional analysis; `fix256` is its obsolete name. Also removes the `fix` / `fixed` near-miss, `fixed` being the immutability qualifier. |
| `tfp128`, `tfp256` added | D-036 — `TYPE_REFERENCE.md` §5 defines four widths; only two were listed |
| `char8/16/32` added | `TYPE_REFERENCE.md` §2 — semantically distinct from `uint8` |
| `Handle`, `arena`, `shared_arena`, `atomic`, `Future`, `Optional`, `simd`, `complex` added | all specified in `TYPE_REFERENCE.md`; all were missing |
| **35 `a*` collection keywords removed** | D-041 — `astack`, `alist`, `ahash`, `astringlist` and their operations are not language builtins; collections belong in a library. Returns 35 reserved words to userland and removes the last major `aria` naming artifact from the language surface. |
| `fd`, `pid`, `tid`, `uid`, `gid` added | D-042 — kernel identifiers are distinct types permitting comparison but not arithmetic. Combined with `Result<T>`, an `fd` is always valid: POSIX's `-1` goes to `Result.err` and is not representable. |
| `range` added | S-8 → 1.4.8 — D-093 (0.4.2) settled that a range is a value of type `range<T>`, "interned like every other type", and the resolver had no type of that name: the type could be inferred and never written. A builtin generic name like `Result`, one argument, the element an ordered non-float type (the expression's own rule). Measured before adding: no `range` identifier anywhere in `src/`, `lib/`, `tests/` or `tools/`. |
| `oflags`, `prot`, `mflags`, `fmode` added | D-044/D-230 (1.4.8) — the flag families are TYPES: one kind (`TY_FLAGS`, the family in the operand window like `fd`'s), `\| & ~` within a family and `== !=`, no arithmetic and no order, `=> int32` outbound and `int32 =>! ` inbound, families never convert to each other. The members are generated prelude constants (TYPE_REFERENCE §8's marked region). `whence` stays the prelude enum `Whence`; `fcmd` and `advice` follow the user's families answer. |
| `assoc` added | D-028 — declares an associated type |
| **`Type` removed** | D-088 — the namespace construct it named is gone, `mod` having done that job all along and done it better (it can name a *file*, joins the module graph, and is what `use` imports from). A reserved word naming nothing costs a user an identifier and gives a reader a keyword they cannot look up — the same reasoning as D-041's 35 collection keywords and D-074's five. |
| **`stream`, `process`, `pipe`, `debug`, `log` removed** | D-074 — all five were reserved and **defined nowhere**; `TYPE_REFERENCE` skips §24, which is where `stream` presumably went. A reserved word that names nothing costs userland an identifier and gives a reader a keyword they cannot look up. Same reasoning as D-041's 35 collection keywords. The I/O model is `IO_REFERENCE.md` and needs no language syntax. |
| **`const` removed** | 1.4.2c — `fixed` is the one immutability keyword, in every position. `const` had been scoped to `extern \"C\"` blocks, which stopped existing when D-149 removed in-process FFI, and had drifted into an unenforced module-scope alias for `fixed` — one meaning with two spellings chosen by context. Giving it C++'s `constexpr` meaning instead was declined: that claim is already spelled `comptime(…)` and checked, and the name would carry the very C collision the rename principle prevents. Not reserved, per D-088's rule about words naming nothing. See TYPE_REFERENCE §26. |
| **`binary` removed** | D-074 — `{ptr, i64 length}` is *identical* to a slice (D-070), with identical non-owning behaviour and sub-ranging. Its remaining distinction, immutability, is a **binding** property in Nitpick, not a type property, so an immutable byte view is `fixed uint8[]`. Redundant twice over. `buffer` is retained: a slice cannot own. |
| **`move` moved** from `MemoryQualifier` to `ControlFlow` | D-065 — it is not a *memory* qualifier. `move(place)` is a keyword operator with a parenthesized operand, the same shape as `comptime(expr)`, and it belongs beside the other ownership keywords `drop` and `nodrop`. **Narrowed by D-183**: `move` also appears in DECLARATION position on a parameter (`func:f = R(move T:p)`), marking a CONSUMING parameter — the caller transferred ownership in. It still says nothing about how storage is managed, which is what a memory qualifier says; it says how the binding was initialised. It rides the qualifier slot mechanically and is refused (`NITPICK-MOVE-004`) anywhere but a parameter. |
| **`relay` and `_^` added** | D-080 — the language had **no way to propagate an error**. With every function returning `Result<T>`, propagation is the most common operation there is, and its absence pushed callers toward `raw` (bypasses the discipline), `?!` (escalates a recoverable error to shutdown), or `?` with a default (silent success). `relay` forwards the code verbatim and runs `defer`. |
| `Self` added | D-030 — used six times in `FORMAL_DRAFT` 13 but never declared a keyword |
| `NIL` added to `BuiltinType` | It is a type as well as a value — `func:reset = NIL(Ast->:a)` — and was listed only among the sentinels, so the type parser refused a spelling the compiler's own sources use on nearly every mutating function (0.2.5) |
| `cstring` added to `BuiltinType` | D-049 — `AST_REFERENCE.md` §4 declares a `CStringType` node and `TYPE_REFERENCE.md` §3.2.1 writes `cstring:cs = "Hello";`, but the production never listed it, so `cstring` lexed as an identifier, the node was unreachable, and a user type of that name would have silently shadowed the builtin (0.2.8) |
| `old`, `result` added to `VerificationKeyword` | D-221 (1.5.1, S-16/S-18) — `old(expr)` is the operand's value at the function's ENTRY, a keyword operator with a parenthesised operand (`move(place)`'s shape, `is_err`'s reason: a call that is not a call confuses every reader, D-096), legal in `ensures` and `invariant`; `result` is the SUCCESS value in `ensures`, a leaf like `$`. The prototype reserved `result`; this grammar had left it an identifier "given meaning by the verifier", so a parameter named `result` shadowed the return value inside its own postcondition, and 1.5.3's encoder would have met an unbound name to re-match by context. `result`'s token is `KwResultValue`, the one keyword whose token name is not its spelling (`Result` owns `KwResult`). Measured before adding: `old` was two locals and `result` one field name, all renamed. |
| `decreases`, `unbounded` added to `VerificationKeyword` | D-304 (1.5.8c) — every `while`/`when` states exactly one of `decreases E` (a plain integer that is at least zero and smaller on every trip: checked in every build, `DecreasesViolated`; proven by the `terminate` rows) and `unbounded` (the acknowledgment that the loop may not end, its reason on the line above — D-316); a FUNCTION may carry `decreases E` among its contracts, checked at every call inside its recursive group (D-304 (5)). The tree's one identifier of either name (`func:unbounded<U>`, a test) was renamed. |
| `pure` added to `VerificationKeyword` | D-221 (1.5.1, S-15) — purity is DECLARED, never inferred: a marker clause in the contract window (`never fails`'s shape), checked in the body (no allocation, no I/O, no suspension, no store the caller can see, no callee that is not itself `pure` and named) and read by name at direct call sites, because a contract expression admits only `never fails` `pure` callees and the verifier encodes such a call as an uninterpreted function per KNOWN symbol. Inference was rejected for the reasons D-163 rejected it for `never fails`: implicit, non-modular, unreadable at the declaration. `pure` never rides a function TYPE — an indirect callee is refused where purity matters — so D-163 rule 8's identity question does not reopen. Measured before adding: no identifier `pure` anywhere in the tree. |
| — | `for` is **not** duplicated: it is one reserved token already in `ControlFlow`, used in two grammatical positions (see below) |

## 5. Operators and Punctuation

```ebnf
Operator ::= "+" | "-" | "*" | "/" | "%" | "++" | "--"
           | "+%" | "-%" | "*%" | "+%=" | "-%=" | "*%="
           | "=" | "+=" | "-=" | "*=" | "/=" | "%="
           | "&=" | "|=" | "^=" | "<<=" | ">>="
           | "==" | "!=" | "<" | "<=" | ">" | ">=" | "<=>"
           | "&&" | "||" | "!"
           | "&" | "|" | "^" | "~" | "<<" | ">>"
           | "->" | "<-" | "=>" | "=>!"
           | "@" | "$" | "$$i" | "$$m"
           | "?" | "?." | "??" | "??!" | "?!" | "?|" | "_?" | "_!" | "_~" | "_^"
           | "!!!" | "|>" | "<|" | ".." | "..." | "..*" | "..^"

CompilerSigil ::= "#"

Punctuation   ::= "(" | ")" | "{" | "}" | "[" | "]" | "." | "," | ":" | ";" | "`"
```

*[2026-10-18, landing 133: `|>` and `<|` are STRUCK (D-362) -- still lexed, so the parser refuses each by name (`NITPICK-PARSE-014`) with the call `f(x)` as the fix; a pipe was a second spelling of a call.]*

> **`=>!` added** — chapter 01 listed only `=>`, but `=>` and `=>!` are the *only*
> two cast forms (D-021).
>
> **`#` is not a value operator.** It is the **compiler-directive sigil**:
> `#name<T>(...)` for builtins, `#[name]` for attributes (D-020). It was formerly
> the pin operator, which is obsolete without a collector. The lexer must
> distinguish `#` followed by `[` (attribute) from `#` followed by an identifier
> (builtin).
>
> **Direction is semantic** in this operator set: `->` points *to* a target, `<-`
> brings a value *back*, `=>` goes *from* one type *to* another.
>
> **The wrapping family `+% -% *%`** (D-312, 1.5.8b step 4), with the compound
> forms `+%= -%= *%=`. Plain `+ - *` TRAP on overflow (D-210); these compute
> modulo 2^N and never trap, for the arithmetic whose stated intent is modular:
> a hash's mix step, a PRNG, a checksum. The `%` is the operator describing
> what it does — "add modulo 2^N" — rather than a convention borrowed from
> another language. They are the longest match, so `a +% b` is one token and
> `a + %b` was never a program (`%` starts no expression).

### 5.1 The range and spread family

These four share a dot prefix because they are one family, not four unrelated
symbols:

| Token | Meaning | Where it appears |
|---|---|---|
| `..` | inclusive range `[a, b]` | expression |
| `...` | exclusive range `[a, b)` | expression |
| `..*` | variadic rest marker — **collects** arguments | declaration site |
| `..^` | spread — **expands** a collection into arguments | call site |

`..*` and `..^` are inverses. Confirmed against the prototype:
`parser.cpp:2582` (`// Check for spread operator: ..^expr`) and
`expr.cpp:248`; the token also exists in `npkc-native/src/frontend/token.npk`.

This is why `FORMAL_DRAFT` 04 §4.2 names precedence level 8 "Range / **Spread**".

### 5.2 `>>` and nested generics

`>>` is the right-shift operator **and** the closing bracket pair of a nested
generic — `Handle<Node<int64>>`. The lexer must split `>>` into two `>` tokens
when the parser is in a type-argument context.

This is a known interaction rather than an accident, and it is stated here so it
is not rediscovered during implementation (D-030).

**A type-argument context is opened by a type position or by `::<`, and nowhere
else** (D-064). Explicit type arguments in expression position are always written
with the turbofish, so there is no case in which the lexer must guess: `>>`
splits inside a type-argument list and is a right-shift everywhere outside one.
No lookahead and no speculative parse are required.

### 5.3 The two meanings of `!`

`!` is **lexically** disambiguated by position — a reader can tell which meaning
applies from the token alone, without knowing what surrounds it (D-046):

| Position | Meaning | Forms |
|---|---|---|
| **leading** | negation | `!x`, `!=` |
| **trailing or repeated** | unchecked / emphatic | `?!`, `??!`, `=>!`, `_!`, `!!!` |

> *(2026-10-16, D-360, 1.6.1e landing 120.)* `??!` joins the trailing forms: the Optional's unwrap-or-trap, `?!`'s twin at the
> other wrapper (`p ??! Ident` is the value, or a trap with the named identity). One token, longest match -- `??!` beats `??`.

**`!!` no longer exists.** After D-001 removed `sys!!!` and `asm!!!`, the tier
marker distinguished nothing: `asm` is now the only assembly form, and the
full-tier syscall is spelled **`sys_full`** — a word that states the tier as
clearly as `!!` and matches `libn`'s existing `sys_safe` / `sys_full` naming.

**Macro invocation is `#name(args)`**, not `name!(args)` (D-046). That was the
one genuine collision — `foo!(x)` is indistinguishable from an emphatic
operation and carries no positional cue. A macro is a compile-time construct
addressed to the compiler, so it belongs under the `#` sigil alongside
`#size_of<T>` and `#[derive(…)]`.

## 6. Literals

### 6.1 Sentinels and Booleans

```ebnf
BooleanLiteral  ::= "true" | "false"
SentinelLiteral ::= "NULL" | "NIL" | "ERR"
```

> **`unknown` is not a literal.** It is a compiler-assigned taint on
> `Result.value` after `fail()`, not something the programmer writes
> (`TYPE_REFERENCE.md` §27). Chapter 01 listed it as a `SentinelLiteral`; that is
> the prototype's broader `unknown`, which was narrowed.
>
> `ERR` **is** writable — it is the `tbb` sentinel and appears as a `pick` match
> label (D-008 §5.1).

### 6.2 Numeric Literals

Underscores are permitted for readability and ignored. Base is given by a
**suffix**, uniform across all bases. Every numeric literal **begins with a
decimal digit** `0`–`9`, and no identifier ever does (D-147); a value whose
leading significant digit is a letter takes a value-neutral leading zero --
`0FFhex`, `0Tt`, `0an`.

```ebnf
NumericLiteral ::= IntegerLiteral | FloatLiteral

IntegerLiteral ::= (DecimalLiteral | HexLiteral | BinaryLiteral
                   | OctalLiteral | TernaryLiteral | NonaryLiteral) TypeSuffix?

DecimalLiteral ::= [0-9] ([0-9_]* [0-9])?
HexLiteral     ::= [0-9] ([0-9a-fA-F_]* [0-9a-fA-F])? "hex"
BinaryLiteral  ::= [01] ([01_]* [01])? "bin"
OctalLiteral   ::= [0-7] ([0-7_]* [0-7])? "oct"

/* Balanced ternary: T/t denotes -1 */
TernaryLiteral ::= [01] ([01Tt_]* [01Tt])? ("t" | "ter" | "tri")

/* Balanced nonary: A..D / a..d denote -1..-4 */
NonaryLiteral  ::= [0-4] ([0-4a-dA-D_]* [0-4a-dA-D])? ("non" | "n")

FloatLiteral   ::= DecimalLiteral "." DecimalLiteral Exponent? TypeSuffix?
Exponent       ::= [eE] [+-]? DecimalLiteral

TypeSuffix     ::= "u8" | "u16" | "u32" | "u64" | "u128"
                 | "u256" | "u512" | "u1024" | "u2048" | "u4096"
                 | "i8" | "i16" | "i32" | "i64" | "i128"
                 | "i256" | "i512" | "i1024" | "i2048" | "i4096"
                 | "tbb8" | "tbb16" | "tbb32" | "tbb64" | "tbb128" | "tbb256"
                 | "f32" | "f64" | "f128"
                 | "tfp32" | "tfp64" | "tfp128" | "tfp256" | "dim256"
                 | "char8" | "char16" | "char32"
```

*[2026-10-18, landing 135 (DEF-190): the scans follow these productions now -- a digit run ends in a digit, so `10_`, `1_i32`, `0FF_hex` are NITPICK-LEX-003 and `1_.5f64`, `1.5_f64` NITPICK-LEX-009; they had compiled as the digits before the separator. A doubled separator inside a run stands, as `[0-9_]*` admits.]*

> **A float literal is read by its production** (DEF-166, 1.6.1e step 3). Its
> numeric BODY is decimal digits, a dot, decimal digits, and an exponent only where
> the `e`/`E` is followed by a digit, or by a sign and then a digit; `_` separators
> are ignored, and the text the literal keeps carries none. The `[0-9a-zA-Z_]` run
> behind the body is the TAIL, and the tail is one `TypeSuffix` or nothing: any other
> tail is **`NITPICK-LEX-009`** at the literal — "`f512` is not a literal suffix: a
> float literal ends in `f32`, `f64`, a `tfp` width or `dim256`, or in nothing" —
> with the token still a float literal, so the parser adds no second sentence about
> the one mistake (D-240). A sign belongs to a literal only inside such an exponent:
> `3.5f64-x` is a literal, a minus and a name, and `3.5e-x` is the literal `3.5e` (a
> bad tail), a minus and a name. A dangling sign that nothing follows but `;`, `)`, `]`, `}`,
> `,` or the end of the text belongs to the bad tail instead -- `1.5e+;` is the literal
> `1.5e+`, refused once -- because an operator left behind with no operand would be the
> parser's second sentence about the one mistake (DEF-164, landing 101). A float's whole part is decimal digits, so
> `0FFhex.5`, `12i32.5` and `1e5.0` are not floats: each is an integer literal (or a
> refused one), a dot and what follows, for the integer scan and the parser to
> answer. `0...4` stays a range: a float needs a digit after its dot.
>
> Whether a suffix SUITS a literal with a fraction is the checker's question, not
> the lexer's. `f32`, `f64`, a `tfp` width and `dim256` make a float or fixed-point
> literal; an integer, `tbb` or `char` suffix on a literal with a fraction is
> `NITPICK-TYPE-031` whatever the value — `2.0i32` too: a literal with a fraction is
> not an integer literal (DEF-167; inside `comptime(…)` or an array size the folder
> reports it first, `NITPICK-TYPE-004`, one report either way); `f128` is
> `NITPICK-TYPE-030`, since `flt128` has no literals (D-143).
>
> The converse holds too, and is not an error: an INTEGER body under a float or
> fixed-point suffix is that family's literal of the integer written — `3f64` is 3.0,
> `5tfp64` the fixed-point 5 (D-195; DEF-199, 1.6.1e: the float form reached `llc` as
> `double 3` until then). A balanced-base body keeps its sign under such a suffix:
> `0Tttfp64` is −1 (DEF-197: it was 0).
>
> *What it replaced, each measured on `5fbaf4a`.* The scan was `digits . ident-part*`,
> then ANY sign, then `ident-part*`, the whole run kept as the literal's text and only
> its end asked for a suffix. So a tail naming no suffix was never looked at
> (`1.5f512`, `3.14flt32` and `1.0f64x` compiled as the number in front — the library
> listener's `ty0178` and `ty0189b` — and `1.5garbage` reached `llc` as written); **a
> sign after any float was swallowed with what followed it** (DEF-174: `flt64:y =
> 3.5f64-x;` stored 3.5 at both legs, in silence, and `2.5-1.5` was a literal and a
> member access); and a `_` separator rode into the kept text (DEF-175:
> `1_000.5tfp64` folded to 1.0 and `1_000.5f64` was refused by `llc`).
>
> *Still open (DEF-190).* Both scans, the integer's and the float's, accept a `_`
> the `DecimalLiteral` production does not: a digit run may END in one or double one
> (`10_`, `1_i32`, `1__0`, `1_.5`), ignored like any other — the integer scan since
> the lexer was written, the float scan in agreement with it. No value changes, but
> a numeral that ends in a separator reads as an unfinished one (`30_` where
> `30_000` was meant compiles as 30). The production is the rule; the scans are to
> be tightened to it. No file of the tree, the libraries or the applications writes
> one (3,727 files scanned, 2026-09-30).

> **D-148 — the literal envelope.** A numeric literal's value lies in the
> signed 64-bit envelope, verified EXACTLY at scan time (`NITPICK-LEX-004`),
> and must fit its type — suffixed or contextual — verified at the literal
> (`NITPICK-TYPE-031`). Values outside the envelope are **constructed, not
> spelled**: `uint64` above 2⁶³−1 (`0u64 - 1u64` is the maximum), a signed
> width's most negative value in decimal (spell it in a balanced base:
> `0b4bni8` is −128), and the wide integers. One rule for every extreme.
>
> *[2026-09-19, D-311 and D-310.] `0u64 - 1u64` relied on D-037's wrap, which
> D-210 replaced with a trap for plain integers. The constant folder kept the
> wrap (DEF-71), and from 1.5.8b step 2 the spelling is refused
> (NITPICK-TYPE-076). `uint64`'s upper half is constructed with bit operations,
> which never overflow: `~0u64` is the maximum, and `(1u64 << 63u64) | k` gives
> any value above 2⁶³−1 (a digit-first hex `k` such as `04BF29CE484222325hexu64`).
> From 1.5.8b step 4, `0u64 -% 1u64` also works, with the wrap marked (D-312).*
>
> **D-147 — the leading-digit rule.** The token class is decided by the first
> character alone: a literal begins `0`–`9`, an identifier never does. `FFhex`,
> `an`, `ban`, `tt` are ordinary identifiers; the values they used to spell are
> written `0FFhex`, `0an`, `0ban`, `0tt`. Before the rule, the letter-digit
> bases made whole English words into numbers, decided by suffix-stripping from
> the right — a collision that repeatedly cost edit-build-fail cycles.
>
> The **legacy C-style prefixes** (`0x`, `0b`, `0o`, `0n`), previously retained
> for C FFI compatibility, were **removed** by the same decision. Nitpick never
> parses C headers, and two spellings for one literal is what the blueprint
> philosophy refuses. `0xFF` is a bad-digit error at the `x`
> (`NITPICK-LEX-003`).
>
> **Ternary/nonary use the suffix form**, not the `0t…` / `0n…` prefix form shown
> in `FORMAL_DRAFT` 02 §2.4. The two chapters disagreed; the suffix form wins for
> consistency with every other base.
>
> **LBIM literals**: `int2048` and `int4096` have no direct source literal. They
> are instantiated by parsing, e.g. `parse_uint2048("1.5e308")`.

### 6.3 String and Character Literals

```ebnf
StringLiteral      ::= '"' StringCharacter* '"'
StringCharacter    ::= (SourceCharacter - ('"' | "\")) | EscapeSequence
EscapeSequence     ::= "\" ("n" | "r" | "t" | "\" | '"' | "'" | "0"
                            | "x" HexDigit HexDigit
                            | "u" "{" HexDigit+ "}")

RawStringLiteral   ::= "r" '"' (SourceCharacter - '"')* '"'
BlockStringLiteral ::= '"""' (SourceCharacter - '"""')* '"""'

CharacterLiteral   ::= "'" ((SourceCharacter - ("'" | "\")) | EscapeSequence) "'"
```

`\xNN` in a string literal denotes U+00NN encoded as UTF-8 (two bytes for 80 to FF); in a `char8` literal it is the byte NN (DEF-807). A decided change, D-372, will refuse 80 to FF in string literals when it lands.

> **Raw and block strings are retained** (D-024). `FORMAL_DRAFT` 01 omitted them
> on the grounds that the v0.61.82 parser rejected them — a statement about the
> prototype's implementation, not a design decision. `OP_REFERENCE.md` §9 lists
> both as current, and raw strings matter for regex patterns and paths.
>
> `RawStringLiteral` performs **no** escape processing. `BlockStringLiteral`
> preserves newlines and indentation verbatim, and ends at the FIRST `"""`: a `"`
> or a `""` inside the body is body text, as the production says (the lexer closed on
> two quotes until 1.6.0 step 3e, DEF-98; it reads three now).

### 6.4 Template Literals

Backtick-delimited, with `&{ … }` interpolation. The lexer decomposes a template
into `TEMPLATE_START`, `TEMPLATE_PART`, `INTERP_START` (`&{`), `INTERP_END` (`}`),
and `TEMPLATE_END`; the embedded expressions are parsed by the syntactic grammar.

```ebnf
TemplateLiteral ::= "`" TemplateContent "`"
TemplateContent ::= TemplateText* (Interpolation TemplateContent)?
TemplateText    ::= (SourceCharacter - ("`" | "&{" | "\")) | EscapeSequence | "\`" | "\&"
Interpolation   ::= "&{" /* syntactic expression */ "}"
```

> **A template's text decodes its escapes as a string literal's does** (DEF-506): `EscapeSequence`
> is §6.3's, each with the value it has in a string. Two more are a template's own: `` \` `` is a
> backtick and `\&` an `&`, so `\&{` is the two characters `&{` and opens no interpolation. Any
> other character after a backslash is `NITPICK-LEX-007`, at the escape. A real line break is text.

---

## Open items

- ~~**`dim256` rename is not yet applied project-wide.**~~ — **applied.** D-036
  settles `tfp` and `dim` as distinct types with `fix256` obsolete; no live spec
  in `meta/specs/` says `fix256` any longer. `FORMAL_DRAFT` still does, and is
  read-only reference — recorded in `PROTOTYPE_DELTA.md` §4.
- ~~**`move` is listed as a memory qualifier but is not specified anywhere.**~~ —
  **settled by D-065: it is not a qualifier.** `move(place)` is a keyword operator
  with a parenthesized operand, exactly the shape `comptime(expr)` already has. It
  is removed from `MemoryQualifier`, which leaves the four the memory model
  actually has. Ownership transfers only where `move` is written — never
  implicitly — and the moved-from binding is invalid until reinitialized, not
  "valid but unspecified".
- ~~`for` occupies two grammatical roles~~ — **closed by D-031.** `impl` now takes
  no connector (`impl:Message:Serializable`), so `for` reverts to the loop keyword
  alone and has exactly one meaning.
