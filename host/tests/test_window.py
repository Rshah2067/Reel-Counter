"""Drives the real window with the simulated machine. Needs a display. SHOTS=folder saves screenshots."""
import os, subprocess, sys, tempfile, time, tkinter as tk, unittest
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."), os.path.dirname(os.path.abspath(__file__))]
import app
from test_logic import DK, MO, res
SHOTS = os.environ.get("SHOTS")


class Window(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); app.link.ports = lambda: []
        self.root = tk.Tk(); self.a = app.App(self.root, folder=self.t.name); self.root.geometry("+0+0"); self.pump(.2)

    def tearDown(self):
        if not self.a.closed: self.a.quit()
        self.t.cleanup()

    def pump(self, s, until=None):
        t = time.monotonic() + s
        while time.monotonic() < t:
            self.root.update(); time.sleep(.005)
            if until and until(): return True
        return until is None

    def shot(self, name):
        self.pump(.15)
        if SHOTS: subprocess.run(["scrot", "-o", os.path.join(SHOTS, name + ".png")], check=True)

    def msg(self, part, level=None):
        self.assertIn(part, self.a.msg[0])
        if level is not None: self.assertEqual(self.a.msg[1], level)

    def fill(self):
        a = self.a
        for mpn, maker, vpn, q, pitch, strips in (
            ("GRM188R71H104KA93D", "Murata Electronics", "490-1519-1-ND", 250, 4, [400, 601]), ("RC0603FR-0710KL", "YAGEO", "311-10.0KHRCT-ND", 100, 4, [400]),
            ("TPS62840DLCR", "Texas Instruments", "296-53445-1-ND", 10, 8, [96]), ("LONGEST-PART-NUMBER-ABCDEFG-1234567890-TR7-X", "A Manufacturer With A Long Name Inc.", "9999-LONGEST-PART-1-ND", 5, 4, []),
            ("ABM8-272-T3", "Abracon LLC", "535-ABM8-272-T3CT-ND", 20, None, [80])):
            k, _ = a.store.scanned(dict(mpn=mpn, maker=maker, vendor="DigiKey", vendor_pn=vpn, qty=q, order="1", lot="", date_code="", code=mpn))
            if pitch: a.store.set_pitch(k, float(pitch))
            for mm in strips: a.store.add(k, res(mm))
        for i in range(25):
            k = a.store.part(f"RC0603FR-07{i + 10}K{i % 9 + 1}L"); a.store.set_pitch(k, 4.0); a.store.add(k, res(4 * (i * 7 % 90 + 3), flags=["check_ends"] if i == 3 else []))
        a.refresh()

    def theme(self, t): self.a.v_theme.set(t); self.a.set_theme()

    def test_looks(self):
        self.shot("empty-light"); self.theme("dark"); self.shot("empty-dark")
        self.fill(); a = self.a; a.choose("GRM188R71H104KA93D"); a.tree.item("GRM188R71H104KA93D", open=True)
        self.shot("full-dark"); self.theme("light"); self.shot("full-light")
        a.start(); self.msg("not connected", "error"); self.shot("error-light")
        self.root.geometry("660x420"); self.shot("narrow-light"); self.theme("dark"); self.shot("narrow-dark")
        a.export("catalogue"); self.pump(.2); self.shot("files-dark"); a.dialog.destroy()

    def test_bag_strip_count(self):
        a = self.a; a.start_demo(); self.assertTrue(self.pump(3, lambda: a.connected))
        a.v_scan.set(DK.replace("Q100", "Q24")); a.e_scan.event_generate("<Return>"); self.pump(.1)
        self.msg("Enter the part pitch", "warn"); self.assertEqual(str(self.root.focus_get()), str(a.e_pitch))
        a.v_pitch.set("banana"); a.pitch_entered(); self.msg("must be", "error"); a.v_pitch.set("4"); a.pitch_entered(); self.msg("saved")
        a.demo_strip(); self.assertTrue(self.pump(10, lambda: a.live and a.state == "running")); self.shot("counting")
        a.take_code(MO); self.msg("strip is in the machine", "warn")
        self.assertTrue(self.pump(20, lambda: a.state == "idle" and a.store.strips)); self.msg("24 parts", "ok"); self.assertEqual(a.big["diff"].cget("text"), "matches")
        self.shot("counted"); self.assertEqual(os.listdir(self.t.name), [])                 # simulated counts are not saved
        a.stop_link(); self.assertEqual(a.store.parts, {})

    def test_jam_is_shown(self):
        a = self.a; a.start_demo(); self.pump(3, lambda: a.connected); a.demo_strip(); self.pump(12, lambda: a.state == "running"); self.pump(.3); a.link.jam(True)
        self.assertTrue(self.pump(6, lambda: a.state == "error")); self.msg("jam", "error"); self.assertEqual(a.store.strips, []); self.shot("jam")

    def test_scanner_keys(self):
        a = self.a; a.focus_scan()
        for ch in "\x1d", "\x1e", "\x04":
            class Ev: char = ch
            a.scan_key(Ev)
        self.assertEqual(a.v_scan.get(), "␝␞␄")

    def test_strip_without_a_part(self):
        a = self.a; a.result(res(100)); a.refresh(); self.msg("unknown", "warn"); self.assertEqual(a.tree.set(app.NONE, "count"), "unknown")
        a.take_code("ABC-1"); a.v_pitch.set("4"); a.pitch_entered(); a.tree.selection_set(app.NONE); a.move(); self.assertEqual(a.store.count("ABC1"), (25, "counted"))

    def test_recount_delete(self):
        a = self.a; self.fill()
        a.tree.selection_set("TPS62840DLCR"); a.recount(); a.dialog.go(); self.assertEqual(a.store.count("TPS62840DLCR"), (None, "none"))
        a.tree.selection_set("TPS62840DLCR"); a.delete(); a.dialog.go(); self.assertNotIn("TPS62840DLCR", a.store.parts)

    def test_picture_and_export(self):
        import zxingcpp; from PIL import Image
        a = self.a; p = os.path.join(self.t.name, "bag.png")
        Image.fromarray(zxingcpp.write_barcode(zxingcpp.BarcodeFormat.DataMatrix, DK, width=300, height=300)).save(p)
        a.from_picture(); self.pump(.2); a.dialog.v.set("/nowhere.png"); a.dialog.go(); self.assertIn("no such file", a.dialog.err.cget("text"))
        a.dialog.v.set(p); a.dialog.go(); self.assertEqual(a.cur, "CC0603KRX7R9BB104")
        a.export("catalogue"); self.pump(.2); out = os.path.join(self.t.name, "x.csv"); a.dialog.v.set(out); a.dialog.go(); self.assertIn("311-1344-1-ND", open(out).read())

    def test_damaged_catalogue_is_not_overwritten(self):
        p = os.path.join(self.t.name, "catalogue.json"); open(p, "w").write("{broken"); self.a.quit()
        self.root = tk.Tk(); self.a = app.App(self.root, folder=self.t.name); self.msg("could not be read", "error"); self.a.take_code("X"); self.assertEqual(open(p).read(), "{broken")


if __name__ == "__main__":
    unittest.main(warnings="ignore")
