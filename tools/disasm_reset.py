#!/usr/bin/env python3
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read()
def foff(va): return va-VBASE+FBASE
def rd32(va): return struct.unpack_from("<I",data,foff(va))[0]

print("=== ARM vector handler table @0x90000020 ===")
names=["reset","undef","svc","pabt","dabt","rsvd","irq","fiq"]
for k in range(8):
    va=0x90000020+k*4; h=rd32(va)
    print(f"  {names[k]:6} -> 0x{h:08X}")
reset=rd32(0x90000020)

md=Cs(CS_ARCH_ARM, CS_MODE_ARM|CS_MODE_LITTLE_ENDIAN)
def show(lo, n, label):
    print(f"\n=== {label} @0x{lo:08X} ({n} insns, ARM) ===")
    code=data[foff(lo):foff(lo+n*4)]
    for ins in md.disasm(code, lo):
        extra=""
        if ins.mnemonic.startswith("ldr") and "[pc" in ins.op_str:
            try:
                base=(ins.address+8)&~3  # ARM pc = addr+8
                imm=int(ins.op_str.split("#")[-1].rstrip("]"),0)
                extra=f"   ; =0x{rd32(base+imm):08X}"
            except Exception: pass
        print(f"  0x{ins.address:08X}  {ins.mnemonic:10} {ins.op_str}{extra}")

show(reset & ~1, 64, "RESET handler")
