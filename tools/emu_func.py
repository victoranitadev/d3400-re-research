"""
General Unicorn harness for D3400 b1480 (flat @0x90000000).
Runs one function with on-demand page mapping (so non-leaf handlers that touch
RAM/peripherals don't instantly fault), logs memory writes, and reports whether
it ran clean. Use to smoke-test a patched function for safety and behaviour.

Usage: python -I emu_func.py <module.bin> <va_hex> <thumb:0|1> [r0 r1 r2 r3 ...]
Reads module READ-ONLY. Pure in-process emulation; nothing touches the camera.
"""
import sys, struct
from unicorn import *
from unicorn.arm_const import *

MOD = sys.argv[1]
VA  = int(sys.argv[2], 16)
THUMB = sys.argv[3] == "1"
ARGS = [int(a, 16) if a.lower().startswith("0x") else int(a) for a in sys.argv[4:]]

data = open(MOD, "rb").read()
BASE = 0x90000000
msize = (len(data) + 0xFFF) & ~0xFFF
STACK = 0x60000000; STACK_SZ = 0x200000; SP0 = STACK + 0x100000
STOP  = 0x5EED0000
PAGE  = 0x1000

uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
uc.mem_map(BASE, msize, UC_PROT_ALL)
uc.mem_write(BASE, data)
uc.mem_map(STACK, STACK_SZ, UC_PROT_READ | UC_PROT_WRITE)

writes = []
def hook_mem_write(uc, access, address, size, value, ud):
    # record writes outside the firmware image (state/RAM), these are the effects
    if not (BASE <= address < BASE + msize):
        writes.append((uc.reg_read(UC_ARM_REG_PC), address, size, value))
    return True
uc.hook_add(UC_HOOK_MEM_WRITE, hook_mem_write)

mapped = set()
def hook_mem_unmapped(uc, access, address, size, value, ud):
    base = address & ~(PAGE-1)
    # map a generous span around the fault so nearby accesses succeed too
    span = 0x10000
    b = base & ~(span-1)
    for p in range(b, b+span, PAGE):
        if p not in mapped:
            try:
                uc.mem_map(p, PAGE, UC_PROT_READ | UC_PROT_WRITE)
                uc.mem_write(p, b"\x00"*PAGE)
                mapped.add(p)
            except UcError:
                pass
    return True  # retry the access
uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED | UC_HOOK_MEM_FETCH_UNMAPPED, hook_mem_unmapped)

ninsn = [0]
def hook_code(uc, address, size, ud):
    ninsn[0] += 1
uc.hook_add(UC_HOOK_CODE, hook_code)

for i, v in enumerate(ARGS[:4]):
    uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], v)
uc.reg_write(UC_ARM_REG_SP, SP0)
cpsr = uc.reg_read(UC_ARM_REG_CPSR)
cpsr = (cpsr | 0x20) if THUMB else (cpsr & ~0x20)
uc.reg_write(UC_ARM_REG_CPSR, cpsr)
uc.reg_write(UC_ARM_REG_LR, STOP | (1 if THUMB else 0))

status = "CLEAN"
try:
    uc.emu_start(VA | (1 if THUMB else 0), STOP, timeout=5_000_000, count=200000)
except UcError as e:
    status = "FAULT: %s @ pc=0x%08X" % (e, uc.reg_read(UC_ARM_REG_PC))

print("status   :", status)
print("insns run:", ninsn[0])
print("r0       : 0x%08X" % uc.reg_read(UC_ARM_REG_R0))
print("writes   : %d (outside image)" % len(writes))
for pc, a, sz, val in writes[:40]:
    print("   pc=0x%08X  [0x%08X] <- 0x%0*X (%dB)" % (pc, a, sz*2, val, sz))
