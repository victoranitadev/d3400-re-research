> **⚠️ SUPERSEDED 2026-12-16/17.** This doc's conclusion ("modified images are rejected at flash by an
> asymmetric signature below the firmware") was **disproven on real hardware**: a K8-resealed image flashed,
> booted, and measured 54 Mbps (NOTES.md §16). The gate is CRC-16 + K8 keyed-SHA-1 (symmetric), which we
> reseal — not an asymmetric signature. The crypto-primitive analysis below is still accurate (no P-256/
> SHA-256 in-image); the *conclusion drawn from it* was wrong. Kept for the record. Brick risk (bad edit /
> no recovery) still applies.

# D3400 flash-signature wall — feasibility scope (Task A, 2026-12-15)

**Question:** is the firmware-update signature gate patchable *in the firmware
image we can edit*, or does it live below/outside it?

**Verdict: the asymmetric signature verifier is NOT in the loaded firmware image
(b1480 + a1480). A software-only, patch-the-image bypass is therefore NOT
plausible — there is no verifying code in the file we flash to disable or
redirect. Any real bypass is exploit-level or hardware-level (see below).**

This is reconnaissance of the user's own camera for personal modding. It
assesses feasibility honestly; it does not fabricate or overstate a bypass.

## Evidence

### 1. The required crypto math is absent from the image (decisive)
ECDSA P-256 verification is mathematically impossible without the NIST P-256
curve constants (prime p, b, order n, base point). Independent scan of both
decrypted modules (b1480 and a1480):
- **0** occurrences of the P-256 b-coefficient `0x5ac635d8` (LE or BE).
- **0** occurrences of SHA-256 constants (`0x428a2f98`, `0x6a09e667`,
  `0x71374491`) — ECDSA-P256 signatures hash with SHA-256.
- Only `0x00010001` (RSA "exp") appears, but it is a trivially common 32-bit
  value (32k hits) — not evidence of an RSA implementation.
Conclusion: **no P-256 and no SHA-256 primitive exists in plaintext in either
module.** The signature check cannot be executing from code in these images.

### 2. The only "crypto" strings are red herrings
- `"signature"` @VA 0x912EB994 — sits inside an **ICC color-profile** error
  block ("PCS illuminant is not D50", "invalid ICC profile colo…"). It is the
  ICC profile *signature* field, not firmware signing. **0 code refs.**
- `"Certification Authority"` @VA 0x902AD55C — referenced only by an adjacent
  local function FUN_902AD1F4 (two PARAM refs). Standard X.509 terminology;
  consistent with **TLS/PKI for SnapBridge/wireless**, not the updater. Not on
  any update path and with no crypto primitives beside it.
- No `ecdsa / rsa / sha256 / verify / pubkey / mbedtls / openssl / X509 / secp`
  strings anywhere.

### 3. The firmware's own check code is reached from outside the image
- `FirmwareChkLib` (VA 0x900FF874) contains a **SHA-1** implementation — this is
  the **keyed header digest** path (`SHA1(body ‖ K8)`), the symmetric integrity
  check we *can* satisfy by resealing with K8. Its finalize (0x9010052E) and the
  lib entry have **0 callers in the loaded image** → invoked indirectly or from
  an un-loaded stage.
- `"FirmwareUpdateService"` (0x912D077C) is only a **service-name string** in a
  packed diagnostic list, **0 refs** — not a function entry to trace from.
- This matches NOTES §10–§12 (top-level validator had 0 in-image callers) and
  §14: the acceptance machinery is not plainly present in the image.

### 4. Addressing makes in-image confirmation impossible anyway
This firmware addresses static data **r9/SB-relative** (proven in Phase D: 0
absolute-address constructions of known tables). So even the code that *is*
present can't be tied to data by static xref — but that is moot here, because
the P-256/SHA-256 primitives simply do not exist in the image to begin with.

### 5. Community corroboration (NOTES §14)
- **open-camera-firmware** lists the D3400 **READ-ONLY / NO CFW**: bootloader
  enforces a cryptographic signature (ECDSA P-256 / "XP5 Setup Envelope"); the
  header digest is "unverified for re-signing."
- **simeonpilgrim/nikon-firmware-tools #153**: a patched 1.13 image flashed
  "starts the update but cancels without error after some seconds"; maintainer:
  "fails due to … a public key crypto check", "will not accept new firmware that
  is also not signed. **Short of an exploit.**" No D3400 has been CFW'd.

## Classification (the peer's a/b/c)
- **(a) in-image patchable verify function — RULED OUT.** The required P-256 and
  SHA-256 primitives are absent; no genuine signing code or strings exist in
  b1480 or a1480.
- **(b) overlay loaded at update time — possible but unconfirmed.** A
  secondary-decrypted overlay carrying the verifier would appear as opaque
  high-entropy data and run from RAM. No in-image loader for such an overlay was
  identifiable (update handler not locatable; name strings unreferenced). Cannot
  confirm or rule out from the image alone.
- **(c) mask/boot ROM below the firmware — most consistent with all evidence.**
  a1480 ("Firmware A" bootstrap) *also* lacks the constants, so the check sits
  below even the bootstrap — in the EXPEED mask/boot ROM or a secure element.
  This is the classic location for Nikon's flash-time signature enforcement and
  matches open-camera-firmware's "bootloader enforces" wording.

## Feasibility of a bypass (honest)
- **Patch the image to skip/disable the check:** NOT possible — the deciding
  code is not in the file. Our CRC-16 + K8 SHA-1 reseal satisfies only the
  symmetric integrity layer, not the asymmetric signature.
- **Forge a valid signature:** NOT possible — requires Nikon's ECDSA P-256
  private key.
- **Exploit a bug in the verifier:** would require the verifier's code, which is
  not in our image (ROM/overlay). Can't be analyzed from what we have.
- **Boot-ROM / hardware fault-injection (voltage/clock glitch at the verify):**
  the only avenues that bypass an off-image check. Hardware-level, invasive,
  per-body, high brick risk, and **never demonstrated on a D3400**.

**Bottom line:** the wall is below the editable firmware. Modified images (like
the verified bitrate build) are structurally valid and correctly K8-sealed, but
will be **rejected at flash** by the asymmetric check, exactly as #153 observed.
Confirming a mod's effect, or getting past the gate, needs hardware work, not a
better patch. The simple-mod catalog (PATCH_LIBRARY.md) is staged for *if* a
bypass ever exists; today it is not flashable.
