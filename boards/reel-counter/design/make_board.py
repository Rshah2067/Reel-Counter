#!/usr/bin/env python3
"""Places the board and draws the tracks that must not be left to the autorouter. Usage: make_board.py netlist out.kicad_pcb
Board X = machine x + 40, board Y = 107 - machine z. (0,0) is the top left corner seen from the operator."""
import pcbnew as pn,sys,re,os
from pcbnew import FromMM as mm,VECTOR2I as V
NET,OUT=sys.argv[1:3];HERE=os.path.dirname(os.path.abspath(__file__))
OX,OY=100,60; W,H=80,68
def P(x,y):return V(mm(OX+x),mm(OY+y))
# --- netlist
def sx(s):
    st=[[]]
    for t in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',s):
        if t=='(':st.append([])
        elif t==')':x=st.pop();st[-1].append(x)
        else:st[-1].append(t[1:-1].replace('\\"','"') if t[0]=='"' else t)
    return st[0][0]
def g(n,k):return [x for x in n if isinstance(x,list) and x and x[0]==k]
N=sx(open(NET).read())
b=pn.CreateEmptyBoard() if hasattr(pn,'CreateEmptyBoard') else pn.BOARD()
b.SetCopperLayerCount(4)
b.SetLayerType(pn.In1_Cu,pn.LT_POWER);b.SetLayerType(pn.In2_Cu,pn.LT_POWER)
b.SetLayerName(pn.In1_Cu,"GND.Cu");b.SetLayerName(pn.In2_Cu,"PWR.Cu")
nets={};pinnet={}
for n in g(g(N,'nets')[0],'net'):
    name=g(n,'name')[0][1];it=pn.NETINFO_ITEM(b,name);b.Add(it);nets[name]=it
    for q in g(n,'node'):pinnet[(g(q,'ref')[0][1],g(q,'pin')[0][1])]=name
F={}
for c in g(g(N,'components')[0],'comp'):
    ref=g(c,'ref')[0][1];lib,fp=g(c,'footprint')[0][1].split(':')
    f=pn.FootprintLoad(os.path.join(HERE,"..","reel-counter.pretty") if lib=="reel-counter" else "/usr/share/kicad/footprints/%s.pretty"%lib,fp)
    f.SetFPID(pn.LIB_ID(lib,fp));f.SetReference(ref);f.SetValue(g(c,'value')[0][1])
    f.SetPath(pn.KIID_PATH(g(g(c,'sheetpath')[0:1][0],'tstamps')[0][1]+g(c,'tstamps')[0][1]))
    for x in g(g(c,'fields')[0],'field') if g(c,'fields') else []:
        nm=g(x,'name')[0][1]
        if nm in('Footprint','Datasheet','Description'):continue
        v=[y for y in x[1:] if not isinstance(y,list)]
        f.SetField(nm,v[0] if v else '');fl=f.GetField(nm);fl.SetVisible(False);fl.SetLayer(pn.F_Fab)
    for p in f.Pads():
        n=pinnet.get((ref,p.GetNumber()))
        if n:p.SetNet(nets[n])
    f.SetDNP(any(g(x,'name')[0][1]=='dnp' for x in g(c,'property')))
    for p in f.Pads():      # 0.3 mm holes under the chips: 0.2 mm ones cost extra
        if p.GetAttribute()==pn.PAD_ATTRIB_PTH and p.GetDrillSize().x<mm(.29):p.SetDrillSize(V(mm(.3),mm(.3)));p.SetSize(pn.F_Cu,V(mm(.5),mm(.5)))
    b.Add(f);F[ref]=f
def pl(ref,x,y,rot=0,center=False):
    f=F[ref];f.SetOrientationDegrees(rot);f.SetPosition(P(x,y))
    if center:
        c=f.GetCourtyard(pn.F_CrtYd).BBox().GetCenter();q=P(x,y);f.Move(V(q.x-c.x,q.y-c.y))
# --- fixed by the mechanics
for r,x in(("U8",33.5),("U9",46.5)):
    f=F[r];f.SetOrientationDegrees(90);f.SetPosition(P(x-1.27,12+4.5))
