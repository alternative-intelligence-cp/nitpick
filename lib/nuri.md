# `nuri` — URI-reference parsing

`nuri` parses ASCII URI-reference component structure following
[RFC 3986](https://www.rfc-editor.org/rfc/rfc3986). It preserves component
spelling and returns an owned `Nuri` value; it does not normalize or decode
the input.

```nitpick
use "lib/nuri.npk" as uri;
use "lib/nuri.npk".{Nuri};

Result<Nuri>:parsed = uri.nuri_parse("https://example.test/a?x=1#top");
if (parsed.is_error) {
    // Handle uri.EUriSyntax.
}
Nuri:address = move(parsed.value);
string:scheme = raw uri.nuri_scheme(@address);
string:path = raw uri.nuri_path(@address);
```

## Contract

`nuri_parse` accepts the RFC 3986 `URI-reference` structure: an optional
scheme, optional authority, path, optional query, and optional fragment. Its
one library error, `EUriSyntax`, means the input is not valid under this
parser's supported syntax. Bracketed IP-literal contents are an explicit
exception to full RFC validation, described below. The original component
bytes are retained; percent-escape hex digits and all other component spelling
are unchanged.

The consuming program's `failsafe` must name `nuri.EUriSyntax` and the system
identities the implementation can raise: `IntOverflow`, `HeapBadRequest`,
`HeapOom`, `OutOfBounds`, `DecreasesViolated`, `Unreachable`, `WildLeak`,
`StackExhausted`, and `MachineFault`. As elsewhere in Nitpick, only identities
reachable in the consuming program's build are charged.

The component getters return independent owned strings. The `nuri_has_*`
functions distinguish an absent component from a present but empty one, such
as the empty query in `path?` or empty fragment in `path#`.

The parser is byte-oriented and accepts only printable ASCII characters from
the URI grammar. Non-ASCII data must be percent-encoded as UTF-8 bytes.
Percent escapes must contain exactly two hexadecimal digits. It rejects raw
spaces, controls, backslashes, and characters not permitted by their
component's grammar.

Authority syntax is checked for user-info, registered-name, bracket, and port
structure. A bracketed host is retained as opaque text: the parser does not
validate IPv6 or IPvFuture address semantics. It also does not perform DNS
validation, IDNA conversion, percent decoding, reference resolution, or
application-specific URL policy (for example, requiring a host for `https`).
Those are separate operations and must not be inferred from a successful
parse.

## API

| Function | Result |
|---|---|
| `nuri_parse(string)` | `Result<Nuri>`; `EUriSyntax` for invalid syntax |
| `nuri_has_scheme(Nuri->)` | Whether a scheme delimiter was present |
| `nuri_has_authority(Nuri->)` | Whether the `//` authority prefix was present |
| `nuri_has_query(Nuri->)` | Whether `?` was present, including an empty query |
| `nuri_has_fragment(Nuri->)` | Whether `#` was present, including an empty fragment |
| `nuri_scheme(Nuri->)` | Owned scheme, or empty when absent |
| `nuri_authority(Nuri->)` | Owned authority, or empty when absent |
| `nuri_path(Nuri->)` | Owned path |
| `nuri_query(Nuri->)` | Owned query, or empty when absent |
| `nuri_fragment(Nuri->)` | Owned fragment, or empty when absent |

`Nuri` fields are hidden so the component and presence invariants cannot be
modified by consumers. One `Nuri` owns a single copy of its input and stores
component byte ranges; getters copy only the requested component. Getters take
`@Nuri` and are `never fails` functions, so use `raw` at the call site for
their direct return value.

## Validation notes

The executable regression cases live in `tests/backend/programs/nuri.npk`.
They cover absolute and relative references, empty components, encoded
octets, bracketed authority, valid delimiters, and malformed schemes,
percent escapes, paths, authorities, and ports. The parser is linear in input
length; it makes no allocations until all syntax checks have succeeded.
