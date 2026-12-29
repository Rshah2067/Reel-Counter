#!/usr/bin/env python3
"""Reel counter laptop program. Run: python3 host/app.py [--demo]"""
import argparse, json, os, queue, random, sys, threading, tkinter as tk
from tkinter import ttk
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bagcode, link, theme
from store import Store, data_dir, stamp, strip_parts, write_atomic

FLAGS = {"missing_holes": "holes missed", "ends_unclear": "ends unclear", "too_short": "too short to measure", "check_ends": "check cut ends, may be 1 off",
         "pitch_looks_wrong": "pitch looks wrong"}
STATES = {"idle": "Ready. Feed a strip.", "feeding": "Strip seen. Keep pushing until the wheel takes it.", "running": "Counting…",
          "ejecting": "Pushing the strip out…", "paused": "Paused. Start goes on, Clear forgets the strip.", "error": "Stopped"}
COLS = [("count", "Counted", 105, "e"), ("bag", "In bag", 80, "e"), ("diff", "Difference", 110, "w"), ("strips", "Strips", 60, "e"), ("pitch", "Pitch mm", 70, "e"),
        ("maker", "Manufacturer", 140, "w"), ("vpn", "Distributor part number", 180, "w"), ("last", "Last counted", 145, "w"), ("note", "Notes", 230, "w")]
CTRL = {"\x1d": "␝", "\x1e": "␞", "\x04": "␄"}
NONE = "~none"          # table row for strips measured with no part chosen


