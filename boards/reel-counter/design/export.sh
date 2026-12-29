#!/bin/bash
# Makes everything to order from in mfg/. Run after the board or a mechanical part changed.
set -e
cd "$(dirname "$0")/../../.."; R=$PWD; B=boards/reel-counter/reel-counter; O=mfg
rm -rf $O/board $O/print-pla $O/print-tough-resin $O/laser-cut $O/reel-kit-print-pla; mkdir -p $O/board/gerbers $O/print-pla $O/print-tough-resin $O/laser-cut $O/reel-kit-print-pla
kicad-cli pcb export gerbers --no-protel-ext --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.SilkS,B.SilkS,Edge.Cuts --subtract-soldermask -o $O/board/gerbers/ $B.kicad_pcb >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o $O/board/gerbers/ $B.kicad_pcb >/dev/null
(cd $O/board/gerbers && zip -q ../reel-counter-gerbers.zip *)
kicad-cli pcb export pos --format csv --units mm --side front --exclude-dnp -o $O/board/placement.csv $B.kicad_pcb >/dev/null
kicad-cli sch export bom --exclude-dnp --fields 'Reference,Value,Footprint,${QUANTITY},Manufacturer,MPN,Description' --labels 'References,Value,Footprint,Quantity,Manufacturer,Manufacturer Part Number,Description' --group-by 'Value,Footprint,MPN' --ref-range-delimiter '' -o $O/board/bom.csv $B.kicad_sch >/dev/null
kicad-cli sch export pdf -o $O/board/schematic.pdf $B.kicad_sch >/dev/null
kicad-cli pcb export pdf --mode-single --layers F.Fab,F.Mask,F.SilkS,Edge.Cuts --exclude-value -o $O/board/assembly-drawing.pdf $B.kicad_pcb >/dev/null
for p in tape_guide tape_fence pocket_head drag_finger strip_tray strip_chute foot usb_clamp_base usb_clamp_cap board_spacer; do cp mech/$p.stl mech/$p.step $O/print-pla/; done
for p in clutch_hub reel_post reel_clamp; do cp mech/$p.stl mech/$p.step $O/reel-kit-print-pla/; done
cp mech/sprocket_wheel.stl mech/sprocket_wheel.step $O/print-tough-resin/
cp mech/plate.dxf mech/plate.step $O/laser-cut/
