import sys, struct
import numpy as np
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

dec_path = sys.argv[1]
outdir = sys.argv[2]
d = open(dec_path, "rb").read()
print("dec size:", len(d))

# container: 0x20 header + body. body dir at body+0x40 (abs 0x60)
# parse module directory to slice modules exactly
HDR = 0x20
body_off = HDR
count, dirsize = struct.unpack_from(">II", d, body_off + 0x20)
print("modules:", count, "dirsize 0x%x" % dirsize)
mods = []
for i in range(count):
    off = body_off + 0x30 + i*32
    name = d[off:off+16].rstrip(b"\0").decode("ascii","replace")
    start, length = struct.unpack_from(">II", d, off+16)
    # start/length are body-relative; include trailing 2-byte CRC
    abs_start = body_off + start
    mods.append((name, abs_start, length))
    print("  %-18s file_off=0x%08x len=0x%08x (payload 0x%x + crc2)" % (name, abs_start, length, length-2))

import os
os.makedirs(outdir, exist_ok=True)
for name, abs_start, length in mods:
    payload = d[abs_start:abs_start+length-2]   # drop 2-byte CRC
    with open(os.path.join(outdir, name), "wb") as f:
        f.write(payload)
    print("wrote", name, len(payload), "bytes")

# --- base-address analysis on the main module b1480 ---
main = [m for m in mods if m[0].startswith("b1480")][0]
b = d[main[1]:main[1]+main[2]-2]
print("\n=== b1480 main module: %d bytes ===" % len(b))
print("first 64 bytes:")
for i in range(0,64,16):
    ch=b[i:i+16]
    print("  %04X  %s  |%s|"%(i," ".join("%02X"%x for x in ch),"".join(chr(x) if 32<=x<127 else "." for x in ch)))

# treat first 8 words as a vector table (ARM); common Nikon base 0x90000000
words = [struct.unpack_from("<I", b, i*4)[0] for i in range(8)]
print("\nfirst 8 words:", [hex(w) for w in words])

bases = [0, 0x08000000, 0x10000000, 0x20000000, 0x40000000, 0x80000000, 0x90000000, 0x90200000, 0xA0000000]
w = np.frombuffer(b[:0x10000], dtype="<u4")
print("\npointer-like word counts in first 64KB per base:")
for base in bases:
    cnt = int(np.count_nonzero((w>=base)&(w<base+len(b))))
    print("  base 0x%08X : %d" % (base, cnt))

# check: if word[1..] are code pointers, disasm at (ptr-base)
mdA = Cs(CS_ARCH_ARM, CS_MODE_ARM)
mdT = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
for base in [0x90000000, 0x90200000, 0, 0x10000000]:
    print("\nbase 0x%08X : vector targets ->" % base)
    for wi in words[:6]:
        off = wi - base
        if 0 <= off < len(b)-16:
            # try thumb if low bit set
            md = mdT if (wi & 1) else mdA
            code = b[off & ~1: (off & ~1)+16]
            ins = list(md.disasm(code, off & ~1))[:3]
            txt = "; ".join("%s %s"%(i.mnemonic,i.op_str) for i in ins)
            print("    0x%08X -> off 0x%06X %s: %s" % (wi, off, "T" if wi&1 else "A", txt))
