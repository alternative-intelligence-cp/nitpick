# Installing Nitpick

This builds the compiler from source on a clean Linux machine and compiles a
first program with it. Once the tools were installed, the build took a little
over a minute on the virtual machine of the 2026-11-18 walkthrough (§3 gives
each step's time). Everything here was run, in this order, on a fresh clone.

## 1. What you need

- A 64-bit Linux on x86-64. Nitpick programs are static binaries with no libc:
  the compiler's output targets `x86_64-unknown-linux-gnu` and links against
  its own runtime, nothing else.
- **LLVM 20** — the three tools `llc`, `opt` and `ld.lld`. **Prefer your
  distribution's own packages where it ships LLVM 20** — Ubuntu 26.04 and the
  Debian releases that carry `llvm-20` do (about 715 MB installed, because
  `llvm-20` recommends `llvm-20-dev` and eight more packages; with
  `--no-install-recommends` about 235 MB, and everything this guide uses is
  still there: `llc` and `opt` are in `llvm-20`, `ld.lld` in `lld-20` --
  `llvm-20-dev` is needed only to build cycle 1.6's analyzers, never the
  compiler. `apt` asks `[Y/n]` once; answer `y`):

  ```sh
  sudo apt install llvm-20 lld-20
  ```

  *Walked:* 2026-10-08, on a fresh Ubuntu Server 26.04.1 virtual machine (see
  "What it was tested at" below).

  Where the distribution has no `llvm-20`, or an older one than 20.1.8 (Ubuntu
  24.04 "noble" ships 20.1.2, which §6 refuses), use the LLVM project's own
  repository (about 880 MB for the 26 packages it installs). `llvm.sh` needs
  four tools a minimal install may not have: `add-apt-repository`,
  `lsb_release`, `wget` and `gpg`. The first line installs them:

  ```sh
  sudo apt install software-properties-common lsb-release wget gnupg
  wget https://apt.llvm.org/llvm.sh
  chmod +x llvm.sh
  sudo ./llvm.sh 20
  sudo apt install lld-20
  ```

  *Unwalked:* never walked to its end on a minimal virtual machine. Its last
  try, on 2026-11-18 on a minimal Ubuntu 24.04 virtual machine, stopped at the
  missing tools the first line now installs; installing them there then stalled
  for over ten minutes in `apt`'s index processing, on 1.5 cores, and was
  stopped.

  `llvm.sh` does not check that a suite exists for your release: on one it does
  not serve LLVM 20 for (Ubuntu 26.04 today — it serves only 21 and later there,
  and the fetch answers 404, "does not have a Release file") it exits 100 after
  half a minute and leaves a dead source and key behind, so every later
  `apt-get update` fails. The recovery: delete the file it wrote under
  `/etc/apt/sources.list.d/` (named for `llvm-toolchain-<release>-20`) and the
  key it added under `/etc/apt/trusted.gpg.d/`, then `sudo apt-get update`, and
  take the distribution route above.

  On a machine that also holds the distribution's 32-bit LLVM library
  (`libllvm20:i386`, pulled in by the 32-bit Mesa drivers that Steam and Wine
  need), `apt` refuses the repository's packages ("libllvm20 … but 1:20.1.2…
  is to be installed"): apt.llvm.org ships no i386 build, and a multi-arch
  library must stay at one version across its architectures. Do not remove the
  32-bit drivers. Install the release as a PREFIX instead, from the same signed
  packages. This route doesn't need `llvm.sh`. If `llvm.sh` hasn't already added
  the repository, add its key and line by hand (these are what `llvm.sh` writes,
  shown for Ubuntu 24.04 "noble"):

  ```sh
  sudo apt install wget
  wget -qO- https://apt.llvm.org/llvm-snapshot.gpg.key | sudo tee /etc/apt/trusted.gpg.d/apt.llvm.org.asc > /dev/null
  echo "deb https://apt.llvm.org/noble/ llvm-toolchain-noble-20 main" | sudo tee /etc/apt/sources.list.d/llvm-toolchain-noble-20.list > /dev/null
  sudo apt-get update
  ```

  Then fetch and unpack the packages, with no more sudo:

  ```sh
  mkdir -p ~/.local/llvm-20.1.8/debs && cd ~/.local/llvm-20.1.8/debs
  apt-get download libllvm20 llvm-20 llvm-20-runtime llvm-20-linker-tools llvm-20-dev lld-20 \
                   clang-20 libclang-cpp20 libclang1-20 libclang-common-20-dev
  for d in *.deb; do dpkg-deb -x "$d" ~/.local/llvm-20.1.8; done
  ```

  `apt-get download` checks each package against the repository's signed index.
  The tools then live in `~/.local/llvm-20.1.8/usr/lib/llvm-20/bin`, their
  library beside them (found through the binaries' own `$ORIGIN/../lib`;
  `llvm-20-dev` carries the `libLLVM.so.20.1` link that makes this work, so do
  not leave it out), and the links below point there instead of
  `/usr/lib/llvm-20/bin`. The distribution's 20.1.2 stays where it is for
  everything else on the machine. (This is how the project's own machine moved
  to 20.1.8 on 2026-10-08.)

  *Unwalked:* never walked on a minimal virtual machine, and the hand-written
  key and line above never at all. The project's own machine, Linux Mint 22.3,
  took this route on 2026-10-08 after `llvm.sh` had added the line. The
  2026-11-18 walkthrough unpacked the same ten packages, but fetched them its
  own way.

  Both apt routes install versioned names (`llc-20`, `opt-20`, `ld.lld-20`); the
  prefix route puts the plain names under its own `bin`. The commands below use
  the plain names; either put links on your `PATH` (for the prefix route,
  `~/.local/llvm-20.1.8/usr/lib/llvm-20/bin` in place of `/usr/lib/llvm-20/bin`):

  ```sh
  mkdir -p ~/.local/bin
  for t in llc opt ld.lld; do ln -sf /usr/lib/llvm-20/bin/$t ~/.local/bin/$t; done
  export PATH="$HOME/.local/bin:$PATH"     # add this line to ~/.bashrc (bash), or ~/.profile for a login shell
  ```

  or spell the versioned names yourself (they give byte-identical output).
  Check with `llc --version`: it must report an LLVM 20.1 release.
- **z3 4.16.0** on `PATH`, needed by every full run and by the verify stage;
  not needed to build or use the compiler. `nitpick.toml`'s `[verify]` table
  pins the exact build: tag `z3-4.16.0` (commit
  `ddb49568d3520e99799e364fb22f35fc67d887b1`) and the sha256 of the `z3` binary
  (`9a1657b3169fc8e60f1447ab11c0f26c3bae915b020485f19c8e4138c069bc3c`). Build it
  with Clang (as `nitpick.toml` records the project's own build did; from z3's
  README at that tag, "Building Z3 using make and GCC/Clang") and install it
  under `~/.local` (the pin's own path is `~/.local/bin/z3`, beside the LLVM
  symlinks above):

  ```sh
  git clone https://github.com/Z3Prover/z3.git
  cd z3
  git checkout z3-4.16.0
  CXX=clang++ CC=clang python3 scripts/mk_make.py --prefix="$HOME/.local"
  cd build
  make
  make install
  ```

  Check with `z3 --version`; it must report 4.16.0.

  *Walked:* 2026-12-18, by these steps (`mk_make.py` with Clang and `--prefix=`
  pointing at a scratch install directory) on a machine with no system C
  toolchain, using the project's LLVM 20.1.8 prefix Clang with an extracted
  Debian 12 sysroot and `libc++` rather than `libstdc++` (Debian 12's
  `libstdc++-12` lacks the C++20 `<format>` header that z3 4.16.0 includes in
  `src/ast/bv_decl_plugin.cpp`). That build gave sha256
  `a62fe35175d95238e4baad7321d929316bf03129c7efadcb24bf39b16743f3e7`, not the
  pin's `9a1657b3169fc8e60f1447ab11c0f26c3bae915b020485f19c8e4138c069bc3c`. A
  full run fails on that difference: `check_verify_pin` in
  `bootstrap/harness/harness.py` reports
  `z3's sha256 is … but nitpick.toml pins …` and the run counts it as a failure
  before any suite runs. `nitpick.toml`'s `[verify]` comment states the rule
  for a different build of the same tag: "A different build of the same tag is
  a different pin: update the sha AND re-record nitpick.obligations
  (`npkg verify --record`) in the same change, never a quiet bump."
- `git`.
- Nothing else is needed to build or use the compiler. Python is used only by
  the compiler's own development test harness (and by z3's `mk_make.py` above),
  not to build or use the compiler. There is no C or C++ compiler in the
  compiler build: the runtime is hand-written LLVM IR (building z3 above needs
  a C++ toolchain with C++20 `<format>`).

