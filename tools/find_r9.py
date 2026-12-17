#!/usr/bin/env python3
# Recover the r9/SB (static base) value the firmware loads at boot.
# Strategy: find every instruction that WRITES r9, resolve literal-pool loads.
# b1480: VA 0x90000000 -> .dec file off 0xC0092.
import struct
try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
    from capstone.arm import ARM_REG_R9, ARM_REG_SB, ARM_OP_REG, ARM_OP_MEM
    HAVE_CS=True
except Exception as e:
    HAVE_CS=False; print("no capstone:",e)

DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
FBASE=0xC0092; VBASE=0x90000000
data=open(DEC,"rb").read()
def foff(va): return va-VBASE+FBASE
def rd32(va):
    o=foff(va); return struct.unpack_from("<I",data,o)[0]

# ---- fast pre-filter: Thumb-2 LDR.W r9,[pc,#imm12]  bytes: DF F8 ?? 9? ----
print("=== LDR.W r9,[pc,#imm] literal loads (candidate SB bases) ===")
cands={}
i=foff(VBASE); end=foff(0x90380000)   # scan ~3.6MB of code/boot
while True:
    j=data.find(b"\xDF\xF8", i, end)
    if j<0: break
    hw1=struct.unpack_from("<H",data,j+2)[0]
    rt=(hw1>>12)&0xF
    if rt==9:
        imm12=hw1&0xFFF
        va=VBASE+(j-FBASE)
        pool=((va+4)&~3)+imm12
        try:
            val=rd32(pool)
            cands.setdefault(val,[]).append(va)
        except Exception: pass
    i=j+2
for val,locs in sorted(cands.items(), key=lambda kv:-len(kv[1])):
    region = ("RAM a1480 0x10000000" if 0x10000000<=val<0x11000000 else
              "b1480 0x90000000" if 0x90000000<=val<0x92000000 else
              "other")
    print(f"  r9 <- 0x{val:08X}  x{len(locs):<3} [{region}]  e.g. @VA 0x{locs[0]:08X}")

# ---- also MOVW/MOVT r9 pairs (another way to build a 32-bit base) ----
if HAVE_CS:
    print("\n=== MOV/MOVW/MOVT into r9 (capstone scan of boot region) ===")
    md=Cs(CS_ARCH_ARM, CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN); md.detail=True
    # boot/reset neighbourhood identified earlier: scatter-load @0x903020EC
    for lo,hi,label in ((0x90300000,0x90304000,"reset/scatter"),
                        (0x90000000,0x90002000,"vector/early")):
        code=data[foff(lo):foff(hi)]
        for ins in md.disasm(code, lo):
            wr = ins.regs_access()[1] if hasattr(ins,'regs_access') else []
            if (ARM_REG_R9 in wr) or (ARM_REG_SB in wr):
                print(f"  [{label}] 0x{ins.address:08X} {ins.mnemonic:8} {ins.op_str}")
print("\n[done]")
