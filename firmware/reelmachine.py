"""What the machine does, without touching hardware: hw supplies time, sensors, motor and messages.
The same file runs on the board (main.py) and inside the laptop program's simulated machine.

Messages are one JSON object per line.
To the board:   {"cmd":"hello"|"ping"|"start"|"stop"|"clear"}
                {"cmd":"set","pitch":4.0,"pocket":false,"reel":false,"stop_after":null}
From the board: hello, state, prog, result, err
"""
from counter import Slicer, HoleCounter, PocketCheck, JamWatch, SPACING

VERSION = 1
A_TO_WHEEL = 62.5       # sensor A to the middle of the sprocket, mm
GRAB = 5.0              # start turning this long before the tape reaches the sprocket, mm
SLOW, FAST = 20.0, 100.0    # mm/s
ACCEL = 400.0           # mm/s2
EJECT = 65.0            # after the tape leaves sensor B, mm
LAPTOP_TIMEOUT = 3000   # ms
MIN_VOLT = 9.0
BLOCKED = 20000         # raw level that cannot be an empty slot


class Machine:
    def __init__(self, hw):
        self.hw = hw
        self.sa, self.sb = Slicer(), Slicer()
        self.c = HoleCounter()
        self.jam = JamWatch()
        self.pitch, self.use_pocket, self.reel, self.stop_after = 4.0, False, False, None
        self.pocket = None
        self.state = None
        self.v = 0.0
        self.mm0 = 0.0
        self.seen = None            # last time the laptop spoke
        self.t = hw.ms()
        self.t_prog = 0
        self.edges = 0
        self.ready = False
        self.go("idle")

    # --- messages
    def say(self, kind, **k):
        k["type"] = kind
        self.hw.send(k)

    def go(self, state, **k):
        if state != self.state:
            self.state = state
            self.say("state", state=state, **k)

    def fail(self, code, text):
        self.stop_motor()
        self.say("err", code=code, text=text)
        self.go("error", code=code)

    def handle(self, m):
        self.seen = self.t
        cmd = m.get("cmd")
        if cmd == "hello":
            self.say("hello", version=VERSION, volts=round(self.hw.volts(), 1), pitch=self.pitch, state=self.state)
        elif cmd == "set":
            p = m.get("pitch", self.pitch)
            if not isinstance(p, (int, float)) or not 1 <= p <= 100:
                self.say("err", code="bad_pitch", text="Part pitch must be 1 to 100 mm")
                return
            self.pitch = float(p)
            self.use_pocket = bool(m.get("pocket", self.use_pocket))
            self.reel = bool(m.get("reel", self.reel))
            n = m.get("stop_after", self.stop_after)
            self.stop_after = int(n) if n else None
        elif cmd == "start":
            self.start()
        elif cmd == "stop":
            self.stop_motor()
            if self.state in ("feeding", "running", "ejecting"):
                self.go("paused")
        elif cmd == "clear":
            self.stop_motor()
            self.clear()

    # --- motor
    def stop_motor(self):
        self.v = 0.0
        self.hw.run(0.0)
        self.hw.reels(False)

    def start(self):
        if self.state in ("running", "ejecting"):
            return
        if not self.ready:
            return self.fail("sensor_blocked", "A sensor is blocked. Remove the tape and press Clear.")
        if self.hw.volts() < MIN_VOLT:
            return self.fail("no_12v", "The 12 V supply is missing. Plug it in and start again.")
        self.mm0 = self.hw.mm()
        self.jam.edge(self.mm0)
        self.hw.reels(self.reel)
        self.go("running")

    def clear(self):
        """Forget the tape and take the empty slots as the new reference."""
        self.c.reset()
        self.pocket = None
        a, b = self.hw.raw_a(), self.hw.raw_b()
        self.ready = a < BLOCKED and b < BLOCKED
        self.sa.calibrate(a)
        self.sb.calibrate(b)
        self.stop_after = None
        self.go("idle", blocked=not self.ready)

    def ramp(self, want, dt):
        step = ACCEL * dt / 1000
        self.v = min(want, self.v + step) if want > self.v else max(want, self.v - step)
        if self.hw.run(self.v) is False:
            self.fail("driver", "The motor driver does not answer. Check the 12 V supply and U7.")

    # --- called about once a millisecond
    def tick(self):
        t = self.hw.ms()
        dt, self.t = t - self.t, t
        for m in self.hw.messages():
            self.handle(m)
        if self.hw.button():
            if self.state in ("running", "ejecting"):
                self.stop_motor()
                self.go("paused")
            else:
                self.start()
        moving = self.state in ("running", "ejecting")
        if moving and self.seen is not None and t - self.seen > LAPTOP_TIMEOUT:
            return self.fail("laptop_gone", "The laptop stopped answering, so the motor was stopped.")
        ra, rb = self.hw.raw_a(), self.hw.raw_b()
        if self.state == "idle" and not self.ready:
            if ra < BLOCKED and rb < BLOCKED:
                self.clear()
            return
        c = self.c
        if c.in_a and not c.in_b:
            self.sb.learn(self.sa)
        mm = self.hw.mm() if self.v > 0 else None
        if not c.done:
            c.feed(t, self.sa.feed(ra), self.sb.feed(rb), mm)
        if self.state == "idle" and c.present:
            self.go("feeding")
        elif self.state == "feeding" and not c.in_a:
            self.go("idle", blocked=False)
        far = c.position(mm)
        if self.use_pocket and c.in_a and not c.gone_a:
            if self.pocket is None:
                self.pocket = PocketCheck(self.pitch)
            if far > SPACING:
                self.pocket.feed(far, self.hw.raw_pocket())
        if self.state == "feeding" and far > A_TO_WHEEL - GRAB and not c.gone_a:
            self.start()
        if self.state == "running":
            self.run_step(mm, far, dt)
        elif self.state == "ejecting":
            left = self.eject_to - self.hw.mm()
            if left <= 0:
                self.stop_motor()
                self.clear()
            else:
                self.ramp(min(FAST, max(SLOW, (2 * ACCEL * left) ** 0.5)), dt)
        if c.done and self.state in ("feeding", "running"):
            self.finish()
        if t - self.t_prog > 100 and (c.present or moving):
            self.t_prog = t
            self.say("prog", length_mm=round(far, 1), parts=int(far / self.pitch), speed=round(self.v, 1))

    def run_step(self, mm, far, dt):
        c = self.c
        now = self.hw.mm()
        if c.edges != self.edges:
            self.edges = c.edges
            self.jam.edge(now)
        elif c.present and self.jam.jammed(now):
            return self.fail("jam", "The tape stopped moving but the motor did not. Check for a jam or torn holes.")
        elif not c.in_a and now - self.mm0 > 200:
            return self.fail("no_tape", "No tape reached the sensors.")
        want = FAST if now - self.mm0 > 25 else SLOW        # let the teeth find the holes first
        if self.stop_after:
            left = self.stop_after * self.pitch - (far - A_TO_WHEEL)
            if left <= 0.05:
                n, self.stop_after = self.stop_after, None
                self.stop_motor()
                self.go("paused", parts_out=n)
                return
            want = min(want, max(4.0, (2 * ACCEL * 0.6 * left) ** 0.5))
        self.ramp(want, dt)

    def finish(self):
        r = self.c.result(self.pitch)
        if self.pocket:
            self.pocket.finish()
            r["empty_pockets"] = self.pocket.empties()
            if self.pocket.pitch_ok(r["length_mm"] or 0) is False:
                r["flags"].append("pitch_looks_wrong")
        r["pitch"] = self.pitch
        self.say("result", **r)
        if self.state == "running":
            self.eject_to = self.hw.mm() + EJECT
            self.go("ejecting")
        else:
            self.clear()
