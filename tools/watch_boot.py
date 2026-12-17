"""
Bounded partial-boot trace: start at the ARM reset handler, run with lazy page
mapping, and flag any read/write whose ADDRESS or VALUE lands in the table
neighborhood [0x9134E000,0x9134F000). Catches either a pointer-store of the
table base into a RAM global, or a bulk ROM->RAM copy of the table.
Usage: python -I watch_boot.py <module.bin> <start_hex> <arm:0|1>
"""
import sys, struct
from unicorn import *
from unicorn.arm_const import *

MOD=sys.argv[1]; START=int(sys.argv[2],16); ARM = (len(sys.argv)>3 and sys.argv[3]=='1')
BASE=0x90000000
RAM=0x10000000; RAM_SZ=0x00800000
STACK=0x60000000; STACK_SZ=0x400000; SP0=STACK+0x200000
STOP=0x5EED0000; PAGE=0x1000
WLO,WHI=0x9134E000,0x9134F000

data=open(MOD,"rb").read()
ROM_SZ=(len(data)+0xFFF)&~0xFFF
uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
uc.mem_map(BASE,ROM_SZ,UC_PROT_ALL); uc.mem_write(BASE,data)
uc.mem_map(RAM,RAM_SZ,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_map(STACK,STACK_SZ,UC_PROT_READ|UC_PROT_WRITE)
mapped=set()
def on_unmapped(uc,acc,addr,size,val,ud):
    b=(addr&~(PAGE-1))&~0xFFFF
    for p in range(b,b+0x10000,PAGE):
        if p not in mapped:
            try: uc.mem_map(p,PAGE,UC_PROT_READ|UC_PROT_WRITE); uc.mem_write(p,b"\x00"*PAGE); mapped.add(p)
            except UcError: pass
    return True
uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED|UC_HOOK_MEM_WRITE_UNMAPPED|UC_HOOK_MEM_FETCH_UNMAPPED,on_unmapped)

hits=[]
def hot(x): return WLO<=x<WHI
def on_rw(uc,acc,addr,size,val,ud):
    if acc in (UC_MEM_WRITE,) :
        if hot(addr) or hot(val):
            hits.append(('W',uc.reg_read(UC_ARM_REG_PC),addr,val))
            if len(hits)>60: uc.emu_stop()
    else:
        if hot(addr):
            try: v=int.from_bytes(uc.mem_read(addr,size),'little')
            except UcError: v=0
            hits.append(('R',uc.reg_read(UC_ARM_REG_PC),addr,v))
            if len(hits)>60: uc.emu_stop()
    return True
uc.hook_add(UC_HOOK_MEM_READ,on_rw)
uc.hook_add(UC_HOOK_MEM_WRITE,on_rw)

ninsn=[0]
def on_code(uc,a,s,ud): ninsn[0]+=1
uc.hook_add(UC_HOOK_CODE,on_code)

uc.reg_write(UC_ARM_REG_SP,SP0)
uc.reg_write(UC_ARM_REG_LR,STOP|(0 if ARM else 1))
cpsr=uc.reg_read(UC_ARM_REG_CPSR)
cpsr = (cpsr&~0x20) if ARM else (cpsr|0x20)
uc.reg_write(UC_ARM_REG_CPSR,cpsr)
status="CLEAN(ran to STOP)"
try:
    uc.emu_start(START|(0 if ARM else 1),STOP,timeout=20_000_000,count=3_000_000)
except UcError as e:
    status="STOP: %s @pc=0x%08X"%(e,uc.reg_read(UC_ARM_REG_PC))
print("start=0x%08X arm=%d"%(START,ARM))
print("insns=%d  status=%s"%(ninsn[0],status))
print("table-neighborhood touches:",len(hits))
for k,pc,a,v in hits[:60]:
    print("  %s pc=0x%08X [0x%08X]%s0x%08X"%(k,pc,a,' <= ' if k=='W' else ' => ',v))