class App:
    def __init__(self, root, demo=False, folder=None):
        self.root, self.folder = root, folder or data_dir()
        self.link = None
        self.connected = False
        self.cur = None                     # key of the part being counted
        self.state, self.live = None, None
        self.sort = ("", False)
        self.want_port = None
        self.closed = False
        self.found = queue.Queue()
        self.sf = os.path.join(self.folder, "settings.json")
        self.cfg = {"theme": "system", "pocket": False, "reel": False, "auto": True}
        try:
            with open(self.sf, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except (OSError, ValueError):
            pass
        self.store_error = None
        try:
            self.real = Store(self.folder)
        except (OSError, ValueError, KeyError) as e:
            self.store_error = f"Saved counts could not be read, so nothing will be saved. File: {os.path.join(self.folder, 'catalogue.json')} ({e})"
            self.real = Store(None)
        self.store = self.real
        self.f = theme.fonts(root)
        root.title("Reel counter")
        root.geometry("1180x640")
        root.minsize(640, 360)
        self.build()
        self.recolour()
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        if self.store_error:
            self.say(self.store_error, "error")
        if demo:
            self.start_demo()
        self.tick()
        self.look_for_board()

    # ------------------------------------------------------------ window
    def build(self):
        r = self.root
        self.menus = []
        bar = tk.Menu(r)
        r.config(menu=bar)
        self.menus.append(bar)

        def menu(name):
            m = tk.Menu(bar, tearoff=0)
            bar.add_cascade(label=name, menu=m)
            self.menus.append(m)
            return m
        self.v_theme = tk.StringVar(value=self.cfg["theme"])
        self.v_pocket, self.v_reel = tk.BooleanVar(value=self.cfg["pocket"]), tk.BooleanVar(value=self.cfg["reel"])
        self.v_auto = tk.BooleanVar(value=self.cfg["auto"])
        m = menu("File")
        m.add_command(label="Export catalogue as CSV…", command=lambda: self.export("catalogue"))
        m.add_command(label="Export every strip as CSV…", command=lambda: self.export("counts"))
        m.add_separator()
        m.add_command(label="Copy data folder path", command=lambda: self.copy(self.folder))
        m.add_command(label="Quit", accelerator="Ctrl+Q", command=self.quit)
        m = menu("Bag")
        m.add_command(label="Scan or type a bag", accelerator="F2", command=self.focus_scan)
        m.add_command(label="Read bag from picture…", accelerator="Ctrl+O", command=self.from_picture)
        m.add_command(label="Read bag with webcam…", command=self.from_camera)
        m = menu("Count")
        m.add_command(label="Start", accelerator="F5", command=self.start)
        m.add_command(label="Stop", accelerator="Esc", command=self.stop)
        m.add_command(label="Clear strip", accelerator="F8", command=self.clear)
        m.add_command(label="Stop after N parts…", command=self.stop_after)
        m.add_separator()
        m.add_command(label="Recount selected part…", command=self.recount)
        m.add_command(label="Move selected strips to current part", command=self.move)
        m.add_command(label="Delete selected…", accelerator="Del", command=self.delete)
        self.m_machine = m = menu("Machine")
        m.configure(postcommand=self.fill_ports)
        self.m_view = m = menu("View")
        for v, t in (("system", "Follow system colours"), ("light", "Light"), ("dark", "Dark")):
            m.add_radiobutton(label=t, value=v, variable=self.v_theme, command=self.set_theme)

        head = ttk.Frame(r, padding=(8, 6, 8, 4))
        head.pack(fill="x")
        nums = ttk.Frame(head)
        nums.pack(side="right", anchor="n")
        self.big = {}
        for i, (k, t) in enumerate((("count", "Counted"), ("bag", "In bag"), ("diff", "Difference"))):
            ttk.Label(nums, text=t, style="Muted.TLabel").grid(row=0, column=i, sticky="e", padx=(16, 0))
            self.big[k] = ttk.Label(nums, text="–", style="Big.TLabel")
            self.big[k].grid(row=1, column=i, sticky="e", padx=(16, 0))
        left = ttk.Frame(head)
        left.pack(side="left", fill="x", expand=True)
        row = ttk.Frame(left)
        row.pack(fill="x")
        ttk.Label(row, text="Bag or part").pack(side="left")
        self.v_scan = tk.StringVar()
        self.e_scan = ttk.Entry(row, textvariable=self.v_scan, font=self.f["mono"], width=16)
        self.e_scan.pack(side="left", fill="x", expand=True, padx=(4, 12))
        self.e_scan.bind("<Return>", lambda e: self.enter())
        self.e_scan.bind("<KP_Enter>", lambda e: self.enter())
        self.e_scan.bind("<Key>", self.scan_key)
        ttk.Label(row, text="Pitch mm").pack(side="left")
        self.v_pitch = tk.StringVar()
        self.e_pitch = ttk.Entry(row, textvariable=self.v_pitch, font=self.f["mono"], width=5, justify="right")
        self.e_pitch.pack(side="left", padx=4)
        for ev in ("<Return>", "<KP_Enter>", "<FocusOut>"):
            self.e_pitch.bind(ev, self.pitch_entered)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(6, 0))
        self.b_start = ttk.Button(row, text="Start", style="Main.TButton", command=self.start, width=7)
        self.b_stop = ttk.Button(row, text="Stop", command=self.stop, width=7)
        self.b_clear = ttk.Button(row, text="Clear", command=self.clear, width=7)
        self.b_demo = ttk.Button(row, text="Feed simulated strip", command=self.demo_strip)
        for b, tip in ((self.b_start, "F5"), (self.b_stop, "Esc"), (self.b_clear, "F8: forget the strip in the machine"), (self.b_demo, "Ctrl+D")):
            Tip(self, b, tip)
            b.pack(side="left", padx=(0, 4))
        self.l_part = ttk.Label(row, style="Mono.TLabel")
        self.l_part.pack(side="left", padx=8)
        Tip(self, self.l_part, lambda e: self.l_part.cget("text"))

        self.l_msg = ttk.Label(r, padding=(8, 2), anchor="w", justify="left")
        self.l_msg.pack(fill="x")
        self.l_msg.bind("<Configure>", lambda e: self.l_msg.configure(wraplength=max(200, e.width - 20)))
        ttk.Separator(r).pack(fill="x")

        stat = ttk.Frame(r, padding=(8, 2))
        stat.pack(side="bottom", fill="x")
        self.l_link = ttk.Label(stat, style="Muted.TLabel")
        self.l_link.pack(side="left")
        self.l_file = ttk.Label(stat, style="Muted.TLabel")
        self.l_file.pack(side="right")
        ttk.Separator(r).pack(side="bottom", fill="x")

        box = ttk.Frame(r)
        box.pack(fill="both", expand=True)
        self.tree = t = ttk.Treeview(box, columns=[c[0] for c in COLS], show="tree headings", selectmode="extended")
        t.heading("#0", text="Part number", anchor="w", command=lambda: self.sort_by(""))
        t.column("#0", width=250, minwidth=120, stretch=False)
        for k, name, w, a in COLS:
            t.heading(k, text=name, anchor=a, command=lambda k=k: self.sort_by(k))
            t.column(k, width=w, minwidth=40, anchor=a, stretch=k == "note")
        sy, sx = ttk.Scrollbar(box, command=t.yview), ttk.Scrollbar(box, orient="horizontal", command=t.xview)
        t.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        t.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.l_empty = ttk.Label(box, text="No parts yet.\n\nScan a bag's square code, or type a part number and press Enter.\nThen feed the strip.", justify="center", style="Empty.TLabel")
        t.bind("<Double-1>", self.choose_row)
        t.bind("<Return>", self.choose_row)
        t.bind("<Control-c>", lambda e: self.copy_rows())
        t.bind("<Delete>", lambda e: self.delete())
        Tip(self, t, self.cell_text)
        for k, fn in (("<F2>", self.focus_scan), ("<F5>", self.start), ("<Escape>", self.stop), ("<F8>", self.clear), ("<Control-o>", self.from_picture),
                      ("<Control-q>", self.quit), ("<Control-d>", self.demo_key)):
            r.bind(k, lambda e, fn=fn: (fn(), "break")[1])
        self.focus_scan()

    def recolour(self):
        t = self.cfg["theme"]
        self.dark = theme.system_dark() if t == "system" else t == "dark"
        c = self.c = theme.DARK if self.dark else theme.LIGHT
        theme.apply(self.root, c, self.f)
        ttk.Style(self.root).configure("Empty.TLabel", background=c["table"], foreground=c["muted"])
        for m in self.menus:
            m.configure(**theme.menu_colours(c, self.f))
        for n in ("warn", "error", "muted"):
            self.tree.tag_configure(n, foreground=c[n])
        self.tree.tag_configure("current", background=c["hover"])

    def set_theme(self):
        self.cfg["theme"] = self.v_theme.get()
        self.save_cfg()
        self.recolour()

    def save_cfg(self):
        try:
            write_atomic(self.sf, json.dumps(self.cfg))
        except OSError as e:
            self.say(f"Settings were not saved: {e}", "error")

    def say(self, text, level=""):
        mark = {"error": "✕ ", "warn": "! ", "ok": "✓ "}.get(level, "")
        self.msg = (text, level)
        self.l_msg.configure(text=mark + text, style=(level + ".TLabel") if level else "TLabel")

    def saving(self, fn, *a):
        """Run something that writes the catalogue; show why when it cannot be written."""
        try:
            r = fn(*a)
            self.unsaved = False
            return r
        except OSError as e:
            self.unsaved = True
            self.say(f"NOT saved to disk: {e}", "error")

    unsaved = False

    # ------------------------------------------------------------ table
    def values(self, k):
        """Table cells of one part and its warning level."""
        s = self.store
        ss = s.of(None if k == NONE else k)
        n, st = s.count(None if k == NONE else k)
        flags = sorted({f for x in ss for f in x["flags"]})
        notes = [FLAGS.get(f, f) for f in flags]
        if k == NONE:
            return ["unknown", "–", "–", len(ss), "–", "", "", stamp(ss[-1]["time"]), "choose a part, then Count > Move selected strips"], "warn"
        p = s.parts[k]
        q = s.bag_qty(k)
        empties = sum(x["empty"] or 0 for x in ss)
        if empties:
            notes.append(f"{empties} empty pockets left out")
        if st == "unknown" and p["pitch"] is None:
            notes.insert(0, "enter the pitch")
        d = self.diff(n, q)
        return [{"none": "not counted", "unknown": "unknown", "counted": n}[st], "–" if not p["bags"] else "unknown" if q is None else q, d[0], len(ss), "?" if p["pitch"] is None else f"{p['pitch']:g}",
                p["maker"], p["vendor_pn"], stamp(max(x["time"] for x in ss)) if ss else "", ", ".join(notes)], "warn" if flags or st == "unknown" or d[1] == "warn" else ""

    @staticmethod
    def diff(n, q):
        if n is None or q is None:
            return "–", ""
        return ("matches", "ok") if n == q else (f"{q - n} short", "warn") if n < q else (f"{n - q} over", "warn")

    def refresh(self):
        t, s = self.tree, self.store
        opened = {i for i in t.get_children() if t.item(i, "open")}
        sel, y = t.selection(), t.yview()[0]
        t.delete(*t.get_children())
        rows = [(k, s.parts[k]["mpn"], *self.values(k)) for k in s.parts]
        col, rev = self.sort
        i = [c[0] for c in COLS].index(col) if col else None

        def order(r):
            v = r[1].lower() if i is None else r[2][i]
            return (isinstance(v, str), v if isinstance(v, str) else float(v))
        rows.sort(key=order, reverse=rev)
        if s.of(None):
            rows.insert(0, (NONE, "(no part chosen)", *self.values(NONE)))
        for k, name, vals, level in rows:
            t.insert("", "end", iid=k, text=name, values=vals, open=k in opened, tags=[x for x in (level, "current" if k == self.cur else "") if x])
            p = None if k == NONE else s.parts[k]["pitch"]
            for n, x in enumerate(s.of(None if k == NONE else k, old=True), 1):
                c = strip_parts(x, p)
                note = ", ".join([FLAGS.get(f, f) for f in x["flags"]] + (["replaced by recount"] if x["old"] else [])
                                 + ([f"{x['length_mm']:g} mm long"] if x["length_mm"] is not None else []))
                t.insert(k, "end", iid=f"#{x['id']}", text=f"Strip {n}", values=["unknown" if c is None else c, "", "", "", "", "", "", stamp(x["time"]), note],
                         tags=["muted" if x["old"] else "warn" if x["flags"] else ""])
        t.selection_set([i for i in sel if t.exists(i)])
        t.yview_moveto(y)
        for c in ("", *[c[0] for c in COLS]):
            name = "Part number" if not c else next(x[1] for x in COLS if x[0] == c)
            t.heading(c or "#0", text=name + ((" ▼" if rev else " ▲") if c == col else ""))
        if rows:
            self.l_empty.place_forget()
        else:
            self.l_empty.place(relx=.5, rely=.45, anchor="center")
        self.show_current()

    def show_current(self):
        s = self.store
        b = self.big
        if self.cur is None:
            self.l_part.configure(text="No part chosen", style="Muted.TLabel")
            n, st, q = None, "none", None
        else:
            p = s.parts[self.cur]
            self.l_part.configure(text=p["mpn"], style="Mono.TLabel")
            (n, st), q = s.count(self.cur), s.bag_qty(self.cur)
        known = self.cur is not None and s.parts[self.cur]["pitch"] is not None
        if self.live is not None and self.state in ("feeding", "running", "paused", "error"):
            txt = f"{(n or 0) + self.live}…" if known and st != "unknown" else "?…"
            b["count"].configure(text=txt, style="Big.TLabel")
            b["diff"].configure(text="–", style="Big.TLabel")
        else:
            b["count"].configure(text={"none": "–", "unknown": "unknown", "counted": str(n)}[st], style="warn.Big.TLabel" if st == "unknown" else "Big.TLabel")
            t, l = self.diff(n, q)
            b["diff"].configure(text=t, style=(l + "." if l else "") + "Big.TLabel")
        b["bag"].configure(text="–" if self.cur is None or not s.parts[self.cur]["bags"] else "unknown" if q is None else str(q))
        demo = bool(self.link and self.link.demo)
        busy = self.state in ("running", "ejecting")
        for w, on in ((self.b_start, self.connected and not busy), (self.b_stop, self.connected and busy or self.state == "feeding"), (self.b_clear, self.connected)):
            w.state(["!disabled" if on else "disabled"])
        if demo and not self.b_demo.winfo_manager():
            self.b_demo.pack(side="left", padx=(0, 4), after=self.b_clear)
        elif not demo:
            self.b_demo.pack_forget()
        self.root.title("Reel counter" + (" – SIMULATED MACHINE" if demo else ""))
        self.l_file.configure(text="SIMULATED: nothing is saved" if demo else "NOT SAVED" if self.unsaved or self.store_error else os.path.join(self.folder, "catalogue.csv"),
                              style="warn.TLabel" if demo else "error.TLabel" if self.unsaved or self.store_error else "Muted.TLabel")
        self.l_link.configure(text=self.link_text(), style="Muted.TLabel" if self.connected and not demo else "warn.TLabel")

    def link_text(self):
        if self.link and self.link.demo:
            return "! Simulated machine, counts are not real"
        if self.connected:
            return f"✓ Board on {self.link.port}"
        return f"Connecting to {self.link.port}…" if self.link else "✕ Board not connected"

    def sort_by(self, c):
        self.sort = (c, not self.sort[1] if self.sort[0] == c else False)
        self.refresh()

    def cell_text(self, e):
        t = self.tree
        i, c = t.identify_row(e.y), t.identify_column(e.x)
        if not i:
            return ""
        return t.item(i, "text") if c == "#0" else str(t.set(i, c))

    def copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def copy_rows(self):
        t = self.tree
        self.copy("\n".join("\t".join(map(str, (t.item(i, "text"), *t.item(i, "values")))) for i in t.selection()))

    def picked(self):
        """Selected part keys and strip numbers."""
        s = self.tree.selection()
        return [i for i in s if i in self.store.parts], [int(i[1:]) for i in s if i.startswith("#")]

    def choose_row(self, e=None):
        if e is not None and e.type == tk.EventType.ButtonPress and (self.tree.identify_region(e.x, e.y) == "heading" or not self.tree.identify_row(e.y)):
            return
        k = self.tree.focus()
        if k.startswith("#"):
            k = self.tree.parent(k)
        if k in self.store.parts:
            self.choose(k)
            return "break"

    # ------------------------------------------------------------ part
    def focus_scan(self):
        self.e_scan.focus_set()
        self.e_scan.select_range(0, "end")

    def scan_key(self, e):
        if e.char in CTRL:                  # a scanner types the separators as Ctrl keys
            self.e_scan.insert("insert", CTRL[e.char])
            return "break"

    def enter(self):
        text = self.v_scan.get().strip()
        if text:
            self.take_code(text)

    def busy(self):
        if self.state in ("feeding", "running", "ejecting", "paused"):
            self.say("A strip is in the machine. Finish or clear it before changing the part.", "warn")
            return True

    def take_code(self, text):
        """A bag code or a typed part number."""
        if self.busy():
            return
        try:
            if bagcode.is_bag_code(text):
                bag = bagcode.parse(text)
                k, new = self.saving(self.store.scanned, bag) or (bagcode_key(bag["mpn"]), True)
                q = "quantity unknown" if bag["qty"] is None else f"{bag['qty']} in the bag"
                note = f"{bag['vendor'] or 'Bag'}: {bag['mpn']}, {q}." + ("" if new else " This bag was scanned before, so it is not added again.")
            else:
                if len(text) > 60:
                    raise bagcode.BadCode("That is too long for a part number.")
                k = self.store.part(text)
                self.saving(self.store.save)
                note = f"{self.store.parts[k]['mpn']}."
        except ValueError as e:
            self.focus_scan()
            return self.say(str(e), "error")
        self.v_scan.set("")
        self.choose(k, note)

    def choose(self, k, note=""):
        if k != self.cur and self.busy():
            return
        self.cur = k
        p = self.store.parts[k]["pitch"]
        self.v_pitch.set("" if p is None else f"{p:g}")
        self.setup()
        self.refresh()
        if self.tree.exists(k):
            self.tree.see(k)
        if self.unsaved:
            return
        if p is None:
            self.say(f"{note} Enter the part pitch: the distance between parts on the tape, often 4 mm.".strip(), "warn")
            self.e_pitch.focus_set()
        else:
            self.say(f"{note} Feed the strip.".strip())
            self.focus_scan()

    def pitch_entered(self, e=None):
        t = self.v_pitch.get().strip().replace(",", ".")
        if self.cur is None:
            if t and e is not None and e.type != tk.EventType.FocusOut:
                self.say("Choose a part first: scan its bag or type its number.", "warn")
            return
        old = self.store.parts[self.cur]["pitch"]
        if t == ("" if old is None else f"{old:g}"):
            return
        try:
            p = float(t)
            if not 1 <= p <= 100:
                raise ValueError
            if abs(p / 2 - round(p / 2)) > 1e-6 and p != 1:
                raise ValueError
        except ValueError:
            return self.say("The pitch must be 1 mm or an even number up to 100, such as 2, 4, 8 or 12.", "error")
        self.saving(self.store.set_pitch, self.cur, p)
        self.setup()
        self.refresh()
        if not self.unsaved:
            self.say(f"Pitch {p:g} mm saved for {self.store.parts[self.cur]['mpn']}. Feed the strip.")
        self.focus_scan()

    # ------------------------------------------------------------ machine
    def send(self, **m):
        if self.link and self.connected:
            self.link.send(**m)
            return True
        self.say("The board is not connected. Plug in its USB cable, or use Machine > Simulated machine.", "error")

    def setup(self):
        if self.link and self.connected:
            p = self.store.parts[self.cur]["pitch"] if self.cur else None
            self.link.send(cmd="set", pitch=p or 4.0, pocket=self.v_pocket.get(), reel=self.v_reel.get())

    def start(self): self.send(cmd="start")

    def stop(self):
        if self.connected:
            self.send(cmd="stop")

    def clear(self):
        self.live = None
        if self.send(cmd="clear"):
            self.say("Strip forgotten. Take it out of the guide." if self.state not in ("idle", None) else STATES["idle"])

    def stop_after(self):
        def go(t):
            if not t.isdigit() or int(t) < 1:
                return "Enter a whole number, 1 or more."
            if self.store.parts.get(self.cur, {}).get("pitch") is None:
                return "Choose a part and enter its pitch first."
            if self.send(cmd="set", stop_after=int(t)):
                self.say(f"The next strip stops with {t} parts past the wheel.")
        Ask(self, "Stop after N parts", "Parts to let through:", "Stop after this many", go)

    def look_for_board(self):
        """Connect by itself while nothing is connected."""
        if self.closed:
            return
        if self.link is None and self.v_auto.get():
            p = [d for d, _, board in link.ports() if board]
            if len(p) == 1:
                self.connect(p[0])
        self.j_look = self.root.after(2000, self.look_for_board)

    def drop(self):
        if self.link:
            self.link.close()
        self.link, self.connected, self.state, self.live = None, False, None, None

    def connect(self, port):
        self.drop()
        self.use(self.real)
        try:
            self.link = link.SerialLink(port)
        except (OSError, ValueError) as e:
            self.say(f"Could not open {port}: {e}", "error")
        self.show_current()

    def use(self, store):
        if store is not self.store:
            self.store, self.cur = store, None
            self.v_pitch.set("")
            self.refresh()

    def start_demo(self):
        self.drop()
        self.use(Store(None))
        self.link = link.DemoLink()
        self.show_current()

    def stop_link(self):
        self.v_auto.set(False)
        self.drop()
        self.use(self.real)
        self.say("Disconnected.")
        self.show_current()

    def demo_key(self):
        if self.link and self.link.demo:
            self.demo_strip()

    def demo_strip(self):
        p = self.store.parts[self.cur]["pitch"] if self.cur else None
        q = self.store.bag_qty(self.cur) if self.cur else None
        pitch = p or 4.0
        n = q if q and q * pitch <= 1000 else random.randint(20, 60)
        if not self.link.feed(n, pitch):
            self.say("A simulated strip is already in the machine.", "warn")

    def fill_ports(self):
        m = self.m_machine
        m.delete(0, "end")
        found = link.ports()
        for d, name, board in found:
            m.add_command(label=f"Connect to {d}" + (f"  ({name})" if name and name != "n/a" else "") + ("  – looks like the board" if board else ""), command=lambda d=d: self.connect(d))
        if not found:
            m.add_command(label="No serial ports found", state="disabled")
        m.add_command(label="Simulated machine", command=self.start_demo)
        m.add_command(label="Disconnect", command=self.stop_link, state="normal" if self.link else "disabled")
        m.add_separator()
        m.add_checkbutton(label="Connect by itself", variable=self.v_auto, command=self.options)
        m.add_checkbutton(label="Pocket sensor fitted", variable=self.v_pocket, command=self.options)
        m.add_checkbutton(label="Reel motors fitted", variable=self.v_reel, command=self.options)

    def options(self):
        self.cfg.update(pocket=self.v_pocket.get(), reel=self.v_reel.get(), auto=self.v_auto.get())
        self.save_cfg()
        self.setup()

    def tick(self):
        if self.closed:
            return
        l = self.link
        try:
            while l and l is self.link:
                self.on(l.events.get_nowait())
        except queue.Empty:
            pass
        try:
            while True:
                self.found.get_nowait()()
        except queue.Empty:
            pass
        self.j_tick = self.root.after(40, self.tick)

    def on(self, m):
        t = m.get("type")
        if t == "link":
            if m["up"]:
                self.connected = True
                self.setup()
                self.say("Simulated machine. Press “Feed simulated strip” to try a count." if self.link.demo else "Board connected. Scan a bag.")
            else:
                self.drop()
                self.say(m["text"], "error")
        elif t == "hello" and m.get("version") != 1:
            self.say("The board's firmware is from another version of this program. Copy the firmware files again.", "warn")
        elif t in ("hello", "state"):
            old, self.state = self.state, m.get("state")
            if self.state in ("idle", "ejecting"):
                self.live = None
            if m.get("blocked"):
                self.say("A sensor is blocked. Remove the tape from the guide, then press Clear.", "warn")
            elif m.get("parts_out"):
                self.say(f"Stopped with {m['parts_out']} parts past the wheel. Cut there, or press Start to go on.", "ok")
            elif self.state in ("feeding", "running", "paused"):
                self.say(STATES[self.state])
        elif t == "prog":
            self.live = m.get("parts")
        elif t == "scan":
            self.take_code(m.get("code", ""))
        elif t == "err":
            self.live = None
            self.say(m.get("text", "The board reported an error."), "error")
        elif t == "result":
            self.live = None
            self.result(m)
        self.refresh() if t in ("result", "scan") else self.show_current()

    def result(self, m):
        s = self.saving(self.store.add, self.cur, m) or self.store.strips[-1]
        if self.unsaved:
            return
        n = strip_parts(s, self.store.parts[self.cur]["pitch"]) if self.cur else None
        notes = ", ".join(FLAGS.get(f, f) for f in s["flags"])
        if s["length_mm"] is None:
            self.say("This strip could not be measured. Feed it again.", "error")
        elif self.cur is None:
            self.say(f"Strip measured: {s['length_mm']:g} mm. No part was chosen, so its count is unknown. Choose a part, select the strip, then Count > Move selected strips.", "warn")
        elif n is None:
            self.say(f"Strip measured: {s['length_mm']:g} mm. Enter the pitch to turn this into a count.", "warn")
        elif notes:
            self.say(f"{n} parts, but: {notes}.", "warn")
        else:
            self.say(f"{n} parts. Feed the next strip, or scan the next bag.", "ok")

    # ------------------------------------------------------------ actions on rows
    def recount(self):
        parts, _ = self.picked()
        parts = parts or ([self.cur] if self.cur else [])
        parts = [k for k in parts if self.store.of(k)]
        if not parts or self.busy():
            return None if parts else self.say("Select a counted part first.", "warn")
        names = ", ".join(self.store.parts[k]["mpn"] for k in parts[:4]) + ("…" if len(parts) > 4 else "")
        Confirm(self, "Recount", f"Start the count of {names} again from zero?\nEarlier strips stay in the list, marked as replaced.", "Start again",
                lambda: ([self.saving(self.store.recount, k) for k in parts], self.refresh()))

    def move(self):
        _, ids = self.picked()
        if NONE in self.tree.selection():
            ids += [s["id"] for s in self.store.of(None)]
        if not ids or self.cur is None:
            return self.say("Choose the right part first, then select the strips to move to it.", "warn")
        self.saving(self.store.move, ids, self.cur)
        self.refresh()
        if not self.unsaved:
            self.say(f"Moved {len(set(ids))} strip(s) to {self.store.parts[self.cur]['mpn']}.", "ok")

    def delete(self):
        parts, ids = self.picked()
        if not parts and not ids or self.busy():
            return
        what = " and ".join(x for x in (f"{len(parts)} part(s) with their counts" if parts else "", f"{len(ids)} strip(s)" if ids else "") if x)

        def go():
            self.saving(self.store.remove_strips, ids)
            for k in parts:
                self.saving(self.store.remove_part, k)
                if self.cur == k:
                    self.cur = None
                    self.v_pitch.set("")
            self.refresh()
        Confirm(self, "Delete", f"Delete {what}? This cannot be undone.", "Delete", go)

    # ------------------------------------------------------------ files
    def export(self, what):
        from store import to_csv

        def go(path):
            rows = self.store.catalogue_rows() if what == "catalogue" else self.store.count_rows()
            try:
                write_atomic(path, to_csv(rows))
            except OSError as e:
                return f"Not written: {e}"
            self.say(f"Wrote {path}" + (" (simulated counts)" if self.link and self.link.demo else ""), "ok")
        Files(self, "Export " + what, "Export CSV", go, save=("SIMULATED-" if self.link and self.link.demo else "") + f"reel-counter-{what}.csv")

    def from_picture(self):
        def go(path):
            try:
                text = bagcode.decode_file(path)
            except ImportError:
                return "Reading pictures needs zxing-cpp and Pillow. Run: pip install -r host/requirements.txt"
            except ValueError as e:
                return str(e)
            self.take_code(text)
        Files(self, "Read bag from picture", "Read bag code", go, kinds=(".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"))

    def from_camera(self):
        try:
            import cv2, zxingcpp
        except ImportError:
            return self.say("The webcam needs two extra packages. Run: pip install opencv-python-headless zxing-cpp", "error")
        Camera(self, cv2)

    def quit(self):
        self.closed = True
        self.root.after_cancel(self.j_tick)
        self.root.after_cancel(self.j_look)
        self.drop()
        self.root.destroy()


