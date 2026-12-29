"""Simulated tape for the tests and for the laptop program's demo machine."""
import math, random
PITCH, SPACING, HOLE, APERTURE = 4.0, 13.0, 1.5, 0.5


class Tape:
    """x is the distance from the leading edge. cut: distance from the leading edge to the first hole centre (0 to 4)."""

    def __init__(self, parts, pitch=4.0, cut=None, missing=(), dark=0.05, noise=0.01, seed=1, extra=0.0):
        self.length = parts * pitch + extra
        # real strips are cut midway between pockets; pocket centres sit 2 mm from hole centres
        self.first = (4.0 if pitch >= 4 else 3.0) if cut is None else cut
        self.missing, self.dark, self.noise = set(missing), dark, noise
        self.r = random.Random(seed)

    def open_fraction(self, x):
        """Share of the 0.5 mm aperture that is open when tape coordinate x is at the sensor."""
        lo, hi, n, s = x - APERTURE / 2, x + APERTURE / 2, 5, 0
        for i in range(n):
            q = lo + (hi - lo) * (i + .5) / n
            if q < 0 or q > self.length:
                s += 1
                continue
            k = round((q - self.first) / PITCH)
            if abs(q - self.first - k * PITCH) < HOLE / 2 and k not in self.missing:
                s += 1
        return s / n

    def raw(self, x):
        v = self.dark + (1 - self.dark) * self.open_fraction(x)
        v = min(1, max(0, v + self.r.gauss(0, self.noise)))
        return int(65535 - 60000 * v)


def run(tape, speed=lambda x: 60.0, dt=1.0, counter=None, slicers=None, wobble=None, start=-5.0, hand=0.0, slip=1.004):
    """Pull the tape past both sensors. speed(x) in mm/s, wobble(t_ms) extra position in mm.
    hand: fed by hand up to this x, so no motor position. slip: motor travel per tape travel."""
    from counter import HoleCounter, Slicer
    c = counter or HoleCounter()
    sa, sb = slicers or (Slicer(), Slicer())
    sa.calibrate(5535); sb.calibrate(5535)
    x, t = start, 0.0
    while x < tape.length + SPACING + (25 if hand < 1e6 else 300) and t < 4e6:
        v = speed(x)
        x += v * dt / 1000
        t += dt
        p = x + (wobble(t) if wobble else 0)
        if c.in_a and not c.in_b:
            sb.learn(sa)
        c.feed(t, sa.feed(tape.raw(p)), sb.feed(tape.raw(p - SPACING)), None if x < hand else x * slip)
        if c.done:
            break
    return c
