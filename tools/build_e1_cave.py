"""
Build the clean code-cave E1 patch on a COPY. Original module untouched.
Logic per site: load CFG+0x38C word; if level byte (low 8 bits) != 0 (NR on),
clear it and set 3 (HIGH), preserving the long-exp byte; else leave it (Off respected).
"""
import sys
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
import capstone

BASE = 0x90000000
SRC = r'work/modules/b1480_113.bin'
DST = r'work/mods_e1/b1480_e1_cave.bin'
CAVE0 = 0x902E4078            # start of a 16264-byte zero run in the 0x90 RX image

ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)

# site VA, destination reg, return VA (instruction after the original 4-byte ldr.w)
sites = [
    (0x901503BC, 'r5', 0x901503C0),
    (0x90150516, 'r6', 0x9015051A),
    (0x90152F78, 'r5', 0x90152F7C),
]

def asm(code, addr):
    enc, cnt = ks.asm(code, addr)
    return bytes(enc)

data = bytearray(open(SRC, 'rb').read())
orig = bytes(data)

cave = CAVE0
patches = []   # (file_off, bytes, note)
report = []
for (site, reg, ret) in sites:
    # cave stub assembled at its address
    stub_src = (
        f"ldr.w {reg}, [r0, #0x38c]\n"
        f"tst.w {reg}, #0xff\n"
        f"itt ne\n"
        f"bicne {reg}, {reg}, #0xff\n"
        f"orrne {reg}, {reg}, #3\n"
        f"b.w #{hex(ret)}\n"
    )
    stub = asm(stub_src, cave)
    # site branch: replace the 4-byte ldr.w with b.w to the cave
    br = asm(f"b.w #{hex(cave)}", site)
    assert len(br) == 4, f"site branch not 4 bytes: {len(br)}"
    patches.append((site - BASE, br, f"site {site:#x} -> b.w {cave:#x}"))
    patches.append((cave - BASE, stub, f"cave {cave:#x} stub ({reg}, ret {ret:#x}) {len(stub)}B"))
    report.append((site, reg, ret, cave, stub_src.strip(), stub, br))
    cave += (len(stub) + 3) & ~3   # 4-byte align next cave

# apply
for off, b, note in patches:
    data[off:off+len(b)] = b

import os
os.makedirs('work/mods_e1', exist_ok=True)
open(DST, 'wb').write(data)

print("=== SITE BRANCHES + CAVE STUBS (capstone re-disassembly of what was written) ===")
for (site, reg, ret, cv, src, stub, br) in report:
    print(f"\n--- site {site:#x} (replace ldr.w {reg}) -> cave {cv:#x}, return {ret:#x} ---")
    for insn in cs.disasm(br, site):
        print(f"  site {insn.address:#x}: {insn.mnemonic} {insn.op_str}   [{' '.join('%02X'%x for x in br)}]")
    for insn in cs.disasm(stub, cv):
        print(f"  cave {insn.address:#x}: {insn.mnemonic} {insn.op_str}")

diff = sum(1 for a, b in zip(orig, data) if a != b)
print(f"\ntotal differing bytes vs original: {diff}")
print("original module untouched:", open(SRC, 'rb').read() == orig)
print("wrote:", DST)
