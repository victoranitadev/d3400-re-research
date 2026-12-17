import sys, struct, re
import numpy as np

path = sys.argv[1]
base = 0x90000000
d = open(path, "rb").read()
print("file:", path, "size:", len(d), "base: 0x%08X" % base)

def va(off): return base + off

def find_all(needle):
    out, pos = [], 0
    while True:
        p = d.find(needle, pos)
        if p < 0: break
        out.append(p); pos = p+1
    return out

print("\n=== K8 bytes (<REDACTED: K8 recovered locally, not published>) and orderings ===")
k8 = bytes.fromhex("<REDACTED_K8_NOT_PUBLISHED>")
for label, needle in [("K8 as-is", k8), ("K8 reversed", k8[::-1])]:
    hits = find_all(needle)
    print("  %-12s %s" % (label, [hex(x) for x in hits[:10]] or "none"))

print("\n=== SHA-1 init constants (LE words) ===")
sha_init = [0x67452301,0xEFCDAB89,0x98BADCFE,0x10325476,0xC3D2E1F0]
sha_round = [0x5A827999,0x6ED9EBA1,0x8F1BBCDC,0xCA62C1D6]
for name, consts in [("init", sha_init), ("round", sha_round)]:
    for c in consts:
        hits = find_all(struct.pack("<I", c))
        if hits:
            print("  %-6s 0x%08X : file %s  (VA %s)" % (name, c,
                  [hex(x) for x in hits[:6]], [hex(va(x)) for x in hits[:3]]))

print("\n=== CRC-16 CCITT poly 0x1021 as immediate / halfword ===")
for c in [struct.pack("<H",0x1021), struct.pack("<I",0x1021), struct.pack("<H",0x8408)]:
    hits = find_all(c)
    print("  %r : %d hits %s" % (c.hex(), len(hits), [hex(x) for x in hits[:6]]))

# CRC-16/XMODEM 256-entry table starts 0x0000,0x1021,0x2042,0x3063,...
print("\n=== CRC-16/XMODEM lookup table (0000 1021 2042 3063 ...) ===")
tbl = struct.pack("<4H", 0x0000,0x1021,0x2042,0x3063)
for p in find_all(tbl):
    print("  table @ file 0x%08X  VA 0x%08X" % (p, va(p)))
tblBE = struct.pack(">4H", 0x0000,0x1021,0x2042,0x3063)
for p in find_all(tblBE):
    print("  table(BE) @ file 0x%08X  VA 0x%08X" % (p, va(p)))

print("\n=== key strings (offset -> VA) ===")
kws = [b"firmware", b"Firmware", b"FIRMWARE", b"update", b"Update", b"UPDATE",
       b"b1480", b"a1480", b"1480", b"Nikon", b"Copyright", b"Ver.", b"version",
       b"SHA", b"CRC", b"check", b"verif", b"invalid", b"illegal", b"card",
       b"T-Kernel", b"ITRON", b"VxWorks", b"MOVIE", b"movie", b"bitrate",
       b"Bitrate", b"H264", b"h264", b"GOP", b"RECLIMIT", b"recording", b"limit"]
for kw in kws:
    hits = find_all(kw)
    if hits:
        shown = ", ".join("0x%08X" % h for h in hits[:4])
        print("  %-12s %3d hits  first VA 0x%08X  [%s]" % (kw.decode(), len(hits), va(hits[0]), shown))

print("\n=== ASCII strings mentioning firmware/update/version (with context) ===")
seen = 0
for m in re.finditer(rb"[ -~]{5,}", d):
    s = m.group().decode("ascii","ignore")
    low = s.lower()
    if any(k in low for k in ("firmware","update","upgrade","version","ver.","b1480","a1480","rom","flash")):
        print("  0x%08X (VA 0x%08X)  %s" % (m.start(), va(m.start()), s))
        seen += 1
        if seen >= 60: break
