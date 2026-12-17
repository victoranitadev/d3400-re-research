import sys, struct, binascii
import numpy as np
from unicorn import *
from unicorn.arm_const import *

data=open(sys.argv[1],"rb").read()
BASE=0x90000000; msize=(len(data)+0xFFF)&~0xFFF
STACK=0x60000000; SP0=STACK+0x80000
BUF=0x70000000; BUF_SZ=0x10000
STOP=0x5EED0000
LO,HI=int(sys.argv[2],0),int(sys.argv[3],0)

uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
uc.mem_map(BASE,msize,UC_PROT_READ|UC_PROT_EXEC); uc.mem_write(BASE,data)
uc.mem_map(STACK,0x100000,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_map(BUF,BUF_SZ,UC_PROT_READ|UC_PROT_WRITE)

rng=np.random.default_rng(99)
BL=64
bufs=[bytes(rng.integers(0,256,BL,dtype=np.uint8)) for _ in range(3)]
exp_xmodem=[binascii.crc_hqx(b,0)&0xffff for b in bufs]
exp_ccitt =[binascii.crc_hqx(b,0xffff)&0xffff for b in bufs]
print("window 0x%X..0x%X  xmodem=%s ccitt=%s"%(LO,HI,[hex(e) for e in exp_xmodem],[hex(e) for e in exp_ccitt]))

def run(off,regs,cap=2000):
    for r,v in regs.items(): uc.reg_write(r,v)
    uc.reg_write(UC_ARM_REG_SP,SP0)
    cpsr=uc.reg_read(UC_ARM_REG_CPSR)|0x20; uc.reg_write(UC_ARM_REG_CPSR,cpsr)
    uc.reg_write(UC_ARM_REG_LR,STOP|1)
    try: uc.emu_start(BASE+off,STOP,timeout=0,count=cap)
    except UcError: return None
    return uc.reg_read(UC_ARM_REG_R0)&0xffff

def abis(ptr,ln):
    return [
        {UC_ARM_REG_R0:ptr,UC_ARM_REG_R1:ln,UC_ARM_REG_R2:0},
        {UC_ARM_REG_R0:ptr,UC_ARM_REG_R1:ln,UC_ARM_REG_R2:0xffff},
        {UC_ARM_REG_R0:0,UC_ARM_REG_R1:ptr,UC_ARM_REG_R2:ln},
        {UC_ARM_REG_R0:0xffff,UC_ARM_REG_R1:ptr,UC_ARM_REG_R2:ln},
    ]

hits=[]
tested=0
for off in range(LO,HI,2):
    tested+=1
    if tested % 20000==0: print("  ...%d offsets, hits=%d"%(tested,len(hits)))
    uc.mem_write(BUF,bufs[0]+b"\0"*(BUF_SZ-BL))
    for ai,regs in enumerate(abis(BUF,BL)):
        r=run(off,dict(regs))
        if r is None: continue
        if r==exp_xmodem[0] or r==exp_ccitt[0]:
            variant="xmodem" if r==exp_xmodem[0] else "ccitt"
            exp=exp_xmodem if variant=="xmodem" else exp_ccitt
            ok=True
            for bi in (1,2):
                uc.mem_write(BUF,bufs[bi]+b"\0"*(BUF_SZ-BL))
                r2=run(off,dict(regs))
                if r2!=exp[bi]: ok=False; break
            uc.mem_write(BUF,bufs[0]+b"\0"*(BUF_SZ-BL))
            if ok:
                print("  HIT: VA 0x%08X abi#%d %s"%(BASE+off,ai,variant))
                hits.append((BASE+off,ai,variant))
                break
print("\nconfirmed CRC entries: %d"%len(hits))
for va,ai,v in hits: print("  0x%08X abi#%d %s"%(va,ai,v))
with open(sys.argv[4],"w") as f:
    for va,ai,v in hits: f.write("0x%08X abi%d %s\n"%(va,ai,v))
