# Two gliders can replace three

**The shortest verified loop in this search is [36,742 cells wide](../../results/w36742-p11466-633ffe05.mc).** It uses 11,466 starting cells and copies itself in 586,665 ticks. Relative to the [previous result](../salvo/README.md), that saves 270 cells of width and height, 65 live cells and 4,320 ticks per copy.

The [single-arrival search](../../salvo.py) accepted a replacement only if it restored the reference state immediately. Here the first glider must leave a **different** settled state. The second must restore the exact reference state after two or three original steps. We found two places where a pair replaces a triple. Both are in the near-end construction.

## Reproduce the results

Use Python 3.10+ and Golly 5.1 with `bgolly` on PATH. From the repository root, run

```sh
python3 salvo.py plan --pairs experiments/pairs/r12.json --weights 0 60 150 250
python3 salvo.py search --pairs experiments/pairs/r12.json --weights 0 --output build/coupled
```

The second command independently verifies the shortest seed. Use all four weights to reproduce the full set of trade-offs. Every run replays all 368 catalog entries in Golly before scheduling. Only the search command runs the complete machine and exports verified results. Expect roughly a minute of setup and another minute per full check on an M1 Pro.

To regenerate the [catalog](r12.json) or explore a wider range, install a C++17 compiler available as `c++`. Only this optional step needs the compiler.

```sh
python3 -m experiments.pairs.catalog --radius 12 --output build/r12.json
cmp experiments/pairs/r12.json build/r12.json
python3 -m experiments.pairs.catalog --radius 24 --output build/r24.json
python3 salvo.py plan --pairs build/r24.json --weights 0 60 150 250
```

## Search and evidence

The 548 outputs form three separate constructions of 22, 234 and 292 gliders. For each possible start within a section, search both parities within the selected radius of the first reference lane. Combine first arrivals that leave exactly the same nonempty phase after 800 ticks and recur two ticks later. Exclude the unchanged reference state, which the single-arrival solver already covers.

For each distinct intermediate state, try both parities in the union of the lane ranges around the second and third reference arrivals, where present. After another 800 ticks compare every coordinate with both possible targets. Retain all matching pairs, including different arrivals that share the same intermediate state.

| Lane radius | First trials | Distinct intermediate states across starts | Second trials | Two steps replaced | Three steps replaced |
| --- | ---: | ---: | ---: | ---: | ---: |
| ±12 | 27,250 | 10,468 | 688,458 | 362 pairs | 6 pairs |
| ±24 | 53,410 | 17,209 | 1,966,640 | 636 pairs | 6 pairs |

The two scans overlap. The wider search gave the same predicted widths and starting populations at all four weights. We retained the smaller catalog. Its 368 pairs cover 55 distinct spans. The extra three-step alternatives are different arrival parities at just two spans.

| Near-end outputs, zero-based and inclusive | First lane | Second lane | Pairs | Cells after first | Cells after second |
| --- | ---: | ---: | ---: | ---: | ---: |
| 231–233 | 97 | 97 | 2 | 136 | 153 |
| 274–276 | 62 | 72 | 4 | 193 | 179 |

A catalog row is `[section, begin, end, lane1, phase1, lane2, phase2]`. Section 0 moves the reader block, 1 builds the far end and 2 builds the near end. Indices are local to the section and **end is exclusive**. Lane is the diagonal sum x + y of the southwest glider template in the local block frame. Phase 0 uses that template and phase 1 advances it by one tick. The catalog binds the radius and complete input states to a SHA-256 digest.

### Why use a native filter?

The Golly pilot for the first 22 outputs took about 12 seconds for 312 batches of 50 second arrivals. The larger sections have thousands of distinct intermediate states. The [C++ filter](scan.cpp) tests 64 cells per word and updates the region affected by changes from the preceding same-parity generation. It stops early when the pattern recurs after two ticks. The ±12 and ±24 scans took about 42 and 110 seconds respectively, excluding setup and Golly replays.

The filter checks all 548 reference transitions against Golly. The [Python verifier for pairs](catalog.py) independently simulates each proposed match from the original state in Golly, including the intermediate period check. These tests can catch false matches. They do not prove that the local search or filter finds every possible replacement.

### What the scheduler gained

A partial pair stays separate from ordinary alternatives until the second arrival. The [scheduler](../../compiler.py) accounts for every omitted gun interval, including no-output timing operations, then compares completed pairs and ordinary paths at the same construction boundary. This prevents incompatible first and second arrivals from being mixed or overlapping pairs being used together.

| Allowed substitutions | Predicted width at weight zero |
| --- | ---: |
| Independent single arrivals | 37,012 |
| Singles and two-for-two pairs | 36,847 |
| Singles and two-for-three pairs | 36,922 |
| Singles and both types of pairs | 36,742 |

The two middle rows isolate the scheduling effect, with the established reader exclusion at output 18. They have no full-machine verification claim. The combined winner uses 20 two-for-two pairs and both three-step shortcuts. That brings the output count from 548 to 546. Most of the gain comes from scheduling flexibility.

For full-speed context checks, compare prefixes at the end of a pair and omit the superseded step. The previous white-even substitution at near-end output 18 still fails at full speed. Removing it restores the reader. A separate verifier checks the first lap, the first copy and two further copies, including all older machines. These finite checks establish neither perpetual replication nor a global optimum.

## What remains

The optimistic width ignoring timing conflicts is **34,522** with the ±12 catalog. This lower bound applies only to these operations and this geometry. Reducing the output count by two helps, but 546 outputs still cost at least 33,397 cells of width even at three intervals each. At a 30,000-cell target the current geometry can accommodate at most 470 such outputs.

The next useful question is whether three arrivals can replace four or more operations. Prioritize recurring local reactions and check whether the same replacement works at multiple positions. Count the cost of cleanup and verify the assembled machine before accepting any improvement.

A [later search](../phases/README.md) kept this catalog and reached 35,772 cells by letting the constructions' oscillators run one tick off the tape.
