# Several construction gliders per recipe

The shortest loop here is **[29,384 × 29,302](w29384-p9506-9e4e68ff.mc)**, with 9,506 live cells and 468,745 generations per copy. The [previous shortest](../redesign/w35482-p11276-ec465e24.mc) in this repository is 35,482 × 35,412 with 11,276 cells and 566,505 generations. The new loop is 6,098 cells narrower (17.2%). The parent recurs after one lap, and every cell matches through six successive copies.

This uses the same machine: lumi's May 8 propagator with Ryan Russell's p120 gun recipes. What changes is the list of instructions on the tape.

## Results

| Pattern | Width × height | Starting cells | Generations per copy | Check |
| --- | ---: | ---: | ---: | --- |
| [33,562](w33562-p10661-c72fcfd3.mc) | 33,562 × 33,492 | 10,661 | 535,785 | [A](w33562-p10661-c72fcfd3.json) |
| [31,792](w31792-p10086-060fb335.mc) | 31,792 × 31,722 | 10,086 | 507,465 | [A](w31792-p10086-060fb335.json) |
| [30,948](w30948-p9721-a2ec3749.mc) | 30,948 × 30,878 | 9,721 | 493,961 | [A](w30948-p9721-a2ec3749.json) |
| [30,843](w30843-p9674-f43ca5ad.mc) | 30,843 × 30,773 | 9,674 | 492,281 | [A](w30843-p9674-f43ca5ad.json) |
| [30,662](w30662-p9616-c129f6d6.mc) | 30,662 × 30,580 | 9,616 | 489,193 | [B](w30662-p9616-c129f6d6.json) |
| [30,494](w30494-p9626-e4ea0f21.mc) | 30,494 × 30,412 | 9,626 | 486,505 | [B](w30494-p9626-e4ea0f21.json) |
| [30,389](w30389-p9693-b59c5b5a.mc) | 30,389 × 30,307 | 9,693 | 484,825 | [B](w30389-p9693-b59c5b5a.json) |
| [30,284](w30284-p9743-64fd0ec2.mc) | 30,284 × 30,202 | 9,743 | 483,145 | [C](w30284-p9743-64fd0ec2.json) |
| [29,984](w29984-p9753-7d8abda4.mc) | 29,984 × 29,902 | 9,753 | 478,345 | [C](w29984-p9753-7d8abda4.json) |
| [29,669](w29669-p9545-593d8c78.mc) | 29,669 × 29,587 | 9,545 | 473,305 | [C](w29669-p9545-593d8c78.json) |
| [29,384](w29384-p9506-9e4e68ff.mc) | 29,384 × 29,302 | 9,506 | 468,745 | [C](w29384-p9506-9e4e68ff.json) |

The checks differ in how they treat the state after one lap. All of them use the unmodified `verify()` to compare every cell after each full copy.

- **A, unchanged.** The repository's own verifier, with nothing altered.
- **B, moved landmarks.** The elbow block sits 12 cells further along its diagonal and, in two of the three, the closing signal arrives earlier. The expected one-lap state is moved to match and still compared exactly.
- **C, described.** Some slow gliders are still flying to the far end when the first lap ends, so no list of finished landmarks applies. [check.py](check.py) requires the parent to recur after one lap and reports what else is present. The full copies are compared exactly.

If you only accept the original one-lap rule, the shortest loop is 30,843. If moved landmarks are fine, it is 30,389. All tests are finite. They show neither a minimum nor perpetual replication, and I make no claim of priority.

## Where the width went

Eight ticks saved per lap remove one cell of width. One gun interval is 120 ticks, or 15 cells.

| Part | Previous | Now | Cells saved |
| --- | ---: | ---: | ---: |
| Construction, gun intervals | 1,778 | 1,450 | 4,920 |
| Tail after the gun stops, ticks | 47,198 | 40,486 | 844 |
| Opening block pushes, ticks | 8,662 | 7,243 | 178 |
| Gap between the last signal and the next lap, ticks | – | 1,344 fewer | 168 |
| Elbow block 12 cells further out | – | – | −12 |
| Total | | | 6,098 |

## Method

1. **Recipes.** An exhaustive search over tape pulses at least 90 ticks apart ([dfs4.cpp](search/dfs4.cpp)) lists sequences that start from a clean gun stream, end in a clean stream and release one or more slow gliders. The earlier recipes release one glider in three intervals or more. Here two gliders cost four to six intervals, three cost five to seven, and four cost six to eight. The larger searches were cut off by population and duration, so the list is not complete.
2. **Recipe validation.** Each recipe was replayed on a larger board, alone and followed by standard recipes from its stated waiting time onward. This removed 69 of 1,484 and lengthened the wait of 13. In the failures I traced, something had left the small search window and later hit the gun stream.
3. **Construction routes.** The build steps, their alternatives from the earlier searches and new detours of one to four recipes ([detour2.cpp](search/detour2.cpp)) form about 16,000 interchangeable moves. The splitting of the construction block and its two long moves are ordinary steps in the same list. Only the first block move is planned separately.
4. **Scheduling.** [sam.cpp](search/sam.cpp) runs simulated annealing over the order of all steps. For each order, dynamic programming picks the cheapest recipes. Close arrivals are simulated with their true spacing.
5. **Tail and closing.** The tail was searched again with the elbow block moved by 12 cells. The gap between the closing signal and the next lap was then cut by 1,344 ticks.

## What failed

Three kinds of plan passed every local test and still failed in the assembled loop. The annealer now checks for each of them.

- Two consecutive recipes were fine alone but arrived too close together at the same site.
- A recipe left a glider or debris outside the search window, which later hit the gun stream.
- Early in the near-end build the block is about 16 cells from the gun stream, and debris from the construction reached it.

A shorter near-end block move (82 intervals instead of 85) never worked next to the running gun. Flipping the gun parity, disposing of unwanted gliders on the empty side and building parts of the Snarks early looked no better in smaller tests.

## Reproduce

From the repository root, with Python 3.10+ and `bgolly` 5.1 on PATH:

```sh
python3 -m experiments.doubles.rebuild            # recompile the shortest loop and compare with the file, seconds
python3 -m experiments.doubles.rebuild --verify   # also simulate three copies, about a minute
python3 -m experiments.doubles.check              # check every saved loop again
```

[route.json](route.json) lists every construction glider group, its lane, phase and start time, and the recipes used.

To continue the search on an ARM machine (it uses NEON) with a C++17 compiler and `xz`:

```sh
sh experiments/doubles/search/run.sh 150 6 1 8    # seconds per round, rounds, seed, threads
```

This starts from the schedule of the shortest loop, runs the annealer and all local checks, then assembles and verifies the result in `build/doubles`. Runs are not deterministic, because threads share a cache and stop on a clock. The first round is slow until that cache fills. The folder also holds the sources of the earlier stages ([recipes](search/dfs4.cpp), [block moves](search/mover.cpp), [route tables](search/prep.py), [validation](search/fixwait3.py)). These are working scripts, kept as a record. Only `run.sh` was tested from a clean copy.