pl("J2",13,54.3,0);pl("J1",58.4,64.35)
holes=[(4,4),(76,4),(4,64),(76,64)]
for i,(x,y) in enumerate(holes):
    f=pn.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty","MountingHole_3.2mm_M3");f.SetFPID(pn.LIB_ID("MountingHole","MountingHole_3.2mm_M3"))
    f.SetReference("H%d"%(i+1));f.SetPosition(P(x,y));f.Reference().SetVisible(False);f.Value().SetVisible(False)
    f.SetAttributes(f.GetAttributes()|pn.FP_BOARD_ONLY|pn.FP_EXCLUDE_FROM_BOM|pn.FP_EXCLUDE_FROM_POS_FILES);b.Add(f)
# --- microcontroller: Raspberry Pi's RP2350A minimal layout, turned 180 degrees
UX,UY=59,27
pl("U1",UX,UY,180)
def u(ref,x,y,rot):pl(ref,UX-x,UY-y,(rot+180)%360)   # x,y as in the reference layout
u("C5",2.0,-4.61,0);u("C27",2.0,-5.55,0);u("L1",2.0,-7.2,0);u("C26",4.2,-5.05,270);u("R16",4.2,-7.6,270)
u("C6",-6.7,-3.4,180);u("C7",-6.7,1.4,180);u("C8",-2.0,6.0,270);u("C9",6.1,4.0,0);u("C10",6.4,.95,0)
u("C11",6.4,-2.5,0);u("C17",6.4,-4.15,0);u("C12",-1.35,-5.75,90);u("C13",-2.9,-5.75,90)
u("C14",-6.7,-1.0,180);u("C15",6.4,-.75,0);u("C16",1.2,6.9,270)
u("R11",-.4,7.2,90);u("Y1",-1.0,11.2,0);u("C18",-4.7,12.05,0);u("C19",2.75,10.35,180)
# --- USB and 3.3 V
pl("R7",60.2,39.3,90);pl("R8",58.4,39.3,90);pl("U2",58.4,56,270);pl("R5",55.2,56.6,90);pl("R6",61.8,56.6,90)
pl("C3",65.6,60,270);pl("U3",69,59,0);pl("C4",72.2,56.5,270)
# --- motors
for i,x in enumerate((16.3,25.2)):
    pl("U%d"%(5+i),x,31,270);pl("R%d"%(17+i),x-2,24.4,90)
    pl("C%d"%(20+2*i),x-2.6,37.1,270);pl("C%d"%(21+2*i),x-4.75,36.3,270);pl("J%d"%(3+i),22.5+8.7*i,60.4,0)
# stepper driver: motor side of the chip faces its connector
SX,SY=40.1,29.5
def s(ref,x,y,rot=0,center=False):pl(ref,SX+x,SY+y,rot,center)
s("U7",0,0,180);pl("J5",39.8,60.4,0);s("R19",-2.2,7.2,270);s("R26",2.2,7.2,270)
s("C24",-2.75,4.0,180);s("C25",-7.2,4.6,270);s("C28",4.6,-.25,90);s("C29",4.6,-3.4,90);s("C30",1.65,-4.6,180)
s("C31",-4.5,-2.7,180);s("R27",6.3,-.25,90);s("R28",-1.5,-4.6,180)
# --- 12 V input
# jack, fuse, Q1, D1 run up the left side to the inner 12 V plane; C1 beside them
pl("F1",5.5,44.6,180);pl("Q1",4.5,38.9,270);pl("R1",7.7,39.1,0);pl("R2",7.7,37.3,180);pl("D1",3.3,31.6,90);pl("C1",13.6,42.9,0)
pl("R3",29.8,33.6,0);pl("R4",29.8,31.6,180);pl("C2",29.8,29.6,0)
# --- sensors, connectors, buttons, LEDs
pl("R20",27.7,17);pl("R22",40,7,180);pl("R21",40,17);pl("R23",52.4,7,180)
pl("J6",72,38.2,0,True);pl("R25",69.5,31.6,180);pl("R24",73.8,31.6,180);pl("J7",72,46.2,0,True);pl("R15",63.6,45,90)
pl("SW1",50.6,36.6,90);pl("SW2",50.6,45.4,90);pl("SW3",14.2,49.45,0);pl("R10",55.2,41.2,90);pl("R12",55.2,45.2,90)
# power and status LEDs: a 2 x 2 grid, each resistor above its LED
for q,(rr,dd) in enumerate((("R13","D2"),("R14","D3"))):pl(rr,27.0+2.3*q,47.3,270);pl(dd,27.0+2.3*q,50.5,90)
pl("TP1",67.5,20);pl("TP2",70.5,20)
# --- outline
r=2.0
def seg(a,c):
    s=pn.PCB_SHAPE(b,pn.SHAPE_T_SEGMENT);s.SetStart(P(*a));s.SetEnd(P(*c));s.SetLayer(pn.Edge_Cuts);s.SetWidth(mm(.1));b.Add(s)
