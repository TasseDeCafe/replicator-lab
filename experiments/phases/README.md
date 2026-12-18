# Oscillator phase is a free choice

**The shortest verified loop in this search is [35,772 cells wide](../../results/w35772-p11237-3271aec1.mc).** It uses 11,237 starting cells and copies itself in 571,145 ticks. Relative to the [previous result](../pairs/README.md), that saves 970 cells of width and height, 229 live cells and 15,520 ticks per copy. A longer design starts with [10,041 cells](../../results/w39312-p10041-9639ed69.mc), 390 fewer than before.

Each construction starts from a still block. Delay every glider by one tick and the same construction happens one tick later. On the arm, that swaps every odd arrival for an even one. The tape sends 376 odd and 172 even gliders, and odd is the costly kind. A black-odd output needs at least four gun intervals. The only three-interval white-odd recipe takes 60 ticks longer than the intervals it uses. Both even colors have three-interval recipes that finish early.

The [earlier](../salvo/README.md) [searches](../pairs/README.md) changed a glider's parity only where one or two arrivals restored the tape's exact state. That fails while an oscillator is alive. Here a state may differ from the tape in the phase of any of its oscillators.

## Reproduce the results

Use Python 3.10+ and Golly 5.1 with `bgolly` on PATH. From the repository root, run

```sh
python3 -m experiments.phases.search plan
python3 -m experiments.phases.search search --weights 0 --output build/phases
```

The second command independently verifies the shortest seed. Omit `--weights 0` to verify all four trade-offs at weights 0, 60, 150 and 250. Expect about two minutes of setup and another minute per full check on an M1 Pro. Use `--states tape` or `--states flipped` with `plan` to reproduce the narrower models below.

## Search and evidence

From every reachable state of every step, [the search](search.py) tries the same 25 lanes and two parities as the single-arrival solver. It keeps a result that settles within 800 ticks, recurs after two ticks, and matches the tape's next state in two respects. The cells that are ever alive must be equal and so must the cells that are always alive. Each oscillator can therefore be in either phase. Each kept result joins the states tried at the next step.

| Construction | Steps | Still-life states | Phase states | Most at one step | Arrivals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Move the block at the reader | 22 | 17 of 23 | 29 | 2 | 80 |
| Build the far end | 234 | 69 of 235 | 757 | 16 | 1,402 |
| Build the near end | 292 | 129 of 293 | 527 | 8 | 1,090 |

The 65,500 trials ran in 1,310 batches of 50. The state counts include the tape's own. At every step the shifts combine freely, so the number of states is a power of two. Sixteen states means four groups of oscillators that can each run one tick off. The whole construction one tick later is reachable at every step. Each construction ends on a single still life, so every route returns to the tape's final state.

[The tests](../../test_phases.py) replay a sample of arrivals from shifted states in separate Golly runs. No transition is inferred from symmetry.

### What the scheduler gained

[The scheduler](schedule.py) keeps the best path to each next available tick for every state. A pair from the [catalog](../pairs/r12.json) applies to the tape's state or to all of it one tick later.

| States allowed | Width at weight zero |
| --- | ---: |
| The tape's phases only | 36,717 |
| The tape, or all of it one tick later | 35,937 |
| Every phase state | 35,772 |

The first two rows are predictions after the reader repair. They have no full-machine verification claim. In the first row a pair may still run one tick late between two still lifes. Without the pair catalog the last row is 35,922. The winner lands 230 of its 546 outputs in a shifted state and sends 448 even and 98 odd gliders. It uses 13 pairs, including both three-step shortcuts.

Three scheduling changes apply to every row, which is why the first differs from the 36,742 result.

- **Swim count.** A double swim removes two gun gliders and needs 90 ticks before the next pulse. One therefore covers a recipe due up to 150 ticks earlier. The earlier scheduler allowed 54 and charged a second swim beyond that. [Ryan Russell's compiler](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/compile_p120_fast.py) uses the same 90-tick rule.
- **One-glider swims.** The recipe table lists two pulses that remove a single gun glider. The tape never uses them. The shortest seed uses one in the far-end window.
- **Opening.** No gun exists during the opening block push, so its saving need not be a whole gun period. Rounding to the loop's eight-tick closure saves 6,080 ticks, up from 6,000. That is 10 cells of width.

### Failure in context and repair

The white-even arrival one lane away at near-end output 18 still fails at full speed. In a shifted phase the same glider carries a different label. Exclusions therefore name a glider's kind and lane. The reader check found that arrival first and then a pair that begins with it. After those two exclusions the reader side matched the tape once the near end was complete. The bisection compares the reader side after an output and skips the first arrival of a pair. The only difference it allows is the planned phase of the construction's own oscillators.

| Weight | Width × height | Starting cells | Ticks per copy | Gun intervals |
| ---: | ---: | ---: | ---: | ---: |
| 0 | [35,772 × 35,702](../../results/w35772-p11237-3271aec1.json) | 11,237 | 571,145 | 1,797 |
| 60 | [35,817 × 35,747](../../results/w35817-p11186-31b4aa61.json) | 11,186 | 571,865 | 1,800 |
| 150 | [39,177 × 39,107](../../results/w39177-p10096-8a8dec97.json) | 10,096 | 625,625 | 2,024 |
| 250 | [39,312 × 39,242](../../results/w39312-p10041-9639ed69.json) | 10,041 | 627,785 | 2,033 |

A separate verifier checked each seed through the first lap, the first copy and two further copies, including all older machines. The reader check is a repair heuristic. The far end has no operating-speed check of its own. These finite checks establish neither perpetual replication nor a global optimum.

## What did not help

- **Wider lanes.** One exploratory scan of ±24 lanes predicted the same widths. The search keeps ±12.
- **Closer gliders.** Two gliders pass through the reader correctly at every spacing from 90 to 99 ticks and at none from 40 to 89. The upstream recipes for 63-tick spacing would need a different reader.

## What remains

Every step now has an arrival that costs three gun intervals, or 1,644 in total. That floor is a width of **33,477**. The shortest seed spends 1,797. Of its 546 outputs, 396 cost three intervals, 146 cost four and four cost five. Swims take the last five. A cheap recipe often has to wait for its lane, and the lane moves backward at nearly half of the steps.

Try reordering arrivals that act on separate parts of a construction. Nothing here changes the order of the tape. Pairs that start from a partly shifted state are also untested. The instructions after the second window, which include the gun teardown, still take 49,524 ticks, or about 6,190 cells of width.
