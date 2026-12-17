import sys, re, os
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

path=sys.argv[1]; outdir=sys.argv[2]
os.makedirs(outdir, exist_ok=True)
d=open(path,"rb").read()
base=0x90000000

# Dump full strings (>=5) to file
with open(os.path.join(outdir,"strings.txt"),"w",encoding="utf-8") as f:
    for m in re.finditer(rb"[ -~]{5,}", d):
        f.write("0x%08X\t%s\n" % (m.start(), m.group().decode("ascii","ignore")))
print("wrote strings.txt")

# Disassemble code right BEFORE the SHA-1 constant block at file 0xFF888.
# The SHA-1 round function typically precedes/follows its constants.
for label, start, length, mode in [
    ("code @ file 0xFE800 (Thumb) - approaching FirmwareChkLib", 0xFE800, 0x200, CS_MODE_THUMB),
    ("code @ file 0xFEC00 (Thumb)", 0xFEC00, 0x200, CS_MODE_THUMB),
    ("code @ file 0x100600 (Thumb) - after SHA const block", 0x100600, 0x180, CS_MODE_THUMB),
]:
    print("\n=== %s ===" % label)
    md = Cs(CS_ARCH_ARM, mode)
    cnt=0
    for ins in md.disasm(d[start:start+length], base+start):
        print("  0x%08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
        cnt+=1
        if cnt>=40: break
