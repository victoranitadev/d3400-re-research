import sys, struct, hashlib, os
import numpy as np
from unicorn import *
from unicorn.arm_const import *

MOD = sys.argv[1]
data = open(MOD, "rb").read()
BASE = 0x90000000
msize = (len(data) + 0xFFF) & ~0xFFF
STACK=0x60000000; STACK_SZ=0x100000; SP0=STACK+0x80000
SCR  =0x70000000; SCR_SZ=0x10000
STATE=SCR+0x100; BLOCK=SCR+0x400; OUT=SCR+0x800; DATAB=SCR+0x1000
STOP =0x5EED0000

IV=[0x67452301,0xEFCDAB89,0x98BADCFE,0x10325476,0xC3D2E1F0]
def rol(x,n): return ((x<<n)|(x>>(32-n)))&0xffffffff
def compress(state, block):
    w=list(struct.unpack(">16I",block))
    for i in range(16,80):
        w.append(rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1))
    a,b,c,d,e=state
    for i in range(80):
        if i<20: f=(b&c)|((~b&0xffffffff)&d); k=0x5A827999
        elif i<40: f=b^c^d; k=0x6ED9EBA1
        elif i<60: f=(b&c)|(b&d)|(c&d); k=0x8F1BBCDC
        else: f=b^c^d; k=0xCA62C1D6
        t=(rol(a,5)+f+e+k+w[i])&0xffffffff
        e=d;d=c;c=rol(b,30);b=a;a=t
    return [(state[j]+v)&0xffffffff for j,v in enumerate((a,b,c,d,e))]

uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
uc.mem_map(BASE,msize,UC_PROT_READ|UC_PROT_EXEC); uc.mem_write(BASE,data)
uc.mem_map(STACK,STACK_SZ,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_map(SCR,SCR_SZ,UC_PROT_READ|UC_PROT_WRITE)

def run(off,thumb,regs,cap=40000):
    for r,v in regs.items(): uc.reg_write(r,v)
    uc.reg_write(UC_ARM_REG_SP,SP0)
    cpsr=uc.reg_read(UC_ARM_REG_CPSR); cpsr=(cpsr|0x20) if thumb else (cpsr&~0x20)
    uc.reg_write(UC_ARM_REG_CPSR,cpsr)
    uc.reg_write(UC_ARM_REG_LR,STOP|(1 if thumb else 0))
    try: uc.emu_start(BASE+off,STOP,timeout=0,count=cap)
    except UcError: return False
    return True

# test vectors
block0=bytes(range(64))
gt_state=compress(IV,block0)                       # transform(IV,block0)
gt_le=struct.pack("<5I",*gt_state); gt_be=struct.pack(">5I",*gt_state)
msg=b"The quick brown fox jumps over the lazy dog"
gt_oneshot=hashlib.sha1(msg).digest()

# candidate functions in a window around the SHA-1 constants (file 0xF0000..0x110000)
LO,HI=0xF0000,0x110000
h=np.frombuffer(data[:(len(data)//2)*2],dtype="<u2")
tc=[int(i*2) for i in np.where((h&0xFF00)==0xB500)[0] if LO<=i*2<HI]
w=np.frombuffer(data[:(len(data)//4)*4],dtype="<u4")
ac=[int(i*4) for i in np.where((w&0xFFFF4000)==0xE92D4000)[0] if LO<=i*4<HI]
print("SHA-window candidates: %d thumb, %d arm (file 0x%X..0x%X)"%(len(tc),len(ac),LO,HI))

def setup_state(): uc.mem_write(STATE,struct.pack("<5I",*IV))
def setup_block(): uc.mem_write(BLOCK,block0)
def setup_msg(): uc.mem_write(DATAB,msg); uc.mem_write(OUT,b"\0"*20)

hits=[]
for off,thumb in [(o,True) for o in tc]+[(o,False) for o in ac]:
    va=BASE+off
    # ABI A: transform(state,block)
    for desc,regs,check in [
        ("transform(state,block)",{UC_ARM_REG_R0:STATE,UC_ARM_REG_R1:BLOCK},"state"),
        ("transform(block,state)",{UC_ARM_REG_R0:BLOCK,UC_ARM_REG_R1:STATE},"state"),
        ("oneshot(out,data,len)",{UC_ARM_REG_R0:OUT,UC_ARM_REG_R1:DATAB,UC_ARM_REG_R2:len(msg)},"out"),
        ("oneshot(data,len,out)",{UC_ARM_REG_R0:DATAB,UC_ARM_REG_R1:len(msg),UC_ARM_REG_R2:OUT},"out"),
    ]:
        setup_state(); setup_block(); setup_msg()
        if not run(off,thumb,dict(regs)): continue
        if check=="state":
            got=uc.mem_read(STATE,20)
            if bytes(got)==gt_le or bytes(got)==gt_be:
                print("  SHA1-TRANSFORM HIT: 0x%08X %s [%s]"%(va,"T" if thumb else "A",desc)); hits.append((va,thumb,desc)); break
        else:
            got=bytes(uc.mem_read(OUT,20))
            if got==gt_oneshot:
                print("  SHA1-ONESHOT HIT: 0x%08X %s [%s]"%(va,"T" if thumb else "A",desc)); hits.append((va,thumb,desc)); break
print("\nSHA-1 function hits: %d"%len(hits))
for va,thumb,desc in hits: print("  0x%08X %s %s"%(va,"T" if thumb else "A",desc))
