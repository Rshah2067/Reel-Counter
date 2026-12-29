"""Parts and counts. Everything is in catalogue.json; catalogue.csv and counts.csv are rewritten from it for other programs."""
import csv, json, os, sys, time


def data_dir():
    """The program's own folder, or REEL_COUNTER_DATA."""
    if os.environ.get("REEL_COUNTER_DATA"):
        return os.environ["REEL_COUNTER_DATA"]
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "reel-counter")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/reel-counter")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "reel-counter")


def key(mpn):
    """Same rule as bommate: case, spaces and dashes do not matter."""
    return "".join(c for c in mpn if not c.isspace() and c != "-").upper()


def write_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def strip_parts(s, pitch):
    """Parts in one measured strip, or None when that is not known."""
    if pitch is None or s["length_mm"] is None:
        return None
    n = int((s["length_mm"] + (s["cut_mm"] if pitch < 3 else 0)) / pitch + .5) - (s["empty"] or 0)
    return max(0, n)


class Store:
    def __init__(self, folder):
        """folder None: nothing is written (simulated machine)."""
        self.folder = folder
        self.parts, self.strips = {}, []
        if folder and os.path.exists(self.file):
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            self.parts, self.strips = d["parts"], d["strips"]

    @property
    def file(self): return os.path.join(self.folder, "catalogue.json")

    def part(self, mpn):
        k = key(mpn)
        if not k:
            raise ValueError("The part number is empty.")
        if k not in self.parts:
            self.parts[k] = {"mpn": mpn.strip(), "maker": "", "vendor": "", "vendor_pn": "", "pitch": None, "bags": [], "added": int(time.time())}
        return k

    def scanned(self, bag):
        """Record a bag. The same bag scanned twice counts once. Returns (key, new bag?)."""
        k = self.part(bag["mpn"])
        p = self.parts[k]
        for f in ("maker", "vendor", "vendor_pn"):
            if bag[f]:
                p[f] = bag[f]
        new = all(b["code"] != bag["code"] for b in p["bags"])
        if new:
            p["bags"].append({f: bag[f] for f in ("code", "qty", "order", "lot", "date_code", "vendor")})
        self.save()
        return k, new

    def set_pitch(self, k, pitch):
        self.parts[k]["pitch"] = pitch
        self.save()

    def add(self, k, result):
        """Record a strip from the board's result message. k may be None: no part chosen yet."""
        length, cut = result.get("length_mm"), result.get("cut_mm") or 0
        if length is not None and (result.get("pitch") or 4) < 3:
            length = round(length - cut, 2)
        flags = [f for f in result.get("flags", []) if f != "check_ends" or (k and self.parts[k]["pitch"])]
        if "too_short" in flags:
            length = None
        s = {"id": max((s["id"] for s in self.strips), default=0) + 1, "part": k, "time": int(time.time()), "length_mm": length,
             "cut_mm": cut, "empty": result.get("empty_pockets"), "flags": flags, "old": False}
        self.strips.append(s)
        self.save()
        return s

    def move(self, ids, k):
        for s in self.strips:
            if s["id"] in ids:
                s["part"] = k
        self.save()

    def of(self, k, old=False):
        return [s for s in self.strips if s["part"] == k and (old or not s["old"])]

    def count(self, k):
        """(total, state): state is none (nothing counted), unknown or counted. A total with an unknown strip is unknown."""
        ss = self.of(k)
        if not ss:
            return None, "none"
        n = [strip_parts(s, self.parts[k]["pitch"] if k else None) for s in ss]
        return (None, "unknown") if None in n else (sum(n), "counted")

    def bag_qty(self, k):
        q = [b["qty"] for b in self.parts[k]["bags"]]
        return sum(q) if q and None not in q else None

    def recount(self, k):
        """Start this part again; its earlier strips stay in counts.csv, marked as replaced."""
        for s in self.of(k):
            s["old"] = True
        self.save()

    def remove_strips(self, ids):
        self.strips = [s for s in self.strips if s["id"] not in ids]
        self.save()

    def remove_part(self, k):
        self.strips = [s for s in self.strips if s["part"] != k]
        del self.parts[k]
        self.save()

    def catalogue_rows(self):
        yield ["Manufacturer Part Number", "Manufacturer", "Distributor", "Distributor Part Number", "Counted Quantity", "Bag Quantity",
               "Part Pitch (mm)", "Strips", "Count Status", "Last Counted"]
        for k, p in sorted(self.parts.items()):
            n, st = self.count(k)
            ss = self.of(k)
            flags = any(s["flags"] for s in ss)
            q = self.bag_qty(k)
            yield [p["mpn"], p["maker"], p["vendor"], p["vendor_pn"], "" if n is None else n, "" if q is None else q, p["pitch"] or "", len(ss),
                   {"none": "not counted", "unknown": "unknown", "counted": "check" if flags else "counted"}[st],
                   stamp(max(s["time"] for s in ss)) if ss else ""]

    def count_rows(self):
        yield ["Time", "Manufacturer Part Number", "Parts", "Length (mm)", "Part Pitch (mm)", "Empty Pockets", "Notes", "Replaced by recount"]
        for s in self.strips:
            p = self.parts.get(s["part"]) if s["part"] else None
            n = strip_parts(s, p["pitch"] if p else None)
            yield [stamp(s["time"]), p["mpn"] if p else "", "" if n is None else n, "" if s["length_mm"] is None else s["length_mm"],
                   (p["pitch"] or "") if p else "", "" if s["empty"] is None else s["empty"], " ".join(s["flags"]), "yes" if s["old"] else ""]

    def save(self):
        if not self.folder:
            return
        write_atomic(self.file, json.dumps({"parts": self.parts, "strips": self.strips}, indent=1))
        for name, rows in (("catalogue.csv", self.catalogue_rows()), ("counts.csv", self.count_rows())):
            write_atomic(os.path.join(self.folder, name), to_csv(rows))


def to_csv(rows):
    import io
    f = io.StringIO()
    csv.writer(f).writerows(rows)
    return f.getvalue()


def stamp(t): return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
