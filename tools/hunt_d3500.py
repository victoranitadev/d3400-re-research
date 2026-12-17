#!/usr/bin/env python3
# Value-signature hunts for the D3500-proven mods on the D3400 image.
# Reads work/D3400_0113.dec as DATA only. Targets:
#   (1) JPEG DQT quantization tables  (D3500 "DQT=1" max-quality mod)
#   (2) Kelvin WB range / ladder       (D3500 2500-10000K, 31 steps)
#   (3) Movie record time-limit        (#1 "no limit")
import struct, sys

DEC = r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
B1480_BASE_OFF = 0xC0092          # file off of VA 0x90000000 in b1480
def va(off):  # file offset -> b1480 VA (only meaningful inside b1480 span)
    return 0x90000000 + (off - B1480_BASE_OFF)

data = open(DEC, "rb").read()
N = len(data)
print(f"[.dec] {N} bytes ({N/1e6:.2f} MB)\n")

# ---------------------------------------------------------------------------
# (1) JPEG quantization tables.
# Standard JPEG Annex-K luminance table (first row of the 8x8, zig/raster):
LUMA_K  = bytes([16,11,10,16,24,40,51,61, 12,12,14,19,26,58,60,55])
CHROMA_K= bytes([17,18,24,47,99,99,99,99, 18,21,26,66,99,99,99,99])
print("=== (1) JPEG DQT tables ===")
for name, sig in (("Annex-K luma", LUMA_K), ("Annex-K chroma", CHROMA_K)):
    i = 0; hits = []
    while True:
        j = data.find(sig, i)
        if j < 0: break
        hits.append(j); i = j+1
    print(f"  {name:14} sig{len(sig)}B : {len(hits)} hit(s) " +
          ", ".join(f"@0x{h:06X}(VA~0x{va(h):08X})" for h in hits[:8]))

# All-ones 64-run (DQT=1 == quantizer all 1 => max quality). Look for >=64 0x01.
print("  all-0x01 runs >=64 :", end=" ")
runs=[]; i=0
while i < N-64:
    if data[i]==1:
        k=i
        while k<N and data[k]==1: k+=1
        if k-i>=64: runs.append((i,k-i))
        i=k
    else:
        i+=1
print(f"{len(runs)} found " + ", ".join(f"@0x{o:06X}(len{l})" for o,l in runs[:10]))

# Generic 8x8 quant-matrix shape: 64 bytes, all 1..255, generally non-decreasing
# along the first row and growing toward DC's opposite corner. Scan for 64-byte
# windows that look like a quant table: byte[0] small (1..32), monotone-ish rise.
def looks_like_qtable(b):
    if len(b)!=64: return False
    if not all(1<=x<=255 for x in b): return False
    row0=b[0:8]
    # first row should be weakly increasing and start low
    if not (1<=row0[0]<=40): return False
    inc=sum(1 for a,bb in zip(row0,row0[1:]) if bb>=a-2)
    return inc>=6
qcand=[]
# only scan plausible data regions to keep it quick: whole image, step 1 is heavy;
# step through but only test windows beginning with a small byte.
i=0
while i < N-64:
    if 1<=data[i]<=40 and data[i+1] in range(1,60):
        w=data[i:i+64]
        if looks_like_qtable(w):
            qcand.append(i)
            i+=64; continue
    i+=1
print(f"  generic q-table-shaped 64B windows: {len(qcand)} "
      + ("(showing first 12) " if qcand else "")
      + ", ".join(f"0x{o:06X}" for o in qcand[:12]))

# ---------------------------------------------------------------------------
# (2) Kelvin WB.
print("\n=== (2) Kelvin WB (2500..10000K) ===")
def count_val(val, width):
    fmt = "<H" if width==2 else "<I"
    pat = struct.pack(fmt, val)
    i=0; hits=[]
    while True:
        j=data.find(pat,i)
        if j<0: break
        if width==2 or (j%1==0): hits.append(j)
        i=j+1
    return hits
for val in (2500, 10000, 5000, 5560, 400, 100):  # incl mired(2500)=400, mired(10000)=100
    for w in (2,4):
        h=count_val(val,w)
        if 0<len(h)<=40:
            print(f"  {val:>6} u{w*8:<2}: {len(h):>3} hit(s)  " +
                  ", ".join(f"0x{x:06X}" for x in h[:10]))
# Look for a 2500..10000 ladder: find any position with u16 2500 followed within
# 256 bytes by u16 10000 (table bounds), or an arithmetic run of ~31 u16 rising
# from ~2500 to ~10000.
print("  -- scan for rising u16 ladder 2400..10200, len>=10 --")
i=0; ladders=[]
while i < N-4:
    v=struct.unpack_from("<H",data,i)[0]
    if 2400<=v<=2800:
        seq=[v]; k=i+2
        while k<N-2:
            nv=struct.unpack_from("<H",data,k)[0]
            if nv>seq[-1] and nv-seq[-1]<=600 and nv<=10300:
                seq.append(nv); k+=2
            else: break
        if len(seq)>=10 and seq[-1]>=8000:
            ladders.append((i,len(seq),seq[0],seq[-1]))
            i=k; continue
    i+=2
for o,l,a,b in ladders[:12]:
    print(f"     @0x{o:06X}(VA~0x{va(o):08X}) len{l} {a}..{b}")
print(f"     total ladders: {len(ladders)}")

# ---------------------------------------------------------------------------
# (3) Movie record time-limit.
print("\n=== (3) Movie record time-limit ===")
# Candidate encodings of 20:00 / 10:00 / 29:59 / 4GB etc.
cands = {
 "600s(10min)":600, "1200s(20min)":1200, "1799s(29:59)":1799, "1800s":1800,
 "600000ms":600000, "1200000ms":1200000, "240000ms(4min)":240000,
 "4096MB":4096, "4293918720(4GB-)":4293918720, "29":29, "10":10, "20":20,
}
for name,val in cands.items():
    for w in (2,4):
        try: pat=struct.pack("<H" if w==2 else "<I", val)
        except struct.error: continue
        hits=[]; i=0
        while True:
            j=data.find(pat,i)
            if j<0: break
            hits.append(j); i=j+1
        # focus near movie tables: VA 0x9030F040 and 0x90335B00
        movie_off = [0x9030F040-0x90000000+B1480_BASE_OFF,
                     0x90335B00-0x90000000+B1480_BASE_OFF]
        near=[h for h in hits if any(abs(h-m)<0x1200 for m in movie_off)]
        if near:
            print(f"  {name:>18} u{w*8:<2}: {len(near)} near-movie "
                  + ", ".join(f"0x{x:06X}(VA~0x{va(x):08X})" for x in near[:8])
                  + f"   (total {len(hits)})")
print("\n[done]")