> The compiler's own build and test driver (`npkg`, §6) holds the toolchain to
> the exact release recorded in `nitpick.toml` — `20.1.8`, the LLVM 20.1 release
> the distributions serve (D-349 in `meta/specs/DECISIONS.md`, 2026-10-08; the pin
> was `20.1.2` from the day it was made until then) — and refuses another, because
> a patch release can change instruction selection and the project's test results
> are recorded against one. Building and using the compiler by hand, as below,
> works with any LLVM 20.1 release; §§2–5 need no pin. Both routes above install
> 20.1.8 today (apt.llvm.org's noble suite and Ubuntu 26.04's archive alike);
> Ubuntu 24.04's own archive stops at 20.1.2, so on it §6 needs the apt.llvm.org
> route.

**What it was tested at.** This procedure was run, in this order, on Linux Mint
22.3 (an Ubuntu 24.04 base), x86-64, at LLVM 20.1.2 and again at 20.1.8 after
§1's prefix route moved the machine (its `apt` route was blocked by the 32-bit
Mesa drivers' `libllvm20:i386`; the project's full test suite ran green under
it, D-349's landing, 2026-10-08); and twice on a fresh Ubuntu Server 26.04.1 LTS
virtual machine (16 vCPUs, 15 GiB; the distribution's LLVM 20.1.8): §§2–5 and
the optimised build on 2026-10-08, then the whole guide, §§1–6, at the commit
that moved the pin, every step exiting 0 and the six build artefacts
byte-identical to the project's own. The build runs ONE process at a time — it
uses no parallelism, so the number of cores does not matter — and its peak
memory is 349 MB, in `llc` assembling the compiler's 31 MB of IR (measured with
`/usr/bin/time -v` on both machines); 1 GB of free memory is ample. It takes
about fifty seconds of CPU on a 2024 desktop processor (50 s on the VM). Disk:
the clone is about 100 MB, the build adds about 80 MB, the installed pair of §4
is 11 MB, and LLVM itself is the figure given above for the route you took.
Compiling a small program afterwards takes a quarter of a second and about 75
MB.

