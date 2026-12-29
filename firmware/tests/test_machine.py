import math, os, sys, unittest
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
from simmachine import Demo
import tmc

idle = lambda d: d.m.state == "idle"


class Runs(unittest.TestCase):
    def result(self, d):
        r = [m for m in d.take() if m["type"] == "result"]
        self.assertEqual(len(r), 1, r)
        return r[0]

    def strip(self, parts, pitch, **k):
        d = Demo(); d.send(cmd="set", pitch=pitch); d.run(5); d.load(parts, pitch, **k)
        d.run(500)
        self.assertTrue(d.run(60000, until=idle), d.m.state)
        r = self.result(d)
        self.assertEqual((r["parts"], r["flags"]), (parts, []), r)
        self.assertIsNone(d.hw.tape)        # pushed all the way out
        self.assertEqual(d.hw.v, 0)
        return d

    def test_strips(self):
        for parts, pitch in ((150, 4), (100, 8), (180, 2), (40, 12)):
            self.strip(parts, pitch)

    def test_two_strips_one_after_the_other(self):
        d = self.strip(60, 4)
        d.load(45, 4); d.run(500); self.assertTrue(d.run(30000, until=idle))
        self.assertEqual(self.result(d)["parts"], 45)

    def test_short_strip_by_hand_needs_no_motor(self):
        d = Demo(); d.hw.v12 = 0; d.load(9, 4); d.run(500)
        self.assertTrue(d.run(20000, until=idle)); r = self.result(d)
        self.assertEqual(r["parts"], 9)

    def fails(self, code, d, ms=20000, **k):
        self.assertTrue(d.run(ms, until=lambda d: d.m.state == "error", **k), d.m.state)
        self.assertIn(code, [m.get("code") for m in d.take()])
        self.assertEqual(d.hw.v, 0)

    def test_no_12v(self):
        d = Demo(); d.hw.v12 = 0.2; d.load(100, 4); self.fails("no_12v", d)

    def test_driver_silent(self):
        d = Demo(); d.hw.driver = False; d.load(100, 4); self.fails("driver", d)

    def test_jam(self):
        d = Demo(); d.load(100, 4); d.run(4000); d.hw.stuck = True; m = d.hw.motor
        self.fails("jam", d)
        self.assertLess(d.hw.motor - m, 12)

    def test_laptop_gone(self):
        d = Demo(); d.load(250, 4); d.run(4000); self.fails("laptop_gone", d, ping=False)

    def test_works_without_laptop(self):
        d = Demo(); d.load(50, 4); d.run(500, ping=False)
        self.assertTrue(d.run(30000, ping=False, until=idle)); self.assertEqual(self.result(d)["parts"], 50)

    def test_blocked_at_power_up(self):
        d = Demo(); d.load(50, 4, hand=0); d.hw.x = 40; d.m.clear(); d.send(cmd="start"); self.fails("sensor_blocked", d, 50)

    def test_start_without_tape(self):
        d = Demo(); d.send(cmd="start"); self.fails("no_tape", d)

    def test_stop_and_go_on(self):
        d = Demo(); d.load(120, 4); d.run(5000); d.send(cmd="stop"); d.run(50)
        self.assertEqual((d.m.state, d.hw.v), ("paused", 0)); d.run(4000)
        d.hw.press = True; d.run(50); self.assertEqual(d.m.state, "running")
        self.assertTrue(d.run(30000, until=idle)); self.assertEqual(self.result(d)["parts"], 120)

    def test_stop_after_n(self):
        for n in (10, 37):
            d = Demo(); d.send(cmd="set", pitch=4, stop_after=n); d.run(5); d.load(120, 4)
            self.assertTrue(d.run(30000, until=lambda d: d.m.state == "paused"))
            self.assertAlmostEqual(d.hw.x - 62.5, n * 4, delta=0.8)
            d.send(cmd="start"); self.assertTrue(d.run(30000, until=idle)); self.assertEqual(self.result(d)["parts"], 120)

    def test_bad_pitch(self):
        d = Demo(); d.send(cmd="set", pitch=0); d.run(5)
        self.assertEqual([m["code"] for m in d.take() if m["type"] == "err"], ["bad_pitch"]); self.assertEqual(d.m.pitch, 4.0)

    def test_empty_pockets(self):
        d = Demo(); d.send(cmd="set", pitch=4, pocket=True); d.run(5); d.load(80, 4)
        d.hw.pocket = lambda x: int(65535 - 60000 * (.1 + (.5 if .25 < x % 4 / 4 < .75 else 0) * (1 if int(x / 4) in (20, 21, 60) else .4)))
        d.run(500); self.assertTrue(d.run(30000, until=idle)); r = self.result(d)
        self.assertEqual((r["parts"], r["empty_pockets"], r["flags"]), (80, 3, []))


class Driver(unittest.TestCase):
    def test_crc_and_frames(self):
        self.assertEqual(tmc.write_frame(0, 0x1C0)[:7], bytes([5, 0, 0x80, 0, 0, 1, 0xC0]))
        body = bytes([5, 255, 2, 0, 0, 0, 7]); reply = body + bytes([tmc.crc8(body)])
        self.assertEqual(tmc.parse_reply(tmc.read_frame(2) + reply, 2), 7)
        self.assertIsNone(tmc.parse_reply(reply[:-1] + b"\0", 2))
        # known good frame: read IFCNT from address 0 is 05 00 02 8F
        self.assertEqual(tmc.read_frame(2), bytes([5, 0, 2, 0x8F]))

    def test_setup(self):
        class U:
            n, buf = 250, b""
            def any(self): return 0
            def write(self, d):
                if len(d) == 8: U.n = (U.n + 1) & 255
                else:
                    b = bytes([5, 255, d[2], 0, 0, 0, U.n]); self.buf = d + b + bytes([tmc.crc8(b)])
            def read(self): b, self.buf = self.buf, b""; return b
        self.assertTrue(tmc.setup(U(), lambda ms: None))


if __name__ == "__main__":
    unittest.main()
