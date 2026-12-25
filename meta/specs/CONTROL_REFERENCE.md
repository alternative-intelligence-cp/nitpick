# Nitpick Control Flow Reference

Nitpick provides a robust set of control flow primitives — condition-based and range-based loops, direction-inferring counted loops, state-tracked conditional loops, and advanced pattern matching. C-style three-clause `for` loops are deliberately **not** among them (D-023).

> **⚠️ CRITICAL SYNTAX RULE**: Unlike functions, structs, and traits (which must be terminated with `};`), **control flow blocks do NOT end with semicolons**. Adding a semicolon after the closing brace of an `if`, `while`, or `pick` block will cause a syntax error.

---

## 1. Branching

### 1.1 `if` / `else if` / `else`
Standard conditional branching. Parentheses around the condition are required.

```nitpick
if (x == 1i32) {
    // executes if x is 1
} else if (x == 2i32) {
    // executes if x is 2
} else {
    // catch-all fallback
}
```

### 1.2 `pick` (Switch/Match)
Nitpick's equivalent to `switch` or `match`. Cases are evaluated against the target variable.
*   Case patterns must be wrapped in parentheses: `(value) { body }`
*   Cases must be separated by commas `,`
*   **An arm names several values with one body** (D-363, landing 151): the parentheses take a comma list of value patterns -- `(1i32, 2i32, 5i32) { … }`, `(Color.Red, Color.Green) { … }`, and in `failsafe` `(ntime.ETimeValue, ntime.ETzMissing) { exit 87i32; }` -- each a constant of the selector's type or a bind-free path (an enum's variant, an error identity), lowered as several `switch` cases to one block (the compare chain tests the alternatives in list order); the reach analysis reads every alternative as a named arm, so `failsafe`'s acknowledgement is still written value by value. The comma is the spelling: the bar is bitwise-or everywhere else, and a pattern is a constant expression. A range, `(*)`, a struct destructure or a destructure that binds stands alone in its own arm (`NITPICK-PARSE-005` in a list); a value listed twice in one arm, or already matched by an earlier unguarded arm, is `NITPICK-PICK-004` at its second spelling (DEF-212 closed with it).
*   The default/catch-all case is designated by `(*)`
*   **Fallthrough:** Nitpick does not implicitly fall through. To fall through to another case, you must label the target case and use the `fall label;` keyword.
*   **The selector may not be an `Optional`** (D-260, 1.5.2c; `NITPICK-TYPE-065`): an `Optional` has no arms of its own. Reach the value with `??` — `pick (o ?? default) { … }` — or test it with `== NIL`. A frac (D-198) and a complex (D-199) are refused at the selector by the same rule.
*   **A value pattern is a constant of the selector's type** (DEF-178, DEF-187; landing 134; `NITPICK-TYPE-007`, `NITPICK-TYPE-031`, `NITPICK-TYPE-065`). Each value and each range bound is typed under the selector's type -- an unsuffixed literal takes its width and must fit it -- and has exactly that type: `(true)` or `('A')` over an `int32`, `(300i64)` over an `int32`, `(1i32)` over a `bool` or over an enum are refused, since no conversion enters a case. It is a constant the compiler decides: a literal, a negated literal, a `fixed` module binding, `comptime(…)`, constant arithmetic -- `(K)`, `(comptime(2i32 + 2i32))` and `(10i32 * 10i32)` are cases; a value known only at run time is compared in a guard, `(*) where (v == n) { … }`. A range needs an ordered selector (an integer, a `char`, a kernel identifier, a twisted, ternary or fixed-point value). **A `pick` does not select on a float** (TYPE-065): `==` on a float is no decision -- a NaN equals nothing and `-0.0` equals `0.0` -- so arms over one could be neither disjoint nor exhaustive; compare it in an `if` chain. Until landing 134 no rule typed a pattern: the emitter wrote a literal's payload as the case whatever the selector (`(true)` over an `int32` matched 1, in silence), and a local, a `fixed` name or a float pattern died as `EMIT-002`.
*   **One rule set for both spellings** (1.5.2c): the statement form and the expression form (`int32:v = pick (s) { (A) { give 1i32; }, (*) { give 0i32; } };`) apply the same selector rules, type their arm bindings the same way, bind views and freeze the selector alike (D-266), and refuse `move` of a selector that owns nothing alike. Until 1.5.2c the expression form typed no arm binding at all.
*   **Two forms, and what each binds** (D-266, 1.5.2h; `NITPICK-TYPE-066`, `NITPICK-TYPE-067`). A LENDING `pick (v)` binds each pattern name as a **view**: the payload (or destructured field) in place, in the selector's own storage — read-only, typed as the payload, nothing copied at the bind, nothing consumed, no drop of its own. A view is read by value: a field, an element, a plain by-value argument (the lend of D-065), `give`/`pass` of a copyable value; a copy of an owning view is TYPE-046 as everywhere (`.clone()` under a bound is the copy), and a `move` of one, or a `pass` of one out of the function, is TYPE-047 — the value was lent. **A view has no address**: an assignment or compound assignment to it or a part of it, `@`, `$$i`, `$$m`, a call whose receiver is a pointer (the implicit address a method or UFCS call takes), an operation of a stateful kind (an arena, a lock, a guard, an atomic, a channel, a `dyn`), and binding a view of such a kind at all are TYPE-066 — the language has one pointer type and it carries no mutability, so every address of a view is a write path into a lent value. **The selector is frozen while a view of it is live**: inside an arm that binds at least one name (`_` binds nothing), no write may reach the selector's root binding — an assignment to it or any part of it, a `move` of it or a part, `@`/`$$i`/`$$m`, `.destroy()`, a pointer-receiver call, a stateful operation, a nested `pick (move(…))` — TYPE-067; an arm that binds nothing may write it, so `pick (state) { (Idle) { state = Running; } }` stays legal. A CONSUMING `pick (move(v))` (D-216) takes the value apart: its bindings OWN their payloads and drop at the arm's exit, and `v` is moved-from after. A view across an `await` is sound: the selector's root lives to the function's end, exactly as an address-taken local does.

```nitpick
pick (x) {
    (0i32) { println("Zero"); },
    one: (1i32) { fall two; },            // Explicit fallthrough
    two: (2i32) { println("One or Two"); },
    (3i32, 4i32, 7i32) { println("Three, four or seven"); },   // several values, one body (D-363)
    (*) { println("Other"); }             // Default case
}
```

### 1.2.1 `pick` Destructuring

`pick` supports destructuring for structs and enum variants:

