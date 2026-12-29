#!/usr/bin/env python3
"""Last step after routing: ground pours, clear areas, stitching vias, silkscreen, zone fill. Usage: finish.py board.kicad_pcb (routed, in the project folder: pcbnew resets the .kicad_pro when it saves a board loaded from elsewhere)"""
import pcbnew as pn,sys,math,time
t0=time.time();lap=lambda s:print('%.0fs %s'%(time.time()-t0,s),flush=True)
OX,OY,W,H=100,60,80,68
b=pn.LoadBoard(sys.argv[1]);mm=pn.FromMM;V=pn.VECTOR2I
P=lambda x,y:V(mm(OX+x),mm(OY+y))
F={f.GetReference():f for f in b.GetFootprints()}
GND=b.FindNet("GND")
HOLES=[(4,4),(76,4),(4,64),(76,64)]
at=lambda v:58.4<pn.ToMM(v.x)-OX<58.6 and 32<pn.ToMM(v.y)-OY<33.2
for t in list(b.GetTracks()):   # two regulator vias the router did not need
    if t.GetNetname()=='+1V1' and (at(t.GetStart()) or at(t.GetEnd())):b.Delete(t)
b.GetTitleBlock().SetTitle('Reel Counter Controller');b.GetTitleBlock().SetRevision('1');b.GetTitleBlock().SetDate('2026-12-29')
def poly(z,pts):
    o=z.Outline();o.NewOutline()
    for q in pts:o.Append(P(*q))
def layers(z,ls):
    s=pn.LSET()
    for l in ls:s.AddLayer(l)
    z.SetLayerSet(s)
def keep(ls,pts,name):
    z=pn.ZONE(b);z.SetIsRuleArea(True);layers(z,ls);z.SetDoNotAllowZoneFills(True);z.SetDoNotAllowTracks(False);z.SetDoNotAllowVias(False);z.SetDoNotAllowPads(False);z.SetDoNotAllowFootprints(False);z.SetZoneName(name);poly(z,pts);b.Add(z)
circ=lambda x,y,r:[(x+r*math.cos(i*math.pi/16),y+r*math.sin(i*math.pi/16)) for i in range(32)]
for i,(x,y) in enumerate(HOLES):keep([pn.F_Cu,pn.B_Cu],circ(x,y,3.7),"screw %d"%(i+1))
IND=[(55.3,33.0),(58.7,33.0),(58.7,35.4),(55.3,35.4)]
keep([pn.F_Cu,pn.In1_Cu,pn.In2_Cu,pn.B_Cu],IND,"inductor")
for l,n in((pn.F_Cu,"GND top"),(pn.B_Cu,"GND bottom")):
    z=pn.ZONE(b);layers(z,[l]);z.SetNet(GND);z.SetZoneName(n);z.SetAssignedPriority(0);z.SetLocalClearance(mm(.2));z.SetMinThickness(mm(.2))
    z.SetThermalReliefGap(mm(.25));z.SetThermalReliefSpokeWidth(mm(.35));z.SetIslandRemovalMode(pn.ISLAND_REMOVAL_MODE_ALWAYS);e=.4;poly(z,[(e,e),(W-e,e),(W-e,H-e),(e,H-e)]);b.Add(z)
FULL=pn.ZONE_CONNECTION_FULL
for r,pads in(("J1","A1"),("J1","A12"),("J1","B1"),("J1","B12"),("C15","2"),("U1","61"),("U5","9"),("U6","9"),("U7","29")):
    for p in F[r].Pads():
        if p.GetNumber()==pads:p.SetLocalZoneConnection(FULL)
# stitching vias on a loose 11 mm grid wherever nothing is near
obs=[]
for f in F.values():
    for p in f.Pads():obs.append((p,.5))
for t in b.GetTracks():obs.append((t,.45))
pour=[z.Outline() for z in b.Zones() if z.IsOnLayer(pn.F_Cu) and z.GetNetname() not in("GND","")]
bbs={}
def near(p,x,y):
    k=id(p)
    if k not in bbs:r=p.GetBoundingBox();bbs[k]=(pn.ToMM(r.GetLeft())-OX-1,pn.ToMM(r.GetTop())-OY-1,pn.ToMM(r.GetRight())-OX+1,pn.ToMM(r.GetBottom())-OY+1)
    q=bbs[k];return q[0]<x<q[2] and q[1]<y<q[3]
n=0
def free(x,y):
    if any(math.hypot(x-a,y-c)<4.4 for a,c in HOLES) or 54<x<59.4 and 29<y<36.2 or 54<x<63 and y>52.5 or 57.4<x<61 and y>40:return False
    q=P(x,y)
    if any(o.Contains(q) or o.Collide(q,mm(.5)) for o in pour):return False
    for i,m in obs:
        if not near(i,x,y):continue
        c=pn.SHAPE_CIRCLE(q,mm(.25+m-.25))
        for l in(pn.F_Cu,pn.B_Cu):
            if i.IsOnLayer(l) and i.GetEffectiveShape(l).Collide(c,0):return False
        if i.Type()==pn.PCB_PAD_T and i.GetDrillSize().x and math.hypot(pn.ToMM(i.GetPosition().x)-OX-x,pn.ToMM(i.GetPosition().y)-OY-y)<pn.ToMM(i.GetDrillSize().x)/2+.6:return False
    return True
g=11.0;y=1.5
while y<H-.8:
    x=1.5
    while x<W-.8:
        for dx,dy in((0,0),(.6,0),(-.6,0),(0,.6),(0,-.6),(1.1,1.1),(-1.1,1.1),(1.1,-1.1),(-1.1,-1.1)):
            a,c=x+dx,y+dy
            if .8<a<W-.8 and .8<c<H-.8 and free(a,c):
                v=pn.PCB_VIA(b);v.SetPosition(P(a,c));v.SetWidth(mm(.6));v.SetDrill(mm(.3));v.SetNet(GND);b.Add(v);obs.append((v,.45));n+=1;break
        x+=g
    y+=g
