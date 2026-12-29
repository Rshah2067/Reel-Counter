# board labels, read by finish.py: text, x, y, height, angle
label("REEL COUNTER",16,9.4,1.5);label("rev 1  2026-12",16,11.8,1.0)
label("12 V DC ONLY",5.2,55.3,.9,90)
label("SUPPLY",23.75,53.9);label("TAKE-UP",32.45,53.9);label("SPROCKET MOTOR",43.55,53.7)
for i,s in enumerate(("GRN","BLK","RED","BLU")):label(s,39.8+2.5*i,55.35,.8)   # sprocket motor wire colours
label("PWR",24.2,50.6);label("STATUS",33.1,50.6)
label("START",14.2,49.45,.9);label("BOOT",50.6,36.6,.9);label("RESET",50.6,45.4,.9)
label("POCKET SENSOR",72,34.1,.8);label("5V  TX  RX GND",72,50.2,.8)
label("A",32.8,2.9,1.0);label("B",45.8,2.9,1.0)
# dot beside L1's +1V1 pad: the inductor's own dot goes this side
d=pn.PCB_SHAPE(b);d.SetShape(pn.SHAPE_T_CIRCLE);d.SetLayer(S);d.SetCenter(P(58.6,34.2));d.SetEnd(P(58.8,34.2));d.SetWidth(mm(.15));d.SetFilled(True);b.Add(d);hard.append((58.3,33.9,58.9,34.5))
