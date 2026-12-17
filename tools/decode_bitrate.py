#!/usr/bin/env python3
# Decode the FULL movie bitrate table @VA 0x90335B00 (28-byte records).
import struct
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read()
def foff(va): return va-VBASE+FBASE
TBL=0x90335B00
o=foff(TBL)
print(f"{'idx':>3} {'VA(rec)':>10} {'w':>5}x{'h':<5} {'fps':>8} {'gop':>4} "
      f"{'max Mbps':>9} {'tgt Mbps':>9} {'flag':>8}  max@VA")
recs=[]
for i in range(24):
    base=o+i*28
    w,h=struct.unpack_from("<HH",data,base)
    fn,fd,gop,bmax,btgt,flag=struct.unpack_from("<IIIIII",data,base+4)
    # stop when it stops looking like a movie record
    if not (w in (640,720,1280,1920) and h in (424,480,576,720,1080)):
        print(f"   -- stop at idx {i}: w={w} h={h} (not a movie record) --")
        break
    fps = fn/fd if fd else 0
    va_rec=TBL+i*28
    print(f"{i:>3} 0x{va_rec:08X} {w:>5}x{h:<5} {fps:8.2f} {gop:>4} "
          f"{bmax/1e6:9.1f} {btgt/1e6:9.1f} 0x{flag:06X}  0x{va_rec+0x10:08X}")
    recs.append((i,w,h,fps,bmax,btgt,va_rec))
print(f"\n{len(recs)} records decoded.")
# summarise: which are 1080 High-tier (the high-bitrate rows)
print("1080 rows and their max bitrate (High rows = the 42 Mbps ones):")
for i,w,h,fps,bmax,btgt,va in recs:
    if h==1080:
        tier="HIGH" if bmax>=40e6 else "norm" if bmax>=20e6 else "low"
        print(f"  idx{i:>2} 1080/{fps:.2f}p  max {bmax/1e6:.0f} tgt {btgt/1e6:.0f} [{tier}] "
              f"max@0x{va+0x10:08X} tgt@0x{va+0x14:08X}")
