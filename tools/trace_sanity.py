import sys, struct
from unicorn import *
from unicorn.arm_const import *
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

data=open(sys.argv[1],"rb").read()
BASE=0x90000000; msize=(len(data)+0xFFF)&~0xFFF
STACK=0x60000000; SP0=STACK+0x80000
SCR=0x70000000
uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
uc.mem_map(BASE,msize,UC_PROT_READ|UC_PROT_EXEC); uc.mem_write(BASE,data)
uc.mem_map(STACK,0x100000,UC_PROT_READ|UC_PROT_WRITE)
uc.mem_map(SCR,0x10000,UC_PROT_READ|UC_PROT_WRITE)
# give r1 a pointer into scratch with some fields
uc.mem_write(SCR,struct.pack("<8I",0,0,0,0,5,10,0,0))

md=Cs(CS_ARCH_ARM,CS_MODE_THUMB)
log=[]
def hook(uc,addr,size,ud):
    code=uc.mem_read(addr,size)
    ins=list(md.disasm(bytes(code),addr))
    t=ins[0] if ins else None
    log.append("0x%08X  %-8s %s"%(addr, t.mnemonic if t else "?", t.op_str if t else ""))
    if len(log)>=10: uc.emu_stop()
uc.hook_add(UC_HOOK_CODE,hook)

off=0xFE81A  # function start seen in static disasm: push {r3,r4,r5,lr}; mov r4,r1; ldr r1,[r1,#0x10]
uc.reg_write(UC_ARM_REG_R1,SCR)
uc.reg_write(UC_ARM_REG_SP,SP0)
cpsr=uc.reg_read(UC_ARM_REG_CPSR)|0x20; uc.reg_write(UC_ARM_REG_CPSR,cpsr)
uc.reg_write(UC_ARM_REG_LR,0x5EED0001)
try:
    uc.emu_start(BASE+off, 0x5EED0000, count=10)
except UcError as e:
    log.append("UcError: %s"%e)
print("executed trace from VA 0x%08X:"%(BASE+off))
for l in log: print("  "+l)