## 2. Get the source

```sh
git clone https://github.com/alternative-intelligence-cp/nitpick.git
cd nitpick
```

The clone is the folder `nitpick/`, about 100 MB; every command below runs from
inside it.

## 3. Build the compiler

The compiler is written in Nitpick and builds itself from a committed snapshot
of its own output (`bootstrap/seed/stage1.ll`, LLVM IR). Three steps, from the
repository's root:

```sh
mkdir -p build

# 1. the runtime floor: hand-written LLVM IR, linked into every program
llc -O0 -filetype=obj -relocation-model=static runtime/npkrt.ll -o build/npkrt.o

# 2. the builder: the snapshot of the compiler, assembled and linked
llc -O0 -filetype=obj -relocation-model=static bootstrap/seed/stage1.ll -o build/builder.o
ld.lld -static -o build/builder build/builder.o build/npkrt.o

# 3. the compiler from its current source, compiled by the builder
./build/builder src/npkc.npk -o build/npkc.ll
llc -O0 -filetype=obj -relocation-model=static build/npkc.ll -o build/npkc.o
ld.lld -static -o build/npkc build/npkc.o build/npkrt.o
```

On the 2026-11-18 walkthrough's virtual machine (Ubuntu 24.04, 1.5 cores, 6
GiB), step 1 took 0.2 s, step 2 18.9 s, and step 3 47.2 s (22.5 s in the
builder, 24.7 s in `llc`). Neither step's `ld.lld` link was timed. The result is
`build/npkc`, the compiler, and `build/npkrt.o`, the runtime object every
program links against. Keep both.

