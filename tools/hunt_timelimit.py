#!/usr/bin/env python3
# Hunt the movie record time-limit constant. The bitrate table ended ~0x90335D68.
# Look for a duration/frame-count structure near the movie config region.
import struct
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read()
def foff(va): return va-VBASE+FBASE
def u32(va): return struct.unpack_from("<I",data,foff(va))[0]
def u16(va): return struct.unpack_from("<H",data,foff(va))[0]

def dump(lo,hi,label):
    print(f"\n=== {label}  0x{lo:08X}..0x{hi:08X} ===")
    va=lo
    while va<hi:
        vals=[u32(va+k*4) for k in range(6)]
        # annotate interesting duration-ish values
        tags=[]
        for v in vals:
            if v in (600,1200,1799,1800,2400,3600,300,900,29,30,1500): tags.append(str(v))
        line=" ".join(f"{v:>10}" for v in vals)
        print(f"  0x{va:08X}: {line}   {('<-- '+','.join(tags)) if tags else ''}")
        va+=24

# region right after the bitrate table (bitrate table ran 0x90335B00..~0x90335D68)
dump(0x90335D60,0x90335F00,"post-bitrate config")
dump(0x90335F00,0x90336080,"further config (1800 was flagged here)")
# context before the movie-mode table 0x9030F040 (600 flagged @0x9030E184)
dump(0x9030E120,0x9030E220,"pre-movie-table (600 flagged @0x9030E184)")

# broad scan of the movie section for duration constants, show counts + locations
print("\n=== duration-constant scan in 0x9030C000..0x90337000 ===")
TARGETS={"600(10min)":600,"1200(20min)":1200,"1799(29:59)":1799,"1800(30min)":1800,
         "300(5min)":300,"17982(10min@29.97 frames)":17982,"35964(20min@29.97)":35964,
         "36000":36000,"18000":18000,"600000ms":600000,"1200000ms":1200000}
for name,val in TARGETS.items():
    pat=struct.pack("<I",val); hits=[]; i=foff(0x9030C000); end=foff(0x90337000)
    while True:
        j=data.find(pat,i,end)
        if j<0: break
        hits.append(VBASE+(j-FBASE)); i=j+1
    if hits:
        print(f"  {name:>26}: {len(hits)}x  "+", ".join(f"0x{h:08X}" for h in hits[:8]))
