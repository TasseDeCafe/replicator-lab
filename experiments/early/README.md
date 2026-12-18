# Can an earlier collision clear the residue?

The [first campaign](../opening/README.md) left a seven-cell still life in trial 896. At 17,000 ticks the same seven cells also appear when that trial stops after pulse 54 (zero-based). This suggested an earlier intervention.

[The generator](01.json) perturbs the gaps immediately before and after pulse 54 or 55 by up to 24 ticks in either direction. It keeps adjacent pulses at least 90 ticks apart. As in trial 896 it deletes pulse 57, advances pulse 58 by 119 ticks and advances the rest by 120 ticks. Gap changes carry through the last opening pulse. The following instruction stays at the new deadline.

**All 3,674 distinct changes failed the isolated comparison.** Only 27 kept all four target cells. Every one of those 27 left the same seven-cell still life, plus one extra block in 13 cases and two extra blocks in 14 cases. The new best residue was 11 cells. Geometry took 1.04 seconds and isolated simulations took 65.36 seconds in this run. No full simulations were needed.

This rules out these particular paired timing changes. The [review](02.json) proposes relaxing the constraints on which gliders perform later construction steps. That led to the [slow-salvo search](../salvo/README.md).

## Reproduce

From the repository root with Python 3.10+ and Golly 5.1, run

```sh
python3 -m research run build/early-demo --replies experiments/early \
  --goal "Clear the seven-cell residue of trial 896 by changing earlier collisions" \
  --variants 4000 --seconds 360 --checks 2 --calls 2
python3 -m research report build/early-demo
python3 -m research replay build/early-demo 3078
```
