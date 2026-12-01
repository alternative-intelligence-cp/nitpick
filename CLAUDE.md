# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status (short) — the full running record is `meta/STATUS_HISTORY.md`

- **Phase C. Cycle 1.6, the LLVM-native analyzer evidence (D-233), is underway**, in subcycle 1.6.1e: the landing queue of the library
  listener's and the fuzzer's findings, safety before correctness before performance. Cycles 0.0–1.5 are complete
  (`meta/roadmap/done/`); 1.4 made the compiler self-hosting (D-202) and 1.5 made the verification leg (`npkg verify`, the floor's
  specification and models, the schedule explorer).
- **main = landing 177d2h** (⟦FILL: DATE⟧; wt/94a, branch 94-r177d2h, on 14c56afc; one row commit, `bed86606`, and the record ⟦FILL: SHA⟧ over it) — DEF-826 in part (+112/−25 statements by `stcount.py`, net 87, in `src/`; 2 paths, both in `src/`, no test; (i) of two): `TYPE_HEAP_HOLDS`' ANSWER HELD IN THE ALIAS ONCE PER (TYPE, ASKED TYPE, HEAP, FUEL), AND A SCOPE'S OWN LOOKUP ANSWERED BY AN INDEX OF (SCOPE, NAME): DEF-826 (i) closed, the per-target cost, byte-identical on every population; (ii), the target count, OPEN (rulings l.38181 item 1). Open at 177d2h's head, in order (rulings l.38045 item 4, l.38258 and l.38300): 177d2h2, DEF-828 (a trap at the edge, l.38258) and DEF-827 (TYPE-117, l.38219); then item 1, row B, rebased once onto that main, after (f)'s kill cells; then DEF-826 (ii); then items 2 onward, as the queue line numbers them. Measured on `b42ed342877798b1` against main's `ca17a5e5b2cfbf62`: byte equality, 0 different on main's 1,979 programs, W34's 19,139 cells, the 40 cost and slow cells and the libraries' 4,281 programs (rulings line 38181 item 3); f1s D826/M 0.557, 0.533, 0.524, 0.521 and 0.524 at c64 to c1024 and f1p 0.748, 0.694, 0.684, 0.684, 0.720; `addr_via_pointer_deep_ok` 101.15 s to 40.97 s (rulings line 38181 item 1); the manifest 8,796 obligations (4,197 discharged, 3,222 open, 1 budget), 0 verdicts moved, 0 pairs fell; `peak_live` 256,900,433 local, +0.4098 % over main's 255,851,857 on the same source, under the 1 % line. DEF-825 to DEF-831 registered (DEF-825 at rulings l.36796, DEF-826 at l.37663, DEF-827 and DEF-828 at l.37772, DEF-829 to DEF-831 at l.38258); rule 165 given (l.37663 item 6); D-377 (final, l.38138 item 4) and D-378 given, their DECISIONS entries with their own rows (l.38239 item 1); TYPE-117 reserved (l.38219 item 2). Next free: DEF-832, TYPE-113 to TYPE-115, TYPE-117 and BORROW-017 reserved, TYPE-118, rule 166, D-379 (rulings l.38298, l.38312, l.20974, l.34551). Every landing's full paragraph is at the top of `meta/STATUS_HISTORY.md`, newest first; read the newest few before planning work.
- **The queue** (management_14's rulings of 2026-11-02 §7 and management_15's, `MANAGEMENT/briefs/compiler-177c-rulings-2026-11-02.md`; management_11's of 2026-10-31/11-01 and management_10's/_7's/_6's for what follows): landings 177a, 177b, 177c, 177d1, 177d2, 177d2b, 177d2b2, 177d2b3, 177d2b4, 177d2b5, 177d2b6, 177d2b7, 177d2b8, 177d2b9, 177d2c, 177d2d, 177d2e, 177d2f, 177d2g and 177d2h LANDED (the status bullet);
  then 177d's other cuts (management_17's cuts of 2026-11-02 22:46:08 and 2026-11-03 03:53:35, re-cut by management_20 and management_21 on 2026-11-04; `MANAGEMENT/briefs/177d-held-rulings-2026-11-02.md` is read at each cut; cap 150 statements by `stcount.py`, each row its own commit; past 177d2h's item 4 the order is provisional): 177d2h's list (each row its own commit, cut by the cap of 150, and each new piece with its own release hunt against main; rulings lines 34053, 35742 and 35917; items 1 to 4 firm, past them the order is provisional; a row that touches no file an earlier item touches may land earlier as its own commit, on management's word at that landing; its landings' head, in order (rulings l.38045 item 4, l.38258 and l.38300): landing 177d2h, DEF-826 (i), LANDED (the status bullet; l.38181 item 5); landing 177d2h2, DEF-828 (a trap at the edge, l.38258) and DEF-827 (TYPE-117, l.38219), with DEF-829 to DEF-831 after W58's report, in 177d2h2 if their design read is quick and small, otherwise in the next (l.38258 item 6); then item 1, row B, rebased once onto that main, after (f)'s kill cells; then DEF-826 (ii), the target count, a design row with DEF-681's cells as its control (l.37868 item 3, l.37989 item 4, l.38181 item 1); then items 2 onward; the list keeps its numbers 1 to 15, which the register's placements cite (l.38300)) = 1. Row B re-made over 177d2f's item 7 and 177d2g's item 1, on main as landed (X29 and its successors; l.35748), with P2R's rows E and A inside it, its own release hunt and its own GO (l.30993, l.31012, l.31013), carrying row B's owed lines: DEF-768's, DEF-769's and DEF-771's row B parts (l.33916 item 1), OLDB's 26 (l.32261) and DEF-794's (l.31970), with its price DEF-748 (l.24682); 2. DEF-644's gap (a) sized as its own row (`w23cpl`, `m83cpa` to `m83cpd`; l.26607; its sizing may start before row B lands, gated against main as landed, l.34053), with DEF-644's A1 × B (with RB-3c) and `xe_v5`/`xe_v6` (l.24009 B.1, l.24278 item 3), and beside A1 × B the full form of `record_matrix_at`'s hunk 5 (177d2f's row 3 cost mutants C5a and C5a3, which refuse `w7_vo_ind` on 177d2f's tip), a candidate fix for `w7_vo_ind`, its gates the 112 report sites read one by one for prices, the cost gate on accepted programs, F10's `!x.noload` guard decided, and a fresh attack (l.34384 item 2); 3. DEF-797's fix (HIGH, a fabricated success with no memory fault; after DEF-392's template face, landed in 177d2g, unless its probe finds a memory fault, which moves it up, l.32286), with DEF-808 (HIGH, fails open: a range `for` over a twisted element doesn't trap on an ERR endpoint) and DEF-809 beside it (l.34103 items 1 and 2; DEF-808's row touches no file items 1 and 2 touch, so it may land earlier as its own commit, on management's word, l.34126), DEF-812 (HIGH, fails open: a guarded wildcard `(*) where (…)` ahead of `ERR:` takes the ERR value) beside DEF-797 and DEF-808 (l.34436 item 2), and D-375's refusal of every range over `tfp` or `frac`, a census first, which closes DEF-809 and DEF-808's `tfp` faces (firm; it may land earlier as its own commit on management's word, l.34493 item 3); 4. DEF-764's fix with DEF-61's family (DEF-800 its duplicate, l.34033; its row goes to the author first, l.34033 item 3); 5. The HIGH rows not carried: first, in this order (l.35818 items 3 and 4, l.35917 item 2), the HIGH leftovers of 177d2g's item 1, the held-pointer row (DEF-390's held-pointer face, `x_itx`, with y2p and y4p, l.34748 item 5, now with A392W's six whole-store spellings of it, `b_fpp`, `b_autod`, `b_selfp`, `b_fpp2`, `b_fppw` and `b_slc`, and `c_held` with its direct twin, l.36211 item 2; DEF-348's root, with that row's next-design list at l.35109; DEF-644's member premise, measured at that row and not assumed, l.35318–35319; and DEF-813's open face `f5_xa_p`, l.35818 item 1) and DEF-392's `for` face (OPEN, l.35754), then two of main's HIGH faces by class, DEF-523's (a `defer` body's write frees the view a `pass` handed out between the `defer` and its run, l.35572 item 2, l.35611) and DEF-293's no. 3 (a `for` over a `List`'s element whose body reassigns the `List`, freeing the storage it iterates, l.35572 item 3, l.35614–35616); then the HIGH rows placed on 177d2f's planning list and not carried (l.33916 item 2): DEF-775 beside DEF-728, DEF-597 and DEF-598, the return road (l.29452); DEF-756 beside DEF-728 (l.25342, held at l.29113–29116); DEF-728's open faces (OPEN after 177d2f's item 7, l.31501, l.33916 item 5); DEF-681's summary-depth row, past one hop (l.26821), its return road's new faces (AW26's pair and AW25's two, l.31910, l.31923), and its by-name re-read with DEF-643's getter face (the `f017` cells, l.29239); W13's `gp2`/`gp3` root as its own row (l.25386); DEF-781 beside DEF-636, with DEF-782 (l.29810, l.29815); DEF-774, first of the encoder's family DEF-541 to DEF-544 (l.29416), with DEF-811 beside it (HIGH, fails open in a verified build: `prop_fact` carries a comparison's not-ERR fact past `||` in a `requires`, l.34436 item 1); DEF-763 beside DEF-468 (l.26496); 177d2d's rows' named roads (DEF-671's rest, DEF-708's wrapped spellings, DEF-709's move road and channel face, DEF-711's wrapper; l.24278 item 3); DEF-714's groups 3 and 4, DEF-718's still-open list, DEF-720's and DEF-348's, where row B doesn't close them; then D-373's row (`<`, `<=`, `>`, `>=`, `<=>` and `Ord`/`PartialOrd` on `tbb`, an ERR operand stopping with `TbbErr`; only once the emitter's signed compare knows `TY_TBB` with negative operands tested at every width and DEF-811 and DEF-812 are fixed; l.34493 item 1), then D-376's (`abs` on `tbb`, ERR in giving ERR; l.34493 item 4, confirmed l.34650), each with its own release hunt and its DECISIONS entry; 6. The rows planned for 177d2f that it doesn't carry (l.31014–31018): P2V's four rows for DEF-735 and DEF-386 (l.24573; rule 159 lifts at the notice of the landing that carries P2V's row 1, l.24544); P2R's rows C and D, with DEF-749, DEF-750 and DEF-788's fix (l.31015, l.31467); OPT's tests for DEF-710's Optional half (l.24316; rule 148's Optional half lifts at the re-pin that carries 177d2e and the landing that carries OPT's tests, l.33916 item 4); 7. l.18504's item 6, the rest: DEF-698 and root B on the slice-local road; DEF-644's A′ with C, A2–A7, A643 and E; DEF-660's rest, DEF-676, R1S with DEF-677 to DEF-680 and DEF-682 to DEF-684, and DEF-675; then DEF-733 (HIGH by kind; a D-185 amendment, so the author's word on the language text); 8. (i), the party rooted at the stored-from path, with a sound liveness: DEF-771's give-back, with SELFV (l.28252, l.28253, l.28263), heading the give-backs; 9. D-372's row: string literals refuse `\x80` to `\xFF` with a new LEX code; the three test files rewritten; a face file with its `\x7F` and `char8` controls; LEXICAL §6.3 and TYPE §2.2 per literal kind, with D-372's DECISIONS entry; `t16` to the fuzz project (DEF-807; l.33904); 10. NIKOS to v2.4.1 (`46ed2376`), measured first, with #329's `-opt=basic` note (l.33856–33859); 11. The MEDIUM and LOW rows: first its MEDIUM rows (DEF-721, DEF-722, DEF-717, DEF-742, DEF-783 and DEF-377, each in its group below); then, first of the LOW rows, DEF-824's lift (the block-scope price: a cause dumped, a size and the gates; meanwhile the practice is to declare the holder before the block or hand it by pointer; l.35673 item 3, l.35818 item 8), then the precision item (the exact store side, design road 1: a give-back that lifts DEF-814's road 6, DEF-815 to DEF-818 and DEF-823's `x2_w5_ptpl`; l.35818 item 3, l.35850; its gate gains A392W's re-pointing cells `b_re`, `b_swp`, `b_rel`, `b_rpl` and `b_re2`, where a field-precise `f<p>` would name the wrong target, l.36211 item 5); then the other LOW rows, in the order below (l.35917 item 1): 177d2e's leftovers (item 6's code rows DEF-721 to DEF-727, DEF-717 and DEF-713; DEF-696's message half; the message items; l.31018); DEF-742 (l.24353); DEF-722 with side_14's forms and `u_cycle_const` (l.32411, l.32694); the diagnostics rows, with DEF-791 to DEF-793 beside DEF-713 (l.31833) and two notes beside DEF-791 with no number, the template's refusal saying "live for the call it is an argument of" (l.35628 item 2) and, from 177d2g's row 1 on, a BORROW-015 naming the cast-retyped `@mb` where main names `@hq` (l.35758 item 8), DEF-803 (l.32695) and DEF-765, DEF-766 and DEF-767 (l.34079); DEF-737's fix and the fixes for the prices DEF-738 to DEF-741; DEF-732's lift and DEF-734; DEF-691's and DEF-694's lift (a D-286/D-325 ruling first); the `pf` and `jl1k` test material; the debug-arm nits (l.24009 B.3); the type checker's LOW rows with DEF-761 and DEF-762 (l.26460); DEF-776, DEF-777 and DEF-778 (l.29488, l.29649, l.29653); DEF-783 with DEF-784 (l.29911, l.29917); DEF-785 (l.29933); DEF-786 beside DEF-377, DEF-489 and DEF-578 (l.29943); DEF-806 (b) (l.33759); DEF-810 (l.34134); 12. The docs-and-spec pass, one pass: DEF-805 (widened at l.34137) and DEF-806 (a) with DEF-239's rows (l.33678, l.33759); DEF-795, DEF-796 and DEF-798 (l.32065, l.32237, l.32286 item 4); DEF-799 with its two questions (l.32414, l.32696); DEF-801's stated behaviour, after the `tbb`/DEF-802 ruling (l.32533, l.34093; widened by the `tfp` range step, l.34136), its step design management's by the author's answer, beside the rows (l.34688; lifting D-375 for `tfp` is that design's row, l.34493 item 3); DEF-802's row, RULED by D-374 (option B: `TbbErr` first, truncation toward zero, `CastRange` at the pairs that can leave the range, `wrap_word` removed), with its texts in this pass and D-374's DECISIONS entry (l.34493 item 2); DEF-804 (l.32737); 13. Performance (its brief takes l.34733's cost axes): where 177d2g's row 3's compile time goes (+4.8 % to +5.9 %, l.35705), measured first; DEF-825 (LOW, a cost: refusing `sw2_n` takes time growing about as n^4.6, older than item 7; l.36833 item 7, l.37707 item 1), beside DEF-644's gap (l.36839, l.38308); DEF-716's per-call slope, DEF-658 and DEF-659, l.24181's axis2 question (l.24280 item 5), DEF-772 (l.28874), and the cheaper construction-keeping second pass for escape and alias (l.32861), with F10's compile-time cost as its input (l.33438 item 3) and a peak bar of its own: `peak_live` per pass, and whether `esc0`'s and `al0`'s state is freed after its last read, its target back toward T11's peak (l.34602 item 2); 14. Tooling: D-371's table (l.21734 item 6) and a `--dump-refs` view of alias parties (l.24009 B.4); 15. Hygiene, before the repository's history goes public: the test notes that name a machine path, 387 files at `5382b51c` (273 cite `Team/TMP/…` and 116 `nitpick/.internal/…/cells/`, 2 of them both; the 116 are 36 from before 177d2g and 177d2g's own 80, 57 under `d392f-2026-11-28` and 23 under `d392n-2026-11-29`), each to name its cell by seat, name and sha256 with no machine path (l.33578, l.36275 item 3, l.36291 item 3); MUT_THf's pin, a cell that kills it (177d2f's row 4: `alias.npk`'s memo key without its fuel) or a trace showing the key's fuel is redundant (l.34384 item 1); Then DEF-693 (with DEF-701's gate and D-369), beside DEF-154's `no-wild` row, as at l.20868. DEF-418 (static only, after 177f, with A392V's splice cells `sp_elp`, `sp_elp_c`, `sp_pass` and `sp_pass_c`, l.35673 item 7) and DEF-468 (177f) keep their places. Beside the rows (l.34072–34074): the `tbb` study with DEF-802, on Fable, compile and run only, with DEF-770 beside it, its fix after that ruling on the author's word, and DEF-801's `tfp` range step beside it, the design management's by the author's answer through `top_5`, taken after the queue ahead with a design read and a cross-family read before the ruling, D-375's refusal standing until then (l.34688, l.35818 item 5); the CVP block (AW19's aim 3 as SAFETY-STOPS §6.7's retry, l.34015; X29's hunt, Team first; A1 only on the author's word, l.34022); the leftover rootless frames, a lead (l.33145); DEF-358 and DEF-489 keep their fail-closed forms or land after 177d2f's item 7 (l.33086, l.33182); the queue items 177d2e, 177d2f and 177d2g didn't place keep their places in the queue line, after 177d2h's head, unchanged (rulings lines 24009, 34053 and 35841); then the items 177d2b6 placed at 177d2b7 that neither 177d2b7 nor 177d2b8 carries, in their order: the `harness.py` DIAG-001 check; the mutant-gap cells of Addenda 51–54 and 56; DEF-669's lift; DEF-357 with DEF-655, with the stack's seam faces `k4l_hopx` and `k4l_hopxt` (l.13443); DEF-666's lift and `r3_a_A2`, both carried by L3+A2 once its four preconditions hold (l.10991–l.10997); `cdm30`; the fuel-loop census; DEF-668's lift; DEF-335's three cells as tests (`pbp` has moved into the head with DEF-644 (l.12892)); each row its own commit, cut by the cap of 150; `r2_m2bkb` and `r1_m09` stay open mutant gaps (rulings lines 12907 and 13832); then F139's queue from where 177d2b6's rows ended, in its order: DEF-593 with DEF-610 beside V; DEF-651 with V, beside DEF-593 and DEF-610; DEF-610's getter face (`c4_ra`, `c4_raar`, `c4_rano`, `x_loc_g2`); DEF-657's faces (`c4_pass`, `c4_forp`, `z_slm`, `z_slm_ns`); then 177d2b5's list from where its rows ended, in the same order: DEF-604's open faces (`c_F_swap`, `swb_F`, `x_F_cpq`); DEF-580, DEF-566, DEF-565, DEF-567; DEF-596 (T2 first), DEF-597, DEF-598, DEF-599 with DEF-634 (`kq2n`, Q5), DEF-606, DEF-612; DEF-552, DEF-555, DEF-558's `c2`, DEF-563, DEF-561; DEF-551's loop clauses and `ensures`, H1, H2, DEF-556; then DEF-631, and DEF-430's remainder (alias's two walks' ends, 5326), after the HIGH rows and before the LOW; then the LOW rows, DEF-648 first, DEF-617 with DEF-627, DEF-608, DEF-620 (before the re-pin), DEF-639's lift (B), DEF-640, DEF-641's drop, DEF-642, DEF-645's two directions, DEF-647; each its own commit, sized row by row on the previous row's commit, the cap of 150 cutting the list and the rest opening the landing after it in the same order; 177d2h or later: DEF-605, DEF-607, DEF-609, DEF-614, DEF-616, DEF-623, DEF-625, DEF-626, DEF-628; later, each where its head places it: DEF-652's lift as its own row; DEF-653 as its own landing, unsized; after 177d2h's planned rows, in number order, unsized: DEF-656, DEF-662; the (T) landing, DEF-512's, with DEF-528 (TYPE-113), N with the instance and DEF-530 (TYPE-114), DEF-515, rule 75, the trap (DEF-505), DEF-513 if room, each its own commit, with the full `relibs` `run.py` owed at its binary, planned as 177d2c before that name went to the escape rows (rulings line 18260); then the re-pin; then the encoder's family, DEF-541 to DEF-544 with DEF-456; then DEF-539, DEF-506, DEF-507, DEF-508, DEF-291 + DEF-358 (RULED: refused by name), DEF-497 (RULED), DEF-501 (RULED, a site census first), DEF-510 (RULED), DEF-516, DEF-523, a row to narrow BORROW-002's second question's `dyn` half, measured after the (T) landing; pins still open from 177d2's reviews: `r5a`, `r5b`, a cell like `m11` for F3's BORROW-002 face, `z1`, BORROW-002's message for a value holding a guard (the GO's A1); unplaced: DEF-502, DEF-564 and DEF-574 (HIGH by kind), DEF-503, DEF-504, DEF-514, DEF-518, DEF-521, DEF-524, DEF-529, DEF-531, DEF-532, DEF-534, DEF-540, DEF-549, DEF-550, DEF-553, DEF-554, DEF-557, DEF-559, DEF-560, DEF-562, DEF-568, DEF-569, DEF-570, DEF-576, DEF-577, DEF-578, DEF-579, DEF-581 (before the re-pin, a text), DEF-583, DEF-588, DEF-589, DEF-629, DEF-630, DEF-632, DEF-635, DEF-649, DEF-650, DEF-658 (sized with 177d2b6's first rows), and DEF-422, DEF-420 (with DEF-659 beside its performance work), DEF-455, DEF-454, DEF-463, DEF-478, DEF-485, DEF-488, DEF-489, DEF-492, DEF-493, DEF-495, DEF-498, DEF-499 as they stand; next free DEF-832, TYPE-113 and TYPE-115 (T)'s, TYPE-114 N's, BORROW-017 the lending rule's, TYPE-116 D-370's (landed at 177d2e), TYPE-117 DEF-827's refusal's (l.38219 item 2), TYPE-118, rule 166, D-379, rule 73 unused (rulings l.38298, l.38312, l.20974, l.34551); landing 177d3 = the lending rule with DEF-500 at its head, DEF-448, DEF-458 with its new cells, form A of DEF-558 after it, DEF-447, DEF-470 (RULED; its three `Front:f` sites re-spell there); landing 177d4 = DEF-319 with `q38` (out of landing 180), DEF-427, DEF-428; landing 177d5 = DEF-434, DEF-435; landing 177d6 = DEF-462, DEF-476, DEF-479, DEF-481, DEF-482, DEF-449, DEF-450, DEF-474 if a plain deletion, with DEF-485 unplaced beside it; rule 59 stands until the re-pin that carries 177d1;
  then landing 177e = the emitter and the runtime: DEF-432, DEF-433, DEF-440, DEF-414's emitter fix alone (the TYPE-103 relaxation: the `Self->` receiver formed ONCE; it restores DEF-315's five sites in `call_result_deref_receiver_slice.npk` and its `_ok`'s originals), DEF-439 with DEF-392's implicit calls and DEF-473, DEF-441 to DEF-446, DEF-451 (one mechanical table of frontend against LLVM sizes), DEF-453 and DEF-459 if small, DEF-457, DEF-466, DEF-471 (RULED: a `Result` arm in `emit_one_vacant`, with D-225's executable check), DEF-475;
  then `wild T->` as a type (D-361's option (b), the author's word of 2026-11-03 10:56:50 EST: taken, not built; after 177e's HIGHs; its cut ruled when 177e lands, `MANAGEMENT/briefs/wild-type-recommendation-2026-11-02.md`);
  then landing 177f = the libraries: DEF-467, DEF-468 and a suite check on `lib/` and the prelude (`MANAGEMENT/probes/library-audit/README.md`, last section);
  then DEF-418's rule (RULED: static only, no pin, `MANAGEMENT/briefs/def418-ruling-2026-11-02.md`; the store order's refusal with it); then the crossing: DEF-354 + DEF-357 + DEF-356 + DEF-353 + DEF-347 f2a with DEF-637 (HIGH); each its own chain, review, harness, GO, landing and the libraries' verification; no new `move(x.field)` through a pointer in `src/` or its tests (TYPE-104 refuses one since 177b; the declared-unchecked `move((<-(p =>! wild T->)).f)` with its comment is the manual-regime road), then
  landing 178 = DEF-333's (DEF-333 + DEF-334 + DEF-335 + DEF-336 + DEF-384 + DEF-389), then landing 179 = DEF-312's (DEF-298's writer face, `w31_param_helper` refused there; DEF-395's face 1 and DEF-390's `Guard` road, whose sizing 179 must cover, `tests/parked/def395-by-value/` unparked and REFUSED there, + DEF-347 f2b + DEF-312
  widened + DEF-348 + DEF-350 with DEF-591's `t1hp` + DEF-325 + DEF-386 + DEF-387 + DEF-390 + DEF-391 + DEF-392 + DEF-395 + DEF-638), then landing 180 = DEF-318's
  (DEF-318, DEF-320 to DEF-323; DEF-319 moved to 177d) — the fuzz seats' M16 targets the first binary after landing 180 —, then after 180: DEF-351, DEF-352,
  DEF-398/DEF-399/DEF-400/DEF-401/DEF-404 LOW, DEF-408's emitter fix (the TYPE-102 relaxation, which must bring back
  TAINT-001 on `o?.value`/`o?.err` -- the second review's L1), DEF-412 (the literal face; its move and call-result faces closed by
  TYPE-103), 177a's over-refusals and open roads (`d415_readonly`, `l[i] = raw f(@l)`, the pointer root's nine sites, `ee_rev_lit`, a `move` in one `pick` arm against `@h` in another, the emitter fix that treats DEF-419's operators as places, read-to-completion, the plain-literal TYPE-105 exemption, `ea3_slice_list_fresh`, a `move` receiver's duplicate report, TYPE-046's `.clone()` advice, `s1_read_twin`, `s1_held_read_twin`, `s1x_generic`, `r1_read_only`, `r2_holder`, `h20_read_nested`, `h22_view_read_ok`, `v3_read_only`, `v10_spread_other_ok`, `la3_laundered_field`, `f14_move`'s and `s3_ptr_ctl`'s two reports, `pw_write_through_binding`, `pr_local_read`, `pf_field_other`, a holder cycle's BORROW-007 wording, the second report at `deref_value_faces`' `ap`, `byvalue_snapshot_earlier`'s `we`, the emitter's order), 177b's over-refusals and open roads (`q11_wild_slice_copy_ok`; `fa_defer`, `fa_dead_write`, `fa_other_elem`, `e3d_copy_param`; `e3c_generic_whole`'s duplicate report; `fa_ptr_iter`'s road, a `for` over a pointer to an array; ntensor's `get` header or `T` bound, this tree's `lib/ntensor.npk`), DEF-413's flow relaxation (its own entry: a holder written
  whole before its next read is no conflict; cells for the six holder faces, partial against whole stores, holder reassignment,
  disjoint paths and last use; a re-pointed holder, review B's R4, its obligation; it unparks `tests/parked/def413-flow/`; the 18
  fixtures' 33 sites its evidence; DEF-636 placed with it, its cells joining its obligations), DEF-410 (b)'s construct-scoped rule (a view read to completion before the invalidation), the
  accepted over-refusals of 176b's reviews (A-R1: a pending binding refilled before its block ends; B-R3: the call window matched
  by root); DEF-369/DEF-370/DEF-376/DEF-379/DEF-420 LOW and DEF-375/DEF-377 MEDIUM unplaced, DEF-422 MEDIUM unplaced (a language change: an independent read first, the masked-shapes table owed with its fix); then M3 (DEF-298 + DEF-299 + DEF-313; DEF-657 with DEF-298/299), DEF-286, then DEF-292, DEF-293 (its HIGH face no. 3 is in 177d2h's item 5), DEF-294,
  DEF-295, D-358 (Fable's), step 3d's rest (DEF-239), step 4. The plan of record is `meta/roadmap/` (start at `ROADMAP.md`; cycle
  1.6's map is `meta/roadmap/1.6/README.md`, its subcycle record `meta/roadmap/1.6/1.6.1e.md`); every open defect and question is
  a row of `meta/roadmap/OPEN_DECISIONS.md`; the notice log to the library seats is `meta/NOTICES.md`.
- **The specification set is complete:** `meta/specs/` holds twenty-one documents and `DECISIONS.md` records 366 decisions, D-001
  through D-366. `meta/specs/` and `DECISIONS.md` are the authority on the language, never a summary of them.
- **The live hand-off state** (the RESUME-HERE entries, what is in flight) is the tail of `.internal/handoff_35/STATE.md`, and the seats'
  standing procedure is `.internal/handoff_40/HANDOFF_41.md` §7–§9 (both gitignored, on this machine).
- **When a landing lands:** insert its head paragraph at the top of `meta/STATUS_HISTORY.md` (the apply scripts' anchor: the previous
  landing's head opening, `IS UNDERWAY: **…`), change the `main =` and the queue lines above, put a new gotcha's full text at the end of
  the list in `meta/BUILDING_AND_TESTING.md` and one digest line for it below. Never grow this file's status again (Q70, 2026-10-23).

## Building and testing — read `meta/BUILDING_AND_TESTING.md` before any chain, record, harness or landing

- **The whole suite:** `python3 bootstrap/harness/harness.py` (about two to three hours; most of it prints nothing). It runs on cloud2
  through management (`cloud2: harness <landing> <sha>`); the workstation takes one only while cloud2 is busy. `--only X` is for
  iterating, never for concluding: nothing is committed on a filtered run.
- **The quick loops:** `python3 bootstrap/harness/quickemit.py [--keep] [--ir] FILE` (builds `npkc` when a source is newer, compiles,
  links and runs FILE), `python3 bootstrap/harness/quickcheck.py FILE` (the checker; rebuild it after every edit to `src/`).
- **npkg:** `quickemit.py --keep npkg/main.npk`, then `.internal/quickemit/p_main_npk build | test [--only S] | verify [--record]`.
- **The manifest:** ANY `src/` change can move `nitpick.obligations` (row texts name interned ids); run `npkg verify --record` in the
  commit that changes it and read the gate's two zeros (verdicts moved among shared rows; discharged counts fallen).
- **A landing, in order:** chain → record → rekey and mechanism read → texts → the F-notice to the library seat BEFORE the harness →
  post/apply → squash → in-process checks (foreground) → harness → `land.sh` on green → the notice verbatim with closing lines → STATE.
- **Never:** two harnesses on one machine; a record beside a harness's verify/parity; a chain beside a harness after its first hour;
  `pkill -f` a pattern that is in your own command line; a trailing `&` on an `&&` chain; a waiter on a fixed label (match
  `CHAIN[0-9]+ DONE`, end on the watched process's exit, cap it with `timeout`); a union merge of this file.
- **Run a program by hand under `ulimit -n 1024`** (the runners' descriptor limit); `grep` in the tool shell is ugrep with
  `--ignore-files` (`command grep` for a census).

## Gotchas — one line each; the full text is in meta/BUILDING_AND_TESTING.md
Three to know first:
- Never commit on a filtered `--only` run; it skips every whole-suite check — see "`--only` is for iterating, never for concluding."
- On `exited N, expected 0`, find `exit Ni32` in the test file to see which case broke — see "A test's expectation lives inside the test"
- Expect ~1 minute even for one test; that's the floor, don't optimise around it — see "Every test builds the whole frontend through the seed"
Five more, each a 1.4 debugging cycle:
- Never copy a string binding to another (TYPE-046); pass as plain arguments, consume with `move T:p` — see "Strings are move-only owners"
- On `check_type_walkers_total`, finish the change or give a TRUE excuse — see "The walkers-total instrument refuses a half-done type-kind change"
- Expect emitter fixes in `tools/` only after a snapshot refresh — see "A backend fix does not reach the tools until the snapshot carries it."
- Debug `npkc` traps as `src/` bugs: `gdb -ex "break npk_trap" -ex run -ex bt` — see "`src/`'s own code is checked like everyone else's since the switch"
- Never rewrite `done/` or settled DECISIONS; annotate with dated notes (D-085/D-202) — see "Never rewrite `done/` archives or settled DECISIONS text"
- Run programs by hand as `(ulimit -n 1024; ./prog)` — see "Both runners stand under `nitpick.toml`'s `[limits] nofile` (1024; 1.5.1b step 5)."
- Expect `pass h.n` to clear `h`'s flag only when its type drops (DEF-8) — see "`pass h.n` over a copyable field no longer clears `h`'s drop flag"
- Follow `wild_release_all()` with `exit`; measure inside `exit`'s operand — see "`wild_release_all()` is followed by `exit`, or TYPE-062"
- Expect the aggregate to stay live, dropping its siblings (S-26) — see "A `move` or `pass` out of a FIELD leaves the type's vacant value"
- Expect `Box<Point>.eq` to need `Point: Eq`, asked at the CALL (D-256) — see "A derived body reaches every member through the trait it derives"
- Gate builtin-kind methods in both via the one `types.npk` predicate — see "A builtin kind's fixed method set lives in the checker AND the emitter"
- Annotate: `Opt<int32>:o = Opt.None;` (TYPE-022); `pick` an `Optional` via `??` — see "A generic enum's payload-less variant needs the annotation"
- Grep the twin spelling (`=>`/`=>!`, `?!`/`?|`, both `pick`s) first — see "A rule written for one spelling of a construct is owed to the other."
- Use a prelude symbol before asserting on it in IR (D-262) — see "A prelude function is in an emitted module because something referenced it"
- Store a `T` as `move T:v` + `move(v)`, read `move(s.items[i])` through a pointer parameter (D-264; through this frame's own value it is TYPE-104 since 177b); `move(x)` spends a scalar too — see "A `T` is move-only in a generic body"
- Quote `build/npkc.ll`'s sha256 to other machines; compare object sizes — see "The ladder prints its digests, and the emission's is the one that travels"
- Use `pick (move(v))` for `Self->`; no selector inside the arm (TYPE-067) — see "A lending `pick`'s binding is a VIEW, and a view has no address"
- Check a floor primitive's siblings for the same edge — see "A primitive's empty case is the runtime's to handle, and its neighbour is the model"
- Test drops in a function that RETURNS; `exit` never drops `main`'s owning locals (D-183) — see "`exit` runs joins and defers and no drops"
- Name only parameters in `old(...)`; repeat clause keywords, never a comma — see "A contract is a check in every build and a row in the manifest"
- Expect an undischarged `prove` to fail only `npkg verify` (`NITPICK-VERIFY-001`) — see "A `prove` is refused by the VERIFIED build only"
- Give a counted loop a positive literal step (TYPE-068); a computed step is a `loop-step` row — see "The counted loop's head is checked"
- In verify tests, name one `exhaustive checker` row per `pick`, both spellings, CODE lines only — see "The encoder is path-sensitive"
- Never use a rule added this cycle as a negative self-check case — see "A runner's negative self-check case runs under the SNAPSHOT"
- Import inline-module types (`use m.{T};`); private is RESOLVE-003 — see "A module member is called `m.f(x)`, read `m.MAX`, imported `use m.*;`"
- Use `@` elsewhere (BORROW-014) — see "A `$$i`/`$$m` claim is a whole call argument or a pointer local's whole value, and `@` claims nothing"
- Never `@`, `$$i`, `$$m` or pointer-receiver-call a `fixed` binding or field (TYPE-071) — see "A `fixed` binding has no address"
- Wait for the refresh; else RESOLVE-002 (D-205) — see "The compiler's own `failsafe` cannot name a NEW prelude identity until a snapshot refresh"
- Profile with callgrind over `npkg/main.npk` (~15 min), read the EXCLUSIVE top; `perf` can't run here — see "Measure before attributing a cost"
- Keep shifts in `0 ≤ n < width` (TYPE-070); a computed shift traps, so `failsafe` names `(ShiftRange)` — see "A shift's amount is checked"
- Write a mask wider than 64 bits as a numeral; a computed one stays `open` (D-280) — see "The bit-vector crossing stops at 64 bits"
- Run `--record` in the commit that adds twisted-typed code to `src/` or the prelude — see "Every twisted compare and cast out is an `err-exit` row"
- Treat a guard inside a clause or `prove` as part of the proposition (DEF-33) — see "A proposition holds only where its evaluation does not trap"
- Bound each float symbol both ways against literals (D-281); `prove(a + b > a)` alone stays `open` — see "A float row needs bounds for tier 2"
- Annotate a `simd(...)` context; integer lanes need `(IntOverflow)` — see "`simd` lanes are terms, and a `simd` local's lanes are its versions"
- Re-run `tcb_floor.py --write` and `verify --record` with any floor edit — see "The floor is specified now, and an `open` floor row is a red run"
- Count guards as `@npk_trap(i32 CODE)`; `?!`/`!!!` go via `npk_raise` — see "A program's raise is `npk_raise`; a guard's trap is `npk_trap`"
- Put floor allocas in the entry block, fully defined — see "Every alloca of the floor sits in its entry block and is fully DEFINED there"
- For a new floor syscall: row first, `gen_tables.py`, then a `kernel_effects.npk` EQUALITY case — see "The kernel-effect table is ONE authority"
- Read a floor model against its code CASE BY CASE; the belt proves only names (E-3) — see "A named block is not a modelled one"
- Never name a `func:` or callable after a builtin (RESOLVE-001); `gen_tables.py` writes unless `--check` — see "A builtin's name is the compiler's"
- Default to the safe reading (DEF-54) — see "When a decision ENUMERATES the cases it knows and defaults the rest, the default must be the safe reading"
- Keep the twins byte-identical (D-295) — see "The floor's models are read TWICE, and a probe with two cases in one file is read against the file"
- Iterate rejection files with `quickcheck.py` or the stage's tool; finish full — see "The harness's `--only` reaches the UNIT tests alone"
- Write each assumption's ARGUMENT beside it — see "A floor spec clause is a HYPOTHESIS ABOUT THE CALLER, and TCB.md §4d says who keeps it"
- Write each translator clause (`objects`, `frame`, …) once per section — see "What the translator reads once is written once"
- Time one z3 over the whole file, wall-clock beside rlimit; READ a hang-net red (D-297) — see "A solver cost is measured in the RUNNER'S OWN MODE"
- Mark every `// stress:` program `// explore: N` or `// explore: no <reason>` — see "A concurrency test is EXPLORED as well as stressed"
- Read a control's ROUTE (DEF-57) — see "A control proves sight of its OWN defect only when the schedule that finds it goes through that defect"
- Let only a real fault enter `npk_trap`; a watcher parks — see "An executor that sees `@npk_frozen` is watching a trap, not making one"
- Share an atomic via `wild` storage and `atomic_from_ptr` (`atomic_threads.npk`) — see "An `atomic<T>` cannot cross a spawn"
- Never put `"split-stack"` on a floor `define`; chain within a quarter of 64 KiB — see "Every emitted function checks its stack; the floor's do not"
- Name `(CastRange)` too if a float casts to an integer (D-306) — see "Every `failsafe` names `(StackExhausted)` and `(MachineFault)`"
- Choose a "none" the domain can't produce, and check something enforces it (DEF-69) — see "A sentinel is a value the domain never produces"
- Re-run explorer controls after any startup step — see "A floor global whose initial value is not zero gets a STATIC initializer, never a boot loop"
- Find one-point windows with HOLD (`hold-at:`, `NPKX_HOLD1..4`), not kept seeds (DEF-67) — see "A kept explorer seed goes stale with no signal"
- Write a new executor or TLS word at the rebirth in `npk_thread_start` — see "A spawned thread's floor state is a pool entry, reborn per thread"
- Give a kind a flags home before its first `pub` — see "A declaration's flags live where its kind says, and a slot read as a flag word must BE one"
- Put `// expect-error:` on its own line; a file with none is skipped silently as a fixture — see "An expectation is a `//` comment of its OWN LINE"
- Spell the pid with `sys_pid_tag()` (DEF-137); length moves the explored schedule — see "A per-process temp path spells its pid FIXED-WIDTH"
- Keep bounds `int64`-fitting integers (TYPE-068) — see "A counted loop's operands are widened by their own signedness, `till` never infers a direction, and a bound is an integer that fits the `int64` counter"
- Cast `=>! wild T->` for storage with no value yet — see "A store through a pointer drops the old pointee when the pointer names MANAGED storage"
- Expect `move(x)`/`pass x` to zero the slot (DEF-120); each one changes the emitted text — see "A moved-out whole binding is VACANT"
- Expect coroutine flags at frame role `50 + ordinal` (DEF-121) — see "A consuming `pick`'s arm is a SCOPE, and its bindings drop at the arm's end"
- Avoid TYPE-089 (`move`) and TYPE-090 (`fall`) — see "A `where` guard decides and does not consume; a `fall` lands on an arm that binds nothing"
- Treat a `pick (move(e))` binding as an owner: a second `move(x)` is MOVE-001 — see "A consuming `pick`'s binding is a binding to the move rules"
- Claim `$$m` to write; read with `$$i` or `@`; never pass `$$i` to a writing callee — see "A write THROUGH a `$$i` holder is BORROW-013"
- Rely on both (DEF-127, DEF-134) — see "A `for` binding ends with its loop, and a by-value receiver through a pointer is the pointee"
- When a rule lands, sweep under BOTH checkers and read every site — see "A rejection file's silent site is invisible to D-237's set rule"
- Run `verify --record`; quote `manifest_gate.py`'s zeros — see "ANY `src/` change moves `nitpick.obligations`, and the in-process checks cannot see it"
- Run `harness.py --only tests/backend/` before committing an emission change — see "A change to emitted TEXT breaks the emitter's unit tests"
- Link the test object against the previous floor too; passing on both tests nothing — see "A floor fix is measured against the floor before it"
- Behind a pointer write `(<-p)[i]`; `p[i]` is TYPE-082 — see "A `List` is indexed `l[i]`, and changed only through its operations"
- Make the rule hold of the field's vacant value (TYPE-077); a limited field has no address — see "A field may carry its own `limit<Rules>`"
- Spell `uint64` past 2^63−1 with bit ops (`~0u64`), else TYPE-076; FNV basis is deliberate — see "A constant means what the run time means"
- Re-record with new arithmetic in `src/`/`lib/`/prelude; never copy a row count — see "Every plain `+ - *` and negation has an `overflow` row"
- Expect `rows.txt` to have TWELVE fields; elision needs every context row — see "A guard inside a clause check has a row per context the check runs in"
- READ a `hung` red control before re-running; its net is 300 s, not 60 — see "An explorer control's finding seed may spin for half a minute"
- Use `+% -% *%` for wrapping (hashes, PRNGs); plain integers and `simd` lanes only (TYPE-078) — see "Modular arithmetic is spelled `+% -% *%`"
- Write no `sealed`, touch no `hidden` field outside its module; built-in headers are sealed — see "`sealed`/`hidden` draw the private-member line"
- Loop over a binding's `.len`/`.count` so `bounds` rows discharge — see "An index's proof is a length TERM, and a length term belongs to a binding"
- For a construct emitted more than once, check what the belts count (DEF-82) — see "A guard inside a `defer` body is one row and several traps"
- Keep 2^47's four spellings equal (`check_len_ceiling_agree`); never say "proven" — see "Every length is at or below 2^47, and the allocator is why"
- Name `(OutOfBounds)` in any program calling either — see "`string_from_bytes` and `#wild_slice` are guarded, and arm `OutOfBounds`"
- Name it in every pusher (D-308) — see "A `List`'s `count` and `cap` carry `limit<ListLen>`, so a program that pushes to one names `(LimitViolated)`"
- Bracket new per-module prelude output in `emit_program.npk` (`check_prelude_trimmed`) — see "A prelude RULE's predicate is an item"
- At a member read through a pointer, ask the pointee's kind (`b.cap` on `buffer->`) — see "The encoder's length fact must look THROUGH a pointer"
- Give it `decreases` (before `invariant`) or `unbounded` (TYPE-072); name `(DecreasesViolated)` — see "A `while`/`when` loop states why it ends"
- Check roles in use (0–7+, 20–25, 30+k, 41, 42–44, 50+k, 60+k) before adding one — see "The frame roles 42, 43 and 44 are the measures'"
- Put it before `never fails`, recursive groups only (TYPE-074/075) — see "A FUNCTION's `decreases` is checked at every call inside its recursive group"
- Write the measure with the loop; hoist a call bound into a local — see "Every `while`/`when` in the tree states its clause, and a new one must"
- Hoist a pointer or by-value-aggregate bound: `int64:n = x.count;` — see "A measure decides only over STABLE terms, so write the bound as a local"
- Expect a violation there as TYPE-069 at the loop (`fold_while`) — see "A `decreases` in a `comptime` body is checked by the evaluator"
- Add it to the runners' generated failsafes too; prelude loops have measures (REACH-002) — see "Every `failsafe` names `(DecreasesViolated)`"
- On RESOLVE-001 from two hoists, keep the first local and drop the second declaration — see "Two hoisted counts in one scope collide"
- Run `gen_tables.py` after it; `npkc` embeds `prelude_source.npk` — see "The generated prelude is regenerated after a sweep of `src/prelude/`"
- Set `x.fe.terminated` only at `unreachable` or `ret` — see "Emitting a branch to the label that follows does not mark the block terminated"
- Pick a deadline only a hang reaches (60 s, not 5); READ a red under load (DEF-85) — see "A test's join deadline is a HANG NET, never a verdict"
- Put the pid in `/tmp/npk_<name>` and unlink it at the end (`trap_stops_runner.npk`) — see "A program test's temp path carries its pid"
- Treat an `EMIT-002` in `tests/accept/` as a compiler defect — see "An accepted file is also EMITTED"
- Ask who frees a `_` payload; churn-twin it under `NPK_HEAP_STATS` — see "`_` in a `pick` pattern binds nothing and keeps its position"
- Sweep with full `npkc`, not `tools/check`, to ask "does it compile" — see "A whole-tree sweep with the CHECKER sees no emitter refusal"
- After encoder changes run `vprog.py` over `tests/verify/` first — see "A by-value struct's field is one term while nothing writes the binding"
- Match the trait's `move`s (TYPE-014); `.clone()` inside to own — see "An impl's parameter is `move` exactly where the trait's is"
- Use `ident_slot`; `fnem_lookup_idx` is for minted names only — see "The emitter resolves an identifier by the resolver's symbol, never by its name"
- Expect `'\u{…}'` and chars above U+00FF to be `char32`; a `char8` slot refuses (TYPE-007) — see "A character literal has a width"
- Never expect "the first to fail in time" (D-334) — see "The join relays the EARLIEST-SPAWNED child's error"
- Bound waiter loops and handle the error; `?! E` traps now (DEF-147) — see "An expired `timedwait` fails without re-acquiring, the guard spent"
- Never `destroy`, assign, `move` or `$$m` a crossing before the block ends (BORROW-016) — see "A spawn LENDS its crossing until the block's join"
- Read `argv` in place; no cstring `.clone()` in `src/`/`tools/` yet — see "A `cstring` is string-shaped and OWNS the copy `to_cstring` makes"
- Build dev by hand (`.internal/twofloor_dev.sh`); `quickemit.py` is WRONG — see "A floor ABI change refreshes the snapshot in TWO hops"
- Pass only an owning place, no pointer on its path (TYPE-091); avoid DEF-159's shape in `src/` — see "`destroy` takes the OWNING place"
- Use `a.cmp(b)` for strings; floats are TYPE-088 — see "`<=>` orders an integer, a `char`, a kernel identifier and the twisted kinds that order"
- Spell a minimum `(-127i8 - 1i8)`; `-128i8` is TYPE-031 — see "A certain constant division is refused wherever the folder decides the pair"
- Make type predicates answer `TY_ENUM` by its payloads (DEF-160) — see "An enum payload carries an address as a struct's field does"
- Expect a field view moved out to stay BORROW-001 (`collect_moved_place_refs`) — see "A moved-out owning value carries what its place holds"
- Give a new binding kind its own `assign_assign` branch, or it stays MOVE-001 — see "A `move` parameter's re-assignment is an assignment"
- Run `.internal/handoff_35/set_check.py` on a WIP — see "A `pick` does not select on a pointer, and a new TYPE rule can silence an ANALYSIS file whole"
- Write `f(x)`, never `x |> f` or `f <| x` (NITPICK-PARSE-014) — see "The pipe operators are struck"
- Name only the selector's variants (RESOLVE-002); `mod:error;` is PARSE-001 — see "An arm over an enum names one of ITS variants"
- Expect module-qualified names via `type_display_qualified` (DEF-126) — see "A mismatch between two same-named types names their modules"
- Expect `(-5i32..-2i32)` to fold (`pat_bound_value`); else `iv_broken` (DEF-132) — see "A range pattern's bound is read through the folder"
- Move arms with locals into own functions — see "A function the expression recursion passes through at every level holds a DISPATCH, not the arms"
- Have new recursive rules ask `p_too_deep`; members via `p_member_name` — see "The parser's descent has ONE bound, and a type is part of it"
- Use a variable — see "`pkill -f PATTERN` from a Bash tool call kills the call itself when the pattern's text appears anywhere in that call's command line"
- Put `cd` on its own line or in `( … )`; kill a wrapper first — see "`cd X && <command> &` runs its `cd` in the background job, not in the shell"
- Expect TYPE-043 otherwise, `dyn` methods included — see "An `async` METHOD is called under `await` or spawned with `drop`"
- Avoid MACRO-010 — see "A macro body is declarations or statements, not both; a broken body expands to nothing; a declaration's modifiers are read past"
- Write each site's line with its `expect-error-at`; a silent site fails (D-332) — see "A rejection file names ONE `expect-error` line PER SITE"
- Test PARSE-0NN and parser MACRO codes in `tests/frontend/parse_*.npk` — see "A refusal the PARSER makes is a unit case, never a rejection file"
- Make a new node constructor push height and log; add new kinds to `ast_depth.npk` (PARSE-012) — see "No tree nests deeper than 256 levels"
- Pass a rejection or accept file's flags in a `// npkc-flags:` header line — see "The build mode is the front half's"
- Never give one type arguments (TYPE-016); no `string<char16>`/`<char32>` until 1.6.1f — see "A builtin scalar takes no type arguments"
- Use literals, not expressions (TYPE-035) — see "A module constant of a float, fixed-point, `tbb` or ternary type is WRITTEN, not computed"
- Bound a type-resolving fold (`stamp_depth`); `comptime(…)` must fit its slot (TYPE-031) — see "A folded value is held to the type it lands in"
- Make a new literal reader ask the node's TYPE first — see "A literal's PAYLOAD is its value only for a plain integer, a `tbb` and a ternary"
- Never name anything `pid`, `tid`, `fd`, `uid` or `gid`; `tid` fails as PARSE-002 at first use — see "`tid` is a type keyword"
- Use `objcmp.sh`, `fnorm2.py` — see "Two emissions that differ only in how a constant is SPELLED are compared as ARTIFACTS and through a reference"
- Include texts long enough to split the roads (`float_literal_kat.npk`'s `roads`) — see "A test must hold the text that tells the roads apart"
- Gate statement arms on `fold_frames`; end arms in `give` — see "The compile-time evaluator runs statements only inside a `comptime func:` call"
- Write via `variant_tag_of`, not `num` — see "An enum value in the evaluator is its variant's POSITION, and since D-356 it leaves as the variant's TAG"
- Write a body needed at compile and run time twice (`c_f`/`r_f`); else `llc` sees it undefined — see "A `comptime func:` is emitted nowhere"
- When adding a bound, ask what RESETS it — see "The evaluator short-circuits, and a fold entered from inside an evaluation is part of it"
- Never repeat a value arm in a test of something else (DEF-212, OPEN) — see "Two value arms with one value reach `llc`"
- Record the user's words, date, session and questions in the queue-holder's NEXT commit — see "A relayed answer is recorded with where it was said"
- Use `float_const_text`; change it with the encoder's `fp_literal` — see "A float constant has ONE writer, and it writes BITS at both widths"
- Regenerate vectors via `float_vectors.py --write` — see "`float_round(text, width)` is the conversion, and its answers come from exact rationals"
- Ask where the evaluator reads a literal (DEF-205) — see "A `comptime(...)` operand is typed by NOBODY: the compile-time evaluator alone reads it"
- Compute an infinity, never write one; literals rounding to inf or 0 are TYPE-031 — see "A float literal FITS its type, and its length is free"
- Put new float-literal rules in `float_text_ok`, once; probe every position — see "A float literal's rules follow its WIDTH, whatever gave it one"
- State it as `ex <= text.len + 1000`; test a nine-digit exponent, plain and `--obligations` — see "A bound on a text is stated against the text"
- Say which input family went untried; LLVM caps the exponent at 24,000 — see "A measured claim has two halves, and a measurement has a domain"
- Test LEX-009 in `lexer_numeric.npk`, not a rejection file — see "A float literal is its production, and its tail is a suffix or nothing"
- Expect `2.5i32` to be TYPE-031 and `flt256`/`flt512` TYPE-001 — see "A literal with a fraction takes a float or fixed-point suffix"
- Use `suspend_until`/`suspend_io`/`io_watch` only in `async` (TYPE-043), parks never in `defer` — see "The task builtins are `async`'s"
- Put a channel's level ABOVE any mutex held while sending or receiving (LOCK-001) — see "A channel's LEVEL is a lock level"
- Never lock in a prelude-trait impl (LOCK-002); guard outside the call — see "An implementation of an undeclared trait method acquires nothing"
- Declare exact `acquires N` if called under a guard — see "A `<=`-bounded trait method is called with nothing held; a hold is visible or it is nothing"
- Write no cycle (MACRO-004) or nested `macro:` (MACRO-005) — see "A macro cycle is refused at its declaration, and the edge is what the body writes"
- Arm `expand_in_*`, `blank_*`, `clone_*` — see "The expansion walk reaches every expression, and every instantiation is its own copy of the body"
- Avoid MACRO-011 — see "A macro parameter is substituted wherever an expression stands, and cannot be a type's name or a name the body declares and uses"
- Tell instances apart by type arguments, never signature or terms — see "A generic function's instance is its TYPE ARGUMENTS, at every reader"
- Expect TYPE-093 otherwise — see "An enum variant's explicit value is a bare integer literal in `[0, 2^31 − 1]`, distinct from every other tag"
- Use the resolver's binding wherever a walker looks a NAME up (DEF-196) — see "A compile-time binding is the resolver's, never its spelling"
- Answer it only via `macro_may_bind`; invoker generics are TYPE-001 — see "A type's name in a macro body resolves where the macro was written"
- Do it first (DEF-191) — see "When a test answers wrongly, hand-write the shape without the feature under test before reading the feature's code"
- Expect `fold_chain` in the message, deduplicated without it by `fold_said` — see "A compile-time failure names its call chain"
- Read every agent's diff and report whole and ask how each mechanism fails; at most three agents at once — see "Read every delegated diff whole, and ask its author how each mechanism FAILS"
- Add the arms REACH-002 names; a `dyn` call reaches every impl — see "`failsafe` must name what the PRELUDE can raise on the program's behalf"
- Change the layout or triple in emitter, floor, shim AND pin in one commit — see "Every module of ours states the pinned layout and triple"
- Read `collect_call_refs` with `x.reporting` off; never on a bare builtin — see "A call's result holds a borrow by PROVENANCE, not by shape"
- Copy a `T` only under `T: Copy` (TYPE-046) — see "`Copy` is a prelude-owned MARKER, and the bound `T: Copy` licenses the copy"
- Never name the emitted function's parameter in an arg (RESOLVE-002) — see "A macro ARGUMENT is the caller's text and resolves at the invocation site"
- Carry them in new expander paths — see "The hygiene marks are COUNTS in a node's flag word, and whatever replaces or copies a marked node owes them"
- Bind via `ident_bind`, count new binding forms in the pre-walk, probe with `vprog.py` — see "In the SMT encoder a spelling is not a binding"
- Before calling an inconsistency a defect, check whether another rule separates the spellings (DEF-220) — see "Read a finding against the reference's OTHER rules before calling it a defect"
- A leaver sets the walk's road dead (`stmt_exits`, `stmt_completes` gone since 177d2b2) — see "A bare `#unreachable();` leaves, and a leaver is a row in BOTH lists"
- Keep `emit_fit`-lowered kinds out of `temp_producer` (DEF-227) — see "A temporary is registered ONCE, by the one site that produces its value"
- Never register the final value or an item (F-037) — see "A template's pieces are the statement's temporaries, and its value is its own body"
- Add operand kinds to `type_kind_has_elem` (TYPE-018) — see "A generic function may not instantiate itself at a type built from its own parameter"
- Extract with `llvm-20-dev`; rebuild engines in a fresh `ENGINES_ROOT` — see "A toolchain pin is MOVED by measuring first, with the machine untouched"
- Measure headers at the final line count — see "A struct literal that writes several `sealed` fields from outside their module is ONE report"
- Keep a refused literal a LITERAL token; test counts in `parse_one_report.npk` — see "A refusal at the lexer's or the parser's seam is ONE report"
- Bail on `p_in_panic` post-header — see "A declaration whose header fails is ONE report, and a declaration's recovery knows a bracket and a terminator"
- Never assign it (ASSIGN-002); write through no `fixed` view — see "A `fixed` parameter is written by its caller and never by its body"
- Declare `string_bytes` readers `fixed uint8[]` (TYPE-086) — see "`fixed T[]` is a TYPE, the read-only view, and a view's rights travel by its type"
- Check whether the target's own refusal (TYPE-024) comes first — see "A write or an address into something that is not a place is ONE report"
- Run `gen_tables.py` after any prelude edit — see "A `frac`'s parts are its readable parts, and the prelude is regenerated after any edit"
- Never overlap them — see "A harness and a manifest re-record in one worktree RACE; the harness starts after the record, on the committed final tree"
- Use `sitenorm.py`; diff `rows.txt` by hash — see "A prelude edit moved EVERY program's emission through D-179's site table until landing 126"
- Never write through it (TYPE-086) or take an element's address (TYPE-071); writers take `T[]` — see "A `fixed` slice is read-only through it"
- Unwrap an `exit` operand to `int32` first (TYPE-007); grep `e.expected =` sites — see "An `exit` operand is held to `int32` as any slot's value is"
- Vacate at every flag clear; call `mark_root_taken` per new address lowering — see "An address-taken binding drops unconditionally at its scope exit"
- Value all variants or none (TYPE-093) — see "An enum values every variant or none, and a macro parameter cannot name what the body emits"
- Wrap a builtin in a function to pass it (TYPE-054); when a typer returns 0, ask who reported — see "A builtin is called, never named as a value"
- Resolve names in one place (`fixed_global_sym`) — see "A module binding may be initialised from another `fixed` module binding of ANY type"
- Never inside `if`, `when`, a loop or an arm (REACH-001) — see "`failsafe`'s pick may stand in a bare block, a statement macro's expansion among them"
- Carry merge facts in one function (`state_take_definite`) — see "A `pick (r.is_error)` whose error arm leaves checks the `Result` for what follows"
- Expect TYPE-094, TYPE-040, TYPE-024 — see "A `give` lives in a pick EXPRESSION's arm and a `fall` in any pick arm, the INNERMOST pick governs, and a `defer` body leaves for nowhere; a `frac` member is never a place"
- Ask `ll_member_type` and skip `NIL` in new aggregate lowerings — see "A `NIL` member of an aggregate lowers as `{}` and is never touched"
- Never name anything `on`, `any`, `buffer` or `acquire` — see "No keyword is a declared name, and the compiler says so where the name is written"
- Ask `const_init_verdict` for constant-only rules — see "A `joins` deadline, an attribute's name and an `opaque struct`'s position are checked now"
- Keep mutable state in `main`'s scope (TYPE-055) — see "A module binding is `fixed`, with or without an initialiser"
- Use `ll_fn_open` — see "Every emitted `define` carries `null_pointer_is_valid`, and an emission comparison across landing 115 is read with it stripped"
- Declare it in the borrow's block (BORROW-002) — see "A holder this frame owns is bound by its block, and a callee's store is asked the same question"
- Use a `fixed` binding instead — see "A `comptime` value parameter is RESERVED: `NITPICK-TYPE-095` at the declaration, once, and nothing at the uses"
- Peel it first — see "A method's symbol names the impl's TARGET, and a pointer receiver is peeled before every reader of the receiver's type decides anything"
- Use `NIL` there (else TYPE-096) — see "`NULL` is a `wild` pointer's value, and a plain `T->` that may be absent is `T->?`"
- Write new tokens/nodes into the references; run `gen_tables.py` — see "`??!` is the Optional's unwrap-or-trap, and it is `?!`'s twin in every rule"
- Cast it or declare the slot `wild` (TYPE-097); census with the checker — see "A wild pointer enters a plain pointer slot only as `v =>! T->`"
- Expect TYPE-098 — see "A `comptime func:` is called inside `comptime(…)`, at a constant site, or from another `comptime func:`, and nowhere else"
- Render it via `variant_tag_of`, never `num` (D-356) — see "A payload-less enum variant is a constant outside the evaluator"
- Implement only your own trait or type (TYPE-099) — see "An impl names at least one type or trait of its own manifest's tree"
- Make every generator satisfy every checker rule — see "A driver method may take `int8[]`/`uint8[]`, and `use a.b.name;` binds `name`"
- Write via `irw_line` — see "A program's site table holds the sites its kept text references, and a site table is DENSE against its chain calls"
- Mind BORROW-015 — see "A `buffer` is indexed `b[i]` and ranged `b[lo...hi]`, and a `#wild_slice` over a header's `.ptr` is a VIEW of the header's owner"
- Read `SourceFile.path` as a KEY — see "A file is ONE module whatever spelling names it, and the source manager's key is the file's identity"
- Route method symbols via `bound_method_sym`; ask `emit_is_trait_qualified` first — see "`Trait.m(x)` reaches what `x.m()` reaches"
- In escape.npk ask `esc_place_root`, not `place_root` — see "An explicit `<-` is a place step to both borrow analyses, as the auto-dereference is"
- Trace BORROW-015 with `npkc FILE --dump-refs OUT` — see "A pointer VALUE handed to a callee is checked against the views through it, as `@place` is"
- Compare run-time values in a `where` guard; over floats use `if` (TYPE-065) — see "A `pick`'s value pattern is a constant of the selector's type"
- Never end digits in `_` (`10_` is LEX-003) — see "A numeral's digit run ends in a digit, and an attribute decorates only what keeps one"
- Avoid MACRO-002 — see "A macro takes no type arguments, its body declares only what an expansion can emit, and MACRO-009 notes the right invocation"
- Return `ArmTerm { mine, t }`; walk the arguments — see "The obligation encoder's arms are frames of their own, and a new arm is a function and a test"
- Test extremes — see "The encoder's Int form of a mask computes on the mask's numeral in `int64`, so the width's two edges are answered, never computed"
- Never re-walk — see "A body nested in a body is walked ONCE per level by every front-half pass, and a `pick` used as a value gives on every path"
- Loop `pat_alt_count`/`pat_alt_at` — see "A `pick` arm names several values with one body, and every reader of a pattern walks an arm's ALTERNATIVES"
- Add arms as functions — see "The emitter's rest dispatch is two tables that must agree, its helpers write where their lines stood, and `emit_cast_values` never evaluates"
- Measure frame allocas and stack high-water; never assume — see "A frame on a chain's path holds its recursion's operand and nothing after it"
- Give `field_store_root` an answer for every new place kind — see "A field of a binding this frame owns is that binding's own storage"
- Ask `symbol_is_param` — see "A `for` binding is a block-scoped local to the escape and aliasing analyses, and ONE predicate says what a parameter is"
- Extend `record_refs_through_indirection` for new frame pointers — see "A store through an indirection lands where the indirection points"
- Peel pointers in kind-keyed `emit_method_call` intercepts — see "An atomic's methods lower through a pointer, and `--reach` lists the arms"
- Write `comptime(width::<int32>())` — see "A generic `comptime func:` is called with its type arguments written, and a comptime body may `move`"
- Hand a storing callee `arr[lo...hi]` itself; a slice local or field is BORROW-009 — see "A slice parameter's element is a store-matrix slot, and a slice argument is a destination"
- Step a store walk over a range of an array or `List`; a slice's range is an indirection — see "A range of named storage on a store's path is a step over that storage"
- Compose a pointer's path below it onto its target (`hp.o` targets `h.o`, not `h`); give a new recursive escape walk `decreases <fuel>` — see "A write through a pointer is a write to its TARGET"
- Ask `escape_slice_targets` for a slice's storage; read `P`/`e`/`E` and compare paths levelled — see "A slice's storage is read off its refs, and a path's text is LEVELLED"
- Resolve a rootless (call-result) pointer by its provenance (`escape_pointer_targets`), not a place-chain reader; follow a pointer under a slice to the pointee's chain — see "A call-result pointer has no place chain, and a slice through a pointer reads the pointee's chain"
- Model a freeze-against-write party on the VIEW party (VIEW-like, `summary_judged`), never a standalone kind — see "A new aliasing party that must conflict with writes is VIEW-LIKE, not a standalone kind"
- Set `x.esc.cur_fn` when the aliasing pass asks an escape reader (DEF-311); resolve a deref write through `rootless_deref_base` (DEF-309); test every node of a `destroy` receiver's path (DEF-310) — see "An escape reader asked from another pass needs the function it reads SET, and a place written at or below a dereference is resolved through the pointer below it"
- Raise a new VIEW-like party wherever a view is raised (`prescan_view_parties`, `acc_call`) and admit it wherever a view is judged (`check_view_parties_at`, `check_pointer_view_parties`) — see "An element-address party is raised wherever a holder's refs carry one and judged by every pointer reader, as a view is"
- Route a rootless written place to the slice dispatch, resolve a carrier through its chain, REFUSE past the fuel (BORROW-009), and step `raw`, `?!` (`ExprEmphaticUnwrapExpr`, not `ExprRelayExpr`), `??!`, `relay`, `await` and the casts in every kind-enumerating walk — see "A rootless place is asked what its slice views, a carrier is read to the runs its chain holds, the walk fails closed past its fuel, and every kind-enumerating walk steps the unwrap operators and the casts"
- Step a dereference and a cast in every place reader of both analyses (`collect_view_refs`, `arg_place_chain`, `esc_place_root`; `path_steps`, `is_place_chain`, `place_root_symbol`, `peel_ptr_casts`), fail CLOSED where the steps cannot be read, never retype a plain pointer (TYPE-032, D-365), and run `kindtable167.py` before adding a reader or a kind — see "A place reader's default answer is a verdict, and landing 167 made the dereference and the cast steps of every reader"
- Resolve a spawn's pointer argument and a whole-pointee write's pointer to their target (`lend_through_pointer`, `ptr_place_written_whole`) — see "A spawn's lend and a view of a pointee conflict with a write through an aliased pointer, the pointer resolved to its target"
- Write a step rule in BOTH path readers (`path_steps`, `path_rel_compute`) and in EVERY writer of the callee summary (`record_mut_of_call`, `record_mut_of_place`, `ref_full_path`, `dest_place`); keep the caller's WHOLE judgment of a plain address across a type boundary (`admit_written`, build 16); vary a cast's TARGET TYPE and cut every cell NAMED and INLINE — see "The two analyses each spell a PATH, and a step rule lands in both"
- Write the four CUSTOM arms in every `expr_shape` walker and fail closed on the rest; walk every expression SLOT of a statement kind, unguarded (the slot table of `kindtable167.py`); collect a `give` from every statement kind; read a callee off the call graph; spawn an owner only by `move` — see "A pick EXPRESSION's arm is a statement list to every prescan, a `give` is collected from every statement kind of the arm, a spawned METHOD is a spawn with its receiver as the first argument, and a by-value owner crosses a spawn only by `move`"
- Walk a receiver or a sanctioned argument before judging its crossing; read `emit_child_frame` before writing a spawn rule (a by-value `self` through a pointer crosses as the POINTER, DEF-363); a `T` is an owner at a spawn; judge the receiver's walk VERDICT as an argument's (DEF-364) and test `T` recursively through `T?`, `T[n]`, `Result<T>` and a generic struct (DEF-365); a type-less method-call operand is a qualifier; a cell that `?| NIL`s its failure proves nothing — see "A spawn's receiver and its sanctioned arguments are WALKED before their crossing is judged, a by-value receiver reached through a pointer crosses a spawn AS THAT POINTER, a generic `T` is an owner at a spawn, and a name before the dot with no type is a QUALIFIER"
- Ask a move slot where its value COMES FROM (`move_slot_source`), not whether it has an address; a `move` receiver is a move slot; `exit` hides a double free; re-measure a relaxation against every cell the closed rule refused — see "A move slot asks where its value COMES FROM, not whether it has an address; a `move` receiver is a move slot; and a by-value receiver reached through a pointer is the POINTEE at an await and a spawn"
- Judge a shorthand and its long form by ONE function (`check_leaving_value`, `emit_leaving_value`) and check them with a generated twin table; a `Result` literal writes one field (TYPE-101); name a `move`-parameter function only as a callee (TYPE-100) — see "`pass v;` and `return Result{value: v};` are ONE road, a `Result` literal writes one field, and a function with a `move` parameter is not a value"
- Judge a dereference by its TARGET read where the pointer is WRITTEN (`deref_targets_hold`, `redef`), YES in a function that lends (`lends`; a `for`'s `next(@it)` and a template's `to_string` lend too), never by its chain; judge a receiver's walk VERDICT as an argument's; recurse a kind test through every kind that stores it — see "A dereference's verdict asks its TARGET, read where the pointer is WRITTEN, and answers YES in a function that lends; a walk's verdict is judged on every road that runs it; a kind test recurses through every kind that stores the kind
- Treat a template's `to_string`, a `for`'s `next`, a spawn and a `limit<Rules>` check as calls that lend/are purity-checked; prove the list complete with a census — see "An IMPLICIT call is a call, and a SPAWN and a `limit<Rules>` check LEND""
- Build a `Result` by its literal; `.err`/`.is_error` are read-only (TYPE-024), a `.err` read needs an `is_error` guard (TAINT-001), a non-return literal is slot-typed (TYPE-096/097), a vacant enum and a zero taker TRAP — see "A `Result` is built by its literal, its `err`/`is_error` read-only, its `.err` read guarded, its non-return literal slot-typed, and a vacant discriminant traps"
- Test and read a `Result` through a local whose address is never taken; bind a call's `Result` before `.value`/`.err` (TAINT-001); unwrap an `Optional` before a computed member (`o?.len`, `o?.value` are TYPE-102) — see "A `Result` is refined only while nothing can write it behind the analysis's back, and a value no binding holds is never refined"
- Run `rejcheck.py` (the harness's own comparator over every rejection file, both tools) before every commit and after any test edit following a chain; `set_check.py` sees codes only — see "A rejection header's POSITION is checked by the harness alone, so the harness's own comparator runs over every rejection file before every commit"
- Judge at the moment the code runs: a `defer` body tests `is_error` itself (TAINT-001) and nothing it reads is moved, passed or freed before its block ends (MOVE-001/MOVE-002); never move a root inside its own index (MOVE-001); compute into a local BEFORE a view (`string_bytes(s)[…]`), an `@h`/`Self->` call, an element assignment or a range view's bounds can invalidate the owner (BORROW-015/BORROW-013); a held `@h` outlives no move of `h` (BORROW-013, scope the holder); keep a `Self->` receiver effect-free, list and template literals included (TYPE-103); no `exit` in a `defer` (TYPE-040); since 176b: pass a by-value owner and free or move its bytes in no later argument (BORROW-015), put `@h` in no literal or ternary argument a later argument moves against (BORROW-013), `dalloc`/`ralloc` nothing a held `@h` points into (BORROW-013), hoist a growth out of a range view's index or bound (BORROW-015) — see "The analyses judge at the moment the code runs, and a value the emitter forms before a later part runs has a party for its window"
- Bind an owner before an operator reads it (`is`, `??`, `?|`, `?!`, `??!`, `relay`, `=> dyn`: TYPE-046 in every position, a double free); read no part off a literal (TYPE-105); take a `string?` by `move` to read it; compute a value into a local before `l[i] =` hands a callee `l`, an alias or the root pointer, or before a call hands a holder of an owner beside a live view of it, `@` at a variadic position among them (BORROW-015, the summary unread); bind the data before a `for` over a call's result or a range that writes its owner in the body, and copy out of a lending `pick` arm before a write through a held pointer (BORROW-015, either `pick` spelling); ask a cheap condition before `type_holds_elem_pointer`/`struct_field` on a hot walk (DEF-420); ask `value_arms`, never enumerate forms (PICK-001 on a new kind); a landing growing `peak_live` over 1 % tells management before its harness — see "An operator's value is a temporary, so a copy of a place through one is refused wherever it stands"
- Move through the OWNING place: `move(<-p)`, `move((<-p).s)` and `(move(<-p)).m()` through a plain pointer, handle or view are TYPE-104, `pass <-p` and `return Result{value: <-p}` TYPE-047; through `wild`, nothing this frame owns and no origin the typer cannot place, a `wild`-returning call an origin only over VALUE arguments from outside (a call's generic types are not arguments) and a bare `mcpy`/`memset`/`mmov`/`ralloc` by its destination (declare the slot `wild`, or write the declared-unchecked `move((<-(p =>! wild T->)).f)` at the one expression with a comment saying why the slot is restored or never read; never a wild HOLDER local, which reads as a retained borrow); bind the data before a `for` over a named array or slice of elements that may drop (`elem_may_drop`: a `T`, a `Self`, an owner under any depth; not a pointer, slice or function-value element) that writes at, above or below the place (BORROW-015); initialise a LOCAL before `$$m` or hand a dropping type (ASSIGN-001; a `for`, `pick`, parameter or module binding is written at its binding); a callee that moves out through a pointer parameter says so in its header; size a typer walk by its step kinds and count a face's pieces one at a time; start an argument walk at `expr_generic_count`, answer the closed direction at a fuel's end; name a cell's `_ok` by what it proves — see "A `move` takes an OWNING place and the `pass` road is its twin; a `for` over a named array or slice of owners holds its place; `$$m` of an unassigned binding of a non-dropping type is refused"
- Hand a `wild` slot only `wild` provenance, else `v =>! wild T->` (BORROW-011): a plain `@x`, a plain pointer or a header's `.ptr`, at a store, a `pass` from a `wild`-returning function, a call's `wild` parameter or a sigil's operand; `@w`, `@h.wf`, `@arr[0]`, `arr[0...4]` over a frame's `wild` slot are frame addresses, and `@w` enters no plain slot, `=>!` included (road: `((@w) =>! wild T->->) =>! T->->`); a `.ptr` goes uncast only at `string_from_bytes`, `write`, `read`, `memset`, a `mcpy`/`mmov` side, `x`'s own `.len` spelled twice, over bytes, a writer only over a non-`fixed` slice or `buffer`, with no call, ternary, `pick` or write in the argument between (DEF-469: a local before the call); `#ptr_add`/`#wild_slice` over `.ptr` cast; plain `p[k]` past constant 0 is TYPE-106; `x.ptr[i]` reads checked over any header (98 past the bound, guard an empty header) and never writes (TYPE-106: `x[i]`); compute the index first when it holds a call, unless the header is by-value storage of this frame (TYPE-106); a bare `.ptr` is an index's base, a comparison's operand, `=>!`'s operand, W3's argument or a `sys` register unless `fixed`, else TYPE-106; a `wild` value enters a plain slot only by `v =>! T->` (TYPE-097), through `give`, `??`, `?|`, `?!`, `??!`, `await`, `raw`, `relay`, `<-`, a call's element, a `for`, `?.`, a receiver, a variant's payload and a checked cast too; ask `wild_into_plain_at` alone (in `expr_wild_provenance` the same answer relaxes TYPE-104 and TYPE-032); a function with a `wild` return is no value (TYPE-100); a `$$i` of a `wild` pointee is held against a free (BORROW-013; scope the holder); a generic instance at a type holding a plain pointer or slice, into a declaration with `wild`, a storage-reading `#` form or `=>!`, is TYPE-107 (`tools/check` misses a body-only one: `tests/backend/rejection/`); build a candidate through the SEED (`??!` in `src` isn't in it); merged cells are inline modules, each `error:` its own name (RESOLVE-010), TYPE and analysis cells in separate files — see "A value enters a `wild` slot only of `wild` provenance, a plain pointer has one element, and a generic instance carries no plain pointer into a `wild` declaration"
- A store inside manual storage, by MEMORY_REFERENCE §1.1d's line, drops nothing (`<-(p => wild string->) = v` over a plain `p` isn't manual and drops): replace a live owner by `(<-(w =>! S->)).f = v` or a plain local of that cast (DEF-483; `(w =>! S->).f = v` is TYPE-024); a `pick` value as a store's base answers manual, so bind it to a plain local; a new `ExprKind` goes in both walks and `wild_table.py`'s section 4, never in a default arm; a mutant shows what a row could have failed on, and a walk whose closed end answers manual needs a PLAIN row to catch a lost arm; `break`/`continue` need an open loop (TYPE-109), a bare `break` in a `pick` arm is TYPE-110 (`break label;`), out of a `defer` TYPE-040, `pass` and `return` there too; no write and no address of a range `for`'s binding (TYPE-108; `while` jumps), an element binding is a copy, an owner's TYPE-085; a generator writes under its own root, never the cwd — see "A store inside manual storage never drops, and its walk is its own; a leaver needs an open loop; a range `for`'s binding is the counter"
- Cross an address or a plain view inside manual storage on the page: `(@w.s) =>! string->`, `v =>! T[]`, else TYPE-097, at `@`, `$$i`, `$$m`, a receiver and a `for` over an `Iterator` field (`next` by hand; `src/` crosses a claim by `@` until the seed moves, BORROW-014); room is `wild T[]`, `=>! fixed T[]` is PARSE-013; a generic's plain view at `T` is marked (`DECL_VIEWS_T`), TYPE-107 at an instance that holds a pointer or drops, a projection's TYPE-097 at the declaration, and a crossing adds no emitted text; no `wild`, `=>!` or storage-reading `#` form in a trait's default body (TYPE-112: declare it bodiless and write it in each impl, or give each type its own method), no generic with the word at an unbound `Self` (TYPE-107); a guard views its lock through its RELEASE, so a holder is declared after its lock (BORROW-002: a `move` parameter holds past the body's locals, `List<Guard>` and a `dyn` holder count, and where no type shows a guard a value with a destructor over a later shared cell, `dyn` or `T` counts, holding one or not; a `List<X>`, a generic's argument and an `Optional` or array of one count for lock order too, LOCK-001, whatever the declaration order, a phantom argument with them, and a copy of a lock pointer views the lock when it is itself the receiver; DEF-505, DEF-515 and rules 71 and 75 what's left), and a test of a release RETURNS, `exit` dropping nothing; a lock, `Channel` or arena in a block, or a `wild` pointer to one, as a receiver, crosses first (TYPE-097), and `await (<-p).recv(d)` is a channel's road through any pointer (TYPE-043); in an `async` function an address keeps the local in the frame to the end, a `when` body that parks is a loop, and a walk's new loop kind needs `loop_push`; every sync creator writes the word at +4 with `store i64 0`; `suspend.npk` still misses a value `pick`'s nested park (DEF-497, libs rule 67); a generated or unusually large cell runs under `ulimit -v 24000000` — see "An address or a plain view inside manual storage is `wild`, a default body holds no `wild` word, a guard views its lock through its release, and an address in an `async` function keeps its local in the frame"
- After a guard, a loop, an inner block's `defer`, an early `give` or an operand that may not run, test `is_error` and seal again (DEF-520, 522, 525, 526, 527, 535); a `fall` names a LATER arm (TYPE-111) and its target starts from every earlier `fall`'s state; a struct `pick` needs an arm with no guard (PICK-003); a variadic tail and a `for`/`pick` binding hold their source's borrows (BORROW-001/002; through a pointer to the tail not yet, DEF-567); a statement macro's block dies at its invocation (`scope_life_parent`; an expression macro's not yet, DEF-565); a join pairs `state_absorb_may` with `state_intersect_must` and gets its `assign_fields.py` row; an async case is its own spawned task; read a mutant's "nothing moved" through `harness_judge.py`; give a population's zero its census — see "Where two roads meet, what forbids is kept from either and what permits only from both; a `fall` goes forward and carries its road; a struct `pick` is total only with an arm that has no guard; a statement macro's block dies where it's invoked; the suspend walk counts its own steps"
- A jump lands its road where it goes (`road_out`, `leave_to`; a new leaver sets the road dead) and FLOW-001 asks that walk: re-test after a silent trip's road (DEF-570's `wl1`, `wl4`, P-1's `pw1`, `pw2`), bind before a `move` on a `continue` road a later trip reaches (`x3j`); no `pass` or `return` in a `defer` (TYPE-040); `then`/`end` grant nothing; bind an assignment's value before it moves, frees, assigns or `$$m`-claims a name its target read (MOVE-001, MOVE-002, ASSIGN-005; an inline array or struct by `type_may_drop` is exempt, and `T: Copy` isn't); a compound reads its name; a walker's own walking order is a claim about the emitter; by name only: DEF-580, DEF-574, DEF-579 (DEF-575 and the prover's order, DEF-573, closed by landing 177d2b3) — see "A jump's road is walked where it goes, an assignment's target runs before its value, and while the value runs the names the target read stand still"
- A pointer into a `List`'s buffer freezes what holds the `List`, by type (`type_heap_holds`), on every road a reader takes to it: give a new reader of an operand, a binding or a receiver the answer its siblings give (`passed_pointee`, `sym_is_sourced`, `method_recv`; an implicit `@recv` as the written `m(@recv)`), and cell every spelling beside its twin, since a release check with no cell of a spelling misses it (DEF-618); open after 177d2b5: DEF-580, DEF-591, DEF-593, DEF-596 to DEF-599, DEF-604, DEF-606, DEF-610, DEF-612 (DEF-585 closed by landing 177d2b4, DEF-587 by 177d2b5; DEF-591, DEF-604 and DEF-606 there in part) — see "A pointer is judged by what it points at, on every road that reads it"
- Give a walk a fuel whose end refuses (TYPE-024 at 64 steps, BORROW-007 past 8 pointers or holders, BORROW-009 where unrootable); claim only the forms your cells show closed; read the whole gate after touching a recursion's guard (DEF-648) — see "A walk that ends refuses where it ends, and a claim names the forms its cells show closed"
- Read a target holder for the pointers it holds; a `mcpy`-family result is its destination; a getter's pointer writes its holder's fields; draw a first line to the forms its cells close; grep the manifest's readers for a new state (`budget`) — see "A holder that is a target is still read for what it holds, and a claim's first line is drawn to its cells"
- Keep a rejection file under 200 sites: past 256 reports (`diaglist_push`, `diagnostics.npk`) the rest are dropped after NITPICK-DIAG-001 and a header written from them still matches; split by a measured line, check each merged case alone, and know `harness.py` doesn't fail on DIAG-001 yet (first in the queue's tail after 177d2h's head, rulings l.24009, l.34053 and l.35841) — see "A test file past 256 reports loses the rest, and its header still matches"

### Reserved words that read like ordinary names

Each of these has cost an edit-build-fail cycle, because the error arrives as a
parse failure some lines away from the mistake:

| Looks like a name | Actually |
|---|---|
| `pid`, `tid`, `fd`, `uid`, `gid` | the five kernel identifier **types** (D-042) |
| `limit` | the verification keyword (`limit<Rules>`) |
| `any` | the type |
| `as` | a keyword |
| `comptime`, `derive` | keywords — so `mod:comptime;` and `mod:derive;` are not modules, and the loader reports `NITPICK-RESOLVE-005` at the `mod:` line as though the file were missing |
| `move`, `buffer`, `raw` | keywords that read like ordinary local names |
| `assoc` | the associated-type keyword (D-160) — so `bool:assoc;` is not a field |
| `on` | a keyword — so `Node?:on = nd;` is parsed as the expression `Node ? …` and fails at the `:` |
| `is_err`, `defaults`, `any` | keyword forms (`is_err(x)`, D-096), a struck-but-reserved operator word (D-167), and the type — each has cost a build as a local name |
| `channel`, `atomic`, `thread`, `joins` | the constructor, the type, the function modifier and the contract clause (D-181/D-182) — `thread` in particular reads like an ordinary noun |
| `error` | the declaration keyword (D-179) — so `error` is not a local name, and `Result`'s field is `.err` |
| `gives` | the factory contract clause (D-183 1.2.6) — a channel-returning creator hands its channels' reclaim to the caller |
| `Mutex`, `Guard`, `acquire`, `RwLock`, `RGuard`, `CondVar`, `Barrier` | the sync primitives' type keywords (D-056, 1.1.11) — `acquire` interns itself only after a `.` |
| `unit` | the unit-declaration keyword (D-196, 1.3.3) — `unit:Hertz = 1 / Seconds;`; it reads like the most ordinary local name in any measurement code |
| `trit`, `nit` | the single-digit ternary/nonary type keywords (D-197, 1.3.4) — like `acquire`/`any`, each interns itself as a NAME only after a `.` (the digit extraction `t.trit(i)`) |
| `oflags`, `prot`, `mflags`, `fmode` | the four flag-family TYPE keywords (D-044/D-230, 1.4.8) — `prot` and `fmode` in particular read like the most ordinary locals in any file code; their members (`O_RDONLY`, `PROT_READ`, `MAP_SHARED`, `S_IRUSR`, …) are prelude constants, so those names are taken too |
| `fails`, `end` | the `never fails` contract clause's second word (D-002/D-163) and the `when`/`then`/`end` control-flow family's terminator (LEXICAL_REFERENCE's keyword table) — each cost the 1.4.8 executor a build |
| `in`, `mod` | the `for … in` keyword and the module-declaration keyword (`mod:name;`) — each cost the 1.5.0 executor a build, as a local named `in` (a byte source) and one named `mod` (a module name) |
| `old`, `result`, `pure` | the verification keywords 1.5.1 added (D-243, D-245, D-242): `old(expr)` is a keyword operator (the value at entry), `result` a leaf keyword (the success value, `ensures` only — `Result` with a capital R is the type, and `result`'s token is `KwResultValue` for that reason), `pure` a contract clause. `old` was a local in the SMT encoder and a test, `result` a field in `FnSig` and four unit-test fixtures — every one renamed; each reads like the most ordinary local name there is |
| `decreases`, `unbounded` | the termination clauses of D-304 (1.5.8c): `while (c) decreases n - i { … }` says why a loop ends, `while (c) unbounded { … }` that it may not. Keywords from 1.5.8c step 1 (the codes TYPE-072…075 are declared at step 0); until then `unbounded` was a function name in one test. Both read like ordinary names — a budget, a queue, a flag |
| `sealed`, `hidden` | the field qualifiers 1.5.8b step 1 added (D-313, D-314): `sealed int64:bal;` is written only by the declaring module, `hidden` is not touched outside it. Both read like ordinary names — the compiler had a local and a field named `sealed`, seven tests an inline module named `hidden`, and five more a function or a local named `hidden` (all renamed: `after_wildcard`, `sealed_any`, `nested`, `secret`) |

The worst offenders are **gone**: before D-147 (0.9.9) the balanced and hex
literal forms could begin with a letter, so `an`, `bn`, `cn`, `dn`, `tt`,
`ban`, `FFhex` were numbers, and each cost an edit-build-fail cycle when used
as a name. Now **every numeric literal begins with a decimal digit** — those
are ordinary identifiers, and the values ride a value-neutral leading zero
(`0dn` is −4, `0FFhex` is 255). The legacy `0x`/`0b`/`0o` prefixes were
removed by the same decision.

Three more shapes that are not what a C or Rust habit expects:

- **Adjacent string literals do not concatenate.** `"a" "b"` is two literals, not
  one; use `string_concat`.
- **`discard(expr);` and `defer { … }`** take parentheses and no trailing
  semicolon respectively — `discard x;` and `defer { … };` are both parse errors.
- **A file's `mod:` name must match its basename**, or the loader reports
  `NITPICK-RESOLVE-012` at line 1 — "file `other.npk` declares `mod:hello;`
  first: a file's header names the file" (D-248). (This said RESOLVE-005, the
  missing-file code, until the install README's VM test measured it, 2026-10-08.)

**`npkc` now means `src/npkc.npk`** — the harness builds and runs it for every
backend stage (IR on stdout; `llc` and `ld.lld` after, per BUILD_REFERENCE §4).
The `npkc` on PATH (`/usr/local/bin/npkc`) is still the *installed* C/C++
prototype's compiler, not this project's output; nothing installs ours yet.
(The prototype's source is `../ARCHIVE/nitpick-prototype/`.)

```
src/          # THE COMPILER — Nitpick source only; nothing else belongs here
  frontend/   #   built once, in full (analysis/, macro/)
  backend/    #   grown rung by rung (ir/, layout/)
  driver/     #   manifest, module graph, subprocess invocation
bootstrap/    # seed/ — THE COMMITTED SNAPSHOT: stage1.ll + STAMP + README (D-203).
              #   This is what builds src/ since 1.4.6; read seed/README.md
              #   before touching it. generator/ made the FIRST one and builds
              #   nothing now; harness/ runs beside `npkg` until meta/SWITCH.md
              #   retires it (D-206) — parity is a stage on every full run.
runtime/      # npkrt.ll — the runtime FLOOR, hand-written LLVM IR, PERMANENT
              #   (D-203). In every artifact; re-homed out of bootstrap/ at 1.4.6
tools/        # check/resolve_check/parse_check — the real frontend, for the harness
tests/        # SIX rejection suites, named by the stage that refuses:
              #   modules/rejection/ (loader), types/rejection/ (type checker),
              #   analysis/rejection/ (a static analysis), expansion/rejection/
              #   (macro expansion), derive/rejection/ (the derive reader),
              #   backend/rejection/ (only emission refuses: `emission`, landing 177c);
              #   the backend-rung suite retired at 1.5.4 when the last rung
              #   fell (S-47, D-271); nitpick.toml's [[test]] table is
              #   the one list of suites both runners read (D-238)
              #   accept/ is ONE suite for all of them — silence has no stage
              #   conformance/ (subset 1 compiles and runs), frontend/, grammar/
meta/specs/   # language specs — see below
meta/roadmap/ # the plan; meta/roadmap/done/ archives completed cycles
meta/LAYOUT.md# the tree, and why it departs from ../ARCHIVE/npkc-native
.internal/    # gitignored scratch area — never commit anything from here
```

**`src/inc/` is gone.** It was listed as "shared headers / includes"; Nitpick has
modules, not headers. See `meta/LAYOUT.md` for that and the four other departures
from the `npkc-native` decomposition, each with the decision that forced it.

`meta/specs/` holds ten `.md` reference documents carried over from
`../ARCHIVE/nitpick-next/meta/specs/` (the Gemini experiment), plus two written here:

- `PROTOTYPE_DELTA.md` — what changed between the prototype's specs and these,
  and which questions the carried-over set leaves open.
- `PRE_PLANNING_REVIEW.md` — safety concerns, cross-document contradictions,
  missing specs, and a suggested decision order. **Read this before planning
  implementation work.**

⚠️ **The carried-over specs contradict each other in several places** and have
not yet been reconciled — they were written for a separate experiment and some
content came from a verbal retelling of prototype-vs-new differences. Do not
treat any single one as authoritative without checking `PRE_PLANNING_REVIEW.md`
Part 3 first. Notably, the memory model (GC vs RAII) is **an open decision**, not
settled fact, despite `SPEC_GAPS_AND_AMBIGUITIES.md` reading as resolved.

## Why this language exists: Nikola

Nitpick will be released publicly for general safety-critical use, but that is
not its primary purpose. Nitpick is the **host language for Nikola**, a
physics-based AGI, and essentially every unusual decision in the language traces
back to Nikola's requirements. Without this context most of the pedantry looks
like over-engineering; with it, it is load-bearing.

**Nikola's intended users are why the safety bar is where it is.** The primary
use case is a companion for neurodivergent children, extending later to children
in long-term hospital stays, and eventually a teacher's-assistant role where each
student gets a tutor that can also help with homework at home. Several of these
goals involve **robotics**.

Repeated safety reviews of the engineering documents surfaced the finding that
drives the design: **small drift in numbers can produce behavior resembling PTSD
or schizophrenia**. Around vulnerable children that is categorically
unacceptable, and preventing it outranks schedule and effort.

Two language features follow directly:

- **`Result<T>` everywhere, no exceptions.** Errors are values the caller is
  forced to handle.
- **`exit` only from `main` or `failsafe`.** Anything uncaught must be caught by
  the runtime and routed through `failsafe` so shutdown is *controlled*. An
  uncontrolled stop with actuators live is a physical safety event, not a
  debugging inconvenience.

This is also the second, stronger reason for the zero-dependency rule below:
**past the FFI barrier the runtime cannot intercept a fault** and route it
through `failsafe`, which breaks the controlled-shutdown guarantee outright.

**Performance is a first-class requirement** — Nikola is computationally enormous
and will not reach intended speed until purpose-built hardware exists;
demonstrating viable performance is what funds getting there. **But performance
is explicitly subordinate to safety.** Never trade a safety property for speed.
Raise the tradeoff instead.

When a safety mechanism looks excessive or redundant, preserve it. The standing
instruction is that these requirements remain as they are or become *more*
pedantic if required.

## The hard constraint

Nitpick is a safety-critical language, and this compiler is subject to formal
verification requirements. Consequently:

**No external dependencies. No C, no C++, no Rust, no Python, no third-party
packages of any kind.** Everything in the trusted computing base must be
verifiable, and an unverified third-party toolchain or runtime breaks that
guarantee.

This is not a stylistic preference and it is not negotiable. When a task appears
to need a dependency, the correct response is to surface the tradeoff and design
an in-house replacement — never to quietly add one. Expect a large share of the
low-level work to be hand-written LLVM IR, which is the level at which the
project can do systems work without inheriting a runtime.

The build-out is therefore much larger than a compiler of comparable scope would
normally be. The prototype (see `../ARCHIVE/nitpick-prototype`) exceeded 50k lines *with* heavy
C/C++ dependency use; this implementation is expected to be bigger precisely
because those dependencies are being replaced with verifiable in-house code.

## Bootstrap strategy: the capability ladder

The frontend is built **once, in full**. The backend is grown **incrementally**,
rung by rung. The entire point of this arrangement is to avoid rewriting the
parser at every bootstrap stage — a failure mode that the predecessor efforts hit
repeatedly.

**"Built once" means do not REBUILD — not do not extend.** The failure this was
written against is concrete: the previous attempt's parser supported only certain
keywords at each step, so every rung meant going back and teaching it more
syntax. The fix was to have the parser accept the whole language and forward what
it does not yet understand, letting the BACKEND carry the incompleteness as a
named refusal. That is where the ladder lives.

Practical consequence when proposing changes: treat the frontend as the stable
component and the backend as the part that advances. A change that would require
reworking the lexer/parser/AST **to unblock a backend rung** is almost always the
wrong shape — the rung should refuse by name instead. But **adding a production
because the LANGUAGE genuinely needs one is ordinary work**, not a violation of
this; judge it on its real costs (node-kind coverage across every walker,
verification surface, downstream obligations). Raise it either way, because a
grammar change is a language change and those are the user's call.

## Memory model

The language has four allocation regimes, spelled as modifiers in
source. **`DECISIONS.md` is the authority here**, not
`../ARCHIVE/nitpick-prototype-docs/specs/memory_specs.txt`, which still describes a collector this
language does not have:

| Modifier   | Regime                                                      |
|------------|-------------------------------------------------------------|
| *(default)* | Managed — static ownership, RAII at scope exit               |
| `stack`    | Stack-scoped                                                 |
| `wild`     | Unmanaged / manual (paired with `defer` blocks and `nodrop`) |
| `wildx`    | Executable memory — W^X, backs the JIT                       |

**There is no `gc` and no tracing collector.** D-003 dropped both: static
ownership covers unique and scoped data, and **arenas with `Handle<T>`** cover the
graph-shaped and cyclic data a collector would otherwise be needed for. `gc` is
not a keyword in the lexer.

This table listed `gc` as a fifth regime until cycle 0.5.3, and the default row
read "implicit GC / RAII" — both carried over from the prototype, both
contradicting a decision settled long before.

Anything touching allocation, lifetimes, drop semantics, or codegen for
references must be reasoned about against **all** of these, not just the one
being edited. `wildx` in particular carries the W^X invariant: a page is never
simultaneously writable and executable, and the JIT depends on that transition
being correct.

## What this replaces, and what must change

`../ARCHIVE/npkc-native` is the direct predecessor and the most useful structural
reference: a self-hosted Nitpick frontend (`.npk` sources) organized as
`src/frontend/`, `src/backend/`, `src/driver/`, `src/tools/`. Its module
breakdown — `lexer`, `parser`, `type_system`, `type_checker_*`, `borrow_checker`,
`symbol_table`, `module_{table,resolver,loader}`, `diagnostics`, `source_location`
— is a reasonable starting decomposition.

**But its backend is exactly what this project exists to eliminate.** `npkc-native`
reached the C++ nitpick backend (LLVM 20, Z3, IKOS) through an FFI bridge
(`src/backend/ffi_bridge.npk`). That bridge, and everything behind it, is
disallowed here. Read `../ARCHIVE/npkc-native/MAPPING.md` for the frontend
decomposition; ignore its backend arrangement.

One transferable frontend technique documented there: Nitpick has no OOP
inheritance, so the C++ AST class hierarchy is expressed as tagged enums over
composable structs rather than base/derived nodes.

## Reference material (read-only, archived)

**Moved to `../ARCHIVE/` on 2026-09-02** — the user's tidy-up executed the
repository half of `meta/SWITCH.md` early: the prototype is archived on GitHub as
`alternative-intelligence-cp/nitpick-prototype`, its documentation as
`nitpick-prototype-docs`, the rest archived or deleted. All of it stays
browsable and must never be modified:

- `../ARCHIVE/nitpick-prototype-docs/specs/` — the PROTOTYPE's language
  specification, split by topic (`memory_specs.txt`,
  `formal_verification_specs.txt`, `safety_systems_specs.txt`,
  `compiler_specs.txt`, `pointer_system_specs.txt`, `traits_oop_specs.txt`, …).
  `FULL_specs.txt` is the ~14k-line consolidated version. **It was the authority
  on language semantics when this repo opened; `meta/specs/` and `DECISIONS.md`
  are the authority now**, and where they disagree with it the difference is
  recorded in `PROTOTYPE_DELTA.md`.
- `../ARCHIVE/nitpick-prototype-docs/reference/COMPILER_ARCHITECTURE.md` —
  pipeline walkthrough for the C++ prototype (preprocessor → lexer → parser →
  type/borrow check → IR gen). Good for *what the stages do*; its
  implementation is dependency-laden and is not a model to copy. The same
  directory has `TYPE_SYSTEM_DESIGN.md`, `TRAITS_AND_BORROW_SEMANTICS_RFC.md`,
  `UNDEFINED_STATE_PREVENTION.md`, `GC_TUNING_GUIDE.md`, `abi.md`,
  `RESERVED_WORDS.md`.
- `../ARCHIVE/nitpick-prototype/` — the ~26k-file C/C++ prototype compiler.
  Useful as a behavioral oracle; its dependency choices are **not** precedent.
- `../ARCHIVE/nitpick-proofs/` — verification harnesses (`esbmc/`, `frama-c/`,
  `smt/`).
- `../ARCHIVE/nitpick-bootstrap/`, `../ARCHIVE/nitpick-next/` — earlier
  bootstrap attempts; `../ARCHIVE/npkc-native/` — the frontend decomposition
  above.

## Ecosystem conventions

- Source extension is `.npk`; package manifest is `nitpick.toml`.
- `npkc` is the compiler, `npkpkg` the package manager. Both resolve on PATH
  today (`/usr/local/bin/`) as the prototype's INSTALLED binaries, so treat
  them as the *old* compiler, not this one.
- **The repository is `alternative-intelligence-cp/nitpick`** (renamed from
  `nitpick-native` on 2026-09-02; the local checkout is renamed at the 1.4
  close). Everything lives under that organisation, never under a personal
  account. `alternative-intelligence-cp/nitpick-docs` exists again, empty: the
  home of the OFFICIAL documentation (HTML, man pages, Markdown), built after the
  compiler is finished — until then `meta/specs/` is the specification.
- **LLVM 20.1.8** is the toolchain (D-349, 2026-10-08: the LLVM 20.1 release the
  distributions serve; 20.1.2, the version the prototype targeted, from 1.4.5 until
  then). ON THIS MACHINE IT IS A PREFIX, `~/.local/llvm-20.1.8/usr/lib/llvm-20`:
  apt.llvm.org's signed noble-20 packages (the ten `.deb`s and their index are
  kept in its `debs/`), extracted with `dpkg-deb -x`, because `apt` could not
  install them system-wide -- the 32-bit Mesa drivers hold `libllvm20:i386` at
  the archive's 20.1.2 and the suite ships no i386 -- so `/usr/lib/llvm-20` stays
  the distribution's 20.1.2 for Mesa and everything else. Ubuntu/Mint ship only
  versioned binaries (`llc-20`, `opt-20`, …) because LLVM 14, 18, and 20 coexist
  on this machine, so unversioned names are provided by symlinks in `~/.local/bin`,
  which point into the prefix's `bin` for every tool it has (`llc`, `opt`,
  `ld.lld`, `llvm-config`, `llvm-as`, `llvm-readelf`, …) and into
  `/usr/lib/llvm-20/bin` for the rest (`FileCheck`, `not`, `split-file`, `lldb`);
  `~/.local/llvm-20.1.8/links_before.txt` records where each pointed before. Available
  unversioned: `llc`, `opt`, `lli`, `llvm-as`, `llvm-dis`, `llvm-link`,
  `llvm-config`, `llvm-extract`, `llvm-reduce`, `bugpoint`, `llvm-jitlink`,
  `llvm-mc`, `llvm-objdump`, `llvm-readelf`, plus `FileCheck` / `not` /
  `split-file` for test harnesses. `clang` is on update-alternatives and already
  resolves to 20.
  - Verify with `llvm-config --version` (expect 20.1.8). If unversioned names
    stop resolving, the symlinks are the thing to check, not the packages.
  - `lld-20` is installed and symlinked; `ld.lld --version` reports 20.1.8, so
    the linker is version-matched with the rest of the toolchain.
- Note the naming migration in flight across the docs: older material uses
  earlier project names. Prefer current naming in new code.
