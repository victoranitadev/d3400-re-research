#!/usr/bin/env python3
# Build the JPEG-quality mod: scale the main JPEG quant table (Pair A @VA
# 0x9032AD34, luma+chroma contiguous 128B) down by /2 (floor 1) for higher
# quality. Pair B (thumbnail, B:\T_Lx) left stock. Then re-decrypt + byte-diff.
import subprocess, hashlib, os, sys

TOOL = r"D:\Projects\Nikon Hacking\tools\nikon-expeed-tool"
STOCK_ENC = r"D:\Projects\Nikon Hacking\work\D3400_0113.bin"
STOCK_DEC = r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
OUTDIR = r"D:\Projects\Nikon Hacking\work\mods\38_jpeg-quality"
OUT = os.path.join(OUTDIR, "D3400_jpeg-quality-hi.bin")
OUTDEC = OUT + ".dec"
os.makedirs(OUTDIR, exist_ok=True)

VA   = 0x9032AD34
MODOFF = VA - 0x90000000            # 0x32AD34, offset inside b1480_113 payload
FILEOFF = 0xC0092 + MODOFF          # offset inside the .dec plaintext

STD_LUMA=[16,11,10,16,24,40,51,61,12,12,14,19,26,58,60,55,14,13,16,24,40,57,69,56,
 14,17,22,29,51,87,80,62,18,22,37,56,68,109,103,77,24,35,55,64,81,104,113,92,
 49,64,78,87,103,121,120,101,72,92,95,98,112,100,103,99]
STD_CHROMA=[17,18,24,47,99,99,99,99,18,21,26,66,99,99,99,99,24,26,56,99,99,99,99,99,
 47,66,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,
 99,99,99,99,99,99,99,99,99,99,99,99,99,99,99,99]

dec = open(STOCK_DEC,"rb").read()
stock128 = dec[FILEOFF:FILEOFF+128]
assert list(stock128[:64])==STD_LUMA,   "luma mismatch -- abort"
assert list(stock128[64:])==STD_CHROMA, "chroma mismatch -- abort"
print(f"[ok] stock std JPEG quant pair confirmed @file 0x{FILEOFF:06X} (VA 0x{VA:08X})")

new128 = bytes(max(1, int(v/2 + 0.5)) for v in stock128)
hexstr = new128.hex()
print("  new LUMA  :", list(new128[:64]))
print("  new CHROMA:", list(new128[64:]))

os.chdir(TOOL)
cmd=[sys.executable,"repack_firmware.py","--firmware",STOCK_ENC,"--out",OUT,"--force",
     "--key","key_all.json","--k8","keys/",
     "--patch-module",f"b1480_113:0x{MODOFF:X}:{hexstr}"]
print("\n[repack]"," ".join(cmd[1:]))
r=subprocess.run(cmd,capture_output=True,text=True)
print(r.stdout[-2000:]);
if r.returncode!=0:
    print("STDERR:",r.stderr[-2000:]); sys.exit("repack failed rc=%d"%r.returncode)

# re-decrypt the built image and diff vs stock plaintext
cmd2=[sys.executable,"decrypt_firmware.py","--key","key_all.json",
      "--firmware",OUT,"--out",OUTDEC,"--force"]
r2=subprocess.run(cmd2,capture_output=True,text=True)
print("[decrypt]",r2.stdout.strip()[-400:])
if r2.returncode!=0:
    print("STDERR:",r2.stderr[-1500:]); sys.exit("decrypt failed rc=%d"%r2.returncode)

newdec=open(OUTDEC,"rb").read()
assert len(newdec)==len(dec), "size changed!"
# collect differing runs
runs=[]; i=0; N=len(dec)
while i<N:
    if newdec[i]!=dec[i]:
        j=i
        while j<N and newdec[j]!=dec[j]: j+=1
        runs.append((i,j-i)); i=j
    else: i+=1
print(f"\n[diff] {len(runs)} differing run(s) vs stock plaintext:")
for o,l in runs:
    tag=""
    if o<0x20: tag="= 20B K8/SHA-1 header digest"
    elif o==FILEOFF and l==128: tag="= the 128B JPEG quant edit (VA 0x9032AD34)"
    elif l<=4: tag="= module/pkg CRC"
    print(f"   @0x{o:06X} len {l} (VA~0x{0x90000000+(o-0xC0092):08X}) {tag}")
print("\nSHA-256:", hashlib.sha256(open(OUT,'rb').read()).hexdigest())
print("bytes   :", len(newdec))
