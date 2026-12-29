#!/usr/bin/env python3
"""Measures the exported STL files and writes a .fab.json beside each printed part. Run after changing a part: python3 mech/make_fab.py"""
import json, os
import numpy as np
D = os.path.dirname(os.path.abspath(__file__))
PLA = dict(process="fdm", material="pla", color="black")
TOUGH = dict(process="sla", material="tough_resin", color="green")
# file: (name, how many, options, part of the reel kit)
PARTS = {"tape_guide": ("Tape guide", 1, PLA, 0), "tape_fence": ("Tape fence", 1, PLA, 0), "pocket_head": ("Pocket sensor head (optional)", 1, PLA, 0),
         "drag_finger": ("Drag finger", 1, PLA, 0), "strip_tray": ("Strip tray", 1, PLA, 0), "strip_chute": ("Strip chute", 1, PLA, 0), "foot": ("Foot", 2, PLA, 0),
         "usb_clamp_base": ("USB clamp base", 1, PLA, 0), "usb_clamp_cap": ("USB clamp cap", 1, PLA, 0), "board_spacer": ("Board spacer", 4, PLA, 0),
         "sprocket_wheel": ("Sprocket wheel", 1, TOUGH, 0), "clutch_hub": ("Clutch hub (reel kit)", 2, PLA, 1), "reel_post": ("Reel post (reel kit)", 2, PLA, 1),
         "reel_clamp": ("Reel clamp (reel kit)", 2, PLA, 1)}
for f, (name, qty, opt, kit) in PARTS.items():
    d = np.fromfile(os.path.join(D, f + ".stl"), np.uint8)[84:].reshape(-1, 50)[:, 12:48].copy().view("<f4").reshape(-1, 3, 3).astype(float)
    a, b, c = d[:, 0], d[:, 1], d[:, 2]
    size = sorted(d.reshape(-1, 3).max(0) - d.reshape(-1, 3).min(0), reverse=True)
    j = dict(kind="3dp", name=name, source=f + ".step", qty=qty, options=opt, features=dict(volume_cm3=round(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6000, 3),
             area_cm2=round(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 200, 2), **{f"size_{x}_mm": round(s, 2) for x, s in zip("xyz", size)}))
    if kit or f == "pocket_head":
        j["order"] = False          # optional: strips do not need it
    json.dump(j, open(os.path.join(D, f + ".fab.json"), "w"), indent=1)
    print(f"{name:32} {qty} {opt['process']:4} {j['features']}")
