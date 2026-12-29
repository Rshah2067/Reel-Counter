# Reel counter

Feed a cut strip of taped parts, and the machine pulls it through, counts it and sends the count to your laptop. An optional kit adds reels.

**Status:** designed and checked in software only. Nothing has been built, and the firmware has never run on a real board.

| Folder | What is in it |
|---|---|
| `mfg/` | Files to order from. Made by `boards/reel-counter/design/export.sh`; do not edit |
| `boards/reel-counter/` | KiCad board, rev 1 |
| `mech/` | SolidCraft parts; `reel_counter` is the strip machine, `reel_counter_reels` has the reel kit |
| `firmware/` | Runs on the board (MicroPython) |
| `host/` | Runs on your laptop |

## 1. Order

- **Board:** `mfg/board/reel-counter-gerbers.zip`. 4 layers, 1.6 mm, 80 x 68 mm. Order a **top-side stencil** with it.
- **Board parts:** import `boards/reel-counter/` in bommate, or use `mfg/board/bom.csv`. Reel driver parts are left out.
- **Plate:** `mfg/laser-cut/plate.dxf`, millimetres. 3 mm birch plywood, or 3 mm acrylic with the same file.
- **PLA prints:** `mfg/print-pla/`. Print 2 feet, 4 board spacers and 1 of everything else. `pocket_head` is optional.
- **Resin print:** `mfg/print-tough-resin/sprocket_wheel`, Formlabs Tough 2000 or similar.

Not printed or laser cut, so bought:

| Bought item, strip machine | Qty | For |
|---|---|---|
| Stepper motor 14HS11-1004S (NEMA 14, 5 mm D shaft) | 1 | Sprocket |
| 12 V 2 A supply, 5.5 x 2.1 mm plug, **centre positive** | 1 | Motor |
| USB-C data cable, 3 to 5 mm thick | 1 | Laptop |
| JST XH housing XHP-4 and 4 crimp contacts | 1 | Motor plug |
| M3 x 6 button-head screw | 4 | Motor |
| M3 x 8 screw | 4 | Tape guide |
| M3 x 12 screw | 7 | Board 4, tape fence 2, drag finger pivot 1 |
| M3 x 16 screw | 5 | Tray 2, chute 2, drag adjuster 1 |
| M3 x 20 screw | 2 | USB clamp |
| M3 nut | 12 | Board 4, fence 2, tray 2, chute 2, USB clamp 2 |
| M3 washer, 7 mm | about 25 | Everywhere on the plate |
| M3 heat-set insert for a 4.0 mm hole, up to 5.7 mm long | 6 | Tape guide |
| M3 x 5 set screw | 1 | Sprocket wheel |
| M4 x 16 screw, nut and washers | 4 | Feet |
| Small compression spring, about 10 mm long, 4.8 mm outside at most, inside under 3 mm, roughly 0.2 to 0.5 N/mm | 1 | Drag finger |

Optional: a USB 2D barcode scanner that can send control characters; for the pocket head, a 3 mm infrared LED, a 3 mm phototransistor, one more M3 x 12 screw and nut and an XHP-4 plug.

Reel kit, only if you want reels: print `mfg/reel-kit-print-pla/` twice each, fit the parts marked DNP on the board, and buy 2 gearmotors (12 V, 25 mm body, 4 mm D shaft, screw holes 17 mm apart), 2 felt washers (40 x 13 x 1.2 mm), 2 clutch springs, M4 adjusting screws and M3 thumb screws. **Measure the gearmotor before cutting the plate**; its size is assumed. DRV8871 is near end of life: buy it early, or check DRV8251A as a replacement first.

## 2. Print

Put the named side down.