## 4. Install

There is no install target; the compiler is one static binary and the runtime
is one object file. Put them where you want them:

```sh
install -D -m 755 build/npkc    ~/.local/bin/npkc
install -D -m 644 build/npkrt.o ~/.local/lib/nitpick/npkrt.o
```

The rest of this file assumes those two paths.

## 5. A first program

Save this as `hello.npk`, in any directory; the paths in this section are
relative to it. The file's `mod:` name must match its file name.

```
mod:hello;

func:main = int32(cstring[]:_~argv) {
    string:greeting = "hello from Nitpick\n";
    discard(write(1i32 =>! fd, greeting.ptr =>! wild int8->, greeting.len) ?! E9);
    exit 0i32;
};

error:E9;

func:failsafe = int32(Error:e) {
    pick (e) {
        (E9)             { exit 9i32; },
        (StackExhausted) { exit 97i32; },
        (MachineFault)   { exit 98i32; },
        (Unreachable)    { exit 95i32; },
        (HeapOom)        { exit 92i32; },
        (HeapBadRequest) { exit 91i32; },
        (WildLeak)       { exit 96i32; },
        (*)              { exit 99i32; }
    }
    exit 99i32;
};
```

This program uses two escape hatches, `=>!` and `wild`, on `write`'s
arguments. The strict switch will forbid them in application code, and the
safe form of this program comes with DEF-693.

What is in it, since none of it is optional:

- `main` takes the command line and returns an `int32`. `exit` is legal only
  in `main` and `failsafe`: everywhere else a function reports failure with a
  value, never by stopping the program.
- `write` is one kernel write to file descriptor 1. Every function that can
  fail returns a `Result`; `?! E9` takes the value or stops the program with
  the error `E9`, declared on the line `error:E9;`. A value is never dropped
  in silence, so the byte count `write` returns is `discard`ed on purpose.
- `failsafe` is where every uncaught error arrives, and it must name every
  error that can reach it. The compiler lists the missing ones by name
  (`NITPICK-REACH-002 ... failsafe does not name HeapOom`), so write the two
  lines first, compile, and add the arms it asks for. `(*)` is required and
  counts for nothing: a new failure mode is always acknowledged by name.

Compile, link and run:

```sh
npkc hello.npk -o hello.ll
llc -O0 -filetype=obj -relocation-model=static hello.ll -o hello.o
ld.lld -static -o hello hello.o ~/.local/lib/nitpick/npkrt.o
./hello
```

For an optimised build, run the IR through `opt` first:

```sh
opt -O2 -S hello.ll -o hello.opt.ll
llc -O2 -filetype=obj -relocation-model=static hello.opt.ll -o hello.o
ld.lld -static -o hello hello.o ~/.local/lib/nitpick/npkrt.o
```

Both forms must behave identically; the project's own tests run every program
both ways. A six-line script saves the typing. Save it as
`~/.local/bin/npkbuild` (a folder §1 put on your `PATH`), make it executable
with `chmod +x ~/.local/bin/npkbuild`, and call it with the program's name
without the extension -- `npkbuild hello` compiles `hello.npk` to `hello`:

```sh
#!/bin/sh
# npkbuild NAME -- compile NAME.npk to the binary NAME
set -e
npkc "$1.npk" -o "$1.ll"
llc -O0 -filetype=obj -relocation-model=static "$1.ll" -o "$1.o"
ld.lld -static -o "$1" "$1.o" ~/.local/lib/nitpick/npkrt.o
```

## 6. Checking the build (optional)

`npkg` is the project's build and test driver, itself a Nitpick program. Build
it with the compiler you just made and let it rebuild the compiler through the
same ladder, printing a digest per intermediate:

```sh
./build/npkc npkg/main.npk -o build/npkg.ll
llc -O0 -filetype=obj -relocation-model=static build/npkg.ll -o build/npkg.o
ld.lld -static -o build/npkg build/npkg.o build/npkrt.o
./build/npkg build
```

