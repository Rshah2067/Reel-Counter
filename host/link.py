"""Connection to the board, or to the simulated machine. Messages arrive in .events as dicts."""
import json, os, queue, random, sys, threading, time

PICO_VID = 0x2E8A       # Raspberry Pi, used by MicroPython on the board


def ports():
    """[(device, description, looks like the board)]"""
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    return [(p.device, p.description or "", p.vid == PICO_VID) for p in list_ports.comports()]


class Link:
    demo = False

    def __init__(self):
        self.events, self.alive = queue.Queue(), True
        self.thread = threading.Thread(target=self._guard, daemon=True)

    def _guard(self):
        try:
            self.loop()
        except Exception as e:
            self.events.put({"type": "link", "up": False, "text": str(e)})
        self.alive = False

    def close(self):
        self.alive = False
        self.thread.join(1)


class SerialLink(Link):
    def __init__(self, port, opener=None):
        super().__init__()
        self.port, self.lock = port, threading.Lock()
        if opener is None:
            try:
                import serial
            except ImportError:
                raise OSError("pyserial is not installed. Run: pip install -r host/requirements.txt") from None
            opener = lambda: serial.Serial(port, 115200, timeout=.1, write_timeout=1)
        self.dev = opener()
        self.thread.start()

    def send(self, **m):
        try:
            with self.lock:
                self.dev.write((json.dumps(m) + "\n").encode())
        except Exception as e:
            self.events.put({"type": "link", "up": False, "text": f"Connection lost: {e}"})
            self.alive = False

    def loop(self):
        buf, last, opened, heard = b"", 0, time.monotonic(), False
        self.send(cmd="hello")
        try:
            while self.alive:
                now = time.monotonic()
                if now - last > 1:                      # the board stops the motor after 3 s of silence
                    last = now
                    self.send(cmd="ping" if heard else "hello")
                if not heard and now - opened > 5:
                    raise OSError(f"{self.port} opened, but the board does not answer. Are the firmware files on it?")
                buf += self.dev.read(256)
                *lines, buf = buf.split(b"\n")
                for l in lines:
                    try:
                        m = json.loads(l)
                    except ValueError:
                        continue                        # start-up text or a half line
                    if isinstance(m, dict) and "type" in m:
                        if m["type"] == "hello" and not heard:
                            heard = True
                            self.events.put({"type": "link", "up": True, "text": self.port})
                        self.events.put(m)
        finally:
            self.dev.close()


class DemoLink(Link):
    """The real counting program driven by simulated tape."""
    demo = True

    def __init__(self, speed=1.0):
        super().__init__()
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware")
        if d not in sys.path:
            sys.path.append(d)
        from simmachine import Demo
        self.d, self.speed, self.inbox = Demo(), speed, queue.Queue()
        self.thread.start()

    def send(self, **m): self.inbox.put(m)

    def feed(self, parts, pitch):
        """Lay a strip in the guide. Returns False when one is still there."""
        if self.d.hw.tape:
            return False
        self.inbox.put({"feed": (parts, pitch, random.randrange(1 << 30))})
        return True

    def jam(self, on): self.inbox.put({"jam": on})

    def loop(self):
        self.events.put({"type": "link", "up": True, "text": "simulated machine"})
        self.send(cmd="hello")
        t0, n = time.monotonic(), 0
        while self.alive:
            while not self.inbox.empty():
                m = self.inbox.get()
                if "feed" in m:
                    self.d.hw.stuck = False
                    self.d.load(m["feed"][0], m["feed"][1])
                elif "jam" in m:
                    self.d.hw.stuck = m["jam"]
                else:
                    if m.get("cmd") == "clear":
                        self.d.hw.tape = None           # the person takes the tape out
                    self.d.send(**m)
            want = int((time.monotonic() - t0) * 1000 * self.speed)
            step = min(want - n, 200)
            if want - n > 1000:                         # a slow computer: run slower, do not jump
                n = want - step
            self.d.run(step)
            n += step
            for m in self.d.take():
                self.events.put(m)
            time.sleep(.01)
