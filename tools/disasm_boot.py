#!/usr/bin/env python3
# Disassemble the boot/scatter region to understand the ROM->RAM copy mechanism.
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read()
def foff(va): return va-VBASE+FBASE
def rd32(va): return struct.unpack_from("<I",data,foff(va))[0]

# 1) look at the reset vector area
print("=== words at 0x90000000 (vector/header) ===")
for k in range(8):
    va=VBASE+k*4
    print(f"  0x{va:08X}: 0x{rd32(va):08X}")

# 2) disassemble around the identified scatter region 0x903020EC
def show(lo,hi,mode,label):
    md=Cs(CS_ARCH_ARM, mode|CS_MODE_LITTLE_ENDIAN); md.detail=False
    print(f"\n=== disasm [{label}] 0x{lo:08X}..0x{hi:08X} ({'THUMB' if mode==CS_MODE_THUMB else 'ARM'}) ===")
    code=data[foff(lo):foff(hi)]
    for ins in md.disasm(code, lo):
        # annotate literal loads
        extra=""
        if ins.mnemonic.startswith("ldr") and "[pc" in ins.op_str:
            try:
                base=(ins.address+4)&~3
                # parse #imm
                imm=int(ins.op_str.split("#")[-1].rstrip("]"),0)
                val=rd32(base+imm); extra=f"   ; =0x{val:08X}"
            except Exception: pass
        print(f"  0x{ins.address:08X}  {ins.mnemonic:8} {ins.op_str}{extra}")

show(0x903020C0,0x903021F0,CS_MODE_THUMB,"scatter region (thumb)")
