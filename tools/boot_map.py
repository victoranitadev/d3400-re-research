import sys, struct
import numpy as np
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

data=open(sys.argv[1],"rb").read()
BASE=0x90000000
n=len(data)
def off(va): return va-BASE
def va(o): return BASE+o
mdA=Cs(CS_ARCH_ARM,CS_MODE_ARM); mdA.detail=True
mdT=Cs(CS_ARCH_ARM,CS_MODE_THUMB); mdT.detail=True

print("=== reset handler @ 0x903020EC (ARM), first ~120 insns ===")
start=off(0x903020EC)
cnt=0
for ins in mdA.disasm(data[start:start+0x400], 0x903020EC):
    print("  0x%08X  %-8s %s"%(ins.address,ins.mnemonic,ins.op_str))
    cnt+=1
    if cnt>=120: break

print("\n=== other vector handlers (from literal pool @0x20) ===")
for i in range(8):
    p=struct.unpack_from("<I",data,0x20+i*4)[0]
    print("  vec[%d] -> 0x%08X"%(i,p))
