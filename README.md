# Replicator Lab

Can we shorten the diagonal that stores a replicator’s instructions in Conway’s Game of Life? This project searches for interchangeable glider collisions and rewrites their timing in [lumi’s May 8 linear propagator](https://conwaylife.com/forums/viewtopic.php?p=228460#p228460), rebuilds the loop and tests each candidate under the ordinary Life rule (B3/S23).

**The shortest verified loop is [29,384 cells wide](experiments/doubles/w29384-p9506-9e4e68ff.mc)**, down from 43,132. It also has the fewest starting cells, 9,506, and produces a copy 168 rows lower after 468,745 generations. Its [recipes release several construction gliders at once](experiments/doubles/README.md), and the build order is annealed around them. The earlier [phase search](experiments/phases/README.md) reached 35,772 by letting each construction's oscillators run one tick off the original tape, and [reordering](experiments/redesign/README.md) brought that to 35,482.

## Watch a complete cycle

The replays show the earlier 36,742-cell loop. The [shortest pattern](experiments/doubles/w29384-p9506-9e4e68ff.mc) works the same way and opens directly in Golly.

**In a browser**, download [the interactive replay](replay/FullCycle-36742.html) and open it locally. Select **Replay** to watch the 36,742-cell loop build a copy. Drag the timeline to scrub, switch between the two ends and the tape, or choose **Cell by cell** to follow individual generations. The file includes all 1,148 frames and works offline.

**In [Golly](https://golly.sourceforge.io/)**, choose **File → Run Script** and select [FullCycle-36742.lua](replay/FullCycle-36742.lua). The script embeds the starting pattern. At generation 292,968 the new loop is ready. The second lap copies the gliders that carry the instructions. At generation 586,665 the tour stops with the parent above the child.

Press **Space** to pause or resume, **R** to restart during the tour, or **Esc** to explore the current generation. For comparison, run the [earlier 39,952-cell tour](replay/FullCycle.lua) or the [May 8 original](replay/May8.lua).

On a Mac with Apple's command-line tools installed, you can also build a double-click launcher for the 39,952-cell tour. The build signs the app locally and leaves your Golly installation untouched.

```sh
./replay/macos/build.sh
open "build/Watch Full Cycle.app"
```

## Results

| Pattern | Width × height | Starting live cells | Generations per copy | Verification |
| --- | ---: | ---: | ---: | --- |
| [May 8 baseline](data/may8.mc) | 43,132 × 43,062 | 12,376 | 688,905 | Reference |
| [Opening move only](data/shorter-loop.mc) | 42,382 × 42,312 | 12,031 | 676,905 | First experiment |
| [Fixed outputs, shortest](results/w39952-p12211-1e5de2d3.mc) | 39,952 × 39,882 | 12,211 | 638,025 | [3 copies](results/w39952-p12211-1e5de2d3.json) |
| [Fixed outputs, intermediate](results/w39982-p12191-155e1312.mc) | 39,982 × 39,912 | 12,191 | 638,505 | [3 copies](results/w39982-p12191-155e1312.json) |
| [Fixed outputs, fewest cells](results/w41362-p11731-a1a80891.mc) | 41,362 × 41,292 | 11,731 | 660,585 | [3 copies](results/w41362-p11731-a1a80891.json) |
| [Equivalent arrivals, shortest](results/w37012-p11531-0ebf084f.mc) | 37,012 × 36,942 | 11,531 | 590,985 | [3 copies](results/w37012-p11531-0ebf084f.json) |
| [Equivalent arrivals, intermediate](results/w37027-p11520-3b4b39ec.mc) | 37,027 × 36,957 | 11,520 | 591,225 | [3 copies](results/w37027-p11520-3b4b39ec.json) |
| [Equivalent arrivals, fewest cells](results/w39952-p10546-2a552f25.mc) | 39,952 × 39,882 | 10,546 | 638,025 | [3 copies](results/w39952-p10546-2a552f25.json) |
| [Paired arrivals, shortest](results/w36742-p11466-633ffe05.mc) | 36,742 × 36,672 | 11,466 | 586,665 | [3 copies](results/w36742-p11466-633ffe05.json) |
| [Paired arrivals, weight 60](results/w36757-p11455-0736dd24.mc) | 36,757 × 36,687 | 11,455 | 586,905 | [3 copies](results/w36757-p11455-0736dd24.json) |
| [Paired arrivals, weight 150](results/w39817-p10438-639d7fc4.mc) | 39,817 × 39,747 | 10,438 | 635,865 | [3 copies](results/w39817-p10438-639d7fc4.json) |
| [Paired arrivals, fewest cells](results/w39847-p10431-ed5a9051.mc) | 39,847 × 39,777 | 10,431 | 636,345 | [3 copies](results/w39847-p10431-ed5a9051.json) |
| [Shifted phases, shortest](results/w35772-p11237-3271aec1.mc) | 35,772 × 35,702 | 11,237 | 571,145 | [3 copies](results/w35772-p11237-3271aec1.json) |
| [Shifted phases, weight 60](results/w35817-p11186-31b4aa61.mc) | 35,817 × 35,747 | 11,186 | 571,865 | [3 copies](results/w35817-p11186-31b4aa61.json) |
| [Shifted phases, weight 150](results/w39177-p10096-8a8dec97.mc) | 39,177 × 39,107 | 10,096 | 625,625 | [3 copies](results/w39177-p10096-8a8dec97.json) |
| [Shifted phases, fewest cells](results/w39312-p10041-9639ed69.mc) | 39,312 × 39,242 | 10,041 | 627,785 | [3 copies](results/w39312-p10041-9639ed69.json) |
| [Reordered construction](experiments/redesign/w35482-p11276-ec465e24.mc) | 35,482 × 35,412 | 11,276 | 566,505 | [3 copies](experiments/redesign/w35482-p11276-ec465e24.json) |
| [Several gliders per recipe, original one-lap check](experiments/doubles/w30843-p9674-f43ca5ad.mc) | 30,843 × 30,773 | 9,674 | 492,281 | [3 copies](experiments/doubles/w30843-p9674-f43ca5ad.json) |
| [Several gliders per recipe, shortest](experiments/doubles/w29384-p9506-9e4e68ff.mc) | **29,384 × 29,302** | **9,506** | **468,745** | [3 copies](experiments/doubles/w29384-p9506-9e4e68ff.json), [one-lap state described](experiments/doubles/README.md#results) |

All optimized variants passed full cell-by-cell checks across three successive copies. In the shortest one, some construction gliders are still in flight after the first lap, so that intermediate state is described instead of compared with the original landmarks. These finite tests establish neither a global minimum nor perpetual replication. No claim of priority is made. Counts refer to the saved phase. The parent is 729 generations ahead of the child, so their live-cell counts can differ.

To explore a pattern manually, open its `.mc` file in Golly and zoom into the upper right near (−6400, 6781). **Return** runs or pauses, **+** and **−** change speed and **F** fits the entire pattern. The bundled `Scripts/Lua/goto.lua` script can jump to an exact generation.

## Reproduce the shortest result

With Python 3.10+ and Golly 5.1 with `bgolly` on PATH, recompile the 29,384-cell loop from its saved route and simulate three copies:

```sh
python3 -m experiments.doubles.rebuild --verify
```

The [experiment notes](experiments/doubles/README.md#reproduce) explain how to continue the search.

## Reproduce the phase search

The [phase search](experiments/phases/search.py) tests 50 possible arrivals at each of 548 construction steps, from every reachable phase of the oscillators built so far. It schedules them together with the [paired catalog](experiments/pairs/r12.json) and checks the reader at operating speed. Each candidate must pass the independent three-copy verifier. Use Python 3.10+ and Golly 5.1 with `bgolly` on PATH. From the repository root, run

```sh
python3 -m experiments.phases.search plan
python3 -m experiments.phases.search search --weights 0
```

Omit `--weights 0` to verify all four trade-offs at weights 0, 60, 150 and 250. The search writes successful patterns and reports to `build/phases`, leaving the checked-in references intact. Expect about two minutes of setup and another minute per full check on an M1 Pro.

The earlier searches keep their own commands. For the 36,742-cell loop, run `python3 salvo.py search --pairs experiments/pairs/r12.json --weights 0`. Omit `--pairs` for the [single-arrival search](experiments/salvo/README.md). Only [regenerating the pair catalog](experiments/pairs/README.md) requires a C++17 compiler.

## Run a research campaign

The [research runner](research/README.md) lets an agent write a new opening-pulse generator, inspect failed collisions and choose a follow-up. It keeps a resumable SQLite journal. A separate verifier must match the complete state through three copies before a pattern can enter the campaign leaderboard.

To reproduce the [first two experiments](experiments/opening/README.md) offline, use Python 3.10+ and Golly 5.1 with `bgolly` on your PATH. Run from this directory on macOS or Linux.

```sh
python3 -m research run build/demo --replies experiments/opening \
  --goal "Minimize May 8 width via cheaper equivalent opening arrivals, retaining population trade-offs" \
  --seconds 300 --calls 3 --variants 2000 --checks 1
python3 -m research report build/demo
```

The two searches rejected 1,953 distinct changes in isolation. One deletion moved the block to exactly the right place but left seven extra cells. The follow-up retimed the last two surviving arrivals of that push. None of the tested repairs worked. The unchanged 39,952-cell seed passed as a positive control. A [follow-up](experiments/early/README.md) ruled out 3,674 earlier timing changes.

For new hypotheses, use [the live model command](research/README.md#start-a-new-investigation). The recorded replies above reproduce an existing investigation. Campaign files stay inside the selected directory and leave the baseline reports untouched.

## Reproduce the fixed-output search

Use Python 3.10 or later and Golly’s `bgolly` executable on your `PATH`. No Python packages or network connection are needed after setup. Run the following from the repository root.

```sh
python3 -m unittest -v
python3 lab.py plan
python3 lab.py search --fresh --workers 2
```

`plan` reconstructs both baselines and compiles distinct candidates. `search` simulates them and writes accepted patterns and matching JSON reports to [results](results). The reports include the instruction changes and SHA-256 fingerprints of the complete checkpoint states. `--fresh` ignores cached results. A fresh run updates the machine-specific timings in the reports.

By default, the search runs one solver at a time with a 512 MB HashLife cache and a 180-second timeout per invocation. Two workers roughly double the peak memory budget. Validation of the three default candidates takes a few minutes on an M1 Pro.

The default weights are 0, 60 and 150. A weight charges that many extra ticks for emitting an additional glider. Smaller values favor shorter diagonals. The solver searches for schedules with low cost within each selected window. Many weights can give the same answer. Change the weights or limit the rewrites to one window to isolate an effect.

```sh
python3 lab.py plan --weights 0 20 40 60 80 100 120 150 250
python3 lab.py search --mode first --weights 0 --cycles 3
python3 lab.py search --mode second --weights 150 --cycles 3
python3 lab.py search --mode push --cycles 3
```

The search groups identical schedules and names the output files by width, population and coordinate hash. A repeat run can use a prior successful report when the source, compiler data, bgolly executable, requested check depth and saved pattern are compatible. A deeper successful validation updates the same report. Rejections are recorded separately. A timeout or simulator error aborts the run. Use --fresh to force a new check. Open the results in Golly only after the report says passed.

## How the fixed-output compiler works

1. **Recover the tape.** [loop.py](loop.py) scans one glider lane at three phases to recover 2,413 arrival times in a 344,088-tick lap. It separates out the two ends of the loop. Rebuilding the unchanged schedule must reproduce every original live coordinate.
2. **Optimize the opening move.** [compiler.py](compiler.py) finds a cheaper combination of pushes that move a block the original 308 steps. It rounds the savings down to whole 120-tick periods. The result must reconstruct the earlier shorter loop exactly.
3. **Recompile two stretches.** The pulse ranges `[212, 1060)` and `[1065, 2016)` contain 548 output operations. The optimizer uses dynamic programming to retain useful alternatives for each next arrival time. It preserves the output lanes, colors, parity and order. The search uses a subset of the available collision recipes and a single kind of timing adjustment. It leaves the other instructions intact.
4. **Rebuild the loop.** Every eight ticks saved in one lap permit moving the far end one cell along each axis. Golly evolves a small region to reconstruct the gliders in the turnaround. Two laps plus 729 ticks give the next same-phase copy.
5. **Validate in Life.** [verify.py](verify.py) checks the first lap against the original construction landmarks, then runs the full pattern for three successive copies by default. Each checkpoint must contain the entire translated starting pattern. The checker also compares all cells with the expected shifted previous state and the older parent. A short control run of a parent and child together accounts for the child blocking its parent. Cell counts alone would miss failures. One negative test delays the second glider by one tick, preserving the starting population but breaking construction on lap one. Extending the horizon may eventually require a more general interaction model.

## Where a larger improvement could come from

With one glider per recipe, every construction step needs at least three gun intervals. At that price the loop would be 33,477 cells wide. Recipes that release two to four gliders at once cost less per glider and [broke that limit](experiments/doubles/README.md). The shortest loop now spends 1,450 intervals on 517 gliders.

Try reordering arrivals that act on separate parts of a construction, and replacing four or more operations with three arrivals where a local construction recurs. The instructions after the second window, which include the gun teardown, still take about 5,060 cells of width. Check every winner in the complete machine.

The reader needs 90 ticks between gliders, so recipes for closer spacing do not apply. If the above stalls, try an alternate construction arm and include its own construction, copying and cleanup costs. Compare width and starting population separately. An improvement on a component only counts once the whole replicator works.

## Provenance

- [lumi's May 8 forum post](https://conwaylife.com/forums/viewtopic.php?p=228460#p228460) supplied Replicator-p688176.mc, kept byte for byte as data/may8.mc. Its SHA-256 is 61c7acd8e9574b9fef92d36366b17501c69762e83cd1ed55f4b2d58433ad9091.
- [russellsprouts' block pushes](https://conwaylife.com/forums/viewtopic.php?p=236178#p236178) include the older push44 by simeks.
- The [collision table](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/recipes/sc90b5p120-gliders.txt) and [compiler timing model](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/compile_p120_fast.py) come from Ryan Russell's shorter-snarkmaker-search project. The [license](data/RussellSprouts-LICENSE.txt) is included. The table's SHA-256 is 9c506048e2e0096f03e2fafb306115e96284b90e7a4c7d406978a002dfb25cc2.
- [Golly](https://golly.sourceforge.io/) runs the actual B3/S23 simulation through [HashLife](https://golly.sourceforge.io/Help/Algorithms/HashLife.html).

## License

This project's own work is available under the [MIT License](LICENSE). lumi's original pattern and Ryan Russell's collision table and timing model remain the work of their authors, as listed under [Provenance](#provenance). Ryan Russell's files keep [their own MIT license](data/RussellSprouts-LICENSE.txt).