```nitpick
pick (event) {
    (MouseClick { x, y }) { ... },
    (Net.Disconnect(reason)) { ... },
    (*) { ... }
}
```

In a lending `pick` these names are views of `event`'s fields and payload
(D-266); in `pick (move(event))` they own them.

An arm that can never run is `NITPICK-PICK-004` (D-363; DEF-562, DEF-765). That is an arm after
`(*)` or after a struct pattern with no guard, and one whose value, range or variant an earlier
arm with no guard already takes, whatever its own guard: put the guarded arm first. A range that
only several earlier arms cover between them isn't reported. An arm with a label isn't judged by
an earlier range or struct pattern, or, when it has a guard, by an equal pattern, since a `fall`
may enter it.

> *[2026-11-04, 1.6.1e landing 177d2b, DEF-537 and DEF-545 with DEF-472:]* **A struct destructure with no guard takes every value, and a guarded one covers nothing.** `(P { a, b })` binds the fields and always matches, so a `pick` that holds one is exhaustive as with `(*)`, and what its arms did counts after it: a `Result` an arm rewrote is unchecked again, a page an arm made again is unsealed, and a binding every arm assigned is assigned. Until this landing definite assignment took such a `pick` as one that may run no arm and kept the state from before it: `c1` 60 → TAINT-001, `c2` 97 → WILDX-002. `(P { a, b }) where (g)` takes a value only where `g` holds, so a struct `pick` whose every arm has a guard is `NITPICK-PICK-003` at the pick, whatever the guards cover together, as a guard never counted over an enum, a `bool` or beside `(*)`. Until this landing it was accepted, and a value no guard took trapped at run time: `x1a` 74 → PICK-003, `e1` 74/60/60 → PICK-003. The road is a last arm with no guard, a destructure or `(*)`. An arm after an unguarded destructure can't run; it's read as any arm is, and it isn't reported as an arm after `(*)` is (`NITPICK-PICK-004`), so what it rewrites counts after the `pick`.

> *[2026-11-01, 1.6.1e landing 177a, P, DEF-410's row; D-266's note:]* **An arm that binds a name holds the selector's place for the arm, whoever writes it.** A write through a held pointer, a holder or a pointer parameter changed the variant under the binding: `Msg->:q = @m; pick (m) { (Msg.Text(x)) { discard(raw setp(q)); … x … } }`: `q9_wild_ptr` 97 → 97 → BORROW-015, a MachineFault at a fabricated address. It is `NITPICK-BORROW-015` now, `pick` the statement and `pick` the expression alike; `_` binds nothing and raises nothing. Copy what you need out of the arm, or write after the `pick`. On a pointer parameter it reads the callee's summary, so a read-only callee stays legal and a write the summary misses stays open (`w31_param_helper` 97 → 97 → 97, DEF-298's writer face, landing 179). Over-refused, the list after landing 180: a write through a pointer the arm itself binds (`pw_write_through_binding` 126 → 126 → BORROW-015), a read-only callee over a local's pointer (`pr_local_read` 67 → 67 → BORROW-015), a sibling field's writer through the root (`pf_field_other` 67 → 67 → BORROW-015). **A selector with no named root is held too** (DEF-967): `pick (<-(raw get(hp)))` holds what the call's pointer may point at, which is the whole of `hp`'s target when the callee hands back a part of it, so a write of another part is refused as it is through a named `EB->:e = raw get(hp);`. A selector that is a call's value holds the views it carries. A store through a pointer the arm itself binds stays legal there where neither the pointee's type nor the selector's can stand inside the other; handed to a callee, that pointer is refused, as `pw_write_through_binding` is.

### 1.2.2 `pick` Control Modifiers

*   **`fall label;`** — falls through to the labelled arm. There is no implicit fallthrough.
    *   **The target is a later arm, by source order** (DEF-487, 2026-11-04, landing 177d2b; `NITPICK-TYPE-111`). A
        `fall` to the same or an earlier arm is a loop that carries neither `decreases` nor `unbounded`, and D-304
        declined a silent hang as the default, so it's refused whether or not it makes a cycle. The road is a loop
        around the `pick`, which takes D-304's clause.
    *   **The target binds nothing, and is an arm of the same `pick`** (DEF-139, DEF-140; 1.6.1d step 3;
        `NITPICK-TYPE-090`, `NITPICK-RESOLVE-002`). A `fall` enters the labelled arm's body without
        matching its pattern, so an arm that binds a name would extract its bindings from a payload
        the selector may not hold; fall only to an arm whose pattern binds nothing (a value, a
        payload-less variant, `(*)`). A label no arm of the `pick` carries is the identifier's own
        RESOLVE-002. The falling arm's own bindings are dropped at the `fall`, as at every exit from it.
    *   **Only inside a `pick` arm** (DEF-233, 1.6.1e landing 111; `NITPICK-TYPE-094`): a `fall` outside
        any `pick` arm, and a `give` outside a `pick` EXPRESSION's arm (a statement `pick`'s arm gives
        nothing, whatever encloses it: the INNERMOST pick governs, for `give` as for `fall`, so a `give`
        in a statement `pick`'s arm nested inside a `pick` expression's arm is refused too), are refused
        at the statement -- each means something only there, and until landing 111 either one in a
        plain body reached the emitter and stopped the compiler without a message. Inside a `defer`
        body either one is `NITPICK-TYPE-040`, the cleanup rule's (§4.5): the body runs at its scope's
        exit, after the arm it was written in has finished.
*   **A `where` guard decides and does not consume** (DEF-138; 1.6.1d step 3; `NITPICK-TYPE-089`): a
    `move` of the arm's own binding inside its guard is refused — the guard runs before the arm is
    chosen, over bindings copied out of the selector, and a guard that fails hands the same payload
    to the next arm. Read the binding in the guard; move it in the body.
*   **A `where` guard does not write its own arm's binding** (D-381; DEF-886; landing 177d2k;
    `NITPICK-TYPE-120`): in a consuming `pick`, when the binding's type may drop (a type parameter, `Self` and an
    associated type count), an assignment rooted at
    it, `@b`, `$$m b` and a `Self->` call on it are refused inside its guard, for the same reason: a
    write can free what the selector still holds, and the next arm binds and frees it again. `@b` to a
    callee that only reads is refused too, since the checker doesn't read the callee: hand that callee
    `$$i b`, a shared claim, which reaches no writer (`NITPICK-BORROW-013`). Read the part in the guard
    (`b.len`); write in the body.
