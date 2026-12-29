import os, stat, subprocess, sys, tempfile, time, unittest
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")]
import bagcode, link
from store import Store, key
G, R, E = "\x1d", "\x1e", "\x04"
DK = f"[)>{R}06{G}PCC0603KRX7R9BB104{G}1PCC0603KRX7R9BB104{G}30P311-1344-1-ND{G}K{G}1K80012345{G}10K90012345{G}11K1{G}4LTW{G}Q100{G}11ZPICK{G}12Z2073344{G}13Z999{G}20Z0000{R}{E}"
MO = f">[)>06{G}K12345678{G}14K003{G}1PGRM188R71H104KA93D{G}Q250{G}11K055555{G}4LJP{G}1VMurata"
res = lambda mm, pitch=4.0, **k: dict(dict(type="result", length_mm=mm, cut_mm=0, pitch=pitch, flags=[]), **k)


class Bag(unittest.TestCase):
    def test_digikey(self):
        b = bagcode.parse(DK)
        self.assertEqual((b["mpn"], b["qty"], b["vendor"], b["vendor_pn"], b["order"]), ("CC0603KRX7R9BB104", 100, "DigiKey", "311-1344-1-ND", "80012345"))

    def test_mouser(self):
        b = bagcode.parse(MO)
        self.assertEqual((b["mpn"], b["qty"], b["vendor"], b["maker"]), ("GRM188R71H104KA93D", 250, "Mouser", "Murata"))

    def test_separators_as_typed_by_a_scanner(self):
        self.assertEqual(bagcode.parse(DK.replace(G, "␝").replace(R, "␞").replace(E, "␄"))["mpn"], "CC0603KRX7R9BB104")

    def test_refuses_to_guess(self):
        for bad in (DK.replace(G, ""), "RC0603FR-0710KL", f"[)>{R}06{G}Q5{R}{E}", f"[)>{R}05{G}1PX{R}{E}"):
            self.assertRaises(bagcode.BadCode, bagcode.parse, bad)
        self.assertIsNone(bagcode.parse(DK.replace("Q100", "Q"))["qty"])

    def test_pictures(self):
        import random, zxingcpp
        from PIL import Image, ImageFilter
        for text in (DK, MO):
            im = Image.fromarray(zxingcpp.write_barcode(zxingcpp.BarcodeFormat.DataMatrix, text, width=300, height=300)).convert("L")
            photo = Image.new("L", (1200, 900), 150)
            photo.paste(im.rotate(17, expand=True, fillcolor=255), (380, 200))
            photo = photo.filter(ImageFilter.GaussianBlur(1.2))
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "bag.jpg"); photo.convert("RGB").save(p, quality=70)
                self.assertEqual(bagcode.parse(bagcode.decode_file(p))["mpn"], bagcode.parse(text)["mpn"])
                Image.new("RGB", (300, 300), "white").save(p); self.assertRaises(bagcode.BadCode, bagcode.decode_file, p)
                open(p, "w").write("no picture"); self.assertRaises(bagcode.BadCode, bagcode.decode_file, p)