lap('vias')
# --- silkscreen
S=pn.F_SilkS
def rect(o,grow=0):
    r=o.GetBoundingBox();return (pn.ToMM(r.GetLeft())-OX-grow,pn.ToMM(r.GetTop())-OY-grow,pn.ToMM(r.GetRight())-OX+grow,pn.ToMM(r.GetBottom())-OY+grow)
hard=[]   # pads, holes, outlines, labels
for f in F.values():
    for p in f.Pads():hard.append(rect(p,.17))
    for d in f.GraphicalItems():
        if d.GetLayer()!=S:continue
        if d.Type()==pn.PCB_SHAPE_T and d.GetShape()==pn.SHAPE_T_SEGMENT:
            a,c=d.GetStart(),d.GetEnd();k=max(1,int(math.hypot(a.x-c.x,a.y-c.y)/5e5))
            for i in range(k+1):
                x=pn.ToMM(a.x+(c.x-a.x)*i/k)-OX;y=pn.ToMM(a.y+(c.y-a.y)*i/k)-OY;hard.append((x-.2,y-.2,x+.2,y+.2))
        else:hard.append(rect(d,.12))
for x,y in HOLES:hard.append((x-3.5,y-3.5,x+3.5,y+3.5))
soft=[rect(t) for t in b.GetTracks() if t.Type()==pn.PCB_VIA_T]
hit=lambda r,s:r[0]<s[2] and s[0]<r[2] and r[1]<s[3] and s[1]<r[3]
def label(s,x,y,h=.9,rot=0,th=None):
    t=pn.PCB_TEXT(b);t.SetText(s);t.SetLayer(S);t.SetTextSize(V(mm(h),mm(h)));t.SetTextThickness(mm(th or max(.15,h*.15)));t.SetTextAngleDegrees(rot);t.SetPosition(P(x,y));b.Add(t)
    r=rect(t,.05);bad=[q for q in hard if hit(r,q)]
    if bad:print("label",s,"touches",len(bad),bad[0])
    if r[0]<.3 or r[1]<.3 or r[2]>W-.3 or r[3]>H-.3:print("label",s,"near edge",r)
    hard.append(r)
exec(open(__file__.replace("finish.py","labels.py")).read())
SZ,TH=.8,.15
todo=[]
FIXED={"C27":(58.85,32.6,.65),"L1":(57.0,36.05,SZ)}      # names that must sit beside their own part: x, y, height
for r,f in F.items():
    t=f.Reference()
    if r in FIXED:
        x,y,h=FIXED[r];t.SetLayer(S);t.SetVisible(True);t.SetTextSize(V(mm(h),mm(h)));t.SetTextThickness(mm(TH));t.SetHorizJustify(0);t.SetVertJustify(0);t.SetTextAngleDegrees(0);t.SetPosition(P(x,y));hard.append(rect(t,.05))
for r,f in F.items():
    t=f.Reference()
    if r in FIXED:continue
    if r.startswith("H") or r.startswith("LOGO"):t.SetVisible(False);continue
    t.SetLayer(S);t.SetVisible(True);t.SetTextSize(V(mm(SZ),mm(SZ)));t.SetTextThickness(mm(TH));t.SetHorizJustify(0);t.SetVertJustify(0);t.SetKeepUpright(True)
    xs=[rect(p) for p in f.Pads()]+[rect(d) for d in f.GraphicalItems() if d.GetLayer()==S]
    B=(min(q[0] for q in xs),min(q[1] for q in xs),max(q[2] for q in xs),max(q[3] for q in xs))
    c=[];hd=[s for s in hard if s[0]<B[2]+6 and s[2]>B[0]-6 and s[1]<B[3]+6 and s[3]>B[1]-6]
    w,h=.86*len(r)*SZ+.1,SZ+.12
    for rot,(tw,th) in((0,(w,h)),(90,(h,w))):
        for ga in(.12,.25,.45,.7,1.0,1.4,1.9,2.5):
            for k in(0,-.25,.25,-.5,.5,-.75,.75,-1,1):
                cx,cy=(B[0]+B[2])/2,(B[1]+B[3])/2;sx,sy=(B[2]-B[0]+tw)/2,(B[3]-B[1]+th)/2
                for x,y in((cx+k*sx,B[1]-ga-th/2),(cx+k*sx,B[3]+ga+th/2),(B[0]-ga-tw/2,cy+k*sy),(B[2]+ga+tw/2,cy+k*sy)):
                    q=(x-tw/2,y-th/2,x+tw/2,y+th/2)
                    if q[0]<.4 or q[1]<.4 or q[2]>W-.4 or q[3]>H-.4 or any(hit(q,s) for s in hd):continue
                    c.append((ga*2+abs(k)*.8+(.25 if rot else 0)+.5*sum(hit(q,s) for s in soft),rot,x,y,q))
    # inside a big outline is fine for connectors and buttons
    c.sort();todo.append([r,t,c[:160]])
while todo:
    todo.sort(key=lambda e:len(e[2]));r,t,c=todo.pop(0)
    if not c:print("no room for",r);t.SetVisible(False);continue
    _,rot,x,y,q=c[0];t.SetTextAngleDegrees(rot);t.SetPosition(P(x,y))
    for e in todo:e[2]=[k for k in e[2] if not hit(k[4],q)]
lap('names')
pn.ZONE_FILLER(b).Fill(b.Zones())
b.SetFileName(sys.argv[1]);pn.SaveBoard(sys.argv[1],b);lap("%d stitching vias"%n)
