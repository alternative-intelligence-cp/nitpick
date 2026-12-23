# Nitpick

> **⚠ Experimental. Not for production use.** Nitpick is a work in progress and
> will stay unstable for a while. The language, the compiler, what it emits and
> every library built on it can change at any time, with no compatibility
> promise. Don't build anything on it that you need to keep working, and don't
> use it anywhere a failure would matter.
>
> **The compiler has known open faults,** some of them memory-safety faults: a
> correct program miscompiled, or a wrong one accepted. The open ones are listed
> in
> [Issues](https://github.com/alternative-intelligence-cp/nitpick/issues?q=is%3Aopen+label%3Afault)
> and, in full, in the register
> [`meta/roadmap/OPEN_DECISIONS.md`](meta/roadmap/OPEN_DECISIONS.md). Safety is
> the design goal, not yet a guarantee.

A safety-critical systems language and its self-hosted compiler.

> **Looking for the C/C++ prototype that used to live at this address?** It is
> archived, fully browsable, as
> [`nitpick-prototype`](https://github.com/alternative-intelligence-cp/nitpick-prototype),
> with its documentation at
> [`nitpick-prototype-docs`](https://github.com/alternative-intelligence-cp/nitpick-prototype-docs).
> This repository is its successor — a fresh line that starts at version `0.0`,
> written in Nitpick and compiled by itself. A prototype clone that pulls from
> here will refuse to merge unrelated histories, which is the intended outcome.

**Status (2026-12-18):** self-hosting (cycle 1.4) and the first verification
cycle (1.5: `prove`, contracts, Z3) are done. Cycle 1.6 is open: analyzer
evidence over the compiler's own LLVM output (D-233). Most of the current work
is fixing faults found by our own testing, landed in small reviewed steps. The
compiler is Nitpick source, built by a committed snapshot of its own output
(`bootstrap/seed/`), and it rebuilds itself byte-identically on every full test
run. The runtime floor is hand-written LLVM IR, and nothing else is linked. The
build and test driver, `npkg`, is Nitpick too.

## Getting started

[`INSTALL.md`](INSTALL.md) takes a clean Linux machine to a working compiler in
about a minute — LLVM 20, a clone, three commands — and through a first program.
Everything in it was run as written.

Then [`nitpick-docs`](https://github.com/alternative-intelligence-cp/nitpick-docs) has a quick start, a cheat sheet, a guide to the driver model and the Bridge, and examples.

## What it is

Nitpick is built for software where a failure is a physical event rather than a
debugging inconvenience. Three things matter, in this order: **safety,
correctness, performance.**

What it is designed to give:

- **Every function returns `Result<T>`** except `main` and `failsafe`. There are
  no exceptions and no unhandled errors — a caller never has to ask whether *this
  particular* function can fail.
- **A trap is a controlled shutdown.** Anything uncaught routes through a
  mandatory `failsafe` handler, so a program with actuators live stops in a state
  someone chose.
- **No external dependencies.** No C, no C++, no third-party runtime. Everything
  in the trusted computing base is meant to be verifiable, and nothing crosses
  an FFI barrier where a fault could not be intercepted.
- **A large amount of compile-time checking, and the necessary amount at
  runtime.** That is the product, not the tax.

The language is deliberately demanding. It is not optimised for familiarity or
for brevity.

## How it's built

Nitpick is built mostly by AI agents working under its author's direction. Claude models write most of the code and run the tests and landings; models from other families, Gemini and GPT among them, review the work and take on smaller jobs. Every change is tested before it lands, and known faults are published as [public issues](https://github.com/alternative-intelligence-cp/nitpick/issues?q=is%3Aopen+label%3Afault), memory-safety faults included.

## Layout

See [`meta/LAYOUT.md`](meta/LAYOUT.md) for the tree and the reasoning behind it.

| Path | Contents |
|---|---|
| `src/` | the compiler — Nitpick source only |
| `bootstrap/` | the committed bootstrap snapshot (`seed/`), the retired generator, and the Python harness that runs until `npkg` parity is proven |
| `tests/` | every suite `nitpick.toml` declares — conformance, the rejection suites by stage, the real-backend programs, acceptance |
| `meta/specs/` | the language specification |
| `meta/roadmap/` | the plan, in numbered cycles |
| `npkg/` | the build and test driver, in Nitpick |
| `runtime/` | `npkrt.ll`, the runtime floor — hand-written LLVM IR |

## Specification

`meta/specs/` is the authority on language semantics.
[`DECISIONS.md`](meta/specs/DECISIONS.md) records every settled design decision
with its reasoning — start there when something looks unusual, because it is
recorded why.

## Licence

Apache 2.0. See [`LICENSE`](LICENSE).
