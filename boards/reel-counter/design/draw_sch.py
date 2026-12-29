#!/usr/bin/env python3
"""Fallback for kicad_edit plan_apply (needs Backplane KiCad): draws plan.json into ../reel-counter.kicad_sch.
Run only while the schematic is not open in KiCad. Verify afterwards with kicad-cli sch erc and kicad_edit audit/nets."""
import json,os,re,uuid,datetime
H=os.path.dirname(os.path.abspath(__file__));OUT=os.path.join(H,"..","reel-counter.kicad_sch")
LIBS=["/usr/share/kicad/symbols"];U=1.27
plan=json.load(open(os.path.join(H,"plan.json")))
NS=uuid.UUID("6f1d7a52-3f0c-4c57-9f5e-0d6f1b5a7c10");_n=[0]
def uid(k=None):
    _n[0]+=1;return str(uuid.uuid5(NS,k or "i%d"%_n[0]))
old=open(OUT).read();ROOT=re.search(r'\(uuid "([^"]+)"',old).group(1)
# --- s-expressions
def parse(s):
    t=re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+',s);st=[[]]
    for x in t:
        if x=="(":st.append([])
        elif x==")":e=st.pop();st[-1].append(e)
        else:st[-1].append(x)
    return st[0][0]
def dump(e,d=0):
    if isinstance(e,str):return e
    if all(isinstance(x,str) for x in e):return "("+" ".join(e)+")"
    o="(";first=True
    for x in e:
        if isinstance(x,str):o+=("" if first else " ")+x
        else:o+="\n"+"\t"*(d+1)+dump(x,d+1)
        first=False
    return o+"\n"+"\t"*d+")"
q=lambda s:'"'+str(s).replace("\\","\\\\").replace('"','\\"')+'"'
cache={};libs={}
def lib(name):
    if name in cache:return cache[name]
    l,n=name.split(":")
    if l not in libs:
        p=os.path.join(H,"..",l+".kicad_sym")
        if not os.path.exists(p):p=os.path.join(LIBS[0],l+".kicad_sym")
        libs[l]={e[1].strip('"'):e for e in parse(open(p).read()) if isinstance(e,list) and e[0]=="symbol"}
    e=libs[l][n];ext=next((x for x in e if isinstance(x,list) and x[0]=="extends"),None)
    if ext:
        b=json.loads(json.dumps(libs[l][ext[1].strip('"')]));bn=ext[1].strip('"')
        own={x[1]:x for x in e if isinstance(x,list) and x[0]=="property"}
        r=[]
        for x in b:
            if isinstance(x,list) and x[0]=="property" and x[1] in own:x=own.pop(x[1])
            if isinstance(x,list) and x[0]=="symbol":x[1]=q(x[1].strip('"').replace(bn,n,1))
            r.append(x)
        k=next((i for i,x in enumerate(r) if isinstance(x,list) and x[0]=="symbol"),len(r))
        e=r[:k]+list(own.values())+r[k:]
    e=json.loads(json.dumps(e));e[1]=q(name)
    pins={};box=[1e9,1e9,-1e9,-1e9]
    def g(a,b):box[0]=min(box[0],a);box[1]=min(box[1],b);box[2]=max(box[2],a);box[3]=max(box[3],b)
    for s in e:
        if isinstance(s,list) and s[0]=="symbol":
            for x in s:
                if not isinstance(x,list):continue
                if x[0]=="pin":
                    at=next(y for y in x if isinstance(y,list) and y[0]=="at");num=next(y for y in x if isinstance(y,list) and y[0]=="number")[1].strip('"')
                    pins[num]=(float(at[1])/U,-float(at[2])/U,int(float(at[3])))
                elif x[0]=="rectangle":
                    for y in x:
                        if isinstance(y,list) and y[0] in("start","end"):g(float(y[1])/U,-float(y[2])/U)
                elif x[0]=="polyline":
                    for y in x[1]:
                        if isinstance(y,list):g(float(y[1])/U,-float(y[2])/U)
    if box[0]>1e8:box=[-1,-1,1,1]
    cache[name]=(e,pins,box);return cache[name]
