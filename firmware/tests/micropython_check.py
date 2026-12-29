"""Runs the counting code under real MicroPython: micropython firmware/tests/micropython_check.py firmware"""
import sys,time
F=sys.argv[1]; sys.path.insert(0,F)
from reelmachine import Machine
import tmc
compile(open(F+"/main.py").read(),"main.py","exec"); print("main.py compiles", sys.implementation.version)
import json; print("scan message:", json.dumps({"code":"[)>\x1e06\x1d1PX\x04"}))
L=30*4.0
class Hw:
    t=0;x=-8.0;mot=0.0;v=0.0;out=[];n=0
    def ms(s):return s.t
    def f(s,x):
        if x<0 or x>L:return 5535
        return 5535 if abs((x-4)%4-(4 if (x-4)%4>2 else 0))<.75 else 62000
    def raw_a(s):return s.f(s.x)
    def raw_b(s):return s.f(s.x-13)
    def raw_pocket(s):return 60000
    def volts(s):return 12
    def mm(s):return s.mot
    def run(s,v):s.v=v
    def reels(s,on):pass
    def button(s):return False
    def send(s,m):s.out.append(m)
    def messages(s):return []
h=Hw();m=Machine(h);m.clear();t0=time.ticks_us()
while h.t<20000:
    h.t+=1;h.mot+=h.v/1000;h.x+=(h.v if h.x>60.5 else 45)/1000;m.tick()
r=[o for o in h.out if o["type"]=="result"];print(r);assert r[0]["parts"]==30
print("us per ms-step here:",(time.ticks_us()-t0)/20000)
