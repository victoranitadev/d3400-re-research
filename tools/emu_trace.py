"""
Memory-access tracer for D3400 b1480 (flat @0x90000000).

Purpose: make the *base+offset* / resource-ID table accesses that static RE
cannot see become DYNAMICALLY visible. Runs a target function under Unicorn with
the firmware mapped as ROM + a RAM window + lazily-mapped peripheral pages, and
on every memory read/write it disassembles the accessing instruction, extracts
the BASE REGISTER VALUE (= the table base address the code computed at runtime),
and logs it. Far-ROM reads (addr far from PC, inside the image) are flagged as
candidate rodata TABLE accesses -- those are the menu-definition / option tables
we're hunting.

Reads the module READ-ONLY. Pure in-process emulation; nothing touches the camera.

Usage:
  python -I emu_trace.py --selftest
      Build a tiny known-answer stub with keystone and prove the tracer reports
      the exact base+offset it should. No firmware needed.

  python -I emu_trace.py <module.bin> <va_hex> <thumb:0|1> [r0 r1 r2 r3 ...]
      Trace a real firmware function. Args are hex (0x..) or int.

Options (env): TRACE_MAX=insns (default 200000), FAR=bytes (default 0x4000).
"""
import sys, os, struct
from unicorn import *
from unicorn.arm_const import *
import capstone

BASE   = 0x90000000
RAM    = 0x10000000; RAM_SZ = 0x00800000      # 8 MiB runtime-RAM window (CFG @0x10153150)
STACK  = 0x60000000; STACK_SZ = 0x200000; SP0 = STACK + 0x100000
STUB   = 0x70000000; STUB_SZ = 0x1000          # selftest code page
STOP   = 0x5EED0000
PAGE   = 0x1000
FAR    = int(os.environ.get("FAR", "0x4000"), 16)
TRACE_MAX = int(os.environ.get("TRACE_MAX", "200000"))

# capstone ARM reg id -> unicorn reg id (the registers that appear as LDR/STR bases)
cs = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
cs.detail = True
csA = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
csA.detail = True

def cs_to_uc_reg(csreg):
    # map by register name, robust across capstone builds
    name = cs.reg_name(csreg)
    if not name: return None
    return {
        'r0':UC_ARM_REG_R0,'r1':UC_ARM_REG_R1,'r2':UC_ARM_REG_R2,'r3':UC_ARM_REG_R3,
        'r4':UC_ARM_REG_R4,'r5':UC_ARM_REG_R5,'r6':UC_ARM_REG_R6,'r7':UC_ARM_REG_R7,
        'r8':UC_ARM_REG_R8,'r9':UC_ARM_REG_R9,'sb':UC_ARM_REG_R9,'r10':UC_ARM_REG_R10,
        'sl':UC_ARM_REG_R10,'r11':UC_ARM_REG_R11,'fp':UC_ARM_REG_R11,'r12':UC_ARM_REG_R12,
        'ip':UC_ARM_REG_R12,'sp':UC_ARM_REG_SP,'lr':UC_ARM_REG_LR,'pc':UC_ARM_REG_PC,
    }.get(name)

def region(addr):
    if BASE <= addr < BASE + ROM_SZ: return "ROM"
    if RAM  <= addr < RAM + RAM_SZ:  return "RAM"
    if STACK<= addr < STACK+STACK_SZ:return "STK"
    return "OTH"   # lazily-mapped peripheral / uninit

# ---- disassembly cache: va -> (mnemonic, op_str, base_uc_reg, disp, has_index) ----
_dis = {}
def decode(uc, pc, thumb):
    if pc in _dis: return _dis[pc]
    try:
        code = uc.mem_read(pc & ~1, 4)
    except UcError:
        _dis[pc] = None; return None
    md = cs if thumb else csA
    info = None
    for ins in md.disasm(bytes(code), pc & ~1):
        base_reg = None; disp = 0; has_index = False
        try:
            for op in ins.operands:
                if op.type == capstone.arm.ARM_OP_MEM:
                    base_reg = cs_to_uc_reg(op.mem.base) if op.mem.base else None
                    disp = op.mem.disp
                    has_index = op.mem.index != 0
        except Exception:
            pass
        info = (ins.mnemonic, ins.op_str, base_reg, disp, has_index)
        break
    _dis[pc] = info
    return info

