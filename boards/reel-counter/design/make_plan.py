#!/usr/bin/env python3
"""Writes plan.json, the schematic plan (units of 50 mil). Checked with kicad_edit plan_check against nets.txt."""
import json,os
R="Resistor_SMD:R_0603_1608Metric";C="Capacitor_SMD:C_0603_1608Metric"
P={ # value key: (value, footprint, mpn, manufacturer, stock code)
'10k':("10k",R,"0603WAF1002T5E","UNI-ROYAL","C25804"),'1k':("1k",R,"0603WAF1001T5E","UNI-ROYAL","C21190"),
'27':("27",R,"0603WAF270JT5E","UNI-ROYAL","C25190"),'5k1':("5.1k",R,"0603WAF5101T5E","UNI-ROYAL","C23186"),
'100k':("100k",R,"0603WAF1003T5E","UNI-ROYAL","C25803"),
'220':("220",R,"0603WAF2200T5E","UNI-ROYAL","C22962"),'68k':("68k",R,"0603WAF6802T5E","UNI-ROYAL","C23231"),
'100n':("100nF",C,"CC0603KRX7R9BB104","YAGEO","C14663"),'1u':("1uF 50V",C,"CL10A105KB8NNNC","Samsung","C15849"),
'15p':("15pF",C,"CL10C150JB8NNNC","Samsung","C1644"),
'10u':("10uF 25V","Capacitor_SMD:C_0805_2012Metric","CL21A106KAYNNNE","Samsung","C15850"),
'10u50':("10uF 50V","Capacitor_SMD:C_1206_3216Metric","CL31A106KBHNNNE","Samsung","C13585"),
'100u':("100uF 25V","Capacitor_SMD:CP_Elec_6.3x7.7","RVT1E101M0607","Honor Elec","C3338"),
'rp':("RP2354A","Package_DFN_QFN:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_ThermalVias","RP2354A","Raspberry Pi","C41378174"),
'ind':("3.3uH","Inductor_SMD:L_Abracon_AOTA-B201610S","AOTA-B201610S3R3-101-T","Abracon","C42411119"),
'33':("33",R,"0603WAF330JT5E","UNI-ROYAL","C23140"),
'4u7':("4.7uF","Capacitor_SMD:C_0402_1005Metric","CL05A475MP5NRNC","Samsung","C23733"),
'100n4':("100nF","Capacitor_SMD:C_0402_1005Metric","CL05B104KO5NNNC","Samsung","C1525"),
'xtal':("12MHz","Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm","ABM8-272-T3","Abracon","C20625731"),
'ldo':("AP2112K-3.3","Package_TO_SOT_SMD:SOT-23-5","AP2112K-3.3TRG1","Diodes Incorporated","C51118"),
'esd':("USBLC6-2SC6","Package_TO_SOT_SMD:SOT-23-6","USBLC6-2SC6","STMicroelectronics","C7519"),
'usb':("USB-C","Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12","TYPE-C-31-M-12","Korean Hroparts","C165948"),
'jack':("12V DC IN","Connector_BarrelJack:BarrelJack_Horizontal","DC-005-5A-2.0","XKB Connection","C381116"),
'fuse':("2A 16V","Fuse:Fuse_1812_4532Metric","SMD1812P200TF/16","PTTC","C545213"),
'pfet':("AO3401A","Package_TO_SOT_SMD:SOT-23","AO3401A","Alpha & Omega","C15127"),
'tvs':("SMBJ15A","Diode_SMD:D_SMB","SMBJ15A","Littelfuse","C83846"),
'drv':("DRV8871","Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias","DRV8871DDAR","Texas Instruments","C75864"),
'opto':("ITR9608-F","OptoDevice:Everlight_ITR9608-F","ITR9608-F","Everlight","C3656393"),
'82k':("82k",R,"0603WAF8202T5E","UNI-ROYAL","C23254"),'22n':("22nF",C,"CL10B223KB8NNNC","Samsung","C21122"),
'r47':("0.47",R.replace("0603_1608","1206_3216"),"RTF06KR470FTG","Fenghua","C47119819"),
'tmc':("TMC2209","Package_DFN_QFN:VQFN-28-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_ThermalVias","TMC2209-LA-T","Analog Devices","C2150710"),
'xh2':("","Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical","B2B-XH-A(LF)(SN)","JST","C158012"),
'xh4':("","Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical","B4B-XH-A(LF)(SN)","JST","C144395"),
'sw':("","Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A","TS-1187A-B-A-B","XKB Connection","C318884"),
'led':("RED","LED_SMD:LED_0603_1608Metric","KT-0603R","Hubei KENTO","C2286"),
}
L={'R':"Device:R_Small_US",'C':"Device:C_Small"}
def p(ref,key,at,lib=None,value=None,**k):
    v,fp,mpn,mf,lc=P[key]
    d=dict(ref=ref,lib=lib or L[ref[0]],value=value or v,at=at,fp=fp,mpn=mpn,fields={"Manufacturer":mf,"LCSC":lc});d.update(k);return d
