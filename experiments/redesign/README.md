# Reordering construction and retiming the tail

The shortest result here is **35,482 × 35,412**, with 11,276 live cells and 566,505 generations per copy. The lap is 282,888 ticks. Relative to the 35,772 seed this saves 290 cells of width (0.81%) and 4,640 ticks per copy, at a cost of 39 starting cells. The unmodified independent May 8 worker verified the exact first lap and every cell through three copies for each row.

| Change | Width | Starting cells | Generations per copy | Evidence |
| --- | ---: | ---: | ---: | --- |
| [Phase reference](../../results/w35772-p11237-3271aec1.mc) | 35,772 | 11,237 | 571,145 | [Report](../../results/w35772-p11237-3271aec1.json) |
| [Tail alone](w35767-p11216-64019575.mc) | 35,767 | 11,216 | 571,065 | [Report](w35767-p11216-64019575.json) |
| [Reordered ends alone](w35487-p11276-a94ce70e.mc) | 35,487 | 11,276 | 566,585 | [Report](w35487-p11276-a94ce70e.json) |
| [Both](w35482-p11276-ec465e24.mc) | 35,482 | 11,276 | 566,505 | [Report](w35482-p11276-ec465e24.json) |

## Reproduce

From the repository root with Python 3.10+ and Golly 5.1 on PATH, run

```sh
python3 -m experiments.redesign.rebuild --mode all --replay --verify
```

[Rebuild](rebuild.py) schedules the [selected arrivals](arrivals.json) again using the original recipe library. Each entry is a relative SW lane and phase, with 0 for the template in salvo.py and 1 for its next tick. Sections are reader block, far end and near end. The tail-only control recovers the pulses of the saved phase winner and checks exact reassembly. Without flags, the command rebuilds the combined seed and compares every cell to the saved file. The optional replay checks all 546 isolated reactions and binds the three final states to the original hashes. Only `--verify` launches the separate three-copy worker. Fresh results go under `build/redesign/recheck`.

To rerun the order search from the original tape and the supplied pair and triple catalogs, use a C++17 compiler and run

```sh
python3 -m experiments.redesign.search
```

This step takes several minutes and a few GB of memory. It predicts a route and checks it against the saved arrivals. The [native filter](filter.cpp) reuses the pair scanner. Its isolated results alone carry no replication claim.

## 1. Tail

The original 397 pulses cost 49,524 ticks including the wait to the next lap. After the gun stops, direct southeast pulses take over. Treating every pulse with a matching time residue as a gun swim gives a false decoding. The table gives zero-based, half-open ranges. Times include the gap after the last pulse of a group. Coordinates are relative to the leftmost cell of the original leading NE glider. The functions below are inferred from simulated prefixes, including runs with the following pulses withheld. Some reactions are still running when the next group starts.

| Pulses | Ticks | Observed effect |
| --- | ---: | --- |
| [2016, 2027) | 1,237 | Interrupt the gun and clear its remaining stream. Three opening pulses are followed by eight close interceptions. After settling, 76 cells remain in the gun area. |
| [2027, 2047) | 2,209 | Reduce the gun debris to a block at (542, 59). |
| [2047, 2067) | 2,999 | Convert this block to a northwest glider. Includes a 1,115-tick return gap. |
| [2067, 2083) | 1,731 | Intercept the returning glider to make a block at (412, −78). |
| [2083, 2105) | 2,302 | Restore the parent's block at (410, −80) and leave a new one at (392, −91). |
| [2105, 2125) | 2,391 | Repeat the northwest launch, this time with a 507-tick return gap. |
| [2125, 2141) | 1,731 | Repeat the interception 74 cells further northwest, leaving a block at (338, −152). |
| [2141, 2407) | 32,098 | Build the child's 49-cell Snark. Prefixes through 2323, 2346 and 2363 have 31, 42 and 49 of its cells. Clear surrounding debris, leaving a block at (314, −72). |
| [2407, 2412) | 580 | Five gliders reflected through the new Snark remove that block. Four leave a six-cell residue. |
| [2412, 2413) | 2,246 | The last signal passes through the new Snark into the child's SW lane. The original loop closure fixes its timing relative to the next lap. |

