# tests/wild_kind — control 8's generated rows

`rows.tsv` holds the generated rows of DEF-850's raw-memory table: the cells the generators wrote, one line per file, with its
`row` (the table's row id), `role`, `batch` and `b5` (the generator's record of the verdict), behind a `source` column naming the
generated set it came from. The harness's `check_wild_kind_tables` (control 8, DESIGN_B5 section 16; rulings l.47464 item 5,
l.48001 item 4) reads this file by its path under the tree's root, and nothing outside the tree.

**The rule:** every `asked` row of T2 (`WILD_SINKS` in `bootstrap/harness/harness.py`) names the generated rows whose sink it asks
for, and each row it names must be here. A T2 row naming a row this file doesn't hold, an `asked` row naming none, and a missing or
empty file are each a red.

**The sources** (4710 lines, 1654 distinct rows):

| source | file | sha256 (first 16) | lines | rows | generator |
|---|---|---|---|---|---|
| `t1k` | F850k's `cells/t1k/rows.tsv` | `fcccb4940cbc18fb` | 3372 | 1184 | `gen_table.py.k1` (`c9767d0f351cadd4`) over `table_fix.tsv` v1 (`3fbd52dcb6ae997f`) |
| `t2k2` | F850k's `cells/t2k2/rows.tsv` | `4cc8adc0d976bd6e` | 1248 | 432 | `gen_table.py` (`7d42c89688017302`) over `table_fix_v2.tsv` (`51a6be716f2e1919`) |
| `cells4` | F850o's `cells4/rows.tsv` | `2c4b1222f040343b` | 90 | 38 | `f850o_gen.py` (`c5fb37eb0af5a362`) over `gen_table_k.py` (`eaf274ba5aba1c47`) and `f850o_table_add.tsv` (`2dce579204d90278`) |

Every generator reads the raw-memory table (`954fee887392a066`) and `table_add.tsv` (`29b1f4af67bdf636`), and imports `cellgen.py`
(`9e93bd1b71acd688`), `cellgen_f850e.py` (`9f168625ff08764f`) and `wrap_kinds.py` (`f2fbd96604f86fbf`). The output is a function of
the tables alone. Copies of all of them, by `cat`, are kept on the DEF-850 workstation in `.internal/f850-2026-12-04/gen/`
(gitignored), with their hashes in its `SHA256`; the raw-memory table is `.internal/f850-2026-12-04/tables/f850f_rawmem_table.tsv`.