B=[]
def blk(title,color,parts,wires=(),power=(),labels=(),nc=(),flags=()):
    pw=[dict(zip(("pin" if isinstance(a[0],str) else "at","net"),a[:2]),**(a[2] if len(a)>2 else {})) for a in power]
    lb=[dict(zip(("pin" if isinstance(a[0],str) else "at","net"),a[:2]),**(a[2] if len(a)>2 else {})) for a in labels]
    B.append(dict(title=title,color=color,parts=list(parts),wires=[list(w) for w in wires],power=pw,labels=lb,nc=list(nc),flags=[list(f) for f in flags]))
G="GND"
# 12 V input
blk("12 V MOTOR INPUT","red",[
 p("J2",'jack',[0,0],"Connector:Barrel_Jack_Switch",text="above"),p("F1",'fuse',[14,-2],"Device:Polyfuse_Small",rot=90),
 p("Q1",'pfet',[26,0],"Transistor_FET:AO3401A",rot=90,text="above"),p("R1",'100k',[26,10],text="left"),p("R2",'68k',[34,2]),
 p("D1",'tvs',[44,2],"Device:D_Zener_Small",rot=270,text="right"),p("C1",'100u',[56,2],"Device:C_Polarized_Small",text="right"),
 p("R3",'100k',[70,2]),p("R4",'10k',[70,10]),p("C2",'100n',[78,10])],
 [["J2.1","F1.1"],["F1.2","Q1.3"],["Q1.1",[26,4],"R1.1"],["R2.2",[34,6],[26,6]],["Q1.2",[34,-2],"R2.1"],[[34,-2],[44,-2],"D1.1"],[[44,-2],[56,-2],"C1.1"],[[56,-2],[70,-2],"R3.1"],
  ["R3.2","R4.1"],[[70,6],[78,6],"C2.1"],[[78,6],[82,6]],["J2.3",[10,0],[10,2]],["J2.2",[10,2]],[[10,2],[10,6]]],
 [([50,-2],"+12V"),("R1.2",G),("D1.2",G),("C1.2",G),("R4.2",G),("C2.2",G),([10,6],G)],[([82,6],"VM_SENSE",{"dir":"right"})],flags=[[62,-2]])
# USB
blk("USB-C","orange",[
 p("J1",'usb',[0,0],"Connector:USB_C_Receptacle_USB2.0_16P"),p("R6",'5k1',[26,-2]),p("R5",'5k1',[34,-2]),
 p("U2",'esd',[60,-2],"Power_Protection:USBLC6-2SC6"),p("R7",'27',[82,-6],rot=90,text="above"),p("R8",'27',[82,4],rot=90,text="below")],
 [["J1.A5",[34,-8],"R5.1"],["J1.B5",[26,-6],"R6.1"],["J1.A7",[16,-2],[16,0],"J1.B7"],["J1.A6",[16,2],[16,4],"J1.B6"],
  ["U2.6",[76,-2],[76,-6],"R7.1"],["U2.4",[76,0],[76,4],"R8.1"],["J1.SH",[-6,20],[0,20]],["J1.A1",[0,20]]],
 [("J1.A4","VBUS"),("R5.2",G),("R6.2",G),("U2.5","VBUS"),("U2.2",G),([0,20],G)],
 [([16,-2],"USB_CN_N",{"dir":"right"}) if 0 else ([16,0],"USB_CN_N",{"dir":"right"}),([16,4],"USB_CN_P",{"dir":"right"}),("U2.1","USB_CN_P"),("U2.3","USB_CN_N"),("R7.2","USB_DP"),("R8.2","USB_DM")],
 ["J1.A8","J1.B8"])
