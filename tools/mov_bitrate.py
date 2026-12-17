#!/usr/bin/env python3
# Dependency-free MOV/MP4 analyzer: reports duration, resolution, fps, and the
# measured VIDEO-stream bitrate (sum of sample sizes / track duration) plus the
# overall file bitrate. Reads only atom headers + the stsz table (not mdat), so
# it handles multi-hundred-MB files cheaply. Treats the file as untrusted data.
import sys, struct, os

path = sys.argv[1]
fsize = os.path.getsize(path)
f = open(path, "rb")

traks = []            # list of dicts
cur = None            # current trak being filled

def read_atoms(start, end, depth=0):
    global cur
    off = start
    CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"udta"}
    while off < end - 8:
        f.seek(off)
        hdr = f.read(8)
        if len(hdr) < 8: break
        size = struct.unpack(">I", hdr[:4])[0]
        typ = hdr[4:8]
        hsize = 8
        if size == 1:
            size = struct.unpack(">Q", f.read(8))[0]; hsize = 16
        elif size == 0:
            size = end - off
        if size < hsize: break
        body = off + hsize
        bend = off + size

        if typ == b"trak":
            cur = {"w":0,"h":0,"ts":0,"dur":0,"hdlr":None,"bytes":0,"nsamp":0}
            traks.append(cur)
        if typ in CONTAINERS:
            read_atoms(body, bend, depth+1)
        elif typ == b"mvhd":
            f.seek(body); ver = f.read(1)[0]
            f.seek(body + (20 if ver==1 else 12))
            if ver==1:
                ts = struct.unpack(">I", f.read(4))[0]; dur = struct.unpack(">Q", f.read(8))[0]
            else:
                ts = struct.unpack(">I", f.read(4))[0]; dur = struct.unpack(">I", f.read(4))[0]
            read_atoms.movie = (ts, dur)
        elif typ == b"mdhd" and cur is not None:
            f.seek(body); ver = f.read(1)[0]
            f.seek(body + (20 if ver==1 else 12))
            if ver==1:
                cur["ts"]=struct.unpack(">I",f.read(4))[0]; cur["dur"]=struct.unpack(">Q",f.read(8))[0]
            else:
                cur["ts"]=struct.unpack(">I",f.read(4))[0]; cur["dur"]=struct.unpack(">I",f.read(4))[0]
        elif typ == b"hdlr" and cur is not None:
            f.seek(body+8); cur["hdlr"]=f.read(4)
        elif typ == b"tkhd" and cur is not None:
            f.seek(body); ver=f.read(1)[0]
            f.seek(bend-8)
            w=struct.unpack(">I",f.read(4))[0]>>16; h=struct.unpack(">I",f.read(4))[0]>>16
            cur["w"],cur["h"]=w,h
        elif typ == b"stsz" and cur is not None:
            f.seek(body); f.read(4)  # ver/flags
            samp_size=struct.unpack(">I",f.read(4))[0]; count=struct.unpack(">I",f.read(4))[0]
            cur["nsamp"]=count
            if samp_size!=0:
                cur["bytes"]=samp_size*count
            else:
                tbl=f.read(4*count); cur["bytes"]=sum(struct.unpack(">%dI"%count, tbl)) if count else 0
        off = bend
    return

read_atoms.movie=(0,0)
read_atoms(0, fsize)

print(f"file        : {path}")
print(f"size        : {fsize:,} bytes ({fsize/1e6:.1f} MB)")
mts,mdur = read_atoms.movie
mv_sec = mdur/mts if mts else 0
print(f"duration    : {mv_sec:.2f} s")
print(f"overall rate: {fsize*8/mv_sec/1e6:.1f} Mbps\n" if mv_sec else "overall rate: n/a\n")
for t in traks:
    kind = t["hdlr"].decode("latin1","replace") if t["hdlr"] else "?"
    dsec = t["dur"]/t["ts"] if t["ts"] else 0
    br = t["bytes"]*8/dsec/1e6 if dsec else 0
    extra=""
    if kind=="vide":
        fps = t["nsamp"]/dsec if dsec else 0
        extra=f"  {t['w']}x{t['h']}  {fps:.2f} fps"
    print(f"track[{kind}] dur {dsec:.2f}s  {t['bytes']:,} B  => {br:.1f} Mbps{extra}")