class Counts(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = self.t.name; self.s = Store(self.d)

    def tearDown(self): self.t.cleanup()

    def test_strips_add_up_and_survive_a_restart(self):
        k, new = self.s.scanned(bagcode.parse(DK)); self.assertTrue(new)
        self.assertFalse(self.s.scanned(bagcode.parse(DK))[1]); self.assertEqual(self.s.bag_qty(k), 100)
        self.assertEqual(self.s.count(k), (None, "none"))
        self.s.add(k, res(240)); self.assertEqual(self.s.count(k), (None, "unknown"))      # pitch not known yet
        self.s.set_pitch(k, 4.0); self.s.add(k, res(160.3)); self.s.add(None, res(100))
        s = Store(self.d); self.assertEqual(s.count(k), (100, "counted")); self.assertEqual(s.count(None), (None, "unknown"))
        rows = open(os.path.join(self.d, "catalogue.csv")).read().splitlines()
        self.assertEqual(rows[1].split(",")[:9], ["CC0603KRX7R9BB104", "", "DigiKey", "311-1344-1-ND", "100", "100", "4.0", "2", "counted"])
        s.recount(k); self.assertEqual(s.count(k), (None, "none")); self.assertIn("yes", open(os.path.join(self.d, "counts.csv")).read())

    def test_unknown_is_never_zero(self):
        k = self.s.part("X-1"); self.s.set_pitch(k, 4.0)
        self.s.add(k, res(40)); self.s.add(k, res(3, flags=["too_short"]))
        self.assertEqual(self.s.count(k), (None, "unknown"))

    def test_empty_pockets_and_pitch_change(self):
        k = self.s.part("X-1"); self.s.set_pitch(k, 4.0); self.s.add(k, res(80, empty_pockets=2)); self.assertEqual(self.s.count(k)[0], 18)
        self.s.set_pitch(k, 8.0); self.assertEqual(self.s.count(k)[0], 8)

    def test_2mm_cut_allowance(self):
        k = self.s.part("Y"); self.s.set_pitch(k, 2.0); self.s.add(k, res(360, pitch=2.0, cut_mm=1.0)); self.assertEqual(self.s.count(k)[0], 180)
        self.s.set_pitch(k, 4.0); self.assertEqual(self.s.strips[0]["length_mm"], 359)

    def test_same_part_written_differently(self):
        self.assertEqual(self.s.part("rc0603fr-0710kl"), self.s.part("RC0603FR 0710KL"))


class FakeBoard:
    """A serial port with the simulated machine behind it."""

    def __init__(self, silent=False):
        from simmachine import Demo
        self.d, self.out, self.inp, self.silent, self.dead = Demo(), b"MicroPython v1.26\r\nhalf {\n", b"", silent, False

    def write(self, b):
        import json
        if self.dead: raise OSError("device gone")
        self.inp += b
        *ls, self.inp = self.inp.split(b"\n")
        for l in ls:
            if not self.silent: self.d.send(**json.loads(l))

    def read(self, n):
        import json
        if self.dead: raise OSError("device gone")
        self.d.run(6, ping=False)          # about twice real time: the board gives up after 3 s without a ping
        if not self.silent: self.out += b"".join(json.dumps(m).encode() + b"\n" for m in self.d.take())
        time.sleep(.003); r, self.out = self.out[:n], self.out[n:]
        return r

    def close(self): self.closed = True


def wait(l, test, s=15):
    t, seen = time.monotonic() + s, []
    while time.monotonic() < t:
        try: seen.append(l.events.get(timeout=.2))
        except Exception: continue
        if test(seen[-1]): return seen[-1]
    raise AssertionError(seen[-5:])


class Wire(unittest.TestCase):
    @classmethod
    def setUpClass(cls): link.DemoLink().close()        # makes the firmware folder importable

    def test_count_over_serial(self):
        b = FakeBoard(); l = link.SerialLink("fake", lambda: b); wait(l, lambda m: m["type"] == "link" and m["up"])
        l.send(cmd="set", pitch=4.0); time.sleep(.05); b.d.load(30, 4)
        r = wait(l, lambda m: m["type"] == "result"); self.assertEqual(r["parts"], 30); l.close()

    def test_unplugged(self):
        b = FakeBoard(); l = link.SerialLink("fake", lambda: b); wait(l, lambda m: m["type"] == "link"); b.dead = True
        self.assertFalse(wait(l, lambda m: m["type"] == "link")["up"]); self.assertTrue(b.closed)

    def test_no_answer(self):
        l = link.SerialLink("fake", lambda: FakeBoard(silent=True)); m = wait(l, lambda m: m["type"] == "link"); self.assertIn("does not answer", m["text"])

    def test_simulated_machine(self):
        l = link.DemoLink(speed=8); l.send(cmd="set", pitch=8.0); wait(l, lambda m: m["type"] == "state"); time.sleep(.1); self.assertTrue(l.feed(20, 8.0))
        self.assertEqual(wait(l, lambda m: m["type"] == "result", 30)["parts"], 20); l.close()


if __name__ == "__main__":
    unittest.main(warnings="ignore")