# LDO
blk("3.3 V SUPPLY","red",[p("U3",'ldo',[0,0],"Regulator_Linear:AP2112K-3.3",text="above"),p("C3",'10u',[-18,2],text="left"),p("C4",'10u',[16,2])],
 [["C3.1",[-18,-2],"U3.1"],[[-10,-2],[-10,0],"U3.3"],["U3.5",[16,-2],"C4.1"],["C3.2",[-18,8]],["U3.2",[0,8],[-18,8]],["C4.2",[16,8],[0,8]]],
 [([-18,-2],"VBUS"),([16,-2],"+3V3"),([0,8],G)],flags=[[-10,-2],[-10,8]])
# MCU
gp={31:"M1_IN1",32:"M1_IN2",33:"M2_IN1",34:"M2_IN2",35:"M3_STEP",36:"M3_DIR",18:"M3_EN",27:"TMC_TX",28:"TMC_RX",29:"M3_DIAG",12:"SCAN_TX",13:"SCAN_RX",19:"BTN_START",37:"LED_STAT",40:"SNS_A",41:"SNS_B",42:"SNS_POCKET",43:"VM_SENSE",
 26:"RUN",51:"USB_DM",52:"USB_DP",60:"QSPI_SS",24:"SWCLK",25:"SWDIO"}
blk("RP2354A MICROCONTROLLER (2 MB FLASH INSIDE)","blue",[p("U1",'rp',[0,0],"MCU_RaspberryPi:RP2354A"),p("Y1",'xtal',[-34,16],"Device:Crystal_GND24_Small",rot=270,text="right"),
 p("R11",'1k',[-26,20],rot=90,text="below"),p("C18",'15p',[-40,12],rot=90,text="above"),p("C19",'15p',[-40,20],rot=90,text="below"),
 p("R16",'33',[-36,-44],rot=90,text="above"),p("C26",'4u7',[-26,-42]),p("L1",'ind',[10,-44],"Device:L_Small",rot=270,text="above"),p("C27",'4u7',[26,-42])],
 [["U1.21",[-34,12],"Y1.1"],["C18.2",[-34,12]],["U1.22","R11.2"],["R11.1",[-34,20],"Y1.3"],["C19.2",[-34,20]],["C18.1",[-46,12],[-46,20],"C19.1"],["Y1.2",[-46,16]],
  ["U1.53",[-10,-38],[2,-38],"U1.49"],["U1.44",[-8,-38]],["U1.54",[-4,-38]],["U1.1",[-2,-38]],
  ["R16.2",[-26,-44],"C26.1"],[[-26,-44],[-14,-44],"U1.46"],["U1.48",[4,-44],"L1.2"],["L1.1",[16,-44]],[[16,-44],[26,-44],"C27.1"],[[16,-44],[16,-38],[10,-38]],[[10,-38],[6,-38],"U1.50"],["U1.6",[10,-38]],
  ["U1.47",[-2,38],[0,38]],["U1.61",[0,38]]],
 [([-46,20],G),([-6,-38],"+3V3"),("R16.1","+3V3"),("C26.2",G),("C27.2",G),([16,-44],"+1V1"),([0,38],G)],
 [("U1.%d"%k,v) for k,v in gp.items()],["U1.%d"%k for k in (2,3,4,5,7,8,9,10,14,15,16,17,55,56,57,58,59)],flags=[[22,-44],[-20,-44]])
# decoupling
cs=[("C5",'4u7')]+[("C%d"%i,'100n4') for i in range(6,14)]+[("C17",'100n4')]
parts=[p(r,k,[10*i,0]) for i,(r,k) in enumerate(cs)];n=len(cs)
c2=[("C14",'100n4'),("C15",'100n4'),("C16",'4u7')];x0=10*n+6
parts+=[p(r,k,[x0+10*i,0]) for i,(r,k) in enumerate(c2)]
w=[]
for g in (cs,c2):
    for a,b in zip(g,g[1:]): w+=[[a[0]+".1",b[0]+".1"],[a[0]+".2",b[0]+".2"]]
