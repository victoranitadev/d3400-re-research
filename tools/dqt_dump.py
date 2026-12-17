#!/usr/bin/env python3
# Decode the two JPEG quant-table regions and their surroundings.
import struct
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
B=0xC0092
data=open(DEC,"rb").read()
def off(va): return va-0x90000000+B
def va(o):   return 0x90000000+(o-B)

STD_LUMA=[16,11,10,16,24,40,51,61,12,12,14,19,26,58,60,55,14,13,16,24,40,57,69,56,
 14,17,22,29,51,87,80,62,18,22,37,56,68,109,103,77,24,35,55,64,81,104,113,92,
 49,64,78,87,103,121,120,101,72,92,95,98,112,100,103,99]
STD_CHROMA=[17,18,24,47,99,99,99,99,18,21,26,66,99,99,99,99,24,26,56,99,99,99,99,99,
 47,66,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,
 99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99]

def grid(o):
    b=data[o:o+64]
    rows=[" ".join(f"{x:3}" for x in b[r*8:r*8+8]) for r in range(8)]
    return b, rows

pairs=[("A",0x9032AD34,0x9032AD74),("B",0x90334A08,0x90334A48)]
for tag,lva,cva in pairs:
    print(f"\n===== PAIR {tag}: luma@0x{lva:08X} chroma@0x{cva:08X} =====")
    lb,lr=grid(off(lva)); cb,cr=grid(off(cva))
    print(" LUMA %s" % ("== STD Annex-K" if list(lb)==STD_LUMA else "(differs)"))
    for r in lr: print("   ",r)
    print(" CHROMA %s" % ("== STD Annex-K" if list(cb)==STD_CHROMA else "(differs)"))
    for r in cr: print("   ",r)
    # context: 32 bytes before luma, and bytes between chroma-end and +0x80
    pre=off(lva)
    print(" 32B before luma @0x%08X:"%va(pre-32),
          data[pre-32:pre].hex(" "))
    post=off(cva)+64
    print(" 64B after chroma @0x%08X:"%va(post),
          data[post:post+64].hex(" "))

# Are there MORE quant-table-shaped 64B blocks clustered around these two?
# Scan 0x9032A000..0x90336000 for 64-byte windows starting with a small byte and
# looking table-ish, to see how many quality tiers are stored.
print("\n===== cluster scan 0x9032A800..0x90335C00 =====")
lo,hi=off(0x9032A800),off(0x90335C00)
i=lo; seen=[]
while i<hi-64:
    w=data[i:i+64]
    if 1<=w[0]<=32 and all(1<=x<=255 for x in w) and w[0]<=w[7]+8 \
       and sum(1 for a,b in zip(w,w[1:]) if b>=a-1)>=50:
        seen.append(i); i+=64; continue
    i+=1
print(f"  {len(seen)} table-ish 64B windows:")
for o in seen:
    print(f"    @0x{va(o):08X}  first8={list(data[o:o+8])}")
