"""Counting logic. No hardware calls, so it runs on a PC for the tests as well as on the board.

Two slot sensors look at the 4.00 mm sprocket holes, 13 mm (3.25 holes) apart. Tape moves from A to B.
The count comes only from the holes. Motor steps are used to notice a jam, never to count.
"""
PITCH = 4.0          # hole spacing, mm (EIA-481)
SPACING = 13.0       # sensor A to sensor B, mm
HOLE = 1.5           # hole diameter, mm


class Slicer:
    """Turns a sensor's raw ADC value into open (True: light gets through) or blocked, with thresholds that adapt."""

    def __init__(self, min_span=4000):
        self.min_span = min_span
        self.hi = self.lo = None
        self.state = True

    def calibrate(self, raw):
        """Call with an empty slot: this is the fully open level. Raw falls when light arrives."""
        self.hi = 65535 - raw
        self.lo = None
        self.state = True

    def feed(self, raw):
        v = 65535 - raw
        if self.hi is None:
            self.hi = v
        if v > self.hi:
            self.hi = v
        if self.lo is None:
            self.lo = self.hi - 2 * self.min_span     # first guess until real tape is seen
        if v < self.lo:
            self.lo = v
        span = self.hi - self.lo
        if self.state and v < self.lo + span * 0.4:
            self.state = False
        elif not self.state and v > self.lo + span * 0.6:
            self.state = True
        # let the dark level creep up so one very dark spot does not spoil the rest
        if not self.state:
            self.lo += (v - self.lo) / 64
        return self.state


