#!/usr/bin/env python3
# EXPERIMENTAL: raise ALL 1080 star-High modes (60/50/30/25/24p) to 76 Mbps max /
# 64 Mbps target. Separate image; confirmed 64 image untouched.
import subprocess, hashlib, os, sys, struct, shutil
TOOL=r"D:\Projects\Nikon Hacking\tools\nikon-expeed-tool"
STOCK_ENC=r"D:\Projects\Nikon Hacking\work\D3400_0113.bin"
STOCK_DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
ROOT=r"D:\Projects\Nikon Hacking"
dec=open(STOCK_DEC,"rb").read()
FBASE=0xC0092
def foff(va): return va-0x90000000+FBASE

NEWMAX=76_000_000; NEWTGT=64_000_000
newhex=(struct.pack("<I",NEWMAX)+struct.pack("<I",NEWTGT)).hex()  # 8 bytes max+tgt

# the 5 star-High 1080 rows: (VA of max field, expected stock max, expected tgt)
HIGH={0x90335B10:(42_000_000,35_000_000),  # 60p
      0x90335B48:(42_000_000,35_000_000),  # 50p
      0x90335B80:(24_000_000,20_000_000),  # 30p
      0x90335BB8:(24_000_000,20_000_000),  # 25p
      0x90335BF0:(24_000_000,20_000_000)}  # 24p
patches=[]
for va,(em,et) in HIGH.items():
    o=foff(va)
    am,at=struct.unpack_from("<II",dec,o)
    assert (am,at)==(em,et), f"stock mismatch @0x{va:08X}: {am/1e6}/{at/1e6} != {em/1e6}/{et/1e6}"
    patches.append(f"b1480_113:0x{va-0x90000000:X}:{newhex}")
print(f"[ok] 5 star-High 1080 rows confirmed at stock; raising all to {NEWMAX/1e6:.0f}/{NEWTGT/1e6:.0f} Mbps")

OUTDIR=os.path.join(ROOT,"work","mods","02b_allfps_76")
os.makedirs(OUTDIR,exist_ok=True)
OUT=os.path.join(OUTDIR,"D3400_allfps-76mbps-EXPERIMENTAL.bin"); OUTDEC=OUT+".dec"
os.chdir(TOOL)
cmd=[sys.executable,"repack_firmware.py","--firmware",STOCK_ENC,"--out",OUT,"--force",
     "--key","key_all.json","--k8","keys/"]+sum((["--patch-module",p] for p in patches),[])
r=subprocess.run(cmd,capture_output=True,text=True)
if r.returncode!=0: print(r.stdout[-1200:]); print("ERR",r.stderr[-1200:]); sys.exit("repack failed")
print("[repack]",[l.strip() for l in r.stdout.splitlines() if "verify" in l or "sha256" in l])
r2=subprocess.run([sys.executable,"decrypt_firmware.py","--key","key_all.json",
    "--firmware",OUT,"--out",OUTDEC,"--force"],capture_output=True,text=True)
if r2.returncode!=0: print("ERR",r2.stderr[-1200:]); sys.exit("decrypt failed")
newdec=open(OUTDEC,"rb").read()
runs=[]; i=0; N=len(dec)
while i<N:
    if newdec[i]!=dec[i]:
        j=i
        while j<N and newdec[j]!=dec[j]: j+=1
        runs.append((i,j-i)); i=j
    else: i+=1
print(f"[diff] {len(runs)} runs (expect 7 = 20B digest + 5x8B bitrate + 2B CRC):")
for o,l in runs: print(f"   @0x{o:06X} len {l} (VA~0x{0x90000000+(o-FBASE):08X})")
# stage
d=os.path.join(ROOT,"modfirmwares","02b_movie-bitrate-ALLfps-76mbps-EXPERIMENTAL")
os.makedirs(d,exist_ok=True)
dst=os.path.join(d,"D3400_0113.bin"); shutil.copyfile(OUT,dst)
print("staged:",dst)
print("SHA-256:",hashlib.sha256(open(dst,'rb').read()).hexdigest())
