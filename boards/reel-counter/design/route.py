#!/usr/bin/env python3
"""Exports the placed board to route.cpp and brings its tracks back. Usage: route.py out board.kicad_pcb geo.txt | route.py in board.kicad_pcb routes.txt"""
import pcbnew as pn,sys
OX,OY,W,H=100,60,80,68
mode,B,F=sys.argv[1:4];b=pn.LoadBoard(B);mm=pn.FromMM
X=lambda v:round(pn.ToMM(v.x)-OX,4);Y=lambda v:round(pn.ToMM(v.y)-OY,4)
if mode=="in":
    n={k:b.FindNet(k) for k in map(str,b.GetNetsByName().keys())}
    for l in open(F):
        q=l.split("|") if "|" in l else l.split();nm=q[1].replace("~"," ");g=list(map(float,q[2:]))
        if q[0]=="via":
            v=pn.PCB_VIA(b);v.SetPosition(pn.VECTOR2I(mm(OX+g[0]),mm(OY+g[1])));v.SetWidth(mm(g[2]));v.SetDrill(mm(.3));v.SetNet(n[nm]);b.Add(v)
        else:
            t=pn.PCB_TRACK(b);t.SetLayer(pn.B_Cu if g[0] else pn.F_Cu);t.SetStart(pn.VECTOR2I(mm(OX+g[1]),mm(OY+g[2])));t.SetEnd(pn.VECTOR2I(mm(OX+g[3]),mm(OY+g[4])));t.SetWidth(mm(g[5]));t.SetNet(n[nm]);b.Add(t)
    pn.SaveBoard(B,b);sys.exit()
nets=[str(k) for k in b.GetNetsByName().keys() if str(k)];ix={k:i for i,k in enumerate(nets)}
out=["%g %g"%(W,H)]
VIA=float(sys.argv[4]) if len(sys.argv)>4 else .6
WD={"VBUS":(.5,.2,.15),"+3V3":(.3,.2,.15),"+1V1":(.3,.2,.15),"+12V":(.8,.25,.2),"GND":(.3,.2,.15)}
PL={"GND":1,"+3V3":2,"+12V":3}
for k in nets:
    w,neck,c=WD.get(k,(.2,.15 if 0 else .2,.15))
    if any(s in k for s in("J3-","J4-","J5-","F1-","Q1-D")):w,neck,c=.8,.3,.2
    out.append("net %s %g %g %g %g %d"%(k.replace(" ","~"),w,c,neck,VIA,PL.get(k,0)))
items=[]
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute()==pn.PAD_ATTRIB_NPTH:
            items.append([-1,3,3,3.35 if p.GetDrillSize().x>3e6 else p.GetDrillSize().x/2e6,[pn.VECTOR2I(p.GetPosition().x,p.GetPosition().y)],p]);continue
        ly=3 if p.GetAttribute()==pn.PAD_ATTRIB_PTH else (1 if p.GetLayerSet().Contains(pn.F_Cu) else 0)|(2 if p.GetLayerSet().Contains(pn.B_Cu) else 0)
        if not ly:continue
        poly=pn.SHAPE_POLY_SET();p.TransformShapeToPolygon(poly,pn.F_Cu if ly&1 else pn.B_Cu,0,mm(.005),pn.ERROR_OUTSIDE);o=poly.Outline(0)
        items.append([ix.get(p.GetNetname(),-1),ly,0,0,[pn.VECTOR2I(o.CPoint(i).x,o.CPoint(i).y) for i in range(o.PointCount())],p])
for t in b.GetTracks():
    if t.Type()==pn.PCB_VIA_T:items.append([ix[t.GetNetname()],3,2,pn.ToMM(t.GetWidth(pn.F_Cu))/2,[t.GetPosition()],t])
    else:items.append([ix[t.GetNetname()],1 if t.GetLayer()==pn.F_Cu else 2,1,pn.ToMM(t.GetWidth())/2,[t.GetStart(),t.GetEnd()],t])
for z in b.Zones():
    if z.IsOnLayer(pn.F_Cu) and z.GetNetname():
        o=z.Outline().Outline(0);items.append([ix[z.GetNetname()],1,1,0,[pn.VECTOR2I(o.CPoint(i).x,o.CPoint(i).y) for i in range(o.PointCount())],z])
# clusters: items of one net that already touch
import math
def ds(a,c,q):
    dx,dy=c[0]-a[0],c[1]-a[1];l=dx*dx+dy*dy;t=max(0,min(1,((q[0]-a[0])*dx+(q[1]-a[1])*dy)/l)) if l else 0
    return math.hypot(q[0]-a[0]-t*dx,q[1]-a[1]-t*dy)
def inside(p,q):
    c=False
    for i in range(len(p)):
        a,d=p[i],p[i-1]
        if (a[1]>q[1])!=(d[1]>q[1]) and q[0]<(d[0]-a[0])*(q[1]-a[1])/(d[1]-a[1])+a[0]:c=not c
    return c
def dd(P,Q):
    d=1e9
    for A,Bb in((P,Q),(Q,P)):
        for q in A:
            if len(Bb)>2 and inside(Bb,q):return 0
            for i in range(len(Bb)):d=min(d,ds(Bb[i-1],Bb[i],q))
    return d
for i in items:i.append([(X(q),Y(q)) for q in i[4]])
by={}
for i in items:
    if i[0]>=0:by.setdefault(i[0],[]).append(i)
for L in by.values():
    par=list(range(len(L)))
    def fnd(a):
        while par[a]!=a:a=par[a]
        return a
    for a in range(len(L)):
        for c in range(a):
            if L[a][1]&L[c][1] and dd(L[a][6],L[c][6])<L[a][3]+L[c][3]+.001:par[fnd(a)]=fnd(c)
    rid={}
    for a in range(len(L)):L[a].append(rid.setdefault(fnd(a),len(rid)))
for i in items:out.append("item %d %d %d %d %g %d %s"%(i[0],i[1],i[2],i[7] if i[0]>=0 else 0,i[3],len(i[6])," ".join("%g %g"%q for q in i[6])))
# keep other nets out of the core regulator (both sides)
kx=[(54.4,29.9),(58.9,29.9),(58.9,35.7),(54.4,35.7)]
reg=[ix[k] for k in nets if k in("+1V1","GND","+3V3") or "VREG" in k]
PL12=[z for z in b.Zones() if z.GetZoneName()=="12V plane"][0].Outline().Outline(0)
pp=[(X(PL12.CPoint(i)),Y(PL12.CPoint(i))) for i in range(PL12.PointCount())]
out.append("plane %d "%len(pp)+" ".join("%g %g"%q for q in pp))
# the USB connector hangs over the edge; nothing may run between its shell and the edge
out.append("item -1 3 4 0 0 4 54 65 63 65 63 68 54 68")
out.append("item -1 2 4 0 0 4 55 30.6 58.2 30.6 58.2 35.6 55 35.6")
open(F,"w").write("\n".join(out)+"\n");print("clusters",sum(max(0,len({i[7] for i in L})-1) for L in by.values()))