*   **A consuming `pick` doesn't bind a `nodrop` field by value** (DEF-874's pattern face; landing 177d2m;
    `NITPICK-TYPE-119`): a `nodrop` field holds what another owner drops, so a binding of it by value in a
    `pick (move(v))` pattern would drop it at its arm's end, whatever the value. Leave the field out of the
    pattern, or pick the struct by place, `pick (v)`, whose bindings are views; or, where nothing else of `v`
    is read, move the field into a `nodrop` slot, `nodrop wild F:t = move(v.f);` (MEMORY_REFERENCE §2.2).
*   **An arm over an enum names one of ITS variants** (DEF-142; 1.6.1d step 4; `NITPICK-RESOLVE-002`):
    `(K.C)` over a `K` that has no `C`, or `(Other.A)` — another type's name before the dot — is refused
    at the pattern, naming the enum, the missing name and the variants it has. Until that step such an
    arm was admitted by every pass (the binding typer looked a variant up only to type its payloads,
    the exhaustiveness analysis asked which variants the arms cover and never whether an arm covers
    anything) and died in the emitter as `EMIT-002`, a compiler-defect report for a program mistake.
*   **An arm over a fixed-point selector matches the number it writes** (DEF-204; 1.6.1e landing 87): a
    `tfp` or `dim256` selector is compared as its Q integer, so a value pattern `(2tfp64)`, a fraction
    `(2.5tfp64)`, a negated one and each bound of a range are lowered as their exact Q constants (the
    conversion a literal goes through). Until that landing the pattern's integer PAYLOAD was written
    whatever the selector: `pick (q) { (2tfp64) { … } }` compared the Q value of `q` with 2 and never
    took the arm, in silence, a range likewise, and a fraction or a negated pattern was `EMIT-002`.
*   **A consuming arm owns what it binds until the arm ends** (D-216, DEF-121; 1.6.1d step 3): the
    bindings of `pick (move(v))` are dropped at the arm's end and at every exit from it (`pass`,
    `break`, `give`, `fall`), in the statement form and the expression form alike; a payload the arm
    moves out (`give move(x)`, `string:y = move(x)`) leaves with the move.
