import sys, struct, json
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM

data=open(sys.argv[1],"rb").read()
outdir=sys.argv[2]
BASE=0x90000000
n=len(data)
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB); md.detail=True
from capstone.arm import ARM_OP_IMM, ARM_INS_BL, ARM_INS_BLX, ARM_INS_MOVW, ARM_INS_MOVT

bl_targets=set()
addr_refs={}      # reconstructed 32-bit const -> list of VA where built
movw_pending={}   # reg -> (lo imm, va)

# linear Thumb sweep over whole image, 2-byte aligned
STEP=0x200000
pos=0
icount=0
while pos < n:
    end=min(n,pos+STEP)
    for ins in md.disasm(data[pos:end], BASE+pos):
        icount+=1
        oid=ins.id
        if oid in (ARM_INS_BL, ARM_INS_BLX):
            for op in ins.operands:
                if op.type==ARM_OP_IMM:
                    t=op.imm
                    if BASE<=t<BASE+n:
                        bl_targets.add(t & ~1)
        elif oid==ARM_INS_MOVW:
            ops=ins.operands
            if len(ops)==2 and ops[1].type==ARM_OP_IMM:
                movw_pending[ins.reg_name(ops[0].reg)] = (ops[1].imm, ins.address)
        elif oid==ARM_INS_MOVT:
            ops=ins.operands
            if len(ops)==2 and ops[1].type==ARM_OP_IMM:
                rn=ins.reg_name(ops[0].reg)
                if rn in movw_pending:
                    lo,va0=movw_pending.pop(rn)
                    const=((ops[1].imm & 0xFFFF)<<16)|(lo & 0xFFFF)
                    addr_refs.setdefault(const,[]).append(ins.address)
    pos=end
    print("  swept to 0x%X (%.0f%%), bl_targets=%d, addr_consts=%d" % (pos,100*pos/n,len(bl_targets),len(addr_refs)))

print("total thumb insns decoded:", icount)
print("unique BL targets:", len(bl_targets))

# refs into the high data region (>= 16MB into image) and specifically the CRC table
def dump_refs(target, label):
    hits=addr_refs.get(target,[])
    print("  %-40s %d refs: %s"%(label,len(hits),[hex(h) for h in hits[:8]]))

print("\n=== MOVW/MOVT address constructions of interest ===")
for tgt,label in [(0x912CFF08,"CRC16 table 0x912CFF08"),
                  (0x900FF874,"FirmwareChkLib.c str"),
                  (0x912D077C,"FirmwareUpdateService str"),
                  (0x9128E11F,"A1480_??.BIN str"),
                  (0x900FF888,"SHA round consts")]:
    dump_refs(tgt,label)

# how many consts point into [0x91000000,0x92000000) (the >16MB data region)
hi=sum(1 for c in addr_refs if 0x91000000<=c<0x92000000)
print("\naddress-constants into 0x91xxxxxx region:",hi)

# save BL targets
with open(outdir+"/bl_targets.txt","w") as f:
    for t in sorted(bl_targets):
        f.write("0x%08X\n"%t)
print("wrote bl_targets.txt (%d)"%len(bl_targets))

# save any refs near the CRC table (within +-0x400)
near=[(c,addr_refs[c]) for c in addr_refs if 0x912CFF08-0x400<=c<=0x912CFF08+0x400]
with open(outdir+"/crctable_refs.txt","w") as f:
    for c,vs in sorted(near):
        f.write("const 0x%08X built at: %s\n"%(c,", ".join(hex(v) for v in vs)))
print("wrote crctable_refs.txt (%d consts near CRC table)"%len(near))
