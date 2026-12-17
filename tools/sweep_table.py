"""
Brute-force dynamic sweep: find any function that, run cold, reads into the
property-table window [0x9134E900,0x9134EA80). Reuses the emu_trace mapping.
Usage: python -I sweep_table.py <module.bin> <lo_hex> <hi_hex>
"""
import sys, capstone
from unicorn import *
from unicorn.arm_const import *

MOD=sys.argv[1]; LO=int(sys.argv[2],16); HI=int(sys.argv[3],16)
BASE=0x90000000
RAM=0x10000000; RAM_SZ=0x00800000
STACK=0x60000000; STACK_SZ=0x200000; SP0=STACK+0x100000
STOP=0x5EED0000; PAGE=0x1000
WLO,WHI=0x9134E900,0x9134EA80

data=open(MOD,"rb").read()
ROM_SZ=(len(data)+0xFFF)&~0xFFF
md=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_THUMB)

# collect function-entry candidates: thumb push{...,lr}
entries=[]
for ins in md.disasm(data[LO-BASE:HI-BASE], LO):
    if ins.mnemonic=='push' and 'lr' in ins.op_str:
        entries.append(ins.address)
entries=sorted(set(entries))
print("prologue candidates:",len(entries))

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

cur={'fn':0,'hit':None}
hits=[]
def on_read(uc,acc,addr,size,val,ud):
    if WLO<=addr<WHI:
        pc=uc.reg_read(UC_ARM_REG_PC)
        base=None
        hits.append((cur['fn'],pc,addr))
        cur['hit']=(pc,addr)
        uc.emu_stop()
    return True
uc.hook_add(UC_HOOK_MEM_READ,on_read)

for fn in entries:
    # reset regs; try a few seed patterns for arg0 (object/index)
    for seed in (0, 8):   # 8 = NR property index guess
        for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R4,
                  UC_ARM_REG_R5,UC_ARM_REG_R6,UC_ARM_REG_R7,UC_ARM_REG_R8,UC_ARM_REG_R9,
                  UC_ARM_REG_R10,UC_ARM_REG_R11,UC_ARM_REG_R12):
            uc.reg_write(r,0)
        uc.reg_write(UC_ARM_REG_R0,seed)
        uc.reg_write(UC_ARM_REG_SP,SP0)
        uc.reg_write(UC_ARM_REG_LR,STOP|1)
        cpsr=uc.reg_read(UC_ARM_REG_CPSR)|0x20; uc.reg_write(UC_ARM_REG_CPSR,cpsr)
        cur['fn']=fn; cur['hit']=None
        try: uc.emu_start(fn|1,STOP,timeout=1_000_000,count=3000)
        except UcError: pass
        if cur['hit']: break

print("functions that read the table window:",len(set(h[0] for h in hits)))
for fn,pc,addr in hits[:40]:
    print("  fn=0x%08X  read@pc=0x%08X  [0x%08X]"%(fn,pc,addr))