def arc(c,s0,ang):
    s=pn.PCB_SHAPE(b,pn.SHAPE_T_ARC);s.SetCenter(P(*c));s.SetStart(P(*s0));s.SetArcAngleAndEnd(pn.EDA_ANGLE(ang,pn.DEGREES_T));s.SetLayer(pn.Edge_Cuts);s.SetWidth(mm(.1));b.Add(s)
seg((r,0),(W-r,0));seg((W,r),(W,H-r));seg((W-r,H),(r,H));seg((0,H-r),(0,r))
arc((r,r),(0,r),90);arc((W-r,r),(W-r,0),90);arc((W-r,H-r),(W,H-r),90);arc((r,H-r),(r,H),90)
# --- tracks
def tr(net,pts,w,layer=pn.F_Cu,f=P):
    for a,c in zip(pts,pts[1:]):
        t=pn.PCB_TRACK(b);t.SetStart(f(*a));t.SetEnd(f(*c));t.SetWidth(mm(w));t.SetLayer(layer);t.SetNet(nets[net]);t.SetLocked(True);b.Add(t)
def via(net,x,y,d=.6,h=.3,f=P):
    v=pn.PCB_VIA(b);v.SetPosition(f(x,y));v.SetWidth(mm(d));v.SetDrill(mm(h));v.SetNet(nets[net]);v.SetLocked(True);b.Add(v)
R=lambda x,y:P(UX-x,UY-y)
def net(ref,pin):return pinnet[(ref,pin)]
def pad(ref,pin):
    q=[p for p in F[ref].Pads() if p.GetNumber()==pin][0].GetPosition();return pn.ToMM(q.x)-OX,pn.ToMM(q.y)-OY
def rp(ref,pin):x,y=pad(ref,pin);return UX-x,UY-y
LX,AV=net("U1","48"),net("U1","46")
tr(LX,[(2,-3.45),(2,-6.1)],.15,f=R);tr(LX,[(2,-6.1),(2.4,-6.5),rp("L1","2")],.2,f=R)
tr("+3V3",[(1.6,-2.45),(1.6,-4.2),rp("C5","1")],.2,f=R);tr("+3V3",[(1.6,-2.45),(2.2,-2.45)],.3,f=R)
via("+3V3",1.6,-2.45,.5,.3,R);via("+3V3",2.2,-2.45,.5,.3,R)
tr("GND",[(2.4,-3.45),(2.4,-4.4),rp("C5","2"),rp("C27","2")],.2,f=R)
tr("GND",[rp("C5","2"),(3.05,-4.75)],.4,f=R);tr("GND",[rp("C27","2"),(3.05,-5.45)],.4,f=R);tr("GND",[(3.05,-4.75),(3.05,-5.45)],.4,f=R)
via("GND",3.05,-4.75,.5,.3,R);via("GND",3.05,-5.45,.5,.3,R)
tr("+1V1",[(1.2,-3.45),(1.2,-4.05),(.9,-4.35),(.9,-5.1),rp("C27","1")],.15,f=R)
tr("+1V1",[rp("C27","1"),(1.3,-6.2),rp("L1","1")],.5,f=R)
tr("+1V1",[rp("C27","1"),(.55,-5.5)],.4,f=R);via("+1V1",.45,-5.25,.5,.3,R);via("+1V1",.45,-5.9,.5,.3,R);tr("+1V1",[(.45,-5.25),(.45,-5.9)],.4,f=R)
tr(AV,[(2.8,-3.45),(2.8,-3.6),(3.6,-4.4),(3.6,-4.93),rp("C26","1")],.15,f=R);tr(AV,[rp("C26","1"),rp("R16","2")],.2,f=R)
tr("GND",[rp("C26","2"),(4.2,-4.2),(3.85,-3.85)],.3,f=R);via("GND",3.85,-3.85,.5,.3,R)
# USB data, past the regulator to the series resistors
tr("/USB_DM",[(58.2,30.45),(58.2,30.95),(59.05,31.8)],.15);tr("/USB_DP",[(58.6,30.45),(58.6,30.9),(59.4,31.7)],.15)
tr("/USB_DM",[(59.05,31.8),(59.05,33.5),(58.4,34.15),pad("R8","2")],.2);tr("/USB_DP",[(59.4,31.7),(59.4,35),(60.2,35.8),pad("R7","2")],.2)
# USB data from the connector through U2 to the resistors: all on top, no crossings
cn,cp=net("J1","B7"),net("J1","A6");rn,rp_=net("R8","1"),net("R7","1")
assert (net("U2","3"),net("U2","4"),net("U2","1"),net("U2","6"))==(rn,cn,rp_,cp)
ya=pad("J1","B7")[1];yb,yt=pad("U2","5")[1],pad("U2","2")[1]
tr(cn,[(57.65,ya),(57.65,59.0),(57.45,58.8),(57.45,yb)],.2);tr(cn,[(57.65,ya),(57.65,61.35),(57.85,61.55),(58.45,61.55),(58.65,61.35),(58.65,ya)],.15)
tr(cp,[(58.15,ya),(58.15,59.75),(58.2,59.7),(59.15,59.7)],.15);tr(cp,[(59.15,ya),(59.15,59.0),(59.35,58.8),(59.35,yb)],.2)
tr(rn,[(57.45,yt),(57.45,52.9),(58.4,51.95),pad("R8","1")],.2);tr(rp_,[(59.35,yt),(59.35,52.5),(58.8,51.95),(58.8,42.6),(60.2,41.2),pad("R7","1")],.2)
tr("GND",[(58.4,yt),(58.4,53.4)],.4);via("GND",58.4,53.4,.5,.3)
tr("VBUS",[(58.4,yb),(58.4,56.3),(58.7,56.0),(60.4,56.0)],.4)
# 12 V input chain, wide
nj,nq=net("J2","1"),net("F1","2")
for x in(6.0,7.0,8.0,9.0):
    for y in(33.2,34.3):via("+12V",x,y,.8,.4)