*   **`give expr;`** — yields a value out of the `pick` block when it is used as an expression. Every path of such an arm ends in
    `give` or leaves (`pass`, `fail`, `exit`, a trap, `fall` into another arm, `break`, `continue`): an arm that can reach its end
    without giving is `NITPICK-FLOW-001` (DEF-284, landing 152 -- D-323's rule, asked of an arm), since the `pick` would otherwise
    yield its slot's vacant zero; an `if` without `else`, a counted loop and a `when` complete as wholes, a `while (true)` with no
    `break` of its own never does. A `give` anywhere in the arm -- at its top level, under an `if`, inside a loop -- hands the pick
    its value and is held to the pick's type: the slot's expectation where there is one, else the FIRST `give` met in source order
    sets it and every later `give` must fit it exactly (`NITPICK-TYPE-007` at the give; DEF-283, landing 152 -- before it a give
    below the arm's top level was typed against nothing). A `give` may not hand out a borrow of what its arm declares
    or binds (`NITPICK-BORROW-002`; D-004 rule 3, DEF-566): the arm ends, and whatever takes the value goes on. Give a borrow of
    something declared outside the `pick`, or a copy.

> ⚠️ **`(!)` is removed** (D-061). An earlier revision of this section listed it as
> the *unreachable* marker. It let an arm be **elided from exhaustiveness**, and
> the arm most likely to be elided is the one D-008 requires for a `tbb`
> selector — asserting that a value cannot be ERR, which is the least safe
> assumption available in the type.
>
> An arm the author believes cannot occur is written as an ordinary arm whose body
> is `#unreachable()`: explicit, greppable, and it traps rather than silently
> proceeding. That also retires a second spelling of one idea.

> **`pick` must be exhaustive**, and a `tbb` selector additionally **requires an
> explicit `ERR:` arm** (D-008 §5.1). `(*)` may not absorb the ERR case, or a
> tainted value ends up steering a branch.
>
> *[2026-12-23, DEF-812:]* **A guarded `(*)` before the `ERR:` arm lets ERR by.** Arms are
> tried in source order, and `(*) where (g)` may stand before `ERR:` (an unguarded `(*)`
> may not: every arm after one is `NITPICK-PICK-004`). A selector holding ERR goes past it
> to the `ERR:` arm, and `g` isn't evaluated.

### 1.3 `pick` Guards and Macros
The `pick` construct can also match on macro invocations, and individual arms can be guarded by a conditional `where` clause:

```nitpick
pick (ast_node) {
    MyMacro!(a, b) where (a > b) {
        // executes if it matches MyMacro! AND a > b
    }
}
```

### 1.4 Ternary Operator (`is`)
Nitpick supports a ternary conditional operator for concise expression branching. To avoid overlap with the safety/unwrap `?` operator family, Nitpick explicitly uses the `is` keyword rather than `?`.

```nitpick
// Syntax: is (condition) : true_expr : false_expr
int32:max = is (a > b) : a : b;
```

---

## 2. Iteration

Nitpick supports `break;` to exit the innermost loop, and `continue;` to skip to the next iteration across all loop types.

> *[2026-11-03, 1.6.1e landing 177d1, DEF-464, DEF-465:]* **A `break` or `continue` needs an open loop.** With none, or with a label naming no open loop, it's `NITPICK-TYPE-109`. A loop that has ended, or one in the function that called this one, isn't open.
>
> **A bare `break` whose nearest breakable is a `pick` arm is `NITPICK-TYPE-110`,** in statement and expression arms and in an `if` in the arm. An arm ends by itself, and leaving the loop takes `break label;` (§2.5). In C, C++, Java, JavaScript, Go, Swift and D a `break` there leaves only the `switch`, so a carried-over line would otherwise compile and mean something else. Refusing is the choice that can be undone. `continue` means one thing everywhere and stays legal in an arm, and so does a `break` of a loop written inside the arm.

> **Every `while` and `when` says why it ends (D-304, 1.5.8c).** The head
> carries exactly one of `decreases E` — a plain integer that is at least zero
> and smaller on every trip, checked at the top of the body in every build
> (`DecreasesViolated`) and proven where it can be (the `terminate` rows) — and
> `unbounded`, the greppable acknowledgment that the loop may not end (an event
> loop, a read-to-end-of-input loop), with its reason on the line above
> (D-316). The clause comes BEFORE `invariant`. A `while`/`when` with neither,
> or both, is `NITPICK-TYPE-072`; `for`, `loop` and `till` are bounded by
> construction and take neither, TYPE-072 again. A `for` walks a range, a slice
> or an array (D-166's counted lowering, D-329's last visit, DEF-461's TYPE-108;
> §2.3), never an `Iterator` (D-377, `NITPICK-TYPE-117`), and `loop` and `till`
> count to their limit, a step that would pass the `int64` edge trapping
> `IntOverflow` (D-022, D-210, DEF-828; §2.4). On a `for` the message reads
> "a `for` loop is bounded by construction and takes neither `decreases` nor `unbounded` (D-304): a `for` walks a range, a slice or an array (D-329, D-377), and `loop`/`till` count to their limit, a step past the `int64` edge trapping (D-022, D-210)",
> and on `loop` and `till` the same after "a `loop` statement" and "a `till`
> statement". Until landing 177d2h2 this sentence held every `for` bounded and
> cited no guarantee; a `for` over an `Iterator` had none (DEF-827), and a step
> past the edge wrapped (DEF-828). VERIFICATION_REFERENCE §4b is the whole of it.

### 2.1 `while` Loop
Standard condition-based loop.

```nitpick
while (x < 10i32) decreases 10i32 - x {
    x += 1i32;
}
```

**Walking an `Iterator` (D-377).** A `for` doesn't walk an `Iterator` (§2.3,
`NITPICK-TYPE-117`); a `while` does, calling `next` by hand. Where the caller
can call a `pure never fails` count of the items the iterator has left, the
`while` names it as its measure. D-304 (2) checks it at the loop's head on
every trip, so an iterator whose count doesn't fall from one trip to the next
traps `DecreasesViolated` rather than spinning forever. Here `c` is a `Count`,
which implements `Iterator` and offers
`func:remaining = int64(Count->:self) pure never fails`:

```nitpick
while (true) decreases raw c.remaining() {
    int32?:o = raw c.next();
    if (o == NIL) { break; }
    s = s + (o ?? 0i32);
}
```

`next` answers `NIL` when the walk is done, and the loop leaves by that
`break`. A count of zero passes the check: the trip at count 0 enters the body,
and its `next` answers `NIL`, so an iterator with no items takes that one trip
and one with three items takes four. Where the caller has no such count, the
loop takes another real measure, or `unbounded` with its reason on the line
above (D-316).

**A cap on a loop's trips (D-316, D-378).** A countdown measure that tracks no
progress toward the loop's normal exit is a cap: a first measure m allows at
most m + 1 trips (m + 1 when it falls by one a trip), and a loop whose
condition still holds after them traps at its next visit to the head. Write one
only when the
number is defended, that is, when its source is stated (a structure's size or
capacity, a format's limit, a proven numeric bound, a retry count a requirement
sets), so a correct run on valid input never needs more trips, or the
requirement says to stop there. Put the reason in a comment of one line or more
whose last line is directly above the loop's head. A number a correct run on
valid input could need more of, with
nothing stated, is a guess: write a real measure, or `unbounded` with its
reason. A fixed point's round budget whose end refuses the program by name, as
`LOCK_ROUNDS` does, is neither: D-378 (2) accepts it because it fails closed
and says so, not as a defended cap, and whether it takes a real measure or a
reason line is still open. There is no `capped N` clause. What the program does
at the cap depends
on who can reach it. Two forms:

- **Local recovery first.** Where a correct program can reach the cap (bad
  input, contention, retries used up), the cap is in the condition or a
  `break`, the `while` still states its `decreases`, and the code handles
  reaching it: an error the function returns (`npkg/elf.npk`'s ULEB128 read is
  the model), or a named refusal after the loop (`src/driver/pipeline.npk`'s
  `LOCK_INTERNAL` at the end of its round budget):

```nitpick
int32:tries = 0i32;
bool:sent = false;
// at most 3 attempts: the retry count the protocol requires
while ((!sent) && (tries < 3i32)) decreases 3i32 - tries {
    sent = raw try_send(link);
    tries = tries + 1i32;
}
if (!sent) { fail ESend; }
```

- **A trapping cap,** a countdown in the measure only, where nothing but a
  broken invariant of the program itself can reach the cap, the case where a
  contract traps (D-221; `src/frontend/macro/expand.npk`'s parent-chain walk is
  the model):

```nitpick
int64:left = par.count;
int32:back = v;
// each entry was pushed once, so a walk back to the root is no longer than
// the list: passing `left` means a cycle, a broken invariant, and traps
while (back >= 0i32) decreases left {
    back = par[back => int64];
    left = left - 1i64;
}
```

### 2.2 `when` / `then` / `end` (State-Tracked Loop)
A specialized `while` loop that inherently tracks **whether the body ever executed**. It eliminates the need for external state-tracking boolean flags.

```nitpick
when (x > 0i32) decreases x {
    // Loop body
    x -= 1i32;
} then {
    // Executes if the body ran AT LEAST ONCE —
    // including when the loop was exited early via `break`
} end {
    // Executes ONLY if the condition was false to begin with,
    // so the body never ran at all
}
```

**`then` and `end` partition the outcomes exactly.** One of them always runs, and
never both:

| Outcome | Clause |
|---|---|
| body ran ≥ 1 time, condition later became false | `then` |
| body ran ≥ 1 time, exited early via `break` | `then` |
| condition false initially — body never ran | `end` |

Both clauses are optional.

**What's assigned only in `then` or `end` doesn't count after the loop.** The
analyses don't decide which of the two runs, so a binding first assigned there
is still unassigned after the `when`, even when both clauses assign it:

```nitpick
int32:r;
when (x > 0i32) decreases x {
    x -= 1i32;
} then {
    r = 1i32;
} end {
    r = 2i32;
}
exit r;    // NITPICK-ASSIGN-001: give `r` a value before the loop
```

> **This corrects an earlier revision** which sent `break` to `end` and reserved
> `then` for normal completion. That grouping made `end` mean *either* "never
> ran" *or* "broke out" — two unrelated outcomes — so telling them apart required
> a boolean flag, which is the exact workaround `when` exists to eliminate.
>
> The rule is simply **"did the body execute?"**, which is the property that
> cannot otherwise be recovered without tracking it manually. Whether a loop
> completed or broke out is normally evident from what the body did or from the
> break condition; whether it ran at all is not. (D-027)

> *[2026-11-05, 1.6.1e landing 177d2b2:]* **`then` and `end` grant the analyses nothing.** Which one runs isn't decided where it's walked, so what's assigned, tested or sealed in only them doesn't count after the loop, and what either moves or frees does (`DECISIONS.md`, "Where it is deliberately imprecise"). The loop's body keeps its own frame: a `break` in `then` or `end` belongs to the loop around the `when`.

### 2.3 `for` Loop
A range-based iteration loop utilizing type annotations and an iterable or range literal.

```nitpick
for (int64:i in 1..3) {
    // ...
}
```

> **Range form only, with a required typed binding** (D-023). Two forms are
> rejected:
>
> ```nitpick
> // for (int32:i = 0; i < 10; i++)   // C-style three-clause — not supported
> // for (i in 0..10)                 // untyped binding — not supported
> ```
>
> `loop` and `till` already cover everything the three-clause form provides, with
> better safety properties, so supporting both would mean two constructs for one
> job. Keeping `for` to ranges also draws a sharper line: **`for` iterates,
> `loop`/`till` count.**
>
> The typed binding is required because the language forbids implicit type
> inference outright — there is no `auto`, `var`, or `let`.
>
> **What `for` iterates (D-166, D-377):** a range, a slice or an array. A
> `for` over anything else that is no `Iterator` is `NITPICK-TYPE-033`, which
> for a struct `P` reads "`P` is not iterable: `for` takes a range, a slice or an array (D-023, D-377); an `Iterator` is walked by `while`, and `loop`/`till` count".
> **The binding's type must equal the element
> type**: no wrap, no widening. Anything else is refused at the checker by
> name (`NITPICK-TYPE-007`, the type mismatch at the binding — this sentence
> named `TYPE-033` until 1.6.1d step 4, DEF-133's d6), never at a backend rung.
>
> *[2026-12-23, DEF-808:]* **An end of a twisted range holding ERR traps to `failsafe` with `TbbErr` at the loop's
> head**, before the first trip, either end and in both spellings, as a counted loop's bound does (§2.4's table, D-008 §5). It ran from
> the carrier's minimum, or not at all, in silence. A range is a value, so building or copying one that holds ERR
> traps nowhere: the `for` that walks it is the decision. Test the ends with `is_err` first where ERR is expected.
>
> *[2026-12-01, 1.6.1e landing 177d2h2, DEF-827, D-377:]* **A `for` over an `Iterator` is `NITPICK-TYPE-117`.** D-166's fourth form, a value whose type implements the prelude trait `Iterator` (`assoc:Item; func:next = Item?(Self->:self);`, `NIL` ending the loop, from 1.0.9d), is struck. It stated no clause, had no run-time check and no `terminate` row, and spun forever over an iterator whose `next` never answered `NIL`. This paragraph said that "after the loop it is at its end", which was false: such an iterator has no end, and a body that reset the iterator restarted the walk. A `for` over an `Iterator`, or over a pointer to one, is refused at the `for` before the rest of the loop is checked, so it reaches neither the `pure`-body rule (DEF-396) nor the manual-storage rule (DEF-484) that this form alone met. For an iterator type `Repeat` the message reads "`Repeat` is an `Iterator`, and a `for` walks only a range, a slice or an array (D-377): a `for` over an `Iterator` states no clause and could run forever. Walk it with `while`, naming a `pure never fails` count of what remains as the measure, for example `while (true) decreases raw it.remaining() { ... raw it.next() ... }`, or `unbounded` with its reason on the line above where there is no count (D-304, D-316)". The road is §2.1's `while`.
>
> *[2026-11-03, 1.6.1e landing 177d1, DEF-461:]* **A range `for`'s binding is its loop's own counter, so it takes no assignment, no `@` and neither claim.** Any of them is `NITPICK-TYPE-108`, in a `defer` in the body too, and `$$i` with them: `$$i` and `$$m` are one pointer type. The latch ends the loop only when the counter lands on its bound, and the verified build's bound on the binding rests on that. The spelling is a copy, `int64:j = i;`, and `while` is the road for a counter that jumps.
>
> **An element binding is a copy, and writing it changes the copy.** `for (int64:x in a) { x = 9i64; }` leaves the array's bytes and the loop's count as they were, through `@x` and over a slice too. Over an owner the binding is on loan, so a write is `NITPICK-TYPE-085`. `$` of `loop` and `till` isn't writable (`NITPICK-TYPE-024`).
>
> *[2026-11-01, 1.6.1e landing 177a, F, DEF-410's row:]* **A `for` over a call's result or a range holds that view's header for its whole body** (the header is read once, before the first step), so a write-capable access of the view's owner in the body is `NITPICK-BORROW-015`: `for (uint8:b in string_bytes(s)) { s = …; }`, over `raw mkv(s)`, over a ternary of views, over `l[0...2]` with `grow(@l)` in the body: `f1_write` 44 → 44 → BORROW-015, `f2_slice_grow` 229 → 229 → BORROW-015, `h3b_for_write` 44 → 44 → BORROW-015, each read freed bytes before. Bind the data first, or write after the loop. A slice local has its holder's party; an `Iterator` holding a borrow, or a slice local of owners, is `NITPICK-BORROW-009` at the loop's head. **What this does not reach:** a `for` over a named array of owners, a field holding one or a dereference of one has no party, so `for (string:x in a) { a[0i64] = …; … x … }` is accepted and reads freed bytes (`fa_arr_owner` 83 → 83 → 83; DEF-421, OPEN, the first item of landing 177b); a plain element stays legal (`fa_int_arr_ok` 67 → 67 → 67). `while`, `when`, `loop`, `till` and `if` hold no view across their block (their conditions and bounds are read to scalars), one line per `StmtKind` in `meta/roadmap/1.6/1.6.1e.md`'s landing-177a record, under THE CLASS, ONE LINE PER KIND.
>
> *[2026-11-01, 1.6.1e landing 177b, DEF-421:]* **A `for` over a NAMED array or slice of owners holds the iterated PLACE for its whole body** (`push_for_place_party`, alias.npk: one view party on the place, raised beside F's), so a write-capable access at the place, above it (`o = …`, `seto(@o)`) or below it (`a[0i64] = …`, `a[0i64].w0()`), in the body or in a callee, is `NITPICK-BORROW-015`: `for (string:x in a) { a[0i64] = …; … x … }` read the freed element's first byte, 83, on 175, 176b and 177a; over `o.a`, `<-pa`, a `string[]` parameter and `arr[lo...hi]` the same; a sibling by path (`o.z = 5`, `list_push(@o.l, …)`) and plain elements stay legal; an element that may drop counts (`elem_may_drop`: a `T`, a `Self`, an owner at any depth, the fuel's end); a pointer, slice or function-value element does not; and a place whose type the pass cannot read holds its party too. Bind the data first or write after the loop. Over-refused on purpose, the pass reading no bound (post-180): a dead write, a write to another element, a write in a `defer` of the body, a copy parameter's array.
>
> *[2026-11-04, 1.6.1e landing 177d2b, DEF-517:]* **A `for` or `pick` binding holds what its source reaches, and a variadic slot holds what its arguments reach.** Such a binding has no initialiser: its value comes from the iterable or selector, so a read of it carries that expression's chain. `for (int32[]:q in ps) { pass q; }` and `pick (e) { (EV.A(s)) { pass s; }, (EV.Z) { … } }` hand the caller `ps`'s and `e`'s chains, and a caller keeping the result past that storage is `NITPICK-BORROW-002`, where each read freed bytes before: 83 at both legs, with no `=>!` and no lock. A guard through a lock pointer read this way hung on a freed lock. `pass vs[0i64]` over `..*T[]:vs` answers the same way for every argument, since the slot's one bit in the summary means "any". It's the whole source's chain, not the one element's, so a helper that stores a binding through a parameter is `NITPICK-BORROW-009` at a caller handing it a view of a frame's storage, as `<-out = ps[0i64]` always was (a right program of that shape was accepted before; the two spellings now agree). **What this doesn't change:** a binding has no borrow state of its own, so an iterable or selector holding a borrow of THIS frame stays `NITPICK-BORROW-009` at the loop or the `pick`.
>
> *[2026-11-05, 1.6.1e landing 177d2b's GO, DEF-567, open:]* This doesn't reach through a pointer to a variadic tail yet: `int32->[]->:pp = @vs; pass (<-pp)[0i64];` hands back an element with no chain, and reads a local of a frame that's gone (AST_REFERENCE's note on the tail).

### 2.4 Counted Iteration (`loop` and `till`)
For rapid, highly-optimized counted iteration, Nitpick offers `loop` and `till`. They automatically manage the iteration counter and expose it inside the block via the special `$` keyword. **`$` is an `int64`, whatever the bounds' type**: in `till(10i32, 1i32) { int64:k = $; }` the bounds are `int32` and `$` is still `int64`.

> `$` has one other home (1.5.1, V-5; lowered at 1.5.2): inside a `Rules`
> body it is the SUBJECT — the value the rule is asked of (VERIFICATION §2).
> The same node, one meaning, "the value under consideration"; the two
> constructs cannot nest, so no reader has to remember which `$` this is.

**`till(limit, step)`** — the simple form. Counts **up from 0** to `limit`.
```nitpick
till(10i32, 1i32) {
    x += $;  // '$' ranges from 0 to 9
}
```

**`loop(start, limit, step)`** — the controlled form. **Direction is inferred**
from `start` and `limit`.
```nitpick
loop(0i32, 10i32, 1i32) {
    x += $;  // ascending:  0, 1, ..., 9
}

loop(10i32, 0i32, 1i32) {
    x += $;  // descending: 10, 9, ..., 1
}
```

> ### `step` is always positive
>
> Because direction is inferred from the bounds, `step` controls **only the size
> of the jump**. A negative step is a **compile error**; so is a zero step, which
> could not terminate. Where the step is not a literal, `--verify` discharges
> `step > 0` as a proof obligation, falling back to a runtime check that traps to
> `failsafe`.
>
> This makes a whole bug class unrepresentable. In C-style loops, pairing an
> ascending range with a negative step produces an infinite loop, and the mistake
> is invisible because the sign lives in a different clause from the bounds. Here
> the programmer never states the direction, so it cannot fall out of sync with
> the bounds. (D-022)
>
> A step past the `int64` edge is a different road to a loop that doesn't end,
> and it is closed too: a step whose next value would pass the edge traps
> `IntOverflow` (the table's row below; D-210, DEF-828). Until landing 177d2h2
> it wrapped: `till(9223372036854775807i64, 4611686018427387904i64)` never
> ended, and `loop(1i64, 10i64, 9223372036854775807i64)` ran its body a second
> time with `$` below zero.

| Case | Behavior |
|---|---|
| `step` negative or zero | compile error |
| `start == limit` | zero iterations |
| `till` with `limit <= 0` | zero iterations — `till` ascends from `0` |
| a bound is `tbb` holding ERR | traps to `failsafe` — a loop bound is a control-flow decision (D-008 §5) |
| a `uint64` bound at or above 2^63 | traps to `failsafe` with `IntOverflow` — the counter `$` is `int64`, and a value that does not fit it is D-210's trap (1.6.1d step 2) |
| a counted step that would pass the `int64` edge | traps to `failsafe` with `IntOverflow` (−4110) at the step, before the value is stored — the next value of `$` doesn't fit `int64`, D-210's overflow (DEF-828, landing 177d2h2). A loop whose next value fits keeps its trips: `loop(9223372036854775799i64, 9223372036854775807i64, 4i64)` runs twice and lands on the edge |
| a bound wider than 64 bits, or not an integer | refused, `NITPICK-TYPE-068` — a bound is `int8`…`int64`, `uint8`…`uint64`, or a `tbb` up to 64 bits; nothing else has a counter (1.6.1d step 2) |

**So every counted loop arms `IntOverflow`** (D-179's note, landing 177d2h2).
The reach analysis counts it wherever it walks a `loop` or `till`: in any
function of the program's own modules, called or not, and in any function the
program reaches. A `failsafe` must name `(IntOverflow)` there, `(*)` counting for
nothing, or the program is `NITPICK-REACH-002`: "`failsafe` does not name `IntOverflow`, which can reach it (D-179): add the arm — `(*)` counts for nothing here, so a new failure mode is always acknowledged before the program compiles again".
Until that landing only a `uint64` bound armed it.

`till` and `loop` are **not redundant**: `till` ascends from zero only, while
`loop` handles arbitrary start points and both directions.

> **The head is checked since 1.5.4 (steps 0 and 3; DEF-28, DEF-29, DEF-30;
> S-46, D-270).** `loop` takes three arguments and `till` two, and a step written as
> a literal or a negated literal must be positive — `NITPICK-TYPE-068`. The
> compile error the table above promised was never implemented before: a
> `till(3i32, 0i32)` compiled and trapped `BadStep` at run time, and a
> two-argument `loop` died at the emitter with no span. A computed step keeps
> the run-time check, which is the manifest's `loop-step` row's guard,
> elided when the row is discharged. The compile-time evaluator's counted
> loops agreed with none of this until 1.5.4 (direction by the step's SIGN,
> a two-argument head read as `loop(lo, hi)`, `till(limit, step)` read as a
> loop from `limit` to `step`); they read the head by kind and take the
> direction from the bounds now, exactly as the emitter does, so a `comptime`
> function's value is its run-time twin's.

**There is no `loop { }` infinite form and no do-while construct.** `while (true)
unbounded` is the idiom for an unbounded loop — the keyword is the
acknowledgment D-304 (4) asks for, with the reason on the line above (D-316).
`FORMAL_DRAFT` 05 §5.4.3–5.4.4 defines `till` as do-while and `loop` as
infinite; that reading is **struck** (D-022).

### 2.5 Loop Labels

To break out of nested loops, a loop may be labelled with an identifier and a
colon:

```nitpick
// the outer loop runs until the inner one breaks out of it
outer: while (true) unbounded {
    // the inner loop ends only through `break outer`
    while (true) unbounded {
        if (fatal_error) {
            break outer;
        }
    }
}
```

`break label;` and `continue label;` both target a labelled loop.

---

## 3. Discarding Values

To deliberately ignore an expression value, unused variable, or unused parameter and suppress compiler warnings, Nitpick provides the `discard` statement.

*   **`discard(expr);`**: Discards the provided expression.
*   **`_~ expr;`**: A shorthand prefix operator that desugars to `discard()`.

```nitpick
int32:unused_val = 100i32;
discard(unused_val);

// Or using the shorthand operator
_~ 42i32;
```

---

## 4. Statement-Level Constructs

Adopted from `FORMAL_DRAFT` 05 with corrections. See
`GRAMMAR_ADOPTION_CONFLICTS.md`.

### 4.1 Block Statements

A block is zero or more statements in braces `{ … }`. Blocks introduce a lexical
scope: variables declared inside are invisible outside, and scope-managed
bindings are destroyed at the closing brace.

### 4.2 Condition Pedantry

Two checks that the compiler enforces aggressively:

*   **`NITPICK-IF-002`** — an `if` condition must evaluate to a strict `bool`, and
    the assignment operator is **rejected** inside it. `if (x = 3)` is a compile
    error; use `==`.
*   **`NITPICK-IF-001`** — an `else` without an immediately preceding `if` is an
    error rather than a cascade into vague expression parsing.
*   **`NITPICK-WHEN-001`** — an orphaned `then` or `end` without a preceding `when`.

### 4.3 Returns

*   **`pass expr;`** — returns a successful `Result<T>`.
*   **`fail errCode;`** — returns an errored `Result<T>`.
*   **`relay expr`** / **`_^ expr`** — *(expression, not a statement)* propagates:
    if `expr` is an error the enclosing function returns immediately **with that
    same error code, verbatim**; otherwise the expression yields `.value`
    (D-080). This is the ordinary way to forward a failure, and it exists because
    hand-writing the equivalent — `if (r.is_error) { fail r.err; }` — is
    written wrong often enough to matter: the prototype's own stdlib forwards the
    original code in **0 of 19** such sites, substituting `fail 1;`.
*   **`return Result{value: v};`** / **`return Result{err: e};`** — the literal
    form, the long spelling of `pass` and of `fail`. A literal names ONE field:
    the form that named both is retired (DEF-373, landing 171, 2026-10-30), and
    a literal naming both is `NITPICK-TYPE-101` at the literal
    (`TYPE_REFERENCE.md` l.1655, "A literal writes ONE field"). *[Corrected at
    landing 177d2v2's record, 2026-12-21: this bullet still
    called the literal the only way to return a value and an error together.]*
*   **Every path of a function body ends in one of these, or in `exit` (in
    `main` and `failsafe`) or a trap** (D-323, 1.6.0 step 5c; `NITPICK-FLOW-001`
    at the function). A body that can reach its own closing brace is refused: a
    `NIL` function passes `NIL`, a fallible function names its failure on every
    path, `main` exits. There is no implicit return and no implicit value — until
    1.6.0 step 5c the emitter silently returned a zero (for a fallible function a
    SUCCESS carrying zero), which is what the rule exists to refuse. The flow
    walk is conservative towards refusal: an `if` without `else` completes, an
    `if`/`else` completes if either arm does, a `pick` if any arm's body does (an
    arm ending in `fall` continues into the next arm), a `while (true)` with no
    `break` never completes, every other loop and `when` completes as a whole. A
    bare `#unreachable();` is a trap as `!!!` is and never completes (DEF-225,
    landing 93); under another expression — an initialiser, an argument — the
    statement is one that completes.

> `FORMAL_DRAFT` 05 §5.7 describes `pass` as sugar for `return ok(expr);` and
> `fail` as `return err(expr);`. **Both are wrong.** `ok()` is the taint-clearing
> builtin, not a `Result` constructor, and `err()` does not exist. `pass` and
> `fail` construct `Result` directly — see `TYPE_REFERENCE.md` §11.2 for the
> desugaring.

### 4.4 Assertions

*   **`prove(cond);`** — a **compile-time** proof obligation, decided by Z3 in the
    VERIFIED build (`npkg verify`). Path-condition aware: enclosing branch guards are
    asserted as axioms first. If the solver does not discharge it, **the verified
    build fails** (`NITPICK-VERIFY-001`); the plain build lowers it to nothing and
    checks nothing. Until landing 177d2l (DEF-774), the verified build could discharge
    a false claim on a path where a signed `+%`, `-%`, `*%`, `<<`, `^`, `|`, `&` with no
    numeral mask, or `>>` by an amount that isn't a numeral, gives a negative result
    (VERIFICATION §1.2).
*   **`assert_static(cond);`** — compile-time constant evaluation; halts
    compilation if false.

> **Live since 1.5.4.** `prove` is a row the solver decides under the path
> conditions the encoder accumulates (VERIFICATION §1.2 lists them); its
> failure is the VERIFIED build's refusal, `NITPICK-VERIFY-001` (the plain
> build lowers it to nothing), and a discharged `prove` is knowledge for
> what follows. `assert_static` is folded by the frontend:
> `NITPICK-TYPE-069` when it does not fold to a constant or folds to
> `false`; in a `comptime` body both statements are evaluated per call.

> `FORMAL_DRAFT` 05 §5.8 calls `prove` "a **runtime** assertion" that "panics
> immediately". **That is wrong** and is struck — it contradicts
> `VERIFICATION_REFERENCE.md` §1.2 and `FORMAL_DRAFT` 12.5.1, both of which
> specify it in far greater detail as a compile-time Z3 obligation.

### 4.5 `defer`

Pushes a block onto a stack to run when the enclosing lexical scope exits.

```nitpick
wild int8->:buf = alloc(16i64);
defer { dalloc(buf); }
```

Runs on **every normal exit path** — scope end, `return`, `pass`, `fail`, `relay`, `exit` — **after the exit's value is evaluated** (D-136): `pass v` returns the `v` that was read at the `pass`, whatever the defers then do. LIFO, innermost scope first.

A `defer` body decides nothing about the function's outcome and leaves for nowhere (D-163 rule 7, `NITPICK-TYPE-040`): `fail` and `relay` are refused inside one, and since 1.6.1e landing 111 (DEF-233) so are `give` and `fall` -- the body runs at the scope's exit, after the `pick` arm it was written in has finished, so neither has a `pick` to reach (the compiler exited 3 in silence on either until then). Since landing 177d1 (DEF-417's half) so are a `break` and a `continue` whose loop is outside the body; a loop written inside the body keeps its own. Since landing 177d2b2 (DEF-417's other half) so are `pass` and `return`, where they trapped the compiler. `?!`, `??!` and `#unreachable();` in a `defer` body stay legal: they stop the program through `failsafe` with no re-entry (in a value `pick`'s arm `#unreachable();` is TYPE-039 anywhere, `defer` or no `defer`, an over-refusal, DEF-569).

> *[2026-11-01, 1.6.1e landing 176, DEF-405 + DEF-411:]* **A `defer` body is judged for the moment it RUNS, and it may not `exit`.** Until landing 176 the bindings analysis typed a `defer` body against the move state and the `is_error` refinement at its REGISTRATION, and the body ran at the scope's exit, so a `move`, a free or a re-assignment between the two left the body reading vacated storage (a wrong value, exit 50 at both legs, on every landing to 175; a stale plain pointer through a `Result<int64->>`). Three rules now: (i) the body inherits NO `checked`/`errchecked` refinement -- it tests `is_error` for itself, else `NITPICK-TAINT-001`; (ii) what a registered body reads is PENDING until its block ends, and a `move` of a pending binding before then is `NITPICK-MOVE-001`, a `dalloc`/`destroy` of one `NITPICK-MOVE-002`, each naming the `defer`'s position -- the body's OWN move or free of what it reads (`defer { dalloc(buf); }`) is the idiom and stays legal, and a body inside a body leaves its reads to the outer block; (iii) `pass v` of an OWNING `v` that an earlier `defer` reads is the same MOVE-001: D-136 evaluates `v` first, for an owner that evaluation is a move, and the body would run over the vacated `v`. And `exit` inside a `defer` body is `NITPICK-TYPE-040` beside `fail`, `relay`, `give` and `fall` (DEF-411: the emitter ran the scope's defers at the `exit`, the body held the `exit`, and the recursion trapped the compiler with no message): an `exit` decides the whole program's outcome, which a cleanup may not. *176b (the same day; management_11's review A):* a nested `defer` pends only its OWN reads -- the outer body's earlier reads are not the inner `defer`'s (R2) --, and a pending binding moved and REFILLED before its block ends is still MOVE-001, by position (R1, accepted; the relaxation after landing 180). And `pass`, `break` and `continue` in a `defer` body TRAP the compiler as `exit` did (DEF-417, LOW, fail-closed; TYPE-040 with the defer-relative loop counter after landing 180).

> *[2026-11-05, 1.6.1e landing 177d2b2, DEF-429, DEF-436, DEF-538, DEF-546, DEF-547, DEF-548:]* **A jump's road is walked where it goes.** A `break`, `continue`, `give` or `fall` runs the `defer` bodies of the blocks it leaves, last first, before it branches, and the analyses carry its state through those bodies to the frame it lands in, so what the road did is so there. Whether a road reaches a function's or a value arm's end is the same walk's answer (`NITPICK-FLOW-001`). A jump and the bodies it runs past the walk's depth, about 250 levels together, is `NITPICK-ASSIGN-003` at the jump, since a road the walk can't carry can't be judged. A road a silent trip of a loop sends out is met with the loop's way back whole, so it can lose what it set itself, a price: test or assign again (DEF-570).

> **`defer` does NOT run on a trap** (D-014). `!!!`, `?!` and `??!` transfer control
> directly to `failsafe` without unwinding. At trap time the state of the system
> is unknown, including how degraded it is, so no cleanup runs before the handler
> that understands the situation gets control.
>
> `FORMAL_DRAFT` 05 §5.9 says `defer` runs "via a panic". **Struck.**

### 4.6 `exit` and K-Semantics

**`exit code;`** terminates the process, and may appear only in `main` or
`failsafe` -- and never inside a `defer` body, even one written in `main`: `NITPICK-TYPE-040`
(DEF-411, 1.6.1e landing 176; §4.5's dated note; `break` and `continue` leaving a `defer` body are
`NITPICK-TYPE-040` since landing 177d1, and so are `pass` and `return` in one since landing 177d2b2).

> **Note (2026-10-09, 1.6.1e landing 104 — DEF-249):** `code` is an `int32`, exactly, held to it by the checker since this
> landing (`NITPICK-TYPE-007` at the operand otherwise; an entry point whose signature is already refused keeps that one report). Before it the operand was typed under the expectation and
> never held to it, so `exit may(argv.len);` of a fallible `may` passed the checker and `llc` refused the emitted module (the
> `Result`'s pair where an `i32` stands) — a loud failure in the wrong phase. A fallible value is unwrapped first: `?!`, `?|` or a
> `pick`.

A successful `exit` requires that **no unchecked manual memory remains
allocated** — the `<wildx-states>` map must be empty. Reaching `exit` with live
`wild` or `wildx` memory triggers the `failsafe` trap instead of returning;
`failsafe` is then permitted to clean up and exit cleanly.

This is why a memory leak is a *detected, controlled* condition in Nitpick rather
than silent corruption — and it is what lets arenas replace a collector without
losing the leak guarantee.

> **Made real at 0.10.1 (D-151).** "Successful" is load-bearing: the check
> runs on `exit 0` — a failure exit keeps its code, because overwriting an
> error report with a leak trap would destroy the error it was raising. A
> non-empty `<wild-live>` routes `-4105` to `failsafe`, which may call
> `wild_release_all()` and exit positive; `failsafe`'s own exit is exempt
> (the in-failsafe flag — the check runs once, at the program's exit), and a
> trap raised *inside* `failsafe` exits 70 directly rather than recursing.
> `wild_live_count()` is the program-visible view of the set. Managed-regime
> storage (string bodies — runtime-internal until its RAII lowering lands)
> is not in the set: the rule is about the `wild` regime, exactly as the
> paragraph above scopes it.
