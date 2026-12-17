#!/usr/bin/env python3
# Canonical everyday build: ALL 1080 star-High modes (60/50/30/25/24p) -> 64 Mbps
# max / 54 Mbps target (proven ceiling). Supersedes the 60/50p-only #2.
import subprocess, hashlib, os, sys, struct, shutil
TOOL=r"D:\Projects\Nikon Hacking\tools\nikon-expeed-tool"
STOCK_ENC=r"D:\Projects\Nikon Hacking\work\D3400_0113.bin"
STOCK_DEC=r"D:\Projects\Nikon Hacking\work\D3400_0113.dec"
ROOT=r"D:\Projects\Nikon Hacking"
dec=open(STOCK_DEC,"rb").read(); FBASE=0xC0092
def foff(va): return va-0x90000000+FBASE
NEWMAX=64_000_000; NEWTGT=54_000_000
newhex=(struct.pack("<I",NEWMAX)+struct.pack("<I",NEWTGT)).hex()
HIGH={0x90335B10:(42_000_000,35_000_000),0x90335B48:(42_000_000,35_000_000),
      0x90335B80:(24_000_000,20_000_000),0x90335BB8:(24_000_000,20_000_000),
      0x90335BF0:(24_000_000,20_000_000)}
patches=[]
for va,(em,et) in HIGH.items():
    am,at=struct.unpack_from("<II",dec,foff(va))
    assert (am,at)==(em,et), f"stock mismatch @0x{va:08X}"
    patches.append(f"b1480_113:0x{va-0x90000000:X}:{newhex}")
print(f"[ok] 5 star-High 1080 rows confirmed; -> {NEWMAX/1e6:.0f}/{NEWTGT/1e6:.0f} Mbps")
OUTDIR=os.path.join(ROOT,"work","mods","02_movie-bitrate"); os.makedirs(OUTDIR,exist_ok=True)
OUT=os.path.join(OUTDIR,"D3400_movie-bitrate-ALLfps-64mbps.bin"); OUTDEC=OUT+".dec"
os.chdir(TOOL)
cmd=[sys.executable,"repack_firmware.py","--firmware",STOCK_ENC,"--out",OUT,"--force",
     "--key","key_all.json","--k8","keys/"]+sum((["--patch-module",p] for p in patches),[])
r=subprocess.run(cmd,capture_output=True,text=True)
if r.returncode!=0: print(r.stdout[-1200:]); print("ERR",r.stderr[-1200:]); sys.exit("repack failed")
print("[repack]",[l.strip() for l in r.stdout.splitlines() if "verify" in l or "sha256" in l])
r2=subprocess.run([sys.executable,"decrypt_firmware.py","--key","key_all.json","--firmware",OUT,
    "--out",OUTDEC,"--force"],capture_output=True,text=True)
if r2.returncode!=0: print("ERR",r2.stderr[-1200:]); sys.exit("decrypt failed")
newdec=open(OUTDEC,"rb").read()
runs=[]; i=0; N=len(dec)
while i<N:
    if newdec[i]!=dec[i]:
        j=i
        while j<N and newdec[j]!=dec[j]: j+=1
        runs.append((i,j-i)); i=j
    else: i+=1
# verify NEW values actually decode to 64/54 at all 5 rows
ok=all(struct.unpack_from("<II",newdec,foff(va))==(NEWMAX,NEWTGT) for va in HIGH)
print(f"[diff] {len(runs)} runs; all 5 rows now 64/54? {ok}")
for o,l in runs: print(f"   @0x{o:06X} len {l} (VA~0x{0x90000000+(o-FBASE):08X})")
assert ok, "value check failed"
# make canonical: overwrite modfirmwares/02_movie-bitrate-64mbps/D3400_0113.bin
dst=os.path.join(ROOT,"modfirmwares","02_movie-bitrate-64mbps","D3400_0113.bin")
shutil.copyfile(OUT,dst)
print("canonical staged:",dst)
print("SHA-256:",hashlib.sha256(open(dst,'rb').read()).hexdigest())
