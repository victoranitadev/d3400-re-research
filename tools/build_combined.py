#!/usr/bin/env python3
# Build the COMBINED image: #2 movie bitrate (64/54 Mbps) + #38 JPEG quality (/2).
# Then stage single-mod #38 and the combined into modfirmwares/ as D3400_0113.bin.
import subprocess, hashlib, os, sys, shutil

TOOL=r"D:\Projects\Nikon Hacking\tools\nikon-expeed-tool"
STOCK_ENC=r"D:\Projects\Nikon Hacking\work\D3400_0113.bin"
STOCK_DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
ROOT=r"D:\Projects\Nikon Hacking"
dec=open(STOCK_DEC,"rb").read()

# --- #38 JPEG quant /2 (recompute identically) ---
VA_JPEG=0x9032AD34; MODOFF_JPEG=VA_JPEG-0x90000000; FOFF=0xC0092+MODOFF_JPEG
stock128=dec[FOFF:FOFF+128]
new128=bytes(max(1,int(v/2+0.5)) for v in stock128)
jpeg_hex=new128.hex()

# --- #2 bitrate: 8B @0x335B10 and @0x335B48 -> 64M(0090d003)+54M(80f93703) ---
BR_HEX="0090d00380f93703"
# sanity: stock there must be 80de8002 c00e1602 (42M,35M)
for moff in (0x335B10,0x335B48):
    fo=0xC0092+moff
    assert dec[fo:fo+8].hex()=="80de8002c00e1602", f"bitrate stock mismatch @{moff:X}: {dec[fo:fo+8].hex()}"
print("[ok] stock bitrate + JPEG anchors confirmed")

OUT=os.path.join(ROOT,"work","mods","combined_02_38","D3400_combined.bin")
os.makedirs(os.path.dirname(OUT),exist_ok=True)
OUTDEC=OUT+".dec"
os.chdir(TOOL)
cmd=[sys.executable,"repack_firmware.py","--firmware",STOCK_ENC,"--out",OUT,"--force",
     "--key","key_all.json","--k8","keys/",
     "--patch-module",f"b1480_113:0x335B10:{BR_HEX}",
     "--patch-module",f"b1480_113:0x335B48:{BR_HEX}",
     "--patch-module",f"b1480_113:0x{MODOFF_JPEG:X}:{jpeg_hex}"]
r=subprocess.run(cmd,capture_output=True,text=True)
if r.returncode!=0:
    print(r.stdout[-1500:]); print("ERR",r.stderr[-1500:]); sys.exit("repack failed")
print("[repack] OK  ", [l for l in r.stdout.splitlines() if "verify" in l or "sha256" in l])

r2=subprocess.run([sys.executable,"decrypt_firmware.py","--key","key_all.json",
     "--firmware",OUT,"--out",OUTDEC,"--force"],capture_output=True,text=True)
if r2.returncode!=0: print("ERR",r2.stderr[-1500:]); sys.exit("decrypt failed")
newdec=open(OUTDEC,"rb").read()
runs=[]; i=0; N=len(dec)
while i<N:
    if newdec[i]!=dec[i]:
        j=i
        while j<N and newdec[j]!=dec[j]: j+=1
        runs.append((i,j-i)); i=j
    else: i+=1
print(f"[diff] {len(runs)} runs:")
for o,l in runs:
    print(f"   @0x{o:06X} len {l} (VA~0x{0x90000000+(o-0xC0092):08X})")
print("combined SHA-256:",hashlib.sha256(open(OUT,'rb').read()).hexdigest())

# --- stage into modfirmwares/ as the camera-correct name D3400_0113.bin ---
def stage(src, folder):
    d=os.path.join(ROOT,"modfirmwares",folder); os.makedirs(d,exist_ok=True)
    dst=os.path.join(d,"D3400_0113.bin"); shutil.copyfile(src,dst)
    print(f"  staged {folder}/D3400_0113.bin  sha={hashlib.sha256(open(dst,'rb').read()).hexdigest()[:16]}")
print("[stage]")
stage(os.path.join(ROOT,"work","mods","38_jpeg-quality","D3400_jpeg-quality-hi.bin"),"38_jpeg-quality-hi")
stage(OUT,"combined_02_38")
print("[done]")