Skipping the 58 pulses [2067, 2125) and using a 1,707-tick return gap made the right block at (338, −152) but left the parent four cells short. Deleting any one of the first eleven teardown pulses also failed the local comparison.

The timing search injected the measured SE glider at (299, −188) 1,400 ticks after each tape time. It shortened single gaps, tried adjacent pairs and screened the last block deletion separately. A short horizon missed an improvement because the block reaction had not finished. At a longer horizon the gap after 2409 can drop from 136 to 103. Giving one tick back after 2411 (90 to 91) keeps closure. Shortening 2184 from 218 to 210 saves another eight. Total saving is **40 ticks**, leaving **49,484**. All three edits preserve the pulse count. The changed population comes from the phase of the far turn in the saved seed.

## 2. Construction

[Search](search.py) starts with the phase graph. For every step, take the symmetric differences between the preceding and following sets of ever-live and always-live cells. These describe what that step changes, independent of period-two phase. A step may pass unfinished steps if their changed cells are disjoint. This is only a way to propose swaps. Simulate the glider on the actual current state and require the predicted two sets and period-two recurrence. Merge histories at the same depth only on exact cell equality. Keep all feasible output alternatives from the phase graph for that operation.

In the first pass, the maximum displacement from the original order was bounded at 8, 11 and 15 steps respectively. Before adding detours, the graphs had 36, 34,122 and 17,971 distinct source vertices. Remove paths that cannot finish. Replay proposed pairs and triples from the original phase states and include global one-tick flips. For each block-to-block segment, try permutations of whole moves in a second pass. Translate the intermediate states and lanes, keeping completed structures fixed. Simulate every translated transition again, including when a glider has to cross a completed Snark. For every state retain the least costly non-dominated paths by ready time, intervals and pulse count. The proposal search used recipes costing up to five intervals. The final rebuild uses the whole original library. Exclude the known reader failure at near-end output 18. Full-speed results depend on the independent test of the assembled pattern.

| Section | Outputs | Previous intervals | New intervals | New pulses |
| --- | ---: | ---: | ---: | ---: |
| Reader block | 22 | 69 | 69 | 67 |
| Far end | 234 | 772 | 761 | 705 |
| Near end | 290 | 956 | 948 | 876 |
| Total | 546 | 1,797 | 1,778 | 1,648 |

For example, after far-end output 85 the new route has 67 cells where the tape has 57. After near-end output 63 it has 48 where the tape has 25. The final states still have exactly the original 106 and 178 cells. The two existing pair shortcuts account for the difference between 292 and 290 near-end gliders. Reordering saves eleven intervals at the far end and eight at the near end. The gap to the three-interval calculation is still 140 intervals. That calculation assumes a fixed output count and gives no bound on a different construction.

Local reorderings with the tail change passed at 35,617. Moving whole blocks of instructions saved a further 135 cells. At the far end the block moves starting at outputs 0, 10 and 19 now run in the order 10, 19, 0 (the last two moves on the original tape are translations of one another). The final three moves starting at 215, 221 and 230 run as 221, 215, 230. At the near end, 0, 10, 20, 29 become 20, 10, 0, 29. The near block now visits (−15, 43), (−47, 74) and (−80, 101) before reaching (−106, 123).

The cheapest proposal at width 35,467 failed lap one with 5,508 missing and 5,786 extra cells. Simulating the reader with progressively longer pulse prefixes found a mismatch at output 17, then at 27 on the next proposal. Removing the even arrival on lane 26 at the first state and the even arrival on lane 20 at the second cost one interval in total. The exclusions in search.py include the exact preceding state hash. The repaired seed passed through generation 1,699,515.

The [triple catalog](triples.json) has 505 rows in the pair catalog's format with one extra lane and phase. A local scan tried each starting position, both phases, and lanes within 12 of the first reference lane. The next two searches each used the union of the neighborhoods of the corresponding and following lanes. It grouped equal intermediate states, skipped empty or immediately repeated reference states, and matched exact later states. Across 16,366,866 trial arrivals the only longer spans replaced by triples were near-end [231, 235) and [274, 278). Both already contain a pair shortcut. A separate search combined block moves extracted from the tape with new moves from a population-pruned search up to eight arrivals deep and their reflections. It kept the cheapest output count per displacement. Among the 3,242 displacements, no combination within a ±180 coordinate box improved on 22 gliders to move (−65, 63), 28 to (−27, 138), 37 to (−106, 123), or 19 for the return (55, −108). Neither search establishes optimality.