On the 2026-11-18 walkthrough's virtual machine, building `npkg` took 10.6 s
and `./build/npkg build` 75.8 s. It rewrites `build/` with the same bytes §3 made (and
adds `build/datalayout_probe.ll`, its probe of the toolchain's data layout),
and prints one `sha256` line per intermediate. The line for `build/npkc.ll` is
the one that must match across machines on the same LLVM release: the emitted
IR is the project's cross-machine claim (D-265), and the notice each landing
sends to the library repositories carries the project's digest for it; the
object and the binary belong to your toolchain build (two distribution builds
of 20.1.8, apt.llvm.org's for Ubuntu 24.04 and Ubuntu 26.04's own, reproduced
each other to the byte in the project's test of 2026-10-08: welcome, not
promised). `npkg build` refuses an
LLVM release other than the one `nitpick.toml` records (20.1.8; §1's note). `npkg
test` runs the whole suite, which takes hours (the walkthrough didn't run it).

## 7. Where to go next

- `meta/specs/` is the language specification: one `*_REFERENCE.md` per
  area (`LEXICAL`, `TYPE`, `OP`, `CONTROL`, `MEMORY`, `MODULE`, `TRAITS`,
  `MACRO`, `CONCURRENCY`, `IO`, `BUILTIN`, `BUILD`, `VERIFICATION`), and
  `meta/specs/DECISIONS.md` records every design decision with its
  reasoning — start there when something looks unusual, because it says why.
- `tests/backend/programs/` holds some four hundred complete programs, each
  run by the test suite at both optimisation levels: the quickest way to see a
  construct used. Five of them (`fd_io`, `file_io`, `read_big_once`,
  `read_big_many`, `unwrap_forms`) write into `.internal/`, a gitignored
  directory a fresh clone lacks: `mkdir -p .internal` at the root first.
- The libraries live in their own repositories under the same organisation
  (`nitpick-libs`); each builds against this compiler and says how.

## 8. If something goes wrong

| What you see | What it means |
|---|---|
| `llc: command not found` | the versioned names are installed and the links of §1 are not on your `PATH` |
| `ld.lld: error: undefined symbol: __morestack`, then seven undefined `npk_...` symbols | the link line is missing `npkrt.o` (§3 step 1, §4) |
| `NITPICK-RESOLVE-012 file 'x.npk' declares 'mod:y;' first` | the file's `mod:` name does not match its file name |
| `NITPICK-RESOLVE-005` | a `mod:` or `use` names a file that does not exist |
| `NITPICK-REACH-002 failsafe does not name X` | add the arm `(X) { exit N; }` to `failsafe` |
| `NITPICK-TYPE-039 the error is handled but the VALUE is discarded` | wrap the statement in `discard(...)` |
| `NITPICK-TYPE-010 exit is legal only in main and failsafe` | return a `Result` instead; `fail E9;` reports an error |

Every diagnostic carries a code; the specification's reference files
(`meta/specs/*_REFERENCE.md`) describe each one.

## 9. Keeping up to date

`tools/update.sh` brings your checkout and the pair §4 installed up to the newest commit on the branch you follow:

```sh
tools/update.sh             # fetch; if there's a newer commit: fast-forward, build, test, install
tools/update.sh --check     # only say whether there's a newer commit (exit 3 if there is)
tools/update.sh --rebuild   # build and install what's checked out, your own changes included; no git
```

It runs §3 and §4's commands, so it takes as long as §3 does when there's something to build, and it needs only what §1 asked for. `--prefix DIR` installs somewhere other than `~/.local`; `--repo DIR` names a checkout other than the one it's in.

It never merges, rebases, stashes or discards. With uncommitted changes, or a branch that has gone its own way, it says so and stops with nothing changed. The installed compiler is replaced only after the new one has built §5's first program and that program has run, and the pair it replaces stays in `~/.local/lib/nitpick/previous/`, so you can compare the two: `~/.local/lib/nitpick/previous/npkc hello.npk -o old.ll`. `~/.local/lib/nitpick/installed-commit` records which commit is installed.

`build/npkg` isn't rebuilt: §6 does that if you use it.
