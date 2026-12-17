"""
E1 verification harness: emulate the NR ISP-programming snippet at site A (0x901503B6..)
and capture every call to the ISP param-setter FUN_901531d8(r0,r1,r2). The NR-level word
is read from CFG+0x38C (seeded here) and passed as r1 on the final (tail) call.

Patched module forces r5=3, so the final call's r1 should be 3 regardless of the seed.
Reads module READ-ONLY. Pure in-process emulation; nothing touches the camera.

Usage: python -I e1_emu.py <module.bin> <seed_hex>
"""
import sys
from unicorn import *
from unicorn.arm_const import *

MOD = sys.argv[1]
SEED = int(sys.argv[2], 16)  # value to place at CFG+0x38C (the NR-level word)

data = open(MOD, "rb").read()
BASE = 0x90000000
msize = (len(data) + 0xFFF) & ~0xFFF
STACK = 0x60000000; STACK_SZ = 0x200000; SP0 = STACK + 0x100000
STOP = 0x5EED0000
SETTER = 0x901531d8
START = 0x901503B6
PAGE = 0x1000

R4 = 0x50000000       # struct base (mapped)
R6 = 0x51000000       # ctx / obj
CFG = R4 + 0xb8       # add.w r0,r4,#0xb8 -> CFG region; NR word at CFG+0x38C

uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
uc.mem_map(BASE, msize, UC_PROT_ALL); uc.mem_write(BASE, data)
uc.mem_map(STACK, STACK_SZ, UC_PROT_READ | UC_PROT_WRITE)

mapped = set()
def on_unmapped(uc, access, address, size, value, ud):
    b = (address & ~(PAGE-1)) & ~0xFFFF
    for p in range(b, b+0x10000, PAGE):
        if p not in mapped:
            try:
                uc.mem_map(p, PAGE, UC_PROT_READ | UC_PROT_WRITE)
                uc.mem_write(p, b"\x00"*PAGE); mapped.add(p)
            except UcError: pass
    return True
uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED | UC_HOOK_MEM_FETCH_UNMAPPED, on_unmapped)

# pre-map the struct span and seed fields
for p in range(R4 & ~0xFFFF, (R4 & ~0xFFFF)+0x20000, PAGE):
    uc.mem_map(p, PAGE, UC_PROT_READ | UC_PROT_WRITE); uc.mem_write(p, b"\x00"*PAGE); mapped.add(p)
uc.mem_write(CFG + 0x38c, SEED.to_bytes(4, "little"))   # the NR-level word
uc.mem_write(R4 + 2, b"\x00")                            # mode index r4[2]=0

calls = []
def on_code(uc, address, size, ud):
    if address == SETTER:
        r0 = uc.reg_read(UC_ARM_REG_R0); r1 = uc.reg_read(UC_ARM_REG_R1); r2 = uc.reg_read(UC_ARM_REG_R2)
        lr = uc.reg_read(UC_ARM_REG_LR)
        calls.append((r0, r1, r2, lr))
        if lr == STOP or (lr & ~1) == STOP:
            uc.emu_stop()
        else:
            uc.reg_write(UC_ARM_REG_PC, lr | 1)   # skip into the setter; return to caller
uc.hook_add(UC_HOOK_CODE, on_code)

uc.reg_write(UC_ARM_REG_R4, R4)
uc.reg_write(UC_ARM_REG_R6, R6)
uc.reg_write(UC_ARM_REG_R7, R4 + 0x4c)
uc.reg_write(UC_ARM_REG_R8, R4 + 0x44)
uc.reg_write(UC_ARM_REG_R5, 0xAAAAAAAA)
uc.reg_write(UC_ARM_REG_SP, SP0)
uc.reg_write(UC_ARM_REG_LR, STOP)

status = "CLEAN"
try:
    uc.emu_start(START | 1, STOP, timeout=5_000_000, count=2000)
except UcError as e:
    status = "FAULT: %s @ pc=%08X" % (e, uc.reg_read(UC_ARM_REG_PC))

print("module :", MOD.split("/")[-1])
print("seed CFG+0x38C :", hex(SEED))
print("status :", status)
print("FUN_901531d8 calls (r0,r1,r2):")
for i,(r0,r1,r2,lr) in enumerate(calls):
    tag = "  <-- TAIL (r1=NR value)" if (lr & ~1) == STOP else ""
    print("  #%d  r0=%08X r1=%08X r2=%08X%s" % (i, r0, r1, r2, tag))
