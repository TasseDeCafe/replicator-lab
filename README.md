# Replicator Lab

Can we shorten the diagonal that stores a replicator’s instructions in Conway’s Game of Life? This project rewrites the timing of glider collisions in [lumi’s May 8 linear propagator](https://conwaylife.com/forums/viewtopic.php?p=228460#p228460), rebuilds the loop and tests each candidate under the ordinary Life rule (B3/S23).

**The shortest verified loop is 39,952 cells wide**, down from 43,132. A new copy matches the starting pattern 168 rows lower after 638,025 generations. The variant with the fewest live cells uses a slightly longer loop.

## Watch a complete cycle

1. Download or clone this repository and open [Golly](https://golly.sourceforge.io/). The replays were tested with Golly 5.1 on macOS.
2. In Golly, choose **File → Run Script** and select [FullCycle.lua](replay/FullCycle.lua). It embeds the starting pattern and uses Golly's Lua interpreter. Python is only needed for the optimizer.
3. Watch the two ends of the machine take shape. At generation 318,648 the new loop is ready. The second lap copies the gliders that carry the instructions.

Press **Space** to pause or resume, **R** to restart during the tour, or **Esc** to explore the current generation. The tour stops with the parent above the child. To compare with the original, run [May8.lua](replay/May8.lua).

On a Mac with Apple's command-line tools installed, you can also build a double-click launcher for the optimized tour. The build signs the app locally and leaves your Golly installation untouched.

```sh
./replay/macos/build.sh
open "build/Watch Full Cycle.app"
```

## Results

| Pattern | Width × height | Starting live cells | Generations per copy | Verification |
| --- | ---: | ---: | ---: | --- |
| [May 8 baseline](data/may8.mc) | 43,132 × 43,062 | 12,376 | 688,905 | Reference |
| [Opening move only](data/shorter-loop.mc) | 42,382 × 42,312 | 12,031 | 676,905 | First experiment |
| [Shortest loop](results/w39952-p12211-1e5de2d3.mc) | **39,952 × 39,882** | 12,211 | **638,025** | [3 copies](results/w39952-p12211-1e5de2d3.json) |
| [Intermediate](results/w39982-p12191-155e1312.mc) | 39,982 × 39,912 | 12,191 | 638,505 | [3 copies](results/w39982-p12191-155e1312.json) |
| [Fewest live cells](results/w41362-p11731-a1a80891.mc) | 41,362 × 41,292 | **11,731** | 660,585 | [3 copies](results/w41362-p11731-a1a80891.json) |

The three optimized variants passed full cell-by-cell checks across three successive copies. These finite tests establish neither a global minimum nor perpetual replication. No claim of priority is made. Counts refer to the saved phase. The parent is 729 generations ahead of the child, so their live-cell counts can differ.

To explore a pattern manually, open its `.mc` file in Golly and zoom into the upper right near (−6400, 6781). **Return** runs or pauses, **+** and **−** change speed and **F** fits the entire pattern. The bundled `Scripts/Lua/goto.lua` script can jump to an exact generation.

## Run a research campaign

The [research runner](research/README.md) lets an agent write a new opening-pulse generator, inspect failed collisions and choose a follow-up. It keeps a resumable SQLite journal. A separate verifier must match the complete state through three copies before a pattern can enter the campaign leaderboard.

To reproduce the [first two experiments](experiments/opening/README.md) offline, use Python 3.10+ and Golly 5.1 with `bgolly` on your PATH. Run from this directory on macOS or Linux.

```sh
python3 -m research run build/demo --replies experiments/opening \
  --goal "Minimize May 8 width via cheaper equivalent opening arrivals, retaining population trade-offs" \
  --seconds 300 --calls 3 --variants 2000 --checks 1
python3 -m research report build/demo
```

The two searches rejected 1,953 distinct changes in isolation. One deletion moved the block to exactly the right place but left seven extra cells. The follow-up retimed the last two surviving arrivals of that push. None of the tested repairs worked. The unchanged shortest seed passed as a positive control.

For new hypotheses, use [the live model command](research/README.md#start-a-new-investigation). The recorded replies above reproduce an existing investigation. Campaign files stay inside the selected directory and leave the baseline reports untouched.

## Reproduce the search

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

## How it works

1. **Recover the tape.** [loop.py](loop.py) scans one glider lane at three phases to recover 2,413 arrival times in a 344,088-tick lap. It separates out the two ends of the loop. Rebuilding the unchanged schedule must reproduce every original live coordinate.
2. **Optimize the opening move.** [compiler.py](compiler.py) finds a cheaper combination of pushes that move a block the original 308 steps. It rounds the savings down to whole 120-tick periods. The result must reconstruct the earlier shorter loop exactly.
3. **Recompile two stretches.** The pulse ranges `[212, 1060)` and `[1065, 2016)` contain 548 output operations. The optimizer uses dynamic programming to retain useful alternatives for each next arrival time. It preserves the output lanes, colors, parity and order. The search uses a subset of the available collision recipes and a single kind of timing adjustment. It leaves the other instructions intact.
4. **Rebuild the loop.** Every eight ticks saved in one lap permit moving the far end one cell along each axis. Golly evolves a small region to reconstruct the gliders in the turnaround. Two laps plus 729 ticks give the next same-phase copy.
5. **Validate in Life.** [verify.py](verify.py) checks the first lap against the original construction landmarks, then runs the full pattern for three successive copies by default. Each checkpoint must contain the entire translated starting pattern. The checker also compares all cells with the expected shifted previous state and the older parent. A short control run of a parent and child together accounts for the child blocking its parent. Cell counts alone would miss failures. One negative test delays the second glider by one tick, preserving the starting population but breaking construction on lap one. Extending the horizon may eventually require a more general interaction model.

## Where a larger improvement could come from

The current search asks how cheaply it can send a fixed sequence of outputs. The next experiment is to allow a different glider to do the same job. Extract the intermediate construction states and test alternative arrivals in small, isolated simulations. Require the same stable result or equivalent periodic phase, then pass those alternatives to the scheduler. Check every winner in the complete machine.

If that stalls, try an alternate construction arm and include its own construction, copying and cleanup costs. Compare width and starting population separately. An improvement on a component only counts once the whole replicator works.

## Provenance

- [lumi's May 8 forum post](https://conwaylife.com/forums/viewtopic.php?p=228460#p228460) supplied Replicator-p688176.mc, kept byte for byte as data/may8.mc. Its SHA-256 is 61c7acd8e9574b9fef92d36366b17501c69762e83cd1ed55f4b2d58433ad9091.
- [russellsprouts' block pushes](https://conwaylife.com/forums/viewtopic.php?p=236178#p236178) include the older push44 by simeks.
- The [collision table](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/recipes/sc90b5p120-gliders.txt) and [compiler timing model](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/compile_p120_fast.py) come from Ryan Russell's shorter-snarkmaker-search project. The [license](data/RussellSprouts-LICENSE.txt) is included. The table's SHA-256 is 9c506048e2e0096f03e2fafb306115e96284b90e7a4c7d406978a002dfb25cc2.
- [Golly](https://golly.sourceforge.io/) runs the actual B3/S23 simulation through [HashLife](https://golly.sourceforge.io/Help/Algorithms/HashLife.html).