class HoleCounter:
    """Counts the holes that pass each sensor and finds where the tape starts and ends."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.a = self.b = True          # True: open
        self.na = self.nb = 0           # holes counted at A and B
        self.in_a = self.in_b = False   # tape is in the sensor
        self.gone_a = self.gone_b = False
        self.missing = 0                # holes that one sensor should have seen and did not
        self.reversals = 0
        self.t_in_a = self.t_in_b = self.t_out_a = None
        self.last_edge = None           # time of the last edge at either sensor
        self._a_rise = self._b_rise = None
        self._b_since_a = self._a_since_b = 0   # rises of one sensor since the last edge of the other
        self._b_at_a_rise = 0
        self._head = []                 # first hole centres at A: time
        self._bt = []                   # recent hole centres at B: (time, index)
        self._after_out = []            # B hole centres after the tape left A
        self._marks = []
        self.c0 = None                  # leading edge to first hole centre, mm

    # --- state
    @property
    def present(self):
        return (self.in_a and not self.gone_a) or (self.in_b and not self.gone_b)

    @property
    def done(self):
        return self.gone_a and self.gone_b

    @property
    def travelled(self):
        """Tape that has passed sensor A so far, mm (to about a quarter hole)."""
        if not self.in_a:
            return 0.0
        n = max(self.na, self.nb + 3 if self.gone_a else 0)
        return (self.c0 if self.c0 is not None else 2.0) + (n - 1) * PITCH if n else 0.0

    # --- input
    def feed(self, t, a, b):
        """t: ms, a and b: True when that slot is open. Call for every sample."""
        if a != self.a:
            self.a = a
            self.last_edge = t
            self._edge_a(t, a)
        if b != self.b:
            self.b = b
            self.last_edge = t
            self._edge_b(t, b)

    def _edge_a(self, t, open_):
        b_known = self.in_b and not self.gone_b
        self._b_since_a = 0
        if open_:
            if not self.in_a or self.gone_a:
                return
            self._a_rise = t
            self._b_at_a_rise = self.nb
            self._u = 0
            if not b_known or not self.b:
                self.na += 1
                self._a_since_b += 1
                self._check_b_dark(t)
            else:
                self.reversals += 1         # opened from the far side: tape is moving back
        else:
            if not self.in_a:
                self.in_a = True
                self.t_in_a = t
                return
            if self.gone_a:
                return
            if b_known and not self.b and self.na > 0 and self._a_rise is not None and self._phase_back(t):
                self.na -= 1
                self.reversals += 1
                return
            if self._a_rise is not None and len(self._head) < 8:
                self._head.append((self._a_rise + t) / 2)

    def _phase_back(self, t):
        # closing while B is blocked happens only when a hole leaves A backwards, unless B lost a hole
        return self._a_since_b <= 2

    def _edge_b(self, t, open_):
        a_known = self.in_a and not self.gone_a
        self._a_since_b = 0
        if open_:
            if not self.in_b or self.gone_b:
                return
            self._b_rise = t
            if not a_known or self.a:
                self.nb += 1
                self._b_since_a += 1
                self._check_a(t)
            else:
                self.reversals += 1
        else:
            if not self.in_b:
                self.in_b = True
                self.t_in_b = t
                return
            if self.gone_b or self._b_rise is None:
                return
            c = (self._b_rise + t) / 2
            if a_known and self.a and self._b_since_a == 0 and self.nb > 0:
                self.nb -= 1
                self.reversals += 1
                return
            self._bt.append((c, self.nb))
            if len(self._bt) > 8:
                self._bt.pop(0)

    def _check_a(self, t):
        """B has seen another hole. If A has not changed for two of them, A is past the end or lost a hole."""
        if self._b_since_a < 2 or not self.in_a or self.gone_a:
            return
        if self.a:                              # open all the time: the tape has left A
            self.gone_a = True
            self.t_out_a = self._a_rise
            self.na -= 1                        # that last opening was the end of the tape, not a hole
        else:                                   # blocked all the time: a hole is torn, filled or missing
            self.na += 1
            self.missing += 1
            self._b_since_a = 1

    def _check_b_dark(self, t):
        if self._a_since_b >= 2 and self.in_b and not self.gone_b:
            if not self.b:
                self.nb += 1
                self.missing += 1
                self._a_since_b = 1

    def tick(self, t, period):
        """Call regularly. period: ms per hole at the present speed (or a guess when fed by hand)."""
        if self.last_edge is None:
            return
        quiet = t - self.last_edge
        if self.in_b and not self.gone_b and self.b and quiet > 1.6 * period and (self.gone_a or self.a):
            if self.in_a and not self.gone_a:   # short piece: both slots empty at once
                self.gone_a = True
                self.t_out_a = self._a_rise
                if self._a_rise is not None:
                    self.na -= 1
            self.gone_b = True
            self.t_out_b = self._b_rise
            self.nb -= 1
        elif self.in_a and not self.gone_a and not self.in_b and self.a and quiet > 4 * period:
            self.reset()                        # pulled back out before it reached B

    # --- length
    def first_hole(self):
        """Distance from the leading edge to the centre of the first whole hole, mm, or None.
        When the edge reaches B, A is looking at the tape 13 mm behind it."""
        h = self._head
        if self.t_in_b is None or len(h) < 4:
            return None
        for k in range(len(h) - 1):
            if h[k] <= self.t_in_b < h[k + 1]:
                f = (self.t_in_b - h[k]) / (h[k + 1] - h[k])
                c = SPACING - PITCH * (k + f)
                if 0 < c < 6:
                    # an edge cut through a hole looks blocked only from the rim of that hole on
                    return min(PITCH, c + HOLE / 2) if c > 2.9 else max(HOLE / 2, c)
        return None

    def last_hole(self):
        """Distance from the centre of the last whole hole to the trailing edge, mm, or None."""
        if self.t_out_a is None:
            return None
        b = [x for x in self._bt]
        for k in range(len(b) - 1):
            if b[k][0] <= self.t_out_a < b[k + 1][0]:
                f = (self.t_out_a - b[k][0]) / (b[k + 1][0] - b[k][0])
                # hole number b[k][1] at B; the tape's last hole is number nb
                c = SPACING - PITCH * (self.nb - b[k][1] - f)
                if 0 < c < 6:
                    return min(PITCH, c + HOLE / 2) if c > 2.9 else max(HOLE / 2, c)
        return None

    def result(self, part_pitch):
        """Call when done. parts is None when the length does not make sense."""
        n = max(self.na, self.nb)
        first, last = self.first_hole(), self.last_hole()
        flags = []
        if self.na != self.nb:
            flags.append("sensors_disagree")
        if self.missing:
            flags.append("missing_holes")
        if first is None or last is None:
            flags.append("ends_unclear")
        length = (n - 1) * PITCH + (first if first is not None else 2.0) + (last if last is not None else 2.0)
        parts = None
        if n > 0 and part_pitch > 0:
            q = length / part_pitch
            parts = int(q + 0.5)
            if abs(q - parts) * part_pitch > 1.3 or (part_pitch > 2.5 and abs(q - parts) > 0.35):
                flags.append("check_ends")
        return {"holes_a": self.na, "holes_b": self.nb, "length_mm": round(length, 1), "parts": parts,
                "missing": self.missing, "flags": flags}


class PocketCheck:
    """Optional pocket head. Finds empty pockets and checks the entered part pitch. Not used for length."""

    def __init__(self, pitch, min_span=3000):
        self.pitch = pitch
        self.min_span = min_span
        self.levels = []
        self._cur = None
        self._i = None
        self.swings = 0
        self._up = None
        self._lo = self._hi = None

    def feed(self, mm, raw):
        v = 65535 - raw
        i = int(mm / self.pitch)
        if i != self._i:
            if self._cur is not None and len(self.levels) < 20000:
                self.levels.append(self._cur)
            self._i, self._cur = i, v
        elif v > self._cur:
            self._cur = v
        self._lo = v if self._lo is None else min(self._lo, v)
        self._hi = v if self._hi is None else max(self._hi, v)
        span = self._hi - self._lo
        if span > self.min_span:
            if self._up is not True and v > self._lo + 0.65 * span:
                self._up = True
                self.swings += 1
            elif self._up is not False and v < self._lo + 0.35 * span:
                self._up = False

    def empties(self):
        """Empty pockets let more light through. None when all pockets look alike, because then
        nobody can say whether they are all full or all empty."""
        if len(self.levels) < 4:
            return None
        lo, hi = min(self.levels), max(self.levels)
        if hi - lo < self.min_span:
            return None
        mid = (lo + hi) / 2
        return sum(1 for v in self.levels if v > mid)

    def pitch_ok(self, length):
        """False when the pockets are clearly spaced differently from the entered pitch, None when unknown."""
        if self.swings < 5 or length <= 0:
            return None
        r = (length / self.swings) / self.pitch
        return 0.7 < r < 1.4


class JamWatch:
    """Compares motor travel with hole travel."""

    def __init__(self, limit_mm=7.0):
        self.limit = limit_mm
        self.mark = 0.0

    def edge(self, motor_mm):
        self.mark = motor_mm

    def jammed(self, motor_mm):
        return abs(motor_mm - self.mark) > self.limit