blk("RP2354A DECOUPLING","blue",parts,w,[("C5.1","+3V3"),("C5.2",G),("C14.1","+1V1"),("C14.2",G)])
# motors
for i,(u,j,r,ca,cb,nm) in enumerate([("U5","J3","R17","C20","C21","SUPPLY REEL"),("U6","J4","R18","C22","C23","TAKE-UP REEL")],1):
    blk("MOTOR %d: %s"%(i,nm),"green",[p(u,'drv',[0,0],"Driver_Motor:DRV8871DDA"),p(j,'xh2',[24,-4],"Connector_Generic:Conn_01x02","MOTOR %d"%i,text="below"),p(r,'82k',[14,8]),
     p(ca,'100n',[8,-18]),p(cb,'10u50',[18,-18])],
     [[u+".6",j+".1"],[u+".8",j+".2"],[u+".4",[14,4],r+".1"],[u+".5",[0,-20],ca+".1"],[ca+".1",cb+".1"],[ca+".2",cb+".2"]],
     [([0,-20],"+12V"),(ca+".2",G),(u+".1",G),(r+".2",G)],[(u+".3","M%d_IN1"%i),(u+".2","M%d_IN2"%i)])
blk("MOTOR 3: SPROCKET STEPPER","green",[p("U7",'tmc',[0,0],"Driver_Motor:TMC2209-LA"),p("J5",'xh4',[34,4],"Connector_Generic:Conn_01x04","STEPPER",text="below"),
  p("C29",'100n',[4,-26]),p("C24",'100n',[16,-26]),p("C25",'10u50',[26,-26]),p("C31",'100n',[-26,-22],text="left"),p("C28",'22n',[16,-6]),p("C30",'4u7',[24,-14]),
  p("R27",'10k',[-24,4],text="left"),p("R28",'1k',[-20,-10],rot=90,text="above"),p("R19",'r47',[26,14]),p("R26",'r47',[16,16])],
 [["U7.22",[0,-28]],[[0,-28],"C29.1"],["C29.1","C24.1"],["C24.1","C25.1"],["U7.6","C29.2"],["C24.2","C25.2"],["U7.15",[-2,-24],"C31.1"],["U7.4","C28.1"],["U7.5","C28.2"],["U7.8",[24,-16],"C30.1"],
  ["U7.24",[26,0],[26,2],"J5.1"],["U7.21",[22,2],[22,4],"J5.2"],["U7.26","J5.3"],["U7.1","J5.4"],["U7.23","R19.1"],["U7.27","R26.1"],
  ["U7.14",[-16,-6]],[[-16,-6],[-28,-6]],["R28.2",[-16,-10],[-16,-6]],["U7.13",[-13.5,-10]] if 0 else ["U7.13",[-14,-10]],["U7.2","R27.2"],["R27.2",[-28,6]],["U7.3",[0,22]],["U7.25",[2,22],[0,22]]],
 [([0,-28],"+12V"),("C24.2",G),("C31.1","+3V3"),("C31.2",G),("C30.2",G),("R19.2",G),("R26.2",G),("R27.1","+3V3"),([-14,-10],G),([0,22],G)],
 [("U7.16","M3_STEP"),("U7.19","M3_DIR"),([-28,-6],"TMC_RX",{"dir":"left"}),("R28.1","TMC_TX"),([-28,6],"M3_EN",{"dir":"left"}),("U7.11","M3_DIAG")],["U7.9","U7.10","U7.7","U7.20","U7.12","U7.17"])
# sensors
for u,rl,rp,s in [("U8","R20","R22","A"),("U9","R21","R23","B")]:
    blk("SPROCKET HOLE SENSOR "+s,"teal",[p(u,'opto',[0,0],"reel-counter:ITR9608-F",text="below"),p(rl,'220',[-14,-2],rot=90,text="above"),p(rp,'10k',[18,-2])],
     [[rl+".2",u+".1"],[u+".3",[18,2],rp+".2"],[[18,2],[22,2]],[u+".4",[10,-2],[10,6]]],
     [(rl+".1","VBUS",{"stub":2}),(u+".2",G),(rp+".1","+3V3"),([10,6],G)],[([22,2],"SNS_"+s,{"dir":"right"})])
