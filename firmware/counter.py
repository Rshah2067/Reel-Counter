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

    def learn(self, other):
        """Before tape reaches this sensor: expect the same contrast as the other sensor sees."""
        if other.lo is not None and self.hi is not None:
            self.lo = self.hi - max(2 * self.min_span, other.hi - other.lo)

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
    """Follows the tape with both sensors together, like a quadrature encoder, and measures its length.

    Phase = position of the tape past sensor A, measured from a hole centre. Because the sensors are 3.25 holes
    apart, A opens at -0.75 mm, B at +0.25, A closes at +0.75 and B at +1.75, and again every 4 mm. The order of
    these edges gives the direction, so shaking or pulling back does not add holes.
    Both sensors are covered from the moment the front end reaches B until the back end leaves A. The tape moves
    (length - 13 mm) in that time.
    mm (optional) is the motor position. It only helps to choose between whole holes, so a torn hole is not lost.
    """
    #           sensor, opens: (phase going forward, phase going back)
    PHASE = {("a", True): (-0.75, 0.75), ("a", False): (0.75, -0.75), ("b", True): (0.25, 1.75), ("b", False): (1.75, 0.25)}
    MID = {(True, False): -0.25, (True, True): 0.5, (False, True): 1.25, (False, False): 2.5}

    def __init__(self):
        self.reset()

    def reset(self):
        self.a = self.b = True                  # True: open
        self.in_a = self.in_b = False           # tape has reached the sensor
        self.gone_a = self.gone_b = False
        self.phase = 0.0
        self.missing = 0                        # torn or filled holes, counted per sensor
        self.reversals = 0
        self.edges = 0
        self.last_edge = self.last_mm = None    # time and motor position of the last edge
        self.start = self.end = None            # phase when the front end reached B, and when the back end left A
        self._e2 = None                         # (time, mm) of the front end at B, until the next edge
        self._pre = None                        # what was known before A last opened
        self._after = None                      # first edge at B after A last opened
        self._rise_a = self._rise_b = None
        self.cut_start = self.cut_end = False   # an end lies in a hole, or too close behind one to see
        self.tail = None                        # motor travel from the back end leaving A to leaving B

    # --- state
    @property
    def present(self):
        return (self.in_a and not self.gone_a) or (self.in_b and not self.gone_b)

    @property
    def done(self):
        return self.gone_a and self.gone_b

    @property
    def travelled(self):
        """Tape that has passed sensor A so far, mm."""
        if not self.in_a:
            return 0.0
        if self.start is None:
            return SPACING if self.in_b else 0.0
        return SPACING + (self.end if self.end is not None else self.phase) - self.start

    def position(self, mm):
        """Like travelled, with the motor filling in the last millimetre or two since the last edge."""
        if mm is None or self.last_mm is None or self.start is None or self.end is not None:
            return self.travelled
        return self.travelled + min(2.5, max(0.0, mm - self.last_mm))

    # --- input
    def feed(self, t, a, b, mm=None):
        """t: ms. a, b: True when that slot is open. mm: motor position, or None when the tape is fed by hand."""
        if a != self.a:
            self._edge("a", a, t, mm)
        if b != self.b:
            self._edge("b", b, t, mm)
        if self.in_a and not self.gone_a and self.a:
            r = self._rise_a
            if r[1] is not None and mm is not None:
                away = mm - r[1] > 3.2                      # a hole is open for 1.5 mm only
            else:
                away = self.b and t - r[0] > 2500 and t - self.last_edge > 2500
            if away and self.in_b:
                self._left_a()
            elif away:
                self.reset()                                # taken out again before it reached B
                self.a, self.b = a, b
                return
        if self.gone_a and self.in_b and not self.gone_b and self.b:
            r = self._rise_b
            if mm is None or r[1] is None or mm - r[1] > 3.2:
                self.gone_b = True
                if mm is not None and r[1] is not None and self._rise_a[1] is not None:
                    self.tail = r[1] - self._rise_a[1]

    def _edge(self, which, open_, t, mm):
        other = self.b if which == "a" else self.a
        if which == "a":
            self.a = open_
        else:
            self.b = open_
        first_b = False
        if which == "a" and not self.in_a:
            self.in_a = True
            self._mark(t, mm)
            return
        if which == "b" and not self.in_b:
            if open_ or not self.in_a:
                return                                      # touched from the wrong side: ignored
            self.in_b = first_b = True
        if which == "a" and open_:
            self._rise_a = (t, mm)
            self._pre = (self.phase, self.last_edge, self.last_mm, self.b, self.missing, self.reversals)
            self._after = None
        if which == "b":
            if open_:
                self._rise_b = (t, mm)
            if self._after is None:
                self._after = (t, mm)
        if self.gone_a:
            self._mark(t, mm)
            return
        if first_b:
            self._e2 = (self.phase, self.last_edge, self.last_mm, t, mm)
            if mm is not None and self.last_mm is not None:
                self.phase += mm - self.last_mm
            else:
                self.phase = self.MID[(self.a, False)]
            self._mark(t, mm)
            return
        fwd, back = self.PHASE[(which, open_)]
        if not self.in_b:                                   # only A has tape: no direction yet
            self.phase = fwd
            self._mark(t, mm)
            return
        ahead = (which == "a") == (open_ != other)          # direction told by the other sensor
        known = mm is not None and self.last_mm is not None
        guess = self.phase + (mm - self.last_mm) if known else self._middle(which, open_, other)
        good, odd = (fwd, back) if ahead else (back, fwd)
        good = _near(good, guess)
        if known:
            odd = _near(odd, guess)
            if abs(odd - guess) + 1.2 < abs(good - guess):  # only fits when the other sensor missed a hole
                good = odd
                ahead = not ahead
                if open_:
                    self.missing += 1
        if not ahead:
            self.reversals += 1
        if self._e2 is not None:
            p, t0, m0, t2, m2 = self._e2
            u = (m2 - m0) / (mm - m0) if None not in (m0, m2, mm) and mm > m0 else (t2 - t0) / max(1e-9, t - t0)
            while p < good - 4:
                p += 4
            while p > good:
                p -= 4
            s = p + (good - p) * min(1, max(0, u))
            if -0.3 < s - _near(1.75, s) < 0.12:               # cut through a hole: B saw only the far rim of it
                self.cut_start = True
                s -= HOLE / 2
            self.start = s
            self._e2 = None
        self.phase = good
        self._mark(t, mm)

    def _middle(self, which, open_, other):
        """Middle of the state before this edge, in the hole we are at."""
        st = (not open_, other) if which == "a" else (other, not open_)
        return _near(self.MID[st], self.phase)

    def _mark(self, t, mm):
        self.last_edge, self.last_mm = t, mm
        self.edges += 1

    def _left_a(self):
        """The opening that A saw last was the back end of the tape. Work out where that was."""
        self.gone_a = True
        p, t0, m0, b_open, self.missing, self.reversals = self._pre
        t3, m3 = self._rise_a
        nxt = 1.75 if b_open else 0.25
        k = _near(nxt, p)
        while k <= p + 0.01:
            k += 4
        if m0 is not None and m3 is not None:
            e = min(k, p + m3 - m0)
        elif self._after is not None and self._after[0] > t0:
            e = p + (k - p) * (t3 - t0) / (self._after[0] - t0)
        else:
            e = p
        if -0.12 < e - _near(-0.75, e) < 0.3:                  # cut through a hole: A opened at its near rim
            self.cut_end = True
            e += HOLE / 2
        self.end = e

    # --- answer
    def result(self, part_pitch):
        """Call when done. parts is None when the length does not make sense."""
        flags = []
        length = parts = None
        if self.start is not None and self.end is not None:
            length = SPACING + self.end - self.start
            if part_pitch < 3:      # these strips are cut 1 mm past a hole; the sliver left is too thin to see
                length += self.cut_start + self.cut_end
        if self.missing:
            flags.append("missing_holes")
        if self.tail is not None and abs(self.tail - SPACING) > 2:
            flags.append("ends_unclear")
        if length is None or length <= 0 or part_pitch <= 0:
            flags.append("too_short")
        else:
            q = length / part_pitch
            parts = int(q + 0.5)
            if abs(q - parts) * part_pitch > 1.2 or (part_pitch > 2.5 and abs(q - parts) > 0.35):
                flags.append("check_ends")
        return {"holes": None if length is None else int(length / PITCH + 0.5),
                "length_mm": None if length is None else round(length, 1), "parts": parts,
                "cut_mm": round(self.cut_start + self.cut_end, 2), "missing": self.missing, "flags": flags}


