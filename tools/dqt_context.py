#!/usr/bin/env python3
# Identify the subsystem around each JPEG quant-table pair by nearby ASCII.
import re
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
B=0xC0092
data=open(DEC,"rb").read()
def off(va): return va-0x90000000+B
def va(o):   return 0x90000000+(o-B)
rx=re.compile(rb"[ -~]{5,}")
for tag,center in (("A",0x9032AD34),("B",0x90334A08)):
    o=off(center); lo=max(0,o-0x3000); hi=min(len(data),o+0x3000)
    print(f"\n===== strings within +/-0x3000 of PAIR {tag} @0x{center:08X} =====")
    out=[]
    for m in rx.finditer(data,lo,hi):
        s=m.group().decode("ascii","replace")
        if any(c.isalpha() for c in s):
            out.append((va(m.start()),s))
    for a,s in out[:60]:
        d=a-center
        print(f"   0x{a:08X} ({'+' if d>=0 else '-'}0x{abs(d):04X}) {s!r}")
    print(f"   ({len(out)} strings total)")