def rot(p,r):
    x,y=p
    for _ in range(int(r)//90):x,y=y,-x
    return (x,y)
ODIR={0:(-1,0),90:(0,1),180:(1,0),270:(0,-1)} # pin angle (into body) -> outward, y down
W=lambda s:0.86*len(s)
items=[];used={}
def f(v):return ("%.4f"%v).rstrip("0").rstrip(".")
def add(s):items.append(s)
def text_eff(size=1.27,bold=False,just=None,color=None,hide=False):
    return "(effects (font (size %s %s)%s%s)%s%s)"%(size,size," (bold yes)" if bold else ""," (color %s)"%color if color else ""," (justify %s)"%just if just else ""," (hide yes)" if hide else "")
COL=dict(red="194 0 0 1",orange="204 102 0 1",yellow="180 150 0 1",green="0 132 0 1",teal="0 128 128 1",blue="0 0 194 1",purple="120 0 170 1",magenta="180 0 120 1",brown="128 77 0 1",grey="100 100 100 1")
pw=[0]
def symbol(name,ref,value,x,y,r,props,fields,power=False):
    used[name]=1;e,pins,_=lib(name)
    s='(symbol (lib_id %s) (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) (uuid "%s")'%(q(name),f(x*U),f(y*U),r,"no" if power or ref.startswith(("TP","H")) else "yes","yes" if ref in plan["dnp"] else "no",uid("sym"+ref))
    for k,v,px,py,hide in fields:
        a=90 if r in(90,270) else 0
        s+='\n (property %s %s (at %s %s %d) %s)'%(q(k),q(v),f(px*U),f(py*U),a,text_eff(hide=hide))
    for n in pins:s+='\n (pin %s (uuid "%s"))'%(q(n),uid("pin"+ref+n))
    s+='\n (instances (project "reel-counter" (path "/%s" (reference %s) (unit 1)))))'%(ROOT,q(ref));add(s)
def build(b):
    """returns drawing closure list and extents in block units"""
    parts={p["ref"]:p for p in b["parts"]};ops=[];ext=[1e9,1e9,-1e9,-1e9]
    def g(x,y):ext[0]=min(ext[0],x);ext[1]=min(ext[1],y);ext[2]=max(ext[2],x);ext[3]=max(ext[3],y)
    def pin(s):
        r,n=s.split(".");p=parts[r];_,pins,_b=lib(p["lib"]);x,y,a=pins[n];ro=p.get("rot",0)
        dx,dy=rot((x,y),ro);o=rot(ODIR[a],ro);return p["at"][0]+dx,p["at"][1]+dy,o
    pt=lambda a:pin(a)[:2] if isinstance(a,str) else tuple(a)
    segs=[]
    def wire(a,c):
        if a!=c:segs.append((a,c));g(*a);g(*c)
    for w in b["wires"]:
        ps=[pt(a) for a in w]
        for a,c in zip(ps,ps[1:]):
            if a[0]!=c[0] and a[1]!=c[1]:m=(c[0],a[1]);wire(a,m);wire(m,c)
            else:wire(a,c)
    pinpts=[]
    for r,p in parts.items():
        e,pins,bx=lib(p["lib"]);ro=p.get("rot",0);seen=set()
        cs=[rot((bx[i],bx[j]),ro) for i in(0,2) for j in(1,3)]
        x0=p["at"][0]+min(c[0] for c in cs);x1=p["at"][0]+max(c[0] for c in cs);y0=p["at"][1]+min(c[1] for c in cs);y1=p["at"][1]+max(c[1] for c in cs)
        g(x0,y0);g(x1,y1)
        for n in pins:
            x,y,_=pin(r+"."+n)
            if (x,y) not in seen:seen.add((x,y));pinpts.append((x,y));g(x,y)
        cx,cy=(x0+x1)/2,(y0+y1)/2;v=p["value"];two=len(seen)==2;t=p.get("text")
        big=(x1-x0)>5 and len(seen)>4
        if not t:t="ic" if big or len(seen)>2 else("right" if ro in(0,180) else "split")
        if t=="right":R=(x1+1+W(r)/2,cy-.9);V=(x1+1+W(v)/2,cy+.9)
        elif t=="left":R=(x0-1-W(r)/2,cy-.9);V=(x0-1-W(v)/2,cy+.9)
        elif t=="above":R=(cx,y0-2.7);V=(cx,y0-1.1)
        elif t=="below":R=(cx,y1+1.2);V=(cx,y1+2.8)
        elif t=="split":R=(cx,y0-1.1);V=(cx,y1+1.2)
        else:R=(x0+W(r)/2,y0-1.1);V=(x1-W(v)/2,y0-1.1)
        if t=="ic":
            tops=[q_[0] for q_ in seen if q_[1]<y0]
            V=(max([x1-W(v)/2]+[a+1+W(v)/2 for a in tops]),y0-1.1)
            if tops:R=(min(x0+W(r)/2,min(tops)-1-W(r)/2),y0-1.1)
        for c,s in((R,r),(V,v)):g(c[0]-W(s)/2,c[1]-.8);g(c[0]+W(s)/2,c[1]+.8)
        ops.append(("sym",p,R,V))
    for a in b["power"]:
        net=a["net"];down=net=="GND"
        if "pin" in a:
            x,y,o=pin(a["pin"])
            if o[0]:
                st=a.get("stub",2);dr=a.get("drop",2);m=(x+o[0]*st,y);e=(m[0],y+(dr if down else -dr));wire((x,y),m);wire(m,e);x,y=e
        else:x,y=a["at"]
        ops.append(("pwr",net,x,y));g(x-2,y+(4 if down else -4));g(x+2,y)
    D=dict(right=0,top=90,left=180,bottom=270)
    for a in b["labels"]:
        if "pin" in a:
            x,y,o=pin(a["pin"]);st=a.get("stub",2);e=(x+o[0]*st,y+o[1]*st);wire((x,y),e);x,y=e
            d={(1,0):"right",(-1,0):"left",(0,-1):"top",(0,1):"bottom"}[o]
        else:(x,y),d=a["at"],a["dir"]
        L=len(a["net"])*.9;v=dict(right=(1,0),left=(-1,0),top=(0,-1),bottom=(0,1))[d];g(x+v[0]*L,y+v[1]*L)
        ops.append(("lab",a["net"],x,y,D[d]))
    for a in b["flags"]:ops.append(("flag",a[0],a[1]));g(a[0],a[1]-4)
    for a in b["nc"]:x,y,_=pin(a);ops.append(("nc",x,y))
    # split wires at every point something attaches in mid-run, then place junctions
    marks=set(pinpts)|{z for sg in segs for z in sg}|{(o[2],o[3]) for o in ops if o[0] in("pwr","lab")}|{(o[1],o[2]) for o in ops if o[0]=="flag"}
    ns=[]
    for a,c in segs:
        on=sorted({z for z in marks if min(a[0],c[0])<=z[0]<=max(a[0],c[0]) and min(a[1],c[1])<=z[1]<=max(a[1],c[1])})
        ns+=list(zip(on,on[1:]))
    segs=ns;att=[(o[2],o[3]) for o in ops if o[0]=="pwr"]+[(o[1],o[2]) for o in ops if o[0]=="flag"]
    cnt={}
    for a,c in segs:
        for z in(a,c):cnt[z]=cnt.get(z,0)+1
    for z in pinpts+att:
        if z in cnt:cnt[z]+=1
    for z in list(cnt):
        for a,c in segs:
            if z not in(a,c) and min(a[0],c[0])<=z[0]<=max(a[0],c[0]) and min(a[1],c[1])<=z[1]<=max(a[1],c[1]):cnt[z]+=2
    js=[z for z in cnt if cnt[z]>=3]
    return ops,segs,js,ext
def place(b,ops,segs,js,ext,bx,by,bw,bh):
    """bx,by box corner; content offset"""
    import math
    ox=math.ceil((bx+3-ext[0])/2)*2;oy=math.ceil((by+7-ext[1])/2)*2
    c=COL[b["color"]]
    add('(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default) (color %s)) (fill (type none)) (uuid "%s"))'%(f(bx*U),f(by*U),f((bx+bw)*U),f((by+bh)*U),c,uid()))
    add('(text %s (exclude_from_sim no) (at %s %s 0) %s (uuid "%s"))'%(q(b["title"]),f((bx+2)*U),f((by+2.6)*U),text_eff(2,True,"left",c),uid()))
    for a,z in segs:add('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))'%(f((a[0]+ox)*U),f((a[1]+oy)*U),f((z[0]+ox)*U),f((z[1]+oy)*U),uid()))
    for z in js:add('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid "%s"))'%(f((z[0]+ox)*U),f((z[1]+oy)*U),uid()))
    for o in ops:
        if o[0]=="sym":
            p=o[1];x,y=p["at"];X,Y=x+ox,y+oy
            fl=[("Reference",p["ref"],o[2][0]+ox,o[2][1]+oy,False),("Value",p["value"],o[3][0]+ox,o[3][1]+oy,False),("Footprint",p["fp"],X,Y,True),("Datasheet","",X,Y,True),("Description","",X,Y,True)]
            if p.get("mpn") not in(None,"N/A"):fl.append(("MPN",p["mpn"],X,Y,True))
            fl+=[(k,v,X,Y,True) for k,v in p.get("fields",{}).items()]
            symbol(p["lib"],p["ref"],p["value"],X,Y,p.get("rot",0),None,fl)
        elif o[0]=="pwr":
            pw[0]+=1;n,x,y=o[1],o[2]+ox,o[3]+oy;d=3.6 if n=="GND" else -3.4
            r="#PWR%03d"%pw[0];symbol("power:"+n,r,n,x,y,0,None,[("Reference",r,x,y,True),("Value",n,x,y+d,False),("Footprint","",x,y,True),("Datasheet","",x,y,True)],True)
        elif o[0]=="flag":
            pw[0]+=1;x,y=o[1]+ox,o[2]+oy;r="#FLG%03d"%pw[0]
            symbol("power:PWR_FLAG",r,"PWR_FLAG",x,y,0,None,[("Reference",r,x,y,True),("Value","PWR_FLAG",x,y-3.4,False),("Footprint","",x,y,True),("Datasheet","",x,y,True)],True)
        elif o[0]=="lab":
            add('(label %s (at %s %s %d) %s (uuid "%s"))'%(q(o[1]),f((o[2]+ox)*U),f((o[3]+oy)*U),o[4],text_eff(just="left bottom" if o[4] in(0,90) else "right bottom"),uid()))
        elif o[0]=="nc":add('(no_connect (at %s %s) (uuid "%s"))'%(f((o[1]+ox)*U),f((o[2]+oy)*U),uid()))
blocks={b["title"]:b for b in plan["blocks"]}
T=list(blocks)
cols=[["12 V MOTOR INPUT","USB-C","3.3 V SUPPLY","BUTTONS, LEDS, DEBUG"],["RP2354A MICROCONTROLLER (2 MB FLASH INSIDE)","RP2354A DECOUPLING"],[t for t in T if t.startswith("MOTOR")],["SPROCKET HOLE SENSOR A","SPROCKET HOLE SENSOR B","POCKET SENSOR HEAD","BAG SCANNER PORT (OPTIONAL)"]]
assert sorted(sum(cols,[]))==sorted(T)
x=16;bottoms=[]
for c in cols:
    B=[(blocks[t],)+build(blocks[t]) for t in c]
    w=max(e[4][2]-e[4][0] for e in B)+8;w=2*round(w/2+.5);y=16
    for b,ops,segs,js,ext in B:
        h=2*round((ext[3]-ext[1]+12)/2+.5);place(b,ops,segs,js,ext,x,y,w,h);y+=h+4
    bottoms.append((x,y,w));x+=w+4
print("used width",x,"bottoms",bottoms)
nx,ny=bottoms[2][0],max(bottoms[2][1],bottoms[3][1])+4
add('(text "DESIGN NOTES" (exclude_from_sim no) (at %s %s 0) %s (uuid "%s"))'%(f(nx*U),f(ny*U),text_eff(2,True,"left"),uid()))
for i,n in enumerate(plan["notes"]):add('(text %s (exclude_from_sim no) (at %s %s 0) %s (uuid "%s"))'%(q(n),f(nx*U),f((ny+4+2.6*i)*U),text_eff(1.5,False,"left"),uid()))
hd='(kicad_sch\n(version 20260306)\n(generator "eeschema")\n(generator_version "10.0")\n(uuid "%s")\n(paper "%s")\n(title_block (title %s) (date "%s") (rev %s) (comment 1 %s))\n'%(ROOT,plan["paper"],q(plan["title"]),datetime.date.today(),q(plan["rev"]),q(plan["comments"][0]))
ls="(lib_symbols\n"+"\n".join(dump(lib(n)[0],1) for n in used)+"\n)\n"
open(OUT,"w").write(hd+ls+"\n".join(items)+'\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n')
