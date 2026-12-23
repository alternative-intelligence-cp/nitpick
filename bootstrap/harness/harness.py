#!/usr/bin/env python3
"""The Nitpick test harness.

THROWAWAY, alongside the seed (D-085). It lives in bootstrap/ rather than tools/
because it cannot yet be written in Nitpick: subset 1 has no directory reading
and no process spawning, and the runtime floor has no exec. The permanent
harness is `npkg test` (BUILD_REFERENCE section 7), written in Nitpick once
nlibc lands in cycle 0.8.

Run from the repository root:  python3 bootstrap/harness/harness.py

A full run takes minutes, because every test builds the whole frontend through
the seed. `--only SUBSTR` runs just the tests whose path contains SUBSTR, which
is what makes iterating on one file bearable:

  python3 bootstrap/harness/harness.py --only type_stmt

A filtered run SKIPS every whole-suite check and says so, loudly, twice. That is
deliberate: the danger of a filter is not that it runs too little, it is that
somebody reads `ok` at the bottom of a partial run and believes the suite is
green. Nothing is committed on the strength of a `--only` run.

Three test kinds, declared in nitpick.toml:

  positive    compiles, links, runs, exits with the expected code
  negative    FAILS to compile, and emits exactly the expected diagnostics
  diagnostic  compiles, and emits exactly the expected warnings

Plus one cross-cutting check that is not a kind, because it applies to every file
rather than to a target: every source in every suite, and everything in
tests/grammar/, is fed to the REAL parser via tools/parse_check.npk and must come
back with no diagnostics.

That check is what made tests/rejection/ mean what D-085 says while a rung
existed (the suite retired at 1.5.4 step 4 when the last construct lowered; the
parser-never-restricts half of D-085 is this sweep's). Its files had to PARSE
and be refused later -- and until 0.2.7 that was asserted against the seed's
parser, the throwaway one, while the rule was written about the real one. A
suite that tests the wrong parser tests nothing.

Expectations live in the file, next to the code, so a test and its expectation
cannot drift apart:

  // expect-error: NITPICK-RUNG-001
  // expect-error-at: 14:9
  // expect-exit: 7
  // expect-no-parse-error

Assertions are on CODES and SPANS, never on message text -- messages should be
free to improve without breaking the suite.
"""

import os
import re
import sys
import glob
import shutil
import tempfile
import resource
import subprocess
import time
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
# THE GENERATOR IS NOT IMPORTED ANY MORE (D-205, 1.4.6). Five modules were
# pulled in here -- diag, lex, parse, check, emit -- because the seed WAS the
# harness's compiler. It is not, and importing a retired builder just to keep
# `sys.path` interesting is how a dependency survives its own retirement.
# `bootstrap/generator/` still runs, on purpose, as the tool that made the
# first snapshot and as the audit path for pre-switch history; nothing the
# harness does reaches it.

RUNTIME_LL = os.path.join(ROOT, "runtime", "npkrt.ll")
SPEC_PATH = os.path.join(ROOT, "runtime", "npkrt.spec")

# --- THE SWITCH (D-203/D-205, 1.4.6) -----------------------------------------
#
# `bootstrap/seed/stage1.ll` is the compiler, in IR, committed. It is what
# builds `src/` now; the Python generator built the FIRST one and never builds
# again. Two module-level handles, and the difference between them matters:
#
#   BUILDER   llc + ld.lld over the committed snapshot. A compiler as old as
#             the last snapshot refresh. Its ONE job is compiling `src/` and
#             `tools/` into the compiler under test.
#   COMPILER  what the BUILDER just built out of the CURRENT tree. Everything
#             a test asserts is asserted against this one, because a test that
#             passed against the snapshot would be testing last month's
#             compiler and reporting on today's.
#
# Both are set once per run, before any suite, and stay None when llc/ld.lld
# are missing (the same tools-absent path the suites already take).
SNAPSHOT_LL = os.path.join(ROOT, "bootstrap", "seed", "stage1.ll")
BUILDER = None
COMPILER = None


def build_builder(tmp):
    """The committed snapshot, made runnable. Returns a path or an error."""
    if not os.path.exists(SNAPSHOT_LL):
        return ("bootstrap/seed/stage1.ll is missing -- it IS the bootstrap "
                "(D-203): without it nothing here can build `src/`. "
                "bootstrap/seed/README.md has the refresh ritual")
    b = os.path.join(tmp, "builder")
    r = subprocess.run(["llc"] + LLC_FLAGS + [SNAPSHOT_LL, "-o", b + ".o"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "llc rejected the committed snapshot: %s" % r.stderr.strip()[:200]
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", b, b + ".o",
                                                 os.path.join(tmp, "npkrt.o")],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "the snapshot did not link: %s" % r.stderr.strip()[:200]
    return b

# --- the pinned toolchain (D-204, 1.4.5) -------------------------------------
#
# THE MANIFEST IS THE AUTHORITY, not this file. `nitpick.toml`'s `[toolchain]`
# records the LLVM version and the exact flag sets, and every `llc`/`opt`/
# `ld.lld` invocation below is BUILT from these lists — the same shape
# BUILTIN_REFERENCE's marked regions have had since 1.4.2, for the same reason:
# a table nothing consumes is a document that goes stale silently, and this
# project has been bitten by that class often enough to stop writing them.
#
# The version is checked once per run, where the tools are first needed. R-4's
# directive is that a patch release is a breaking change for byte-identity, so
# the comparison is exact and the failure is loud.
def _load_manifest():
    with open(os.path.join(ROOT, "nitpick.toml"), "rb") as fh:
        return tomllib.load(fh)


MANIFEST = _load_manifest()
_TC = MANIFEST.get("toolchain", {})
LLVM_PIN = _TC.get("llvm", "")
# THE TWO HEADER LINES every module of ours states, pinned here and READ
# (E-8, D-322 (5); 1.6.1 step 1): `check_datalayout_pin` holds the layout to
# what the pinned `opt` derives from the triple, `check_module_header` holds
# every emission, the floor and the explorer shim to the two.
TRIPLE_PIN = _TC.get("triple", "")
DATALAYOUT_PIN = _TC.get("datalayout", "")
LLC_FLAGS = list(_TC.get("llc-flags", []))
LLC_OPT_FLAGS = list(_TC.get("llc-opt-flags", []))
OPT_FLAGS = list(_TC.get("opt-flags", []))
LLD_FLAGS = list(_TC.get("lld-flags", []))
# THE SOLVER PIN (D-218.1/D-218.2, 1.5.0): read like the toolchain's, checked
# by `check_verify_pin`, and the options list is what every z3 invocation is
# BUILT from -- the profile is data the runner reads, never a constant here.
_VF = MANIFEST.get("verify", {})
Z3_ENABLED = bool(_VF.get("z3", False))
Z3_VERSION = _VF.get("z3-version", "")
Z3_SHA = _VF.get("z3-sha256", "")
Z3_OPTIONS = list(_VF.get("z3-options", []))

# Files that are imported by another test rather than run on their own.
# `use "x.npk".*` names the dependency, so this is derived, not configured.
USE_RE = re.compile(r'use\s+"([^"]+)"')
# A MEMBER-LESS `mod:name;` PAST THE HEADER is the external-file module import
# (MODULE_REFERENCE §1.1; since D-274, 1.5.4d, its symbol carries the file's
# scope): it names `name.npk` or `name/mod.npk` beside the declaring file, and
# a file named that way by another test is a fixture exactly as a `use "…"`
# target is -- the first run of 1.5.4d step 0 linked `fmi_other.npk`, loaded
# only through `mod:fmi_other;`, as a program and found no `main`. The FIRST
# match in a file is its header (D-248), which names the file itself.
MOD_RE = re.compile(r'^\s*(?:pub\s+)?mod\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*;', re.M)


def import_targets(text):
    """The relative paths a file imports: every `use "…"`, and past the
    header every member-less `mod:name;` as `name.npk` and `name/mod.npk`
    (whichever exists is the import; `group_for` checks)."""
    out = [m.group(1) for m in USE_RE.finditer(text)]
    for name in MOD_RE.findall(text)[1:]:
        out.append(name + ".npk")
        out.append(os.path.join(name, "mod.npk"))
    return out

# `pub func:TYPE_MISMATCH = string() { pass "NITPICK-TYPE-007"; };`
# A code has the `NITPICK-<STAGE>-<NNN>` shape, and `check_codes_centralised`
# recognises a code literal by that prefix; this regex asked only for uppercase
# letters, digits and hyphens, so a string function that answers a NUMERAL --
# `len_ceiling_text` (1.5.8b step 6c: "140737488355328") -- was read as a code
# that no test asserts, and the run went red on a rule that does not exist
# (DEF-89). The declaration is recognised by the code's own shape now.
CODE_DECL_RE = re.compile(r'pub func:(\w+) = string\(\)(?: never fails)?\s*\{\s*pass "(NITPICK-[A-Z]+-[0-9]+)"')


# --- expectations ------------------------------------------------------------

class Expect:
    def __init__(self):
        self.errors = []        # [(code, line|None, col|None)]
        # NOTES ARE ASSERTED SEPARATELY FROM FINDINGS. A note says WHERE to look,
        # not what is wrong -- `NITPICK-MACRO-009` points at the invocation that
        # expanded the body a diagnostic landed in -- so a test that listed one
        # among its `expect-error`s would be asserting the wrong kind of thing.
        self.notes = []         # [(code, line|None, col|None)]
        self.exit = 0
        # AN `expect-exit` NO RUN CAN PRODUCE (1.5.1b step 5, the workbench's
        # O-N15): a status is one byte (0..255) or a signal (-1..-64); an
        # expectation outside that fails forever with a true, useless
        # mismatch, so the reader refuses it by name and the judges report it.
        self.bad = ""
        self.no_parse_error = False
        self.obligations = []      # (kind, verdict, n) -- the `verify` stage's rows (1.5.0)
        self.obligations_none = False
        self.flags = []            # `// npkc-flags: …` -- the tool's extra arguments (1.6.1e step 2, DEF-151)
        # `// argv: TOK ...` -- extra argv for the RUN. A token that names a
        # fixture (its basename, uppercased -- MOCK_DRIVER for
        # tests/backend/fixtures/mock_driver.npk) is substituted with the
        # built fixture's absolute path; anything else passes verbatim. This
        # is how a test reaches a helper BINARY without hardcoding a path:
        # `Path` refuses relative paths by design, and a fixed absolute path
        # would bake one machine's layout into the suite.
        self.argv = []
        # HOW MANY TIMES TO RUN IT (1.1.10-C). One run is not a test of a
        # concurrent program: a schedule-dependent bug passes most of the time,
        # and "most" is what makes it survive. Two real defects hid behind
        # single runs of a green suite -- `npk_exit` calling `exit` rather than
        # `exit_group`, so a threaded program's status was whichever thread
        # finished last, and a channel wake landing between registering and
        # sleeping, which the sleeper-push then erased. Neither reproduced in
        # fewer than about twenty runs, and both are gone from 200.
        self.stress = 1
        # WHETHER IT IS EXPLORED (1.5.7, D-299/D-300): `// explore: N [d=D]` runs it
        # under N seeds of the schedule explorer (PCT depth D, 3 by default);
        # `// explore: no <reason>` excludes it with the reason beside the program;
        # a `// stress:` program marked neither is a red run by name. A
        # `// explore-seed: S` is a seed that once found a defect: run first, forever.
        self.explore = None
        self.explore_depth = 3
        self.explore_no = ""
        self.explore_first = []

    @property
    def expects_failure(self):
        return bool(self.errors)


def read_expectations(path):
    e = Expect()
    pending_at = None
    lineno = 0
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            lineno += 1
            s = line.strip()
            if not s.startswith("//"):
                if e.errors or e.exit or e.no_parse_error:
                    continue
                continue
            body = s[2:].strip()
            if body.startswith("expect-error-at:"):
                loc = body.split(":", 1)[1].strip()
                ln, _, cl = loc.partition(":")
                pending_at = (int(ln), int(cl)) if cl else (int(ln), None)
                if e.errors:
                    code, _, _ = e.errors[-1]
                    e.errors[-1] = (code, pending_at[0], pending_at[1])
            elif body.startswith("expect-error:"):
                e.errors.append((body.split(":", 1)[1].strip(), None, None))
            elif body.startswith("expect-note-at:"):
                loc = body.split(":", 1)[1].strip()
                ln, _, cl = loc.partition(":")
                if e.notes:
                    code, _, _ = e.notes[-1]
                    e.notes[-1] = (code, int(ln), int(cl) if cl else None)
            elif body.startswith("expect-note:"):
                e.notes.append((body.split(":", 1)[1].strip(), None, None))
            elif body.startswith("expect-exit:"):
                e.exit = int(body.split(":", 1)[1].strip())
                if e.exit > 255 or e.exit < -64:
                    e.bad = ("line %d: `expect-exit` %d is not a one-byte status (a run exits "
                             "0..255, or -1..-64 for a signal), so no run can satisfy it"
                             % (lineno, e.exit))
            elif body.startswith("stress:"):
                e.stress = int(body.split(":", 1)[1].strip())
            elif body.startswith("argv:"):
                e.argv = body.split(":", 1)[1].split()
            elif body.startswith("npkc-flags:"):
                # THE TOOL'S FLAGS (1.6.1e step 2, DEF-151): a rejection file under a build
                # mode names the mode in its header, and both runners pass the words to the
                # tool after the path -- `--extra-picky=no-wildx` has a suite by it.
                e.flags = body.split(":", 1)[1].split()
            elif body.startswith("explore-seed:"):
                e.explore_first.append(int(body.split(":", 1)[1].strip()))
            elif body.startswith("explore:"):
                rest = body.split(":", 1)[1].strip()
                if rest == "no" or rest.startswith("no "):
                    e.explore_no = rest[2:].strip() or "(no reason given)"
                else:
                    parts = rest.split()
                    e.explore = int(parts[0])
                    for tok in parts[1:]:
                        if tok.startswith("d="):
                            e.explore_depth = int(tok[2:])
            elif body.startswith("expect-obligation:"):
                # THE `verify` STAGE'S ROW (1.5.0, P-22): `KIND VERDICT N`, or
                # `none` -- the (kind, verdict) counts over the test's own
                # module's rows must EQUAL the set named, D-237's shape.
                rest = body.split(":", 1)[1].strip()
                if rest == "none":
                    e.obligations_none = True
                else:
                    kind, verdict, n = rest.split()
                    e.obligations.append((kind, verdict, int(n)))
            elif body.startswith("expect-no-parse-error"):
                e.no_parse_error = True
    return e


# --- compilation -------------------------------------------------------------

# `compile_files` -- THE SEED'S COMPILE PATH -- RETIRED AT 1.4.6 (D-205).
#
# It ran the Python seed over a file group and collected diagnostics. Every
# caller now goes through the compiler under test instead: the seed is not a
# builder any more, and a suite gated on it would be asserting about a tool
# that builds nothing. `bootstrap/generator/` survives as what produced the
# FIRST snapshot and as the audit path for pre-switch history; it is simply
# not in any path the harness takes.


# EVERY UNIT'S VERDICT, recorded beside the failure list (1.4.8, D-206 §5).
# The failure list says what went wrong; this says what was RUN, pass or
# fail, as `(suite, name, ok, message)` -- the thing the parity stage diffs
# against `npkg test --verdicts`, since a runner that silently ran fewer
# units would otherwise agree with this one on every failure and still be
# a different suite. Written out by `--verdicts PATH`, one
# `STATUS<TAB>suite<TAB>name<TAB>message` per line, the same shape npkg writes.
VERDICTS = []


def record_verdict(suite, name, fails):
    VERDICTS.append((suite, name, not fails, " | ".join(fails)))
    return fails


def verdicts_text():
    out = []
    for suite, name, ok, msg in VERDICTS:
        out.append("%s\t%s\t%s\t%s\n" % ("PASS" if ok else "FAIL", suite, name,
                                          msg.replace("\n", " ")))
    return "".join(out)


def read_verdicts(text):
    """The verdict lines as a dict {(suite, name): (ok, message)} -- a repeated
    unit keeps its FIRST verdict. (The hardcoded grammar sweep parsed six files
    twice; since 1.4.8b the table sweeps each file once, and a repeat here
    would be a runner judging one unit twice.)"""
    out = {}
    for line in text.splitlines():
        parts = line.split("\t", 3)
        if len(parts) < 3:
            continue
        key = (parts[1], parts[2])
        if key not in out:
            out[key] = (parts[0] == "PASS", parts[3] if len(parts) > 3 else "")
    return out


def group_for(path, all_paths=None):
    """A test file plus everything it imports, TRANSITIVELY, in dependency order.

    Following `use` only one level deep worked until a frontend module imported
    another one, and then failed as an "unknown name" in a file that looked
    fine. Dependencies are transitive; resolution has to be too.

    Depth-first post-order, so a module is always emitted after everything it
    depends on. Cycles are broken rather than diagnosed -- the seed has no module
    system worth the name, and cycle detection belongs in the real one
    (MODULE_REFERENCE.md).
    """
    seen, order = set(), []

    def visit(p):
        real = os.path.abspath(p)
        if real in seen:
            return
        seen.add(real)
        try:
            with open(p, "r", encoding="utf-8") as fh:
                text = fh.read()
        except OSError:
            return
        for rel in import_targets(text):
            cand = os.path.normpath(os.path.join(os.path.dirname(p), rel))
            if os.path.exists(cand):
                visit(cand)
        order.append(p)

    visit(path)
    return order


def imported_by_others(paths):
    """Files that some other test imports, so they are not run standalone."""
    used = set()
    for p in paths:
        for d in group_for(p)[:-1]:
            used.add(os.path.abspath(d))
    return used


# --- checking a single test --------------------------------------------------

def check_positive(name, entry, exp, tmp, tools):
    if exp.bad:
        return ["%s: %s" % (name, exp.bad)]
    """Compiles, links, runs, exits as expected -- WITH THE COMPILER UNDER TEST.

    Until 1.4.6 this ran the Python seed. Two reasons it could not stay there,
    and the second is the one that forced the change now:

      - The seed retires as a builder at the switch (D-205), and a suite that
        gates on a retired tool is asserting about something that no longer
        builds anything.
      - `tests/frontend/` and `tests/backend/` IMPORT `src/` modules. The
        moment `src/` adopts a construct outside subset 1 -- which D-205
        permits from 1.4.6 and D-209 schedules for 1.4.7 -- the seed cannot
        compile those imports and 37 tests break for a reason that has nothing
        to do with what they test.

    So the entry file goes to the real compiler, which resolves its own
    imports. `group_for` survives for `imported_by_others` alone.
    """
    if not tools or not COMPILER:
        return []
    base = os.path.join(tmp, name.replace("/", "_"))
    fails = emit_and_link(COMPILER, entry, name, base, tmp)
    if fails:
        return fails
    # A `// stress: N` marker runs it N times and requires the SAME answer
    # every time. These binaries take milliseconds, so a concurrency test
    # earning its keep costs about a second.
    seen = {}
    for _ in range(max(1, exp.stress)):
        try:
            got = subprocess.run([base], capture_output=True, timeout=10).returncode
        except subprocess.TimeoutExpired:
            return ["%s: timed out" % name]
        if got != exp.exit:
            seen[got] = seen.get(got, 0) + 1
    if seen:
        if exp.stress > 1:
            detail = ", ".join("%d x%d" % (rc, n) for rc, n in sorted(seen.items()))
            return ["%s: expected %d every run, got %s in %d runs -- a "
                    "schedule-dependent answer is a bug that passes most of "
                    "the time" % (name, exp.exit, detail, exp.stress)]
        return ["%s: exited %d, expected %d" % (name, list(seen)[0], exp.exit)]
    return []


def check_negative(name, entry, exp, tmp, tools):
    """A program the COMPILER must refuse, with these codes at these positions.

    What this checks is `check_backend_rejection`'s and nothing else: the
    compiler's own reports against the file's expectations. NOTHING CHECKS WHICH
    STAGE REFUSED, or that the file passes `tools/check`: a frontend refusal of
    the same code at the same position passes here too. So a file of this suite
    says in its own comment why no earlier stage can make its report, as
    `tests/backend/rejection/wild_generic_transitive.npk` does.

    This asserted against the SEED's rungs until 1.4.6, and separately against
    the real compiler's in a `rungs` stage further down. Post-switch those were
    the same question asked twice with one of them aimed at a retired tool, so
    the stage is gone and the suite is here, where nitpick.toml declares it.
    """
    if not exp.errors:
        return ["%s: negative test declares no `// expect-error:` -- a test that "
                "only asserts 'it failed somehow' stops noticing when it starts "
                "failing for a different reason" % name]
    if not tools or not COMPILER:
        return []
    return check_backend_rejection(COMPILER, entry, name, exp)


def check_diagnostic(name, entry, exp, tmp, tools):
    """Compiles, but must emit exactly the expected warnings.

    Nothing emits warnings yet, so no target uses this kind. It is defined
    rather than deferred so the harness shape is fixed before the first one
    arrives.
    """
    if not tools or not COMPILER:
        return []
    base = os.path.join(tmp, name.replace("/", "_"))
    fails = emit_and_link(COMPILER, entry, name, base, tmp)
    if fails:
        return fails
    if exp.errors:
        return ["%s: expected warnings %s, none emitted"
                % (name, [c for c, _, _ in exp.errors])]
    return []


KINDS = {"positive": check_positive,
         "negative": check_negative,
         "diagnostic": check_diagnostic}


# --- every node kind must be reachable ---------------------------------------

KIND_DECL_RE = re.compile(r'^\s+((?:Decl|Stmt|Expr|Type|Verify|Pat)\w+)\s+=\s+\d+i32;',
                          re.M)
KIND_USE_RE = re.compile(r'\b(?:Decl|Stmt|Expr|Type|Verify|Pat)Kind\.(\w+)')


def check_kinds_reachable():
    """Every generated node kind must be one the parser can actually build.

    This is the check that found every defect in cycle 0.2, and it takes
    milliseconds: `IdentifierExpr` missing entirely, `FallStmt` and `GiveStmt`
    declared in prose the generator cannot see, `Attribute` in a section it does
    not read, `FuncType` with no spelling in any document, `cstring` and `any`
    unreachable behind the named-type path.

    None of those announced itself. A kind nothing constructs is not an error at
    any point -- it is simply dead, and stays dead until somebody needs it and
    finds the gap the expensive way. Reading either file alone never reveals it;
    the two lists have to be diffed.
    """
    kinds_path = os.path.join(ROOT, "src", "frontend", "ast_kind.npk")
    with open(kinds_path, encoding="utf-8") as fh:
        declared = set(KIND_DECL_RE.findall(fh.read()))

    # RECURSIVE, because the frontend has subdirectories now. `analysis/` (cycle
    # 0.5) and `macro/` (0.6) hold real compiler modules, and a non-recursive glob
    # would quietly stop counting the kinds they construct -- turning this check
    # from "nothing is unreachable" into "nothing in the top directory is", which
    # is the same sentence with a hole in it.
    used = set()
    for p in glob.glob(os.path.join(ROOT, "src", "frontend", "**", "*.npk"),
                       recursive=True):
        with open(p, encoding="utf-8") as fh:
            used.update(KIND_USE_RE.findall(fh.read()))

    # The reserved zeroes are absences, not constructs, and nothing builds one.
    nones = {"DeclNone", "StmtNone", "ExprNone", "TypeNone", "VerifyNone", "PatNone"}
    unreachable = sorted(declared - used - nones)
    if unreachable:
        return ["node kinds no parser rule can build: %s -- a kind nothing "
                "constructs is dead, and stays dead until somebody needs it"
                % ", ".join(unreachable)]
    return []


# EVERY EXPRESSION KIND THE TYPE CHECKER NEVER NAMES.
#
# `type_of_expr_inner` reaches every kind by name and falls through to type `0` --
# the INVALID type, which exists so that one bad annotation produces one diagnostic
# instead of a cascade, and which is therefore SILENT. A kind with no case is not a
# crash and not a diagnostic: it is a construct the checker accepts without looking
# at it.
#
# Two were found the expensive way. `#name(...)` in cycle 0.6.2 --
# `#totally_not_a_macro(3i32)` compiled clean -- and `Point{ x: 1i32 }` in 0.6.3,
# which accepts a field the struct does not have, a value of the wrong type, and a
# literal that names no field at all. Neither announced itself, and reading the type
# checker alone never reveals it: the kind list and the checker have to be diffed,
# exactly as `check_kinds_reachable` diffs the kind list against the parser.
#
# THE ALLOW-LIST SHRINKS AND NEVER GROWS. Each entry is a construct the frontend
# currently accepts unchecked, with where it is scheduled. Adding to it means
# admitting a new hole, and this exists so that admission is deliberate.
UNTYPED_EXPR_KINDS = {
}


def check_kinds_typed():
    """Every expression kind is typed, or is on the list of ones known not to be."""
    kinds_path = os.path.join(ROOT, "src", "frontend", "ast_kind.npk")
    with open(kinds_path, encoding="utf-8") as fh:
        declared = set(k for k in KIND_DECL_RE.findall(fh.read())
                       if k.startswith("Expr"))
    named = set()
    for p in glob.glob(os.path.join(ROOT, "src", "frontend", "type_*.npk")):
        with open(p, encoding="utf-8") as fh:
            named.update(KIND_USE_RE.findall(fh.read()))

    untyped = sorted(declared - named - {"ExprNone"})
    fails = []
    for k in untyped:
        if k not in UNTYPED_EXPR_KINDS:
            fails.append("expression kind %s is never named by the type checker, so "
                         "it types as INVALID and is accepted unchecked -- write the "
                         "rule, or add it to UNTYPED_EXPR_KINDS with where it is "
                         "scheduled" % k)
    for k in sorted(UNTYPED_EXPR_KINDS):
        if k not in untyped:
            fails.append("%s is typed now, so it comes off UNTYPED_EXPR_KINDS -- an "
                         "allow-list that outlives its entries stops being read" % k)
    return fails


# EVERY DIAGNOSTIC CODE HAS A TEST THAT SHOWS IT FIRE.
#
# A code with no case is a rule nobody has watched refuse anything. It may be
# unreachable, it may report the wrong thing, it may point at the wrong span -- and
# none of that shows up in a suite that never triggers it. Cycles 0.1.6, 0.2.1,
# 0.3.6, 0.4.8, 0.5.7 and 0.6.6 each centralised codes because a mistyped literal
# invents a new one; this is the other half, and it is what makes "every rule has a
# test" a fact rather than an intention.
#
# THE ALLOW-LIST SHRINKS AND NEVER GROWS, like `UNTYPED_EXPR_KINDS`. Two kinds of
# entry, and they are different admissions:
#
#   INTERNAL   a defect in the compiler, not in any program. There is no source
#              that triggers one, and a test asserting it would be asserting that
#              the compiler is broken.
#   SCHEDULED  reachable, and no case yet, with where it lands.
UNTESTED_CODES = {
    # INTERNAL -- a defect in this compiler. No source triggers one.
    "NITPICK-ASSIGN-004":  "internal -- an unclassified node kind in the binding walk",
    "NITPICK-BORROW-008":  "internal -- an unclassified node kind in the escape walk",
    "NITPICK-SUSPEND-001": "internal -- an unclassified node kind in the suspend walk",
    "NITPICK-MACRO-006":   "internal -- a node kind the macro clone has no case for",
    "NITPICK-RESOLVE-009": "internal -- a node kind the resolver has no case for",
    "NITPICK-TYPE-011":    "internal -- a node kind the type checker has no case for",
    # "NITPICK-EMIT-002" IS OFF THIS LIST WHILE DEF-864 IS OPEN (landing 177d2i, rulings l.44563 item 1): its road-1A
    # tests (`tests/backend/rejection/def864_default_*.npk`) assert it on purpose, as the pin of a known compiler defect,
    # and `PINNED_INTERNAL_CODES` below names them, so no other test may (rulings l.45161 item 5).
    # DEF-864's fix moves them to TYPE-118 and puts EMIT-002 back here as INTERNAL, in the same landing, as DEF-150's c2
    # grew this list by a design that closed the route.

    # INTERNAL SINCE 1.6.1e STEP 2 (DEF-150's c2; the one time this list grew, by
    # a design that closed the route rather than a test that went missing). The
    # four analyses' depth refusals were reachable from source until the tree
    # bound: `AST_DEPTH_MAX` refuses any program nesting past 256 levels at the
    # PARSER (PARSE-012) and at every splice (MACRO-003), and each analysis's depth
    # reads the same constant, so a program reaches one of these only if the bound
    # and an analysis disagree about depth -- a compiler defect. Each stays the
    # fail-closed belt it always was; their other sites were already internal (an
    # unclassified kind, a round bound that did not settle). The 3,579-file sweep
    # found none reached anywhere after the bound.
    "NITPICK-LOCK-004":    "internal since 1.6.1e step 2 -- the lock-level walk's depth, unclassified-kind and round belts",
    "NITPICK-PICK-005":    "internal since 1.6.1e step 2 -- the exhaustiveness walk's depth and unclassified-kind belts",

    # AHEAD OF THE LANGUAGE -- the rule is written, correct, and unreachable
    # because the construct it governs does not exist yet. Deliberate, and the
    # reason is the one-shot Astree run: a rule added AFTER the analysis is
    # verified is a re-verification, and this project gets one attempt. Cycle 1.1
    # lowers concurrency and closures, and these become testable then.
    "NITPICK-BORROW-005":  "RETIRED by D-180 -- the blanket borrow-across-await rule's residue is empty: every borrow an async function can spell is frame-resident (the suspend walk marks address-taken locals as crossing, stage D frames them) or crosses a spawn, which is BORROW-004. Kept declared so the reasoning outlives the rule",
    "NITPICK-BORROW-006":  "ahead of the language -- there are no closures yet (cycle 1.1)",

    # OPEN -- a question, not an omission.
    "NITPICK-TYPE-023":    "open -- the C variadic tail, recorded in PROTOTYPE_DELTA",

    # NO RUNG LEFT (1.5.4 step 4, S-47): the last construct that rung lowered
    # and tests/rejection/ retired with it; the code and its `refuse` branch
    # stay for the next rung a cycle adds, whose test comes with it
    # (`check_rung_names_open_cycle` holds the naming rule meanwhile).
    "NITPICK-RUNG-001":    "no rung left -- the suite that asserted it retired at 1.5.4 (S-47); the code stays for the next rung",

    # BUILD-MODE (WILDX-003) HAS ITS SUITE since 1.6.1e step 2 (DEF-151): a
    # rejection file names the mode in its header (`// npkc-flags:
    # --extra-picky=no-wildx`) and both runners hand the words to the tool --
    # tests/analysis/rejection/no_wildx.npk holds the four spellings, and its
    # clean twin tests/accept/no_wildx_clean.npk is accepted under the mode. The
    # state-machine codes WILDX-001/002 that the DEFAULT build enforces are both
    # in analysis/rejection/wildx_rules.npk. The "build-mode" excuse that stood
    # here from 0.10.5 retired with the suite.
}

# A CODE THAT ONLY NAMED PINS MAY ASSERT (landing 177d2i; rulings l.44563 item 1, l.45161 item 5). An INTERNAL code
# asserted by a test is a test asserting that the compiler is broken. While DEF-864 is open, EMIT-002 is that on
# purpose in road 1A's four pins, and since F957 also in DEF-958's four fixtures (rulings l.74139) and its 16 generic
# arena-cap cells `b2_chonly_{p_a,q_a,wb_a,wb_b}_{gf,gfN}_{V32,V64}_w` (rulings l.74617), and nowhere else:
# `check_codes_tested` fails any other test that asserts it
# (`expect-error`, `expect-note` or `raw EMIT_INTERNAL()`), a listed pin that is gone or no longer asserts it, and the
# code standing on `UNTESTED_CODES` beside this list. DEF-864's fix moves the four to TYPE-118, takes the entry off
# this list and puts EMIT-002 back on `UNTESTED_CODES` as INTERNAL, in the same landing. Like that list, this one
# shrinks, and it grows only by a ruling that names a known defect's pins: DEF-864's (l.45161 item 5) and DEF-958's
# (l.74139, l.74617). DEF-958's fix that drops the EMIT-002 after its site (1) refusal takes its twenty off in the same
# landing.
PINNED_INTERNAL_CODES = {
    "NITPICK-EMIT-002": {
        "tests/backend/rejection/def864_default_body_fd.npk":
            "DEF-864, road 1A: an inherited default names the trait's parameter in its body, at `OwnedFd`",
        "tests/backend/rejection/def864_default_gcall_fd.npk":
            "DEF-864, road 1A: an inherited default names it only as a generic call's type argument, at `OwnedFd`",
        "tests/backend/rejection/def864_default_gcall_ptr.npk":
            "DEF-864, road 1A: an inherited default names it only as a generic call's type argument, at `int64->`",
        "tests/backend/rejection/def864_default_sig_ptr.npk":
            "DEF-864, road 1A: an inherited default names it in its signature and its body, at `int64->`",
        "tests/backend/rejection/def958_a_s32.npk":
            "DEF-958, site (1): the arena cap refuses the annotation (TYPE-001), then the emitter's EMIT-002, at 32",
        "tests/backend/rejection/def958_a_s64.npk":
            "DEF-958, site (1): the arena cap refuses the annotation (TYPE-001), then the emitter's EMIT-002, at 64",
        "tests/backend/rejection/def958_s_s32.npk":
            "DEF-958, site (1): the shared arena's cap, the same two codes, at 32",
        "tests/backend/rejection/def958_s_s64.npk":
            "DEF-958, site (1): the shared arena's cap, the same two codes, at 64",
        "tests/backend/rejection/b2_chonly_p_a_gf_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `p_a` `gf` V32; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_p_a_gf_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `p_a` `gf` V64; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_p_a_gfN_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `p_a` `gfN` V32; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_p_a_gfN_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `p_a` `gfN` V64; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_q_a_gf_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `q_a` `gf` V32; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_q_a_gf_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `q_a` `gf` V64; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_q_a_gfN_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `q_a` `gfN` V32; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_q_a_gfN_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `q_a` `gfN` V64; MAIN exits 97",
        "tests/backend/rejection/b2_chonly_wb_a_gf_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_a` `gf` V32; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_a_gf_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_a` `gf` V64; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_a_gfN_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_a` `gfN` V32; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_a_gfN_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_a` `gfN` V64; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_b_gf_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_b` `gf` V32; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_b_gf_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_b` `gf` V64; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_b_gfN_V32_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_b` `gfN` V32; MAIN exits 80",
        "tests/backend/rejection/b2_chonly_wb_b_gfN_V64_w.npk":
            "DEF-958, site (1), b2b's generic road: TYPE-001, then EMIT-002, at `wb_b` `gfN` V64; MAIN exits 80",
    },
}


def check_codes_centralised():
    """No diagnostic code is written as a literal at the site that emits it.

    Cycles 0.1.6, 0.2.1, 0.3.6, 0.4.8, 0.5.7 and 0.6.6 each centralised codes for
    the same reason: A MISTYPED LITERAL AT A CALL SITE SILENTLY INVENTS A NEW CODE,
    and the test asserting the old one then fails for a reason unrelated to the bug
    it guards. Six cycles said so and nothing checked it.
    """
    fails = []
    for p in (glob.glob(os.path.join(ROOT, "src", "**", "*.npk"), recursive=True)
              + glob.glob(os.path.join(ROOT, "tools", "*.npk"))):
        if p.endswith("_codes.npk"):
            continue
        with open(p, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if '"NITPICK-' in line:
                    fails.append("%s:%d writes a diagnostic code as a literal -- "
                                 "codes live in a `*_codes.npk` module, because a "
                                 "mistyped one at a call site invents a new code "
                                 "and says nothing"
                                 % (os.path.relpath(p, ROOT), i))
    return fails


def check_len_ceiling_agree():
    """THE LENGTH CEILING IS ONE NUMBER IN FOUR PLACES (D-308 SS7, 1.5.8b step 6c).

    2^47 -- the x86-64 user address space -- is spelled by the floor's three
    allocator entries (`icmp ugt i64 %n, 140737488355328` in npk_alloc_impl,
    npk_fs_alloc and npk_aalloc), by the prelude's `ListLen` rule, by
    `cast_bounds.npk`'s `len_ceiling`/`len_ceiling_text` (the emitter's guard
    and the encoder's row read that one), and by the floor spec's promise on
    `npk_alloc_internal`. A stated bound nothing holds together is the next
    stale document: this check counts each spelling and refuses a text that
    says anything else.
    """
    fails = []
    n = "140737488355328"
    def count(path, needle):
        with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
            return fh.read().count(needle)
    floor = count("runtime/npkrt.ll", "icmp ugt i64 %n, " + n)
    if floor != 3:
        fails.append("runtime/npkrt.ll: %d allocator entries compare against the "
                     "ceiling %s, expected 3 (npk_alloc_impl, npk_fs_alloc, "
                     "npk_aalloc) -- D-308 SS7" % (floor, n))
    if count("src/frontend/prelude_source.npk", "Rules<int64>:ListLen = { $ >= 0i64, $ <= %si64 }" % n) != 1:
        fails.append("the prelude's `ListLen` does not spell the ceiling %s -- D-308 SS6" % n)
    if count("src/backend/cast_bounds.npk", 'pass "%s"' % n) != 1 or count("src/backend/cast_bounds.npk", "pass %si64" % n) != 1:
        fails.append("cast_bounds.npk's len_ceiling / len_ceiling_text do not both spell %s" % n)
    if count("runtime/npkrt.spec", "(ensures (<= n %s))" % n) != 1:
        fails.append("runtime/npkrt.spec: npk_alloc_internal's summary does not promise `n <= %s`" % n)
    return fails


def check_no_kind_literals():
    """No token-kind VALUE is written as an integer literal outside its table.

    Found at 1.3.3: `bridge_stubs.npk` compared type-name payloads against
    hardcoded numbers annotated `// KwInt32` -- a hand copy of the GENERATED
    TokenKind enum. The `unit` keyword's insertion renumbered every kind
    after it, and the extern wire vocabulary silently began refusing legal
    `int64` returns. The tell is exactly the annotation a conscientious
    author writes when hardcoding: an integer literal explained by a `Kw`
    comment. Compare `TokenKind.KwName` symbolically instead -- the enum is
    regenerated, copies of it are not.
    """
    fails = []
    pat = re.compile(r'\d+i(?:32|64)\b.*//.*\bKw[A-Z]')
    for p in glob.glob(os.path.join(ROOT, "src", "**", "*.npk"), recursive=True):
        if p.endswith("token_kind.npk"):
            continue
        with open(p, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if pat.search(line):
                    fails.append("%s:%d compares a token kind by NUMBER -- the "
                                 "TokenKind enum is generated and renumbers; a "
                                 "copied value drifts silently. Compare "
                                 "`TokenKind.KwName` symbolically"
                                 % (os.path.relpath(p, ROOT), i))
    return fails


# Sites where `type_name` legitimately appears with a comparison operator that
# is NOT a type-identity test (the name compared against a sentinel, or two
# names rendered side by side). Empty today: after D-162 the frontend holds no
# `type_name`-as-identity comparison at all.
IDENTITY_BY_DECL_OK = set()


def check_identity_by_decl():
    """A type's identity is its DECLARATION (D-090), never its name.

    The struct-literal typer compared `type_name(want) == name` to decide which
    declaration a literal meant (0.6.7), and it was wrong the day it was written:
    a same-named struct from another module captured the literal, changing its
    meaning with context and silencing the omitted-field check (D-162, 1.0.1).
    The bug was exactly one `type_name` used where a declaration comparison
    belonged. This lists every `type_name(...)` on a line that also carries `==`
    or `!=`, so a new identity-by-name comparison is caught the way the first one
    was not. `type_name` for RENDERING (type_names.npk, the ir_types symbol
    builders) carries no comparison and does not appear.
    """
    fails = []
    for p in glob.glob(os.path.join(ROOT, "src", "**", "*.npk"), recursive=True):
        with open(p, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if line.lstrip().startswith("//"):
                    continue
                if "type_name(" in line and ("==" in line or "!=" in line):
                    key = "%s:%d" % (os.path.relpath(p, ROOT), i)
                    if key in IDENTITY_BY_DECL_OK:
                        continue
                    fails.append("%s compares `type_name` -- a type's identity is "
                                 "its declaration (D-090/D-162), so compare "
                                 "`type_decl_of`; allowlist the site if it is "
                                 "rendering, not identity" % key)
    return fails


# THE SLOT SITES, PAIRED (1.0.6e). Every frontend function that asks `fits` --
# "may a value of this type be written where that type is expected" -- against
# the backend function that BUILDS the value into that slot with `emit_fit`.
# `fits` admits two things the argument's own type does not say (a concrete
# value into a `dyn`, a `T` into a `T?`), so a `fits` site with no `emit_fit`
# partner is a slot the emitter stores raw -- which is how an assignment into a
# `dyn` wrote 4 bytes over a 16-byte fat pointer and segfaulted.
#
# A value is a set of backend functions, or a string `refused: <construct>`
# naming the rung string the backend refuses that construct with: the check
# then requires that rung string to still exist, so the day the construct is
# lowered the pairing must be written rather than forgotten.
SLOT_SITE_PAIRS = {
    "check_var_decl":      {"emit_vardecl"},
    "check_assign":        {"emit_assign"},
    # The value leaving the frame: `pass v`'s operand and a `return`'s `Result{value: v}` value, one rule and one lowering
    # (DEF-371, landing 171; `check_pass` and `emit_pass` asked `fits` and called `emit_fit` themselves until then).
    "check_leaving_value": {"emit_leaving_value"},
    "check_args":          {"emit_direct_call",       # `f(x)` and the qualified `m.f(x)`: the one direct-call emitter (D-273, 1.5.4c)
                            "emit_indirect_call", "emit_method_call",
                            "emit_qualified_call",    # `Trait.method(recv, …)` (D-172, 1.0.9b)
                            "emit_field_call",        # `s.f(x)` through a fn-valued field (1.0.9c)
                            "emit_child_frame",       # await/spawn args, stored into the frame (1.1.4)
                            "emit_dyn_await",         # the same args, into the vtable-sized frame (D-185, 1.1.12d)
                            "va_fill"},               # a variadic tail's elements, fit to the collector's element (D-191, 1.1-close)
    "type_method_call":    {"emit_method_call"},      # the receiver, parameter 0 (1.0.8)
    "type_pipe":           {"emit_pipe"},             # `x |> g` fits x to g's parameter (1.0.9c)
    "check_ctor_args":     {"emit_ctor"},
    "type_struct_literal": {"emit_struct_lit"},
    "type_array_literal":  {"emit_array_lit"},
    "type_result_literal": {"emit_result_lit"},
    "type_give_operand":   {"emit_give"},        # a `give`'s operand against the pick's running type (landing 152; `arm_give_type` until then)
    "type_safe_unwrap":    {"emit_k_safe_unwrap_expr"},   # `r ?| d`: its arm's own frame since DEF-176 (landing 142)
    "type_arena_method":   {"emit_arena_method"},
    "type_call":           {"call_builtin"},        # `mutex(initial)` fits the element (D-056, 1.1.11)
    # The channel `send` value, built into the element's slot on the frame
    # before the retry loop (D-182, 1.1.10-B). `recv` builds nothing.
    "type_channel_method": {"emit_channel_await"},
    "type_sarena_method":  {"emit_sarena_method"},
    # The Handle argument is checked by equality; `fits` is used there so the
    # diagnostic is the same one every slot gives. Nothing is built for it,
    # and the arena emitter is where it would be.
    "want_handle_of":      {"emit_arena_method"},
    "type_null_coalesce":  {"emit_coalesce"},          # lowered at 1.0.7
    # The simd constructor's components, fit to the element before their
    # insertelement (D-194, 1.3.1) -- the arm's own function since DEF-176
    # (landing 142), when `emit_expr_kind`'s arms moved into frames of their own.
    "type_vector_ctor":    {"emit_k_vector_ctor_expr"},
    # A BUILTIN'S ARGUMENT SLOTS (D-201, 1.4.2). `call_builtin` is where a
    # builtin's arguments are built, and it is already the partner for the
    # annotation-directed constructors' elements. Nothing is BUILT for a regular
    # builtin's argument, and nothing can be: the parameter types come from
    # `builtin_text_type`'s closed table, which has no `dyn` and no `Optional`
    # arm -- the two things `fits` admits that a value's own type does not say --
    # and `check_builtin_sig_texts` fails the build if a signature row uses a
    # text that table does not have. The pairing is written anyway, so the day
    # such a type does appear in a signature the slot has an owner.
    "builtin_arg_fits":    {"call_builtin"},
}


def _sites_by_function(pattern, paths, definition):
    """Every non-comment line matching `pattern`, keyed by its enclosing
    `func:` -- the definition line itself excluded."""
    found = {}
    for p in paths:
        cur = None
        with open(p, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                m = re.match(r"\s*(?:pub )?func:(\w+)\s*=", line)
                if m:
                    cur = m.group(1)
                if line.lstrip().startswith("//"):
                    continue
                if re.search(definition, line):
                    continue
                if re.search(pattern, line):
                    found.setdefault(cur, []).append(
                        "%s:%d" % (os.path.relpath(p, ROOT), i))
    return found


# EVERY TYPE KIND HAS AN ANSWER FROM EVERY TYPE WALKER (B-7, 1.4.1). A new
# type kind places an obligation on every function that branches per kind, and
# a walker written before the kind falls to its default silently — five of
# 1.1.10-D's seven defects were exactly that (`type_subst` made a generic
# taking a channel uninstantiable; `type_mentions_param` let a channel open
# with a zero-byte element; `field_holds_ptr` called every endpoint-holding
# struct pointer-bearing), and none was found by a test of the feature that
# broke. `check_drops_total` (1.2.0) was the shape applied to ONE walker;
# this is the companion B-7 asked for: every named walker below must mention
# every TY_* kind, or its excuse table must state why the default is correct
# for that kind. An excuse is a claim reviewed once and diffed forever.
#
# `type_drops` (1.2.0): decides whether a value owns anything released at
# scope exit (D-183). A kind it does not name defaults to "owns nothing" —
# a silent leak if wrong, since nothing fails when a drop is not emitted.
DROPS_DEFAULT_OK = {
    "TY_INVALID":   "resolution already failed; nothing was built to own anything",
    "TY_NIL":       "no value, no storage",
    "TY_BOOL":      "scalar", "TY_INT": "scalar", "TY_CHAR": "scalar",
    "TY_FLOAT":     "scalar", "TY_TBB": "scalar",
    "TY_KERNEL":    "a kernel identifier is a number (D-042)",
    "TY_FLAGS":     "a flag set is a word (D-044/D-230)",
    "TY_ERROR":     "a code word, not an address (D-179)",
    "TY_POINTER":   "a pointer is not an owner; `wild` memory is manual, via "
                    "`defer`/`dalloc`, which is what makes the regime explicit",
    "TY_SLICE":     "a borrow (D-070)",
    "TY_HANDLE":    "an index, not an owner (D-152)",
    "TY_CHANNEL":   "an endpoint is an index (D-182); the CHANNEL ITSELF is "
                    "reclaimed by the creating function's exit (D-183 1.2.5) "
                    "-- a creation-site finalizer after the join, not a value "
                    "drop, because endpoints are copyable non-owners",
    "TY_ANY":       "unsized; never a value at this rung",
    "TY_TRAIT":     "a bound, not a value",
    "TY_FUNC":      "a code address", "TY_FUNC_VARIADIC": "a code address",
    "TY_SELF":      "resolves to the concrete type before it is asked",
    "TY_PARAM":     "substituted before it is asked; the specialization answers",
    "TY_ASSOC":     "a projection; resolves to its bound type",
    "TY_RANGE":     "two scalars",
    "TY_COMPTIME":  "a compile-time argument, never a runtime value",
}


# Shared reasons, so a rule stated once is cited rather than restated.
_SCALAR = "plain bits, no address and no handle inside"
_TIER = "a 1.3-tier value: carrier bits or plain components (D-194..D-199)"
_META_CLOSED = ("reaches the walker's STATED conservative tail -- generics "
                "and unresolved kinds answer the closed side")
_LEAF_SUBST = "no type operand: its own substitution (the stated tail)"
_NOT_REGISTERED = ("never registered: `type_drops` answers false, and the "
                   "default now fails LOUD if that ever changes (1.4.1)")

# THE THREE `_recorded` NAMES ARE THE SAME WALKERS (D-227, 1.4.7). They kept
# their bodies and their excuse tables and gained a suffix: the UNQUALIFIED
# names now live in type_layout.npk and ensure the memoised bit is computed
# before delegating here. Only the readers below switch on TY_ kinds, so only
# they carry a B-7 row -- an ensuring wrapper has no kind switch to be total
# over. This instrument is what caught the rename, by refusing to find a walker
# it was told exists, which is the behaviour to preserve rather than relax.
#
# The walkers under the B-7 obligation, each with its excuse table. A walker
# belongs here when a kind it fails to consider produces a SILENTLY WRONG
# default (a leak, a wrong verdict, a wrong layout) rather than a loud one;
# a loud default (ll_broken, an internal-defect trap) still earns a row,
# because the excuse table is where "this kind is deliberately unanswered"
# becomes a reviewed claim instead of an accident. The tables were filled at
# 1.4.1 by READING each walker against each kind -- the first run's 195
# findings classified one by one; the fixes that pass produced are in
# types.npk, escape.npk, type_layout.npk, type_names.npk, type_generic.npk,
# ir_types.npk and emit_program.npk (the TY_ENUM drop arm, a silent leak
# live since 1.2).
WALKER_DEFAULT_OK = {
    # what a value of the kind owes at scope exit (see DROPS_DEFAULT_OK above)
    ("type_drops_recorded", "src/frontend/types.npk"): DROPS_DEFAULT_OK,
    # whether a type can carry a borrow across a boundary (D-004/D-070)
    ("type_contains_borrow_recorded", "src/frontend/types.npk"): {
        "TY_INVALID": "resolution already failed and already said so",
        "TY_NIL": _SCALAR, "TY_BOOL": _SCALAR, "TY_INT": _SCALAR,
        "TY_CHAR": _SCALAR, "TY_FLOAT": _SCALAR, "TY_TBB": _SCALAR,
        "TY_KERNEL": _SCALAR, "TY_FLAGS": _SCALAR,
        "TY_ERROR": "a code word (D-179)",
        "TY_SIMD": _TIER, "TY_TFP": _TIER, "TY_DIM": _TIER,
        "TY_TERN": _TIER, "TY_FRAC": _TIER, "TY_COMPLEX": _TIER,
        "TY_RANGE": "two values of an integer element (D-093)",
        "TY_TRAIT": "a bound, not a value",
        "TY_FUNC": "a code address never dangles",
        "TY_FUNC_VARIADIC": "a code address never dangles",
        "TY_COMPTIME": "a compile-time argument, never a runtime value",
        "TY_SELF": ("resolves at impl binding (D-157) before crossing rules "
                    "ask; the channel-element rule (TYPE-057) runs at the "
                    "spelling and again at substitution"),
        "TY_PARAM": ("the borrow admissions run POST-SUBSTITUTION: the "
                     "channel-element rule (TYPE-057) at type_subst's channel "
                     "arm, the layout bits per concrete instance"),
        "TY_ASSOC": "a projection; resolves to its bound type first",
    },
    # what a channel may carry (TYPE-057, 1.4.7): every kind named in the body,
    # so a kind added later must be classified rather than admitted by default
    ("chan_elem_verdict_recorded", "src/frontend/types.npk"): {},
    # shared-cell containment (D-235): every kind named, like the verdict table
    ("type_contains_shared_recorded", "src/frontend/types.npk"): {},
    # guard containment (D-339; a walk at query time since landing 177d2): every kind named, the same way
    ("guard_walk", "src/frontend/type_layout.npk"): {},
    # D-361's slot question (DEF-850): every kind named, and the function ends in ASK, so the table is empty
    ("slot_asks_wild", "src/frontend/type_layout.npk"): {},
    # whether a type carries a channel endpoint (D-183's gives/factory rules)
    ("type_contains_channel_recorded", "src/frontend/types.npk"): {
        "TY_INVALID": "resolution already failed and already said so",
        "TY_NIL": _SCALAR, "TY_BOOL": _SCALAR, "TY_INT": _SCALAR,
        "TY_CHAR": _SCALAR, "TY_FLOAT": _SCALAR, "TY_TBB": _SCALAR,
        "TY_KERNEL": _SCALAR, "TY_FLAGS": _SCALAR,
        "TY_ERROR": "a code word (D-179)",
        "TY_STRING": "a byte cell; no handle inside",
        "TY_CSTRING": "a byte cell; no handle inside",
        "TY_BUFFER": "a byte cell; no handle inside (D-200)",
        "TY_ANY": "unsized; never a value at this rung",
        "TY_OWNEDFD": "a descriptor number (D-185)",
        "TY_HANDLE": ("an index (D-152); reaching the element takes the "
                      "arena, and the ARENA answers from its element"),
        "TY_SIMD": _TIER, "TY_TFP": _TIER, "TY_DIM": _TIER,
        "TY_TERN": _TIER, "TY_FRAC": _TIER, "TY_COMPLEX": _TIER,
        "TY_RANGE": "two values of an integer element (D-093)",
        "TY_TRAIT": "a bound, not a value",
        "TY_FUNC": "a code address carries nothing",
        "TY_FUNC_VARIADIC": "a code address carries nothing",
        "TY_COMPTIME": "a compile-time argument, never a runtime value",
        "TY_SELF": "resolves at impl binding (D-157) before the gives rule asks",
        "TY_PARAM": ("the gives rule's own text defers generic templates; "
                     "an instantiation is checked with the parameter bound"),
        "TY_ASSOC": "a projection; resolves to its bound type first",
        "TY_CONDVAR": "carries only constants (LEVEL) -- no element",
        "TY_BARRIER": "carries only constants (N, LEVEL) -- no element",
    },
    # the escape analysis's pointer question (what can point into a frame)
    ("type_holds_pointer", "src/frontend/analysis/escape.npk"): {
        "TY_INVALID": _META_CLOSED, "TY_TRAIT": _META_CLOSED,
        "TY_SELF": _META_CLOSED, "TY_PARAM": _META_CLOSED,
        "TY_ASSOC": _META_CLOSED, "TY_COMPTIME": _META_CLOSED,
    },
    # struct-layout's pointer-bearing question (0.5's escape rules feed on it)
    ("field_holds_ptr", "src/frontend/type_layout.npk"): {
        "TY_STRING": "the stated tail's `true` IS the answer: a body address",
        "TY_CSTRING": "the stated tail's `true` IS the answer: an address",
        "TY_BUFFER": "the stated tail's `true` IS the answer (D-200)",
        "TY_ANY": "the stated tail's `true` IS the answer",
        "TY_POINTER": "the stated tail's `true` IS the answer",
        "TY_SLICE": "the stated tail's `true` IS the answer (D-070)",
        "TY_ARENA": "the stated tail's `true` IS the answer: slab pointers",
        "TY_SHARED_ARENA": "the stated tail's `true` IS the answer (D-154)",
        "TY_DYN": "the stated tail's `true` IS the answer: the data pointer",
        "TY_INVALID": _META_CLOSED, "TY_TRAIT": _META_CLOSED,
        "TY_SELF": _META_CLOSED, "TY_PARAM": _META_CLOSED,
        "TY_ASSOC": _META_CLOSED, "TY_COMPTIME": _META_CLOSED,
        "TY_FUNC": ("a code address; rides the conservative tail -- a "
                    "fn-typed field has no consumer to justify the precise "
                    "answer yet"),
        "TY_FUNC_VARIADIC": "as TY_FUNC",
    },
    # generic substitution -- an unnamed kind passes through unsubstituted
    ("type_subst", "src/frontend/type_generic.npk"): {
        "TY_INVALID": _LEAF_SUBST, "TY_NIL": _LEAF_SUBST,
        "TY_BOOL": _LEAF_SUBST, "TY_INT": _LEAF_SUBST,
        "TY_CHAR": _LEAF_SUBST, "TY_FLOAT": _LEAF_SUBST,
        "TY_TBB": _LEAF_SUBST, "TY_KERNEL": _LEAF_SUBST,
        "TY_FLAGS": _LEAF_SUBST,
        "TY_STRING": _LEAF_SUBST, "TY_CSTRING": _LEAF_SUBST,
        "TY_ANY": _LEAF_SUBST, "TY_ERROR": _LEAF_SUBST,
        "TY_OWNEDFD": _LEAF_SUBST, "TY_BUFFER": _LEAF_SUBST,
        "TY_TFP": _LEAF_SUBST, "TY_DIM": _LEAF_SUBST,
        "TY_TERN": _LEAF_SUBST, "TY_FRAC": _LEAF_SUBST,
        "TY_COMPLEX": _LEAF_SUBST, "TY_COMPTIME": _LEAF_SUBST,
        "TY_SELF": "resolves at impl binding (D-157), not here",
        "TY_CONDVAR": "carries only constants (LEVEL) -- the stated comment",
        "TY_BARRIER": "carries only constants (N, LEVEL) -- the stated comment",
        "TY_FUNC": ("handled via `type_is_func` -> `subst_func`; the "
                    "predicate hides the constant from the mention scan"),
        "TY_FUNC_VARIADIC": "as TY_FUNC, via `type_is_func`",
    },
    # does a type mention a generic parameter -- an unnamed kind says "no",
    # which is how a channel once opened with a zero-byte element (1.1.10-D).
    # The walk lived in ir_types.npk as `type_mentions_param` until 1.6.1e
    # landing 96 (DEF-229), when the checker needed it too: it is
    # `type_mentions_params_of` in types.npk now, its sixteen one-operand kinds
    # named by the predicate `type_kind_has_elem` (the next entry: a kind
    # dropped from the predicate fails THAT entry, so the pair stays total),
    # and `type_nest_depth` (the generic depth cap's measure) walks the same way.
    ("type_mentions_params_of", "src/frontend/types.npk"): {
        "TY_INVALID": "no operand",
        "TY_NIL": "no operand",
        "TY_BOOL": "no operand",
        "TY_INT": "no operand",
        "TY_CHAR": "no operand",
        "TY_FLOAT": "no operand",
        "TY_TBB": "no operand",
        "TY_KERNEL": "no operand",
        "TY_STRING": "no operand",
        "TY_CSTRING": "no operand",
        "TY_ANY": "no operand",
        "TY_ERROR": "no operand",
        "TY_OWNEDFD": "no operand",
        "TY_BUFFER": "no operand",
        "TY_TFP": "no operand",
        "TY_DIM": "no operand",
        "TY_TERN": "no operand",
        "TY_FRAC": "no operand",
        "TY_COMPLEX": "no operand",
        "TY_FLAGS": "no type operand (the family index is not a type)",
        "TY_SELF": "resolves at impl binding (D-157), never a parameter",
        "TY_COMPTIME": ("a comptime argument's value-type is never a "
                        "parameter (the language has no comptime generic "
                        "parameters)"),
        "TY_CONDVAR": "carries only constants (LEVEL)",
        "TY_BARRIER": "carries only constants (N, LEVEL)",
        "TY_FUNC": ("handled via `type_is_func` (1.4.1); the predicate "
                    "hides the constant from the mention scan"),
        "TY_FUNC_VARIADIC": "as TY_FUNC, via `type_is_func` (1.4.1)",
        "TY_POINTER": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_SLICE": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_ARRAY": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_OPTIONAL": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_RESULT": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_ARENA": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_SHARED_ARENA": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_HANDLE": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_RANGE": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_ATOMIC": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_SIMD": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_CHANNEL": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_MUTEX": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_GUARD": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_RWLOCK": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
        "TY_RGUARD": "one operand in slot `a`: `type_kind_has_elem` names it (its own entry below; landing 96)",
    },
    ("type_kind_has_elem", "src/frontend/types.npk"): {
        "TY_INVALID": "no operand: the callers' default (no element) is right",
        "TY_NIL": "no operand: the callers' default (no element) is right",
        "TY_BOOL": "no operand: the callers' default (no element) is right",
        "TY_INT": "no operand: the callers' default (no element) is right",
        "TY_CHAR": "no operand: the callers' default (no element) is right",
        "TY_FLOAT": "no operand: the callers' default (no element) is right",
        "TY_TBB": "no operand: the callers' default (no element) is right",
        "TY_KERNEL": "no operand: the callers' default (no element) is right",
        "TY_STRING": "no operand: the callers' default (no element) is right",
        "TY_CSTRING": "no operand: the callers' default (no element) is right",
        "TY_ANY": "no operand: the callers' default (no element) is right",
        "TY_ERROR": "no operand: the callers' default (no element) is right",
        "TY_OWNEDFD": "no operand: the callers' default (no element) is right",
        "TY_BUFFER": "no operand: the callers' default (no element) is right",
        "TY_TFP": "no operand: the callers' default (no element) is right",
        "TY_DIM": "no operand: the callers' default (no element) is right",
        "TY_TERN": "no operand: the callers' default (no element) is right",
        "TY_FRAC": "no operand: the callers' default (no element) is right",
        "TY_COMPLEX": "no operand: the callers' default (no element) is right",
        "TY_FLAGS": "no type operand (the family index is not a type)",
        "TY_SELF": "resolves at impl binding (D-157): no element",
        "TY_COMPTIME": "a comptime argument's value-type: no element",
        "TY_CONDVAR": "carries only constants (LEVEL)",
        "TY_BARRIER": "carries only constants (N, LEVEL)",
        "TY_FUNC": "decided by `type_is_func` in the callers, before this predicate is asked",
        "TY_FUNC_VARIADIC": "as TY_FUNC, via `type_is_func`",
        "TY_PARAM": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
        "TY_ASSOC": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
        "TY_STRUCT": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
        "TY_ENUM": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
        "TY_DYN": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
        "TY_TRAIT": "decided in the calling walk's own arm before this predicate is asked (`type_mentions_params_of`, `type_nest_depth`)",
    },
    ("type_nest_depth", "src/frontend/types.npk"): {
        "TY_INVALID": "a leaf: depth 1",
        "TY_NIL": "a leaf: depth 1",
        "TY_BOOL": "a leaf: depth 1",
        "TY_INT": "a leaf: depth 1",
        "TY_CHAR": "a leaf: depth 1",
        "TY_FLOAT": "a leaf: depth 1",
        "TY_TBB": "a leaf: depth 1",
        "TY_KERNEL": "a leaf: depth 1",
        "TY_STRING": "a leaf: depth 1",
        "TY_CSTRING": "a leaf: depth 1",
        "TY_ANY": "a leaf: depth 1",
        "TY_ERROR": "a leaf: depth 1",
        "TY_OWNEDFD": "a leaf: depth 1",
        "TY_BUFFER": "a leaf: depth 1",
        "TY_TFP": "a leaf: depth 1",
        "TY_DIM": "a leaf: depth 1",
        "TY_TERN": "a leaf: depth 1",
        "TY_FRAC": "a leaf: depth 1",
        "TY_COMPLEX": "a leaf: depth 1",
        "TY_FLAGS": "a leaf: depth 1 (the family index is not a type)",
        "TY_PARAM": "a leaf: depth 1 (the bare parameter)",
        "TY_DYN": "no type operand: depth 1",
        "TY_TRAIT": "no type operand: depth 1",
        "TY_SELF": "resolves at impl binding (D-157): depth 1",
        "TY_COMPTIME": "a comptime argument's value-type: depth 1",
        "TY_CONDVAR": "carries only constants (LEVEL): depth 1",
        "TY_BARRIER": "carries only constants (N, LEVEL): depth 1",
        "TY_FUNC": "handled via `type_is_func`; the predicate hides the constant from the mention scan",
        "TY_FUNC_VARIADIC": "as TY_FUNC, via `type_is_func`",
        "TY_POINTER": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_SLICE": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_ARRAY": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_OPTIONAL": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_RESULT": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_ARENA": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_SHARED_ARENA": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_HANDLE": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_RANGE": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_ATOMIC": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_SIMD": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_CHANNEL": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_MUTEX": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_GUARD": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_RWLOCK": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
        "TY_RGUARD": "one operand in slot `a`: via `type_kind_has_elem` (its own entry)",
    },
    # the emitter's type lowering -- the LLVM text every store trusts.
    # Fully total: every kind is named in the body. An empty table is the
    # assertion that this stays so.
    ("ll_type", "src/backend/ir/ir_types.npk"): {},
    # the diagnostic renderer -- a missing kind prints something unhelpful
    # at the exact moment a human needs the type named
    ("type_display", "src/frontend/type_names.npk"): {
        "TY_STRUCT": "the named-type tail renders the declaration's name",
        "TY_ENUM": "the named-type tail renders the declaration's name",
        "TY_TRAIT": "the named-type tail renders the declaration's name",
        "TY_DYN": "the named-type tail renders `dyn` over the trait window",
        "TY_PARAM": "the named-type tail renders the parameter's name",
        "TY_COMPTIME": ("carries its value-rendering AS its name; the "
                        "named-type tail prints it (the stated comment)"),
    },
    # the generated `@"npk.drop.<tid>"` bodies -- the backend half of
    # `type_drops`' claim: a kind the frontend says owns something must
    # have a body the backend can emit
    ("emit_one_drop", "src/backend/emit_program.npk"): {
        "TY_INVALID": _NOT_REGISTERED, "TY_NIL": _NOT_REGISTERED,
        "TY_BOOL": _NOT_REGISTERED, "TY_INT": _NOT_REGISTERED,
        "TY_CHAR": _NOT_REGISTERED, "TY_FLOAT": _NOT_REGISTERED,
        "TY_TBB": _NOT_REGISTERED, "TY_KERNEL": _NOT_REGISTERED,
        "TY_FLAGS": _NOT_REGISTERED,
        "TY_ANY": _NOT_REGISTERED,
        "TY_POINTER": _NOT_REGISTERED, "TY_SLICE": _NOT_REGISTERED,
        "TY_TRAIT": _NOT_REGISTERED, "TY_FUNC": _NOT_REGISTERED,
        "TY_SELF": _NOT_REGISTERED, "TY_PARAM": _NOT_REGISTERED,
        "TY_RANGE": _NOT_REGISTERED, "TY_FUNC_VARIADIC": _NOT_REGISTERED,
        "TY_COMPTIME": _NOT_REGISTERED, "TY_HANDLE": _NOT_REGISTERED,
        "TY_ASSOC": _NOT_REGISTERED, "TY_ERROR": _NOT_REGISTERED,
        "TY_SIMD": _NOT_REGISTERED, "TY_TFP": _NOT_REGISTERED,
        "TY_DIM": _NOT_REGISTERED, "TY_TERN": _NOT_REGISTERED,
        "TY_FRAC": _NOT_REGISTERED, "TY_COMPLEX": _NOT_REGISTERED,
        "TY_CHANNEL": ("reclaimed by the creating scope's finalizer "
                       "(D-183 1.2.5), never by value drop"),
    },
    # the generated `@"npk.vacant.<tid>"` bodies (D-225) -- the FIXUPS a zero
    # fill gets wrong. This table is the decision's rider 1 made executable:
    # every kind that carries a drop must have a STATED canonical vacant value
    # its drop body is a no-op on, and "all-zeroes" is a claim reviewed here
    # rather than assumed. The `OwnedFd` comment said "Negative means a zeroed
    # slot" for two cycles while a zero fill produced descriptor 0 -- prose was
    # not enough, which is why this row exists.
    # the generated `@"npk.vacant.<tid>"` bodies (D-225) -- the fixups a zero
    # fill gets WRONG. This table is the decision's rider made executable: every
    # kind carrying a drop has a STATED canonical vacant value its drop body is
    # a no-op on, and "all-zeroes" is a claim reviewed here rather than assumed.
    # The `OwnedFd` drop comment claimed "Negative means a zeroed slot" for two
    # cycles while a zero fill produced descriptor 0 -- prose was not enough,
    # which is the whole reason this row exists.
    ("emit_one_vacant", "src/backend/emit_program.npk"): {
        "TY_INVALID": _NOT_REGISTERED,
        "TY_NIL": _NOT_REGISTERED,
        "TY_BOOL": _NOT_REGISTERED,
        "TY_INT": _NOT_REGISTERED,
        "TY_CHAR": _NOT_REGISTERED,
        "TY_FLOAT": _NOT_REGISTERED,
        "TY_TBB": _NOT_REGISTERED,
        "TY_KERNEL": _NOT_REGISTERED,
        "TY_FLAGS": _NOT_REGISTERED,
        "TY_STRING": ("`cap == 0` IS the not-mine bit, so a zero fill is literally "
                     "the unowned value (D-183/D-200)"),
        "TY_CSTRING": ("the string's trio since D-328: `cap == 0` is the unowned "
                       "value, a zero fill (1.6.1d step 3b)"),
        "TY_ANY": _NOT_REGISTERED,
        "TY_POINTER": _NOT_REGISTERED,
        "TY_SLICE": _NOT_REGISTERED,
        "TY_OPTIONAL": ("tag 0 is absent, so a zero fill drops nothing, "
                        "whatever the payload's own vacant value is"),
        "TY_TRAIT": _NOT_REGISTERED,
        "TY_DYN": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_FUNC": _NOT_REGISTERED,
        "TY_SELF": _NOT_REGISTERED,
        "TY_PARAM": _NOT_REGISTERED,
        "TY_RANGE": _NOT_REGISTERED,
        "TY_FUNC_VARIADIC": _NOT_REGISTERED,
        "TY_COMPTIME": _NOT_REGISTERED,
        "TY_ARENA": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_HANDLE": _NOT_REGISTERED,
        "TY_SHARED_ARENA": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_ASSOC": _NOT_REGISTERED,
        "TY_ERROR": _NOT_REGISTERED,
        "TY_ATOMIC": _NOT_REGISTERED,
        "TY_MUTEX": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_GUARD": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_RWLOCK": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_RGUARD": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_CONDVAR": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_BARRIER": ("gates on a NULL handle; its own drop comment already "
                        "names a zeroed slot as the inert case"),
        "TY_CHANNEL": ("reclaimed by its creating scope's finalizer, never "
                       "by value drop -- no overwrite-drop to be vacant for"),
        "TY_SIMD": _NOT_REGISTERED,
        "TY_TFP": _NOT_REGISTERED,
        "TY_DIM": _NOT_REGISTERED,
        "TY_TERN": _NOT_REGISTERED,
        "TY_FRAC": _NOT_REGISTERED,
        "TY_COMPLEX": _NOT_REGISTERED,
        "TY_BUFFER": ("`cap == 0` IS the not-mine bit, so a zero fill is literally "
                     "the unowned value (D-183/D-200)"),
    },
}


def check_type_walkers_total():
    """Every TY_* kind is named by each walker, or excused with a reason (B-7)."""
    fails = []
    with open(os.path.join(ROOT, "src", "frontend", "types.npk"),
              encoding="utf-8") as fh:
        kinds = re.findall(r"pub func:(TY_[A-Z_]+) = int32", fh.read())
    for (fn, rel), excused in WALKER_DEFAULT_OK.items():
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            src = fh.read()
        m = re.search(r"^(?:pub )?func:%s = .*?^\};" % re.escape(fn),
                      src, re.M | re.S)
        if not m:
            fails.append("walkers-total: `%s` not found in %s" % (fn, rel))
            continue
        body = "\n".join(l for l in m.group(0).split("\n")
                         if not l.lstrip().startswith("//"))
        named = set(re.findall(r"TY_[A-Z_]+", body))
        for k in kinds:
            if k in named or k in excused:
                continue
            fails.append("walkers-total: `%s` (%s) does not name %s and its "
                         "excuse table gives no reason -- an unconsidered kind "
                         "takes the walker's default silently, which is the "
                         "1.1.10-D defect class" % (fn, rel, k))
        for k in sorted(excused):
            if k not in kinds:
                fails.append("walkers-total: `%s`'s excuse table names %s, "
                             "which is no longer a type kind" % (fn, k))
            elif k in named:
                fails.append("walkers-total: %s is both named by `%s` and "
                             "excused -- one of the two is stale" % (k, fn))
    return fails


# D-361'S ASK AT EVERY FIT SITE (DEF-850, with DEF-479 and DEF-481). A function that fits a value to a slot and never
# asks `check_wild_into_plain` is where a `wild` value enters a plain slot unasked: `mutex(v)`, `rwlock(v)`, an
# atomic's `store`, an arena's `put` and a shared arena's `alloc` each did, and the list of sites went stale twice.
# A function below fits and does not ask, and says why. A reason is a claim about the code, read when it was written:
# a new entry is read the same way, and an entry whose function has gone, fits nothing or asks is a red.
FIT_SITE_NO_ASK = {
    ("type_safe_unwrap", "src/frontend/type_expr.npk"):
        "`a ?| d`: the fit is the default's against the operand's success type, and no slot is written here; the "
        "slot that takes the expression asks, and `wild_into_plain_at` looks into both sides",
    ("type_null_coalesce", "src/frontend/type_expr.npk"):
        "`a ?? d`: as `?|`, the default against the operand's element; the slot that takes the expression asks "
        "both sides",
    ("type_vector_ctor", "src/frontend/type_expr.npk"):
        "a `simd`'s lanes are numbers: a `simd` of pointers is no type (TYPE-001)",
    ("type_array_literal", "src/frontend/type_expr.npk"):
        "an element against the literal's own element type; the slot the literal stands in asks each element "
        "(`check_wild_into_plain`'s array arm), and `wild_into_plain_at` asks them wherever the literal stands, "
        "a ternary's arm and `??`'s or `?|`'s default among them (DEF-850's b5b, DESIGN_B5 1a)",
    ("type_pipe", "src/frontend/type_expr.npk"):
        "the pipe is struck: the parser refuses every one (PARSE-014), so no accepted program reaches this fit",
    ("builtin_arg_fits", "src/frontend/type_members.npk"):
        "the fit rule of a builtin's argument, a helper; its one caller, `type_builtin_regular`, asks beside it",
    ("want_handle_of", "src/frontend/type_members.npk"):
        "the slot is a `Handle<T>`, an index: it holds no address",
    ("check_pass", "src/frontend/type_stmt.npk"):
        "its one fit is the bare `pass;`, `NIL` against the success type; a value goes to `check_leaving_value`, "
        "which asks",
    ("check_fail", "src/frontend/type_stmt.npk"):
        "the slot is an error code",
    ("check_trap", "src/frontend/type_stmt.npk"):
        "the slot is an error code",
    ("check_exit", "src/frontend/type_stmt.npk"):
        "the slot is `int32`",
}


def _npk_code(line):
    """A source line with its `//` comment cut, a `//` inside a string left alone."""
    quoted = False
    i = 0
    while i < len(line):
        c = line[i]
        if quoted:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == "/" and line[i + 1:i + 2] == "/":
            return line[:i]
        i += 1
    return line


def check_fit_sites_ask():
    """Every function that fits a value to a slot asks D-361's question, or is excused by name with a reason (DEF-850).

    A fit is a call `fits(e,` or `te_assign_mismatch(e,`; the ask is a call `check_wild_into_plain(e,`. Comments
    are cut first, so a call named in a comment neither fits nor asks. A FUNCTION ASKS AT LEAST AS OFTEN AS IT
    CALLS `fits(e,` (once, if it only reports a mismatch): `type_call` holds `mutex(v)` and `rwlock(v)`, and one
    ask there would have covered for the other's absence. Every fit in `src/` must stand inside a function this
    reader found: a fit it cannot place is a FAILURE, never a silent skip.
    """
    fails = []
    fit_re = re.compile(r"(?<![A-Za-z0-9_])(?:fits|te_assign_mismatch)\(e,")
    fits_re = re.compile(r"(?<![A-Za-z0-9_])fits\(e,")
    # Q10's gate (DEF-850's b5b) gave the ask a head with a fourth argument, `check_wild_slot(e, v, slot, keeps)`: in a plain
    # context it asks exactly as `check_wild_into_plain` does, which is now its three-argument form. Either name is the ask.
    ask_re = re.compile(r"(?<![A-Za-z0-9_])(?:check_wild_into_plain|check_wild_slot)\(e,")
    fn_re = re.compile(r"^([ \t]*)(?:pub )?(?:async )?(?:comptime )?func:([A-Za-z0-9_]+) = .*?^\1\};",
                       re.M | re.S)
    seen = {}
    for dirpath, dirs, files in os.walk(os.path.join(ROOT, "src")):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".npk"):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            with open(path, encoding="utf-8") as fh:
                src = "\n".join(_npk_code(l) for l in fh.read().split("\n"))
            total = len(fit_re.findall(src))
            if not total:
                continue
            placed = 0
            for m in fn_re.finditer(src):
                body = m.group(0)
                # a method's own body is counted once, under the method: cut nested functions out of an outer match
                n = len(fit_re.findall(body))
                if not n:
                    continue
                placed += n
                key = (m.group(2), rel)
                if key in seen:
                    fails.append("fit-sites-ask: two functions named `%s` in %s fit a value -- the excuse "
                                 "table could not tell them apart" % key)
                seen[key] = (max(len(fits_re.findall(body)), 1), len(ask_re.findall(body)))
            if placed != total:
                fails.append("fit-sites-ask: %s holds %d fit call(s) and %d stand inside a function this "
                             "reader found -- a fit it cannot place is a fit it is not checking"
                             % (rel, total, placed))
    if not seen:
        fails.append("fit-sites-ask: no function in src/ fits a value -- the reader's patterns have gone "
                     "stale (`fits(e,`, `te_assign_mismatch(e,`)")
    if not any(asks for (_need, asks) in seen.values()):
        fails.append("fit-sites-ask: no function in src/ asks -- the reader's pattern has gone stale "
                     "(`check_wild_into_plain(e,`)")
    for (fn, rel), (need, asks) in sorted(seen.items()):
        excused = (fn, rel) in FIT_SITE_NO_ASK
        if asks and asks < need and not excused:
            fails.append("fit-sites-ask: `%s` (%s) fits %d values and asks `check_wild_into_plain` %d time(s) "
                         "-- one of its slots takes a `wild` value with no `=>!` on the page (D-361, DEF-850). "
                         "Ask after each value is typed" % (fn, rel, need, asks))
        if not asks and not excused:
            fails.append("fit-sites-ask: `%s` (%s) fits a value to a slot and never asks "
                         "`check_wild_into_plain` -- a `wild` value enters that slot with no `=>!` on the page "
                         "(D-361, DEF-850). Ask after the value is typed, or add the function to "
                         "FIT_SITE_NO_ASK with the reason no address can enter there" % (fn, rel))
        if asks and excused:
            fails.append("fit-sites-ask: `%s` (%s) asks and is excused -- one of the two is stale" % (fn, rel))
    for (fn, rel) in sorted(FIT_SITE_NO_ASK):
        if (fn, rel) not in seen:
            fails.append("fit-sites-ask: FIT_SITE_NO_ASK names `%s` (%s), which is gone or fits nothing -- a "
                         "stale excuse" % (fn, rel))
        elif not FIT_SITE_NO_ASK[(fn, rel)].strip():
            fails.append("fit-sites-ask: `%s` (%s) is excused with no reason" % (fn, rel))
    return fails


# EVERY KIND IS A VALUE THE WALK READS OR A PLAIN ONE, AND EVERY SLOT A VALUE ENTERS IS ASKED, READ OR EXCUSED (DEF-850's b5,
# DESIGN_B5 section 5 as 18b corrects it; Q7). Two tables keyed by AST kind, so a new kind or a new slot can't arrive in a default
# arm. T1: each of `expr_shape`'s kinds is named by the value walk (`wild_into_plain_at` or `expr_wild_provenance`, by a test of
# the node's OWN kind, `n.kind == ExprKind.X`: an operand's kind named in the body is no arm, 18b) or is on WILD_PLAIN_KINDS with
# a reason, never both. T2, WILD_SINKS: (kind, slot, verdict, by, reason, sinks, tier rows). The slots come from the AST, not the
# typer: `expr_shape`'s shapes, the CUSTOM kinds' hand list, the statement walkers' arms as `kindtable167.py`'s slot table reads
# them with `stmt_carries_expr`'s kinds, and every `ExprId` accessor of a declaration, a clause, a pattern and a type. `asked`: `by`
# names the functions whose bodies ask (`check_wild_into_plain(e,` or `check_wild_slot(e,`), and the tier rows name generated
# rows of the raw-memory table whose sink is one of `sinks` (control 8, rulings l.47464 item 5), each a row of the tree's own
# `tests/wild_kind/rows.tsv` (its README says where they come from; rulings l.48001 item 4). `read`: `by` is the T1 kind
# whose arm reads the slot. `none`: the reason no address or resource enters there.
WILD_PLAIN_KINDS = {
    "ExprIntLiteral": "a literal: a constant the compiler writes", "ExprFloatLiteral": "a literal",
    "ExprCharLiteral": "a literal", "ExprStringLiteral": "a literal: the string's bytes are the program's own",
    "ExprRawStringLiteral": "a literal", "ExprBlockStringLiteral": "a literal", "ExprBoolLiteral": "a literal",
    "ExprIterationVarExpr": "a counter, or a limited binding's value asked at its writes (a `wild` binding carries no limit)",
    "ExprUnaryExpr": "`!`, `~` and `-` compute a scalar", "ExprPostfixExpr": "`++` and `--` are parse errors (D-174)",
    "ExprBinaryExpr": "arithmetic, logic or a comparison computes a scalar", "ExprIsErrExpr": "a `bool`",
    "ExprComptimeExpr": "a folded constant", "ExprRangeExpr": "a range's bounds are indices; a range of storage is the index arm's",
    "ExprVectorCtorExpr": "a `simd` or `complex` value of numeric lanes", "ExprDropExpr": "`drop f(...)` leaves no value to store",
    "ExprPipeExpr": "struck: the parser refuses every one (PARSE-014)", "ExprDefaultsExpr": "struck (D-167)",
    "ExprDynCastExpr": "a fresh value: what goes into it is asked where it goes in (T2)", "ExprResultLiteralExpr": "a fresh value (T2)",
    "ExprStructLiteralExpr": "a fresh value (T2)", "ExprTemplateLiteral": "a fresh `string` (T2)", "ExprPickExpr": "a fresh value (T2)",
}
WILD_CUSTOM_SLOTS = {"ExprStructLiteralExpr": ("field_value",), "ExprCallExpr": ("callee", "args"),
                     "ExprBuiltinExpr": ("args",), "ExprPickExpr": ("selector", "arms")}
_N, _OP = "none", "an operand of arithmetic, logic or a comparison"
WILD_SINKS = [
    ("ExprUnaryExpr", "a", _N, "", "an operand of `!`, `~` or `-`: a scalar", "", ()),
    ("ExprPostfixExpr", "a", _N, "", "`++`/`--` are parse errors (D-174)", "", ()),
    ("ExprAddressOfExpr", "a", "read", "ExprAddressOfExpr", "the address arm asks what the place is inside and what it holds (section 8)", "addr_at", ()),
    ("ExprDerefExpr", "a", "read", "ExprDerefExpr", "the walk asks the pointer under `<-`", "", ()),
    ("ExprBorrowExpr", "a", "read", "ExprBorrowExpr", "the address arm, as `@` (section 8)", "addr_bi addr_bm", ()),
    ("ExprSpreadExpr", "a", "read", "ExprSpreadExpr", "a variadic tail's value is its operand's", "", ()),
    ("ExprMoveExpr", "a", "read", "ExprMoveExpr", "`move(x)`'s value is `x`'s", "", ()),
    ("ExprIsErrExpr", "a", _N, "", "`is_err(x)` is a `bool`", "", ()),
    ("ExprComptimeExpr", "a", _N, "", "a constant the evaluator folds", "", ()),
    ("ExprRawUnwrapExpr", "a", "read", "ExprRawUnwrapExpr", "`raw f()`'s value is the call's", "", ()),
    ("ExprDropExpr", "a", _N, "", "`drop f(...)` discards the value; a spawn's arguments are the call's `args`", "", ()),
    ("ExprRelayExpr", "a", "read", "ExprRelayExpr", "`relay f()`'s value is the call's", "", ()),
    ("ExprAwaitExpr", "a", "read", "ExprAwaitExpr", "`await f()`'s value is the call's", "", ()),
    ("ExprOldExpr", "a", "read", "ExprOldExpr", "`old(e)` is `e` at entry (section 9)", "", ()),
    ("ExprCastExpr", "a", "read", "ExprCastExpr", "a checked cast keeps its operand's provenance; a `wild` target states it (R7)", "", ()),
    ("ExprUncheckedCastExpr", "a", _N, "", "`=>!` is the crossing, the author's assertion (D-361): its operand is never walked", "", ()),
    ("ExprDynCastExpr", "a", "asked", "type_dyn_cast", "a `dyn` from its source, the operand's own type the slot (section 5)", "to_dyn", ("R0716",)),
    ("ExprMemberAccessExpr", "a", "read", "ExprMemberAccessExpr", "the read rule: a field is what its holder is (2c)", "", ()),
    ("ExprSafeNavExpr", "a", "read", "ExprSafeNavExpr", "the read rule, as a field (2c)", "", ()),
    ("ExprBinaryExpr", "a", _N, "", _OP, "", ()), ("ExprBinaryExpr", "b", _N, "", _OP, "", ()),
    ("ExprRangeExpr", "a", _N, "", "a range's bound is an index", "", ()), ("ExprRangeExpr", "b", _N, "", "a range's bound is an index", "", ()),
    ("ExprIndexExpr", "a", "read", "ExprIndexExpr", "the read rule: an element is what its holder is; a range over a header is 2d's", "", ()),
    ("ExprIndexExpr", "b", _N, "", "an index, or a range of indices", "", ()),
    ("ExprPipeExpr", "a", _N, "", "struck (PARSE-014)", "", ()), ("ExprPipeExpr", "b", _N, "", "struck (PARSE-014)", "", ()),
    ("ExprSafeUnwrapExpr", "a", "read", "ExprSafeUnwrapExpr", "`?|`'s value is either side's", "", ()),
    ("ExprSafeUnwrapExpr", "b", "read", "ExprSafeUnwrapExpr", "`?|`'s value is either side's", "", ()),
    ("ExprNullCoalesceExpr", "a", "read", "ExprNullCoalesceExpr", "`??`'s value is either side's", "", ()),
    ("ExprNullCoalesceExpr", "b", "read", "ExprNullCoalesceExpr", "`??`'s default is its value", "coalesce_default", ()),
    ("ExprEmphaticUnwrapExpr", "a", "read", "ExprEmphaticUnwrapExpr", "`?!`'s value is its operand's", "", ()),
    ("ExprEmphaticUnwrapExpr", "b", _N, "", "an error identity", "", ()),
    ("ExprEmphaticCoalesceExpr", "a", "read", "ExprEmphaticCoalesceExpr", "`??!`'s value is its operand's", "", ()),
    ("ExprEmphaticCoalesceExpr", "b", _N, "", "an error identity (D-360)", "", ()),
    ("ExprDefaultsExpr", "a", _N, "", "struck (D-167)", "", ()), ("ExprDefaultsExpr", "b", _N, "", "struck (D-167)", "", ()),
    ("ExprResultLiteralExpr", "a", "asked", "type_result_literal,check_leaving_value", "a `Result` from its literal's value, on the return road as `pass`'s", "result_literal", ("R0011", "R0050")),
    ("ExprResultLiteralExpr", "b", _N, "", "the `err` field, an error code", "", ()),
    ("ExprTernaryExpr", "a", _N, "", "the condition, a `bool`", "", ()),
    ("ExprTernaryExpr", "b", "read", "ExprTernaryExpr", "an arm is the value", "ternary_arm", ()),
    ("ExprTernaryExpr", "c", "read", "ExprTernaryExpr", "an arm is the value", "ternary_arm", ()),
    ("ExprTemplateLiteral", "list", "asked", "type_template", "a part is `to_string`'s argument, its own type the slot (section 5)", "template", ("R0718",)),
    ("ExprArrayLiteralExpr", "list", "read", "ExprArrayLiteralExpr", "an element is asked at the element's slot wherever the literal stands (1a)", "array_elem", ()),
    ("ExprVectorCtorExpr", "list", _N, "", "a numeric lane", "", ()),
    ("ExprMethodCallExpr", "a", "asked", "type_method_call", "a by-value `self` whatever its receiver's kind, a `Self->`'s address (section 8), a built-in kind's place", "recv_value recv_selfptr", ("R0712", "R0714")),
    ("ExprMethodCallExpr", "list", "asked", "check_args,type_channel_method,type_atomic_method,type_arena_method,type_sarena_method", "a method's parameter, or a cell's entry", "send", ("R0892",)),
    ("ExprStructLiteralExpr", "field_value", "asked", "type_struct_literal", "a struct from a field's value", "field generic_T_slot", ("R0002", "R0041", "R1021")),
    ("ExprCallExpr", "callee", _N, "", "a callee is called, not stored (section 5)", "", ()),
    ("ExprCallExpr", "args", "asked", "check_args,type_call,check_ctor_args,type_builtin_regular", "a parameter, a variant's payload, a cell's entry, a builtin's argument",
     "param variadic_arg spawn_arg cell_entry variant_payload", ("R0003", "R0042", "R0012", "R0051", "R0013", "R0052", "R0005", "R0044", "R0010", "R0049")),
    ("ExprBuiltinExpr", "args", _N, "", "a sigil's operand: `#ptr_add`'s and `#wild_slice`'s pointer is the manual regime's own and their result `wild`; the others take an integer, a float or a type", "", ()),
    ("ExprPickExpr", "selector", "read", "ExprIdentifierExpr", "a pattern binding is a part of its selector, asked at the binding's use (section 6)", "", ()),
    ("ExprPickExpr", "arms", _N, "", "a window of `StmtPickArm`s, whose guards and `give`s are rows of their own", "", ()),
    ("StmtNone", "-", _N, "", "no statement", "", ()), ("StmtBlockStmt", "-", _N, "", "a window of statements", "", ()),
    ("StmtVarDeclStmt", "stmt_decl_init", "asked", "check_var_decl", "a local from its initialiser; a `wild` local whose type drops (18a)",
     "local wild_local_drops index_then_local", ("R0001", "R0340", "R0721")),
    ("StmtAssignStmt", "stmt_target", _N, "", "the place written: what enters it is `stmt_assigned`", "", ()),
    ("StmtAssignStmt", "stmt_assigned", "asked", "check_assign", "a place from an assignment; a whole `wild` binding whose type drops (18a); a store inside manual storage keeps",
     "assign assign_field assign_wild_drops", ("O002", "O006", "O009", "O016")),   # F850o: control 8's missing sink (rulings l.47906 item 1); cells mutant m3 reopens
    ("StmtExprStmt", "stmt_expr", _N, "", "the value is discarded; a call inside hands on through its own rows", "", ()),
    ("StmtIfStmt", "stmt_cond", _N, "", "a condition", "", ()), ("StmtWhileStmt", "stmt_cond", _N, "", "a condition", "", ()),
    ("StmtWhenStmt", "stmt_cond", _N, "", "a condition", "", ()),
    ("StmtPickStmt", "pick_selector", "read", "ExprIdentifierExpr", "a pattern binding is a part of its selector (section 6)", "", ()),
    ("StmtForStmt", "stmt_for_iter", "asked", "check_for", "a `for` binding from an element", "for_binding", ("R0036",)),
    ("StmtLoopStmt", "stmt_counted_arg", _N, "", "an integer that fits the `int64` counter (TYPE-068)", "", ()),
    ("StmtTillStmt", "stmt_counted_arg", _N, "", "an integer that fits the `int64` counter (TYPE-068)", "", ()),
    ("StmtBreakStmt", "-", _N, "", "a label", "", ()), ("StmtContinueStmt", "-", _N, "", "a label", "", ()),
    ("StmtFallStmt", "-", _N, "", "an arm's label", "", ()),
    ("StmtPassStmt", "stmt_operand", "asked", "check_leaving_value", "a return value, `pass`'s", "pass", ("R0004", "R0043")),
    ("StmtFailStmt", "stmt_operand", _N, "", "an error code", "", ()),
    ("StmtReturnStmt", "stmt_operand", _N, "", "a `Result` literal and nothing else (`check_return`): its value is `ExprResultLiteralExpr`'s `a`", "", ()),
    ("StmtExitStmt", "stmt_operand", _N, "", "the exit code, an `int32`", "", ()), ("StmtExitStmt", "stmt_expr", _N, "", "the exit code, slot `a` as `stmt_operand`", "", ()),
    ("StmtTrapStmt", "stmt_expr", _N, "", "an error code", "", ()), ("StmtDeferStmt", "-", _N, "", "statements, typed where they stand", "", ()),
    ("StmtDiscardStmt", "stmt_expr", _N, "", "the value is discarded", "", ()), ("StmtProveStmt", "stmt_expr", _N, "", "a proposition", "", ()),
    ("StmtAssertStaticStmt", "stmt_expr", _N, "", "a compile-time `bool`", "", ()),
    ("StmtGiveStmt", "stmt_expr", "asked", "type_give_operand", "a pick expression's value from a `give`", "give", ("R0009", "R0048")),
    ("StmtPickArm", "arm_guard", _N, "", "a `where` guard, a `bool`", "", ()),
    ("DeclGlobalDecl", "global_init", "asked", "check_decl", "a module binding from its initialiser, another module binding's value (`=>!` there is TYPE-035); a `wild` one keeps, since nothing drops a module binding (m2, rulings l.47927)",
     "global_init global_init_wild", ("O101", "O103", "O105")),   # F850o: control 8's missing sink (rulings l.47906 item 1)
    ("DeclEnumVariant", "variant_value", _N, "", "a bare integer literal (TYPE-093)", "", ()),
    ("DeclErrorDecl", "errdecl_code", _N, "", "an error code", "", ()), ("DeclUnitDecl", "unit_rhs", _N, "", "an expression over units (D-196)", "", ()),
    ("DeclFailsOn", "failson_predicate", _N, "", "a condition", "", ()),
    ("DeclRuleDecl", "rule_clause", _N, "", "a proposition over `$`; a call in it hands on through its own rows", "", ()),
    ("DeclMacroSplice", "splice_invocation", _N, "", "a macro invocation, expanded before a value is typed", "", ()),
    ("VerifyContractNode", "contract_cond", _N, "", "a proposition; `old`, `result` and a call in it are rows of their own (section 9)", "", ()),
    ("VerifyDecreasesNode", "measure_expr", _N, "", "a measure, an integer", "", ()),
    ("PatValue", "pat_value", _N, "", "a constant of the selector's type", "", ()),
    ("PatRange", "pat_range_lo", _N, "", "a constant bound", "", ()), ("PatRange", "pat_range_hi", _N, "", "a constant bound", "", ()),
    ("TypeArrayType", "type_array_size", _N, "", "a constant length", "", ()),
    ("TypeComptimeArg", "type_comptime_value", _N, "", "a constant type argument", "", ()),
]
_WKT_FN = re.compile(r"([ \t]*)(?:pub )?(?:async )?(?:comptime )?func:([A-Za-z0-9_]+) = ")
_WKT_ASK = re.compile(r"(?<![A-Za-z0-9_])(?:check_wild_into_plain|check_wild_slot)\(e,")


def _wkt_src(rel):
    """A source file with its comments cut, and its functions by name: a body runs from its `func:` line to the `};` at the
    line's own indent, and a one-line function is its line (`check_fit_sites_ask`'s pattern runs a one-liner on to the next `};`)."""
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        lines = [_npk_code(l).rstrip() for l in fh.read().split("\n")]
    fns, cur = {}, None
    for l in lines:
        m = _WKT_FN.match(l)
        if cur is None and m and l.endswith("};"):
            fns[m.group(2)] = l
        elif cur is None and m:
            cur, ind, body = m.group(2), m.group(1), [l]
        elif cur is not None:
            body.append(l)
            if l == ind + "};":
                fns[cur], cur = "\n".join(body), None
    return "\n".join(lines), fns


def _wild_kind_t1():
    """T1's inputs: `expr_shape`'s kinds and shapes, its lines that don't parse, and the kinds each walk names as its node's own."""
    kinds, shape, bad = [], {}, []
    for l in _wkt_src("src/frontend/ast.npk")[1].get("expr_shape", "").split("\n"):
        m = re.search(r"if \(k == ExprKind\.(Expr[A-Za-z0-9_]+)\)\s*\{ pass \(raw EXPR_SHAPE_([A-Z]+)\(\)\); \}", l)
        if m:
            kinds.append(m.group(1)); shape[m.group(1)] = m.group(2)
        elif "ExprKind." in l:
            bad.append(l.strip())
    named = {fn: set(re.findall(r"\bn\.kind == ExprKind\.(Expr[A-Za-z0-9_]+)", _wkt_src(rel)[1].get(fn, "")))
             for rel, fn in (("src/frontend/type_expr.npk", "wild_into_plain_at"),
                             ("src/frontend/analysis/wild_places.npk", "expr_wild_provenance"))}
    return kinds, shape, bad, named


def check_wild_kind_tables():
    """T1 and T2 (DESIGN_B5 section 5) and control 8 (section 16): see the comment above WILD_PLAIN_KINDS."""
    fails = []
    kinds, shape, bad, named = _wild_kind_t1()
    walked = set().union(*named.values())
    if not kinds:
        fails.append("wild-kind-tables: `expr_shape` lists no kind this reader parses (ast.npk)")
    fails += ["wild-kind-tables: an `expr_shape` line this reader can't parse: %s" % l for l in bad]
    fails += ["wild-kind-tables: `%s` names no kind as its node's own -- the reader has gone stale" % fn for fn, ks in named.items() if not ks]
    for k in kinds:
        if (k in walked) == (k in WILD_PLAIN_KINDS):
            fails.append("wild-kind-tables: T1: %s is %s the value walk's and WILD_PLAIN_KINDS -- name it in the walk, or list it as "
                         "plain with the reason no `wild` value passes through it" % (k, "both" if k in walked else "in neither of"))
    fails += ["wild-kind-tables: T1: WILD_PLAIN_KINDS names %s, which `expr_shape` doesn't, or gives no reason" % k
              for k, why in WILD_PLAIN_KINDS.items() if k not in shape or not why.strip()]
    # The slots each kind has. A statement's are the walkers' arms (kindtable167.py's slot table, one level of helpers handed `s`).
    acc = {}
    for name in sorted(os.listdir(os.path.join(ROOT, "src/frontend"))):
        if name.endswith(".npk"):
            for a, fam in re.findall(r"^pub func:([a-z_0-9]+) = ExprId\((?:Ast->:ast, )?(Stmt|Decl|Verify|Pat|Type)Node:",
                                     _wkt_src("src/frontend/" + name)[0], re.M):
                acc[a] = fam
    with open(os.path.join(ROOT, "src/frontend/ast_kind.npk"), encoding="utf-8") as fh:
        enums = {f: set(re.findall(r"\b([A-Z][A-Za-z0-9]*)\s*=\s*\d+i32;", b))
                 for f, b in re.findall(r"enum:([A-Za-z]+)Kind = \{(.*?)\};", fh.read(), re.S)}
    want = set()
    slots = {"LEAF": (), "ONE": ("a",), "TWO": ("a", "b"), "THREE": ("a", "b", "c"), "LIST": ("list",), "ONELIST": ("a", "list")}
    for k in kinds:
        if (shape[k] == "CUSTOM") != (k in WILD_CUSTOM_SLOTS) or (shape[k] not in slots and shape[k] != "CUSTOM"):
            fails.append("wild-kind-tables: %s is %s in `expr_shape`: WILD_CUSTOM_SLOTS must list a CUSTOM kind's slots, and only "
                         "its" % (k, shape[k]))
        want |= {(k, s) for s in slots.get(shape[k], WILD_CUSTOM_SLOTS.get(k, ()))}
    fails += ["wild-kind-tables: WILD_CUSTOM_SLOTS names %s, which `expr_shape` doesn't list" % k for k in WILD_CUSTOM_SLOTS if k not in shape]
    stmt = set()
    for rel, walkers in (("src/frontend/analysis/escape.npk", ("escape_stmt",)),
                         ("src/frontend/analysis/alias.npk", ("alias_stmt", "prescan_stmt"))):
        fns = _wkt_src(rel)[1]
        for w in walkers:
            body, i, arms = fns.get(w, ""), 0, 0
            for m in re.finditer(r"if \(([^{]*?StmtKind\.[^{]*?)\)\s*\{", body):
                if m.start() < i:
                    continue
                depth, j = 1, m.end()
                while j < len(body) and depth:
                    depth += {"{": 1, "}": -1}.get(body[j], 0)
                    j += 1
                arm, i, arms = body[m.end():j - 1], j, arms + 1
                arm += "".join("\n" + fns[h] for h in set(re.findall(r"\b([a-z_]+)\(x, s[,)]", arm)) if h in fns and h != w)
                stmt |= {(k, a) for k in re.findall(r"StmtKind\.(Stmt[A-Za-z0-9_]+)", m.group(1))
                         for a in re.findall(r"\braw ((?:stmt|pick|arm)_[a-z_]+)\s*\(", arm) if acc.get(a) == "Stmt"}
            if not arms:
                fails.append("wild-kind-tables: the statement walker `%s` (%s) has no arm this reader finds" % (w, rel))
    carried = re.findall(r"StmtKind\.(Stmt[A-Za-z0-9_]+)", _wkt_src("src/frontend/parse_stmt.npk")[1].get("stmt_carries_expr", ""))
    if not carried or not enums.get("Stmt"):
        fails.append("wild-kind-tables: `stmt_carries_expr` or the `StmtKind` enum reads empty -- the reader has gone stale")
    stmt |= {(k, "stmt_expr") for k in carried}
    want |= stmt | {(k, "-") for k in enums.get("Stmt", ()) if not any(p[0] == k for p in stmt)}
    want |= {(r[0], r[1]) for r in WILD_SINKS if acc.get(r[1], "Stmt") != "Stmt" and r[0] in enums.get(acc[r[1]], ())}
    fails += ["wild-kind-tables: T2 has no row for the accessor `%s` (a %s node's slot)" % (a, f)
              for a, f in sorted(acc.items()) if not any(r[1] == a for r in WILD_SINKS)]
    # Control 8's generated rows: the `row` column of the tree's own file, which its README sources (rulings l.48001 item 4).
    tier, paths = set(), [os.path.join(ROOT, "tests", "wild_kind", "rows.tsv")]
    for p in paths:
        try:
            with open(p, encoding="utf-8") as fh:
                lines = [l.split("\t") for l in fh.read().split("\n") if l.strip()]
            ids = {l[lines[0].index("row")] for l in lines[1:]}
        except (OSError, ValueError, IndexError) as ex:
            ids = set()
            fails.append("wild-kind-tables: control 8 can't read %s: %r" % (p, ex))
        if not ids:
            fails.append("wild-kind-tables: control 8: %s holds no generated row" % p)
        tier |= ids
    askers = set()
    for dirpath, dirs, files in os.walk(os.path.join(ROOT, "src")):
        dirs.sort()
        for name in sorted(f for f in files if f.endswith(".npk")):
            fns = _wkt_src(os.path.relpath(os.path.join(dirpath, name), ROOT))[1]
            askers |= {fn for fn, body in fns.items() if _WKT_ASK.search(body)}
    if not askers:
        fails.append("wild-kind-tables: no function in src/ asks -- the reader's pattern has gone stale")
    seen = set()
    for k, s, verdict, by, why, sinks, rows in WILD_SINKS:
        row = "T2 row (%s, %s)" % (k, s)
        if (k, s) in seen or (k, s) not in want:
            fails.append("wild-kind-tables: %s is %s" % (row, "a duplicate" if (k, s) in seen else "no slot of any kind the AST has"))
        seen.add((k, s))
        if verdict not in ("asked", "read", "none") or not why.strip():
            fails.append("wild-kind-tables: %s says `%s` with %s reason" % (row, verdict, "a" if why.strip() else "no"))
        if verdict == "read" and by not in walked:
            fails.append("wild-kind-tables: %s is `read` by %s's arm, which the value walk doesn't name" % (row, by))
        if verdict == "asked":
            fails += ["wild-kind-tables: %s is asked by `%s`, which holds no ask (`check_wild_into_plain(e,`, `check_wild_slot(e,`)"
                      % (row, f) for f in by.split(",") if f not in askers]
            if not rows:
                fails.append("wild-kind-tables: control 8: %s is asked and names no generated row of the raw-memory table (sinks: %s)"
                             % (row, sinks or "none named"))
            fails += ["wild-kind-tables: control 8: %s names %s, which no generated rows.tsv holds" % (row, r) for r in rows if r not in tier]
    fails += ["wild-kind-tables: T2 has no row for (%s, %s): say whether a value entering there is asked, read or none, and why" % p
              for p in sorted(want - seen)]
    named_by = {f for r in WILD_SINKS if r[2] == "asked" for f in r[3].split(",")}
    fails += ["wild-kind-tables: `%s` asks and no T2 row names it -- which (kind, slot) does it ask for?" % f
              for f in sorted(askers - named_by - {"check_wild_into_plain", "check_wild_slot"})]
    return fails


def check_decl_flags_unique():
    """Every `DECL_*` flag in parse_decl.npk is a DISTINCT power of two (1.5.2b step 0).

    `DECL_THREAD` and `DECL_DISCARDED` shared 2048 from 1.1.9 (D-181) until
    1.5.2b -- read on different node kinds, so no program met both, but a
    fact two names share is the "absent and false spelled the same" class
    D-227 was written against, and nothing checked the values apart. Every
    line declaring a `DECL_` function must read as
    `pub func:DECL_X = int32() never fails { pass Ni32; };`; one that does
    not is a FAILURE, never a silent skip (the gen_tables.py rule: a row the
    reader cannot parse is a row the check is not checking).
    """
    fails = []
    rel = os.path.join("src", "frontend", "parse_decl.npk")
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    row_re = re.compile(r"^pub func:(DECL_[A-Z0-9_]+) = int32\(\) never fails"
                        r"\s*\{ pass (\d+)i32; \};\s*$")
    by_value = {}
    rows = 0
    for n, line in enumerate(lines, 1):
        if not line.startswith("pub func:DECL_"):
            continue
        m = row_re.match(line)
        if not m:
            fails.append("decl-flags-unique: %s:%d cannot be read as a flag row "
                         "(`pub func:DECL_X = int32() never fails { pass Ni32; };`)"
                         " -- a row the reader cannot parse is a row it is not "
                         "checking: %s" % (rel, n, line.strip()))
            continue
        rows += 1
        name, value = m.group(1), int(m.group(2))
        if value <= 0 or value & (value - 1):
            fails.append("decl-flags-unique: `%s` = %d (%s:%d) is not one bit -- "
                         "`decl_has` over it would answer for two flags at once"
                         % (name, value, rel, n))
            continue
        if value in by_value:
            fails.append("decl-flags-unique: `%s` and `%s` share the bit %d "
                         "(%s:%d) -- one fact under two names, the D-227 class"
                         % (by_value[value], name, value, rel, n))
        else:
            by_value[value] = name
    if rows == 0:
        fails.append("decl-flags-unique: no `pub func:DECL_` row in %s -- the "
                     "reader is looking in the wrong place" % rel)
    return fails


def check_generated_current():
    """Every generated file and region is what the generator writes now (1.5.2b step 2).

    `gen_tables.py --check` regenerates everything in memory -- the token
    tables, the builtin tables, `ir_runtime.npk`, the prelude's two generated
    regions and `prelude_source.npk`, `scalar_table.npk` -- and names every
    file that would change. Until this existed "run the generator and `git
    status` clean" was a habit; a prelude region edited by hand, or a table
    row added without a regeneration, was two authorities disagreeing until
    someone next ran it.
    """
    r = subprocess.run([sys.executable, os.path.join(ROOT, "bootstrap", "generator",
                                                     "gen_tables.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        return ["generated-current: gen_tables.py --check exited %d:\n%s"
                % (r.returncode, (r.stdout + r.stderr).strip())]
    # THE FLOAT CONVERSION'S KNOWN ANSWERS (DEF-203, 1.6.1e): two test files
    # whose every expected value is computed from exact rationals by
    # `float_vectors.py`. A vector edited by hand, or the generator changed and
    # not re-run, is an answer nobody derived.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "bootstrap", "generator",
                                                     "float_vectors.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        return ["generated-current: float_vectors.py --check exited %d:\n%s"
                % (r.returncode, (r.stdout + r.stderr).strip())]
    return []


# AN `emit_fit` WITH NO SLOT BEHIND IT, named with its reason (DEF-176, landing 142). The explicit `x => dyn T` cast lowers
# through `emit_fit`, the implicit coercion's one path (DEF-227), and its frontend check is `type_dyn_cast`'s implements
# question, not a slot's `fits`; until landing 142 the call sat inside `emit_expr_kind`, which the two pairs above
# claimed, so it rode on their claim. Each entry must still call `emit_fit`, or the entry is stale and fails.
EMIT_FIT_WITHOUT_SLOT = {
    "emit_k_dyn_cast_expr": "the explicit `=> dyn` cast, lowered through the coercion's path (DEF-227)",
}


def check_slot_sites_agree():
    """Every `fits` site has an `emit_fit` partner, by the table above.

    Three ways to fail: a frontend function asks `fits` and is not in the
    table; a backend function calls `emit_fit` and no row names it; a row names
    a backend function that no longer calls `emit_fit`, or a `refused:` row
    whose rung string is gone. The last is the one that matters over time --
    it is how lowering `??` at 1.0.7 is forced to write its pairing.
    """
    fails = []
    fe = _sites_by_function(r"\bfits\(",
                            glob.glob(os.path.join(ROOT, "src", "frontend", "*.npk")),
                            r"func:fits\b")
    be = _sites_by_function(r"\bemit_fit\(",
                            glob.glob(os.path.join(ROOT, "src", "backend", "**", "*.npk"),
                                      recursive=True),
                            r"func:emit_fit\b")
    backend_text = ""
    for p in glob.glob(os.path.join(ROOT, "src", "backend", "**", "*.npk"),
                       recursive=True):
        with open(p, encoding="utf-8") as fh:
            backend_text += fh.read()

    for fn, where in sorted(fe.items()):
        if fn not in SLOT_SITE_PAIRS:
            fails.append("slot-sites: `%s` asks `fits` (%s) and has no `emit_fit` "
                         "partner in SLOT_SITE_PAIRS -- a slot the emitter would "
                         "store raw" % (fn, ", ".join(where)))
    claimed = set()
    for fn, partner in SLOT_SITE_PAIRS.items():
        if fn not in fe:
            fails.append("slot-sites: SLOT_SITE_PAIRS names `%s`, which no longer "
                         "asks `fits`" % fn)
        if isinstance(partner, str):
            what = partner[len("refused:"):].strip()
            if ('iv_rung("%s"' % what) not in backend_text:
                fails.append("slot-sites: `%s` is paired with the refusal \"%s\", "
                             "and no backend rung refuses it any more -- write its "
                             "`emit_fit` pairing" % (fn, what))
            continue
        for b in partner:
            claimed.add(b)
            if b not in be:
                fails.append("slot-sites: `%s` is paired with `%s`, which does not "
                             "call `emit_fit`" % (fn, b))
    for b in sorted(EMIT_FIT_WITHOUT_SLOT):
        claimed.add(b)
        if b not in be:
            fails.append("slot-sites: EMIT_FIT_WITHOUT_SLOT names `%s`, which no longer "
                         "calls `emit_fit`" % b)
    for b, where in sorted(be.items()):
        if b not in claimed:
            fails.append("slot-sites: `%s` calls `emit_fit` (%s) and no `fits` "
                         "site is paired with it" % (b, ", ".join(where)))
    return fails


def check_one_renderer():
    """Every driver prints diagnostics through `diag_line`, and no diagnostic is
    constructed with an empty message (1.0.8).

    Five renderers existed and no two agreed; the two that ran dropped the
    message, so 79 hand-written messages never reached a reader and were never
    reviewed -- 1.0.4c wrote one whose two halves were bound to declaration
    order, backwards, and nothing could have shown it. The drift was possible
    only because a second renderer was allowed to exist, so this pins the
    thing that broke: no `func:emit_line` in a driver, and every driver that
    reports at all names `diag_line`. The empty-message rule is cheap and
    catches the construction site that writes the code and forgets the rest.
    """
    fails = []
    drivers = [os.path.join(ROOT, "src", "npkc.npk")] + sorted(
        glob.glob(os.path.join(ROOT, "tools", "*.npk")))
    for p in drivers:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        rel = os.path.relpath(p, ROOT)
        if re.search(r"^\s*(?:pub )?func:emit_line\b", text, re.M):
            fails.append("%s defines its own `emit_line` -- diagnostics render "
                         "through `diag_line` (diagnostics.npk) and nowhere else"
                         % rel)
        if "diaglist_at(" in text and "diag_line(" not in text:
            fails.append("%s walks a diagnostic list without `diag_line` -- a "
                         "second renderer, or none" % rel)
    ctors = r"\b(te_error|ty_error|p_error|diag_error|diag_warning|diag_note|diag_make)\("
    for p in glob.glob(os.path.join(ROOT, "src", "**", "*.npk"), recursive=True):
        with open(p, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if line.lstrip().startswith("//"):
                    continue
                if re.search(ctors, line) and re.search(r',\s*""\s*[,)]', line):
                    fails.append("%s:%d constructs a diagnostic with an EMPTY "
                                 "message -- a reader cannot act on a code alone"
                                 % (os.path.relpath(p, ROOT), i))
    return fails


def check_rung_names_open_cycle():
    """Every backend refusal names a cycle that is still open, or a row that
    exists (1.0.9).

    0.9 closed on the rule that a cycle does not close while a refusal string
    names it, checked by a grep at 0.9.7 -- and the same sweep re-pointed every
    stale "0.8" string at "1.0" as the NEXT cycle rather than an owner, which
    is how 1.0 opened its tail with 27 strings to honour. This makes the grep a
    check: the moment a cycle's folder moves under `meta/roadmap/done/`, any
    `iv_rung`/`ll_rung` still naming it fails the harness. A rung may name a
    cycle ("1.1") or a cycle with its row ("1.1 (G-3)") or a row alone
    ("a later cycle (G-2)"); a row must exist in OPEN_DECISIONS.md.
    """
    fails = []
    done = set(os.listdir(os.path.join(ROOT, "meta", "roadmap", "done")))
    with open(os.path.join(ROOT, "meta", "roadmap", "OPEN_DECISIONS.md"),
              encoding="utf-8") as fh:
        rows = set(re.findall(r"\*\*([A-Z]+-\d+)\*\*", fh.read()))
    # A call may break its line between the construct and the rung, so the
    # FILE is scanned, not its lines: `iv_rung("what", "rung", …)` and
    # `pv_rung("what", "rung", …)` carry the rung second, `ll_rung("rung")`
    # first. Comment lines are blanked first so a quoted example in prose
    # does not count.
    two = re.compile(r'\b(?:iv_rung|pv_rung)\(\s*"[^"]*"\s*,\s*"([^"]*)"', re.S)
    one = re.compile(r'\bll_rung\(\s*"([^"]*)"')
    for p in glob.glob(os.path.join(ROOT, "src", "backend", "**", "*.npk"),
                       recursive=True):
        with open(p, encoding="utf-8") as fh:
            text = "".join(("\n" if ln.lstrip().startswith("//") else ln)
                           for ln in fh.read().splitlines(True))
        hits = [(m.start(), m.group(1)) for m in two.finditer(text)]
        hits += [(m.start(), m.group(1)) for m in one.finditer(text)]
        for at, rung in hits:
            key = "%s:%d" % (os.path.relpath(p, ROOT), text.count("\n", 0, at) + 1)
            m = re.match(r"(\d+\.\d+)", rung)
            row = re.search(r"\(([A-Z]+-\d+)\)", rung)
            if m:
                if m.group(1) in done:
                    fails.append("%s refuses with rung %r, and cycle %s is CLOSED "
                                 "(meta/roadmap/done/%s) -- a refusal may not name a "
                                 "cycle that will never enable it; lower it, convert "
                                 "it, or re-point it BY NAME"
                                 % (key, rung, m.group(1), m.group(1)))
            elif row is None:
                fails.append("%s refuses with rung %r, which names neither a cycle "
                             "nor an OPEN_DECISIONS row" % (key, rung))
            if row is not None and row.group(1) not in rows:
                fails.append("%s refuses with rung %r, and row %s is not in "
                             "OPEN_DECISIONS.md" % (key, rung, row.group(1)))
    return fails


# `check_ll_types_agree` RETIRED AT 1.4.6 (D-205, which names it).
#
# It diffed two emitters -- `bootstrap/generator/ntypes.py`, which lowered
# types for the compiler that built stage 1, against `src/backend/ir/
# ir_types.npk`, which lowers them for stage 1 itself -- because their IR met
# at every runtime symbol and a one-field disagreement is a call through a
# wrong aggregate rather than a loud error. The switch removed the first
# emitter from every build path, so the question has one answer and nothing to
# compare it against.
#
# What it was really protecting is NOT lost: `tests/backend/ir_types.npk` still
# pins the real compiler's lowering as a string on every `ll_is` line (fifteen
# of them added for the 1.3 tier alone), and `check_runtime_sigs_agree` still
# holds every aggregate that crosses the runtime boundary. The retired half is
# the half that asked a retired tool.


def _npkrt_defines():
    """The functions npkrt.ll DEFINES, parsed from the IR text itself.

    Multi-line parameter lists are real (string_concat's spans two), so the
    define is matched through balanced parentheses rather than to end-of-line --
    the first version of this scan was line-anchored and reported two runtime
    functions as missing.
    """
    src = open(RUNTIME_LL, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"define\s+(?:internal\s+)?(.+?)\s+@(\w+)\(", src):
        ret, name = m.group(1).strip(), m.group(2)
        depth, i, start = 1, m.end(), m.end()
        while depth:
            c = src[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            i += 1
        args, cur, d2 = [], "", 0
        for c in src[start:i - 1]:
            if c == "," and d2 == 0:
                args.append(cur.strip())
                cur = ""
                continue
            if c in "{[(":
                d2 += 1
            if c in "}])":
                d2 -= 1
            cur += c
        if cur.strip():
            args.append(cur.strip())
        # strip the parameter NAME, keeping the type text
        tys = []
        for a in args:
            a = " ".join(a.split())
            tys.append(a.rsplit(" %", 1)[0] if " %" in a else a)
        out[name] = (ret.replace("noreturn", "").strip(), tys)
    return out


def check_builtin_sig_texts():
    """Every type text the generated signature table hands the checker is one the
    checker's resolver actually has, and no arm of the resolver is dead.

    D-201 (1.4.2) made BUILTIN_REFERENCE.md's Signature column load-bearing:
    `builtins.npk` carries the parameter and return types as TEXT and
    `builtin_text_type` in `type_members.npk` interns them. The generator cannot
    check the second half -- it has no idea what the compiler can resolve -- so
    without this a builtin added with a type nobody taught the resolver would
    generate cleanly, build cleanly, and refuse at its first CALL SITE with
    "the generated table and `builtin_text_type` disagree". This turns that into
    a build failure, which is where it belongs, and it fails the other way too:
    an arm for a text no builtin uses is a row nothing checks.
    """
    fails = []
    bl = open(os.path.join(ROOT, "src", "frontend", "builtins.npk"),
              encoding="utf-8").read()
    used = set()
    for fn in ("builtin_sig_param", "builtin_sig_ret"):
        m = re.search(r'pub func:%s = [^{]*\{(.*?)\n\};' % fn, bl, re.S)
        if m is None:
            return ["check_builtin_sig_texts found no `%s` in builtins.npk -- "
                    "the check has stopped checking" % fn]
        used |= {t for t in re.findall(r'pass "([^"]*)";', m.group(1)) if t}
    acc = open(os.path.join(ROOT, "src", "frontend", "type_members.npk"),
               encoding="utf-8").read()
    m = re.search(r'func:builtin_text_type = [^{]*\{(.*?)\n\};', acc, re.S)
    if m is None:
        return ["check_builtin_sig_texts found no `builtin_text_type` in "
                "type_members.npk -- the check has stopped checking"]
    known = set(re.findall(r'string_eq\(t, "([^"]*)"\)', m.group(1)))
    for t in sorted(used - known):
        fails.append("the generated signature table uses the type text `%s` and "
                     "`builtin_text_type` cannot intern it -- every builtin "
                     "written with it would refuse at its first call site" % t)
    for t in sorted(known - used):
        fails.append("`builtin_text_type` interns the type text `%s` and no "
                     "builtin row uses it -- a dead arm in a table that has to "
                     "stay honest" % t)
    return fails


def check_runtime_sigs_agree():
    """npkrt.ll and src/backend/ir/ir_runtime.npk must state the SAME signature
    for every runtime symbol.

    Two copies of one fact, and neither removable: the runtime DEFINES, the
    compiler declares. npkrt.ll's own header records what a disagreement does
    -- llc rejects the IR -- and a size disagreement is worse, because a call
    through a wrong aggregate type corrupts the callee's view of memory
    instead of failing.

    IT WAS A THREE-WAY DIFF until 1.4.6 (D-205 says it drops to two). The third
    copy was the Python seed's `RUNTIME` table, which declared the floor for
    the stage-1 it built; the switch means it builds nothing, so its table
    describes no compiler. The remaining pair is the sharper one anyway, since
    1.4.2 made BUILTIN_REFERENCE generate `ir_runtime.npk` -- the spec is in
    this loop now, and the seed never was.
    """
    fails = []
    defs = _npkrt_defines()

    # --- the compiler against the runtime --------------------------------
    rtsrc = open(os.path.join(ROOT, "src", "backend", "ir", "ir_runtime.npk"),
                 encoding="utf-8").read()
    entries = {}
    for m in re.finditer(
            r'string_eq\(name, "(\w+)"\)\)\s*\{\s*pass \(raw rt\((.*?)\)\);',
            rtsrc, re.S):
        name, body = m.group(1), m.group(2)
        strs = re.findall(r'"((?:[^"\\]|\\.)*)"', body)
        argc = re.search(r"(\d+)i32", body)
        # THE WRAPPED FLAG IS PARSED PER ENTRY. It used to be read below, out of
        # `body` -- which by then held whichever entry this loop happened to
        # parse LAST, so every row was told the last row's answer and the
        # derived-inner cross-check underneath has never once run (1.4.2). The
        # flag is the third argument, and reading it by splitting on commas found
        # the middle of `{ i32, i32 }` instead, which is the other half of why.
        wm = re.search(r'",\s*(true|false),\s*"', body)
        entries[name] = (strs, int(argc.group(1)),
                         wm is not None and wm.group(1) == "true")
    if not entries:
        return ["check_runtime_sigs_agree parsed no entries out of "
                "src/backend/ir/ir_runtime.npk -- the check has stopped checking"]
    for name, (strs, argc, wrapped) in sorted(entries.items()):
        sym, ret, inner = strs[0], strs[1], strs[2]
        args = [a for a in strs[3:3 + argc]]
        d = defs.get(sym.lstrip("@"))
        if d is None:
            fails.append("ir_runtime.npk declares `%s` as %s and npkrt.ll does "
                         "not define it" % (name, sym))
            continue
        if d[0] != ret:
            fails.append("`%s` returns `%s` in npkrt.ll and `%s` in "
                         "ir_runtime.npk" % (name, d[0], ret))
        if d[1] != args:
            fails.append("`%s` takes %s in npkrt.ll and %s in ir_runtime.npk"
                         % (name, d[1], args))
        # Result-SHAPED returns are no longer exclusively Results -- a Handle
        # is { i64, i32 } and is not one (0.10.2) -- so the derived-inner
        # cross-check applies to entries that CLAIM the wrapper, where a wrong
        # inner silently mis-extracts at every call site.
        if wrapped and (ret.startswith("{ {") or (ret.startswith("{") and ret.endswith("i32 }"))):
            want_inner = ret[1:].rsplit(",", 1)[0].strip() if ret != "{ i32 }" else ""
            if inner != want_inner:
                fails.append("`%s`'s wrapped inner is `%s` in ir_runtime.npk and "
                             "`%s` derived from its return" % (name, inner, want_inner))

    # --- every compiler entry points at something --------------------------
    #
    # The seed-vs-compiler reconciliation that stood here went with the seed's
    # table (1.4.6). What survives is the half that was ever load-bearing: a
    # floor entry naming a symbol the runtime does not define is a call into
    # nothing, and llc will not catch it -- the declaration makes it look fine
    # until the link.
    for name in sorted(entries):
        sym = entries[name][0][0].lstrip("@")
        if sym not in defs:
            fails.append("`%s` is in ir_runtime.npk and npkrt.ll does not define "
                         "%s -- a floor entry pointing at nothing" % (name, sym))
    return fails




# EVERY AST KIND EITHER LOWERS OR REFUSES BY NAME. D-085's contract has no third
# outcome -- yet the 0.8-close audit found constructs in one (dropped, or dying
# as iv_broken "internal defect" when they are really unlowered features). This
# table is the DESCRIPTION the backend is diffed against, in the exact tradition
# of `check_kinds_typed` (0.6.3): the table says what each kind is, the diff
# says whether the emitter agrees.
#
# Statuses:
#   "lowered"        the emitter has a real case (sub-cases may still rung)
#   "rung"           wholesale-refused with NITPICK-RUNG-001 naming a cycle
#   "inert: why"     deliberately no code of its own -- the reason is stated
#   "hole: ticket"   a known third-outcome kind, confessed, with its owner
#
# HONEST COVERAGE NOTE: this diff sees KIND-LEVEL absence. An attribute dropped
# from a lowered kind (LIVE-1's `limit` on a vardecl) is beyond it -- that class
# is held by BACKEND_CARRIER_READS below; guard behavior (LIVE-2) is held by
# executed-exit tests, the 0.7.7 instrument.
KIND_STATUS = {
    # --- ExprKind ---------------------------------------------------------
    "ExprIntLiteral": "lowered", "ExprCharLiteral": "lowered",
    "ExprStringLiteral": "lowered", "ExprRawStringLiteral": "lowered",
    "ExprBlockStringLiteral": "lowered", "ExprBoolLiteral": "lowered",
    "ExprBinaryExpr": "lowered", "ExprUnaryExpr": "lowered",
    "ExprAddressOfExpr": "lowered", "ExprDerefExpr": "lowered",
    "ExprBorrowExpr": "lowered", "ExprResultLiteralExpr": "lowered",
    "ExprIdentifierExpr": "lowered", "ExprMemberAccessExpr": "lowered",
    "ExprIndexExpr": "lowered", "ExprCallExpr": "lowered",
    "ExprMethodCallExpr": "lowered",   # variant ctors lower; UFCS rungs inside
    "ExprBuiltinExpr": "lowered", "ExprRawUnwrapExpr": "lowered",
    "ExprDropExpr": "lowered", "ExprRelayExpr": "lowered",
    "ExprCastExpr": "lowered", "ExprUncheckedCastExpr": "lowered",
    "ExprStructLiteralExpr": "lowered", "ExprArrayLiteralExpr": "lowered",
    "ExprMoveExpr": "lowered",         # yields its place; the transfer is static (D-065)
    "ExprFloatLiteral": "lowered",   # 0.9.4
    "ExprSentinelLiteral": "lowered", # 0.9.5 — NIL/NULL always were; ERR joined
    "ExprTemplateLiteral": "lowered",   # 1.0.9d — &{ } via ToString (D-168)
    "ExprPostfixExpr": "inert: `++`/`--` struck at parse (D-174, PARSE-010); the backend guard is a defensive confession",
    "ExprPipeExpr": "lowered",   # 1.0.9c
    "ExprRangeExpr": "lowered",   # 0.9.6
    "ExprSpreadExpr": "inert: consumed by the variadic call emitters (1.1.13-close); reaching the node is a broken promise",
    "ExprTernaryExpr": "lowered",  # 0.9.6 — lazy, branch-based
    "ExprIsErrExpr": "lowered",  # 0.9.5
    "ExprSafeNavExpr": "lowered", "ExprComptimeExpr": "lowered",  # 1.0.9c — folded at check time
    "ExprSafeUnwrapExpr": "lowered",   # the `?|` Result fallback (D-175 restored the spelling)
    "ExprEmphaticUnwrapExpr": "lowered",  # 0.9.7
    "ExprEmphaticCoalesceExpr": "lowered",  # 1.6.1e landing 120 -- the Optional's `??!` (D-360)
    "ExprNullCoalesceExpr": "lowered",
    "ExprDefaultsExpr": "inert: a bare `?` and the word `defaults` struck at parse (D-175, PARSE-011); the backend guard is a defensive confession",
    "ExprVectorCtorExpr": "lowered",  # 1.3.1 — simd<T, N> construction (D-194)
    "ExprAwaitExpr": "lowered",  # 1.1.4 — the machines compose; positional rungs remain until D/E
    "ExprIterationVarExpr": "lowered",  # 0.9.7
    "ExprDynCastExpr": "lowered",  # 1.0.9b — the fit to the dyn target
    "ExprPickExpr": "lowered",  # 0.9.7
    "ExprOldExpr": "lowered",          # 1.5.3 step 1 -- the entry snapshot's slot
    "ExprResultValueExpr": "lowered",  # 1.5.3 step 1 -- the passed value, in register at the seam
    # --- StmtKind ---------------------------------------------------------
    "StmtBlockStmt": "lowered", "StmtVarDeclStmt": "lowered",
    "StmtAssignStmt": "lowered", "StmtExprStmt": "lowered",
    "StmtIfStmt": "lowered", "StmtPickStmt": "lowered",
    "StmtWhileStmt": "lowered", "StmtBreakStmt": "lowered",
    "StmtContinueStmt": "lowered", "StmtPassStmt": "lowered",
    "StmtFailStmt": "lowered", "StmtReturnStmt": "lowered",
    "StmtExitStmt": "lowered", "StmtTrapStmt": "lowered",
    "StmtDeferStmt": "lowered", "StmtDiscardStmt": "lowered",
    "StmtForStmt": "lowered", "StmtLoopStmt": "lowered", "StmtTillStmt": "lowered",  # 0.9.7
    "StmtWhenStmt": "lowered",  # 0.9.7
    "StmtProveStmt": "lowered",         # to nothing: the encoder's row (1.5.4 step 4)
    "StmtAssertStaticStmt": "lowered",  # to nothing: the frontend's fold (1.5.4 step 4)
    "StmtFallStmt": "lowered", "StmtGiveStmt": "lowered",  # 0.9.7
    "StmtPickArm": "inert: walked inside its pick, never dispatched alone",
    # --- DeclKind ---------------------------------------------------------
    "DeclFunctionDecl": "lowered", "DeclStructDecl": "lowered",
    "DeclEnumDecl": "lowered", "DeclFieldDecl": "lowered",
    "DeclEnumVariant": "lowered",
    "DeclImplDecl": "rung", "DeclGlobalDecl": "rung",
    # D-190 (1.1.13c): the block is the INTERFACE RECORD -- its stubs are
    # generated as source in the expansion phase and lower as the ordinary
    # async functions they are; the block itself emits nothing.
    "DeclExternBlock": "inert: interface record; its generated stubs carry the code (D-190)",
    "DeclModuleDecl": "lowered",   # 0.9.6 — emit_all descends; the hole closed
    "DeclImportDecl": "inert: resolved by the loader; nothing to emit",
    "DeclTraitDecl": "inert: a signature set; code arrives via impls (1.0)",
    "DeclRuleDecl": "lowered",   # 1.5.2 step 2 -- one generated predicate function per declaration (D-251)
    "DeclMacroDecl": "inert: expansion consumed it before the backend",
    "DeclMacroSplice": "inert: expansion consumed it before the backend",
    "DeclOpaqueDecl": "inert: a type assertion; layout answers, no code",
    "DeclAssocTypeDecl": "inert: trait member, no code until 1.0",
    "DeclGenericParam": "inert: substituted at instantiation (1.0)",
    "DeclParamDecl": "inert: emitted inside its function's signature walk",
    "DeclExternFn": "inert: interface-record member; the generated stub carries the code (D-190)",
    "DeclVariadicSpec": "inert: part of a signature, not a construct",
    "DeclFailsOn": "inert: D-002's dead surface; refused by name in expansion (EXTERN-002)",
    "DeclNeverFails": "inert: the D-163 contract, checked in the frontend; on an extern method it refuses (EXTERN-002)",
    "DeclAttribute": "inert: read by the passes it decorates, never emitted",
    "DeclErrorDecl": "lowered",  # D-179: ident references emit the assigned code inline
    "DeclUnitDecl": "inert: a unit names a compile-time exponent vector (D-196); erased before lowering",
}

# THE ATTRIBUTE CARRIERS THE BACKEND MUST KEEP READING. LIVE-1 happened because
# nothing in src/backend/ read these accessors -- the constructs lowered with
# their verification attributes silently dropped. 0.9.0 added the reads (as
# refusals); this list keeps them read: each name must appear in src/backend/**
# or the regression is named on the next full run.
BACKEND_CARRIER_READS = {
    "stmt_decl_limit":      "a vardecl's limit<Rules> (the first write point, 1.5.2)",
    "param_limit":          "a parameter's limit<Rules> (the entry check, 1.5.2)",
    "fn_contract_count":    "a function's requires/ensures (checked at the entry and the seam, 1.5.3)",
    "stmt_while_invariant": "a while loop's invariant (checked at the loop head, 1.5.3)",
}


def check_rest_groups_agree():
    """The emitter's rest dispatch rests on TWO TABLES agreeing (DEF-276, landing 150):
    `expr_kind_rest_group` (ir_expr.npk) maps an expression kind to one of the
    groups `emit_expr_kind_rest_N`, and each group's arms test exactly the kinds
    the map sends it. A kind in the map and in no group's arm, in a group's arm
    and not in the map, or sent to one group and tested by another fails CLOSED
    -- EMIT-002 at the first program that spells the kind, loud but late. This
    holds the two tables equal on every run, before any program asks."""
    path = os.path.join(ROOT, "src", "backend", "ir", "ir_expr.npk")
    src = open(path, encoding="utf-8").read()

    def body(name):
        m = re.search(r'\nfunc:%s = [^\n]*\{\n(.*?)\n\};\n' % re.escape(name), src, re.S)
        return m.group(1) if m else None

    fails = []
    mapping = body("expr_kind_rest_group")
    if mapping is None:
        return ["ir_expr.npk: `expr_kind_rest_group`, the rest dispatch's map "
                "(DEF-276), is not there -- the two-level dispatch has lost its table"]
    mapped = {}
    for k, g in re.findall(r'if \(k == ExprKind\.(\w+)\) \{ pass (\d+)i32; \}', mapping):
        if k in mapped:
            fails.append("expr_kind_rest_group maps %s twice (groups %d and %s)" % (k, mapped[k], g))
        mapped[k] = int(g)
    if not mapped:
        fails.append("expr_kind_rest_group has no `if (k == ExprKind.X) { pass Ni32; }` row -- "
                     "the map's spelling moved and this check reads nothing")
    groups = sorted(set(mapped.values()))
    for g in groups:
        b = body("emit_expr_kind_rest_%d" % g)
        if b is None:
            fails.append("expr_kind_rest_group sends kinds to group %d and `emit_expr_kind_rest_%d` "
                         "is not in ir_expr.npk" % (g, g))
            continue
        tested = re.findall(r'if \(n\.kind == ExprKind\.(\w+)\)', b)
        want = sorted(k for k, gg in mapped.items() if gg == g)
        if sorted(tested) != want:
            fails.append("emit_expr_kind_rest_%d tests %s where expr_kind_rest_group sends it %s -- "
                         "the two tables disagree (a kind in one and not the other dies as EMIT-002 "
                         "at the first program spelling it)" % (g, sorted(tested), want))
        if len(tested) != len(set(tested)):
            fails.append("emit_expr_kind_rest_%d tests a kind twice: %s"
                         % (g, sorted(k for k in set(tested) if tested.count(k) > 1)))
    for m in re.finditer(r'\nfunc:emit_expr_kind_rest_(\d+) ', src):
        if int(m.group(1)) not in groups:
            fails.append("`emit_expr_kind_rest_%s` is declared and expr_kind_rest_group sends no kind to it"
                         % m.group(1))
    return fails


def check_kinds_lowered_or_refused():
    """Every Expr/Stmt/Decl kind lowers, refuses by name, or is confessed."""
    kinds_path = os.path.join(ROOT, "src", "frontend", "ast_kind.npk")
    src = open(kinds_path, encoding="utf-8").read()
    declared = set()
    for enum in ("ExprKind", "StmtKind", "DeclKind"):
        m = re.search(r'pub enum:%s = \{(.*?)\};\n' % enum, src, re.S)
        declared.update(re.findall(r'(\w+)\s+=\s+\d+i32;', m.group(1)))
    declared -= {"ExprNone", "StmtNone", "DeclNone"}

    back = ""
    for p in glob.glob(os.path.join(ROOT, "src", "backend", "**", "*.npk"),
                       recursive=True):
        back += open(p, encoding="utf-8").read()

    fails = []
    for k in sorted(declared - set(KIND_STATUS)):
        fails.append("kind %s is not classified in KIND_STATUS -- say whether it "
                     "lowers, rungs, is inert, or is a confessed hole" % k)
    for k in sorted(set(KIND_STATUS) - declared):
        fails.append("KIND_STATUS row %s matches no declared kind -- a dead row "
                     "stops the table being read" % k)
    for k, status in sorted(KIND_STATUS.items()):
        if k not in declared:
            continue
        mentioned = ("Kind.%s" % k) in back
        if status in ("lowered", "rung") and not mentioned:
            fails.append("%s is claimed %s but src/backend/ never names it -- the "
                         "kind falls to the fail-closed default and dies as an "
                         "internal defect instead of its honest answer"
                         % (k, status))
        if status.startswith("hole:") and mentioned:
            fails.append("%s is confessed as a hole but the backend now names it "
                         "-- the hole closed; reclassify it" % k)
    for name, what in sorted(BACKEND_CARRIER_READS.items()):
        if name not in back:
            fails.append("src/backend/ no longer reads `%s` (%s) -- LIVE-1's "
                         "class reopens the moment a carrier goes unread"
                         % (name, what))
    return fails


def check_decisions_current():
    """Candidates for stale decision-log entries -- REPORTED, never failing.

    The audit's Theme F: a SETTLED heading whose blocks/settle-by clause names a
    finished cycle, an OPEN heading whose scheduled cycle is long done, a
    supersession with no back-reference. This lint cannot judge prose, so it
    reports candidates for a human pass (the 0.9.8 doc-sync drains the first
    run's list) -- the posture of a spell-checker, not a type checker.
    """
    path = os.path.join(ROOT, "meta", "specs", "DECISIONS.md")
    text = open(path, encoding="utf-8").read()
    done = set()
    for d in glob.glob(os.path.join(ROOT, "meta", "roadmap", "done", "*")):
        base = os.path.basename(d)
        if re.match(r"^\d+\.\d+$", base):
            done.add(base)

    sections = re.split(r"^## (?=D-\d+)", text, flags=re.M)
    heads = re.findall(r"^## (D-\d+)[^\n]*?\*\*([A-Z]+)", text, flags=re.M)
    report = []
    bynum = {}
    for sec in sections[1:]:
        # A heading may carry no status marker at all (D-114 does not) -- scan
        # it anyway; the cycle/phase rules do not depend on the marker.
        m = re.match(r"(D-\d+)", sec)
        if not m:
            continue
        num = m.group(1)
        sm = re.match(r"D-\d+[^\n]*?\*\*([A-Z]+)", sec)
        status = sm.group(1) if sm else "UNMARKED"
        bynum[num] = sec
        cycles = set(re.findall(r"\b(\d+\.\d+)(?:\.\d+)?\b", sec))
        stale_cycles = sorted(c for c in cycles if c in done)
        if status == "OPEN" and stale_cycles:
            report.append("%s is OPEN but cites finished cycle(s) %s -- it may "
                          "have landed" % (num, ", ".join(stale_cycles)))
        if status == "SETTLED":
            for c in sorted(cycles & done):
                if re.search(r"(settle before|blocks?)\s+(cycle\s+)?%s\b"
                             % re.escape(c), sec, re.I):
                    report.append("%s says 'settle before/blocks %s', a finished "
                                  "cycle -- the clause is stale" % (num, c))
        if re.search(r"settled? before Phase B", sec, re.I):
            report.append("%s says 'settle before Phase B', which is underway -- "
                          "annotate or resolve" % num)
    for num, sec in bynum.items():
        for target in re.findall(r"[Ss]upersedes (?:the [\w-]+ (?:half|part) of )?(D-\d+)", sec):
            if target in bynum and num not in bynum[target]:
                report.append("%s supersedes %s, but %s carries no back-reference "
                              "-- a targeted reader of %s builds the dead design"
                              % (num, target, target, target))
    return report


def check_codes_tested():
    """Every code a rule can emit is asserted by some test, or is on the list."""
    codes = {}
    # THE WHOLE COMPILER, not just the frontend. The glob said `src/frontend` when
    # the frontend was all there was; a backend code added under `src/backend`
    # would have been invisible to this check on the day it was written, which is
    # the day it needs to be visible.
    for p in glob.glob(os.path.join(ROOT, "src", "**", "*.npk"), recursive=True):
        with open(p, encoding="utf-8") as fh:
            for m in CODE_DECL_RE.finditer(fh.read()):
                codes[m.group(2)] = m.group(1)

    # A test asserts a code either as `expect-error: CODE`, or -- in the frontend
    # unit tests, which check in-process -- by naming the constant.
    names = set(codes.values())
    asserted = set()
    asserted_by = {}   # a pinned code -> the test files asserting it, by path from ROOT
    for p in glob.glob(os.path.join(ROOT, "tests", "**", "*.npk"), recursive=True):
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        here = set(re.findall(r"expect-error:\s*([A-Z0-9\-]+)", text))
        here.update(re.findall(r"expect-note:\s*([A-Z0-9\-]+)", text))
        for name in re.findall(r"raw ([A-Z][A-Z0-9_]+)\(\)", text):
            if name in names:
                here.update(c for c, n in codes.items() if n == name)
        asserted.update(here)
        for code in PINNED_INTERNAL_CODES:
            if code in here:
                asserted_by.setdefault(code, set()).add(os.path.relpath(p, ROOT).replace(os.sep, "/"))

    fails = []
    for code, pins in sorted(PINNED_INTERNAL_CODES.items()):
        for rel in sorted(asserted_by.get(code, set()) - set(pins)):
            fails.append("%s asserts %s, which only the named pins of PINNED_INTERNAL_CODES may "
                         "assert -- an internal code asserted elsewhere is a test asserting that "
                         "the compiler is broken" % (rel, code))
        for rel in sorted(pins):
            if not os.path.exists(os.path.join(ROOT, rel)):
                fails.append("%s is pinned for %s and no longer exists" % (rel, code))
            elif rel not in asserted_by.get(code, set()):
                fails.append("%s is pinned for %s and no longer asserts it -- a pin that "
                             "outlives its assertion stops being read" % (rel, code))
        if code in UNTESTED_CODES:
            fails.append("%s is on UNTESTED_CODES and PINNED_INTERNAL_CODES at once -- its "
                         "pins' landing takes it off one list as it goes back on the other" % code)
        if code not in codes:
            fails.append("%s is on PINNED_INTERNAL_CODES and no longer exists" % code)
    for code in sorted(codes):
        if code not in asserted and code not in UNTESTED_CODES:
            fails.append("%s (%s) is emitted by the compiler and asserted by no test"
                         " -- a code with no case is a rule nobody has watched refuse"
                         " anything" % (code, codes[code]))
    for code in sorted(UNTESTED_CODES):
        if code in asserted:
            fails.append("%s has a test now, so it comes off UNTESTED_CODES -- an "
                         "allow-list that outlives its entries stops being read"
                         % code)
        elif code not in codes:
            fails.append("%s is on UNTESTED_CODES and no longer exists" % code)
    return fails


# --- the real FRONTEND, on real programs --------------------------------------

def build_tool(tmp, tools, source, name):
    """Compile a tool under `tools/` or `src/` and return its path.

    THE BUILDER IS THE COMMITTED SNAPSHOT (D-203/D-205, 1.4.6). This used to
    run the Python seed over the source and its transitive imports, which is
    why `group_for` existed: the seed has no module loader. The snapshot is a
    real compiler and resolves its own imports, so it gets the ENTRY file and
    nothing else.

    That is also what makes D-205's rule enforceable rather than aspirational.
    While the seed was the builder, `src/` had to stay inside subset 1 and the
    only thing holding it there was discipline. Now the constraint is
    mechanical: a construct the snapshot cannot compile fails here, in the
    first thing the harness does, naming the file.
    """
    if not tools:
        return None
    if not BUILDER or not os.path.exists(str(BUILDER)):
        return "no builder: %s" % BUILDER
    base = os.path.join(tmp, name)
    try:
        r = subprocess.run([BUILDER, source, "-o", base + ".ll"],
                           capture_output=True, timeout=900)
    except subprocess.TimeoutExpired:
        return "the snapshot did not terminate compiling %s" % source
    if r.returncode != 0:
        return "DIAG %s" % r.stderr.decode("utf-8", "replace").strip()[:400]
    with open(base + ".ll", encoding="utf-8", errors="replace") as fh:
        nu = check_no_undef(fh.read(), name + ".ll")
    if nu:
        return "UNDEF %s" % nu[0]
    r = subprocess.run(["llc"] + LLC_FLAGS + [
                        base + ".ll", "-o", base + ".o"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "LLC %s" % r.stderr.strip()[:160]
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base, base + ".o",
                        os.path.join(tmp, "npkrt.o")], capture_output=True, text=True)
    if r.returncode != 0:
        return "LINK %s" % r.stderr.strip()[:160]
    return base


def parse_findings(stderr):
    """`CODE path:line:col: message` lines -> (got, notes, derived).

    `got` and `notes` are `(code, line, col)` per finding (a note is its own
    channel, D-237); `derived` lists every finding whose path is a
    `<derived-N>` synthetic file -- a line nobody wrote (D-259), which fails
    the unit that produced it. Factored out of `check_module_rejection` at
    1.5.2b step 4 so the self-check can hand it a canned line in both
    directions.

    KEYED ON POSITION, NOT ON TOKEN COUNT. This accepted a line only when it
    split into exactly two tokens -- `CODE path:line:col` -- so the day the
    message was appended (1.0.8) every line grew past two tokens, matched
    nothing, and every rejection test failed at once with "expected [CODE],
    got []", which reads like the checker broke rather than like the printer
    changed. The code is token 0, the span is token 1 (its trailing colon is
    the separator before the message), and everything after is the message,
    which expectations deliberately never assert -- codes are stable
    identifiers, wording stays free to improve.
    """
    got = []
    notes = []
    derived = []
    for line in stderr.splitlines():
        parts = line.split()
        into = got
        marked = False
        if parts and parts[0] == "note":
            parts = parts[1:]
            into = notes
            marked = True
        elif parts and parts[0] == "warning":
            parts = parts[1:]
            marked = True
        if not marked and len(parts) >= 3 and parts[1] == "<no" and parts[2] == "span>:":
            # A SPAN-LESS ERROR IS A FINDING (rulings l.50213 item 3, F850s). `CODE <no span>: …` is
            # what a report made at `span_none()` prints -- line 0, col 0, a position no source line
            # has (DEF-850's layout refusal under TYPE-018 is one). Until then it reached nobody: no
            # expectation could meet it, and an unexpected one passed the file. Now it is a finding at
            # 0:0, met by `expect-error-at: 0:0` and counted by D-332 with every other site. ERRORS
            # ONLY: a span-less note keeps its channel as before (DIAG-001's note stays out of `got`),
            # and a span-less warning is not read here.
            got.append((parts[0], 0, 0))
            continue
        if len(parts) >= 2 and ":" in parts[1]:
            # `CODE path:line:col` since 0.8.0 (`CODE line:col` before a module
            # graph made bare line numbers ambiguous across sixty files). The
            # span is the LAST two fields; everything before them is the path,
            # which expectations deliberately do not assert -- except that a
            # `<derived-` path is refused (D-259).
            span = parts[1].rstrip(":")
            pieces = span.rsplit(":", 2)
            if len(pieces) == 3:
                fpath, ln, cl = pieces
            else:
                fpath = ""
                ln, _, cl = span.partition(":")
            try:
                into.append((parts[0], int(ln), int(cl)))
            except ValueError:
                # A line whose second token is not `path:line:col` -- the
                # `<unknown file>` fallback -- is not a positioned finding.
                # (`CODE <no span>: …` is read above, as a finding at 0:0.)
                continue
            if fpath.startswith("<derived-"):
                derived.append("%s at `%s`" % (parts[0], span))
    return got, notes, derived


def check_module_rejection(binary, path, name, exp):
    """A whole program that must be refused BY THE LOADER, with these codes.

    Distinct from tests/rejection/, whose files parse cleanly and are refused
    LATER by the checker -- that is D-085's rule and the point of that suite. A
    file naming a module that does not exist never reaches a checker at all, and
    running both kinds through one tool would make the two sorts of "correctly
    refused" indistinguishable.
    """
    try:
        r = subprocess.run([binary, path] + list(exp.flags), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return ["%s: the frontend did not terminate" % name]
    if r.returncode == 3:
        return ["%s: the frontend TRAPPED -- a defect in the compiler, not in "
                "this file" % name]
    if r.returncode == 0:
        return ["%s: expected %s, but it resolved cleanly"
                % (name, [c for c, _, _ in exp.errors])]

    # `CODE path:line:col: message` (1.0.8), and `note CODE …` / `warning CODE …`
    # in front of it for those severities; an error is the unmarked case.
    #
    # NOTES ARE NOT FINDINGS AND ARE NOT ASSERTED. `NITPICK-MACRO-009` says where a
    # macro body was expanded; making every expansion-related rejection test list a
    # code about a LOCATION would be asserting the wrong thing, and a suite that
    # could not tell the two apart would have to.
    #
    # KEYED ON POSITION, NOT ON TOKEN COUNT. This accepted a line only when it
    # split into exactly two tokens -- `CODE path:line:col` -- so the day the
    # message was appended (1.0.8) every line grew past two tokens, matched
    # nothing, and every rejection test failed at once with "expected [CODE],
    # got []", which reads like the checker broke rather than like the printer
    # changed. The code is token 0, the span is token 1 (its trailing colon is
    # the separator before the message), and everything after is the message,
    # which expectations deliberately never assert -- codes are stable
    # identifiers, wording stays free to improve.
    # Diagnostics arrive on STDERR since 0.8.5 (D-141): stdout is the product
    # channel, and the report must survive a redirect of it.
    return match_findings(name, exp, r.stderr.decode("utf-8", "replace"))


def match_findings(name, exp, stderr_text):
    """The expectations against what a refusal reported (D-237, D-259): every
    expected code (at its line when one is named), every expected note, and
    NOTHING the expectations do not name. Shared by the module rejections and
    the verify stage's refusal of an unproven `prove` (1.5.4 step 4)."""
    got, notes, derived = parse_findings(stderr_text)

    fails = []
    # A LINE NOBODY WROTE FAILS THE UNIT (D-259, 1.5.2b step 4): a finding at
    # `<derived-1>:6:12` used to satisfy an `expect-error-at: 6:12` by
    # coincidence, since the path was never read. The compiler re-homes every
    # derived diagnostic to the derive's declaration; this is the belt that
    # says so on every run, and `selfcheck.py`'s `derived-path` case is the
    # proof it bites.
    for what in derived:
        fails.append("%s: reported %s -- a line nobody wrote (D-259: a derived "
                     "diagnostic is re-homed to the derive's declaration, and one "
                     "that was not is a compiler defect)" % (name, what))
    for code, line, col in exp.errors:
        hit = [g for g in got if g[0] == code]
        if not hit:
            fails.append("%s: expected %s, got %s"
                         % (name, code, sorted(set(g[0] for g in got))))
            continue
        if line is not None:
            if not any(g[1] == line and (col is None or g[2] == col) for g in hit):
                fails.append("%s: %s at %s, expected %d:%s"
                             % (name, code, [(g[1], g[2]) for g in hit], line,
                                col if col is not None else "*"))

    # A SPAN RULE THAT IS ONLY DESCRIBED IS A SPAN RULE NOTHING CHECKS. The note
    # that says where a macro body was expanded is asserted the same way a finding
    # is, and with a location -- because the location IS the content of the note.
    for code, line, col in exp.notes:
        hit = [g for g in notes if g[0] == code]
        if not hit:
            fails.append("%s: expected note %s, got %s"
                         % (name, code, sorted(set(g[0] for g in notes))))
            continue
        if line is not None:
            if not any(g[1] == line and (col is None or g[2] == col) for g in hit):
                fails.append("%s: note %s at %s, expected %d:%s"
                             % (name, code, [(g[1], g[2]) for g in hit], line,
                                col if col is not None else "*"))

    # EVERY REPORTED FINDING IS EXPECTED (D-237, 1.4.8b). The two loops above
    # ask whether each expectation was met; this asks the converse -- whether
    # anything was reported that no expectation names -- and the SET of codes
    # on the error channel (findings, with `warning` counted as one) must
    # EQUAL the set the expectations name. BUILD_REFERENCE §7.1 said so from
    # the day it was written and neither runner enforced it: the subset rule
    # carried from 0.8 to 1.4.8 let seventeen rejection files report a code
    # nobody asserted -- nine from one resolve_check defect, two expectations
    # still spelling a code 1.4.2 retired, two failsafes written before D-210,
    # and cascades the tests never named. Notes keep their own rule (an
    # unexpected note is not a finding: MACRO-009 says where a body was
    # expanded, and every expansion test would otherwise name a location).
    expected = set(c for c, _, _ in exp.errors)
    for code in sorted(set(g[0] for g in got)):
        if code not in expected:
            fails.append("%s: reported %s, which no expectation names -- an "
                         "unexpected diagnostic fails a test as surely as a "
                         "missing one (BUILD_REFERENCE §7.1, D-237)"
                         % (name, code))

    # EVERY SITE IS COUNTED (D-332; S-113, 1.6.1d step 1's sweep). A SET cannot
    # see a silent site: `aliasing.npk` expected a BORROW-013 case for a cycle
    # that no checker ever reported, because other sites in the file supplied
    # the code. So the number of sites a code is reported at must equal the
    # number of `expect-error` lines naming it -- a file already writes one line
    # per site, with its `expect-error-at`. A code reported and never named, or
    # named and never reported, is the rules above; this is the count between.
    want = {}
    for c, _, _ in exp.errors:
        want[c] = want.get(c, 0) + 1
    have = {}
    for g in got:
        have[g[0]] = have.get(g[0], 0) + 1
    for code in sorted(want):
        if code in have and have[code] != want[code]:
            fails.append("%s: %s reported at %d site(s), expected at %d -- every "
                         "site is counted, and a silent or an unnamed one fails "
                         "by name (D-332)" % (name, code, have[code], want[code]))
    return fails


def check_type_rejection(binary, path, name, exp):
    """A whole program that must be refused BY THE TYPE CHECKER, with these codes.

    Three rejection suites, three stages, and the split is the whole point:

      tests/modules/rejection/  refused by the LOADER -- never reaches a checker
      tests/types/rejection/    refused HERE -- it loads and resolves, and a type
                                rule says no
      (tests/rejection/         refused by the BACKEND at a rung that could not
                                lower it yet -- retired at 1.5.4 step 4, D-085's
                                last rung gone)

    Collapsing any two of them would make "correctly refused" mean less, because
    a file that stops early would satisfy a test written about a later stage.
    A file here that RESOLVES but does not TYPE-CHECK is the only thing this
    suite accepts as a pass.
    """
    return check_module_rejection(binary, path, name, exp)


def check_type_accept(binary, path, name):
    """A whole program the frontend must accept, with NO diagnostics at all.

    The counterweight to the three rejection suites. Those establish that a rule
    fires; this establishes that it fires only when it should, which no number of
    negative cases can show -- a checker that refused every program would pass
    every one of them.

    Any diagnostic is a failure, whatever its code: a program here is correct, so
    there is nothing for the frontend to say about it.
    """
    try:
        r = subprocess.run([binary, path] + list(read_expectations(path).flags), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return ["%s: the frontend did not terminate" % name]
    if r.returncode == 3:
        return ["%s: the frontend TRAPPED -- a defect in the compiler, not in "
                "this file" % name]
    if r.returncode == 0:
        return []
    got = sorted(set(line.split()[0]
                     for line in r.stderr.decode("utf-8", "replace").splitlines()
                     if line.split()))
    return ["%s: expected no diagnostics, got %s" % (name, got or r.returncode)]


# --- the real parser, on real files ------------------------------------------

PARSE_CHECK = os.path.join(ROOT, "tools", "parse_check.npk")
RESOLVE_CHECK = os.path.join(ROOT, "tools", "resolve_check.npk")
TYPE_CHECK = os.path.join(ROOT, "tools", "check.npk")


def check_parses(binary, path, name):
    """The real parser must accept this file with no diagnostics at all.

    The file is passed BY PATH rather than piped (0.3.0). That is not cosmetic:
    it means the compiler opens it, so this exercises `read_file`, `to_cstring`
    and the source manager on every run, and a span's `file` field is a real
    entry in that manager rather than a hardcoded zero.
    """
    try:
        r = subprocess.run([binary, path], capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return ["%s: the real parser did not terminate" % name]
    if r.returncode == 2:
        return ["%s: parse_check could not read the file: %s"
                % (name, r.stderr.decode("utf-8", "replace").strip())]
    if r.returncode == 3:
        return ["%s: the real parser TRAPPED -- a defect in the compiler, not in "
                "this file" % name]
    if r.returncode != 0:
        got = r.stderr.decode("utf-8", "replace").strip().replace("\n", ", ")
        return ["%s: the REAL parser rejected it (%s) -- every file here must "
                "parse and be refused later, which is what D-085 says" % (name, got)]
    return []


# The COMPILER ITSELF: src/npkc.npk is npkc's entry (nitpick.toml [build]), and
# the harness builds and runs it the way a build system will -- IR on stdout,
# llc and ld.lld after.
EMIT_CHECK = os.path.join(ROOT, "src", "npkc.npk")


def undefined_symbols(obj):
    """Every symbol this object needs someone else to provide."""
    r = subprocess.run(["llvm-readelf", "-s", obj], capture_output=True, text=True)
    out = set()
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[6] == "UND" and parts[7]:
            out.add(parts[7])
    return out


def check_zero_dependency(obj, allow, name):
    """D-011, enforced mechanically: no object may need a symbol the project does
    not itself provide.

    LLVM emits calls behind the program's back -- `__divti3` for i128 division,
    `memcpy`/`memset` for large struct copies -- and each is a zero-dependency
    violation that would otherwise surface as a link error on whatever target
    first lacks the symbol. This check turns the rule into a named build failure
    at the object, with the symbol in the message. The allowlist is not a config
    file: it is parsed out of npkrt.ll's own defines, so a symbol is allowed
    exactly when the project's runtime provides it.
    """
    extra = undefined_symbols(obj) - allow
    if not extra:
        return []
    return ["%s: needs symbol(s) the project does not provide: %s -- a "
            "zero-dependency violation (D-011); either the emitter must stop "
            "producing the reference or npkrt.ll must define it as hand-written, "
            "verified IR" % (name, ", ".join(sorted(extra)))]


DEFINE_RE = re.compile(r"^\s*define[^@]*(@(?:\"[^\"]*\"|[\w.$-]+))\s*\(",
                       re.MULTILINE)
GLOBAL_RE = re.compile(r"^\s*(@(?:\"[^\"]*\"|[\w.$-]+))\s*=\s*(?!.*\bexternal\b)",
                       re.MULTILINE)


def check_symbols_unique(ll_text, name):
    """No symbol may be DEFINED twice in one emitted module.

    D-156 says a symbol collision "is caught at emit by the generalized collision
    check"; that forward reference pointed at a check retired at 1.0.1, so from
    1.0.1 until 1.0.5b nothing was looking. What it would have caught: a method's
    symbol did not name its impl, so two impls of one trait on different types
    both rendered `@"npk.<module>.<name>"` -- invalid LLVM for a program with
    nothing wrong with it.

    `llc` reports the redefinition too, and that is not a reason to skip this.
    llc says a name is defined twice; the invariant this states is the
    compiler's, in the compiler's terms, and it runs over the self-compile as
    well -- where a duplicate would otherwise surface as one line of llc output
    about a sixty-module artifact.
    """
    seen = {}
    dupes = []
    for pat in (DEFINE_RE, GLOBAL_RE):
        for m in pat.finditer(ll_text):
            sym = m.group(1)
            if sym in seen:
                dupes.append(sym)
            seen[sym] = True
    if not dupes:
        return []
    return ["%s: %s defined more than once in one module -- the emitter "
            "produced two definitions of one symbol, which is invalid LLVM and "
            "means two declarations rendered the same name (D-156)"
            % (name, ", ".join(sorted(set(dupes))))]


def check_allocas_hoisted(ll_text, name):
    """Every `alloca` is in its function's entry block (D-173, 1.0.9a).

    An `alloca` in a loop body allocates stack each iteration and reclaims none
    until return, so a walk that scales with the program overflows the stack --
    which is how the seed-built npkc came to segfault compiling `src/`. The fix
    hoists every alloca to the entry block; this pins it, so a later lowering
    that writes an alloca inline instead of through `irw_alloca`/`self.alloca`
    fails here rather than as a crash on a large input. The entry block is
    everything from `entry:` to the first terminator; an alloca after any
    branch, return, or later label is in a body block.
    """
    bad = []
    fn = None
    in_entry = False
    for raw_line in ll_text.splitlines():
        line = raw_line.strip()
        m = DEFINE_RE.search(raw_line)
        if m:
            fn = m.group(1)
            in_entry = False
            continue
        if fn is None:
            continue
        if line == "entry:":
            in_entry = True
            continue
        if line.endswith(":") and " " not in line:   # a basic-block label
            in_entry = False
            continue
        if line.startswith("br ") or line.startswith("ret ") or line == "unreachable":
            in_entry = False
            continue
        if re.match(r"%\S+ = alloca ", line) and not in_entry:
            bad.append("%s: `%s` in `%s` is not in the entry block -- an alloca "
                       "in a loop body overflows the stack over a large input; "
                       "route it through irw_alloca (D-173)"
                       % (name, line, fn))
    return bad


_UNDEF_RE = re.compile(r"(?<![A-Za-z0-9_.$%@\-])undef(?![A-Za-z0-9_.$\-])")
_POISON_RE = re.compile(r"(?<![A-Za-z0-9_.$%@\-])poison(?![A-Za-z0-9_.$\-])")


def _ir_code_part(line):
    """The line's CODE: up to its comment, with every string constant's
    contents blanked. A `;` starts a comment only outside a string constant
    (`c"…"`, where `;` is data and a quote is spelled `\22`), and the bytes
    inside one are data too -- the compiler's own emission carries the
    literal `"undef"` its source spells, as `c"undef\\00"`."""
    out = []
    in_str = False
    for ch in line:
        if ch == '"':
            in_str = not in_str
            out.append(ch)
        elif in_str:
            out.append(" ")
        elif ch == ";":
            break
        else:
            out.append(ch)
    return "".join(out)


def _ir_code_part_all(text):
    return "\n".join(_ir_code_part(l) for l in text.splitlines())


def _ir_symbol_part(line):
    """The line's code with its SYMBOL NAMES intact: the comment stripped and
    only a `c"…"` string constant's contents blanked. `_ir_code_part` blanks
    every quoted span, which is right for the `undef` ban and wrong for a
    count of a spelling INSIDE a D-156 symbol: `@"npk.m.f.body"` reaches it
    as `@"            "`, and the bypass belt (1.5.2 step 4) counted no
    `.body` use in any emission on its first full run -- five programs red
    for "0 bypass calls" while the hand count over the raw text held. The
    self-check's `bypass-*` cases are the pair that would have caught it. A
    quote inside either kind of span is spelled `\22`, so a raw `"` always
    toggles."""
    out = []
    in_q = False
    blank = False
    for i, ch in enumerate(line):
        if ch == '"':
            if not in_q:
                blank = i > 0 and line[i - 1] == "c"
            in_q = not in_q
            out.append(ch)
        elif in_q:
            out.append(" " if blank else ch)
        elif ch == ";":
            break
        else:
            out.append(ch)
    return "".join(out)


def _ir_symbol_part_all(text):
    return "\n".join(_ir_symbol_part(l) for l in text.splitlines())


_PRELUDE_DEFINE_RE = re.compile(r'^define\b[^@\n]*(@"npk\.prelude\.[^"\n]*")', re.M)
_DEFINE_SYM_RE = re.compile(r'^define\b[^@\n]*(@"[^"\n]+"|@[-A-Za-z0-9$._]+)', re.M)


def check_prelude_trimmed(ll_text, name):
    """Every prelude `define` is referenced somewhere else in the module
    (1.5.2d, D-262 section 1).

    The emitter brackets each non-generic prelude function and each prelude
    impl's vtable as an item and keeps an item only when the module's text
    references a symbol it defines, so a prelude define nobody names is the
    trim not running, or an emission path that bypassed its brackets. The
    count is over the whole text, quoted spans included: the symbols are
    D-156 names, quoted (the D-252 lesson -- the code-only text blanks them).
    """
    loose = []
    for m in _PRELUDE_DEFINE_RE.finditer(ll_text):
        sym = m.group(1)
        if ll_text.count(sym) < 2:
            loose.append(sym)
    if not loose:
        return []
    return ["%s: %d prelude define(s) referenced nowhere else in the module "
            "(first: %s) -- an unreferenced prelude item was emitted (D-262 "
            "section 1): the trim did not run, or an emission path bypassed its "
            "brackets" % (name, len(loose), loose[0])]


_SITE_LINES_RE = re.compile(r'^@npk\.site\.lines = internal constant \[(\d+) x i32\]', re.M)
_SITE_CALL_RE = re.compile(r'^\s*call void @npk_chain_(?:reset|push)\(i32 (\d+)\)', re.M)


def check_site_table_dense(ll_text, name):
    """The site table holds exactly the sites the module's text references
    (DEF-242, 1.6.1e landing 126).

    The writer renumbers the kept text's chain sites densely from 1 after the
    trim and writes the tables from that list alone, so the set of ids in
    `call void @npk_chain_reset(i32 N)` / `@npk_chain_push(i32 N)` lines must
    be exactly {1..n} where n+1 is the line table's length (row 0 is the
    runtime's reserved site). A row nobody references is the renumbering not
    running, or a writer of a chain call that spells the call another way; an
    id past the table is a reference the renumbering missed. A module with no
    table and no call passes (the floor, the shim).
    """
    m = _SITE_LINES_RE.search(ll_text)
    ids = set(int(x) for x in _SITE_CALL_RE.findall(ll_text))
    if m is None:
        if not ids:
            return []
        return ["%s: %d chain-site id(s) referenced and no site table emitted (DEF-242)" % (name, len(ids))]
    n = int(m.group(1)) - 1
    want = set(range(1, n + 1))
    if ids == want:
        return []
    spare = sorted(want - ids)
    past = sorted(ids - want)
    parts = []
    if spare:
        parts.append("%d table row(s) referenced by no chain call (first: %d)" % (len(spare), spare[0]))
    if past:
        parts.append("%d chain call(s) naming no table row (first: %d)" % (len(past), past[0]))
    return ["%s: the site table is not dense against the module's chain calls (DEF-242, landing 126): %s -- "
            "the renumbering did not run, or a writer spells a chain call another way" % (name, "; ".join(parts))]


def check_no_undef(ll_text, name):
    """No `undef` in any IR this project holds or emits (D-218.10, 1.5.0).

    r8's finding: `undef` breaks SMT refinement checking -- about 18% of the
    miscompiles Alive2 found were due to it alone -- and every `insertvalue`
    seed the emitter and the floor wrote was one. They are `zeroinitializer`
    now (a DEFINED seed: an audit slip reads a wrong zero, never a value the
    optimiser chooses per use), and this is the grep that keeps it so, over
    every emission the harness produces, the floor, its tests and the
    committed snapshot. Comments are stripped first, so prose may still say
    the word; `%undef` is a value's name and `@undef_x` a symbol's, not the
    token. `poison` is NOT banned -- LLVM's own value model uses it and 1.6
    may need `freeze` -- only counted by the stage line. The optimised leg's
    output is LLVM's text, not ours, and is the Alive2 leg's business (1.6)
    rather than this check's.
    """
    hits = 0
    first = None
    for lineno, line in enumerate(ll_text.splitlines(), 1):
        if "undef" not in line:
            continue
        code = _ir_code_part(line)
        for _ in _UNDEF_RE.finditer(code):
            hits += 1
            if first is None:
                first = (lineno, code.strip())
    if not hits:
        return []
    return ["%s: `undef` appears %d time(s) in the IR (first at line %d: `%s`) "
            "-- the emitter and the floor seed every aggregate with "
            "`zeroinitializer` (D-218.10); an `undef` is a value the optimiser "
            "may choose differently per use, which breaks the refinement "
            "checking the evidence campaign rests on"
            % (name, hits, first[0], first[1][:120])]


_GLOBL_RE = re.compile(r'module asm\s+"\s*\.globl\s+([A-Za-z_$.][A-Za-z0-9_$.]*)\s*"')


def runtime_exports(src):
    """The symbols the runtime OBJECT exports, read from the IR text: every
    non-`internal` `define`, and every `.globl` name the `module asm` block
    declares (`_start`, `npk_clone_raw` -- hand-written entry points no
    `define` scan can see). 1.5.2d step 2b, the library workbench's finding
    (OPEN_DECISIONS DEF-21): the allowlist was every define, `internal` ones
    included -- 57 names the object does not export, so a program naming one
    passed the scan and failed at the link, where D-206 wants the named
    refusal -- and missed the two `.globl` names, refusing a legal program.
    The object is the authority: 109 non-internal defines plus 2 `.globl`
    names are exactly its 111 GLOBAL symbols.
    """
    out = set()
    for m in re.finditer(r"^define\s+(internal\s+)?[^@\n]*@([A-Za-z_$.][A-Za-z0-9_$.]*)\(", src, re.M):
        if not m.group(1):
            out.add(m.group(2))
    for m in _GLOBL_RE.finditer(src):
        out.add(m.group(1))
    return out


def runtime_allowlist():
    """What a program's object may leave undefined: the runtime's EXPORTS
    (`runtime_exports`), plus `main` -- the one symbol the RUNTIME is allowed to
    need, because the program provides it."""
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        return runtime_exports(fh.read()) | {"main"}


def check_backend_rejection(binary, path, name, exp):
    """A program the COMPILER must refuse, with these codes at these positions.

    Until 0.7.7 this suite could only be run against the SEED's rungs, because
    the seed was the only backend. Since then `binary` is the real one, and this
    asks `check_module_rejection`'s question of its reports: every code at its
    line and column, and nothing unnamed. It does NOT ask which stage refused, so
    a refusal an earlier stage makes at the same position passes (`check_negative`).
    """
    return check_module_rejection(binary, path, name, exp)


def emit_and_object(binary, path, name, base, allow):
    """Compile `path` with the REAL backend to the object at `base`.o -- the half
    every module unit shares (1.5.1b step 3c): a program and a fixture link it
    next (`emit_and_link`), a NON-ROOT module compiled alone stops here (the
    `object` stage). `allow` is what the object may leave undefined.

    The seed is nowhere in this path: `emit_check` loads, checks and EMITS with
    the real compiler, and what runs is what `emit_program` wrote. Shared by the
    program sweep and the FIXTURES build (a helper binary a test spawns), so a
    fixture is held to every check a program is -- symbol uniqueness, hoisted
    allocas, the zero-dependency scan.
    """
    # THE TIMEOUT IS CALIBRATED FOR WHAT THIS NOW COMPILES (1.4.6). It was 30
    # seconds, which was generous for `tests/backend/programs/` -- standalone
    # programs that compile in about 40 ms. The switch pointed the conformance,
    # frontend and backend suites here too, and those `use` the compiler's own
    # modules: `tests/frontend/resolve.npk` takes 11.6 s on an idle machine,
    # which is comfortably inside 30 until the machine is not idle. 300 still
    # catches a hang and stops being a measurement of load.
    try:
        r = subprocess.run([binary, path], capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return ["%s: emit_check did not terminate" % name]
    if r.returncode == 3:
        return ["%s: the compiler TRAPPED -- a defect in it, not in this file"
                % name]
    if r.returncode != 0:
        got = r.stderr.decode("utf-8", "replace").strip().replace("\n", ", ")
        return ["%s: expected IR, got a refusal (%s)" % (name, got)]
    with open(base + ".ll", "wb") as fh:
        fh.write(r.stdout)
    ir_text = r.stdout.decode("utf-8", "replace")
    dupes = check_symbols_unique(ir_text, name)
    if dupes:
        return dupes
    hoist = check_allocas_hoisted(ir_text, name)
    if hoist:
        return hoist
    nu = check_no_undef(ir_text, name)
    if nu:
        return nu
    pt = check_prelude_trimmed(ir_text, name)
    if pt:
        return pt
    sd = check_site_table_dense(ir_text, name)
    if sd:
        return sd
    hd = check_module_header(ir_text, name)
    if hd:
        return hd
    r = subprocess.run(["llc"] + LLC_FLAGS + [
                        base + ".ll", "-o", base + ".o"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        first = next((l for l in r.stderr.splitlines() if "error" in l), r.stderr)
        return ["%s: llc rejected the REAL BACKEND's IR: %s"
                % (name, first.strip()[:160])]
    return check_zero_dependency(base + ".o", allow, name)


def emit_and_link(binary, path, name, base, tmp):
    """Compile `path` with the REAL backend and link it to the binary at `base`:
    `emit_and_object`, then the closed-world link against the runtime."""
    fails = emit_and_object(binary, path, name, base, runtime_allowlist())
    if fails:
        return fails
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base, base + ".o",
                        os.path.join(tmp, "npkrt.o")], capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: link failed: %s" % (name, r.stderr.strip()[:140])]
    return []


def check_emitted_program(binary, path, name, exp, tmp, fixture_map=None):
    if exp.bad:
        return ["%s: %s" % (name, exp.bad)]
    """A program COMPILED BY THIS COMPILER'S BACKEND, run, and its exit compared.

    A byte-pin proves the text is stable; only execution proves the text means
    what the source said. `// stress: N` runs it N times and requires the SAME
    answer every time -- the loop lives HERE, in the stage that actually runs
    these programs (its first home, `check_positive`, is the seed's path, which
    none of the concurrency programs ever took: the marker was silently dead
    for the whole real-backend suite until 1.1.13a). `// argv:` tokens resolve
    through the fixture map (built helper binaries) or pass verbatim.
    """
    base = os.path.join(tmp, "prog_" + os.path.basename(path).replace(".", "_"))
    fails = emit_and_link(binary, path, name, base, tmp)
    if fails:
        return fails
    run = [base]
    for tok in exp.argv:
        run.append((fixture_map or {}).get(tok, tok))
    seen = {}
    for _ in range(max(1, exp.stress)):
        try:
            got = subprocess.run(run, capture_output=True, timeout=10).returncode
        except subprocess.TimeoutExpired:
            return ["%s: timed out" % name]
        if got != exp.exit:
            seen[got] = seen.get(got, 0) + 1
    if seen:
        if exp.stress > 1:
            detail = ", ".join("%d x%d" % (rc, n) for rc, n in sorted(seen.items()))
            return ["%s: expected %d every run, got %s in %d runs -- a "
                    "schedule-dependent answer is a bug that passes most of "
                    "the time (compiled by the REAL backend)"
                    % (name, exp.exit, detail, exp.stress)]
        return ["%s: exited %d, expected %d (compiled by the REAL backend)"
                % (name, list(seen)[0], exp.exit)]
    return check_optimised_program(name, exp, base, tmp, run)


def check_optimised_program(name, exp, base, tmp, run):
    """The SAME program through `opt -O2` and `llc -O2`, same answer required.

    LLVM's optimiser once removed a load-bearing guarantee from the prototype
    compiler, and the workaround there -- disabling optimisation for the
    affected integer types -- is exactly the kind of silent semantic fork this
    project refuses. So the optimised pipeline is not trusted, it is TESTED:
    every real-backend program runs twice, and a program whose answer changes
    under -O2 is a program whose emitted IR leans on behaviour the optimiser
    is licensed to remove (1.3.8; poison-carrying flags, dead-store
    elimination around escaped locals, and vector widening are the known
    suspects). The zero-dependency scan runs on the optimised object too,
    because `opt` is licensed to MINT libcalls -- a vectorised loop becoming
    `memcpy` is a new undefined symbol the -O0 scan never saw.
    """
    if not shutil.which("opt"):
        return ["%s: `opt` is not on PATH -- the optimised-output check "
                "cannot run, and skipping it silently is how an optimiser "
                "defect ships (install LLVM's opt, CLAUDE.md lists the "
                "symlink set)" % name]
    r = subprocess.run(["opt"] + OPT_FLAGS + [base + ".ll", "-o", base + ".opt.ll"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        first = next((l for l in r.stderr.splitlines() if l.strip()), r.stderr)
        return ["%s: opt -O2 rejected the emitted IR: %s"
                % (name, first.strip()[:160])]
    r = subprocess.run(["llc"] + LLC_OPT_FLAGS + [base + ".opt.ll", "-o", base + ".opt.o"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        first = next((l for l in r.stderr.splitlines() if "error" in l), r.stderr)
        return ["%s: llc -O2 rejected the OPTIMISED IR: %s"
                % (name, first.strip()[:160])]
    fails = check_zero_dependency(base + ".opt.o", runtime_allowlist(),
                                  name + " (opt -O2)")
    if fails:
        return fails
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base + ".opt", base + ".opt.o",
                        os.path.join(tmp, "npkrt.o")], capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: optimised link failed: %s" % (name, r.stderr.strip()[:140])]
    orun = [base + ".opt"] + run[1:]
    seen = {}
    for _ in range(max(1, exp.stress)):
        try:
            got = subprocess.run(orun, capture_output=True, timeout=10).returncode
        except subprocess.TimeoutExpired:
            return ["%s: timed out under -O2 -- an optimised hang where -O0 "
                    "terminated is an optimiser interaction, not a flake" % name]
        if got != exp.exit:
            seen[got] = seen.get(got, 0) + 1
    if seen:
        if exp.stress > 1:
            detail = ", ".join("%d x%d" % (rc, n) for rc, n in sorted(seen.items()))
            return ["%s: expected %d every run under -O2, got %s in %d runs "
                    "(the -O0 build answered correctly -- the optimiser "
                    "changed the program)"
                    % (name, exp.exit, detail, exp.stress)]
        return ["%s: exited %d under -O2, expected %d (the -O0 build answered "
                "correctly -- the optimiser changed the program)"
                % (name, list(seen)[0], exp.exit)]
    return []


def first_difference(a, b):
    """Where two byte strings diverge, in the terms a reproducibility failure
    needs (D-204, 1.4.5): the offset, and enough context to recognise it.

    A diff of two 40 MB IR files is not evidence anybody reads. The offset plus
    the two bytes is what identifies the class -- a path fragment, a pointer
    printed as a value, a reordered symbol -- and the length difference is
    usually the giveaway when the divergence is structural rather than local.
    """
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    if i == n and len(a) == len(b):
        return "identical"
    lo = max(0, i - 40)
    ctx = a[lo:i].decode("utf-8", "replace").replace("\n", "\\n")
    ga = a[i:i + 30].decode("utf-8", "replace").replace("\n", "\\n")
    gb = b[i:i + 30].decode("utf-8", "replace").replace("\n", "\\n")
    return ("first differs at byte %d of %d/%d, after %r: %r vs %r"
            % (i, len(a), len(b), ctx, ga, gb))


# --- the toolchain pin, checked (D-204, 1.4.5) -------------------------------

_VER_RE = {
    # `llc --version` / `opt --version`: "Ubuntu LLVM version 20.1.8"
    "llc": re.compile(r"LLVM version\s+(\d+\.\d+\.\d+)"),
    "opt": re.compile(r"LLVM version\s+(\d+\.\d+\.\d+)"),
    # `ld.lld --version`: "Ubuntu LLD 20.1.8 (compatible with GNU linkers)"
    "ld.lld": re.compile(r"LLD\s+(\d+\.\d+\.\d+)"),
}


def check_toolchain_pin():
    """Every tool that touches the artifact is the pinned version (D-204).

    `llvm-config` is NOT used: it ships in a -dev package the build does not
    otherwise need, and asking a tool we already require for its own version is
    both fewer dependencies and a more honest question -- the version that
    matters is the one that will run, not the one a sibling binary reports.

    A patch release counts. R-4's finding is that pinning to a minor version is
    insufficient for strict byte-identity, so 20.1.2 and 20.1.3 are different
    toolchains and the run says so rather than producing output that cannot be
    reproduced. `opt` is optional-by-absence elsewhere (the -O2 leg says so
    loudly), so it is only checked when present.
    """
    if not LLVM_PIN:
        return ["nitpick.toml has no [toolchain] llvm pin -- D-204 makes the "
                "toolchain a build INPUT, and an unpinned input is not one"]
    fails = []
    for tool in ("llc", "opt", "ld.lld"):
        if not shutil.which(tool):
            if tool == "opt":
                continue      # the -O2 leg reports its own absence
            fails.append("%s is not on PATH" % tool)
            continue
        try:
            r = subprocess.run([tool, "--version"], capture_output=True,
                               text=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as e:
            fails.append("%s --version failed: %s" % (tool, e))
            continue
        m = _VER_RE[tool].search(r.stdout)
        if not m:
            fails.append("%s --version did not report a version this can read: "
                         "%r" % (tool, r.stdout.strip()[:120]))
            continue
        if m.group(1) != LLVM_PIN:
            fails.append("%s is %s but nitpick.toml pins %s -- the toolchain is "
                         "a BUILD INPUT (D-204), and a patch release is enough "
                         "to change instruction selection or section ordering. "
                         "Install the pinned version, or update the pin AND "
                         "regenerate every expected hash in the same change"
                         % (tool, m.group(1), LLVM_PIN))
    return fails


def check_datalayout_pin():
    """The pinned layout is what the pinned `opt` derives from the pinned triple
    (E-8, D-322 (5); 1.6.1 step 1).

    Every module of ours states `target datalayout` and `target triple` -- the
    emitter's two header lines, the floor's and the explorer shim's hand-written
    ones -- because an analyzer that reads a module as it is lays every
    aggregate out under the layout it states, and under LLVM's default when it
    states none (NIKOS did, at 1.6.0's gate: `{ i32, i64 }` at 12 bytes where
    the binary has 16). The two strings are pinned in `[toolchain]` and the
    layout is held HERE to what `opt -S` derives over a module stating only
    the triple: `opt` keeps a wrong layout line as written and `llc` accepts
    one in silence (measured at the step), so a stated line proves nothing
    about itself, and a stale string would optimise under one layout and link
    under another. `opt` is required here: nothing else derives the layout.
    """
    if not TRIPLE_PIN:
        return ["nitpick.toml has no [toolchain] triple pin -- every module of ours "
                "states the target it assumes (E-8, D-322 (5)), and an unpinned "
                "header is a stated string nothing checks"]
    if not DATALAYOUT_PIN:
        return ["nitpick.toml has no [toolchain] datalayout pin -- every module of "
                "ours states the layout it assumes (E-8, D-322 (5)), and an unpinned "
                "header is a stated string nothing checks"]
    opt = shutil.which("opt")
    if not opt:
        return ["opt is not on PATH -- the layout pin is held to what opt derives "
                "from the triple (D-322 (5)), and nothing else can derive it"]
    probe = 'target triple = "%s"\n' % TRIPLE_PIN
    try:
        r = subprocess.run([opt, "-S", "-"], input=probe, capture_output=True,
                           text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return ["opt -S over the triple probe failed: %s" % e]
    m = re.search(r'^target datalayout = "([^"]*)"$', r.stdout, re.M)
    if r.returncode != 0 or not m:
        return ["opt -S over a module stating only the pinned triple wrote no "
                "`target datalayout` line: %r" % (r.stderr or r.stdout).strip()[:160]]
    if m.group(1) != DATALAYOUT_PIN:
        return ["nitpick.toml pins the layout %s but opt derives %s from the triple "
                "%s -- the layout every module states must be the one the toolchain "
                "lays the binary out under (E-8, D-322 (5)); update the pin AND the "
                "emitter's, the floor's and the shim's header lines in the same "
                "change, with a snapshot refresh" % (DATALAYOUT_PIN, m.group(1), TRIPLE_PIN)]
    return []


_TARGET_LINE_RE = re.compile(r"^target .*$", re.M)


def check_module_header(ll_text, name):
    """Every module of ours states the pinned layout and triple, once each, in
    that order (E-8, D-322 (5); 1.6.1 step 1): the emitter's two header lines,
    and the floor's and the explorer shim's hand-written ones.

    The pin is held to `opt`'s derivation in `check_datalayout_pin`; this holds
    each module to the pin, so the emitter's constants, the floor's text and the
    manifest cannot drift apart in silence. A `target` line is one that BEGINS
    the line: a string constant sits on an `@` line and a comment on a `;` line.
    Asked of what the compiler under test emits, of the floor and of the shim --
    not of the snapshot's emissions (the tools, the runner self-check's cases),
    the rule every emitted-IR belt keeps (1.5.2d).
    """
    want = ['target datalayout = "%s"' % DATALAYOUT_PIN,
            'target triple = "%s"' % TRIPLE_PIN]
    got = _TARGET_LINE_RE.findall(ll_text)
    if got == want:
        return []
    shown = ("`" + "`, `".join(got) + "`") if got else "no `target` line"
    return ["%s: the module's header is not the pinned one -- expected `%s` and "
            "`%s` (nitpick.toml [toolchain]), got %s (E-8, D-322 (5): every module "
            "of ours states the layout it assumes, and the runners hold it to the "
            "pin)" % (name, want[0], want[1], shown)]


_Z3_FORBIDDEN = (("timeout=", "a wall-clock timeout"), ("-T:", "a wall-clock timeout"),
                 ("-t:", "a wall-clock timeout"), ("solver.timeout=", "a wall-clock timeout"),
                 ("parallel.enable=", "parallelism"), ("smt.threads=", "parallelism"))


def check_verify_pin():
    """The solver that will decide obligations is the pinned BUILD (D-218.1),
    and the profile it runs under is the deterministic one (D-218.2).

    `check_toolchain_pin`'s shape, one step further: z3's version string
    cannot tell two builds of one tag apart, so the binary `z3` resolves to
    on PATH is hashed as well -- a verdict is a function of (obligation,
    solver build, budget), and the build is the pin. The options list is
    refused when it carries a wall-clock knob (`timeout=`, `-T:`, `-t:`,
    `solver.timeout=`), a parallelism knob (`sat.threads=` other than 1,
    `smt.threads=`, `parallel.enable=`), or no `rlimit=` budget: the two
    "disabled" rows of the profile are refusals, not memories. Nothing is
    checked when the manifest declares no z3 verification (`z3 = false`).
    """
    if not Z3_ENABLED:
        return []
    fails = []
    if not Z3_VERSION:
        return ["nitpick.toml has no [verify] z3-version pin -- the solver is a "
                "build INPUT (D-218.1), and an unpinned input is not one"]
    if not Z3_SHA:
        return ["nitpick.toml has no [verify] z3-sha256 pin -- a version string "
                "cannot tell two builds apart (D-218.1)"]
    has_rlimit = False
    for o in Z3_OPTIONS:
        if o.startswith("rlimit="):
            has_rlimit = True
        why = None
        for prefix, what in _Z3_FORBIDDEN:
            if o.startswith(prefix):
                why = what
        if o.startswith("sat.threads=") and o != "sat.threads=1":
            why = "parallelism"
        if why:
            fails.append("nitpick.toml: [verify] z3-options carries `%s`, which is %s "
                         "-- the determinism profile (D-218.2) admits fixed seeds and "
                         "`rlimit` only; a verdict that depends on the clock or on a "
                         "thread schedule differs between machines" % (o, why))
    if not has_rlimit:
        fails.append("nitpick.toml: [verify] z3-options has no `rlimit=` entry -- the "
                     "determinism profile's SOLE budget is missing (D-218.2)")
    if fails:
        return fails
    z3 = shutil.which("z3")
    if not z3:
        return ["z3 is not on PATH -- the solver is a build input (D-218.1), and a "
                "verify without it is not a verify"]
    try:
        r = subprocess.run([z3, "-version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return ["z3 -version failed: %s" % e]
    m = re.search(r"Z3 version\s+(\d+\.\d+\.\d+)", r.stdout)
    if not m:
        return ["z3 -version did not report a version this can read: %r"
                % r.stdout.strip()[:120]]
    if m.group(1) != Z3_VERSION:
        return ["z3 is %s but nitpick.toml pins %s -- the solver is a BUILD INPUT "
                "(D-218.1); install the pinned release, or update the pin AND "
                "re-record nitpick.obligations in the same change"
                % (m.group(1), Z3_VERSION)]
    import hashlib
    with open(z3, "rb") as fh:
        got = hashlib.sha256(fh.read()).hexdigest()
    if got != Z3_SHA:
        return ["z3's sha256 is %s but nitpick.toml pins %s -- a different BUILD of "
                "the solver (D-218.1): a verdict is a function of the build, so the "
                "pin moves only with a re-recorded nitpick.obligations" % (got, Z3_SHA)]
    return []


# --- driver ------------------------------------------------------------------

# THE STAGES A `[[test]]` ENTRY MAY NAME (D-238, 1.4.8b): the tool that judges
# the suite and what it must say. `compile` is the default and the only stage
# with a `kind`. Both runners carry this list and refuse anything outside it.
STAGES = ("compile", "parse", "resolve", "check", "accept", "object", "fixture",
          "program", "runtime", "verify", "cost", "explore")
TEST_KEYS = ("name", "stage", "kind", "path", "paths", "recursive")


NOFILE_DEFAULT = 1024      # the Linux default; what the manifest means when silent
NOFILE_MIN, NOFILE_MAX = 64, 1048576


def load_nofile_ceiling():
    """`[limits] nofile` (1.5.1b step 5): the soft RLIMIT_NOFILE this runner and
    everything it spawns stand under. A program's descriptor-exhaustion proof
    -- open a few thousand times and expect the leak to surface as EMFILE --
    means something only under a soft limit near the Linux default of 1024; a
    session that sets 1,048,576 let every such proof in this suite pass
    against a build that leaked, from 1.2.3 to 1.5.1b. One number, read by
    both runners from the one table (D-238's shape). Returns (n, problem)."""
    lim = MANIFEST.get("limits")
    if lim is None:
        return NOFILE_DEFAULT, None
    if not isinstance(lim, dict):
        return None, "nitpick.toml: [limits] is not a table"
    for k in lim:
        if k != "nofile":
            return None, ("nitpick.toml: [limits] `%s` is not a key this "
                          "manifest schema has (D-077)" % k)
    n = lim.get("nofile", NOFILE_DEFAULT)
    if isinstance(n, bool) or not isinstance(n, int):
        return None, "nitpick.toml: [limits] nofile is not an integer"
    if n < NOFILE_MIN or n > NOFILE_MAX:
        return None, ("nitpick.toml: [limits] nofile must be between %d and %d "
                      "-- below %d the runner cannot hold its own capture "
                      "pipes, above %d no default hard limit can honour it"
                      % (NOFILE_MIN, NOFILE_MAX, NOFILE_MIN, NOFILE_MAX))
    return n, None


def apply_nofile_ceiling(n):
    """Lower THIS process's soft RLIMIT_NOFILE to `n`; every child inherits
    it across fork and exec. A hard limit below `n` cannot be raised from
    here and is refused by name. Returns the one sentence to print, or None."""
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard != resource.RLIM_INFINITY and hard < n:
        return ("the hard RLIMIT_NOFILE of this session (%d) is below "
                "nitpick.toml's [limits] nofile of %d -- a runner cannot raise "
                "a hard limit; raise the session's or lower the manifest's"
                % (hard, n))
    resource.setrlimit(resource.RLIMIT_NOFILE, (n, hard))
    return None


def load_targets():
    """Every `[[test]]` entry, validated and normalised (D-238, 1.4.8b).

    ONE read of the manifest, at import (D-204, 1.4.5): the toolchain pin
    needs it before any test runs, and two readers of one file is two chances
    to disagree about it. EVERY suite either runner runs is declared here -- a
    manifest that declared four of fourteen suites was a document a reader
    could not trust to say what ran (the stale-document shape D-204 refused
    for flags) -- so an entry the runner cannot honour is refused BY NAME
    before anything runs, never skipped: a stage this runner does not know, a
    `kind` on a stage that has none, a compile entry with no kind, no
    `paths`/`path` (or both), a `recursive` that is not a boolean, a key the
    schema lacks. Returns (targets, problem); `problem` is the one sentence to
    print before exiting 2. Paths come back absolute."""
    out = []
    for i, t in enumerate(MANIFEST.get("test", [])):
        where = "nitpick.toml [[test]] #%d" % (i + 1)
        if not isinstance(t, dict):
            return None, "%s is not a table" % where
        name = t.get("name")
        if not isinstance(name, str) or not name:
            return None, "%s needs a `name` (a string)" % where
        where += " (`%s`)" % name
        for k in t:
            if k not in TEST_KEYS:
                return None, ("%s: `%s` is not a key a [[test]] entry has; the "
                              "keys are name, stage, kind, paths (or path), "
                              "recursive (BUILD_REFERENCE §7.1, D-238)"
                              % (where, k))
        stage = t.get("stage", "compile")
        if stage not in STAGES:
            return None, ("%s: stage `%s` is not one this runner knows -- the "
                          "stages are %s (D-238); a stage the runner cannot "
                          "judge is refused, not skipped"
                          % (where, stage, ", ".join(STAGES)))
        kind = t.get("kind")
        if stage == "compile":
            if kind not in KINDS:
                return None, ("%s: a compile-stage target needs `kind` "
                              "positive, negative or diagnostic" % where)
        elif kind is not None:
            return None, ("%s: `kind` belongs to the compile stage only; stage "
                          "`%s` judges every file one way" % (where, stage))
        if "paths" in t and "path" in t:
            return None, "%s: `paths` or `path`, not both" % where
        if "paths" in t:
            paths = t["paths"]
            if (not isinstance(paths, list) or not paths
                    or not all(isinstance(q, str) and q for q in paths)):
                return None, ("%s: `paths` must be a non-empty array of "
                              "strings" % where)
        elif "path" in t:
            if not isinstance(t["path"], str) or not t["path"]:
                return None, "%s: `path` must be a string" % where
            paths = [t["path"]]
        else:
            return None, ("%s needs `paths` (or its one-element shorthand "
                          "`path`)" % where)
        recursive = t.get("recursive", False)
        if not isinstance(recursive, bool):
            return None, "%s: `recursive` must be true or false" % where
        out.append({"name": name, "stage": stage, "kind": kind,
                    "paths": [os.path.join(ROOT, q) for q in paths],
                    "recursive": recursive})
    return out, None


def files_of(t, suffix=".npk"):
    """Every file with `suffix` under the entry's paths, EACH ONCE, in manifest
    path order and sorted within a path -- `glob` per path, `**` when the
    entry says `recursive`. The hardcoded sweeps concatenated their lists, so
    the grammar sweep parsed six files twice; a table sweeps a file once."""
    seen = set()
    out = []
    for d in t["paths"]:
        if t["recursive"]:
            found = glob.glob(os.path.join(d, "**", "*" + suffix), recursive=True)
        else:
            found = glob.glob(os.path.join(d, "*" + suffix))
        for p in sorted(found):
            ap = os.path.abspath(p)
            if ap not in seen:
                seen.add(ap)
                out.append(p)
    return out


class Session:
    """What one run carries between stages: the temp dir and tool availability,
    the tools built so far (once each, kept), the fixture map the `fixture`
    stage fills and the `program` stage reads, the counts and the failures."""
    def __init__(self, tmp, tools):
        self.tmp = tmp
        self.tools = tools
        self.built = {}
        self.fixture_map = {}
        self.total = 0
        self.available = 0
        self.failures = []


TOOL_SOURCES = {"parse_check": os.path.join(ROOT, "tools", "parse_check.npk"),
                "resolve_check": os.path.join(ROOT, "tools", "resolve_check.npk"),
                "check": os.path.join(ROOT, "tools", "check.npk")}


def tool_for(s, which):
    """The tool a stage judges with, built on first use and kept. A tool that
    did not build is one recorded failure and every stage that needs it
    skips; None also when llc/ld.lld are absent (nothing built, as today)."""
    if which not in s.built:
        made = build_tool(s.tmp, s.tools, TOOL_SOURCES[which], which)
        if made is None:
            s.built[which] = None
        elif isinstance(made, str) and not os.path.exists(made):
            s.failures.append("tools/%s.npk did not build: %s" % (which, made))
            s.built[which] = None
        else:
            s.built[which] = made
    return s.built[which]


# --- the stages (D-238): one function per stage, the entry decides the files ----

def stage_compile(t, s, only):
    """The compiler under test over every standalone file, held to the entry's
    kind. A file some other file in the suite imports is a fixture and is not
    run. `--only` narrows here and nowhere else; the counts are these."""
    kind = t["kind"]
    paths = files_of(t)
    skip = imported_by_others(paths)
    run_paths = [p for p in paths if os.path.abspath(p) not in skip]
    s.available += len(run_paths)
    if only:
        run_paths = [p for p in run_paths
                     if any(sub in os.path.relpath(p, ROOT) for sub in only)]
        if not run_paths:
            return
    for p in run_paths:
        s.total += 1
        name = os.path.relpath(p, ROOT)
        exp = read_expectations(p)
        s.failures += record_verdict(t["name"], name,
                                     KINDS[kind](name, p, exp, s.tmp, s.tools))
    print("  %-11s %2d %s test(s)" % (t["name"], len(run_paths), kind))


def stage_parse(t, s):
    """Every source under the entry's paths through the REAL parser, accepted
    with no diagnostic.

    A rejection test the real parser cannot read is not testing D-085's rule.
    tests/grammar/ is never compiled and never run -- it exists only to be
    parsed, which is what lets it use the whole language. The prelude and the
    compiler's own source are here too, and the latter is the file set that
    matters most: when the sweep first reached it (0.7.3), 22 OF 62 FILES WERE
    REJECTED AND FIVE CRASHED THE PARSER -- a qualifier never learned on a
    field, `dn`/`bn`/`cn`/`tt` used as names when the grammar made them
    numeric literals, an out-of-bounds read in `ralloc` past about 511
    declarations -- and every one was invisible for as long as nobody asked.
    Stage 1 must parse these files to build stage 2, so a source the real
    parser cannot read is a source that never self-hosts. `npkg/` is source
    the parser must read for the same reason (1.4.8)."""
    pc = tool_for(s, "parse_check")
    if not pc:
        return
    n = 0
    for p in files_of(t):
        name = os.path.relpath(p, ROOT)
        s.failures += record_verdict(t["name"], name, check_parses(pc, p, name))
        n += 1
    print("  %-11s %2d real-parser check(s)" % (t["name"], n))


def stray_expectation_lines(text):
    """The lines that spell `expect-error` AFTER CODE (1.5.8b step 4): the
    expectation reader takes a `//` comment that is the whole line, so these
    parse as nothing. A leading-comment mention -- a fixture's prose saying it
    has no expect-error -- is not one. `selfcheck.py` holds the pair
    (`stray-expectation`, `stray-expectation-control`); npkg's twin is
    `stray_expectations` in `npkg/suites.npk`."""
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        if "expect-error" in line and not line.strip().startswith("//"):
            out.append(i)
    return out


def stage_rejection(t, s, which):
    """Whole programs that must be refused with EXACTLY the expected codes by
    the tool the stage names: `resolve` is the LOADER (tools/resolve_check),
    `check` is the whole frontend (tools/check -- the type checker, an
    analysis, expansion, derive, whichever the suite's directory says). The
    split is the point (see `check_type_rejection`): a file that stops earlier
    would satisfy a test written about a later stage. A file with no
    `expect-error:` is a fixture another one imports, not a test."""
    tool = tool_for(s, which)
    if not tool:
        return
    judge = check_module_rejection if which == "resolve_check" else check_type_rejection
    n = 0
    for p in files_of(t):
        exp = read_expectations(p)
        if not exp.errors:
            # A FIXTURE HAS NO EXPECTATIONS; A MALFORMED ONE IS NOT A FIXTURE
            # (1.5.8b step 4's harness). The parser reads a `//` comment that
            # is the WHOLE line, so an expectation written after code on the
            # same line parses as nothing and the file is skipped in silence --
            # `wrap_kinds.npk` asserted sixteen refusals and ran zero of them,
            # and only `check_codes_tested` noticed, because its code was new.
            # A file that spells an expectation where the reader cannot see it
            # fails by name.
            with open(p, encoding="utf-8") as fh:
                stray = stray_expectation_lines(fh.read())
            if stray:
                s.failures += record_verdict(t["name"], os.path.relpath(p, ROOT), [
                    "%s: `expect-error` on line(s) %s is written after code, where the "
                    "expectation reader cannot see it -- every expectation is a `//` "
                    "comment of its own. The file has no parsed expectation and would be "
                    "skipped as a fixture" % (os.path.relpath(p, ROOT),
                                              ", ".join(str(x) for x in stray[:6]))])
            continue
        name = os.path.relpath(p, ROOT)
        s.failures += record_verdict(t["name"], name, judge(tool, p, name, exp))
        n += 1
    print("  %-11s %2d rejection test(s), refused by %s"
          % (t["name"], n, "the loader" if which == "resolve_check" else "the frontend"))


def stage_accept(t, s):
    """Whole programs the frontend must ACCEPT, in full silence. A rejection
    suite cannot tell a correct checker from one that refuses everything, and
    cycle 0.5's analyses fail closed by design, so over-refusal is the failure
    mode they are likeliest to have. One suite, not one per stage: silence has
    no stage."""
    tc = tool_for(s, "check")
    if not tc:
        return
    n = 0
    for p in files_of(t):
        name = os.path.relpath(p, ROOT)
        fails = check_type_accept(tc, p, name)
        # AND THE EMITTER MUST LOWER IT (1.5.8b step 7, after DEF-88): an
        # accepted file that dies in the emitter is a compiler defect by
        # construction (EMIT-002 says so), and this suite asked only the
        # frontend for a cycle -- `moves.npk`'s lending arm `(Variant(_))` sat
        # here refused on every compiler since it was written. One verdict per
        # file still: silence first, then the emission.
        if not fails:
            fails = emit_accept(COMPILER, p, name)
        s.failures += record_verdict(t["name"], name, fails)
        n += 1
    print("  %-11s %2d acceptance test(s), each also EMITTED by the compiler under test" % (t["name"], n))


def emit_accept(binary, path, name):
    """The compiler under test must EMIT an accepted file (1.5.8b step 7).

    The frontend's silence was the whole suite until DEF-88: an emitter
    refusal of an accepted program (`NITPICK-EMIT-002`, a defect in the
    compiler by its own message) had no stage that could see it. Measured on
    `c5ba885` with `tests/accept/moves.npk`: this function reports it; on the
    tree that fixed DEF-88 it reports nothing. The negative control is that
    history, not a planted case -- no construct the checker admits and the
    emitter refuses is known today, which is exactly what this leg holds."""
    try:
        r = subprocess.run([binary, path] + list(read_expectations(path).flags), capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return ["%s: the compiler did not terminate emitting an accepted file" % name]
    if r.returncode == 3:
        return ["%s: the compiler TRAPPED emitting an accepted file -- a defect in it, not in this file" % name]
    if r.returncode != 0:
        got = r.stderr.decode("utf-8", "replace").strip().replace("\n", ", ")
        return ["%s: the frontend accepted this file and the emitter refused it (%s) -- "
                "a compiler defect (DEF-88's class), never a fault in the file" % (name, got[:300])]
    return []


def stage_object(t, s):
    """A NON-ROOT MODULE COMPILED ALONE, to an object `llc` accepts (1.5.1b step
    3c, the workbench's O-N14): BUILD_REFERENCE §4.1's per-module object,
    measured on every run rather than documented. The unit has no `main` and
    no `failsafe`, so its IR must DECLARE `@npk_failsafe` -- every trap route
    calls it, and the prelude's resume scaffolding alone carries seven -- and
    its undefined symbols are the runtime's and that one handler, which the
    program root supplies. A comment-only module is a unit here on purpose:
    it is the smallest module that needs the declare."""
    objdir = os.path.join(s.tmp, "objects")
    os.makedirs(objdir, exist_ok=True)
    allow = runtime_allowlist() | {"npk_failsafe"}
    n = 0
    for p in files_of(t):
        name = os.path.relpath(p, ROOT)
        base = os.path.join(objdir, os.path.basename(p)[:-4])
        s.failures += record_verdict(t["name"], name,
                                     emit_and_object(COMPILER, p, name, base, allow))
        n += 1
    print("  %-11s %2d module object(s): non-root modules compiled alone, assembled by llc, needing only the runtime and `npk_failsafe`" % (t["name"], n))


def stage_fixture(t, s):
    """Helper binaries a test spawns (1.1.13a): every `.npk` here is built by
    the same real-backend pipeline as a program -- and held to the same checks
    -- but never run by the harness itself; a test names one in `// argv:` by
    its uppercased stem (MOCK_DRIVER) and receives the built binary's absolute
    path in its own argv (`Path` refuses relative paths by design). Built into
    .internal/ so the path is stable across runs. A `.c` here is a reference
    DRIVER (1.1.13c), built with the system C compiler: TEST TOOLING, never in
    the artifact -- the zero-dependency rule governs what ships, and a driver
    is outside the TCB by definition (D-149)."""
    fixdir = os.path.join(ROOT, ".internal", "fixtures")
    npks = files_of(t, ".npk")
    cs = files_of(t, ".c")
    if npks or cs:
        os.makedirs(fixdir, exist_ok=True)
    for p in npks:
        stem = os.path.basename(p)[:-4]
        fbase = os.path.join(fixdir, stem)
        fails = record_verdict(t["name"], os.path.relpath(p, ROOT),
                               emit_and_link(COMPILER, p, os.path.relpath(p, ROOT),
                                             fbase, s.tmp))
        if fails:
            s.failures += fails
            continue
        s.fixture_map[stem.upper()] = fbase
    for p in cs:
        stem = os.path.basename(p)[:-2]
        fbase = os.path.join(fixdir, stem)
        r = subprocess.run(["cc", "-O1", "-Wall", "-o", fbase, p],
                           capture_output=True, text=True)
        cfails = []
        if r.returncode != 0:
            cfails = ["%s: cc failed: %s"
                      % (os.path.relpath(p, ROOT), r.stderr.strip()[:160])]
        record_verdict(t["name"], os.path.relpath(p, ROOT), cfails)
        if cfails:
            s.failures += cfails
            continue
        s.fixture_map[stem.upper()] = fbase
    print("  %-11s %2d fixture(s) built, never run" % (t["name"], len(npks) + len(cs)))


def stage_program(t, s):
    """Whole programs COMPILED BY THE REAL BACKEND, linked against the runtime,
    RUN at -O0 and again through `opt -O2`. A byte-pin proves the text is
    stable; only execution proves the text means what the source said. The
    conformance suite is in this stage, which is the self-hosting goal
    sentence made a test. A file another one imports is a fixture (same_name_a/b,
    D-162, were the first multi-file programs). Fixtures named in `// argv:`
    resolve through the map the `fixture` stage filled -- so that entry runs
    first in the manifest."""
    paths = files_of(t)
    skip = imported_by_others(paths)
    n = 0
    for p in paths:
        if os.path.abspath(p) in skip:
            continue
        exp = read_expectations(p)
        name = os.path.relpath(p, ROOT)
        s.failures += record_verdict(t["name"], name,
                                     check_emitted_program(COMPILER, p, name, exp,
                                                           s.tmp, s.fixture_map))
        n += 1
    print("  %-11s %2d real-backend program(s)" % (t["name"], n))
    print("  %-11s every program re-run through opt -O2 + llc -O2, "
          "same exit required" % "opt-O2")


def stage_runtime(t, s):
    """Hand-written .ll drivers for runtime families with NO surface syntax
    (0.10.3; the frame allocator is the coroutine machinery's, not a
    program's). Each defines main + npk_failsafe, links against the same
    npkrt.o everything else does, runs, and asserts an exit code read from
    `expect-exit:` in its first 400 bytes -- the same execution standard the
    program suite holds."""
    n = 0
    for rp in files_of(t, ".ll"):
        rexp = 0
        with open(rp, encoding="utf-8") as fh:
            rtext = fh.read()
        rm = re.search(r"expect-exit:\s*(\d+)", rtext[:400])
        if rm:
            rexp = int(rm.group(1))
        rbase = os.path.join(s.tmp, "rt_" + os.path.basename(rp)[:-3])
        rname = os.path.relpath(rp, ROOT)
        nu = check_no_undef(rtext, rname)
        if nu:
            s.failures += record_verdict(t["name"], rname, nu)
            continue
        r = subprocess.run(["llc"] + LLC_FLAGS + [rp, "-o", rbase + ".o"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            s.failures += record_verdict(t["name"], rname,
                                         ["%s: llc failed: %s"
                                          % (rname, r.stderr.strip()[:120])])
            continue
        r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", rbase,
                            rbase + ".o", os.path.join(s.tmp, "npkrt.o")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            s.failures += record_verdict(t["name"], rname,
                                         ["%s: link failed: %s"
                                          % (rname, r.stderr.strip()[:120])])
            continue
        r = subprocess.run([rbase], capture_output=True)
        rfails = []
        if r.returncode != rexp:
            rfails = ["%s: exited %d, expected %d" % (rname, r.returncode, rexp)]
        s.failures += record_verdict(t["name"], rname, rfails)
        n += 1
    print("  %-11s %2d runtime-floor test(s)" % (t["name"], n))


# --- the verification leg (1.5.0, D-218; the plan is meta/roadmap/done/1.5/1.5.0.md) -----
#
# The compiler EMITS obligations (`--obligations DIR`: one SMT-LIB2 file per
# function instance, index.txt, rows.txt) and READS a manifest (`--elide`);
# the runner spawns z3 -- one fresh process per file under the profile the
# manifest pins (D-218.2/D-218.3) -- maps the answers to rows, renders the
# manifest (P-10, the one row shape `smt_manifest.npk` renders; npkg's file
# and this one are byte-compared by the parity stage) and drives the second
# run. Everything here is the Python twin of `npkg verify`.

Z3_KINDS = ("div-zero", "div-min", "overflow", "bounds", "cast-range", "exhaustive",
            "requires", "ensures", "invariant", "limit", "limit-subsume", "terminate",
            "stack-depth", "err-exit", "failsafe-post", "prove", "assert-static",
            "loop-step", "shift-range", "disjoint", "floor-spec", "floor-model")
# THE FLOOR'S KINDS (D-288, D-289; 1.5.6 step 3): produced by the floor writer
# from runtime/npkrt.spec and runtime/models/, never by the compiler; they ride
# runtime/npkrt.obligations and no other file, and a program kind never rides
# that one (`manifest_rows` refuses a misplaced row by name, as `man_parse` does).
FLOOR_KINDS = frozenset(("floor-spec", "floor-model"))
VERDICT_OF_ANSWER = {"unsat": "discharged", "sat": "open", "unknown": "budget"}
# THE KINDS WITH NO RUNTIME GUARD (D-218.7's `guard` column; `ok_has_guard`'s
# twin, 1.5.2 step 3): their rows read `none` in the elision column and their
# discharge emits nothing into the IR. Diffed against the catalogue's column
# by `check_obligation_kinds_agree`.
# `terminate` LEFT this set at 1.5.8c step 1 (D-304 (3): the catalogue's
# `terminate` gains a guard -- the loop head's `DecreasesViolated` check).
GUARDLESS_KINDS = frozenset(("exhaustive", "stack-depth",
                             "prove", "assert-static", "floor-spec", "floor-model"))
# THE ROLE OF A ROW (1.5.3 step 2, L-13; `smt_kinds.npk`'s ROLE_*): `guard`, a
# check in the row's own function, elided when discharged; `bypass`, a
# call-site row whose discharge (with every other bypass row of the call)
# lets the call name the callee's body; `held`, a call-site row whose guard is
# the callee's own entry and is never bypassed (a coroutine's state 0, a `dyn`
# call's vtable target) -- `retained` whatever the verdict (D-268); `conform`,
# an impl's contracts against its trait's -- no guard, `none` (L-6).
ROW_ROLES = ("guard", "bypass", "held", "conform")
# The trap each guarded kind keeps when retained (the runtime's identities).
TRAP_OF_KIND = {"div-zero": "-4097", "div-min": "-4098", "limit": "-4111",
                "requires": "-4112", "ensures": "-4113", "failsafe-post": "-4113",
                "invariant": "-4114", "loop-step": "-4101", "shift-range": "-4115",
                "err-exit": "-4100", "disjoint": "-4116",
                # 1.5.8b step 3 (K-9, K-12): the `IntOverflow` guard's rows.
                "overflow": "-4110",
                # 1.5.8b step 5: the `OutOfBounds` guard's rows (D-070) and the
                # `CastRange` guard's (D-306).
                "bounds": "-4099", "cast-range": "-4117",
                # 1.5.8c step 1 (D-304): the `DecreasesViolated` guard's rows -- a
                # loop's measure below zero or not smaller than last visit's.
                "terminate": "-4119"}
BYPASS_KINDS = frozenset(("limit-subsume", "requires"))
# The guarded kinds whose elision is ONE `llvm.assume` at the site (P-19, L-11).
# `overflow` and `cast-range` (1.5.8b step 3; K-10, K-11): each elides into one
# assume -- the second has since D-306, and this set lacked it, a gap in both
# runners' belts that no row exposed while cast-range produced none.
ASSUME_KINDS = frozenset(("div-zero", "div-min", "limit", "shift-range", "err-exit",
                          "overflow", "cast-range", "bounds",
                          # 1.5.8c step 1: a discharged loop's two compares (one for an
                          # unsigned measure) become one assume each.
                          "terminate"))


def hang_net(checks, budget):
    """THE SOLVER'S HANG NET (P-13; D-297, S-77): the seconds one z3 process
    over a file of `checks` rows may run, `budget` of them rows the manifest
    the run is held to records as `budget`. A `budget` row burns the whole
    rlimit BY DEFINITION (about 33 s on this machine), so a net sized as if
    every row cost ten seconds left `npk_small_free` (six such rows) at 81% of
    its bound -- a red run that is no verdict, on a machine a quarter slower.
    It stays a hang net: a solver killed at its net is a build failure by
    name, never a row, and no verdict can move with the bound."""
    return 120 + 10 * checks + 60 * budget


def budget_rows_of(committed):
    """The (hash, kind, symbol) keys a committed manifest (`manifest_rows`'s
    set) records as `budget`; None when there is no manifest to trust -- a
    `--record` run, a verify test, a planted self-check case -- and then every
    row of every file takes the larger bound (`file_budget`)."""
    if committed is None:
        return None
    return frozenset((h, k, sym) for (h, k, v, sym) in committed if v == "budget")


def file_budget(keys, budget):
    """How many of a file's encoded rows -- `keys`, their (hash, kind, symbol)
    -- the trusted manifest records as `budget`; every one of them when there
    is no manifest to trust (`budget` is None)."""
    if budget is None:
        return len(keys)
    return sum(1 for key in keys if key in budget)


def z3_verdicts(obl_dir, name, budget=None):
    """Every function file under the profile, one process each; the rows of
    rows.txt with their verdicts -- [(fno, k, kind, hash, verdict, sym, site,
    role, group, traps, tier, ctx)] (the four after `site` 1.5.3 step 2's, L-13; the tier 1.5.4b step 3's, D-281;
    the clause context 1.5.8b step 3's, DEF-81) -- or a failure. The verdict pass asks `(check-sat)` and nothing else (P-7):
    exactly N answer lines for N encoded rows, anything else fails the run by
    name. The wall-clock net (P-13) is a hang net and never a verdict: each
    file's is `hang_net(checks, B)`, B the file's rows `budget` -- the set
    `budget_rows_of` built from the manifest the run is held to, or None for
    the larger bound (D-297)."""
    z3 = shutil.which("z3")
    if not z3:
        return None, ["%s: z3 is not on PATH (the pin check should have said so)" % name]
    try:
        idx = [l.rstrip("\n").split("\t") for l in open(os.path.join(obl_dir, "index.txt"), encoding="utf-8") if l.strip()]
        rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(obl_dir, "rows.txt"), encoding="utf-8") if l.strip()]
    except OSError as e:
        return None, ["%s: the obligation directory is unreadable: %s" % (name, e)]
    verdict = {}
    for r in rows:
        if len(r) != 12:
            return None, ["%s: a rows.txt line is not `NNNN k kind hash encoded symbol space:site role group traps tier ctx` (%d fields)" % (name, len(r))]
        if r[7] not in ROW_ROLES:
            return None, ["%s: a rows.txt row names a role the runners do not know: %r" % (name, r[7])]
        if r[4] not in ("1", "0", "c", "d"):
            return None, ["%s: a rows.txt row's encoded field is not 1, 0, c or d: %r" % (name, r[4])]
    # THE INDEX'S FIVE FIELDS (D-305 (7), 1.5.8c step 4): the file's recursive
    # group (0 for none) and whether its function states a measure -- what the
    # `stack-depth` derivation below reads. A line of another shape fails by
    # name (DEF-75's rule, carried to the index).
    grp_of, meas_of = {}, {}
    for r in idx:
        if len(r) != 5:
            return None, ["%s: an index.txt line is not `NNNN symbol checks group measured` (%d fields)" % (name, len(r))]
        grp_of[r[0]] = r[3]
        meas_of[r[0]] = (r[4] == "1")
    for fno, sym, checks, _grp, _meas in idx:
        checks = int(checks)
        enc = [r for r in rows if r[0] == fno and r[4] == "1"]
        if len(enc) != checks:
            return None, ["%s: index.txt says %s has %d checks, rows.txt lists %d encoded rows" % (name, fno, checks, len(enc))]
        if checks == 0:
            continue
        net = hang_net(checks, file_budget([(r[3], r[2], r[5]) for r in enc], budget))
        try:
            r = subprocess.run([z3] + Z3_OPTIONS + ["-smt2", os.path.join(obl_dir, fno + ".smt2")],
                               capture_output=True, text=True, timeout=net)
        except subprocess.TimeoutExpired:
            return None, ["%s: z3 exceeded the wall-clock net of %d s on %s (%s) -- not a verdict: a "
                          "wedged solver is a build failure, never a `budget` row (P-13)" % (name, net, fno, sym)]
        ans = [l for l in r.stdout.splitlines() if l.strip()]
        bad = [l for l in ans if l not in VERDICT_OF_ANSWER]
        if bad:
            return None, ["%s: z3 said something other than a verdict on %s (%s): %r" % (name, fno, sym, bad[0][:160])]
        if len(ans) != checks:
            return None, ["%s: z3 answered %d times for the %d obligations of %s (%s)" % (name, len(ans), checks, fno, sym)]
        for row, a in zip(enc, ans):
            verdict[(fno, row[1])] = VERDICT_OF_ANSWER[a]
    # TIER 2 (D-281, 1.5.4b step 3): a row tier 1 could not decide (`budget`)
    # with a twin in `NNNN.t2.smt2` is asked once more there, under the same
    # profile; `unsat` discharges it and its tier reads `real`. A `sat` at
    # tier 1 is a countermodel in the real semantics and is never retried.
    tier2 = set()
    key_of = {(r[0], r[1]): (r[3], r[2], r[5]) for r in rows}
    t2path = os.path.join(obl_dir, "index.t2.txt")
    if os.path.exists(t2path):
        for line in open(t2path, encoding="utf-8"):
            if not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3:
                return None, ["%s: an index.t2.txt line is not `NNNN count k1,k2,...`" % name]
            fno, count, ks = parts[0], int(parts[1]), parts[2].split(",")
            if len(ks) != count:
                return None, ["%s: index.t2.txt lists %d ordinals for a count of %d (%s)" % (name, len(ks), count, fno)]
            if not any(verdict.get((fno, k)) == "budget" for k in ks):
                continue
            # the twin's net counts the twin's rows the manifest records
            # `budget` -- a row the twin discharged is recorded `real`
            # discharged and did not burn its budget there
            net = hang_net(count, file_budget([key_of[(fno, k)] for k in ks if (fno, k) in key_of], budget))
            try:
                r = subprocess.run([z3] + Z3_OPTIONS + ["-smt2", os.path.join(obl_dir, fno + ".t2.smt2")],
                                   capture_output=True, text=True, timeout=net)
            except subprocess.TimeoutExpired:
                return None, ["%s: z3 exceeded the wall-clock net of %d s on the tier-2 twin %s -- not a verdict (P-13)" % (name, net, fno)]
            ans = [l for l in r.stdout.splitlines() if l.strip()]
            bad = [l for l in ans if l not in VERDICT_OF_ANSWER]
            if bad:
                return None, ["%s: z3 said something other than a verdict on the tier-2 twin %s: %r" % (name, fno, bad[0][:160])]
            if len(ans) != count:
                return None, ["%s: z3 answered %d times for the %d tier-2 rows of %s" % (name, len(ans), count, fno)]
            for k, a in zip(ks, ans):
                if verdict.get((fno, k)) == "budget" and a == "unsat":
                    verdict[(fno, k)] = "discharged"
                    tier2.add((fno, k))
    # THE DERIVED ROWS (D-305 (7), 1.5.8c step 4): a `stack-depth` row (`d`)
    # is `discharged` when its file's function states a measure (TYPE-074 makes
    # that the whole group's) and every `terminate` row AT A CALL -- site space
    # 0, an expression; a loop's rows are statements' -- in every file of its
    # group is discharged, `open` otherwise. A call row left `unencoded` keeps
    # its check and leaves the depth unproven. `npkg verify`'s twin, byte for
    # byte.
    for r in rows:
        if r[4] != "d":
            continue
        g = grp_of.get(r[0], "0")
        ok = meas_of.get(r[0], False) and g != "0"
        if ok:
            for c in rows:
                if c[2] == "terminate" and c[6].startswith("0:") and grp_of.get(c[0]) == g:
                    if c[4] != "1" or verdict.get((c[0], c[1])) != "discharged":
                        ok = False
        verdict[(r[0], r[1])] = "discharged" if ok else "open"
    full = []
    # `c` IS A ROW THE FRONTEND DECIDED (1.5.4 step 4, L-20): no answer
    # consumed, verdict `checker`; `d` one the runners derived (above).
    # THE TIER (D-281, 1.5.4b step 3): the encoder's word for the cone's
    # theory, the eleventh field, carried into the manifest's column.
    # THE CLAUSE CONTEXT (DEF-81, 1.5.8b step 3): the twelfth field -- 0, or
    # the loop statement or return seam whose clause check holds the row's
    # guard.
    for fno, k, kind, h, encoded, sym, site, role, group, traps, tier, ctx in rows:
        v = verdict[(fno, k)] if encoded in ("1", "d") else ("checker" if encoded == "c" else "unencoded")
        full.append((fno, k, kind, h, v, sym, site, role, group, int(traps), "real" if (fno, k) in tier2 else tier, int(ctx)))
    return full, []


def manifest_text(full):
    """`nitpick.obligations` (P-10): the header with the pin and the profile,
    then one row per distinct (hash, kind, verdict, symbol), sorted by symbol
    then hash -- a total order carrying no position. Byte for byte what
    `smt_manifest.npk` renders."""
    lines = ["# nitpick.obligations v1",
             "# z3 %s sha256 %s" % (Z3_VERSION, Z3_SHA),
             "# options " + " ".join(Z3_OPTIONS)]
    for sym, h, kind, v, role, tier in sorted(set((f[5], f[3], f[2], f[4], f[7], f[10]) for f in full)):
        tier = "-" if v in ("unencoded", "checker") else tier
        lines.append("%s %s %s %s %s %s" % (h, kind, tier, v, elision_word(kind, v, role), sym))
    return "\n".join(lines) + "\n"


def elision_word(kind, verdict, role):
    """The manifest's elision column (P-10; 1.5.3 step 2): `none` for a
    guard-less kind or a conformance row, `retained` for a held call-site row
    whatever its verdict (D-268), else what the verdict did to the guard."""
    if kind in GUARDLESS_KINDS or role == "conform":
        return "none"
    if role == "held":
        return "retained"
    return "elided" if verdict == "discharged" else "retained"


def manifest_rows(text, floor=False):
    """The rows of a manifest text as a set of (hash, kind, verdict, symbol),
    or None with a reason when the text is not one this reader can read.
    `floor` says the text is runtime/npkrt.obligations, which carries the
    floor's kinds and no program kind (and nitpick.obligations the reverse)."""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines or lines[0] != "# nitpick.obligations v1":
        return None, "the first line is not `# nitpick.obligations v1`"
    out = set()
    for l in lines[1:]:
        if l.startswith("#"):
            continue
        parts = l.split(" ", 5)
        if len(parts) != 6:
            return None, "a row is not `<hash> <kind> <tier> <verdict> <elision> <symbol>`: %r" % l[:80]
        h, kind, tier, v, elision, sym = parts
        if kind not in Z3_KINDS:
            return None, "a row names a kind the catalogue does not: %r" % kind
        if (kind in FLOOR_KINDS) != floor:
            return None, ("a row of kind `%s` belongs to the other manifest (the floor's kinds ride "
                          "runtime/npkrt.obligations, the program's nitpick.obligations; 1.5.6)" % kind)
        out.add((h, kind, v, sym))
    return out, None


def manifest_diff(committed, run, name="nitpick.obligations"):
    """The three-way summary a mismatch prints (D-040's table, P-9). `name` is the
    committed file compared (1.5.8 step 1b: the floor leg's report called
    `runtime/npkrt.obligations` "nitpick.obligations")."""
    by_key = lambda s: {(h, k, sym): v for (h, k, v, sym) in s}
    c, r = by_key(committed), by_key(run)
    only_c = sorted(k for k in c if k not in r)
    only_r = sorted(k for k in r if k not in c)
    moved = sorted((k, c[k], r[k]) for k in c if k in r and c[k] != r[k])
    out = []
    for h, k, sym in only_c[:10]:
        out.append("  only in %s: %s %s %s" % (name, h[:16], k, sym))
    for h, k, sym in only_r[:10]:
        out.append("  only in this run:            %s %s %s" % (h[:16], k, sym))
    for (h, k, sym), a, b in moved[:10]:
        out.append("  verdict moved:               %s %s %s: recorded %s, this run %s" % (h[:16], k, sym, a, b))
    more = len(only_c) + len(only_r) + len(moved) - len(out)
    if more > 0:
        out.append("  ... and %d more" % more)
    return "\n".join(out)


def module_of(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\s*mod:(\w+);", line)
            if m:
                return m.group(1)
    return os.path.basename(path)[:-4]


def row_in_module(sym, mod):
    return sym == "@main" or sym == "@npk_failsafe" or sym.startswith('@"npk.%s.' % mod)


def _row_function_held(sym, defined):
    """Does the emission hold the function a manifest row names? Its symbol
    defined -- or, for an ASYNC function, its resume (`@"npk.resume.M.f"` is
    the define of `@"npk.M.f"`, D-177), or its checked entry's `.body` twin
    (D-252). r2's first harness run dropped every async row (two `limit_async`
    tests, "1 limit traps for 0 retained rows") for want of the first of these.
    """
    if sym in defined:
        return True
    if sym.startswith('@"npk.'):
        if ('@"npk.resume.' + sym[len('@"npk.'):]) in defined:
            return True
        if (sym[:-1] + '.body"') in defined:
            return True
    return False


def elided_ir_checks(full, ir_text, name):
    """The verified emission carries an `llvm.assume` per elided GUARD (a
    discharged row's traps) and a trap per retained site of each guarded kind -- the cross-check that
    makes the manifest an inventory of guards (P-12)."""
    fails = []
    # A ROW COUNTS ONLY FOR A FUNCTION THE EMISSION HOLDS (1.5.2d, D-262
    # section 1): the obligation walk covers every function of the module
    # graph, the prelude's included, and the trim drops a prelude function
    # nothing references together with its guards -- a discharged row of a
    # dropped function has no `llvm.assume` to hold and a retained one no trap,
    # by construction, not by omission. The define set is read from the text
    # before its quoted names are blanked.
    defined = set(_DEFINE_SYM_RE.findall(ir_text))
    full = [f for f in full if _row_function_held(f[5], defined)]
    # A GUARD INSIDE A CLAUSE CHECK EXISTS ONLY WHERE THE CHECK IS EMITTED
    # (DEF-81, 1.5.8b step 3): a row whose clause context is not 0 sits in the
    # check of the loop head or return seam that statement is -- the same
    # symbol's context-0 `guard` rows of kind `invariant` or `ensures` whose
    # group is that statement. When every one of them is discharged the check
    # is not emitted, and the guards inside it go with it: no trap, no assume,
    # no bypass call.
    check_elided = {}
    for f in full:
        if f[11] == 0 and f[7] == "guard" and f[2] in ("invariant", "ensures"):
            ck = (f[5], int(f[8]))
            check_elided[ck] = check_elided.get(ck, True) and f[4] == "discharged"
    full = [f for f in full if f[11] == 0 or not check_elided.get((f[5], f[11]), False)]
    # THE SYMBOL TEXT FIRST: the bypass belt below counts a spelling inside
    # QUOTED symbol names, which the code-only text blanks (its first full run
    # counted nothing for that reason).
    syms = _ir_symbol_part_all(ir_text)
    # CODE ONLY: the compiler's own emission carries these very spellings as
    # STRING CONSTANTS (its source writes them), and a constant is not a site.
    ir_text = _ir_code_part_all(ir_text)
    # ONE ASSUME PER ELIDED GUARD (P-19, L-11): a guard's rows share (symbol,
    # kind, clause context, group) -- one row for most guards, one per context
    # a loop head's check runs in (DEF-81) -- and the guard is elided only when
    # every one of them is discharged, its traps' branches becoming assumes: 1
    # for most, N-1 for an integer `.sum()`'s fold steps at one site (1.5.8b
    # step 3; until then this counted 1 a row, and no row carried more).
    assume_groups = {}
    for f in full:
        if f[2] in ASSUME_KINDS:
            ag = assume_groups.setdefault((f[5], f[2], f[11], f[8]), [True, 0])
            ag[0] = ag[0] and f[4] == "discharged"
            ag[1] = max(ag[1], f[9])
    disch = sum(ag[1] for ag in assume_groups.values() if ag[0])
    got = len(re.findall(r"call void @llvm\.assume\(", ir_text))
    if got != disch:
        fails.append("%s: the verified IR holds %d `llvm.assume` for %d elided guards (the discharged rows' traps)" % (name, got, disch))
    # THE COUNTED STEP'S GUARD (rulings l.40463; l.38258, D-068, D-305): a
    # counted loop's step is checked in a `ct.ovf` block of its own -- the
    # chain reset, one `npk_trap(i32 -4110)` (IntOverflow's identity, which a
    # `failsafe` arm reads, D-210), then `unreachable` -- and that guard has no
    # manifest row, so it is never elided (D-068: every check exists in every
    # build, and `--verify` decides only its elision; D-305's stack check is
    # rowless too). The emitter's own label counts it exactly: each `ct.ovf`
    # block holds one -4110 trap and ends `unreachable`, the `ct.ovf` blocks
    # equal the `ct.next` labels (one of each per counted head), and the -4110
    # traps below are the retained overflow rows' traps plus one per block.
    ct_trap = TRAP_OF_KIND["overflow"]
    ct_blocks, cur = [], None
    for line in ir_text.split("\n") + ["}"]:
        lab = re.match(r'^([A-Za-z$._][\w$.-]*|"[^"\n]*"):', line)
        if lab or line.startswith("}"):
            if cur is not None:
                ct_blocks.append(cur)
            cur = (lab.group(1), []) if lab and re.match(r"^ct\.ovf\d+$", lab.group(1)) else None
        elif cur is not None and line.strip():
            cur[1].append(line.strip())
    for lab, body in ct_blocks:
        held = sum(1 for l in body if re.search(r"@npk_trap\(i32 %s\)" % ct_trap, l))
        if held != 1 or body[-1:] != ["unreachable"]:
            fails.append("%s: the counted step's block `%s` holds %d %s traps and ends `%s` -- one trap, then `unreachable`"
                         % (name, lab, held, ct_trap, body[-1] if body else ""))
    ct_next = len(re.findall(r"^ct\.next\d+:", ir_text, re.M))
    if len(ct_blocks) != ct_next:
        fails.append("%s: the verified IR holds %d `ct.ovf` blocks for %d `ct.next` labels -- one of each per counted head"
                     % (name, len(ct_blocks), ct_next))
    # THE TRAPS BY GROUP (1.5.3 step 2, L-13): the rows one guard shares -- a
    # loop's entry, preservation and `continue` rows, a function's entry
    # `requires` row -- carry one group and one trap count; the guard stays,
    # with every trap it holds, while ANY row of the group is retained. A
    # `guard` row counts; a `bypass`, `held` or `conform` row keeps no trap of
    # its own function's (the guard it names is the callee's).
    groups = {}
    for f in full:
        if f[7] != "guard" or f[2] not in TRAP_OF_KIND:
            continue
        key = (f[5], TRAP_OF_KIND[f[2]], f[11], f[8])
        g = groups.setdefault(key, [False, 0])
        g[0] = g[0] or (f[4] != "discharged")
        g[1] = max(g[1], f[9])
    for code in sorted(set(TRAP_OF_KIND.values())):
        left = sum(g[1] for (sym, c, ctx, grp), g in groups.items() if c == code and g[0])
        traps = len(re.findall(r"@npk_trap\(i32 %s\)" % code, ir_text))
        step = len(ct_blocks) if code == ct_trap else 0
        if traps != left + step:
            kinds = "/".join(sorted(k for k, c in TRAP_OF_KIND.items() if c == code))
            fails.append("%s: the verified IR holds %d %s traps for %d retained (%s rows by group)%s" % (name, traps, code, left, kinds,
                         " and %d `ct.ovf` blocks (the counted step's rowless guard)" % step if step else ""))
    # THE BYPASS (D-252, 1.5.2 step 4; D-268): every `.body` symbol is its own
    # define, its checked entry's tail call, or the callee of a direct call --
    # and the direct calls equal the call sites whose EVERY bypass row
    # (`limit-subsume`, `requires`) is discharged.
    bodies = len(re.findall(r'@"[^"\n]*\.body"', syms))
    bcalls = len(re.findall(r'= call [^\n]*@"[^"\n]*\.body"\(', syms))
    btails = len(re.findall(r'= tail call [^\n]*@"[^"\n]*\.body"\(', syms))
    bdefs = len(re.findall(r'^define [^\n]*@"[^"\n]*\.body"\(', syms, re.M))
    if bodies != bcalls + btails + bdefs or btails != bdefs:
        fails.append("%s: a `.body` symbol appears where it may not (%d uses: %d calls, %d tail calls, %d defines)"
                     % (name, bodies, bcalls, btails, bdefs))
    sites = {}
    for f in full:
        if f[7] == "bypass" and f[2] in BYPASS_KINDS:
            sites[(f[5], f[11], f[8])] = sites.get((f[5], f[11], f[8]), True) and f[4] == "discharged"
    subs = sum(1 for ok in sites.values() if ok)
    if bcalls != subs:
        fails.append("%s: the verified IR holds %d bypass calls for %d call sites whose bypass rows are all discharged" % (name, bcalls, subs))
    return fails


def check_verify_program(path, name, exp, tmp):
    """One `verify` test (P-22): obligations emitted and decided, the counts
    over the test's module compared exactly, then the VERIFIED build emitted
    with this run's manifest, cross-checked, linked and run at -O0 and -O2."""
    if not exp.obligations and not exp.obligations_none:
        return ["%s: a verify test with no expect-obligation is a failing test" % name]
    base = os.path.join(tmp, "verify_" + os.path.basename(path).replace(".", "_"))
    obl = base + ".obl"
    # DEF-726: the first emission accepts a trailing slash on the absolute path.
    r = subprocess.run([COMPILER, path, "--obligations", obl + "/", "-o", base + ".plain.ll"],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return ["%s: expected IR, got a refusal (%s)" % (name, r.stderr.strip().replace("\n", ", ")[:300])]
    with open(base + ".plain.ll", "rb") as fh:
        plain = fh.read()
    r2 = subprocess.run([COMPILER, path], capture_output=True, timeout=300)
    if r2.stdout != plain:
        return ["%s: `--obligations` changed the emitted IR -- the walk must never touch the writer (P-3)" % name]
    fails = check_no_undef(plain.decode("utf-8", "replace"), name)
    if fails:
        return fails
    fails = check_prelude_trimmed(plain.decode("utf-8", "replace"), name)
    if fails:
        return fails
    fails = check_site_table_dense(plain.decode("utf-8", "replace"), name)
    if fails:
        return fails
    fails = check_module_header(plain.decode("utf-8", "replace"), name)
    if fails:
        return fails
    full, fails = z3_verdicts(obl, name)
    if fails:
        return fails
    mod = module_of(path)
    counts = {}
    for f in full:
        if row_in_module(f[5], mod):
            counts[(f[2], f[4])] = counts.get((f[2], f[4]), 0) + 1
    want = {(k, v): n for k, v, n in exp.obligations}
    if exp.obligations_none and counts:
        return ["%s: expected no obligations in module `%s`, found %s"
                % (name, mod, ", ".join("%s %s x%d" % (k, v, n) for (k, v), n in sorted(counts.items())))]
    for key in sorted(set(want) | set(counts)):
        if want.get(key, 0) != counts.get(key, 0):
            fails.append("%s: %s %s: expected %d, found %d (the rows of module `%s`; every reported kind/verdict must be named, D-237's shape)"
                         % (name, key[0], key[1], want.get(key, 0), counts.get(key, 0), mod))
    if fails:
        return fails
    man = base + ".obligations"
    with open(man, "w", encoding="utf-8") as fh:
        fh.write(manifest_text(full))
    r = subprocess.run([COMPILER, path, "--elide", man, "--obligations", obl + "2", "-o", base + ".v.ll"],
                       capture_output=True, text=True, timeout=300)
    # THE VERIFIED BUILD MAY BE EXPECTED TO REFUSE (1.5.4 step 4, L-21; S-45):
    # a test naming `expect-error` codes says the `--elide` run refuses with
    # exactly that set -- an undischarged `prove` -- and the unit ends there.
    if exp.errors:
        if r.returncode == 0:
            return ["%s: expected the verified build to refuse with %s, but it compiled"
                    % (name, sorted(set(c for c, _, _ in exp.errors)))]
        if r.returncode == 3:
            return ["%s: the compiler TRAPPED under --elide -- a defect in it, not in this file" % name]
        return match_findings(name, exp, r.stderr)
    if r.returncode != 0:
        return ["%s: the --elide run refused: %s" % (name, r.stderr.strip()[:300])]
    with open(os.path.join(obl, "rows.txt"), encoding="utf-8") as fa, open(os.path.join(obl + "2", "rows.txt"), encoding="utf-8") as fb:
        if fa.read() != fb.read():
            return ["%s: the --elide run computed different rows than the --obligations run -- the walk depends on something it must not (P-3)" % name]
    with open(base + ".v.ll", encoding="utf-8", errors="replace") as fh:
        vir = fh.read()
    fails = check_no_undef(vir, name + " (verified)") + check_module_header(vir, name + " (verified)") \
        + elided_ir_checks(full, vir, name)
    if fails:
        return fails
    for tag, llc_flags, src in (("v", LLC_FLAGS, base + ".v.ll"), ("v.opt", LLC_OPT_FLAGS, base + ".v.opt.ll")):
        if tag == "v.opt":
            if not shutil.which("opt"):
                return ["%s: `opt` is not on PATH -- the verified build's optimised leg cannot run" % name]
            ro = subprocess.run(["opt"] + OPT_FLAGS + [base + ".v.ll", "-o", src], capture_output=True, text=True)
            if ro.returncode != 0:
                return ["%s: opt -O2 rejected the verified IR: %s" % (name, ro.stderr.strip()[:160])]
        rl = subprocess.run(["llc"] + llc_flags + [src, "-o", base + "." + tag + ".o"], capture_output=True, text=True)
        if rl.returncode != 0:
            return ["%s: llc rejected the verified IR (%s): %s" % (name, tag, rl.stderr.strip()[:160])]
        fails = check_zero_dependency(base + "." + tag + ".o", runtime_allowlist(), name + " (verified, %s)" % tag)
        if fails:
            return fails
        rk = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base + "." + tag, base + "." + tag + ".o",
                            os.path.join(tmp, "npkrt.o")], capture_output=True, text=True)
        if rk.returncode != 0:
            return ["%s: the verified build failed to link (%s): %s" % (name, tag, rk.stderr.strip()[:140])]
        try:
            got = subprocess.run([base + "." + tag], capture_output=True, timeout=10).returncode
        except subprocess.TimeoutExpired:
            return ["%s: the verified binary timed out (%s)" % (name, tag)]
        if got != exp.exit:
            return ["%s: the verified binary exited %d, expected %d (%s) -- an elided guard changed the program's answer" % (name, got, exp.exit, tag)]
    return []


def stage_verify(t, s):
    """Programs whose D-218 obligations are emitted, decided by z3 under the
    manifest's profile, and elided where discharged (1.5.0). The expectations
    are the (kind, verdict) counts of the test's own module, exactly; the
    verified build must keep its answer at -O0 and under opt -O2."""
    if not s.tools or not COMPILER:
        return
    n = 0
    for p in files_of(t):
        exp = read_expectations(p)
        name = os.path.relpath(p, ROOT)
        s.failures += record_verdict(t["name"], name, check_verify_program(p, name, exp, s.tmp))
        n += 1
    print("  %-11s %2d verified program(s): obligations decided, elided where discharged, run at -O0 and -O2" % (t["name"], n))


def check_obligation_kinds_agree():
    """The kind vocabulary `smt_kinds.npk` spells and the catalogue table
    VERIFICATION_REFERENCE marks are one list (P-11): two lists that must
    agree are an instrument, and "every carried obligation appears or the
    manifest has holes" is a check rather than a hope."""
    src = open(os.path.join(ROOT, "src", "backend", "smt", "smt_kinds.npk"), encoding="utf-8").read()
    code = set(re.findall(r'\{ pass "([a-z-]+)"; \}', src.split("pub func:ok_name")[1].split("};")[0]))
    spec = open(os.path.join(ROOT, "meta", "specs", "VERIFICATION_REFERENCE.md"), encoding="utf-8").read()
    m = re.search(r"<!-- BEGIN obligation-catalogue -->(.*?)<!-- END obligation-catalogue -->", spec, re.S)
    if not m:
        return ["kinds-agree: VERIFICATION_REFERENCE.md has no marked obligation-catalogue region"]
    doc = set(re.findall(r"^\| `([a-z-]+)` \|", m.group(1), re.M))
    # THE GUARD COLUMN TOO (1.5.2 step 3): the kinds the catalogue marks
    # guard-less are the runners' GUARDLESS_KINDS, or a row's elision word
    # would be a guess.
    doc_guardless = set(re.findall(r"^\| `([a-z-]+)` \|[^|]*\| no \|", m.group(1), re.M))
    fails = []
    if doc_guardless != set(GUARDLESS_KINDS):
        fails.append("kinds-agree: the catalogue's guard column marks %s guard-less; the runners' GUARDLESS_KINDS is %s"
                     % (sorted(doc_guardless), sorted(GUARDLESS_KINDS)))
    for k in sorted(code - doc):
        fails.append("kinds-agree: `smt_kinds.npk` spells kind `%s`, which the catalogue table does not list" % k)
    for k in sorted(doc - code):
        fails.append("kinds-agree: the catalogue table lists `%s`, which `smt_kinds.npk` does not spell" % k)
    if code != set(Z3_KINDS):
        fails.append("kinds-agree: the harness's own Z3_KINDS differs from `smt_kinds.npk`")
    # EVERY GUARDED KIND IS COUNTED (1.5.8b step 3; K-12): a guarded kind whose
    # rows are produced needs a code in TRAP_OF_KIND or a place in BYPASS_KINDS
    # (`limit-subsume`: its guard is the callee's entry, which the bypass belt
    # counts), or no belt counts anything for it -- `overflow`, `bounds` and
    # `cast-range` had no code, invisible to every instrument. A kind whose "rows from" cell says `pending` has no
    # producer yet, and no committed manifest may hold a row of it. `npkg
    # verify`'s `kinds_have_traps` is the twin.
    table = re.findall(r"^\| `([a-z-]+)` \|.*\| (yes|no) \| ([^|]*)\|\s*$", m.group(1), re.M)
    pending = set(k for k, g, frm in table if "pending" in frm)
    for k, g, frm in table:
        if g == "yes" and k not in pending and k not in TRAP_OF_KIND and k not in BYPASS_KINDS:
            fails.append("kinds-agree: the catalogue marks `%s` guarded and producing rows, and TRAP_OF_KIND has no code for it and it is no bypass kind -- no belt would count it (K-12)" % k)
    for mf in ("nitpick.obligations", os.path.join("runtime", "npkrt.obligations")):
        try:
            lines = open(os.path.join(ROOT, mf), encoding="utf-8").read().splitlines()
        except OSError:
            continue
        held = set(l.split()[1] for l in lines if l and not l.startswith("#") and len(l.split()) > 1)
        for k in sorted(pending & held):
            fails.append("kinds-agree: the catalogue marks `%s` pending, and %s holds a row of it -- the producer landed and the catalogue did not say so" % (k, mf))
    return fails


def check_verify_compiler(tmp, stage1_ir):
    """The compiler's own obligations (1.5.0): emitted, decided, compared with
    the COMMITTED `nitpick.obligations` (absent or different is a failure --
    `npkg verify --record` is the deliberate re-baseline, P-9), then the
    VERIFIED build emitted with it, cross-checked, assembled, and shown to
    rebuild itself byte-identically (D-202 over the verified build)."""
    fails = []
    vdir = os.path.join(tmp, "verify")
    os.makedirs(vdir, exist_ok=True)
    src = os.path.join(ROOT, "src", "npkc.npk")
    obl = os.path.join(vdir, "obl")
    r = subprocess.run([COMPILER, src, "--obligations", obl, "-o", os.path.join(vdir, "plain.ll")],
                       capture_output=True, timeout=900)
    if r.returncode != 0:
        return ["verify: the compiler refused its own source under --obligations (rc=%d): %s"
                % (r.returncode, r.stderr.decode("utf-8", "replace")[:300])]
    with open(os.path.join(vdir, "plain.ll"), "rb") as fh:
        if fh.read() != stage1_ir:
            return ["verify: the --obligations emission of the compiler differs from stage 1's -- the walk touched the writer (P-3)"]
    # the committed manifest is read BEFORE the solver runs: the hang net of
    # each file counts the rows it records `budget` (D-297)
    committed = os.path.join(ROOT, "nitpick.obligations")
    if not os.path.exists(committed):
        return ["verify: nitpick.obligations is not committed -- the verified build is governed by the manifest "
                "and nothing writes it implicitly (P-9); run `npkg verify --record` and commit the file"]
    with open(committed, encoding="utf-8") as fh:
        ctext = fh.read()
    crows, why = manifest_rows(ctext)
    if crows is None:
        return ["verify: nitpick.obligations cannot be read: %s" % why]
    full, f2 = z3_verdicts(obl, "verify", budget_rows_of(crows))
    if f2:
        return f2
    run_text = manifest_text(full)
    rrows, _ = manifest_rows(run_text)
    if crows != rrows:
        return ["verify: this run's obligations differ from nitpick.obligations (D-040: a build that would differ "
                "from the recorded reasoning stops; `npkg verify --record` re-baselines on purpose):\n"
                + manifest_diff(crows, rrows)]
    if ctext != run_text:
        return ["verify: nitpick.obligations carries the same rows as this run but different bytes -- the header "
                "(the pinned z3, the profile) or the row order moved; re-record it"]
    r = subprocess.run([COMPILER, src, "--elide", committed, "--obligations", obl + "2", "-o", os.path.join(vdir, "npkc.v.ll")],
                       capture_output=True, timeout=900)
    if r.returncode != 0:
        return ["verify: the --elide run refused the compiler's own source: %s" % r.stderr.decode("utf-8", "replace")[:300]]
    with open(os.path.join(obl, "rows.txt"), encoding="utf-8") as fa, open(os.path.join(obl + "2", "rows.txt"), encoding="utf-8") as fb:
        if fa.read() != fb.read():
            return ["verify: the --elide run computed different rows than the --obligations run (P-3)"]
    with open(os.path.join(vdir, "npkc.v.ll"), encoding="utf-8", errors="replace") as fh:
        vir = fh.read()
    fails += check_no_undef(vir, "npkc.v.ll") + check_module_header(vir, "npkc.v.ll") \
        + check_symbols_unique(vir, "npkc.v.ll") + check_allocas_hoisted(vir, "npkc.v.ll")
    fails += elided_ir_checks(full, vir, "verify")
    if fails:
        return fails
    r = subprocess.run(["llc"] + LLC_FLAGS + [os.path.join(vdir, "npkc.v.ll"), "-o", os.path.join(vdir, "npkc.v.o")],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return ["verify: llc rejected the verified compiler's IR: %s" % r.stderr.strip()[:160]]
    fails += check_zero_dependency(os.path.join(vdir, "npkc.v.o"), runtime_allowlist(), "npkc.v.o")
    if fails:
        return fails
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", os.path.join(vdir, "npkc.v"), os.path.join(vdir, "npkc.v.o"),
                        os.path.join(tmp, "npkrt.o")], capture_output=True, text=True)
    if r.returncode != 0:
        return ["verify: the verified compiler failed to link: %s" % r.stderr.strip()[:160]]
    r = subprocess.run([os.path.join(vdir, "npkc.v"), src, "--elide", committed, "-o", os.path.join(vdir, "stage2.v.ll")],
                       capture_output=True, timeout=900)
    if r.returncode != 0:
        return ["verify: THE VERIFIED COMPILER cannot compile the compiler (rc=%d) %s"
                % (r.returncode, r.stderr.decode("utf-8", "replace")[:300])]
    with open(os.path.join(vdir, "stage2.v.ll"), "rb") as fa, open(os.path.join(vdir, "npkc.v.ll"), "rb") as fb:
        if fa.read() != fb.read():
            return ["verify: THE VERIFIED FIXPOINT DRIFTED -- the verified compiler's emission of the compiler differs "
                    "from the unverified compiler's verified emission (D-202 over the verified build)"]
    n = len(full)
    counts = {}
    for f in full:
        counts[f[4]] = counts.get(f[4], 0) + 1
    disch = counts.get("discharged", 0)
    # THE PARTS SUM TO THE TOTAL, OR THE RUN IS RED (1.5.6b step 4d; the library listener's catch): this
    # line said "439 obligation(s): 273 discharged, 138 open, 0 budget, 22 unencoded" from 1.5.4 on -- 433 of
    # 439, the six `checker` rows in the total and not in the breakdown. Every number was true and the line
    # did not add up. A category is printed, and a verdict word no category counts fails by name.
    known = ("discharged", "open", "budget", "unencoded", "checker")
    if sum(counts.get(k, 0) for k in known) != n:
        return ["verify: the verdict breakdown does not sum to its total -- %d row(s) against %s: a verdict word the summary does not count"
                % (n, ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items())))]
    print("  %-11s %d obligation(s): %d discharged, %d open, %d budget, %d unencoded, %d checker; nitpick.obligations "
          "matches; %d guard(s) elided; the verified compiler rebuilds itself byte-identically"
          % ("verify", n, disch, counts.get("open", 0), counts.get("budget", 0), counts.get("unencoded", 0),
             counts.get("checker", 0), disch))
    return []


def floor_verdict_failures(full):
    """THE VERDICT RULE OF THE FLOOR (D-288 §2.6): an `open` floor row is a run
    failure by name -- nothing in the floor is a guard to retain, so a
    counterexample is a defect or a misstatement, both stop-the-line -- and
    so is an `unroll-exact` row the profile did not discharge (the spec
    claims a bound exact; say `(unroll N)` without `exact` instead)."""
    fails = []
    for fno, k, kind, h, v, sym, site, role, group, traps, tier, ctx in full:
        if v == "open":
            fails.append("floor: %s: %s is refuted (a counterexample exists; either the floor does not meet its "
                         "specification or the specification is wrong; `npkg verify --explain` writes the model)" % (sym, site))
        elif site.startswith("spec:unroll-exact") and v != "discharged":
            fails.append("floor: %s: %s -- the spec claims the bound exact and the profile did not prove it: "
                         "say `(unroll N)` without `exact`, or raise the bound" % (sym, site))
    return fails


def check_verify_floor(tmp, tools):
    """THE FLOOR'S LEG (1.5.6 step 3; D-288 §2.11): the spec belt, the floor
    writer (`tools/floorspec.npk`, built with the snapshot -- the writer needs
    nothing the snapshot lacks) over runtime/npkrt.ll and runtime/npkrt.spec
    into tmp/verify/floor/, z3 over it through the same `z3_verdicts`, the
    verdict rule, and the floor's manifest held to the COMMITTED
    runtime/npkrt.obligations exactly as the compiler's is to
    nitpick.obligations (`npkg verify --record` re-baselines on purpose)."""
    import floor
    spec = os.path.join(ROOT, "runtime", "npkrt.spec")
    if not os.path.exists(spec):
        return ["floor: runtime/npkrt.spec is missing -- the floor's specification is part of the tree (D-288)"]
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    with open(spec, encoding="utf-8") as fh:
        st = fh.read()
    fails = floor.check_spec(ft, st, "floor")
    if fails:
        return fails
    tool = build_tool(tmp, tools, os.path.join(ROOT, "tools", "floorspec.npk"), "floorspec")
    if not tool or not os.path.exists(str(tool)):
        return ["floor: tools/floorspec.npk did not build: %s" % tool]
    fdir = os.path.join(tmp, "verify", "floor")
    try:
        r = subprocess.run([tool, ROOT, "--emit", fdir], capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return ["floor: the writer did not terminate"]
    if r.returncode != 0:
        return ["floor: the writer refused: %s" % (r.stdout + r.stderr).strip()[:800]]
    # the committed manifest is read BEFORE the solver runs: the hang net of
    # each file counts the rows it records `budget` (D-297) -- the floor's
    # seven residue rows are where the net's margin was thinnest
    committed = os.path.join(ROOT, "runtime", "npkrt.obligations")
    if not os.path.exists(committed):
        return ["floor: runtime/npkrt.obligations is not committed -- the floor's rows are governed by their manifest "
                "and nothing writes it implicitly (D-288); run `npkg verify --record` and commit the file"]
    with open(committed, encoding="utf-8") as fh:
        ctext = fh.read()
    crows, why = manifest_rows(ctext, floor=True)
    if crows is None:
        return ["floor: runtime/npkrt.obligations cannot be read: %s" % why]
    full, f2 = z3_verdicts(fdir, "floor", budget_rows_of(crows))
    if f2:
        return f2
    fails = floor_verdict_failures(full)
    if fails:
        return fails
    fails = floor_controls(fdir)
    if fails:
        return fails
    run_text = manifest_text(full)
    rrows, why2 = manifest_rows(run_text, floor=True)
    if rrows is None:
        return ["floor: this run's floor manifest does not read back: %s" % why2]
    if crows != rrows:
        return ["floor: this run's obligations differ from runtime/npkrt.obligations (D-040: a build that would differ "
                "from the recorded reasoning stops; `npkg verify --record` re-baselines on purpose):\n"
                + manifest_diff(crows, rrows, "runtime/npkrt.obligations")]
    if ctext != run_text:
        return ["floor: runtime/npkrt.obligations carries the same rows as this run but different bytes -- the header "
                "(the pinned z3, the profile) or the row order moved; re-record it"]
    counts = {}
    for f in full:
        counts[f[4]] = counts.get(f[4], 0) + 1
    syms = len(set(f[5] for f in full))
    # the parts sum to the total here too: any word but these two is a run failure the verdict rule
    # reported above, so a third word reaching this line is the summary's own defect
    if counts.get("discharged", 0) + counts.get("budget", 0) != len(full):
        return ["floor: the verdict breakdown does not sum to its total -- %d row(s) against %s: a verdict word the summary does not count"
                % (len(full), ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items())))]
    print("  %-11s %d floor obligation(s) over %d specified symbol(s): %d discharged, %d budget (residue); "
          "runtime/npkrt.obligations matches"
          % ("floor", len(full), syms, counts.get("discharged", 0), counts.get("budget", 0)))
    return []


# The explored floor and the shim are built ONCE per run and shared by the
# totality check and the `explore` stage: (xfloor_o, shim_o, fails, summary).
_EXPLORED = {}


def explored_objects(tmp, tools):
    """THE EXPLORED FLOOR'S TOTALITY (1.5.7 step 0; D-212, X-1, X-9) and the
    SHIM under the floor's belts (step 1; D-298). The schedule explorer runs
    the REAL floor transformed -- a scheduling point before every atomic step
    line, every `@npk_sys6(` call routed to the shim -- by the ONE transformer
    (`npkg/explore.npk`, built into `tools/explored.npk` with the snapshot).
    This runner writes no transform; it COUNTS: the floor's step lines by the
    model belt's definition against the output's points plus routed calls,
    every atomic step of the output with its point before it, the site map in
    step with the text (`explore.check_totality`, `check_sites` --
    `explore-step-escapes` by name), and the explored floor assembled by the
    pinned `llc`. The shim, `runtime/explore/npkx.ll` (hand-written IR), is
    held to the `undef` ban, D-173's hoisted allocas, the stack rule and the
    zero-dependency scan, then assembled. `npkg verify` runs the same count
    through the same module; `npkg test` builds the same two objects."""
    if tmp in _EXPLORED:
        return _EXPLORED[tmp]
    result = _explored_objects(tmp, tools)
    _EXPLORED[tmp] = result
    return result


def _explored_objects(tmp, tools):
    import explore
    import floor
    tool = build_tool(tmp, tools, os.path.join(ROOT, "tools", "explored.npk"), "explored")
    if not tool or not os.path.exists(str(tool)):
        return None, None, ["explore: tools/explored.npk did not build: %s" % tool], ""
    xdir = os.path.join(tmp, "explore")
    try:
        r = subprocess.run([tool, ROOT, "--emit", xdir], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None, None, ["explore: the transformer did not terminate"], ""
    if r.returncode != 0:
        return None, None, ["explore: the transformer refused: %s" % (r.stdout + r.stderr).strip()[:400]], ""
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    try:
        with open(os.path.join(xdir, "npkrt.explore.ll"), encoding="utf-8") as fh:
            xt = fh.read()
        with open(os.path.join(xdir, "sites.txt"), encoding="utf-8") as fh:
            st = fh.read()
    except OSError as e:
        return None, None, ["explore: the transformer's output is unreadable: %s" % e], ""
    fails = explore.check_totality(ft, xt) + explore.check_sites(xt, st)
    if fails:
        return None, None, fails, ""
    # THE SPEC'S CALLER HYPOTHESES (step 5, D-302): the tool's assumptions.txt held to the second
    # reader, and every checked symbol's checker called first thing at its entry
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec_text = fh.read()
    try:
        with open(os.path.join(xdir, "assumptions.txt"), encoding="utf-8") as fh:
            at = fh.read()
    except OSError as e:
        return None, None, ["explore: the transformer wrote no assumptions.txt: %s" % e], ""
    fails = explore.check_assumptions(ft, spec_text, xt, at)
    if fails:
        return None, None, fails, ""
    # THE SYSCALLS NO POINT CAN PRECEDE (1.5.8 step 2b; DEF-64): every `module asm`
    # syscall the census reads is stated, with its reason, in runtime/explore/unrouted.txt
    upath = os.path.join(ROOT, "runtime", "explore", "unrouted.txt")
    if not os.path.exists(upath):
        return None, None, ["explore: runtime/explore/unrouted.txt is missing -- the floor's `module asm` syscalls "
                            "must each be stated (DEF-64)"], ""
    with open(upath, encoding="utf-8") as fh:
        fails, unrouted = explore.check_unrouted(ft, fh.read())
    if fails:
        return None, None, fails, ""
    facts = explore.assumption_facts(ft, spec_text)
    d302, listed = explore.assumption_summary(facts)
    xfloor_o = os.path.join(xdir, "npkrt.explore.o")
    r = subprocess.run(["llc"] + LLC_FLAGS + [os.path.join(xdir, "npkrt.explore.ll"), "-o", xfloor_o],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None, None, ["explore: llc rejected the explored floor: %s" % r.stderr.strip()[:160]], ""
    n = explore.census(ft)
    points = sum(1 for l in xt.split("\n") if "call void @npkx_point(i32 " in l)
    summary = ("the explored floor: %d point(s) and %d routed call(s) over the floor's %d step line(s), no step escapes; "
               "assembles under the pinned llc; %s" % (points, n - points, n, d302))
    _EXPLORED_LISTED[tmp] = listed
    _EXPLORED_UNROUTED[tmp] = unrouted
    # THE SHIM (step 1): hand-written IR under the floor's own belts, assembled
    shim = os.path.join(ROOT, "runtime", "explore", "npkx.ll")
    if not os.path.exists(shim):
        return None, None, ["explore: runtime/explore/npkx.ll is missing -- the shim is part of the tree (D-298)"], ""
    with open(shim, encoding="utf-8") as fh:
        sh = fh.read()
    fails = check_no_undef(sh, "runtime/explore/npkx.ll") + check_module_header(sh, "runtime/explore/npkx.ll") \
        + check_allocas_hoisted(sh, "runtime/explore/npkx.ll") \
        + floor.check_stack(sh, "explore")
    # THE ORACLE'S OFFSETS (step 3; D-301): the three words the quiescence
    # oracle reads off the floor's structs, held to the floor's type lines
    fails += explore.check_oracle_offsets(ft, sh)
    if fails:
        return None, None, fails, ""
    shim_o = os.path.join(xdir, "npkx.o")
    r = subprocess.run(["llc"] + LLC_FLAGS + [shim, "-o", shim_o], capture_output=True, text=True)
    if r.returncode != 0:
        return None, None, ["explore: llc rejected the shim: %s" % r.stderr.strip()[:160]], ""
    fails = check_zero_dependency(shim_o, runtime_allowlist(), "runtime/explore/npkx.o")
    if fails:
        return None, None, fails, ""
    return xfloor_o, shim_o, [], summary + "; the shim under the floor's belts, its oracle's offsets the floor's, assembled"


_EXPLORED_LISTED = {}
_EXPLORED_UNROUTED = {}


def check_explore_totality(tmp, tools):
    """The whole-tree check's face of `explored_objects`: its findings, or the
    `explore` line -- and, under it, every caller hypothesis the checkers
    cannot evaluate, BY NAME (D-302: never skipped in silence)."""
    _, _, fails, summary = explored_objects(tmp, tools)
    if fails:
        return fails
    print("  %-11s %s" % ("explore", summary))
    for l in _EXPLORED_LISTED.get(tmp, []):
        print("  %-11s   listed, not checked: %s" % ("explore", l))
    import floor
    un = _EXPLORED_UNROUTED.get(tmp, [])
    print("  %-11s %d `module asm` syscall(s) run unrouted, each stated with its reason in runtime/explore/unrouted.txt (DEF-64)"
          % ("explore", len(un)))
    for sym, n in un:
        print("  %-11s   unrouted, by statement: %s %d %s" % ("explore", sym, n, floor.SYSCALL_NAMES.get(n, "?")))
    return []


# --- THE EXPLORE STAGE (1.5.7 step 1; D-212, D-298...D-301) ----------------------
#
# A program marked `// explore: N` is compiled by the real backend, linked
# against the EXPLORED floor and the shim (`explored_objects`), and run under N
# seeds of the shim's PCT scheduler; every run is held to the program's
# `expect-exit:` and to NO VERDICT of the shim (DEADLOCK, STEP BUDGET, MMAP;
# the quiescence oracles from step 3). A measuring run first (seed 0, depth 1:
# no change points) gives k, the schedule's length, so the seeded runs' change
# points fall inside it (X-5). The first seed runs TWICE and its two schedule
# hashes must agree -- nondeterminism in the explored build is a defect of the
# instrument (`explore-replay-differs`, X-7). A `// explore-seed: S` runs first,
# forever (X-11). A program marked `// explore: no <reason>` is recorded with
# its reason and not run; a `// stress:` program marked neither is a red run by
# name (`explore-unmarked`, D-299). The stage prints PCT's per-run bound for
# each unit from its measured thread count and k (X-8). `npkg test` runs the
# same stage, unit for unit, message for message.

_NPKX_VERDICT = re.compile(r"^npkx: (DEADLOCK|STEP BUDGET|MMAP|LOST-[A-Z-]+|ASSUMPTION|SHIM FAULT)", re.M)
_NPKX_STEPS = re.compile(r"^npkx: .*\bseed=\d+ steps=(\d+)", re.M)
_NPKX_TRACE = re.compile(r"^npkx: +seed=(\d+) steps=(\d+) hash=(\d+)(?: vnow=(\d+))?(?: vrun=(\d+))?(?: threads=(\d+))?", re.M)


def explored_env(seed, k, depth, preempt=(), hold=()):
    """The explored binary's WHOLE environment: the shim reads it from
    /proc/self/environ, first match wins, so nothing of ours rides along.
    `preempt` are a directed control's site numbers (X-15), NPKX_PREEMPT1..4;
    `hold` a held control's (1.5.8 step 2c), NPKX_HOLD1..4."""
    env = {"NPKX_SEED": str(seed), "NPKX_K": str(k), "NPKX_D": str(depth), "NPKX_TRACE": "1"}
    for i, site in enumerate(preempt):
        env["NPKX_PREEMPT%d" % (i + 1)] = str(site)
    for i, site in enumerate(hold):
        env["NPKX_HOLD%d" % (i + 1)] = str(site)
    return env


def explore_marker_finding(exp, name):
    """THE MARKER BELT (D-299): a `// stress:` program says whether it is
    explored; the finding when it says neither, else nothing."""
    if exp.explore is None and not exp.explore_no and exp.stress > 1:
        return ["%s: explore-unmarked: a `// stress:` program says `// explore: N` or `// explore: no <reason>` (D-299)" % name]
    return []


def run_explored(base, seed, k, depth, exp, name):
    """One seeded run: (fails, steps, hash, threads). A verdict of the shim, a
    wrong exit, a hang or a missing trace line are failures carrying the
    replay line."""
    replay = "NPKX_SEED=%d NPKX_K=%d NPKX_D=%d NPKX_TRACE=1 %s < /dev/null" % (seed, k, depth, base)
    try:
        r = subprocess.run([base], capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
                           env=explored_env(seed, k, depth))
    except subprocess.TimeoutExpired:
        return (["%s: explore-hung: seed %d ran for 60 s of REAL time -- a thread spinning without reading the "
                 "clock or blocking (replay: %s)" % (name, seed, replay)], 0, "", 0)
    err = r.stderr.decode("utf-8", "replace")
    m = _NPKX_VERDICT.search(err)
    if m:
        return (["%s: explore verdict %s at seed %d (replay: %s):\n%s"
                 % (name, m.group(1), seed, replay, err.strip()[:800])], 0, "", 0)
    got = r.returncode
    if got != exp.exit:
        return (["%s: exited %d under the explorer at seed %d, expected %d (replay: %s)"
                 % (name, got, seed, exp.exit, replay)], 0, "", 0)
    t = _NPKX_TRACE.search(err)
    if not t:
        return ["%s: no schedule trace from the shim at seed %d (replay: %s)" % (name, seed, replay)], 0, "", 0
    return [], int(t.group(2)), t.group(3), int(t.group(6) or 0)


# THE PROGRAM'S OWN STEPS (1.5.7 step 6, the plan's 2.7; X-20): a unit's emitted
# IR is transformed by the ONE transformer too -- `atomic<T>`/`atomic_from_ptr`
# lower inline and `sys` calls `@npk_sys6` from the program -- through the same
# tool (`explored --program`), its sites numbered from the transformer's
# PROGRAM_SITE_BASE, held here to the counting belt and the site map as the
# floor's are. The shim's module is never transformed.
PROGRAM_SITE_BASE = 1000000


def explored_program_object(tmp, base, name):
    """`base`.ll (a unit's emitted IR) through `explored --program`: the
    counting belt and the site map over the pair, then the pinned llc --
    (fails, the object's path)."""
    import explore
    tool = os.path.join(tmp, "explored")
    xll, xsites, xo = base + ".x.ll", base + ".x.sites.txt", base + ".x.o"
    try:
        r = subprocess.run([tool, "--program", base + ".ll", xll, xsites], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return ["%s: the transformer did not terminate over the program's IR" % name], None
    if r.returncode != 0:
        return ["%s: the transformer refused the program's IR: %s" % (name, (r.stdout + r.stderr).strip()[:300])], None
    with open(base + ".ll", encoding="utf-8") as fh:
        pt = fh.read()
    with open(xll, encoding="utf-8") as fh:
        xt = fh.read()
    with open(xsites, encoding="utf-8") as fh:
        st = fh.read()
    fails = explore.check_totality(pt, xt, "explore", "program") + explore.check_sites(xt, st, "explore", PROGRAM_SITE_BASE)
    if fails:
        return ["%s: %s" % (name, f) for f in fails], None
    r = subprocess.run(["llc"] + LLC_FLAGS + [xll, "-o", xo], capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: llc rejected the explored program: %s" % (name, r.stderr.strip()[:160])], None
    return [], xo


def check_explored_program(binary, path, name, exp, tmp, xfloor_o, shim_o):
    """One unit of the stage: (fails, (threads, k, depth, seeds) or None)."""
    base = os.path.join(tmp, "xprog_" + os.path.basename(path).replace(".", "_"))
    fails = emit_and_object(binary, path, name, base, runtime_allowlist())
    if fails:
        return fails, None
    fails, xprog_o = explored_program_object(tmp, base, name)
    if fails:
        return fails, None
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base, xprog_o, xfloor_o, shim_o],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: link against the explored floor failed: %s" % (name, r.stderr.strip()[:140])], None
    depth = exp.explore_depth
    # the measuring run: seed 0, no change points -- k is the schedule's length
    fails, k, _, threads = run_explored(base, 0, 2000, 1, exp, name)
    if fails:
        return fails, None
    k = max(k, 1)
    seeds = list(exp.explore_first) + [s for s in range(1, exp.explore + 1) if s not in exp.explore_first]
    hashes = {}
    for s in seeds:
        fails, _, h, _ = run_explored(base, s, k, depth, exp, name)
        if fails:
            return fails, None
        hashes[s] = h
    # THE REPLAY BELT (X-7): the first seed again, the same hash
    first = seeds[0]
    fails, _, h, _ = run_explored(base, first, k, depth, exp, name)
    if fails:
        return fails, None
    if h != hashes[first]:
        return (["%s: explore-replay-differs: seed %d gave two schedule hashes (%s, %s) -- nondeterminism in the "
                 "explored build is a defect of the instrument" % (name, first, hashes[first], h)], None)
    return [], (threads, k, depth, len(seeds))


def stage_explore(t, s):
    """Every `// stress:` program says whether it is explored (D-299); the
    marked ones run under the explorer, N seeds each (D-300)."""
    paths = files_of(t)
    skip = imported_by_others(paths)
    xfloor_o, shim_o, fails, _ = explored_objects(s.tmp, s.tools)
    if fails:
        s.failures += record_verdict(t["name"], "runtime/explore/npkx.ll", fails)
        return
    n = n_no = 0
    for p in paths:
        if os.path.abspath(p) in skip:
            continue
        exp = read_expectations(p)
        name = os.path.relpath(p, ROOT)
        if exp.explore is None and not exp.explore_no:
            fails = explore_marker_finding(exp, name)
            if fails:
                s.failures += record_verdict(t["name"], name, fails)
            continue
        if exp.explore_no:
            print("  %-11s %s: not explored -- %s" % ("explore", name, exp.explore_no))
            s.failures += record_verdict(t["name"], name, [])
            n_no += 1
            continue
        fails, measured = check_explored_program(COMPILER, p, name, exp, s.tmp, xfloor_o, shim_o)
        s.failures += record_verdict(t["name"], name, fails)
        if measured:
            threads, k, depth, seeds = measured
            print("  %-11s %s: %d thread(s), k=%d, d=%d, %d seed(s) -- PCT's per-run bound for a depth-%d bug: 1/(%d*%d^%d)"
                  % ("explore", name, threads, k, depth, seeds, depth, threads, k, depth - 1))
        n += 1
    print("  %-11s %d program(s) explored under the shim's PCT scheduler, %d marked not explored with a reason; "
          "the first seed of each replayed to the same schedule hash" % (t["name"], n, n_no))
    # THE NEGATIVE CONTROLS (step 3; X-10): the instrument must FIND what is planted
    ctl_dir = os.path.join(ROOT, "runtime", "explore", "controls")
    ctl_paths = sorted(glob.glob(os.path.join(ctl_dir, "*.ctl")))
    found = 0
    for cp in ctl_paths:
        cname = os.path.relpath(cp, ROOT)
        fails, seed = run_explore_control(s.tmp, cp, cname, shim_o)
        s.failures += record_verdict(t["name"], cname, fails)
        if not fails:
            found += 1
            print("  %-11s %s: the planted defect found at seed %d" % ("explore", cname, seed))
    print("  %-11s %d negative control(s): the explorer reached each planted defect's verdict within its seeds"
          % (t["name"], found))


# THE CONTROL'S HANG NET (1.5.8b step 3, DEF-83): a seed that finds a
# `wrong-exit` control's defect may spin to the shim's step budget BY DESIGN --
# `link-without-cas.ctl` says "about 30 s" -- where every other seed takes
# milliseconds. The per-seed net was 60 s, the unit explore stage's, and at
# step 1b's first full harness, run beside eight solver batches and a second
# harness, the finding seed (6; step 2's run found it there) passed the net
# and read "hung": a red run that was no verdict. The net is a hang net, never
# a verdict (P-13's rule), sized ten times the slowest designed seed. npkg's
# `control_seed_net_secs` is the twin.
CONTROL_SEED_NET = 300


def run_explore_control(tmp, path, name, shim_o):
    """One control (`runtime/explore/controls/<name>.ctl`): the floor with each
    pair's `old` lines replaced by its `new` (exactly one occurrence each, in
    order), transformed by the ONE transformer over a synthetic root, counted,
    assembled; the program compiled and linked against it and the shim; a
    measuring run (seed 0, depth 1: k is the schedule's length, as a unit's
    is -- step 4; the prototype's fixed k = 2000 wasted every change point past
    a short program's last step), then seeds 1..within at depth 3 until the
    verdict appears -- a word of the shim, `wrong-exit`, `exit N` or `late N`
    (the virtual run time at or past N ns: the lateness a lost wakeup degrades
    to, D-301) -- (fails, the seed it appeared at). A control the explorer is
    blind to fails by name; so does one the grammar cannot read or whose `old`
    lines do not occur exactly once."""
    import explore
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    ctl, why = explore.read_control(text, name)
    if ctl is None:
        return ["%s: explore-control-malformed: %s" % (name, why)], 0
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    patched, why = explore.apply_control(ft, ctl, name)
    if patched is None:
        return [why], 0
    # the spec beside the floor: patched by a spec control, else the real one, so the entry checkers ride
    with open(SPEC_PATH, encoding="utf-8") as fh:
        spec_text = fh.read()
    pspec, why = explore.apply_control(spec_text, ctl, name, "spec_subs")
    if pspec is None:
        return [why], 0
    croot = os.path.join(tmp, "explore_ctl", os.path.basename(path)[:-4].replace("-", "_"))
    os.makedirs(os.path.join(croot, "runtime"), exist_ok=True)
    with open(os.path.join(croot, "runtime", "npkrt.ll"), "w", encoding="utf-8") as fh:
        fh.write(patched)
    with open(os.path.join(croot, "runtime", "npkrt.spec"), "w", encoding="utf-8") as fh:
        fh.write(pspec)
    tool = os.path.join(tmp, "explored")
    cdir = os.path.join(croot, "out")
    r = subprocess.run([tool, croot, "--emit", cdir], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return ["%s: the transformer refused the patched floor: %s" % (name, (r.stdout + r.stderr).strip()[:300])], 0
    with open(os.path.join(cdir, "npkrt.explore.ll"), encoding="utf-8") as fh:
        xt = fh.read()
    fails = explore.check_totality(patched, xt, name)
    if fails:
        return fails, 0
    with open(os.path.join(cdir, "sites.txt"), encoding="utf-8") as fh:
        sites_text = fh.read()
    preempt, fails = explore.resolve_sites(ctl, sites_text, name)
    hold, fails2 = explore.resolve_sites(ctl, sites_text, name, "hold-at")
    fails += fails2
    if fails:
        return fails, 0
    cfloor_o = os.path.join(cdir, "npkrt.explore.o")
    r = subprocess.run(["llc"] + LLC_FLAGS + [os.path.join(cdir, "npkrt.explore.ll"), "-o", cfloor_o], capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: llc rejected the patched explored floor: %s" % (name, r.stderr.strip()[:160])], 0
    prog = os.path.join(ROOT, ctl["program"])
    if not os.path.exists(prog):
        return ["%s: names a program that does not exist: %s" % (name, ctl["program"])], 0
    exp = read_expectations(prog)
    if ctl["prog_subs"]:
        # A PROGRAM CONTROL (step 6, X-21): the defect is planted in the program's SOURCE, and the patched
        # source -- the same basename, which the module's name must match -- is compiled from here
        with open(prog, encoding="utf-8") as fh:
            ptext = fh.read()
        pprog, why = explore.apply_control(ptext, ctl, name, "prog_subs")
        if pprog is None:
            return [why], 0
        prog = os.path.join(croot, os.path.basename(ctl["program"]))
        with open(prog, "w", encoding="utf-8") as fh:
            fh.write(pprog)
    base = os.path.join(croot, "prog")
    fails = emit_and_object(COMPILER, prog, ctl["program"], base, runtime_allowlist())
    if fails:
        return fails, 0
    fails, xprog_o = explored_program_object(tmp, base, name)
    if fails:
        return fails, 0
    r = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", base, xprog_o, cfloor_o, shim_o], capture_output=True, text=True)
    if r.returncode != 0:
        return ["%s: link against the patched floor failed: %s" % (name, r.stderr.strip()[:140])], 0
    # the measuring run: seed 0, no change points -- k is the schedule's length. A verdict there is not
    # counted, but its line carries the steps too (`npkx: WORD (...) seed=0 steps=N`): the planted defect
    # may fire on the unperturbed schedule, and the measurement is the steps it took to get there.
    try:
        r = subprocess.run([base], capture_output=True, timeout=CONTROL_SEED_NET, stdin=subprocess.DEVNULL, env=explored_env(0, 2000, 1, preempt, hold))
    except subprocess.TimeoutExpired:
        return ["%s: the measuring run (seed 0) hung" % name], 0
    tm = _NPKX_STEPS.search(r.stderr.decode("utf-8", "replace"))
    if not tm:
        return ["%s: no schedule trace from the shim at the measuring run (seed 0)" % name], 0
    k = max(1, int(tm.group(1)))
    seen = []
    for seed in range(1, ctl["within"] + 1):
        try:
            r = subprocess.run([base], capture_output=True, timeout=CONTROL_SEED_NET, stdin=subprocess.DEVNULL, env=explored_env(seed, k, 3, preempt, hold))
        except subprocess.TimeoutExpired:
            seen.append("seed %d: hung" % seed)
            continue
        err = r.stderr.decode("utf-8", "replace")
        m = _NPKX_VERDICT.search(err)
        word = m.group(1) if m else ""
        tr = _NPKX_TRACE.search(err)
        vrun = int(tr.group(5) or 0) if tr else 0
        if explore.control_verdict_met(ctl, exp, r.returncode, word, vrun):
            return [], seed
        seen.append("seed %d: %s" % (seed, word or "exit %d, vrun %d" % (r.returncode, vrun)))
    return ["%s: explore-control-blind: the explorer did not reach %s within %d seed(s) of the planted defect (k %d%s%s; %s) -- an instrument "
            "blind to what it claims to see" % (name, ctl["verdict"], ctl["within"], k,
                                                 ", directed at %s" % ",".join(str(s) for s in preempt) if preempt else "",
                                                 ", held at %s" % ",".join(str(s) for s in hold) if hold else "", ", ".join(seen[:6]))], 0


def floor_controls(fdir):
    """THE CONTROLS (1.5.6 step 5, D-289 §2.7): every line of controls.txt
    (`cNNNN\tmodel:NAME\tCONTROL\tBAD`) is a file that must answer `sat` --
    a model whose mutation reaches no bad state is blind to what it claims
    to see (`floor-control-blind`). The wall-clock net is a hang net."""
    z3 = shutil.which("z3")
    path = os.path.join(fdir, "controls.txt")
    if not os.path.exists(path):
        return ["floor: the writer left no controls.txt"]
    fails = []
    for l in open(path, encoding="utf-8"):
        if not l.strip():
            continue
        f = l.rstrip("\n").split("\t")
        if len(f) != 4:
            return ["floor: a controls.txt line is not `cNNNN model:NAME CONTROL BAD`"]
        try:
            # one `(check-sat)` that must answer `sat`: a control is never a
            # `budget` row, so its net is the formula's floor for one row
            r = subprocess.run([z3] + Z3_OPTIONS + ["-smt2", os.path.join(fdir, f[0] + ".smt2")],
                               capture_output=True, text=True, timeout=hang_net(1, 0))
        except subprocess.TimeoutExpired:
            return ["floor: z3 exceeded the wall-clock net of %d s on the control %s of %s -- not a verdict: a wedged solver is a build failure (P-13)" % (hang_net(1, 0), f[2], f[1])]
        a = r.stdout.strip()
        if a != "sat":
            fails.append("floor: the control %s of %s does not reach bad:%s (z3 said %r, not `sat`): a model blind to what it claims to see (floor-control-blind)" % (f[2], f[1], f[3], a[:40]))
    return fails


def _floor_classes():
    """Every `define` in runtime/npkrt.ll, classified as TCB.md's table is
    (P-26): `asm` (inline assembly in the body, or a call of a symbol
    `module asm` defines -- the clone's `npk_clone_raw`), `atomic` (an
    atomic operation), `syscall` (reaches an asm define transitively),
    `pure` (none of those) -- precedence in that order, over the CODE of
    each body: a comment that says `asm` classified `npk_clone_exec` until
    1.5.6 step 3, where the two runners' classifiers were held to one
    answer (`npkg/floor.npk`'s `floor_classes`)."""
    import floor
    text = open(RUNTIME_LL, encoding="utf-8").read()
    asm_syms = set("@" + m for m in re.findall(r'^module asm "\.globl ([\w.$-]+)"', text, re.M))
    defs = {}
    for m in re.finditer(r'^define[^\n]*?(@(?:"[^"]*"|[\w.$-]+))\s*\((.*?)^\}', text, re.S | re.M):
        body = "\n".join(floor.code_part(l) for l in m.group(0).split("\n"))
        defs[m.group(1).strip('"')] = body
    def calls(body):
        return set(re.findall(r'call[^@\n]*(@[\w.$-]+)', body)) | set(re.findall(r'invoke[^@\n]*(@[\w.$-]+)', body))
    asm = {n for n, b in defs.items() if re.search(r'\basm\b', b) or (calls(b) & asm_syms)}
    atomic = {n for n, b in defs.items()
              if re.search(r'\b(atomicrmw|cmpxchg|fence)\b', b) or re.search(r'\b(load|store) atomic\b', b)}
    graph = {n: {c for c in calls(b) if c in defs} for n, b in defs.items()}
    def reaches(n, target, seen):
        if n in seen:
            return False
        seen.add(n)
        if n in target:
            return True
        return any(reaches(c, target, seen) for c in graph[n])
    out = {}
    for n in defs:
        if n in asm:
            out[n] = "asm"
        elif n in atomic:
            out[n] = "atomic"
        elif reaches(n, asm, set()):
            out[n] = "syscall"
        else:
            out[n] = "pure"
    return out


def check_floor_stack_current():
    """THE STACK RULE's SECOND HALF (1.5.6b, DEF-52): every alloca of the floor
    is fully DEFINED in its entry block before anything else touches it -- by
    covering stores or one whole-size `llvm.memset`. The first half (every
    alloca IN the entry block) is D-173's and `check_allocas_hoisted` holds it,
    over the floor as over every emission. The rule and its finding are
    `floor.py`'s `check_stack`; `npkg/floor_stack.npk` is the twin."""
    import floor
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        return floor.check_stack(fh.read(), "floor")


def check_floor_reserve_current():
    """THE FLOOR'S STACK RESERVE (D-305, 1.5.8 step 2): the floor object tells
    the linker it is split-stack-aware while none of its functions checks its
    frame, and this is the check that makes the note true -- the floor's
    deepest chain of frames, as the pinned `llc` lays them out
    (`-stack-size-section`, read back with `llvm-readobj --stack-sizes`), with
    one more pass of the trap route and the emitted leaf's slack, within a
    quarter of the reserve below every limit word. The rule is `floor.py`'s
    `reserve_measure`; `npkg/floor_stack.npk` is the twin."""
    import floor
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    work = tempfile.mkdtemp(prefix="npk-reserve-")
    obj = os.path.join(work, "npkrt.stacksizes.o")
    try:
        r = subprocess.run(["llc"] + LLC_FLAGS + ["-stack-size-section", RUNTIME_LL, "-o", obj],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return ["floor-stack-reserve: llc -stack-size-section refused the floor: %s" % r.stderr.strip()[:300]]
        r = subprocess.run(["llvm-readobj", "--stack-sizes", obj], capture_output=True, text=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    sizes = {f: int(v, 16) for f, v in re.findall(r'Functions: \[(.*?)\]\s*\n\s*Size: 0x([0-9A-Fa-f]+)', r.stdout)}
    fails, worst, path, trap, total, reserve = floor.reserve_measure(ft, sizes, "floor")
    if not fails:
        print("  reserve     the floor's deepest chain %d bytes (%s), +%d for one more pass of the trap route, +%d of "
              "leaf slack: %d of a quarter of the %d-byte reserve (D-305)" % (
                  worst, " -> ".join(p.lstrip("@") for p in path), trap, floor.RESERVE_SLACK, total, reserve))
    return fails


def check_floor_shared_current():
    """THE SHARED-STATE BELT (1.5.6 step 0, D-290): every word of the floor
    two threads can reach is atomic or ordered by a named edge, and
    `runtime/npkrt.spec`'s (shared ...) section classifies it. The rules and
    their findings are `floor.py`'s; `npkg/floor_shared.npk` is the twin."""
    import floor
    spec = os.path.join(ROOT, "runtime", "npkrt.spec")
    if not os.path.exists(spec):
        return ["floor: runtime/npkrt.spec is missing -- the floor's specification is part of the tree (D-288)"]
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    with open(spec, encoding="utf-8") as fh:
        st = fh.read()
    return floor.check_shared(ft, st, "floor")


def check_tcb_residue_current():
    """TCB.md's residue region is generated too (1.5.6 step 6): the `budget`
    rows of the committed floor manifest, the spec's `(residue …)` sentences
    and the models' standing residue. A row that stops being decided, or a
    sentence that changes, moves the document with it -- the list of what the
    evidence does NOT cover is the half a reader is likeliest to skip."""
    import floor
    path = os.path.join(ROOT, "meta", "specs", "TCB.md")
    doc = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    m = re.search(r"<!-- BEGIN floor-residue -->\n(.*?)\n<!-- END floor-residue -->", doc, re.S)
    if not m:
        return ["tcb-residue: TCB.md has no marked floor-residue region"]
    spec_path = os.path.join(ROOT, "runtime", "npkrt.spec")
    spec_text = open(spec_path, encoding="utf-8").read() if os.path.exists(spec_path) else ""
    man_path = os.path.join(ROOT, "runtime", "npkrt.obligations")
    man_text = open(man_path, encoding="utf-8").read() if os.path.exists(man_path) else ""
    want = floor.residue_region(spec_text, man_text, floor.read_models(ROOT), floor.model_facts_all(ROOT))
    if m.group(1) != want:
        return ["tcb-residue: TCB.md's residue region is not what the spec and the committed floor "
                "manifest say -- regenerate it (bootstrap/harness/tcb_floor.py --write)"]
    return []


def check_tcb_callers_current(doc=None, ft=None, spec_text=None):
    """TCB.md SS4d is generated (1.5.6c step 3; leads E-1 and E-2): per section
    that has rows and assumes something of its caller, the callers a row covers
    and the callers nothing does -- read from the floor's own calls and its own
    `define` lines and from the spec. A caller added to the floor, a symbol
    exported, a section that gains an assumption: the document moves with it,
    or the run is red. The twin is `npkg/floor.npk`'s `tcb_callers_current`.
    (The three texts are parameters for the self-check alone; a run reads the tree.)"""
    import floor
    if doc is None:
        path = os.path.join(ROOT, "meta", "specs", "TCB.md")
        doc = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    m = re.search(r"<!-- BEGIN floor-callers -->\n(.*?)\n<!-- END floor-callers -->", doc, re.S)
    if not m:
        return ["tcb-callers: TCB.md has no marked floor-callers region"]
    if spec_text is None:
        spec_path = os.path.join(ROOT, "runtime", "npkrt.spec")
        spec_text = open(spec_path, encoding="utf-8").read() if os.path.exists(spec_path) else ""
    if ft is None:
        ft = open(RUNTIME_LL, encoding="utf-8").read()
    if m.group(1) != floor.callers_region(ft, spec_text):
        return ["tcb-callers: TCB.md's callers region is not what the floor and the spec say -- "
                "regenerate it (bootstrap/harness/tcb_floor.py --write)"]
    return []


def check_tcb_syscalls_current():
    """TCB.md's SYSCALL table is generated too (1.5.6 step 6, D-288 §2.8):
    every symbol that issues or reaches a syscall, with its direct numbers
    and its transitive set, straight from runtime/npkrt.ll. A syscall added
    to the floor without the document moving is a stale claim about the one
    boundary the kernel is trusted across; a number the table cannot name is
    a kernel-effect row the translator is missing."""
    import floor
    path = os.path.join(ROOT, "meta", "specs", "TCB.md")
    if not os.path.exists(path):
        return ["tcb-syscalls: meta/specs/TCB.md is missing"]
    doc = open(path, encoding="utf-8").read()
    m = re.search(r"<!-- BEGIN floor-syscalls -->(.*?)<!-- END floor-syscalls -->", doc, re.S)
    if not m:
        return ["tcb-syscalls: TCB.md has no marked floor-syscalls region"]
    ft = open(RUNTIME_LL, encoding="utf-8").read()
    fails = floor.check_syscall_names(ft)
    have = [l for l in m.group(1).splitlines() if l.startswith("| `@")]
    want = floor.syscall_rows(ft, _floor_classes())
    for row in sorted(set(want) - set(have))[:10]:
        fails.append("tcb-syscalls: TCB.md's table lacks the row: %s" % row)
    for row in sorted(set(have) - set(want))[:10]:
        fails.append("tcb-syscalls: TCB.md's table carries a row the floor does not say: %s" % row)
    return fails


def check_floor_models_current():
    """THE CORRESPONDENCE BELT (1.5.6 step 5, D-289 §2.7): every protocol model
    under runtime/models/ names blocks the floor has, and every atomic
    operation or syscall of a symbol any model names sits in a block some
    step names. The rules and findings are `floor.py`'s (`check_models`);
    `npkg/floor_model.npk`'s `floor_models_current` is the twin."""
    import floor
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        ft = fh.read()
    models = floor.read_models(ROOT)
    if not models:
        return ["floor: runtime/models holds no model -- the floor's protocol models are part of the tree (D-289)"]
    return floor.check_models(ft, models, "floor")


def check_floor_models_explicit():
    """THE MODELS' SECOND READING (1.5.6b step 4d; D-295): every protocol model's
    WHOLE reachable state space searched -- no depth bound, no preemption bound,
    no solver. A bad state reachable anywhere, a control whose bad state is not
    reachable inside the model's bounds, a step a variable's range blocks, a
    model too large to finish or one the reader cannot read: each fails by
    name. The solver's rows stay; the run is green only when BOTH readings
    hold, which is the disagreement check. `floor.check_models_explicit` has
    the rules; `npkg/floor_explore.npk`'s `floor_models_explicit` is the twin."""
    import floor
    return floor.check_models_explicit(ROOT, "floor")


def check_tcb_floor_current():
    """TCB.md's enumeration of the floor is GENERATED, never hand-maintained
    (P-26, 1.5.0): the table's symbol and class columns must equal what the
    classifier computes from runtime/npkrt.ll today, and -- since 1.5.6 step 3
    (D-288 §2.10) -- its DISPOSITION column what runtime/npkrt.spec and the
    committed runtime/npkrt.obligations say: `trusted (inline asm)`,
    `specified (N discharged, M residue)`, the residue and boundary
    sentences, the class default for a symbol no section names yet. A symbol
    added, removed, reclassified or whose disposition drifted from its rows
    without the table moving is a stale TCB claim -- the one table an auditor
    reads first. `bootstrap/harness/tcb_floor.py --write` regenerates it."""
    import floor
    path = os.path.join(ROOT, "meta", "specs", "TCB.md")
    if not os.path.exists(path):
        return ["tcb-floor: meta/specs/TCB.md is missing"]
    doc = open(path, encoding="utf-8").read()
    m = re.search(r"<!-- BEGIN floor-table -->(.*?)<!-- END floor-table -->", doc, re.S)
    if not m:
        return ["tcb-floor: TCB.md has no marked floor-table region"]
    have = [l for l in m.group(1).splitlines() if l.startswith("| `@")]
    spec_path = os.path.join(ROOT, "runtime", "npkrt.spec")
    spec_text = open(spec_path, encoding="utf-8").read() if os.path.exists(spec_path) else ""
    man_path = os.path.join(ROOT, "runtime", "npkrt.obligations")
    man_text = open(man_path, encoding="utf-8").read() if os.path.exists(man_path) else ""
    with open(RUNTIME_LL, encoding="utf-8") as fh:
        asm_names = [s.name for s in floor.asm_symbols(fh.read())]
    want = floor.tcb_rows(spec_text, _floor_classes(), man_text, floor.read_models(ROOT), asm_names)
    fails = []
    for row in sorted(set(want) - set(have))[:10]:
        fails.append("tcb-floor: TCB.md's table lacks the row: %s" % row)
    for row in sorted(set(have) - set(want))[:10]:
        fails.append("tcb-floor: TCB.md's table carries a row the floor, the spec and the manifest do not say: %s" % row)
    return fails


# --- the cost stage (1.5.1b step 0): the allocator's numbers as verdicts -------
#
# WALL-CLOCK IS NEVER A VERDICT (the verify stage's rule for z3, one level
# up). Every number here is the runtime's own count under NPK_HEAP_STATS --
# bytes requested in total, the peak of bytes live, allocations -- which is a
# function of the program's allocation sequence and of nothing else, so the
# same input gives the same numbers on every machine and every run. That is
# what makes "the fix must be a number" checkable: DEF-1 (OPEN_DECISIONS
# §2f) was reported as seconds and resident kilobytes, which move with load.
#
# A unit is one `.toml` under the entry's paths, and its expectation lives
# INSIDE it as everywhere else in the tree (§7.1):
#   kind = "recipe"  one of DEF-1's three shapes, regenerated at N and at
#                    N*scale, compiled by the compiler under test; both ratios
#                    (allocated, peak_live) held to `bound` -- linear is 4
#                    with slack, quadratic is 16
#   kind = "probe"   two programs compiled, linked and RUN; the first's
#                    peak_live held to `bound` times the second's
#   kind = "self"    the compiler's own entry compiled and REPORTED; held to
#                    `ceiling` bytes of peak_live when one is set (0 reports)
# `expect = "fail"` is the NEGATIVE CONTROL, the runner self-check's
# discipline (D-237): the bound must be VIOLATED, which proves the instrument
# bites before the fix exists -- and the day the fix lands the unit fails,
# loudly, until its row is removed in the commit that made it pass. `until`
# names that commit. Every compile and run must exit 0: a fast failure looks
# like a fast compile (the reporter's own trap), so a point is a point only
# at exit 0. Seconds print beside the numbers as colour, never as a verdict.

COST_KINDS = ("recipe", "probe", "self")
COST_RECIPES = ("fixed-array", "statements", "literal")
COST_KEYS = {"recipe": ("kind", "recipe", "n", "scale", "bound", "expect", "until"),
             "probe": ("kind", "program", "against", "bound", "expect", "until"),
             "self": ("kind", "entry", "ceiling", "expect")}
HEAP_LINE_RE = re.compile(r"^heap: allocated=(\d+) peak_live=(\d+) count=(\d+)$")

# The wrapper every recipe carries: a `failsafe` naming every reachable
# identity (REACH-002 otherwise) and still carrying `(*)` (PICK-003).
COST_FAILSAFE = """func:failsafe = int32(Error:e) {
    pick (e) {
        (HeapBadRequest) { exit 91i32; },
        (HeapOom)        { exit 92i32; },
        (IntOverflow)    { exit 93i32; },
        (OutOfBounds)    { exit 94i32; },
        (Unreachable)    { exit 95i32; },
        (WildLeak)       { exit 96i32; },
        (StackExhausted) { exit 99i32; },
        (MachineFault)   { exit 99i32; },
        (DecreasesViolated) { exit 99i32; },
        (*)              { exit 99i32; }
    }
    exit 9i32;
};
"""


def cost_recipe_text(recipe, n, modname):
    """DEF-1's three shapes, byte for byte the workbench's recipes
    (`nitpick-time/tests/probe/defect/README.md`, commit 8066e62) inside the
    program wrapper. `npkg/suites.npk`'s `cost_recipe` writes the same text."""
    if recipe == "fixed-array":
        # N rows of `{ int64; int32 }` in one module-level `fixed` array --
        # TM-007's compiled tzdb shape; `main` never reads it (the cost is in
        # the declaration, measured).
        e = -2208988800
        rows = ",\n".join("    R{ a: %di64, b: %di32 }"
                          % (e + i * 604800 + (i % 97) * 3600, i % 13)
                          for i in range(n))
        decl = "struct:R = { int64:a; int32:b; };\nfixed R[%d]:T = [\n%s\n];\n" % (n, rows)
        main = "func:main = int32(cstring[]:_~argv) {\n    exit 0i32;\n};\n"
    elif recipe == "statements":
        # N statements in one body; every `+` is a D-210 overflow guard and
        # so a D-179 trap site -- the site table grows with N.
        body = "\n".join("    acc = acc + %di64;" % (i % 7) for i in range(n))
        decl = ""
        main = ("func:main = int32(cstring[]:_~argv) {\n    int64:acc = 0i64;\n%s\n"
                "    if (acc < 0i64) { exit 1i32; }\n    exit 0i32;\n};\n" % body)
    else:
        # N bytes in one string literal (the escaper walks every byte).
        blob = "ab" * (n // 2)
        decl = 'fixed string:BLOB = "%s";\n' % blob
        main = ("func:main = int32(cstring[]:_~argv) {\n"
                "    if (BLOB.len != %di64) { exit 1i32; }\n    exit 0i32;\n};\n" % len(blob))
    return "mod:%s;\n%s%s%s" % (modname, decl, main, COST_FAILSAFE)


def read_cost_unit(path):
    """One unit, validated STRICTLY (the manifest's discipline: a key the
    schema lacks, a kind or recipe nobody implements, a bound that is not a
    positive integer, an expected failure with no `until`, an `until` on an
    expected pass -- each refused by name). Returns (unit, problem)."""
    try:
        with open(path, "rb") as fh:
            d = tomllib.load(fh)
    except (tomllib.TOMLDecodeError, OSError) as e:
        return None, "not a readable TOML unit: %s" % e
    kind = d.get("kind")
    if kind not in COST_KINDS:
        return None, "`kind` must be one of %s" % ", ".join(COST_KINDS)
    keys = COST_KEYS[kind]
    for k in d:
        if k not in keys:
            return None, ("`%s` is not a key a %s unit has; the keys are %s"
                          % (k, kind, ", ".join(keys)))
    for k in keys:
        if k != "until" and k not in d:
            return None, "a %s unit needs `%s`" % (kind, k)

    def positive(k):
        v = d[k]
        return isinstance(v, int) and not isinstance(v, bool) and v > 0
    if kind == "recipe":
        if d["recipe"] not in COST_RECIPES:
            return None, "`recipe` must be one of %s" % ", ".join(COST_RECIPES)
        for k in ("n", "scale", "bound"):
            if not positive(k):
                return None, "`%s` must be a positive integer" % k
    elif kind == "probe":
        for k in ("program", "against"):
            if not isinstance(d[k], str) or not d[k]:
                return None, "`%s` must be a repo-relative program path" % k
        if not positive("bound"):
            return None, "`bound` must be a positive integer"
    else:
        if not isinstance(d["entry"], str) or not d["entry"]:
            return None, "`entry` must be a repo-relative source path"
        c = d["ceiling"]
        if not isinstance(c, int) or isinstance(c, bool) or c < 0:
            return None, "`ceiling` must be a non-negative integer (bytes of peak_live; 0 reports only)"
    if d["expect"] not in ("pass", "fail"):
        return None, "`expect` must be \"pass\" or \"fail\""
    if kind == "self" and d["expect"] != "pass":
        return None, "a self unit reports and holds a ceiling; a designed violation is not a thing it has"
    if d["expect"] == "fail" and not (isinstance(d.get("until"), str) and d.get("until")):
        return None, "an expected failure names, in `until`, the commit that removes it"
    if d["expect"] == "pass" and "until" in d:
        return None, "`until` belongs to an expected failure"
    return d, None


def heap_stats_of(stderr_text):
    """The runtime's `heap:` line as (allocated, peak_live, count), or None."""
    for line in reversed(stderr_text.splitlines()):
        m = HEAP_LINE_RE.match(line.strip())
        if m:
            return tuple(int(x) for x in m.groups())
    return None


def run_under_stats(argv, timeout):
    """Run `argv` from the tree root with NPK_HEAP_STATS in the environment,
    stdout discarded. Returns (returncode or None on a timeout, the stats or
    None, stderr text, seconds)."""
    env = dict(os.environ)
    env["NPK_HEAP_STATS"] = "1"
    t0 = time.monotonic()
    try:
        r = subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                           cwd=ROOT, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, "did not terminate in %d s" % timeout, time.monotonic() - t0
    err = r.stderr.decode("utf-8", "replace")
    return r.returncode, heap_stats_of(err), err, time.monotonic() - t0


def cost_point(argv, name, what, timeout):
    """One measured point: exit 0 and a `heap:` line, or the reason it is not
    a point. Returns (fails, stats, seconds)."""
    rc, stats, err, secs = run_under_stats(argv, timeout)
    if rc is None:
        return ["%s: %s: %s" % (name, what, err)], None, secs
    if rc == 3:
        return ["%s: %s: TRAPPED (exit 3) -- a defect, not a measurement: %s"
                % (name, what, err.strip().replace("\n", ", ")[:200])], None, secs
    if rc != 0:
        first = next((l for l in err.splitlines() if l.strip()), "")
        return ["%s: %s: exited %d (%s) -- a fast failure looks like a fast "
                "compile, so a point is only a point at exit 0"
                % (name, what, rc, first.strip()[:160])], None, secs
    if stats is None:
        return ["%s: %s: exit 0 but no `heap:` line on stderr -- the floor this "
                "binary was linked against carries no NPK_HEAP_STATS instrument"
                % (name, what)], None, secs
    return [], stats, secs


def cost_stats_text(stats, secs):
    return "allocated=%d peak_live=%d count=%d (%.2fs)" % (stats[0], stats[1], stats[2], secs)


def cost_judge(u, held, name, what):
    """The verdict against the unit's expectation. `held` is whether the bound
    held; `what` says what was measured, for the message."""
    if u["expect"] == "pass":
        if held:
            return []
        return ["%s: the bound (x%d) is VIOLATED: %s" % (name, u["bound"], what)]
    if held:
        return ["%s: expected the bound (x%d) to be violated until %s, and it HELD "
                "(%s) -- the fix has landed, or the instrument stopped biting: remove "
                "`expect = \"fail\"` in the commit that made it pass"
                % (name, u["bound"], u["until"], what)]
    return []


def run_cost_recipe(u, name, tmp):
    points = []
    for n in (u["n"], u["n"] * u["scale"]):
        mod = "cost_%s_%d" % (u["recipe"].replace("-", "_"), n)
        cdir = os.path.join(tmp, "cost")
        os.makedirs(cdir, exist_ok=True)
        path = os.path.join(cdir, mod + ".npk")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(cost_recipe_text(u["recipe"], n, mod))
        fails, stats, secs = cost_point([COMPILER, path], name,
                                        "%s at N=%d" % (u["recipe"], n), 1800)
        if fails:
            return fails, "%s: %s at N=%d did not measure" % (name, u["recipe"], n)
        points.append((n, stats, secs))
    (n1, s1, t1), (n2, s2, t2) = points
    ra = s2[0] / float(s1[0]) if s1[0] else float("inf")
    rp = s2[1] / float(s1[1]) if s1[1] else float("inf")
    held = s2[0] <= u["bound"] * s1[0] and s2[1] <= u["bound"] * s1[1]
    what = ("N=%d -> %d: allocated x%.2f, peak_live x%.2f" % (n1, n2, ra, rp))
    report = ("%s: %s N=%d %s; N=%d %s; %s (bound x%d, expect %s%s)"
              % (name, u["recipe"], n1, cost_stats_text(s1, t1), n2, cost_stats_text(s2, t2),
                 what[what.index(":") + 2:], u["bound"], u["expect"],
                 (" until " + u["until"]) if u["expect"] == "fail" else ""))
    return cost_judge(u, held, name, what), report


def run_cost_probe(u, name, tmp):
    measured = []
    for key in ("program", "against"):
        rel = u[key]
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            return ["%s: `%s` names %s, which does not exist" % (name, key, rel)], name
        base = os.path.join(tmp, "cost_" + os.path.basename(rel).replace(".", "_"))
        fails = emit_and_link(COMPILER, path, name + " (" + rel + ")", base, tmp)
        if fails:
            return fails, "%s: %s did not build" % (name, rel)
        fails, stats, secs = cost_point([base], name, rel + " (run)", 600)
        if fails:
            return fails, "%s: %s did not measure" % (name, rel)
        measured.append((rel, stats, secs))
    (r1, s1, t1), (r2, s2, t2) = measured
    rp = s1[1] / float(s2[1]) if s2[1] else float("inf")
    held = s1[1] <= u["bound"] * s2[1]
    what = "peak_live(%s) is x%.2f peak_live(%s)" % (r1, rp, r2)
    report = ("%s: %s %s; %s %s; %s (bound x%d, expect %s%s)"
              % (name, r1, cost_stats_text(s1, t1), r2, cost_stats_text(s2, t2), what,
                 u["bound"], u["expect"],
                 (" until " + u["until"]) if u["expect"] == "fail" else ""))
    return cost_judge(u, held, name, what), report


def run_cost_self(u, name, tmp):
    # ABSOLUTE, as npkg's `in_root` passes it: the two runners then hand the
    # compiler the same spelling and report the same words (D-236 renders the
    # site paths relative either way; the argument's length still reaches the
    # source manager's own strings).
    fails, stats, secs = cost_point([COMPILER, os.path.join(ROOT, u["entry"])], name,
                                    "the compiler over " + u["entry"], 3600)
    if fails:
        return fails, "%s: %s did not measure" % (name, u["entry"])
    report = "%s: %s %s" % (name, u["entry"], cost_stats_text(stats, secs))
    if u["ceiling"] == 0:
        return [], report + " (reported; no ceiling yet)"
    report += " (ceiling %d)" % u["ceiling"]
    if stats[1] > u["ceiling"]:
        return ["%s: the compiler over %s peaks at %d bytes live, over its ceiling of %d "
                "-- a memory regression in the compiler's own build"
                % (name, u["entry"], stats[1], u["ceiling"])], report
    return [], report


def stage_cost(t, s):
    """`cost`: the allocator's own numbers, per unit file, as verdicts; the
    numbers themselves print here so the run's log carries the measurement."""
    units = files_of(t, suffix=".toml")
    n = 0
    confirmed = 0
    for p in units:
        name = os.path.relpath(p, ROOT)
        u, problem = read_cost_unit(p)
        n += 1
        if problem:
            s.failures += record_verdict(t["name"], name, ["%s: %s" % (name, problem)])
            continue
        if u["kind"] == "recipe":
            fails, report = run_cost_recipe(u, name, s.tmp)
        elif u["kind"] == "probe":
            fails, report = run_cost_probe(u, name, s.tmp)
        else:
            fails, report = run_cost_self(u, name, s.tmp)
        s.failures += record_verdict(t["name"], name, fails)
        print("  %-11s %s" % (t["name"], report))
        if u["expect"] == "fail" and not fails:
            confirmed += 1
    print("  %-11s %2d cost unit(s) under NPK_HEAP_STATS -- the allocator's own "
          "numbers, never the clock; %d designed failure(s) confirmed (the instrument bites)"
          % (t["name"], n, confirmed))


def run_stage(t, s, only):
    """Dispatch on the entry's stage. `compile` is the only stage `--only` can
    select; a filtered run skips every other stage, saying so -- today's
    behaviour, by stage rather than by position in this file."""
    stage = t["stage"]
    if stage == "compile":
        stage_compile(t, s, only)
    elif stage == "parse":
        stage_parse(t, s)
    elif stage == "resolve":
        stage_rejection(t, s, "resolve_check")
    elif stage == "check":
        stage_rejection(t, s, "check")
    elif stage == "accept":
        stage_accept(t, s)
    elif stage == "object":
        stage_object(t, s)
    elif stage == "fixture":
        stage_fixture(t, s)
    elif stage == "program":
        stage_program(t, s)
    elif stage == "runtime":
        stage_runtime(t, s)
    elif stage == "verify":
        stage_verify(t, s)
    elif stage == "cost":
        stage_cost(t, s)
    elif stage == "explore":
        stage_explore(t, s)
    else:
        # load_targets refused everything else before any test ran.
        raise AssertionError("unknown stage reached run_stage: %s" % stage)


USAGE = """usage: python3 bootstrap/harness/harness.py [--only SUBSTR]...

  (no arguments)    run everything -- the only run whose result means the suite
                    is green, and the only kind to commit on
  --only SUBSTR     run only the compile-stage tests whose repo-relative path
                    contains SUBSTR. Repeatable. Skips every other stage and
                    every whole-suite check, and says so.
  --verdicts PATH   also write every unit's verdict, one
                    `STATUS<TAB>suite<TAB>name<TAB>message` per line -- the
                    list the parity stage diffs against `npkg test --verdicts`
  -h, --help        this"""


class Options:
    def __init__(self):
        self.only = []
        self.help = False
        self.error = None
        self.verdicts = None


def parse_args(args):
    """Hand-rolled rather than argparse, for the same reason everything else here
    is: this file is throwaway and its replacement (`npkg test`) will not inherit
    a line of it. Two flags do not justify a dependency on argparse's behaviour
    around abbreviation and prefix matching, which is exactly the kind of thing
    that makes `--onl` silently mean something."""
    o = Options()
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-h", "--help"):
            o.help = True
        elif a == "--only":
            i += 1
            if i >= len(args):
                o.error = "--only needs a substring to match test paths against"
                return o
            o.only.append(args[i])
        elif a.startswith("--only="):
            value = a[len("--only="):]
            if not value:
                o.error = "--only= needs a substring after the `=`"
                return o
            o.only.append(value)
        elif a == "--verdicts":
            i += 1
            if i >= len(args):
                o.error = "--verdicts needs a path to write the verdict list to"
                return o
            o.verdicts = args[i]
        else:
            o.error = "unknown argument: %s" % a
            return o
        i += 1
    return o


def main(argv):
    opts = parse_args(argv[1:])
    if opts.error:
        print("%s\n\n%s" % (opts.error, USAGE))
        return 2
    if opts.help:
        print(USAGE)
        return 0
    filtering = bool(opts.only)

    targets, problem = load_targets()
    if problem:
        print(problem)
        return 2
    if not targets:
        print("no [[test]] targets in nitpick.toml")
        return 2
    nofile, problem = load_nofile_ceiling()
    if problem:
        print(problem)
        return 2
    problem = apply_nofile_ceiling(nofile)
    if problem:
        print(problem)
        return 2

    if filtering:
        print("PARTIAL RUN -- matching %s" % ", ".join(repr(s) for s in opts.only))

    tools = shutil.which("llc") and shutil.which("ld.lld")
    tmp = tempfile.mkdtemp(prefix="npk-harness-")
    if tools:
        r = subprocess.run(["llc"] + LLC_FLAGS + [
                            RUNTIME_LL, "-o", os.path.join(tmp, "npkrt.o")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("runtime floor did not compile: %s" % r.stderr.strip()[:200])
            return 1
        # THE BUILDER, THEN THE COMPILER UNDER TEST (D-203/D-205, 1.4.6).
        # Before any suite, because everything below asserts against the
        # compiler this pair produces -- and because a snapshot that cannot
        # build the current `src/` is D-205's rule being broken, which should
        # be the first thing the run says rather than the last.
        global BUILDER, COMPILER
        BUILDER = build_builder(tmp)
        if not os.path.exists(str(BUILDER)):
            print("the committed builder is unusable: %s" % BUILDER)
            return 1
        COMPILER = build_tool(tmp, tools, EMIT_CHECK, "npkc")
        if not COMPILER or not os.path.exists(str(COMPILER)):
            print("the snapshot could not build src/npkc.npk -- D-205: `src/` "
                  "may not use a construct its builder cannot compile. "
                  "Refresh the snapshot first (bootstrap/seed/README.md): %s"
                  % COMPILER)
            return 1
        print("  %-11s snapshot -> builder -> npkc (D-205)" % "builder")
        print("  %-11s soft RLIMIT_NOFILE %d (nitpick.toml [limits] nofile): "
              "every tool and program this run spawns inherits it"
              % ("limits", nofile))

    s = Session(tmp, tools)
    failures = s.failures

    # THE TOOLCHAIN FIRST (D-204, 1.4.5). It gates everything below that
    # assembles or links, and a version mismatch explains a byte-difference
    # that would otherwise look like a compiler defect -- so it is worth
    # knowing before an hour of evidence gets collected under the wrong tools.
    # (It stood after the compile targets until 1.4.8b; the table put every
    # suite in one loop, and the pin belongs before the loop.)
    if not filtering:
        failures += check_toolchain_pin()
        failures += check_datalayout_pin()
        failures += check_verify_pin()

    # EVERY SUITE, IN MANIFEST ORDER (D-238, 1.4.8b). The table in nitpick.toml
    # is the one list of what runs; `npkg test` reads the same table, and the
    # parity stage below diffs the two runners' verdicts unit for unit. A
    # filtered run touches the compile-stage entries only: the other stages
    # ask questions about the sources as a set -- does every file parse, is
    # every rejection exact -- which a subset cannot answer, so `--only` skips
    # them and says so.
    for t in targets:
        if filtering and t["stage"] != "compile":
            continue
        run_stage(t, s, opts.only)
    total = s.total
    available = s.available

    # A FILTER THAT MATCHES NOTHING IS AN ERROR, not a pass. `--only tpye_stmt`
    # otherwise reports `ok 0 test(s) passed` and reads exactly like success --
    # the one outcome a filter must never be able to produce.
    if filtering and total == 0:
        shutil.rmtree(tmp, ignore_errors=True)
        print("\nno test matched %s -- nothing ran"
              % ", ".join(repr(s) for s in opts.only))
        return 2

    # THE WHOLE-SUITE CHECKS, and they are all-or-nothing by nature: each asks a
    # question about the sources as a set -- is every node kind reachable from
    # SOME rule, does every file parse -- which a subset cannot answer. Running
    # them over whatever `--only` happened to match would give an answer to a
    # question nobody asked, so a filtered run does not run them at all.
    #
    # They are also where most of the minutes go, which is the cost `--only`
    # exists to avoid.
    if not filtering:
        failures += check_kinds_reachable()
        failures += check_kinds_typed()
        failures += check_kinds_lowered_or_refused()
        failures += check_rest_groups_agree()
        failures += check_codes_tested()
        failures += check_codes_centralised()
        failures += check_no_kind_literals()
        failures += check_identity_by_decl()
        failures += check_slot_sites_agree()
        failures += check_type_walkers_total()
        failures += check_decl_flags_unique()
        failures += check_fit_sites_ask()
        failures += check_wild_kind_tables()
        failures += check_generated_current()
        failures += check_len_ceiling_agree()
        failures += check_one_renderer()
        failures += check_rung_names_open_cycle()
        failures += check_runtime_sigs_agree()
        failures += check_builtin_sig_texts()
        failures += check_obligation_kinds_agree()
        failures += check_tcb_floor_current()
        failures += check_floor_shared_current()
        failures += check_floor_stack_current()
        failures += check_floor_reserve_current()
        failures += check_floor_models_current()
        failures += check_floor_models_explicit()
        failures += check_tcb_syscalls_current()
        failures += check_tcb_residue_current()
        failures += check_tcb_callers_current()

        # The two standalone instruments that were wired to NOTHING until
        # 1.4.1 (found by the 1.4.0 survey): the harness's own self-check
        # (BUILD_REFERENCE §7.1 -- a suite that only agrees with what it is
        # handed is worse than no suite) and the token-table-vs-grammar diff.
        # Run as subprocesses so each stays independently runnable; output
        # surfaces only on failure.
        for script, what in (("spec_coverage.py", "spec-coverage"),
                             ("suspend_walk.py", "suspend-walk"),
                             ("suspend_emission.py", "suspend-emission"),
                             ("assign_fields.py", "assign-fields"),
                             ("selfcheck.py", "harness-selfcheck")):
            env = dict(os.environ)
            if COMPILER:
                env["NPK_SELFCHECK_COMPILER"] = str(COMPILER)
            r = subprocess.run(
                [sys.executable, os.path.join(ROOT, "bootstrap", "harness",
                                              script)],
                capture_output=True, text=True, cwd=ROOT, env=env)
            if r.returncode != 0:
                failures.append("%s: %s exited %d:\n%s"
                                % (what, script, r.returncode,
                                   (r.stdout + r.stderr).strip()))

        # REPORTED, never failing (0.9.1): stale-decision candidates need a
        # human eye -- but silence would be the lint not existing, so the count
        # prints on every full run and the list prints when non-empty.
        stale = check_decisions_current()
        if stale:
            print("  decisions-current: %d candidate(s) for the doc-sync pass:"
                  % len(stale))
            for c in stale:
                print("    ~ %s" % c)

        # THE SUITES RAN ABOVE, from the manifest (D-238). What follows are the
        # whole-tree instruments that are not suites and stay the harness's
        # until the SWITCH: the `never fails` twins, the fixpoint, the
        # reproducibility legs, the absent-fact flip, and parity with npkg.
        ec = COMPILER

        # THE FLOOR IS HELD TO THE SAME BAN as every emission (D-218.10): it
        # is linked into every artifact, including the one that ships.
        # ...AND TO D-173 (DEF-53, 1.5.6b): every alloca in its entry block. The
        # rule was settled at 1.0.9a for the EMITTER and held over every emitted
        # module since -- and never pointed at the hand-written floor, where
        # eight of fifteen allocas sat outside their entry blocks and two of
        # them inside loops (16 bytes of stack per pinged task in
        # `npk_windup_all`, per futex return in `npk_thread_join`). A rule
        # written for one spelling is owed to the other.
        with open(RUNTIME_LL, encoding="utf-8") as fh:
            floor_text = fh.read()
        failures += check_no_undef(floor_text, "runtime/npkrt.ll")
        failures += check_allocas_hoisted(floor_text, "runtime/npkrt.ll")
        # ...AND STATES THE PINNED LAYOUT AND TRIPLE (E-8, D-322 (5); 1.6.1
        # step 1), as every emission does: the floor is linked into every
        # artifact, and an artifact whose emitted half states its layout while
        # its hand-written half inherits one at link time is two spellings of
        # one fact.
        failures += check_module_header(floor_text, "runtime/npkrt.ll")



        # D-163 IS INERT IN THE BACKEND (1.1.0): the twin programs under
        # conformance/nf_twin/ differ only in their `never fails` clauses
        # and must emit byte-identical IR -- the contract is a checked
        # claim, never a codegen hint.
        #
        # COMPILED AT THE SAME PATH, one after the other. Their own file
        # names are part of the emission -- D-179's site table records the
        # path a trap was stamped at -- so from 1.4.2b, when D-210's
        # overflow guard gave these twins their first stamped site, the
        # `with/` and `without/` directory names were the whole diff and
        # the check reported that `never fails` had changed the IR. It had
        # not; the fixture's own layout had. Copying each twin to one path
        # keeps the comparison about the clause and nothing else, without
        # eliding anything from the text.
        twa = os.path.join(ROOT, "tests", "conformance", "nf_twin",
                           "with", "nf_inert.npk")
        twb = os.path.join(ROOT, "tests", "conformance", "nf_twin",
                           "without", "nf_inert.npk")
        twdir = os.path.join(tmp, "nf_twin")
        os.makedirs(twdir, exist_ok=True)
        twone = os.path.join(twdir, "nf_inert.npk")
        shutil.copyfile(twa, twone)
        ra = subprocess.run([ec, twone], capture_output=True, text=True,
                            cwd=ROOT)
        shutil.copyfile(twb, twone)
        rb = subprocess.run([ec, twone], capture_output=True, text=True,
                            cwd=ROOT)
        if ra.returncode != 0 or rb.returncode != 0:
            failures.append("nf_twin: a twin failed to emit "
                            "(with=%d, without=%d)"
                            % (ra.returncode, rb.returncode))
        elif ra.stdout != rb.stdout:
            failures.append("nf_twin: `never fails` changed the emitted "
                            "IR -- D-163 is a checked claim, not a "
                            "codegen hint")
        else:
            failures += check_no_undef(ra.stdout, "nf_twin/nf_inert.npk")
            print("  %-11s the `never fails` twins emit byte-identical IR"
                  % "nf-inert")


        # --- THE SELF-CHECK AND THE FIXPOINT (0.8.1) --------------------
        #
        # npkc compiles ITSELF: the whole compiler graph through its own
        # frontend, its own analyses, and its own emitter. The emitted IR is
        # assembled and linked into STAGE 1 -- a compiler with no seed in it
        # -- and stage 1 emits the compiler again. The two emissions must be
        # BYTE-IDENTICAL (D-078/D-202): the self-hosting fixpoint (cycle
        # 1.4; "1.2" under the numbering when this first closed at 0.8.1),
        # run as a standing instrument from that day. A drift here is
        # either nondeterminism or a semantic divergence between what the
        # seed built and what the compiler builds -- both are stop-the-line.
        # Stage 1 is emitted THROUGH `-o` — the flag's standing coverage is
        # its most important consumer — and stage 2 through stdout, so both
        # delivery paths are exercised and then compared byte-for-byte.
        s1 = os.path.join(tmp, "stage1")
        r = subprocess.run([ec, os.path.join(ROOT, "src", "npkc.npk"),
                            "-o", s1 + ".ll"],
                           capture_output=True, timeout=600)
        if r.returncode != 0 or not os.path.exists(s1 + ".ll"):
            got = r.stderr.decode("utf-8", "replace").strip()[:400]
            failures.append("npkc cannot compile ITSELF (via -o): %s" % got)
            print("  %-11s self-check FAILED" % ("selfhost",))
        elif r.stdout:
            failures.append("npkc -o wrote the IR to a file AND to stdout -- "
                            "one delivery, not two")
            print("  %-11s self-check FAILED" % ("selfhost",))
        else:
            with open(s1 + ".ll", "rb") as fh:
                stage1_ir = fh.read()
            ok = True
            # THE EMISSION IS PATH-FREE (D-236, 1.4.8). This compiler was
            # invoked with an ABSOLUTE `src/npkc.npk`, and every source path
            # in its site table must still render relative to the manifest
            # root. Before D-236 this leaked 1,479 of 1,637 rows, and the
            # `repro` stage below could not see it -- its two cwds agree by
            # construction when the argument is absolute. H9's leg, measuring
            # at last; the committed-snapshot guard further down stays as the
            # belt over the artifact.
            absfresh = len(re.findall(
                r'^@npk\.sitep\.\d+ = internal constant \[\d+ x i8\] c"/',
                stage1_ir.decode("utf-8", "replace"), re.M))
            if absfresh:
                failures.append(
                    "selfhost: the compiler's own emission carries %d ABSOLUTE "
                    "source paths in its site table -- D-236 says every path "
                    "renders relative to the manifest root whatever the "
                    "argument's spelling, so the emission depended on how the "
                    "compiler was invoked" % absfresh)
                ok = False
            # THE COMPILER'S OWN OUTPUT IS THE BIGGEST MODULE IT EMITS, so
            # it is the one where a duplicate symbol is hardest to read off
            # an llc error. Checked here first, in the compiler's terms.
            dupes = check_symbols_unique(
                stage1_ir.decode("utf-8", "replace"), "stage1.ll")
            if dupes:
                failures += dupes
                ok = False
            # D-173's defect was the SEED-BUILT npkc segfaulting on a
            # large input -- yet until 1.4.1 the alloca-hoisting pin ran
            # only on the little per-program emissions, never on the one
            # module big enough to overflow: the compiler's own.
            hoist = check_allocas_hoisted(
                stage1_ir.decode("utf-8", "replace"), "stage1.ll")
            if hoist:
                failures += hoist
                ok = False
            nu = check_no_undef(stage1_ir.decode("utf-8", "replace"), "stage1.ll")
            if nu:
                failures += nu
                ok = False
            rr = subprocess.run(["llc"] + LLC_FLAGS + [s1 + ".ll", "-o", s1 + ".o"],
                                capture_output=True, text=True)
            if rr.returncode != 0:
                first = next((l for l in rr.stderr.splitlines()
                              if "error" in l), rr.stderr)
                failures.append("llc rejected the SELF-EMITTED compiler: %s"
                                % first.strip()[:160])
                ok = False
            if ok:
                failures += check_zero_dependency(
                    s1 + ".o", runtime_allowlist(), "stage1.o")
                # The runtime itself may need exactly TWO symbols: `main`
                # and `npk_failsafe` -- the program's entry and its
                # controlled-shutdown handler (D-013 makes failsafe
                # mandatory, D-142 routes runtime traps through it).
                # Anything else in npkrt's undefined set means the runtime
                # is not the floor -- it is standing on something.
                failures += check_zero_dependency(
                    os.path.join(tmp, "npkrt.o"),
                    {"main", "npk_failsafe"}, "npkrt.o")
                rr = subprocess.run(["ld.lld"] + LLD_FLAGS + ["-o", s1,
                                     s1 + ".o", os.path.join(tmp, "npkrt.o")],
                                    capture_output=True, text=True)
                if rr.returncode != 0:
                    failures.append("stage 1 failed to link: %s"
                                    % rr.stderr.strip()[:160])
                    ok = False
            if ok:
                rr = subprocess.run([s1, os.path.join(ROOT, "src", "npkc.npk")],
                                    capture_output=True, timeout=600)
                if rr.returncode != 0:
                    # THE RETURNCODE IS PART OF THE EVIDENCE: a negative one
                    # is a signal (-11 SIGSEGV), and an empty stderr with a
                    # positive code is a trap that reached failsafe. The
                    # binary is kept for the autopsy.
                    import shutil as _sh
                    _sh.copy(s1, os.path.join(ROOT, ".internal", "s1.failed"))
                    failures.append("STAGE 1 cannot compile the compiler: rc=%d %s"
                                    % (rr.returncode,
                                       rr.stderr.decode("utf-8", "replace")[:300]))
                    ok = False
                elif rr.stdout != stage1_ir:
                    failures.append("THE FIXPOINT DRIFTED: stage 1's emission "
                                    "of the compiler differs from the "
                                    "seed-built compiler's -- nondeterminism "
                                    "or a semantic divergence (D-078)")
                    ok = False
            if ok:
                print("  %-11s stage 1 rebuilt itself byte-identically"
                      % ("selfhost",))
                npoison = len(_POISON_RE.findall(
                    _ir_code_part_all(stage1_ir.decode("utf-8", "replace"))))
                print("  %-11s no `undef` in any emitted .ll, the floor or "
                      "its tests; %d `poison` in the compiler's own emission"
                      % ("undef-ban", npoison))
                # EVERY PRELUDE DEFINE IN THE COMPILER'S OWN IR IS REFERENCED
                # (1.5.2d, D-262 section 1): the trim ran over the compiler
                # itself, and the count it left is the stage's number.
                s1_text = stage1_ir.decode("utf-8", "replace")
                pt = check_prelude_trimmed(s1_text, "the compiler's own IR")
                sd = check_site_table_dense(s1_text, "the compiler's own IR")
                if sd:
                    failures.append(sd[0])
                if pt:
                    failures.append(pt[0])
                else:
                    print("  %-11s every prelude define in the compiler's own "
                          "IR is referenced; %d prelude function(s) kept"
                          % ("prelude-trim",
                             len(_PRELUDE_DEFINE_RE.findall(s1_text))))
                # EVERY MODULE STATES THE PINNED LAYOUT AND TRIPLE (E-8, D-322
                # (5); 1.6.1 step 1): the compiler's own IR here, every emission
                # of the run at its stage, the floor and the shim at theirs; the
                # pin itself was held to `opt`'s derivation at the run's start.
                hd = check_module_header(s1_text, "the compiler's own IR")
                if hd:
                    failures.append(hd[0])
                else:
                    print("  %-11s every module states the pinned layout and "
                          "triple (nitpick.toml [toolchain]); opt derives the "
                          "pinned layout from the triple" % ("datalayout",))

            # --- REPRODUCIBILITY, TESTED (D-204, 1.4.5) --------------
            #
            # The fixpoint above already proves a great deal, but not
            # this: it compares TWO DIFFERENT BINARIES (the seed-built
            # compiler and stage 1), so "byte-identical" there means
            # they agree, not that either one is deterministic. Two
            # hazard classes hide in that gap, and R-4 names both:
            #
            #   H1  run-to-run variation from ASLR and hash iteration
            #       order -- the class with NO controlling flag, where
            #       testing is the only guard.
            #   H9  the build PATH leaking into the artifact. The
            #       compiler embeds source paths for real (D-179's
            #       origin-chain site tables), so this is not a
            #       hypothetical for us.
            #
            # The check: run the SAME binary again on the SAME absolute
            # inputs from a DIFFERENT working directory, and require the
            # same bytes. A difference is one of the two, and the
            # message says how to tell them apart.
            if ok:
                rdir = os.path.join(tmp, "repro-cwd")
                os.makedirs(rdir, exist_ok=True)
                rr = subprocess.run(
                    [ec, os.path.join(ROOT, "src", "npkc.npk")],
                    capture_output=True, timeout=600, cwd=rdir)
                rok = True
                if rr.returncode != 0:
                    failures.append(
                        "repro: the compiler failed when run from a "
                        "different working directory (rc=%d) -- its "
                        "output cannot depend on where it was invoked "
                        "from: %s"
                        % (rr.returncode,
                           rr.stderr.decode("utf-8", "replace")[:300]))
                    rok = False
                elif rr.stdout != stage1_ir:
                    failures.append(
                        "repro: THE EMISSION IS NOT REPRODUCIBLE -- the "
                        "same compiler on the same absolute inputs "
                        "emitted different bytes from a different "
                        "working directory (%s). Either the cwd leaked "
                        "into the artifact (D-204's H9; the site tables "
                        "are the place to look) or the run itself is "
                        "nondeterministic (H1: hash iteration order, an "
                        "address used as a value). Re-run twice from the "
                        "SAME directory to tell which"
                        % first_difference(stage1_ir, rr.stdout))
                    rok = False
                # AND `llc` ITSELF IS DETERMINISTIC on our input: the
                # same .ll assembled twice must give the same object.
                # This is H1 on the backend side, where we have no
                # source to inspect and only the output can answer.
                s1r = s1 + ".repro.o"
                rr = subprocess.run(["llc"] + LLC_FLAGS
                                    + [s1 + ".ll", "-o", s1r],
                                    capture_output=True, text=True)
                if rr.returncode != 0:
                    failures.append("repro: llc failed on the second "
                                    "assembly: %s"
                                    % rr.stderr.strip()[:160])
                    rok = False
                else:
                    with open(s1 + ".o", "rb") as fh:
                        o1 = fh.read()
                    with open(s1r, "rb") as fh:
                        o2 = fh.read()
                    if o1 != o2:
                        failures.append(
                            "repro: llc is not deterministic on this "
                            "input -- the same .ll assembled twice gave "
                            "different objects (%s). The pinned "
                            "toolchain is the first thing to check"
                            % first_difference(o1, o2))
                        rok = False
                # THE COMMITTED SNAPSHOT CANNOT SILENTLY ROT (D-203) -- and
                # what "rot" means here needed correcting at 1.4.6.
                #
                # This was written at 1.4.5 to assert that stage1.ll is
                # byte-identical to the CURRENT emission. That check
                # contradicts D-205: the snapshot refreshes at CYCLE CLOSES,
                # so between refreshes it is legitimately older than `src/`,
                # and demanding byte-equality every run would make a refresh
                # mandatory on every commit that changes any IR. D-202 says
                # the same thing from the other side -- the fixpoint compares
                # two emissions from CURRENT-source compilers precisely so a
                # stale builder is tolerated.
                #
                # The anti-rot property that IS checked, on every run and
                # before anything else, is that the snapshot still BUILDS
                # `src/`: that is run()'s first act now, and a snapshot too
                # old to compile the tree fails there, by name. What remains
                # for here is integrity of the PAIR -- a snapshot edited
                # without restamping, or a STAMP describing a different file.
                snap = os.path.join(ROOT, "bootstrap", "seed", "stage1.ll")
                stamp = os.path.join(ROOT, "bootstrap", "seed", "STAMP")
                if os.path.exists(snap) and os.path.exists(stamp):
                    import hashlib
                    with open(snap, "rb") as fh:
                        snap_ir = fh.read()
                    got = hashlib.sha256(snap_ir).hexdigest()
                    txt = open(stamp, encoding="utf-8").read()
                    m = re.search(r"sha256:\s*([0-9a-f]{64})", txt)
                    mb = re.search(r"bytes:\s*(\d+)", txt)
                    if not m:
                        failures.append(
                            "repro: bootstrap/seed/STAMP carries no sha256 -- "
                            "the stamp IS the snapshot's integrity claim "
                            "(D-203)")
                        rok = False
                    elif m.group(1) != got:
                        failures.append(
                            "repro: bootstrap/seed/stage1.ll does not match its "
                            "STAMP (%s on disk, %s stamped) -- it was changed "
                            "without being restamped, and the stamp is what "
                            "anyone auditing this build has to go on"
                            % (got[:16], m.group(1)[:16]))
                        rok = False
                    if mb and int(mb.group(1)) != len(snap_ir):
                        failures.append(
                            "repro: STAMP says %s bytes and stage1.ll is %d"
                            % (mb.group(1), len(snap_ir)))
                        rok = False
                    # THE SITE TABLE IS PATH-FREE (D-078; D-204's H9). D-179's
                    # site table records each source path AS GIVEN, so a
                    # refresh whose builder was handed an absolute
                    # `src/npkc.npk` embeds the machine's path into every one
                    # of its ~1,500 site constants -- and the fixpoint and the
                    # STAMP both pass, because each compares the emission with
                    # itself. Found at 1.4.7's close by doing exactly that in a
                    # dry run (1,489 of 1,647 rows). Relative paths only; the
                    # pattern is the emitter's own row shape (emit_program.npk).
                    absn = len(re.findall(
                        r'^@npk\.sitep\.\d+ = internal constant \[\d+ x i8\] c"/',
                        snap_ir.decode("utf-8", "replace"), re.M))
                    if absn:
                        failures.append(
                            "repro: bootstrap/seed/stage1.ll embeds %d ABSOLUTE "
                            "source paths in its site table -- it was refreshed "
                            "with an absolute path argument; bootstrap/seed/"
                            "README.md: run from the tree root with "
                            "`src/npkc.npk` spelled relatively" % absn)
                        rok = False
                    # AND THE SNAPSHOT CARRIES NO `undef` (D-218.10, 1.5.0):
                    # it is an emission like any other, and the builder of
                    # every tool. Refreshed at 1.5.0 step 1b from the swept
                    # tree; a refresh from a tree whose emitter regressed
                    # would fail here by name.
                    snu = check_no_undef(snap_ir.decode("utf-8", "replace"),
                                         "bootstrap/seed/stage1.ll")
                    if snu:
                        failures += snu
                        rok = False
                if rok:
                    print("  %-11s emission cwd-independent, llc "
                          "deterministic" % ("repro",))

            # --- AN UNCOMPUTED LAYOUT FACT IS NEVER READ (D-227) --------
            #
            # Layout memoises three facts per struct and enum -- `tt_drops`,
            # `tt_haschan`, `tt_hasborrow` -- as 0 "not computed", 1 "no",
            # 2 "yes", and every reader spells the question `== 2i32`. That
            # makes an ABSENT fact and a FALSE fact the same answer, and the
            # absent one then answers the permissive way: owns nothing, holds
            # no channel, holds no borrow. Those decide TYPE-046's move-only
            # rule, D-215's dyn refusal and D-183's `gives`, so the permissive
            # answer is a rule not enforced.
            #
            # Three defects of that exact shape landed in 1.4.7 -- a tail
            # `tt_grow` never zeroed, a read that beat the computation, and a
            # payload-less enum whose bits were never written at all -- and
            # each was found by FLIPPING the reading and watching what moved.
            # This is that experiment, kept.
            #
            # Build a compiler whose four readers treat 0 as the NON-default
            # answer, and require its emission of the compiler to be
            # byte-identical to the real one. Byte-identity is the strong form:
            # "nothing refused" would miss a 0-bit read whose flipped answer
            # happens to trip no rule, while a changed byte means some query's
            # answer moved, which means some query saw a 0.
            #
            # It costs a build and an emission. The alternative was a permanent
            # trap on a 0 read, which needs a new error identity -- whose cost
            # under D-226 lands on every `failsafe` in the tree -- and turns a
            # regression into a broken compile rather than a failed stage.
            if ok:
                # THE COPY KEEPS THE LAYOUT, because `src/npkc.npk` imports
                # `../lib/nio.npk` -- the one import in `src/` that leaves it.
                # Copying `src/` alone produces a tree whose entry cannot
                # resolve, and this check's own negative control is what found
                # that, by failing to build for a reason that had nothing to do
                # with what it tests.
                strict = os.path.join(tmp, "strict")
                shutil.copytree(os.path.join(ROOT, "src"),
                                os.path.join(strict, "src"))
                shutil.copytree(os.path.join(ROOT, "lib"),
                                os.path.join(strict, "lib"))
                tp = os.path.join(strict, "src", "frontend", "types.npk")
                txt = open(tp, encoding="utf-8").read()
                flipped = 0
                for fn in ("tt_drops", "tt_haschan", "tt_hasborrow",
                           "tt_hasshared"):
                    old = "(raw %s(t, id)) == 2i32" % fn
                    flipped += txt.count(old)
                    txt = txt.replace(old, "(raw %s(t, id)) != 1i32" % fn)
                if flipped != 8:
                    failures.append(
                        "absent-fact: expected 8 memoised-bit readings to "
                        "flip and found %d -- this check has lost its grip on "
                        "the source it is about, which makes it a check that "
                        "passes without testing anything (D-227)" % flipped)
                else:
                    with open(tp, "w", encoding="utf-8") as fh:
                        fh.write(txt)
                    sb = build_tool(tmp, True,
                                    os.path.join(strict, "src", "npkc.npk"),
                                    "npkc-strict")
                    if not sb or not os.path.exists(str(sb)):
                        failures.append("absent-fact: could not build the "
                                        "flipped compiler: %s" % sb)
                    else:
                        rr = subprocess.run(
                            [sb, os.path.join(ROOT, "src", "npkc.npk")],
                            capture_output=True, timeout=600)
                        if rr.returncode != 0:
                            failures.append(
                                "absent-fact: AN UNCOMPUTED LAYOUT FACT IS "
                                "BEING READ (D-227). The compiler built with "
                                "\"not computed\" reading as the non-default "
                                "answer REFUSED its own source (rc=%d), so a "
                                "query somewhere saw a 0 bit: %s"
                                % (rr.returncode,
                                   rr.stderr.decode("utf-8", "replace")[:400]))
                        elif rr.stdout != stage1_ir:
                            failures.append(
                                "absent-fact: AN UNCOMPUTED LAYOUT FACT IS "
                                "BEING READ (D-227). The flipped compiler "
                                "emitted different bytes (%s) -- some query's "
                                "ANSWER changed, which it can only do by "
                                "reading a 0"
                                % first_difference(stage1_ir, rr.stdout))
                        else:
                            print("  %-11s an uncomputed layout fact is never "
                                  "read" % ("absent-fact",))


        # --- THE COMPILER'S OWN OBLIGATIONS (1.5.0, D-218/D-219) -----------
        #
        # The verification leg over the artifact of record: every division
        # site's D-007 pair emitted, decided by the pinned z3 under the
        # pinned profile, held to the committed manifest, and the VERIFIED
        # build shown to rebuild itself. Runs only when the whole fixpoint
        # above held -- it starts from stage 1's bytes.
        if ok:
            failures += check_verify_compiler(tmp, stage1_ir)
            # THE FLOOR'S LEG (1.5.6 step 3, D-288): the floor's rows decided
            # under the same profile and held to their own manifest.
            if Z3_ENABLED:
                failures += check_verify_floor(tmp, tools)

        # --- THE EXPLORED FLOOR (1.5.7 step 0; D-212) ---------------------
        #
        # The real floor transformed by the one transformer, counted here:
        # no step escapes, and the result assembles. Independent of the
        # fixpoint and of the solver; the tool is built with the snapshot.
        failures += check_explore_totality(tmp, tools)

        # --- PARITY WITH `npkg test` (1.4.8, D-206 §5) --------------------
        #
        # SUCCESSION, NOT REPLACEMENT: both runners run over the full tree
        # and their verdicts are diffed unit for unit -- the same suites, the
        # same files, the same pass/fail -- and `npkg build`'s compiler must
        # be the bytes this run built. `npkg` is built by the compiler under
        # test (it is full Nitpick against the compiler's own modules), runs
        # from the manifest root exactly as a user would run it, and writes
        # its verdicts to a file this stage reads back. This stage is what
        # `meta/SWITCH.md` waits on: the harness retires only once parity has
        # held through 1.5, never earlier and never with a gap.
        failures += check_parity(tmp, tools)

    shutil.rmtree(tmp, ignore_errors=True)

    if opts.verdicts:
        with open(opts.verdicts, "w", encoding="utf-8") as fh:
            fh.write(verdicts_text())

    if not tools:
        print("\n  (llc / ld.lld not on PATH -- positive tests were not run)")

    if failures:
        print("\n%d failure(s):" % len(failures))
        for f in failures:
            print("  - %s" % f)
        if filtering:
            print("\n%s" % partial_warning(total, available))
        return 1

    # THE PASSING LINE FOR A FILTERED RUN DOES NOT SAY `ok`. Somebody scrolling
    # back to the bottom of a run reads one line, and "ok N test(s) passed" at the
    # end of a partial run is a false statement about the suite.
    if filtering:
        print("\n%d test(s) matched and passed." % total)
        print(partial_warning(total, available))
        return 0
    print("\nok  %d test(s) passed" % total)
    return 0


# The intermediates every ladder run produces, by their root-relative paths
# (D-265 §3); `build/npkc.opt.ll` joins them only under `[build] opt-level = 2`.
LADDER_INTERMEDIATES = ["build/npkrt.o", "build/builder.o", "build/builder",
                        "build/npkc.ll", "build/npkc.o", "build/npkc"]


def check_ladder_digests(stdout):
    """D-265 §3 (1.5.2g): every `  sha256  <hex>  <n> B  <path>` line `npkg`
    printed for its ladder is held to hashlib over the same file under the
    root; every intermediate the ladder produces must have a line; a line
    for a file the ladder does not produce is a failure too."""
    import hashlib
    fails = []
    seen = {}
    for line in stdout.splitlines():
        if not line.startswith("  sha256 "):
            continue
        parts = line.split()
        if len(parts) >= 3 and parts[1] == "unreadable":
            fails.append("parity: the ladder could not read back %s for its digest" % parts[-1])
            continue
        if len(parts) != 5 or parts[3] != "B" or len(parts[1]) != 64:
            fails.append("parity: the ladder's digest line is not `sha256 <hex> <n> B <path>`: %r" % line)
            continue
        seen[parts[4]] = (parts[1], parts[2])
    for rel in LADDER_INTERMEDIATES:
        if rel not in seen:
            fails.append("parity: `npkg` printed no sha256 line for %s (D-265 §3)" % rel)
            continue
        hexd, n = seen[rel]
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            fails.append("parity: the ladder reported %s and left no such file" % rel)
            continue
        with open(path, "rb") as fh:
            data = fh.read()
        want = hashlib.sha256(data).hexdigest()
        if hexd != want or n != str(len(data)):
            fails.append("parity: the ladder's report of %s (%s..., %s B) differs from the file (%s..., %d B)"
                         % (rel, hexd[:16], n, want[:16], len(data)))
    for rel in sorted(seen):
        if rel not in LADDER_INTERMEDIATES and rel != "build/npkc.opt.ll":
            fails.append("parity: the ladder reported a digest for %s, which is not an intermediate it produces" % rel)
    return fails


def check_parity(tmp, tools):
    """Both runners over the full tree, verdicts diffed run-for-run, and the
    artifact byte-compared (1.4.8 acceptance). Every difference is a named
    failure: a unit one runner has and the other lacks, a unit they judge
    differently, or a compiler whose bytes differ."""
    if not tools or not COMPILER:
        return []
    npkg_src = os.path.join(ROOT, "npkg", "main.npk")
    if not os.path.exists(npkg_src):
        return ["parity: npkg/main.npk is missing -- the build tool is part of the tree (D-206)"]
    # BUILT BY THE COMPILER UNDER TEST, not the snapshot: npkg is not src/ and
    # is bound by nothing but what today's compiler can compile.
    saved = BUILDER
    fails = []
    try:
        globals()["BUILDER"] = COMPILER
        npkg = build_tool(tmp, tools, npkg_src, "npkg")
    finally:
        globals()["BUILDER"] = saved
    if not npkg or not os.path.exists(str(npkg)):
        return ["parity: npkg did not build with the compiler under test: %s" % npkg]
    verdicts = os.path.join(tmp, "npkg.verdicts")
    try:
        r = subprocess.run([npkg, "test", "--verdicts", verdicts],
                           capture_output=True, text=True, timeout=5400, cwd=ROOT)
    except subprocess.TimeoutExpired:
        return ["parity: `npkg test` did not terminate in 90 minutes"]
    if r.returncode == 3:
        return ["parity: `npkg test` TRAPPED (exit 3) -- a defect in npkg:\n%s"
                % (r.stdout + r.stderr).strip()[-2000:]]
    if r.returncode == 2:
        return ["parity: `npkg test` could not run (exit 2):\n%s"
                % (r.stdout + r.stderr).strip()[-2000:]]
    if not os.path.exists(verdicts):
        return ["parity: `npkg test` wrote no verdict file (exit %d):\n%s"
                % (r.returncode, (r.stdout + r.stderr).strip()[-2000:])]
    with open(verdicts, encoding="utf-8") as fh:
        theirs = read_verdicts(fh.read())
    ours = read_verdicts(verdicts_text())
    only_ours = sorted(k for k in ours if k not in theirs)
    only_theirs = sorted(k for k in theirs if k not in ours)
    for k in only_ours[:20]:
        fails.append("parity: the harness ran %s/%s and npkg did not" % k)
    for k in only_theirs[:20]:
        fails.append("parity: npkg ran %s/%s and the harness did not" % k)
    if len(only_ours) > 20 or len(only_theirs) > 20:
        fails.append("parity: %d unit(s) run by one runner only (first 20 of each listed)"
                     % (len(only_ours) + len(only_theirs)))
    differ = 0
    for k in sorted(ours):
        if k in theirs and ours[k][0] != theirs[k][0]:
            differ += 1
            if differ <= 20:
                fails.append("parity: %s/%s -- harness %s, npkg %s%s%s"
                             % (k[0], k[1],
                                "PASS" if ours[k][0] else "FAIL",
                                "PASS" if theirs[k][0] else "FAIL",
                                (": " + ours[k][1][:200]) if ours[k][1] else "",
                                (" / " + theirs[k][1][:200]) if theirs[k][1] else ""))
    if differ > 20:
        fails.append("parity: %d verdict(s) differ (first 20 listed)" % differ)
    # ANY NONZERO EXIT IS A PARITY FAILURE (S-13, 1.5.1). The verdict diff sees
    # only verdict lines; a runner self-check case or a toolchain-pin refusal
    # inside `npkg test` is a `note_failure`, not a verdict, and until 1.5.1 a
    # plain exit 1 was read as "the verdicts will say" -- which is how npkg's
    # copy of the `right_verdict` filename bug (1.5.0's gate run) stayed
    # invisible behind a green parity while the Python self-check caught its
    # twin. Listed AFTER the verdict diff so a failure the verdicts explain is
    # read with them, and a failure they do not explain stands alone.
    if r.returncode != 0:
        fails.append("parity: `npkg test` exited %d -- a failure the verdict "
                     "lines do not carry (a self-check case, a pin, a suite the "
                     "runner refused) or one they do; either way npkg did not "
                     "report a green tree:\n%s"
                     % (r.returncode, (r.stdout + r.stderr).strip()[-2000:]))
    # THE ARTIFACT: `npkg build`'s compiler is this run's compiler, byte for byte.
    built = os.path.join(ROOT, "build", "npkc")
    if not os.path.exists(built):
        fails.append("parity: `npkg test` left no build/npkc behind")
    else:
        with open(built, "rb") as fa, open(COMPILER, "rb") as fb:
            if fa.read() != fb.read():
                fails.append("parity: build/npkc (npkg's) differs from the harness's npkc -- same inputs, same flags, different bytes (D-204/D-206)")
    # THE LADDER'S REPORT (D-265 §3, 1.5.2g): `npkg` prints one `  sha256 ` line
    # per intermediate its ladder produced; each is held to an independent
    # SHA-256 of the same file, so the report cannot name the wrong file or the
    # wrong bytes, and a missing line is a failure by name.
    fails.extend(check_ladder_digests(r.stdout))
    # THE VERIFIED BUILD TOO (1.5.0): `npkg verify` from the manifest root, held
    # to the committed nitpick.obligations exactly as this run's verify stage
    # was, and its verified compiler byte-compared with this run's.
    vfails = []
    if Z3_ENABLED and os.path.exists(os.path.join(ROOT, "nitpick.obligations")):
        try:
            r = subprocess.run([npkg, "verify"], capture_output=True, text=True, timeout=3600, cwd=ROOT)
        except subprocess.TimeoutExpired:
            vfails.append("parity: `npkg verify` did not terminate in an hour")
            r = None
        if r is not None and r.returncode != 0:
            vfails.append("parity: `npkg verify` failed (exit %d):\n%s"
                          % (r.returncode, (r.stdout + r.stderr).strip()[-1500:]))
        elif r is not None:
            theirs_v = os.path.join(ROOT, "build", "verify", "npkc")
            ours_v = os.path.join(tmp, "verify", "npkc.v")
            if not os.path.exists(theirs_v):
                vfails.append("parity: `npkg verify` left no build/verify/npkc behind")
            elif not os.path.exists(ours_v):
                vfails.append("parity: this run built no verified compiler to compare with")
            else:
                with open(theirs_v, "rb") as fa, open(ours_v, "rb") as fb:
                    if fa.read() != fb.read():
                        vfails.append("parity: build/verify/npkc (npkg's verified compiler) differs from the harness's -- same manifest, same inputs, different bytes")
            # THE FLOOR'S ROWS TOO (1.5.6 step 3): the writer built by the
            # compiler under test (inside npkg) and by the snapshot (the
            # harness's tool) must write the same rows.
            for name in ("rows.txt", "index.txt", "controls.txt"):
                theirs_f = os.path.join(ROOT, "build", "verify", "floor", name)
                ours_f = os.path.join(tmp, "verify", "floor", name)
                if not os.path.exists(theirs_f):
                    vfails.append("parity: `npkg verify` left no build/verify/floor/%s behind" % name)
                elif not os.path.exists(ours_f):
                    vfails.append("parity: this run wrote no verify/floor/%s to compare with" % name)
                else:
                    with open(theirs_f, "rb") as fa, open(ours_f, "rb") as fb:
                        if fa.read() != fb.read():
                            vfails.append("parity: build/verify/floor/%s (npkg's floor writer) differs from the harness's tool's -- the same modules built by two compilers wrote different rows" % name)
    fails += vfails
    if not fails:
        agreed = sum(1 for k in ours if k in theirs)
        print("  %-11s %d verdict(s) agree between the two runners; npkc byte-identical%s"
              % ("parity", agreed, "; the verified compiler byte-identical" if Z3_ENABLED else ""))
    return fails


def partial_warning(ran, available):
    """Says what did NOT run, and says nothing about whether what did run passed
    -- the failure list above already answers that, and a warning that claims
    "ran and passed" while sitting under a list of failures is worse than no
    warning at all."""
    return ("PARTIAL RUN -- %d of %d test(s) ran. THE SUITE IS NOT KNOWN GREEN.\n"
            "  Not run: %d other test(s), the node-kind reachability check, the\n"
            "  real-parser sweep over every source, and the module-rejection\n"
            "  suite. Run with no arguments before committing."
            % (ran, available, available - ran))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
