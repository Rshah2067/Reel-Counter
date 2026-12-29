"""Reel counter board: RP2354A, MicroPython. Copy main.py, reelmachine.py, counter.py and tmc.py to the board."""
import json, select, sys, time
from machine import ADC, PWM, Pin, UART     # MicroPython's own module
import rp2
import tmc
from reelmachine import Machine

STEPS_PER_MM = 200 * 16 / 80        # one sprocket turn pulls 80 mm of tape
CHUNK_MS = 5
PIO_HZ = 2_000_000
DIR_PIN = 13


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_RIGHT, fifo_join=rp2.PIO.JOIN_TX)
def pulses():
    pull(block).side(0)             # one word: steps - 1 in the low half, delay in the high half
    out(x, 16).side(0)
    mov(isr, osr).side(0)
    label("step")
    mov(y, isr).side(1)[7]          # 4 us high
    label("wait")
    jmp(y_dec, "wait").side(0)
    jmp(x_dec, "step").side(0)


class Stepper:
    """Feeds the pulse generator with short bursts, so steps stay even while Python does other things."""

    def __init__(self):
        self.dir = Pin(DIR_PIN, Pin.OUT, value=0)
        self.en = Pin(14, Pin.OUT, value=1)             # high: driver off
        self.sm = rp2.StateMachine(0, pulses, freq=PIO_HZ, sideset_base=Pin(23))
        self.sm.active(1)
        self.speed = 0.0
        self.sent = []                                  # bursts not finished yet: (steps, ms)
        self.done = 0                                   # steps finished
        self.t0 = time.ticks_ms()
        self.idle_since = time.ticks_ms()

    def run(self, mm_s):
        self.speed = mm_s
        if mm_s > 0:
            self.en.value(0)
        self.service()

    def service(self):
        now = time.ticks_ms()
        waiting = self.sm.tx_fifo()
        while len(self.sent) > waiting + 1:             # one is being stepped, the rest wait
            self.done += self.sent.pop(0)[0]
            self.t0 = now
        if len(self.sent) == 1 and waiting == 0 and time.ticks_diff(now, self.t0) > self.sent[0][1]:
            self.done += self.sent.pop(0)[0]
        if self.speed > 0.5:
            rate = self.speed * STEPS_PER_MM
            while len(self.sent) < 3:
                n = max(1, int(rate * CHUNK_MS / 1000))
                delay = max(1, int(PIO_HZ / rate) - 11)
                if delay > 65535:
                    delay = 65535
                if not self.sent:
                    self.t0 = now
                self.sm.put((n - 1) | delay << 16)
                self.sent.append((n, n * 1000 / rate))
            self.idle_since = now
        elif time.ticks_diff(now, self.idle_since) > 30000:
            self.en.value(1)                            # let the wheel turn freely when nobody uses it

    def mm(self):
        s = self.done
        if self.sent:
            n, ms = self.sent[0]
            s += n * min(1, time.ticks_diff(time.ticks_ms(), self.t0) / ms)
        return s / STEPS_PER_MM


class Board:
    def __init__(self):
        self.a, self.b, self.p, self.vm = ADC(26), ADC(27), ADC(28), ADC(29)
        self.btn = Pin(15, Pin.IN, Pin.PULL_UP)
        self.led = Pin(25, Pin.OUT, value=0)
        self.step = Stepper()
        self.m = [PWM(Pin(g), freq=20000, duty_u16=0) for g in (19, 20, 21, 22)]
        self.uart = UART(0, 115200, tx=Pin(16), rx=Pin(17))
        self.scan = UART(1, 9600, tx=Pin(8), rx=Pin(9), rxbuf=512)      # optional bag scanner on J7
        self.code = b""
        self.code_t = 0
        self.poll = select.poll()
        self.poll.register(sys.stdin, select.POLLIN)
        self.line = ""
        self.btn_t = None
        self.t_volts = None
        self.driver_ok = False

    def ms(self):
        return time.ticks_ms()

    def raw_a(self):
        return self.a.read_u16()

    def raw_b(self):
        return self.b.read_u16()

    def raw_pocket(self):
        return self.p.read_u16()

    def volts(self):
        # divider 100k / 10k, and the ADC input itself loads it by about 8 %
        return self.vm.read_u16() * 3.3 / 65535 * 11 * 1.09

    def mm(self):
        return self.step.mm()

    def run(self, v):
        if v > 0 and not self.driver_ok:                # the driver only answers when 12 V is there
            self.driver_ok = tmc.setup(self.uart, time.sleep_ms)
            if not self.driver_ok:
                return False
        self.step.run(v)

    def reels(self, on):
        """Optional reel motors: take-up pulls through its clutch, supply is held still."""
        self.m[0].duty_u16(65535 if on else 0)
        self.m[1].duty_u16(65535 if on else 0)
        self.m[2].duty_u16(45000 if on else 0)
        self.m[3].duty_u16(0)

    def button(self):
        down = not self.btn.value()
        now = time.ticks_ms()
        if not down:
            self.btn_t = None
            return False
        if self.btn_t is None:
            self.btn_t = (now, False)
        t, told = self.btn_t
        if not told and time.ticks_diff(now, t) > 30:
            self.btn_t = (t, True)
            return True
        return False

    def send(self, m):
        print(json.dumps(m))

    def messages(self):
        out = []
        while self.poll.poll(0):
            ch = sys.stdin.read(1)
            if ch == "\n":
                try:
                    m = json.loads(self.line)
                    if isinstance(m, dict):
                        out.append(m)
                except ValueError:
                    pass
                self.line = ""
            elif len(self.line) < 300:
                self.line += ch
        return out


    def scanned(self):
        """Pass a bag code from the scanner on J7 to the laptop. It ends with a line end or a pause."""
        n = self.scan.any()
        if n:
            self.code = (self.code + self.scan.read(n))[-400:]
            self.code_t = time.ticks_ms()
        elif self.code and (self.code[-1:] in b"\r\n" or time.ticks_diff(time.ticks_ms(), self.code_t) > 100):
            text = "".join(chr(c) for c in self.code if c < 128).strip("\r\n")
            self.code = b""
            if text:
                self.send({"type": "scan", "code": text})


def main():
    hw = Board()
    m = Machine(hw)
    m.clear()
    n = 0
    while True:
        t = time.ticks_us()
        hw.step.service()
        m.tick()
        n += 1
        if n % 50 == 0:
            hw.scanned()
            fast = m.state in ("running", "ejecting")
            hw.led.value(1 if m.state == "error" else (n // (100 if fast else 1000)) & 1)
            if hw.volts() < 6:
                hw.driver_ok = False                    # it forgets its settings without 12 V
        while time.ticks_diff(time.ticks_us(), t) < 1000:
            pass


main()