via("+12V",9.6,40.6,.8,.4);via("+12V",10.6,40.6,.8,.4);via("+12V",11.6,40.6,.8,.4)
for y in(28.4,29.4,30.4):via("GND",6.3,y,.8,.4)
tr("GND",[pad("D1","2"),(6.3,29.4)],1.5);tr("GND",[(6.3,28.4),(6.3,30.4)],.8)
gx,gy=pad("C1","2")
for k in(-1,0,1):via("GND",gx+k,gy+1.7,.8,.4)
tr("GND",[(gx-1,gy+1.7),(gx+1,gy+1.7)],.8);tr("GND",[(gx,gy),(gx,gy+1.7)],1.5)
# motor supply: pin 5 to both capacitors, then down to the 12 V plane
for i,x in enumerate((16.3,25.2)):
    U,Ca,Cb="U%d"%(5+i),"C%d"%(20+2*i),"C%d"%(21+2*i)
    a,c,d=pad(U,"5"),pad(Ca,"1"),pad(Cb,"1")
    tr("+12V",[a,(a[0],c[1]),c],.6);tr("+12V",[c,(d[0],c[1]-.4),d],1.0)
    for k in(-1.0,0,1.0):
        via("+12V",d[0]+k*.95,d[1]-1.75,.8,.4)
    tr("+12V",[(d[0]-.95,d[1]-1.75),(d[0]+.95,d[1]-1.75)],.8);tr("+12V",[(d[0],d[1]-1.75),d],1.5)
    J="J%d"%(3+i)
    for up,jp in(("6","1"),("8","2")):
        a,c=pad(U,up),pad(J,jp);n=net(U,up)
        tr(n,[a,(a[0],a[1]+1.25)],.6);yt=(38.1,35.6)[i];tr(n,[(a[0],a[1]+1.25),(a[0],yt),(c[0],yt+abs(c[0]-a[0])),c],1.0)