reads = []   # (pc, addr, size, value, region, base_val, mn, ops)
writes = []
far_tbl = {} # base_val -> set of (pc) ; candidate tables (far ROM reads)
THUMB = False

def on_read(uc, access, address, size, value, ud):
    pc = uc.reg_read(UC_ARM_REG_PC)
    # unicorn passes value=0 for reads; fetch actual
    try:
        raw = uc.mem_read(address, size); val = int.from_bytes(raw, 'little')
    except UcError:
        val = 0
    info = decode(uc, pc, THUMB)
    base_val = None; mn = ops = ""
    if info:
        mn, ops, base_reg, disp, has_index = info
        if base_reg is not None:
            try: base_val = uc.reg_read(base_reg)
            except UcError: base_val = None
    reg = region(address)
    reads.append((pc, address, size, val, reg, base_val, mn, ops))
    # candidate table: reading ROM data far from PC (not a literal pool next to code)
    if reg == "ROM" and abs(address - pc) > FAR:
        key = base_val if base_val is not None else (address & ~0xFFF)
        far_tbl.setdefault(key, []).append((pc, address))
    return True

def on_write(uc, access, address, size, value, ud):
    pc = uc.reg_read(UC_ARM_REG_PC)
    if not (BASE <= address < BASE+ROM_SZ):
        writes.append((pc, address, size, value, region(address)))
    return True

mapped = set()
def on_unmapped(uc, access, address, size, value, ud):
    b = (address & ~(PAGE-1)) & ~0xFFFF
    for p in range(b, b+0x10000, PAGE):
        if p not in mapped:
            try:
                uc.mem_map(p, PAGE, UC_PROT_READ|UC_PROT_WRITE)
                uc.mem_write(p, b"\x00"*PAGE); mapped.add(p)
            except UcError: pass
    return True

ninsn=[0]
def on_code(uc, address, size, ud): ninsn[0]+=1

def build(uc):
    uc.hook_add(UC_HOOK_MEM_READ, on_read)
    uc.hook_add(UC_HOOK_MEM_WRITE, on_write)
    uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED|UC_HOOK_MEM_WRITE_UNMAPPED|UC_HOOK_MEM_FETCH_UNMAPPED, on_unmapped)
    uc.hook_add(UC_HOOK_CODE, on_code)

def run(uc, va, thumb):
    uc.reg_write(UC_ARM_REG_SP, SP0)
    cpsr = uc.reg_read(UC_ARM_REG_CPSR)
    cpsr = (cpsr|0x20) if thumb else (cpsr&~0x20)
    uc.reg_write(UC_ARM_REG_CPSR, cpsr)
    uc.reg_write(UC_ARM_REG_LR, STOP|(1 if thumb else 0))
    status="CLEAN"
    try:
        uc.emu_start(va|(1 if thumb else 0), STOP, timeout=10_000_000, count=TRACE_MAX)
    except UcError as e:
        status="FAULT: %s @ pc=0x%08X"%(e, uc.reg_read(UC_ARM_REG_PC))
    return status