def bagcode_key(mpn):
    from store import key
    return key(mpn)


class Tip:
    """Shows a short text beside the pointer. text may be a function of the event."""

    def __init__(self, app, w, text):
        self.app, self.w, self.text, self.job, self.win = app, w, text, None, None
        w.bind("<Motion>", self.move, add="+")
        w.bind("<Leave>", self.hide, add="+")
        w.bind("<ButtonPress>", self.hide, add="+")

    def move(self, e):
        self.hide()
        self.job = self.w.after(600, lambda: self.show(e))

    def show(self, e):
        t = self.text(e) if callable(self.text) else self.text
        if not t:
            return
        self.win = w = tk.Toplevel(self.w)
        w.overrideredirect(True)
        w.geometry(f"+{e.x_root + 12}+{e.y_root + 14}")
        c = self.app.c
        tk.Label(w, text=t, bg=c["hover"], fg=c["text"], font=self.app.f["small"], padx=6, pady=2, highlightthickness=1, highlightbackground=c["line"], wraplength=500, justify="left").pack()

    def hide(self, e=None):
        if self.job:
            self.w.after_cancel(self.job)
        if self.win:
            self.win.destroy()
        self.job = self.win = None


class Box(tk.Toplevel):
    """Dialog in the program's own colours."""

    def __init__(self, app, title):
        super().__init__(app.root, bg=app.c["surface"])
        self.app = app
        self.title(title)
        self.transient(app.root)
        self.body = ttk.Frame(self, padding=12)
        self.body.pack(fill="both", expand=True)
        self.err = ttk.Label(self.body, style="error.TLabel", wraplength=520, justify="left")
        self.bind("<Escape>", lambda e: (self.destroy(), "break")[1])
        app.dialog = self

    def buttons(self, label, go):
        self.err.pack(fill="x", side="bottom")
        f = ttk.Frame(self.body)
        f.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(f, text=label, style="Main.TButton", command=go).pack(side="right")
        ttk.Button(f, text="Cancel", command=self.destroy).pack(side="right", padx=6)
        x, y = self.app.root.winfo_rootx() + 80, self.app.root.winfo_rooty() + 60
        self.geometry(f"+{x}+{y}")
        self.wait_visibility()
        self.grab_set()


