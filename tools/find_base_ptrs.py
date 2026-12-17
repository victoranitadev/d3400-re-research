#!/usr/bin/env python3
# Find pointer-literals in the NEIGHBOURHOOD of the known video tables, to see
# what base+offset the code uses to reach them (the exact address never appears).
import struct
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read(); N=len(data)
def foff(va): return va-VBASE+FBASE
def va_of(o): return VBASE+(o-FBASE)

TABLES={"movie-mode 0x9030F040":0x9030F040,
        "bitrate 0x90335B00":0x90335B00,
        "JPEG-DQT 0x9032AD34":0x9032AD34}
# collect every 4-aligned dword that falls in a wide window around the tables
WIN_LO=0x9030C000; WIN_HI=0x90340000
hits={}  # value -> list of file offsets where that dword literal sits
o=FBASE - (FBASE%4)
while o < N-4:
    v=struct.unpack_from("<I",data,o)[0]
    if WIN_LO<=v<WIN_HI:
        hits.setdefault(v,[]).append(o)
    o+=4
print(f"{sum(len(x) for x in hits.values())} dword literals in [0x{WIN_LO:08X},0x{WIN_HI:08X}); "
      f"{len(hits)} distinct values\n")
# for each known table, show the nearest base pointers <= table within 0x800
for name,t in TABLES.items():
    print(f"=== {name} ===")
    near=sorted(v for v in hits if t-0x800 <= v <= t+0x80)
    if not near:
        print("   (no literal within -0x800..+0x80)")
    for v in near:
        locs=hits[v]
        # where are these literals? show the code VA that would load them
        exmpl=", ".join(f"@file0x{l:06X}(ptr-site VA~0x{va_of(l):08X})" for l in locs[:4])
        print(f"   base 0x{v:08X} (= table {'-' if v<=t else '+'}0x{abs(t-v):X}) x{len(locs)}  {exmpl}")
    print()
# also: dump the 20 most common literal values in the window (hot bases)
print("=== hottest base literals in window ===")
for v,locs in sorted(hits.items(), key=lambda kv:-len(kv[1]))[:20]:
    print(f"   0x{v:08X} x{len(locs)}")