blk("POCKET SENSOR HEAD","teal",[p("J6",'xh4',[20,0],"Connector_Generic:Conn_01x04","POCKET HEAD",text="below"),p("R24",'220',[10,-2],rot=90,text="above"),p("R25",'10k',[-2,-2],text="left")],
 [["R24.2","J6.1"],["J6.2",[-2,0],"R25.2"],[[-2,0],[-12,0]],["J6.3",[12,2],[12,4],"J6.4"],[[12,4],[12,6]]],
 [([4,-2],"VBUS"),("R25.1","+3V3"),([12,6],G)],[([-12,0],"SNS_POCKET",{"dir":"left"})])
B[-1]["wires"].append([[4,-2],"R24.1"])
blk("BAG SCANNER PORT (OPTIONAL)","teal",[p("J7",'xh4',[20,0],"Connector_Generic:Conn_01x04","SCANNER",text="below"),p("R15",'1k',[4,2],rot=90,text="below")],
 [["R15.2","J7.3"],["J7.1",[12,-2]],["J7.2",[0,0]],["J7.4",[14,4],[14,6]]],[([12,-2],"VBUS"),([14,6],G)],
 [("R15.1","SCAN_RX"),([0,0],"SCAN_TX",{"dir":"left"})])
# buttons + LEDs + test points
S="Switch:SW_Push"
blk("BUTTONS, LEDS, DEBUG","brown",[p("R10",'1k',[-12,0],rot=90,text="above"),p("SW1",'sw',[0,0],S,"BOOTSEL",text="above"),
 p("R12",'10k',[-8,12],text="left"),p("SW2",'sw',[0,14],S,"RESET",text="above"),p("SW3",'sw',[0,24],S,"START",text="above"),
 p("R13",'1k',[30,0],rot=90,text="above"),p("D2",'led',[42,0],"Device:LED_Small","PWR",rot=180,text="above"),p("R14",'1k',[30,14],rot=90,text="above"),p("D3",'led',[42,14],"Device:LED_Small","STATUS",rot=180,text="above"),
 dict(ref="TP1",lib="Connector:TestPoint",value="SWCLK",at=[28,24],fp="TestPoint:TestPoint_Pad_D1.5mm",text="right",mpn="N/A"),dict(ref="TP2",lib="Connector:TestPoint",value="SWDIO",at=[42,24],fp="TestPoint:TestPoint_Pad_D1.5mm",text="right",mpn="N/A")],
 [["R10.2","SW1.1"],["R12.2","SW2.1"],["R12.2",[-14,14]],["R13.2","D2.2"],["R14.2","D3.2"],["TP1.1",[28,28]],["TP2.1",[42,28]]],
 [("SW1.2",G),("SW2.2",G),("SW3.2",G),("R12.1","+3V3"),("R13.1","+3V3"),("D2.1",G),("D3.1",G)],
 [("R10.1","QSPI_SS"),([-14,14],"RUN",{"dir":"left"}),("SW3.1","BTN_START"),("R14.1","LED_STAT"),([28,28],"SWCLK",{"dir":"right"}),([42,28],"SWDIO",{"dir":"right"})])
plan=dict(paper="A2",title="Reel Counter Controller",rev="A",comments=["RP2354A, two sprocket-hole sensors, two reel motor drivers, one stepper driver, USB-C"],blocks=B,
 netclasses=[dict(name="Motor 12V",color="red",nets=["+12V"]),dict(name="USB 5V",color="orange",nets=["VBUS"]),dict(name="3V3",color="magenta",nets=["+3V3"]),dict(name="USB data",color="green",nets=["USB_*"]),dict(name="Sensors",color="teal",nets=["SNS_*"]),dict(name="Motor control",color="blue",nets=["M1_*","M2_*","M3_*","TMC_*"])],
 notes=["1. USB powers logic and sensors, 12 V powers only the motors.","2. Reel motor limit = 64 kV / 82 k = 0.78 A each. Stepper full scale = 0.47 A RMS (0.47 ohm sense).","3. Sensors sit 13 mm apart (3.25 hole pitches) for quadrature.","4. Q1 blocks a reversed plug; D1 clamps spikes. Use a 12 V supply only.","5. VM_SENSE = 12 V x 10/110 = 1.09 V (about 8% less with the 100k ADC input).","6. L1 dot (pin 1) goes to +1V1. Keep the regulator layout as in Raspberry Pi's RP2350 minimal board.","7. DRV8871 inputs pull down and R27 holds the stepper driver off, so motors stay off until firmware runs."])
json.dump(plan,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"plan.json"),"w"),indent=1)
