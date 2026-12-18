# Equivalent construction gliders

**The verified width fell from 39,952 to 37,012 cells.** The new pattern uses 680 fewer starting cells and copies itself 47,040 generations sooner than the former shortest loop. The search kept the opening and all 548 construction steps. It changed which gliders perform those steps.

## Reproduce

From the repository root with Python 3.10+ and Golly 5.1 on PATH, run

```sh
python3 salvo.py plan
python3 salvo.py search
python3 -m experiments.salvo.shortcuts
```

[The solver](../../salvo.py) rebuilds the intermediate states from the original tape every time. The default weights are 0, 60 and 150. Use `--weights 0` for the shortest run only. The standalone search writes patterns and reports under `build/salvo`. It runs a fresh independent verifier for each distinct seed. The JSON reports include the SHA-256 fingerprints of the locally equivalent choices, final construction states, seed, lap and three successive copies. The [opening campaign](../early/README.md) has its own resumable journal.

## What the simulator found

The [earlier timing search](../early/README.md) could not remove the debris left by a missing opening pulse. The next hypothesis was that another glider on a nearby diagonal might do the same construction job using fewer gun intervals. This applies the idea of interchangeable slow-salvo arrivals in [Ryan Russell's construction notes](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/p120_backwards/how_to_use_oncoming.md) to the decoded May 8 tape.

| Construction | Outputs | Positions with alternatives | Extra arrivals | Final isolated population |
| --- | ---: | ---: | ---: | ---: |
| Move the block at the reader | 22 | 17 | 47 | 4 |
| Build the far end | 234 | 104 | 235 | 106 |
| Build the near end | 292 | 137 | 320 | 178 |
| Total | 548 | 258 | 602 | |

For each output we tested 25 lanes (−12 through +12 relative to the original) and both arrival parities. The 27,400 trials included 548 unchanged controls. Of 26,852 alternatives, **602 matched** and 26,250 failed. Each batch of 50 ran in a single bgolly call with disjoint regions. A guard checks that even propagation at one square per tick cannot reach another tile in 800 ticks.

### Recovering the lanes

Take the leftmost cell of the original leading NE glider as the coordinate origin. At generation 153,000, [the in-flight test](../../test_salvo.py) finds all 234 far-end gliders travelling southwest before they reach the target. For each one, advance by zero to three ticks to the SW template in the solver. Its lane is x + y of the leftmost template cell. The parity of that advance agrees with the decoded output category for all 234 gliders.

For an output starting at tick t, let n count prior gun intervals in the window, **including** no-output swims. The gun-frame coordinate is

```text
frame = (t − 5 − recipe.phase − 120 × n) / 4 + recipe.offset
```

For the 234 flying gliders, lane + frame is always 6,475. The target block begins at (−42,636, 42,758), with coordinate sum 122. The first frame is 6,349, giving the relative entry lane 6,475 − 122 − 6,349 = 4. Prefixes of the reader show the other two starting blocks at (475, 25) and (303, −147). The three calibrated relative entry lanes in tape order are −5, 4 and 4. Within each section, subtract the change in frame from that entry lane.

Each section starts from its own 2×2 block translated to the origin. Test the original arrival, require its resulting state to recur after two ticks, and use that exact state for the next step. Allow a substitution only if every cell after 800 ticks matches the control, including any oscillator phase. Odd lane changes switch color. Changing arrival parity switches the odd/even category. The [compiler](../../compiler.py) subtracts four ticks per lane of displacement when scheduling candidate recipes.

### Failure in context and repair

Changing only the 234 far-end arrivals produced a 38,872 × 38,802 pattern with 11,926 starting cells. It passed three copies. Applying all local alternatives to both windows produced a shorter **36,997-wide failure**. The first lap had 5,829 missing and 9,721 extra cells.

The local tests allow each collision to settle. At operating speed, a following glider can arrive earlier. To test that interaction, capture the reader 96 ticks before the second window, inject the replacement pulses, and compare the reader side with the original after allowing for the different number of gun intervals. When the states disagree, bisect the output prefixes to isolate a transition from matching to mismatching. This is a repair heuristic. Earlier differences can also disappear later.

The failing transition was output 18 (zero-based) of the second window. The white-even alternative one lane away passed in isolation and failed in context. Excluding that choice cost one gun interval, or 15 cells of width. The repaired seed passed the full first lap and every cell of three consecutive copies, including older machines. The smallest population seen among the verified variants was 10,546 cells at width 39,952. A higher weight of 250 yielded only 10,548 cells at width 39,982, worse on both measures. The repository retains the useful trade-offs.

## Limits and the next experiment

Choosing the cheapest available category at each position, ignoring timing conflicts, lowers the conditional width bound from 36,232 to **34,732**. The 37,012 result still spends 152 intervals above that optimistic bound. Even three intervals per output would require 33,487 cells, so reaching 30,000 with this geometry requires fewer construction steps or cheaper outputs.

[The shortcut check](shortcuts.py) compared each tested one-glider result to every later reference state within that section. None matched. It tested the same ±12 lanes around the first arrival and both parities. A useful next experiment is to search pairs of arrivals that can replace three steps, allowing the intermediate state to differ. Check the exact final state, reschedule the surviving pairs, then replay each complete candidate independently. All verification here is finite.
