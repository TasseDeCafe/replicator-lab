"""Decode, retime and reassemble lumi's May 8 single-channel propagator."""
from dataclasses import dataclass
from pathlib import Path

from life import Cells, components, digest, read_mc, require, tick

DATA = Path(__file__).resolve().parent / "data"
LAP = 344088
DELAY = 729
DY = 168
MAY8_HASH = "3ff6d7a30386f4bcb886696b69f19b6e5c459b2e0f86264a7a6d967befb906f3"


def move(cells, dx, dy):
    return {(x + dx, y + dy) for x, y in cells}


def gliders(cells, band):
    return [c for c in components(cells) if len(c) == 5
            and all(band <= x + y < band + 4 for x, y in c)]


def phases(first, direction):
    result = [first]
    for _ in range(3):
        result.append(tick(result[-1]))
    require(tick(result[-1]) == move(first, direction, -direction), "Not a glider")
    return result


def normalized(cells):
    x = min(i for i, j in cells)
    return frozenset(move(cells, -x, x)), x


def recover(ne, samples):
    # At any instant the reflectors obscure part of the stream. Read the
    # same forward lane at multiple phases, transforming back to time zero.
    lookup = {}
    for i, phase in enumerate(ne):
        key, x = normalized(phase)
        lookup[key] = (i, x)
    times = set()
    for elapsed, state in samples:
        for c in gliders(state, 257):
            key, x = normalized(c)
            if key in lookup:
                i, x0 = lookup[key]
                times.add((elapsed - i - 4 * (x - x0)) % LAP)
    require(len(times) == 2413 and min(times) == 0, "Incomplete May 8 pulse recovery")
    return sorted(times)


@dataclass
class Loop:
    original: Cells
    times: list[int]
    ne: list[Cells]
    sw: list[Cells]
    reader: Cells
    reflector: Cells
    engine: object

    @classmethod
    def load(cls, engine):
        a = read_mc(DATA / "may8.mc")
        require(digest(a) == MAY8_HASH, "Wrong baseline or coordinates")
        forward, back = gliders(a, 257), gliders(a, 334)
        def rightmost(groups):
            return max(groups, key=lambda group: min(x for x, y in group))
        ne = phases(rightmost(forward), 1)
        sw = phases(rightmost(back), -1)
        times = recover(ne, [(0, a), (4096, engine.run(a, 4096)),
                             (LAP // 2, engine.run(a, LAP // 2))])
        # Let any gliders already turning at the far end finish their trip.
        fixed = a.difference(*forward, *back)
        reader = {pt for pt in fixed if pt[0] > -10000}
        south = engine.run({pt for pt in fixed if pt[0] < -48000}, 500)
        reflector = south.difference(*gliders(south, 257))
        require(len(reflector) == 102 and tick(reflector) == reflector,
                "Southwest circuit did not settle")
        loop = cls(a, times, ne, sw, reader, reflector, engine)
        require(loop.assemble(times, 0) == a, "Assembly changed the original")
        return loop

    def assemble(self, times, trim):
        """Trim each axis by trim cells. Advance the far end by 4*trim ticks."""
        period = LAP - 8 * trim
        require(0 <= trim <= 35000 and times[0] == 0 and
                self.times[-1] - times[-1] == 8 * trim, "Bad loop closure")
        require(all(b - a >= 90 for a, b in zip(times, times[1:] + [period])),
                "Gliders are too close")
        far = move(self.reflector, trim, -trim)
        near = set(self.reader)

        def returning(time):
            k, phase = divmod(self.times[-1] - time - 8 * trim, 4)
            return move(self.sw[phase], -k, k)

        # The turn straddles the middle of the *original* tape at ~171k.
        # Let Golly do this part, including gliders inside the reflectors.
        for t in times:
            relative = t + 4 * trim
            if relative < 168000:
                k, phase = divmod(-t, 4)
                near.update(move(self.ne[phase], k, -k))
            elif relative > 174000:
                near.update(returning(t))
            else:
                far.update(returning(t + 4096))
        return near | self.engine.run(far, 4096)
