# Can one opening glider be removed?

**Result — no clean replacement in 1,953 distinct changes.** Trial 896 reached the right block but left a seven-cell still life. Retiming the last two surviving gliders of the affected push did not clear it. The shortest verified design at the end of this campaign was 39,952 cells wide. A [later search](../salvo/README.md) changed the construction gliders. This is a negative result for two finite searches.

## Reproduce the investigation

From the repository root, with Python 3.10+ and Golly 5.1 on macOS or Linux, run

```sh
python3 -m research run build/demo --replies experiments/opening \
  --goal "Minimize May 8 width via cheaper equivalent opening arrivals, retaining population trade-offs" \
  --seconds 300 --calls 3 --variants 2000 --checks 1
python3 -m research report build/demo
python3 -m research report build/demo --json > build/demo/report.json
python3 -m research replay build/demo 896 --prefix 59
python3 -m research replay build/demo 896
python3 -m research replay build/demo 1954 --seconds 300
```

The coding agent worked through the file protocol on a research branch, wrote [the deletion generator](01.json), examined the resulting failure and intermediate state, then wrote [a targeted repair generator](02.json) and [the final review](03.json). The files contain ranked ideas, assumptions, predictions, tests and complete SQL source. The replay command above uses the recorded decisions. To have a model invent new experiments, follow the [live runner guide](../../research/README.md).

For a restart test, use `--seconds 12` on the initial run and `python3 -m research resume build/demo --replies experiments/opening --seconds 300` before reporting. In the measured run the deadline fell after 356 completed trials. The second process completed the queue with 1,954 attempts for 1,954 distinct inputs. The combined wall time was about 129 seconds. Times depend on the machine.

## What changed

The optimized opening uses five push50s, a push34 and a push24. Their recipe gaps, including the final minimum wait, total 8,662 ticks. The next fixed pulse is at 8,749. Advancing it one gun period makes the deadline 8,629, so saving just 33 ticks inside the move could save 15 cells of width and height and 240 ticks per copy.

1. Delete an interior pulse and advance everything after it by 120 ticks. Move the immediate successor by an additional −16 to +16 ticks, keeping at least 90 ticks on either side. **Every distinct change failed the isolated comparison.** Trial 896 deleted zero-based pulse 57 and delayed its successor one tick. At 17,000 ticks the target block was intact, with seven extra cells.
2. Inspect the first 59 pulses of trial 896. At 17,000 ticks the block was at (182, −185), exactly where push34 should leave it. The seven cells at x = 148…151, y = −173…−170 were already present. They survive push24. This motivated varying the final two surviving arrivals of push34 jointly, delaying them by u and v with 0 ≤ u ≤ v ≤ 41 and sliding push24 by v. The following required arrival stayed fixed.
3. All 903 delay pairs failed, including the cached (0, 0) pair. All 21 pairs with u = 0 and even v preserved the target block with the **same seven extra coordinates**. The pair (33, 36) preserved the block with 164 extras. The other 881 pairs lost at least one target cell. The 41-tick cap kept this triangular sweep inside the remaining row budget. It does not exhaust the 87 ticks of slack.

| Batch | Generated | New schedules | Cache hits | New isolated rejections | Full checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Delete and retime | 1,065 | 1,051 | 14 | 1,051 | 0 |
| Repair and unchanged positive control | 904 | 903 | 1 | 902 | 1 |
| Total | 1,969 | 1,954 | 15 | 1,953 | 1 |

The component filter avoided **1,953 full simulations** of distinct candidates. The two generators and journal inserts took about 0.28 s. Measured trial times were 0.96 s for geometry, 40.07 s for components, 0.06 s for context, 0.09 s for assembly and 79.16 s for independent verification. Loop recovery, journal overhead and process startup account for additional wall time. The only promoted trial was the unchanged shortest control, ID 1954. Its seed, lap and three checkpoint hashes matched the [original report](../../results/w39952-p12211-1e5de2d3.json).

## Controls and trade-offs

Both the seven-push44 and optimized openings passed the isolated check. The context check rejected none of the four tested schedules (original and the three optimized suffixes). The three suffixes share the same local prefix, so this is limited evidence about false rejection. Delaying the second pulse by one tick preserved starting population and failed in isolation. Delaying a neighboring instruction failed the context comparison. The [existing tests](../../test_lab.py) also reject a real first-lap failure and an extra cell beside an otherwise correct child.

All three saved seeds were separately replayed in fresh verifier processes. Each matched its recorded first lap and every whole-state checkpoint through copy three. These are comparison references. Only a new independent pass enters the campaign leaderboard.

| Reference | Width | Height | Starting cells | Ticks per copy |
| --- | ---: | ---: | ---: | ---: |
| [Shortest](../../results/w39952-p12211-1e5de2d3.json) | 39,952 | 39,882 | 12,211 | 638,025 |
| [Intermediate](../../results/w39982-p12191-155e1312.json) | 39,982 | 39,912 | 12,191 | 638,505 |
| [Fewest cells](../../results/w41362-p11731-a1a80891.json) | 41,362 | 41,292 | 11,731 | 660,585 |

## What to try next

Prefix tests show the same still life can form after just 55 arrivals. Change the collision around indices 54–56 before spending more compute on terminal delays. A shorter prefix that leaves exactly the intermediate block, survives the next 72 arrivals and passes three independent copies would change the conclusion for that expanded search.

For a much larger gain, change which outputs the arm must construct. The runner decodes 2,237 consumed intervals from the two windows. The optimized opening leaves 42,382 − 2,237 × 15 = 8,827 cells outside their contribution. Excluding no-output swims leaves 548 outputs. In the current library 91 black-even, 81 white-even and 193 white-odd outputs cost at least three intervals each, and 183 black-odd outputs cost at least four. Ignoring timing conflicts gives an optimistic width of **36,232**. Even three intervals for every output would give **33,487**. At 30,000, the fixed geometry leaves 1,411 intervals, enough for at most 470 three-interval outputs.

These bounds depend on this opening, geometry and output model. [Ryan Russell's construction notes](https://github.com/RussellSprouts/shorter-snarkmaker-search/blob/4dfe7b4ee4c30a11827ee6f04e26de4044e6e8d2/p120_backwards/how_to_use_oncoming.md) suggest looking for different arrivals with identical intermediate states before scheduling. Test merged operations and account for construction, copying and cleanup of any added machinery. Finite tests establish neither perpetual replication, novelty nor a global optimum.
