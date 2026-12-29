"""A pretend machine: the real reelmachine.py driven by simulated tape. Used by the tests and by the laptop program's demo mode."""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")]
from sim import Tape
from reelmachine import Machine, A_TO_WHEEL
from counter import SPACING


class SimHw:
    def __init__(self):
        self.t = 0
        self.motor = 0.0
        self.v = 0.0
        self.tape = None
        self.x = 0.0                # leading edge past sensor A, mm
        self.hand = 0.0             # hand feeding speed, mm/s
        self.v12 = 12.1
        self.stuck = False          # tape held fast while the motor turns
        self.driver = True
        self.out, self.inbox = [], []
        self.press = False
        self.pocket = None

    def ms(self): return self.t
    def raw_a(self): return self.tape.raw(self.x) if self.tape else 5535
    def raw_b(self): return self.tape.raw(self.x - SPACING) if self.tape else 5535
    def raw_pocket(self): return self.pocket(self.x) if self.pocket else 60000
    def volts(self): return self.v12
    def mm(self): return self.motor
    def reels(self, on): self.reel = on

    def run(self, v):
        if v > 0 and not self.driver:
            return False
        self.v = v

    def button(self):
        p, self.press = self.press, False
        return p

    def send(self, m): self.out.append(m)

    def messages(self):
        m, self.inbox = self.inbox, []
        return m

    def step(self):
        """One millisecond of physics."""
        self.t += 1
        self.motor += self.v / 1000
        if self.tape:
            held = self.x > A_TO_WHEEL - 2 and self.x < self.tape.length + A_TO_WHEEL
            if held:
                self.x += 0 if self.stuck else self.v / 1000
            else:
                self.x += self.hand / 1000
            if self.x > self.tape.length + A_TO_WHEEL + 5:
                self.tape = None


class Demo:
    """Runs hardware and program together."""

    def __init__(self):
        self.hw = SimHw()
        self.m = Machine(self.hw)
        self.m.clear()

    def load(self, parts, pitch=4.0, hand=45.0, **k):
        self.hw.tape, self.hw.x, self.hw.hand = Tape(parts, pitch, **k), -8.0, hand

    def send(self, **m): self.hw.inbox.append(m)

    def run(self, ms, ping=True, until=None):
        for i in range(int(ms)):
            if ping and i % 500 == 0:
                self.send(cmd="ping")
            self.hw.step()
            self.m.tick()
            if until and until(self):
                return True
        return until is None

    def take(self):
        o, self.hw.out = self.hw.out, []
        return o