## 3. Fold feasibility

**The tape geometry works in isolation. Reusing the existing build instructions fails.** Each 102-cell far turn consists of two 49-cell Snarks and one four-cell construction block. Two Snarks alone turned a signal in a control. The isolated 106-cell build also restores the parent's block. Just copying the same transverse lane displacement three times does not close the four-pass path. The tested route changes Snark separations and orientations.

In the leading-glider coordinate frame, the original outbound SW band begins at x+y = 77 and the incoming NE band at 0. Of 322 static layouts sampled, 53 transported four pulses at offsets 0, 90, 181 and 277 correctly in both the parent and a neighbor 168 rows below. One uses the successive bands **77 SW, 36 NE, 101 SW, 0 NE**. After moving the two far turns southwest by 27,741 and 27,740 cells respectively, the four signals reach exactly the expected NE phases after 463,282 ticks. Tests of one, two and four parallel sets of turns and test pulses each matched every expected cell. These runs contain no active reader or construction.

Allowing two more turns at 761 × 120 ticks apiece gives an estimated lap of 465,528 including the 2,246-tick closure offset. The tested envelope including the reader spans **29,619** cells, a little above 29,500. With the same 729-tick offset this would take **931,785** generations per copy. Two more 705-pulse recipes plus two static turns suggest **about 18,530 starting cells**. These figures assume the same cost for turns of different separation, no new seed placement overhead and comparable saved phases.

In this layout 20 of the 234 far-end outputs fail to cross the two intervening static turns unchanged. Two other layouts obstructed 104 and 96 of the far arrivals.

All 53 passing tape layouts put at least one construction block at a low coordinate sum (−20 in seven cases, −8 in six and 33 in forty). From the working reader and gun just before pulse 212, I tried the cheapest recipe of each parity on the six relative lanes −6, −5, −4, 3, 4 and 5 at each of those positions. No requested SW glider made it past x = 0 in those 36 trials. All 24 controls at sums 122 and 146 did. Those tests cover one launch context and recipe choice per lane and parity. Direct reuse looks unpromising. A relocated seed or a different construction plan could change the result.

## 4. Faster arm feasibility

A small Golly scan used the actual SE input and NW gun lane, eight relative timings, and one to three input pulses separated by at least 90 ticks. It required a clean SW glider with two subsequent gun gliders intact. The p120 control recovered the known three-interval even recipes. The time budgets for the input gaps including a final 90 ticks were 300 for p60 and p100, 276 for p92, 288 for p96 and 324 for p108. No clean output appeared for p60, p92, p96 or p100 within those limits.

**p108 merits further collision work.** I measured time from the SE input at (299, −188) to the NW glider at (327, −155). At 24 ticks, input gaps (136, 94) produced black-even. At 28 ticks, gaps (90, 93) produced white-even. Repeating each independently 12 times at 324 ticks per output reproduced every expected glider plus the two trailing gun gliders. The p108 scan found seven recipes in 13,488 trials, all even. Even granting free lane choice and ignoring timing conflicts, the even-only paths in the final graphs stop at depths 5 of 22, 23 of 234 and 16 of 292. The selected loop uses 99 odd outputs.

Holding 1,778 intervals and all other costs constant would save 21,336 ticks per lap, about 2,667 cells of width. That gives an illustrative **32,815** width and **523,833** generations per copy. The baseline already budgets 8,427 ticks for [140, 207) to set up the gun and 3,446 for [2016, 2047) to reduce it to a block. A replacement must pay its own setup, handoff, extra scheduling and cleanup costs. An increase of 21,336 ticks over the baseline costs eats the entire nominal gain. With unchanged pulse count the starting population would be around 11,280, with roughly five cells per additional tape pulse. Every extra lap tick costs two ticks per copy. No actual p108 gun construction, removal recipe or mixed-output compiler was demonstrated.

The fold and arm estimates have **no verified replicator widths**. The experimental full-cell rule for a future two-lap architecture lives in the ignored build directory and is **unreviewed**. It passed a positive May 8 control and rejected a one-cell landmark error. None of the three results above relies on it. All verification here is finite.
