import math, os, sys, unittest
sys.path[:0] = [os.path.join(os.path.dirname(__file__), ".."), os.path.dirname(__file__)]
from sim import Tape, run
from counter import HoleCounter, Slicer, PocketCheck, JamWatch


def hand(x):
    return 60 + 35 * math.sin(x / 9.0)            # uneven, as pushed by hand


class Strips(unittest.TestCase):
    def check(self, parts, pitch, **k):
        sp = k.pop("speed", lambda x: 100.0)
        hd = k.pop('hand', 0.0)
        c = run(Tape(parts, pitch, **k), sp, hand=hd)
        self.assertTrue(c.done)
        r = c.result(pitch)
        self.assertEqual(r["parts"], parts, (parts, pitch, k, r))
        return r

    def test_lengths_and_pitches(self):
        for pitch in (2, 4, 8, 12):
            for parts in (12, 25, 57, 100, 137, 200):
                self.assertEqual([], self.check(parts, pitch)["flags"], (parts, pitch))

    def test_cut_anywhere_between_pockets(self):
        for cut in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0):
            for parts in (30, 101):
                self.check(parts, 4, cut=cut)
                self.check(parts, 8, cut=cut)

    def test_fed_by_hand(self):
        for parts in (20, 100, 150):
            for pitch in (4, 8):
                self.check(parts, pitch, speed=lambda x: hand(x) if x < 65 else 100.0, hand=65)

    def test_clear_tape(self):
        self.check(100, 4, dark=0.6, noise=0.02)

    def test_missing_hole(self):
        r = self.check(100, 4, missing=(40,))
        self.assertIn("missing_holes", r["flags"])
        self.assertGreaterEqual(r["missing"], 1)

    def test_jitter_on_every_edge(self):
        for amp in (0.3, 0.8):
            c = run(Tape(100, 4), lambda x: 15.0, wobble=lambda t: amp * math.sin(t / 25.0) if t > 2500 else 0)
            self.assertEqual(c.result(4)["parts"], 100, (amp, c.result(4), c.reversals))

    def test_pulled_back_and_on_again(self):
        t = Tape(60, 4)
        seen = {"n": 0}

        def speed(x):
            if seen["n"] == 0 and x > 90:
                seen["n"] = 1
            if seen["n"] == 1 and x < 62:
                seen["n"] = 2
            return -50.0 if seen["n"] == 1 else 50.0
        c = run(t, speed)
        self.assertEqual(c.result(4)["parts"], 60, (c.result(4), c.reversals))
        self.assertGreater(c.reversals, 0)

    def test_motor_slip_does_not_change_the_count(self):
        for slip in (0.8, 1.25):
            self.assertEqual(run(Tape(100, 4), slip=slip).result(4)["parts"], 100, slip)

    def test_random_strips(self):
        import random
        r = random.Random(7)
        for i in range(60):
            pitch = r.choice((2, 4, 4, 8, 12)); parts = r.randint(max(3, int(80 / pitch)), int(700 / pitch))
            self.check(parts, pitch, cut=r.uniform(0.2, 4) if pitch > 2 else None, dark=r.uniform(0, .5), seed=i, hand=r.choice((0, 65)))

    def test_half_part_length_is_flagged(self):
        c = run(Tape(50, 8, extra=4.0))
        self.assertIn("check_ends", c.result(8)["flags"])

    def test_short_strip(self):
        self.check(7, 4, speed=lambda x: 40.0)
        self.check(7, 4, speed=lambda x: 40.0, hand=1e9)         # never reaches the motor

    def test_nothing_fed(self):
        c = HoleCounter()
        for t in range(1000):
            c.feed(t, True, True)
        self.assertFalse(c.present or c.done)

    def test_touched_and_removed(self):
        c = HoleCounter()
        for t in range(100, 3000):
            c.feed(t, not 200 < t < 300, True)
        self.assertFalse(c.present)
        self.assertFalse(c.in_a)


class Others(unittest.TestCase):
    def test_slicer_ignores_noise(self):
        s = Slicer(); s.calibrate(5000)
        self.assertTrue(all(s.feed(5000 + (i * 37 % 900)) for i in range(500)))

    def test_jam(self):
        j = JamWatch(); j.edge(10.0)
        self.assertFalse(j.jammed(14.0)); self.assertTrue(j.jammed(18.0))

    def pocket(self, empties, pitch=4, real=4):
        p = PocketCheck(pitch)
        for i in range(4000):
            mm = i * .1
            inp = (mm % real) / real
            full = int(mm / real) not in empties
            light = .1 + (.5 if .25 < inp < .75 else 0) * (.45 if full else 1)
            p.feed(mm, int(65535 - 60000 * light))
        p.finish()
        return p

    def test_empty_pockets(self):
        self.assertEqual(self.pocket({0, 1, 2, 50, 99}).empties(), 5)

    def test_all_alike_is_unknown(self):
        p = PocketCheck(4, min_span=30000)
        for i in range(1000):
            p.feed(i * .1, 30000)
        self.assertIsNone(p.empties())

    def test_wrong_pitch(self):
        self.assertTrue(self.pocket(set()).pitch_ok(400))
        self.assertFalse(self.pocket(set(), pitch=8, real=4).pitch_ok(400))


if __name__ == "__main__":
    unittest.main()