def report(status):
    print("status   :", status)
    print("insns run:", ninsn[0])
    print("reads    :", len(reads), " writes:", len(writes))
    from collections import Counter
    byreg = Counter(r[4] for r in reads)
    print("read regions:", dict(byreg))
    print("\n-- candidate rodata TABLE accesses (far-ROM reads: base reg = table addr) --")
    if not far_tbl:
        print("   (none)")
    for key in sorted(far_tbl, key=lambda k:(k is None, k)):
        hits = far_tbl[key]
        pcs = sorted(set(p for p,_ in hits))
        addrs = sorted(set(a for _,a in hits))
        klabel = ("base=0x%08X"%key) if (key and key>=BASE) else ("page~0x%08X"%(key or 0))
        print("   %s  reads=%d  distinct_addr=%d  span=0x%X..0x%X  from %d PC(s): %s"%(
            klabel, len(hits), len(addrs), addrs[0], addrs[-1], len(pcs),
            ",".join("0x%08X"%p for p in pcs[:6])))
    print("\n-- first 30 non-ROM reads (RAM/peripheral state) --")
    n=0
    for pc,a,sz,val,reg,bv,mn,ops in reads:
        if reg in ("RAM","OTH"):
            bvs = ("0x%08X"%bv) if bv is not None else "?"
            print("   pc=0x%08X %-6s [0x%08X]=%0*X (%s base=%s) %s %s"%(pc,reg,a,sz*2,val,sz,bvs,mn,ops))
            n+=1
            if n>=30: break

# ----------------------------------------------------------------------------
def selftest():
    import keystone
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_THUMB)
    # r1 <- CFG(0x10153150) via literal; r0 <- [r1+0x38C]; r2 <- [r1+0x38D region] ; stop
    asm = "ldr r1, cfg\n ldr.w r0, [r1, #0x38c]\n ldrb r3, [r1, #0x38d]\n bx lr\n .align 2\n cfg: .word 0x10153150\n"
    code, _ = ks.asm(asm, STUB)
    code = bytes(code)
    global ROM_SZ, THUMB
    THUMB = True
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(STUB, STUB_SZ, UC_PROT_ALL); uc.mem_write(STUB, code)
    uc.mem_map(RAM, RAM_SZ, UC_PROT_READ|UC_PROT_WRITE)
    uc.mem_map(STACK, STACK_SZ, UC_PROT_READ|UC_PROT_WRITE)
    # seed a recognizable value at CFG+0x38C
    uc.mem_write(0x10153150+0x38C, struct.pack("<I", 0xABCD0003))
    ROM_SZ = 0  # no firmware image; nothing is "ROM" here, so far_tbl stays empty by design
    build(uc)
    status = run(uc, STUB, True)
    print("=== SELFTEST (known answer) ===")
    report(status)
    print("\nEXPECT: a RAM read at [0x1015%3s] with base=0x10153150 and value ...0003"%"4DC")
    ok = any(a==0x101534DC and bv==0x10153150 for (pc,a,sz,val,reg,bv,mn,ops) in reads)
    print("RESULT:", "PASS - base+offset correctly reported" if ok else "FAIL")
    return 0 if ok else 1

def main():
    global ROM_SZ, THUMB
    if len(sys.argv)>=2 and sys.argv[1]=="--selftest":
        sys.exit(selftest())
    mod = sys.argv[1]; va = int(sys.argv[2],16); THUMB = sys.argv[3]=="1"
    args = [int(a,16) if a.lower().startswith("0x") else int(a) for a in sys.argv[4:]]
    data = open(mod,"rb").read()
    ROM_SZ = (len(data)+0xFFF)&~0xFFF
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(BASE, ROM_SZ, UC_PROT_ALL); uc.mem_write(BASE, data)
    uc.mem_map(RAM, RAM_SZ, UC_PROT_READ|UC_PROT_WRITE)
    uc.mem_map(STACK, STACK_SZ, UC_PROT_READ|UC_PROT_WRITE)
    for i,v in enumerate(args[:4]):
        uc.reg_write([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3][i], v)
    build(uc)
    status = run(uc, va, THUMB)
    print("=== TRACE %s @ 0x%08X thumb=%d ==="%(os.path.basename(mod), va, THUMB))
    report(status)

if __name__=="__main__":
    main()
