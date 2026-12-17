import sys, struct, os
import numpy as np
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

path = sys.argv[1]
outdir = sys.argv[2]
os.makedirs(outdir, exist_ok=True)
base = 0x90000000
d = open(path, "rb").read()
n = len(d)
def va(o): return base + o
def off(v): return v - base

mdA = Cs(CS_ARCH_ARM, CS_MODE_ARM); mdA.detail=False
mdT = Cs(CS_ARCH_ARM, CS_MODE_THUMB); mdT.detail=False

def find_all(needle, start=0):
    out=[]; pos=start
    while True:
        p=d.find(needle,pos)
        if p<0: break
        out.append(p); pos=p+1
    return out

# literal-pool references to a given VA (absolute pointer word)
def litrefs(target_va):
    return find_all(struct.pack("<I", target_va))

print("=== literal-pool references to key data VAs ===")
targets = {
    "CRC16_table 0x912CFF08": 0x912CFF08,
    "FirmwareChkLib.c str 0x900FF874": 0x900FF874,
    "A1480_??.BIN str 0x9128E11F": 0x9128E11F,
    "B1480_??.BIN str 0x9128E12C": 0x9128E12C,
    "FirmwareUpdateService 0x912D077C": 0x912D077C,
    "SHA round base 0x900FF888": 0x900FF888,
}
for name, tva in targets.items():
    refs = litrefs(tva)
    print("  %-34s %d refs: %s" % (name, len(refs), [hex(va(r)) for r in refs[:8]]))

def disasm_window(center_off, back=0x60, fwd=0x80, thumb=True):
    s = max(0, (center_off - back) & ~1)
    md = mdT if thumb else mdA
    code = d[s:center_off+fwd]
    out=[]
    for ins in md.disasm(code, va(s)):
        out.append("  0x%08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
    return out

# For each CRC-table ref, show the code just before the literal pool (the function using CRC)
print("\n=== code around CRC16-table references (Thumb) ===")
for r in litrefs(0x912CFF08)[:4]:
    print("-- literal @ 0x%08X --" % va(r))
    for line in disasm_window(r, back=0x50, fwd=0x10, thumb=True)[-24:]:
        print(line)
    print()

print("\n=== code around FirmwareChkLib.c string references (Thumb) ===")
for r in litrefs(0x900FF874)[:4]:
    print("-- literal @ 0x%08X --" % va(r))
    for line in disasm_window(r, back=0x50, fwd=0x10, thumb=True)[-24:]:
        print(line)
    print()

# --- crude function discovery: Thumb push {..,lr} prologues (B5xx) and ARM push {..,lr} (E92Dxxxx with lr) ---
print("\n=== function discovery (prologue scan) ===")
funcs=set()
# Thumb: 0xB5xx = push {..,lr}
h = np.frombuffer(d[:(n//2)*2], dtype="<u2")
idx = np.where((h & 0xFF00) == 0xB500)[0]
for i in idx:
    funcs.add(i*2)
# ARM: E92D4??? (stmfd sp!,{...,lr})
w = np.frombuffer(d[:(n//4)*4], dtype="<u4")
idxa = np.where((w & 0xFFFF4000) == 0xE92D4000)[0]
for i in idxa:
    funcs.add(i*4)
funcs = sorted(funcs)
print("  candidate function starts (prologue heuristic): %d" % len(funcs))
with open(os.path.join(outdir,"functions.txt"),"w") as f:
    f.write("# candidate function entry points (prologue heuristic), base 0x%08X\n" % base)
    f.write("# Thumb push{..,lr}=B5xx ; ARM stmfd sp!,{..,lr}=E92D4xxx\n")
    for o in funcs:
        f.write("0x%08X\n" % va(o))
print("  wrote functions.txt (%d entries)" % len(funcs))