class Confirm(Box):
    def __init__(self, app, title, text, label, go, detail=None):
        super().__init__(app, title)
        ttk.Label(self.body, text=text, wraplength=520, justify="left").pack(anchor="w")
        if detail:
            t = tk.Text(self.body, width=62, height=min(14, detail.count("\n") + 1), bg=app.c["table"], fg=app.c["text"], font=app.f["mono"], relief="flat", padx=6, pady=4)
            t.insert("1.0", detail)
            t.configure(state="disabled")
            t.pack(fill="both", expand=True, pady=(8, 0))
        self.go = lambda: (self.destroy(), go())
        self.buttons(label, self.go)


class Ask(Box):
    def __init__(self, app, title, text, label, go):
        super().__init__(app, title)
        ttk.Label(self.body, text=text).pack(anchor="w")
        self.v = tk.StringVar()
        e = ttk.Entry(self.body, textvariable=self.v, font=app.f["mono"])
        e.pack(fill="x", pady=4)

        def ok(ev=None):
            bad = go(self.v.get().strip())
            self.err.configure(text=bad or "")
            if not bad:
                self.destroy()
        self.go = ok
        e.bind("<Return>", ok)
        self.buttons(label, ok)
        e.focus_set()


class Files(Box):
    """File picker with an editable path. The system's own file window has frozen on some Ubuntu laptops."""
    last = os.path.expanduser("~")

    def __init__(self, app, title, label, go, kinds=None, save=None):
        super().__init__(app, title)
        self.kinds, self.save, self.act = kinds, save, go
        f = ttk.Frame(self.body)
        f.pack(fill="x")
        ttk.Button(f, text="Up", width=5, command=lambda: self.show(os.path.dirname(self.dir))).pack(side="left")
        ttk.Button(f, text="Home", width=6, command=lambda: self.show(os.path.expanduser("~"))).pack(side="left", padx=4)
        self.v = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.v, font=app.f["mono"], width=64)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda ev: self.go())
        self.list = tk.Listbox(self.body, height=16, bg=app.c["table"], fg=app.c["text"], font=app.f["mono"], selectbackground=app.c["accent"], selectforeground=app.c["on_accent"],
                               relief="flat", highlightthickness=1, highlightbackground=app.c["line"], activestyle="none")
        self.list.pack(fill="both", expand=True, pady=(6, 0))
        self.list.bind("<<ListboxSelect>>", self.pick)
        self.list.bind("<Double-1>", lambda ev: self.go())
        self.list.bind("<Return>", lambda ev: self.go())
        self.show(Files.last)
        self.buttons(label, self.go)
        e.focus_set()

    def show(self, d):
        try:
            names = sorted((n for n in os.listdir(d) if not n.startswith(".")), key=str.lower)
        except OSError as e:
            return self.err.configure(text=f"Cannot open this folder: {e.strerror}")
        self.err.configure(text="")
        self.dir = Files.last = d
        dirs = [n + "/" for n in names if os.path.isdir(os.path.join(d, n))]
        files = [n for n in names if n + "/" not in dirs and (not self.kinds or n.lower().endswith(self.kinds))]
        self.list.delete(0, "end")
        self.list.insert("end", *dirs, *files)
        self.v.set(os.path.join(d, self.save or ""))

    def pick(self, e=None):
        s = self.list.curselection()
        if s:
            self.v.set(os.path.join(self.dir, self.list.get(s[0])))

    def go(self):
        p = os.path.expanduser(self.v.get().strip())
        if os.path.isdir(p):
            return self.show(os.path.normpath(p))
        if self.save and os.path.exists(p) and getattr(self, "sure", None) != p:
            self.sure = p
            return self.err.configure(text="This file exists. Press the button again to replace it.")
        if not self.save and not os.path.isfile(p):
            return self.err.configure(text="There is no such file.")
        bad = self.act(p)
        self.err.configure(text=bad or "")
        if not bad:
            self.destroy()