def _near(phase, x):
    """The value phase + 4 k closest to x."""
    k = (x - phase) / PITCH
    return phase + PITCH * int(k + 0.5 if k >= 0 else k - 0.5)


class PocketCheck:
    """Optional pocket head. Finds empty pockets and checks the entered part pitch. Not used for length."""

    def __init__(self, pitch, min_span=3000):
        self.pitch = pitch
        self.min_span = min_span
        self.levels = []
        self._cur = None
        self._i = None
        self.swings = 0
        self._up, self._peak = False, None

    def feed(self, mm, raw):
        v = 65535 - raw
        i = int(mm / self.pitch)
        if i != self._i:
            if self._cur is not None and len(self.levels) < 20000:
                self.levels.append(self._cur)
            self._i, self._cur = i, v
        elif v > self._cur:
            self._cur = v
        # count the bright spots: a rise and then a fall, each larger than the noise
        if self._peak is None:
            self._peak = v
        if self._up:
            self._peak = max(self._peak, v)
            if v < self._peak - self.min_span:
                self._up, self._peak = False, v
        else:
            self._peak = min(self._peak, v)
            if v > self._peak + self.min_span:
                self._up, self._peak = True, v
                self.swings += 1

    def finish(self):
        """Call once at the end, so the last pocket is included."""
        if self._cur is not None:
            self.levels.append(self._cur)
            self._cur = None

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