# stepper outputs, sense resistors and supply
def T(x,y):return SX+x,SY+y
YS={"21":13.4,"24":12.4,"26":11.6,"1":10.6}
for sg,o1,o2,br,rs,vs,j1,j2 in((-1,"24","21","23","R19","22","2","1"),(1,"26","1","27","R26","28","3","4")):
    a=pad("U7",o1);c=pad("J5",j1);n=net("U7",o1)
    tr(n,[a,T(sg*.5,4.7),T(sg*.56,5.2)],.25);tr(n,[T(sg*.56,5.2),T(sg*.56,YS[o1]),(c[0],SY+YS[o1]+abs(c[0]-SX-sg*.56)),c],.8)
    a=pad("U7",o2);c=pad("J5",j2);n=net("U7",o2)
    tr(n,[a,T(sg*3.6,1.5)],.25);tr(n,[T(sg*3.6,1.5),T(sg*4.65,2.55)],.5);tr(n,[T(sg*4.65,2.55),T(sg*4.65,YS[o2]),(c[0],SY+YS[o2]+abs(c[0]-SX-sg*4.65)),c],.8)
    a=pad("U7",br);c=pad(rs,"1");n=net("U7",br)
    tr(n,[a,T(sg*1.0,4.4),T(sg*1.5,4.9),(SX+sg*1.7,c[1])],.25)
    a=pad("U7",vs);tr("+12V",[a,T(sg*1.5,3.3),T(sg*1.95,3.75)],.25)
    g2=pad(rs,"2")
    for k in(-.7,0,.7):via("GND",g2[0]+k,g2[1],.6,.3)
via("+12V",*T(2.2,4.0),.6,.3);tr("+12V",[T(1.95,3.75),T(2.2,4.0)],.4)
tr("+12V",[T(-1.95,3.75),pad("C24","1")],.4);
# --- planes
def zone(net_,layers,pts,pri=0,name="",clr=.2,f=P,conn=None,minw=.2):
    z=pn.ZONE(b);ls=pn.LSET()
    for l in layers:ls.AddLayer(l)
    z.SetLayerSet(ls);z.SetNet(nets[net_]);z.SetAssignedPriority(pri);z.SetZoneName(name);z.SetLocalClearance(mm(clr));z.SetMinThickness(mm(minw))
    o=z.Outline();o.NewOutline()
    for q in pts:o.Append(f(*q))
    z.SetThermalReliefGap(mm(.25));z.SetThermalReliefSpokeWidth(mm(.4))
    if conn is not None:z.SetPadConnection(conn)
    b.Add(z);return z
e=.5;full=[(e,e),(W-e,e),(W-e,H-e),(e,H-e)]
zone("GND",[pn.In1_Cu],full,0,"GND plane")
zone("+3V3",[pn.In2_Cu],full,0,"3V3 plane")
# 12 V input path as copper pours: jack, fuse, Q1, then D1, C1 and the vias to the inner 12 V plane
FULL=pn.ZONE_CONNECTION_FULL
zone(nj,[pn.F_Cu],[(7.0,42.4),(8.9,42.4),(8.9,47.4),(9.5,52.6),(14.6,52.6),(14.6,55.9),(7.0,55.9)],5,"12V jack",clr=.25,conn=FULL)
zone(nq,[pn.F_Cu],[(.6,39.2),(5.3,39.2),(5.3,42.3),(4.3,42.8),(4.3,46.9),(.6,46.9)],5,"12V fused",clr=.25,conn=FULL)
zone("+12V",[pn.F_Cu],[(.6,32.0),(9.8,32.0),(9.8,37.0),(9.0,38.0),(7.9,38.0),(7.9,36.2),(4.4,36.2),(4.4,38.5),(.6,38.5)],5,"12V input",clr=.25,conn=FULL)
zone("+12V",[pn.F_Cu],[(9.2,39.9),(13.6,39.9),(13.6,44.6),(9.2,44.6)],5,"12V bulk",clr=.25,conn=FULL)
PLANE12=[(e,32.0),(44.4,32.0),(44.4,39.6),(28,39.6),(28,46),(e,46)]
zone("+12V",[pn.In2_Cu],PLANE12,1,"12V plane",clr=.3)
b.SetFileName(OUT)
pn.SaveBoard(OUT,b)
# reports
bad=[]
L=[(r,f.GetCourtyard(pn.F_CrtYd)) for r,f in F.items()]
for i,(r1,c1) in enumerate(L):
    for r2,c2 in L[i+1:]:
        x=pn.SHAPE_POLY_SET(c1);x.BooleanIntersection(c2)
        if x.Area()>1e6:bad.append((r1,r2,round(x.Area()/1e12,3)))
print("courtyard overlaps:",bad);print("nets",len(nets),[n for n in nets if n.startswith('Net')])