| Part | On the bed | Support |
|---|---|---|
| Foot, tray, tape fence | As it stands in the machine | None |
| Chute | As it stands in the machine | A little |
| Tape guide | Front (the operator's side) | Yes, about 16 cm². Keep it off the tape channel |
| USB clamp base | Side that touches the plate | None |
| USB clamp cap | Outer side | None |
| Drag finger, pocket head | An end, so the layers run across the part | Check in the slicer |
| Sprocket wheel (resin) | Plate side up, teeth free of supports | As the slicer suggests |

PLA is fine for all of these. The drag finger rubs on tape and will wear; PETG is a tougher choice if it does.

## 3. Assemble the board

1. Print paste through the stencil and place the parts using `mfg/board/assembly-drawing.pdf`. Leave out U5, U6, C20 to C23, R17, R18, J3 and J4.
2. Reflow on a hot plate or with hot air. U1, U7 and L1 have pads underneath, so an iron alone will not do. **L1 has a dot: put it on the same side as the dot printed on the board.**
3. Solder J1's tabs, J2, J5, J6, J7 and the two tape sensors U8 and U9 by hand. Push the sensors flat against the board.
4. Look for bridges on U1, U7 and J1. With no power, check for shorts to GND from 3.3 V (C4), USB 5 V (C3) and 12 V (C1).

## 4. First power-up

1. **USB only, no 12 V.** The PWR light comes on. Measure 3.3 V on U3's output (across C4) and about 1.1 V on the L1 pad with the dot.
2. Hold BOOT, tap RESET, release BOOT. A drive appears on the laptop.
3. Copy the MicroPython file for the **[Seeed XIAO RP2350](https://micropython.org/download/SEEED_XIAO_RP2350/)** onto it. It has the same chip type and the same 2 MB of memory. Do not use the Pico 2 file: it expects 4 MB.
4. Copy the program: `pip install mpremote`, then from this folder

       mpremote cp firmware/counter.py firmware/reelmachine.py firmware/tmc.py firmware/main.py :
       mpremote reset

5. Unplug USB. Plug in 12 V with the motor disconnected. Nothing should get warm.
6. Unplug both and connect the motor to J5: **green, black, red, blue** as printed on the board. Never plug or unplug the motor with 12 V on.

## 5. Assemble the machine

1. Melt the 6 inserts into the tape guide.
2. Fix the motor to the plate, then the sprocket wheel: set screw on the shaft's flat, teeth centred in the guide's slot, wheel turning freely.
3. Fit the tape guide, fence, feet, tray and chute. On acrylic, use washers and only snug the screws; it cracks.
4. Fit the drag finger so it swings freely, the spring in its cup and the M3 x 16 screw above it. Start with the spring barely touched.
5. Fit the board on its 4 spacers, sensors around the tape's hole edge.
6. Plug in USB, slide the clamp up behind the plug and tighten it on the cable. The cable should take the pull, not the connector.
7. Try a scrap strip. Tighten the drag screw until the tape lies flat over both sensors, and no further: too much tears the holes.

## 6. Laptop program

    pip install -r host/requirements.txt
    python3 host/app.py            # add --demo to try it with a simulated machine

Python 3.11 or newer. On Debian or Ubuntu, tkinter is `sudo apt install python3-tk`, and serial ports need `sudo usermod -aG dialout $USER`, then log in again.

1. Scan the bag's square code, open a photo of it (Ctrl+O), use the webcam, or type the part number.
2. Enter the part pitch the first time. It is remembered.
3. Feed the strip, hole side against the plate. The wheel takes over and the count appears beside the bag's quantity. More strips of the same part add up.

If a scanner's code is refused because "separators" are missing, turn on control characters (GS) in the scanner's manual.

**Your data** is in `~/.local/share/reel-counter/` (Windows: `%APPDATA%\reel-counter`, Mac: `~/Library/Application Support/reel-counter`):

- `catalogue.csv`: one line per part, with manufacturer part number, distributor number, counted and bag quantity.
- `counts.csv`: every strip.
- `catalogue.json`: what the program itself reads.

**bommate:** reads `catalogue.csv` and `counts.csv` from the data folder by itself, and new counts appear in its Inventory tab while both programs are open. There is nothing to send. It never changes these files.

## 7. Good to know

- A strip cut through a pocket or hole can be 1 part off. The program says when an end is unclear.
- Strips shorter than about 60 mm do not reach the wheel: push them through by hand. 25 mm is the minimum.
- `Count > Stop after N parts` stops with that many parts past the wheel.
- The motor stops when the tape jams, 12 V is missing or the laptop goes silent.
- Reels are counted in one pass; there is no check on rewind.

## Tests

    python3 firmware/tests/test_counter.py
    python3 firmware/tests/test_machine.py
    micropython firmware/tests/micropython_check.py firmware
    python3 host/tests/test_logic.py
    python3 host/tests/test_window.py      # needs a display
