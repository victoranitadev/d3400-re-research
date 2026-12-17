#!/usr/bin/env python3
# Read-only search of the decrypted D3400 firmware for asymmetric-crypto fingerprints.
import sys, re, os

FILES = [
    r"D:\Projects\Nikon Hacking\work\D3400_0113.dec",
    r"D:\Projects\Nikon Hacking\work\modules\a1480_011001.bin",
    r"D:\Projects\Nikon Hacking\work\modules\b1480_113.bin",
]

# NIST P-256 (secp256r1) fixed parameters, big-endian
P256 = {
    "p (prime)":  "ffffffff00000001000000000000000000000000ffffffffffffffffffffffff",
    "b (coeff)":  "5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b",
    "n (order)":  "ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551",
    "Gx":         "6b17d1f2e12c4247f8ce6e563a440f277037d812deb33a0f4a8fe860",
    "Gy":         "4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5",
}

def find_bytes(data, hexpat):
    pat = bytes.fromhex(hexpat)
    hits = []
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0: break
        hits.append(i); start = i + 1
        if len(hits) > 8: break
    # also little-endian 32-bit word-swapped variant for the 32-byte consts
    hits_le = []
    if len(pat) % 4 == 0:
        words = [pat[j:j+4][::-1] for j in range(0, len(pat), 4)]
        patle = b"".join(words)
        start = 0
        while True:
            i = data.find(patle, start)
            if i < 0: break
            hits_le.append(i); start = i + 1
            if len(hits_le) > 8: break
    return hits, hits_le

CRYPTO_STRS = [b"secp256", b"prime256", b"P-256", b"P256", b"ecdsa", b"ECDSA",
               b"ecdh", b"EC_", b"RSA", b"rsa", b"PKCS", b"pkcs", b"X509", b"x509",
               b"sha256", b"SHA256", b"SHA-256", b"signature", b"Signature",
               b"verify", b"Verify", b"pubkey", b"public key", b"PublicKey",
               b"certificate", b"Certif", b"envelope", b"Envelope", b"mbedtls",
               b"openssl", b"OpenSSL", b"BoringSSL", b"wolfSSL", b"tomcrypt",
               b"sign_", b"_sign", b"Asn1", b"ASN1", b"ASN.1", b"der_", b"PEM"]

for f in FILES:
    if not os.path.exists(f):
        print(f"MISSING {f}"); continue
    with open(f, "rb") as fh:
        data = fh.read()
    print(f"\n==== {os.path.basename(f)} ({len(data):,} bytes) ====")
    print("-- P-256 curve constants --")
    any_const = False
    for name, hx in P256.items():
        be, le = find_bytes(data, hx)
        if be or le:
            any_const = True
            print(f"  {name}: BE@{[hex(x) for x in be]}  LE@{[hex(x) for x in le]}")
    if not any_const:
        print("  (none found, big- or little-endian)")
    print("-- crypto strings --")
    found = {}
    for s in CRYPTO_STRS:
        start = 0; c = 0; first = None
        while True:
            i = data.find(s, start)
            if i < 0: break
            if first is None: first = i
            c += 1; start = i + 1
            if c > 50: break
        if c:
            found[s.decode('latin1')] = (c, hex(first))
    if found:
        for k,(c,first) in sorted(found.items(), key=lambda kv: -kv[1][0]):
            print(f"  {k!r}: {c}x  first@{first}")
    else:
        print("  (none)")