class Camera(Box):
    """Live webcam picture until a bag code is seen."""

    def __init__(self, app, cv2):
        super().__init__(app, "Read bag with webcam")
        self.cv2, self.on = cv2, True
        self.pic = ttk.Label(self.body, text="Opening the webcam…")
        self.pic.pack()
        ttk.Label(self.body, text="Hold the bag's square code in view.").pack(pady=(6, 0))
        self.bind("<Destroy>", lambda e: setattr(self, "on", False))
        threading.Thread(target=self.look, daemon=True).start()
        self.geometry(f"+{app.root.winfo_rootx() + 80}+{app.root.winfo_rooty() + 40}")

    def look(self):
        from PIL import Image
        post = self.app.found.put
        cam = self.cv2.VideoCapture(0)
        try:
            misses = 0
            while self.on:
                ok, frame = cam.read()
                if not ok:
                    misses += 1
                    if misses > 20:
                        return post(lambda: self.on and self.pic.configure(text="No webcam picture. Is it plugged in, or used by another program?", image=""))
                    continue
                im = Image.fromarray(frame[:, :, ::-1].copy())
                text = bagcode.decode_image(im)
                if text:
                    return post(lambda: self.on and (self.destroy(), self.app.take_code(text)))
                im.thumbnail((640, 480))
                ppm = b"P6 %d %d 255 " % im.size + im.tobytes()
                if self.app.found.qsize() < 2:
                    post(lambda ppm=ppm: self.on and self.frame(ppm))
        finally:
            cam.release()

    def frame(self, ppm):
        self.img = tk.PhotoImage(data=ppm)
        self.pic.configure(image=self.img, text="")


def main():
    a = argparse.ArgumentParser(description="Reel counter")
    a.add_argument("--demo", action="store_true", help="start with the simulated machine; nothing is saved")
    a.add_argument("--data", help="folder for the catalogue and counts")
    a = a.parse_args()
    root = tk.Tk(className="reel-counter")
    App(root, a.demo, a.data)
    root.mainloop()


if __name__ == "__main__":
    main()
