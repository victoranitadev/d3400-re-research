"""
Unicorn harness for Nikon D3400 b1480 main firmware.
Maps the module flat at 0x90000000 (code + embedded tables self-consistent),
then behaviorally locates the CRC-16 function: run each candidate function over
known test buffers and keep those whose return reproduces crc_hqx (XMODEM) on
ALL test buffers. Read-only on the firmware copy; pure in-process emulation.
"""
import sys, struct, binascii, os
import numpy as np
from unicorn import *
from unicorn.arm_const import *

MOD = sys.argv[1]
data = open(MOD, "rb").read()
BASE = 0x90000000
msize = (len(data) + 0xFFF) & ~0xFFF

STACK = 0x60000000; STACK_SZ = 0x100000; SP0 = STACK + 0x80000
BUF   = 0x70000000; BUF_SZ = 0x10000
STOP  = 0x5EED0000

def mk():
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(BASE, msize, UC_PROT_READ | UC_PROT_EXEC)
    uc.mem_write(BASE, data)
    uc.mem_map(STACK, STACK_SZ, UC_PROT_READ | UC_PROT_WRITE)
    uc.mem_map(BUF, BUF_SZ, UC_PROT_READ | UC_PROT_WRITE)
    return uc

def run_func(uc, off, thumb, regs, cap=1500):
    for r, v in regs.items():
        uc.reg_write(r, v)
    uc.reg_write(UC_ARM_REG_SP, SP0)
    cpsr = uc.reg_read(UC_ARM_REG_CPSR)
    if thumb: cpsr |= 0x20
    else:     cpsr &= ~0x20
    uc.reg_write(UC_ARM_REG_CPSR, cpsr)
    uc.reg_write(UC_ARM_REG_LR, STOP | (1 if thumb else 0))
    begin = BASE + off
    try:
        uc.emu_start(begin, STOP, timeout=0, count=cap)
    except UcError:
        return None
    return uc.reg_read(UC_ARM_REG_R0)

# candidate function entry points with mode
h = np.frombuffer(data[:(len(data)//2)*2], dtype="<u2")
thumb_cands = (np.where((h & 0xFF00) == 0xB500)[0] * 2).tolist()
w = np.frombuffer(data[:(len(data)//4)*4], dtype="<u4")
arm_cands = (np.where((w & 0xFFFF4000) == 0xE92D4000)[0] * 4).tolist()
print("candidates: %d thumb, %d arm" % (len(thumb_cands), len(arm_cands)))

# test buffers (deterministic) and expected XMODEM CRC-16
rng = np.random.default_rng(1234)
BUFLEN = 64
tbufs = [bytes(rng.integers(0, 256, BUFLEN, dtype=np.uint8)) for _ in range(3)]
expect = [binascii.crc_hqx(b, 0) & 0xFFFF for b in tbufs]
print("expected XMODEM CRCs:", [hex(e) for e in expect])

# ABI variants to try: dict of regs given (ptr, length)
def abis(ptr, length):
    return [
        {UC_ARM_REG_R0: ptr, UC_ARM_REG_R1: length, UC_ARM_REG_R2: 0},
        {UC_ARM_REG_R0: ptr, UC_ARM_REG_R1: length, UC_ARM_REG_R2: 0xFFFF},
        {UC_ARM_REG_R0: 0,   UC_ARM_REG_R1: ptr,    UC_ARM_REG_R2: length},
        {UC_ARM_REG_R0: length, UC_ARM_REG_R1: ptr, UC_ARM_REG_R2: 0},
    ]

uc = mk()
def test_candidate(off, thumb):
    # quick test on buffer 0 across ABIs; return abi index if low16 matches
    uc.mem_write(BUF, tbufs[0] + b"\0"*(BUF_SZ-len(tbufs[0])))
    for ai, regs in enumerate(abis(BUF, BUFLEN)):
        r0 = run_func(uc, off, thumb, dict(regs))
        if r0 is None: continue
        if (r0 & 0xFFFF) == expect[0]:
            # confirm on buffers 1 and 2 with same ABI
            ok = True
            for bi in (1, 2):
                uc.mem_write(BUF, tbufs[bi] + b"\0"*(BUF_SZ-len(tbufs[bi])))
                regs2 = dict(regs)
                # update length-independent; ptr/len same positions
                r = run_func(uc, off, thumb, regs2)
                if r is None or (r & 0xFFFF) != expect[bi]:
                    ok = False; break
            uc.mem_write(BUF, tbufs[0] + b"\0"*(BUF_SZ-len(tbufs[0])))
            if ok:
                return ai
    return None

hits = []
cands = [(o, True) for o in thumb_cands] + [(o, False) for o in arm_cands]
print("testing %d candidates..." % len(cands))
for i, (off, thumb) in enumerate(cands):
    if i and i % 5000 == 0:
        print("  ...%d/%d (hits so far: %d)" % (i, len(cands), len(hits)))
    ai = test_candidate(off, thumb)
    if ai is not None:
        va = BASE + off
        print("  HIT: VA 0x%08X  %s  abi#%d" % (va, "T" if thumb else "A", ai))
        hits.append((va, thumb, ai))
        if len(hits) >= 8:
            print("  (stopping after 8 hits)"); break

print("\nCRC-16 function candidates confirmed on 3 buffers:")
for va, thumb, ai in hits:
    print("  0x%08X %s abi#%d" % (va, "T" if thumb else "A", ai))
if not hits:
    print("  none found with tried ABIs.")

# persist hits
with open(sys.argv[2], "w") as f:
    for va, thumb, ai in hits:
        f.write("0x%08X %s abi%d\n" % (va, "T" if thumb else "A", ai))
