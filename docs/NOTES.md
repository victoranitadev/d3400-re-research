# Nikon D3400 firmware — notes

Date: 2026-12-14. Originals untouched; all work on copies in `./work`. Camera accessed read-only.
Installed tools and how to remove them: see [INSTALLED.md](INSTALLED.md).

## Status

| Step | Status |
|------|--------|
| 1. Inventory, hashes, extract | Done |
| 2. Analyze .bin (header, strings, binwalk, entropy) | Done |
| 2b. Decrypt with community keys (read-only) | Done — all CRCs verify (§6) |
| 3. Architecture / load address / tables | Arch = ARM LE 32 v7; readable now; tables not yet mapped |
| 4. Camera info via gphoto2 (read-only) | Done |
| 5. Notes and verdict | Done — see Verdict / §7 brick assessment |
| 7. Can a modified image run on camera? | **CONFIRMED YES (2026-12-16)** — real D3400 accepted + ran a resealed mod; bitrate mod measured working (§16). Brick risk persists (no recovery). |
| 8. Disassembly / update-validation code | Base 0x90000000; FirmwareChkLib + SHA-1 + CRC located (§8) |
| 9. Mod candidates + local test env + confidence | §9 — honest ceiling well below "90% safe" |
| 10. Unicorn validator harness | Built & runs real code; CRC/SHA not located (§10) |
| 11. Memory map | Flat 0x90000000 confirmed correct; real blocker is decompiler, not the map (§11) |
| Mod docs | mods.md (flag/table) + experimentalmods.md (code/hardware-gated) |
| 12. Ghidra setup | **Working** (11.4.3 + JDK 21); exports to work/ghidra/ (§12) |
| Mod-build gate | Lifted 2026-12-14 (user sent `GO MODS NOW`). No flashing — build/verify images only |
| Mod builds | 1 functional image built+verified (#2 bitrate 64/54) in `modfirmwares/`; rest blocked (§11) |
| ⚠️ Flash acceptance | **Cryptographically blocked** — bootloader needs an asymmetric signature (ECDSA P-256); modified images are rejected at flash (§14). Confirmed by community + a failed flash |

## 1. Files

| File | Size (bytes) | SHA-256 |
|------|-------------:|---------|
| `F-D3400-V113W.exe` | 20,247,440 | `da11323b16af7adec63dbccaf3385679bcb02f12fe0cffac8a72f868f124f2fc` |
| `D3400Update/D3400_0113.bin` | 24,139,012 | `4310b8739598f9ebd78021cb95158423eb1481e69eeab782dcf6c6435712f37a` |
| `work/D3400_0113.bin` (copy) | 24,139,012 | same as original (verified) |

- The `.bin` was already extracted (dated 2018-05-30); the `.exe` was not run.
- Source: Nikon Download Center, firmware page 284 (from `instructionsfromtheweb.txt`).
- `D3400_0113.bin.png` in the project root (16:26) was produced outside this session and has not been reviewed here. This session's own entropy graph is `work/entropy_D3400_0113.png`.

## 2. Analysis of `work/D3400_0113.bin` (read-only)

Header (first bytes), hex:

```
00000000: 5bcc a458 f52c bfcb 89f4 cc81 cd47 702a  [..X.,.......Gp*
00000010: fe6a e741 cb90 e4ab 0038 5758 2d57 4cc1  .j.A.....8WX-WL.
00000020: 2020 2020 2020 2020 ... (32 bytes of 0x20 "spaces") ...
00000040: 5072 31f3 ...                            Pr1.
```

- **Header / magic:** no known file-format magic. The only readable text in the whole file is a tiny
  plaintext descriptor near the start — a model tag `8WX-WL` at 0x18, a run of spaces, and `Pr1` at 0x40.
  Everything after that is high-entropy bytes.
- **binwalk 3.1.0:** `Analyzed 1 file for 85 file signatures ... ` → **0 signatures found**. No compression
  container, no filesystem, no embedded files, no recognizable code or headers anywhere in 24 MB.
- **Byte statistics:** overall Shannon entropy **8.0000 bits/byte** (the maximum). All 256 byte values
  present; distribution near-perfectly uniform (each of the most common bytes ≈ 0.393 %, i.e. 1/256).
- **Entropy per 64 KB block (369 blocks):** min 7.9965, max 8.0000, mean 7.9981, stdev 0.0009 — flat at
  the ceiling across the entire file, including the very first block. **No block below 7.0.**
  Graph: `work/entropy_D3400_0113.png`.
- **Strings:** ~45,186 "strings" of ≥6 printable chars, but they are all random-byte noise (expected by
  chance in 24 MB of uniform data); none are real words, symbols, paths or messages. The only genuine text
  is the header tag above.

## 3. Architecture / load address / feature tables

**Not determinable from the image here**, because the payload is encrypted (below): no load address or
settings/feature tables (video bitrate, GOP, feature flags) are visible without decrypting first. The CPU
architecture is nonetheless known from community decompilation of this exact file — **ARM little-endian
32-bit v7** (see Research). Load address and tables would require a local decrypt (not attempted this
session).

## 4. Camera (gphoto2, read-only)

- Model: Nikon D3400, **firmware V1.13** — same version as `D3400_0113.bin`.
- USB ID 04B0:043D; detected by gphoto2 at `usb:002,005` after switching the driver to WinUSB.
- Full output: `work/camera_info.txt` (1,832 lines: `--summary`, `--list-config`, `--get-config` for every setting).
  It contains the camera serial number; don't share it unredacted.
- No `--set-config`, capture, upload or delete commands were sent.

## Commands used

```powershell
sha256sum F-D3400-V113W.exe D3400Update/D3400_0113.bin      # (Git Bash)
cp -p D3400Update/D3400_0113.bin work/                       # (Git Bash)

# analysis (step 2), all read-only on the copy:
xxd -l 256 work/D3400_0113.bin                               # header / magic bytes
tools\bin\binwalk.exe work/D3400_0113.bin                    # signature scan -> 0 hits
.\.venv\Scripts\python.exe -I analyze.py work/D3400_0113.bin entropy.txt   # entropy + strings + histogram
.\.venv\Scripts\python.exe -I plot.py entropy.txt work/entropy_D3400_0113.png  # entropy graph

# gphoto2 (MSYS2 UCRT64 build needs these per shell)
$env:IOLIBS = "C:\msys64\ucrt64\lib\libgphoto2_port\0.12.2"
$env:CAMLIBS = "C:\msys64\ucrt64\lib\libgphoto2\2.5.34"
C:\msys64\ucrt64\bin\gphoto2.exe --auto-detect
C:\msys64\ucrt64\bin\gphoto2.exe --summary
C:\msys64\ucrt64\bin\gphoto2.exe --list-config
C:\msys64\ucrt64\bin\gphoto2.exe --get-config <each /main/... entry>
```

Setup issues solved along the way:
- Windows' MTP driver (`wpdmtp.inf`) held the camera; replaced with WinUSB via Zadig 2.9, then replug.
- MSYS2 gphoto2 looked for plugins in a build-time path (`D:/M/msys64/...`); fixed with `IOLIBS`/`CAMLIBS`.

## Verdict

**As shipped: encrypted (high confidence). Now decrypted and readable** using recovered community keys.
The encryption is a known, reverse-engineered scheme — not a real cryptographic barrier.

- **As shipped** the image is encrypted: binwalk finds nothing, entropy is a flat 8.0 bits/byte from the
  first block, no strings/code/tables are visible. (See §2.)
- **Decrypted** (§6) it is plainly readable: entropy drops to 6.13 bits/byte (31 % zeros), binwalk finds
  `Copyright Nikon Corp.`, the banner `D3400  Firmware A Copyright Nikon Corp.`, hundreds of embedded PNG
  UI graphics, and ARM Thumb code. CPU: **ARM little-endian 32-bit v7**.

So for the stated goal — reverse-engineering the firmware to find video bitrate/GOP tables or feature
flags — the payload **can** now be read and disassembled. What is *not* solved is making a modified image
the camera will actually boot (see §7).

## 6. Decryption (done this session, read-only on the copy)

Decrypted with the community tool `tools/nikon-expeed-tool` (LuoStickmin, GPL-3.0), using its shipped
vendor-wide XOR tables (`key_all.json`). The D3400 is a **wrapper-B** image: 20-byte keyed digest + 12
bytes, then 32 `0x20` spaces at 0x20, then the body. This matches our hex dump exactly.

```powershell
# decrypt -> validates module directory + all CRC-16 (0x1021) checks, then writes:
python decrypt_firmware.py --key key_all.json `
  --firmware work\D3400_0113.bin --out work\D3400_0113.dec
```

Result: **all 2 module CRCs + the package CRC verify.** Output `work/D3400_0113.dec` (24,139,012 B).

| Module | Body offset | Length | What |
|--------|------------:|-------:|------|
| `a1480_011001.bin` | 0x70 | 0x000c0002 (~786 KB) | sub-CPU / bootstrap module |
| `b1480_113.bin`    | 0xc0072 | 0x01645462 (~23.3 MB) | main firmware (code, UI PNGs, tables) |

The XOR key is a **vendor-wide static table recovered from ciphertext statistics**, not a per-camera
secret and not an official Nikon key. Nothing camera-specific is needed to decrypt.

Step 3 (load address / feature tables) is now *possible* from `work/D3400_0113.dec` (e.g. disassemble
`b1480_113.bin` as ARM Thumb, hunt for movie bitrate/GOP tables). Not yet carried out this session.

## 7. Can a MODIFIED image actually run on the camera? (brick assessment)

**Honest answer: not provable today, and flashing carries a real, unrecoverable brick risk.** This is the
hard part of the goal, and it is *not* solved by the decryption.

What *is* proven (non-destructive, done here):

- The repack pipeline is **bit-exact**. `repack_firmware.py --selftest` with the recovered D3400 key
  `K8 = <REDACTED: K8 recovered locally, not published>` (`keys/d3400_0113_k8.json`) rebuilt the image and produced output
  **byte-identical to the original**, SHA-256 `4310b873…`. The 20-byte header digest `SHA1(body ‖ K8)`
  was verified against the stock image *and* recomputed from scratch and matched. So a modified image can
  be sealed into a structurally-valid, correctly-keyed container.

Why that still does **not** mean the camera will run it:

- The header digest is a **keyed digest, not an asymmetric signature** — it stops casual edits, not a
  determined one with K8. The tool therefore *assumes* the camera's updater only checks CRC + this digest.
  Whether the D3400 updater/bootloader does any further verification is **unknown and untested.**
- **No one has hardware-verified a modified flash on a D3400** through this toolchain. The repo states it
  "has not hardware-verified flashing." Even the most-validated model (D7500) was digest-verified on real
  images but explicitly **"not flashed."**
- The **only** real-hardware D3400 data point is a **single anonymous Discord report** that K8 was used to
  change the Live-View timeout — no version, offset, value or procedure, not reproduced. That is one
  anecdote, not a safe, repeatable method.

Brick risk and recovery (from Nikon practice + community reports):

- Nikon DSLRs have **no user recovery mode** for a rejected/corrupt firmware. The normal "put the official
  `.bin` on a card and reflash" only works if the camera still boots enough to run the updater. If a bad
  image kills the boot, that path is gone.
- Nikon's own warning: interrupting an update or operating controls during it can leave the camera
  inoperable. Recovery from a true brick is **authorized service — often a mainboard replacement.**
- Modifying firmware voids warranty; there is no published Nikon recovery for modified firmware.

### Recommendation

- Reverse-engineering / reading: **green light.** Work from `work/D3400_0113.dec`; nothing here touches
  the camera.
- Building a modified image: fine to do and validate locally (repack + `--selftest` on the unmodified
  body proves the pipeline; a real mod can then be repacked the same way).
- **Flashing a modified image to the camera: not done here, and not advisable as a sure thing.** It is an
  unverified, non-reversible step with no recovery mode and only one unreproduced anecdote that it works
  on a D3400. If pursued, it is a deliberate, accept-the-brick-risk decision for the camera's owner to
  make and perform — ideally first reproduced by others and, if possible, on a spare body. This session
  kept the camera strictly read-only.

## Research — is a D3400 decryptor available? (2026-12-14, web)

**Yes.** The D3400 firmware encryption is reverse-engineered and `D3400_0113.bin` (our exact file,
SHA-256 `4310b873…`) is listed as decryptable by two independent community projects. nikonhacker.com's
own site did not surface a D3400 tool in search; the current work is on GitHub, descended from the older
WonderLantern / nikon-fw-key-tool efforts.

The format both projects describe **matches our hex dump exactly**: a 32-byte header (20-byte digest +
bytes) followed by 32 bytes of `0x20` ("spaces"), then the payload under a **3-table XOR keystream**
(three 256-byte tables, 16 MiB period) with CRC-16 (poly 0x1021 / XMODEM) integrity checks. The XOR
tables are **vendor-wide static values recoverable from the ciphertext itself** by statistics — not a
per-camera secret and not an official Nikon key.

| Project | Covers D3400 | Decrypt | Repack/re-sign | License | Lang | Maintained | Notes |
|---|---|---|---|---|---|---|---|
| [LuoStickmin/Nikon-Expeed-4-and-5-firmware-tool](https://github.com/LuoStickmin/Nikon-Expeed-4-and-5-firmware-tool) | 0110 & **0113**, "verified" | Yes (keys from ciphertext; ships `key_all.json`) | Partial — disclaims camera will accept it | GPL-3.0 | Python 3.12 + NumPy (Capstone optional) | Active (commits to 2026-11-30), 13★ | Digest `SHA1(body‖K8)`, K8 recovered. Explicitly ships **no** flashable product. |
| [iampaulc/nikon-d3400-firmware-tools](https://github.com/iampaulc/nikon-d3400-firmware-tools) | **0113** only | Yes (unpack) | No — labelled READ-ONLY | none shown | Node.js | New, minimal, 0★, 1 commit | Includes a Ghidra 12.2 decompilation (15,363 fns); modules `a1480_011001.bin`, `b1480_113.bin`; CPU `ARM:LE:32:v7`. |

Caveats before using either:
- **Untrusted third-party code.** Neither has been reviewed here. Run only on the copy in `./work`,
  isolated, offline, and read what the scripts do first. LuoStickmin is GPL-3.0 and actively maintained,
  so it's the better-supported choice; iampaulc has no license (so no grant to use/modify its code).
- **Copyright.** Nikon's firmware is copyrighted ("Reproduction Not permitted"). Decrypting your own
  copy for personal analysis of your own camera is the stated goal; do not redistribute the firmware or
  decrypted output.
- **Flashing stays out of scope.** Both projects stress their output is an integrity-checked repack, not
  a valid re-signed image, and do not guarantee the camera accepts it — i.e. brick risk. This assessment
  is about readability, not modifying the camera.

## 8. Disassembly and update-validation code (static, read-only on the copy)

Analysis is of `work/modules/b1480_113.bin` (main firmware, 23,352,416 B, sliced from the `.dec`).

**Base address: `0x90000000`, ARM (ARMv7 LE).** Proven from the exception vector table at the module
start: offsets 0x00–0x1F are `LDR PC,[PC,#0x18]` (`E59FF018`) entries; the handler literal pool at 0x20
holds `0x903020EC` (reset), `0x90319C80`, `0x90319D30`, … — all in `0x90xxxxxx`. Reset handler VA
`0x903020EC`. Clean Thumb functions disassemble at e.g. VA `0x900FE800`.

**Tooling note:** Ghidra 12.2 would not run here — it requires JDK 25, and on JDK 25 its bundled Apache
Felix OSGi layer crashes on any `-postScript` run (`Felix.handleJavaVersionChange` NPE); a clean config
wipe did not fix it. So the work below is Capstone-based, not Ghidra decompilation. Exports:
`work/analysis/functions.txt` (34,287 prologue-heuristic entry points), `work/analysis/strings.txt`
(all strings). `work/ghidra/README.txt` records the blocker.

**What validates an update image — located (file offset → nominal code VA):**

| Item | File offset | VA (code region) | Evidence |
|------|------------:|------------------|----------|
| `FirmwareChkLib.c` (source name) | 0x000FF874 | 0x900FF874 | firmware-check library, embedded filename |
| SHA-1 round constants `5A827999 6ED9EBA1 8F1BBCDC CA62C1D6` | 0x000FF888–0x001005AC | 0x900FF888… | a SHA-1 implementation sits inside FirmwareChkLib |
| SHA-1 init constants `67452301 EFCDAB89 … C3D2E1F0` | 0x001005B4 | 0x901005B4 | " |
| CRC-16/XMODEM table (`0000 1021 2042 3063 …`, poly 0x1021) | 0x012CFF08 | — (data region) | the integrity CRC the container uses |
| `FirmwareUpdateService` | 0x012D077C | — | the update task |
| `StartAfterFlashLoad2` | 0x012D0588 | — | post-load/flash step |
| Card scan patterns `A1480_??.BIN`, `B1480_??.BIN` | 0x0128E11F | — | filenames the updater looks for on the SD card |
| Module name templates `A1480_??????????`, `B1480_??????????` | 0x000D7488 | 0x900D7488 | — |

**What is checked, as far as proven:** CRC-16/XMODEM (poly 0x1021) over each module and the package
(the same checks `decrypt_firmware.py` re-verifies), plus a SHA-1 implementation inside FirmwareChkLib.
Instruction-level confirmation of *what the SHA-1 is compared against* could not be completed without a
working decompiler/xref engine (Ghidra blocked; the string/CRC-table data VAs are in a separately-loaded
region, so flat base+offset xref search found no literal-pool references — mapping that needs Ghidra).

**Decisive clue for the brick question: the key `K8 = <REDACTED: K8 recovered locally, not published>` appears NOWHERE in either module**
(searched both byte orders). The camera therefore cannot be recomputing/verifying the wrapper-B keyed
digest `SHA1(body‖K8)` — it does not possess K8. That digest is almost certainly a **Nikon build-side**
artifact, not a camera-enforced check. The camera's own gate is most likely the CRC-16 integrity checks
(which a correct repack reproduces), with SHA-1 used for something else (plain integrity/identity). This
is consistent with the community's single D3400 success report. It is a strong inference, **not** a proof
that the camera does no other verification (e.g. in SoC mask ROM / bootloader outside the update image).

## 9. Mod candidates, a local test rig, and the real confidence ceiling

### 9a. Top-20 "things to try forcing in" (candidates to investigate in `D3400_0113.dec` — NOT confirmed)

The D3400 shares the EXPEED-4 platform with higher models, so many entry-level limits are software flags
over hardware that exists. Ranked roughly by (likelihood the capability is present) × (flag/table flip vs
new code) × (low risk). **All are hypotheses to locate and test, not proven menu items.**

1. Video record-time limit (remove/extend the ~10/20-min cap) — a duration constant/table.
2. Video bitrate (H.264) — raise the quality/bitrate table entries.
3. Live-View auto-off timeout — the one mod with a community success report (LV timeout).
4. Interval timer / built-in time-lapse (absent on D3400; present on siblings) — feature flag.
5. Exposure/WB/flash bracketing — feature flag.
6. Auto-ISO ceiling and expanded ISO (Hi) range — limit table.
7. Additional metering modes (e.g. spot) — mode-enable flag.
8. Extra frame-rate/resolution movie modes (e.g. 1080/24p, 720/120) — movie-mode table.
9. Clean HDMI output (strip overlays) during LV/movie — output flag.
10. Longer bulb / extra slow shutter steps, flash-sync tweaks — timing table.
11. Additional AF-area modes or AF fine-tune — mode flags.
12. Custom-setting banks / U1–U2 user modes — menu-availability flags.
13. Continuous-shooting fps / buffer depth — limit constants.
14. Focus peaking in LV (if the codepath exists) — feature flag.
15. Zebra / exposure warnings in LV — feature flag.
16. Non-CPU lens data / "shoot without lens" — interlock flag.
17. Expanded RAW options (e.g. uncompressed/other bit depth) if codepath exists — format flag.
18. Region/language table changes; remove region gating — string/flag table.
19. Third-party battery (EN-EL14 clone) acceptance — battery-auth table.
20. Boot/menu branding and hidden service-menu entries — strings + menu flags.

(Several — mic-jack audio, anything needing absent hardware — are likely dead ends; verify against
hardware, not just firmware.)

### 9b. A local test rig you can actually build (offline, on copies only)

1. **Format/round-trip harness (already working, 100% reliable):** `decrypt_firmware.py` re-validates every
   module + package CRC; `repack_firmware.py --k8 keys/ --selftest` proves a rebuild is bit-identical to
   stock. After a mod: decrypt → diff against stock `.dec` (confirm only intended bytes changed) → repack
   with `--k8` → decrypt the repack → all CRCs + the recomputed `SHA1(body‖K8)` must pass. This proves the
   container is *well-formed*; it does **not** prove the camera accepts it.
2. **Function-level CPU emulation (novel, the high-value step):** load `b1480_113.bin` at `0x90000000` in
   **Unicorn Engine** (ARM), and emulate the camera's *own* FirmwareChkLib validation routine with your
   modified image as input, stubbing RAM/peripherals. If the camera's validator returns "accept" on your
   modified image, that is the strongest possible local evidence it would pass the in-firmware check — a
   test the community has not published. Requires isolating that function's entry/inputs (next RE step).
3. **Static proof of the gate:** finish disassembling FirmwareChkLib to show exactly what it compares
   (CRC only? SHA vs a stored value? any signature?). If it is CRC + structure only, a correct repack
   passes by construction.

### 9c. The honest confidence ceiling

**You cannot reach ">90% certain everything works and is safe" for flashing from local testing alone.**
Reasons, concrete:

- **Out-of-image checks are invisible here.** Any verification in the SoC mask ROM / first-stage
  bootloader is not in the update `.bin`, so no amount of analysis of `b1480` can rule it out. (K8's
  absence makes an in-firmware keyed-digest check unlikely, which is encouraging — but not conclusive.)
- **The write step is a physical risk** independent of validation: interrupted power or a bad flash block
  during the update can brick the camera on its own.
- **No recovery mode.** If a bad image kills the boot, the card-reflash path is gone; recovery is Nikon
  service / mainboard replacement.

Best achievable from local work: **high confidence the modified image is format-valid and would pass the
camera's in-firmware validator (if function-level emulation confirms it)** — realistically ~70–85 % that
it is *accepted and boots*, not >90 % that it is *safe*. Closing the gap to near-certainty is **empirical
only**: reproduce the community's exact reported mod first, and test on a **sacrificial/spare D3400 body**,
never the primary one. This session did none of that and kept the camera read-only.

## 10. Unicorn emulation harness (built; validator not yet located)

Goal: run the camera's *own* validation code on a (modified) image in emulation, to test acceptance
without flashing. Scripts saved in `tools/re-scripts/` (my own code, not third-party):
`harness.py` (behavioral CRC search), `sha_search.py` (SHA-1 search), `trace_sanity.py` (rig check),
plus the earlier `slice_and_base.py`, `find_validation.py`, `characterize.py`, `sha_region.py`.

**The rig works.** `trace_sanity.py` maps `b1480_113.bin` flat at `0x90000000` in Unicorn (ARM) and
executes real firmware Thumb code: the trace from VA `0x900FE81A` matches the static disassembly
instruction-for-instruction (`push {r3,r4,r5,lr}; ldr r1,[r1,#0x10]; cmp r1,#2; …; movw r1,#0x201d`).
So emulation of this firmware is viable in principle.

**What was tried, and the result (null):**
- `harness.py`: ran all 34,287 prologue-heuristic functions as candidate CRC-16 routines over 3 known
  buffers, 4 ABI variants, XMODEM + CCITT-FALSE. **No function reproduced the CRC.**
- `sha_search.py`: ran the 980 candidate functions within ±64 KB of the SHA-1 constants as candidate
  SHA-1 transform/one-shot routines (4 ABIs, LE/BE state). **No hit.**

**Why (honest root cause):** faithful whole-function emulation needs two things this session does not have:
1. **The true memory map.** `b1480` is *not* a flat image — code is at `0x90000000` but data/tables
   (e.g. the CRC table at file `0x12CFF08`) are loaded/relocated to other addresses by the boot code.
   A table-driven CRC reads its table from the address the firmware expects; under a flat map that pointer
   is wrong, so the routine faults or returns garbage. (This is also why the earlier literal-pool xref
   search found 0 references to those data VAs.)
2. **Function signatures / entry points.** Leaf routines (a small CRC) often have no `push {lr}` prologue,
   so the heuristic misses them; and the calling convention (which may be a struct pointer) is unknown.
   Resolving both is exactly what a working decompiler (Ghidra) provides — and Ghidra is blocked here
   (§8, JDK25/Felix).

**Bearing on the confidence question:** this attempt did **not** raise flashing confidence. It confirms the
emulator is usable but that proving "the camera accepts a modified image" in emulation is blocked until the
memory map and the validator's signature are recovered.

**Concrete path to finish it (next session):**
- Get Ghidra running on a machine with a supported-but-working JDK (or an older Ghidra that accepts an
  installed JDK), auto-analyze `b1480` at `0x90000000`, and read off: the segment/relocation map, the
  CRC/SHA function entry points, and the top-level `FirmwareUpdateService` validator. **Or** reconstruct
  the segment map by hand from the reset handler at `0x903020EC` (find the ROM→RAM copy loops).
- With the real map loaded into `harness.py`, re-run the behavioral search (it will then find table-driven
  routines), then emulate the top-level validator on a modified-but-repacked image and observe accept/reject.
- Even then, see §9c: emulation can show the *in-firmware* check passes, but cannot rule out SoC
  mask-ROM/bootloader checks or the physical flash-write risk — a spare body remains the only route to
  near-certainty.

## 11. Memory map + why validator emulation still doesn't converge

Asked: reconstruct the memory map from boot/reset code so the harness emulates faithfully.
**Result: the map is already flat and correct for b1480 — the blocker is not the map.**

Evidence:
- The vector table at the module start (`0x90000000`) is real: `LDR PC,[PC,#0x18]` entries whose literal
  pool resolves to coherent handlers (`0x903020EC`, `0x90319C80`, …), all in `0x90xxxxxx`.
- The "reset vector" target `0x903020EC` is **not** a cold-boot relocation stub — it disassembles as
  structured ARM C code (sp-relative locals, `bl` calls, a scheduler/handler). So `b1480` ("Firmware B")
  is loaded and launched **in place** at `0x90000000` by `a1480` ("Firmware A", the sub-CPU bootstrap);
  any ROM→RAM relocation happens in/before `a1480`, not inside `b1480`.
- The Unicorn harness executes real `b1480` Thumb **correctly under the flat map** (the `0x900FE81A`
  trace matches the static disassembly instruction-for-instruction). If the map were wrong, that code
  would not run coherently.

So the flat `0x90000000` mapping **is** faithful for b1480 code, and the harness is sound.

**What actually blocks locating the validator:** function identification, not addressing. Four behavioral
searches did not find the CRC-16 or SHA-1 routine:
1. 34,287 prologue-heuristic functions × 4 ABIs × {XMODEM, CCITT} — none reproduced the CRC.
2. 980 functions within ±64 KB of the SHA-1 constants, as transform/one-shot — none matched.
3. Full-image Thumb sweep for BL targets / MOVW+MOVT address loads — capstone's linear decode stops at the
   first non-Thumb halfword (no resync), so it yielded nothing usable (a tooling limitation, not a result).
4. Exhaustive every-even-offset brute force across the FirmwareChkLib region `0xF0000–0x120000`
   (~98 k entries × 4 ABIs × 3 buffers) — no confirmed CRC entry.

Likely reasons: the routine is outside the searched window; and/or its calling convention is a struct
pointer / streaming-update form my ABI set didn't cover; and/or it is inlined. Pinning it needs a real
control-flow graph + decompiler — i.e. **Ghidra**, which is blocked here (§8, JDK25/Felix). Behavioral
brute force cannot substitute for that across a 23 MB stripped image.

**Net:** the harness is faithful and reusable (`tools/re-scripts/`), the flat map is confirmed, but a
proven "camera accepts a modified image" emulation still waits on a working decompiler. The §9c confidence
ceiling is unchanged.

**Concrete unlock (next session):** run Ghidra on a machine with a JDK it tolerates (or an older Ghidra
that accepts the installed JDK 21), auto-analyze `b1480` at `0x90000000`, read off the CRC/SHA/validator
entry points and signatures, then feed those exact entries to `harness.py` (flat map is already right).

## Mod planning docs

- [mods.md](mods.md) — 34 table/flag-flip candidates (the safer tier), with mechanism + risk + attack order.
- [experimentalmods.md](experimentalmods.md) — code-level / hardware-gated ideas (10-bit, custom WB, AF
  algorithms, FX unlocks, perf/battery, 2018→2026 features), each with an honest feasibility verdict.
  Several (10-bit video, 4K, H.265, eye-AF) are **hardware-gated and not achievable by firmware** on this body.

## 12. Ghidra setup (WORKING) and the mod-build gate

**The decompiler blocker is solved.** Ghidra 12.2 was unusable here (needs JDK 25, crashes on it). The fix:
**Ghidra 11.4.3**, which supports JDK 21 (already on the PC at `C:\Program Files\Java\jdk-21`). It is in
`tools/ghidra_11.4.3_PUBLIC`, pointed at JDK 21 via `support/launch.properties` (`JAVA_HOME_OVERRIDE`).
It clears the Felix/OSGi init that crashed 12.2, so the scripted headless path works.

Working headless recipe (read-only; import + auto-analyze + export functions/strings/memmap):

```
ghidra_11.4.3_PUBLIC\support\analyzeHeadless.bat <projDir> b1480 \
  -import work\modules\b1480_113.bin \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x90000000 \
  -scriptPath <scripts> -postScript ExportInfo.java work\ghidra
```
(the project parent `<projDir>` must exist first). `ExportInfo.java` is in `tools/re-scripts/` once copied.
Base `0x90000000` is correct (§11). Exported to `work/ghidra/`: `functions.csv`, `strings.txt`, `memmap.txt`.

With this, the next session can: load b1480, let auto-analysis build the call graph, find the CRC/SHA/
FirmwareChkLib/FirmwareUpdateService functions and their signatures, then feed those exact entry points to
`harness.py` (flat map already correct) to emulate the validator on a candidate image.

**Analysis results (this session):** 22,640 functions and 2,251 defined strings recovered; memory map is a
single `ram 0x90000000–0x9164545F` RWX block. **New finding:** many functions are `thunk_EXT_FUN_10xxxxxx`
— i.e. b1480 calls into a **`0x10000000` region** (RAM-resident code, likely copied there at boot / shared
with a1480). That region is *not* in the loaded image, so Unicorn's flat map lacks it — **this is the most
likely reason the behavioral CRC/SHA search missed** (the target routines may be thunked to `0x10000000`).
When mod work starts, map/populate the `0x10000000` region too (or emulate the routines that actually live
in the `0x90000000` block).

**CONFIRMED 2026-12-15 (mod-builder session):** `a1480_011001.bin` **is** the `0x10000000` RAM-resident
region the 1,406 thunks point into — valid Thumb-2 at every thunk target. Loaded it into the Ghidra project
via a preScript and re-analyzed: **+3,089 functions in `0x10000000`** (22,640 → 25,795), cross-module
references now resolve (validated by positive controls). Project kept at scratchpad `ghproj113b`.

**Finding on the functional constants (why only string edits are buildable):** even with the full map, the
six functional-mod constants (#28 LV timeout, #29 power timeouts, #26 EC, #6/#7 Auto-ISO, #16 Kelvin, #2a
audio) are **not statically locatable** — their would-be string anchors either have **0 code references**
(they sit in a diagnostic/RTTI symbol table that live code never loads) or **no string anchor exists at
all** (menus are numeric-CSID / enum-table driven; the values live in tables reached by numeric ID with
nothing to anchor on). Pinning one would mean guessing a raw offset in 23 MB of stripped ARM → refused.
Reaching them needs **dynamic tracing of the CSID/menu dispatch through its indirect calls**, a deeper
sub-project. String/label edits remain the only confidently-buildable tier today.

**Validator status (CORRECTED 2026-12-15 by the mod-builder session — supersedes the earlier lead here):**
- `CRC error` @ `0x91300240` is **NOT the updater** — it belongs to the embedded **PNG/zlib** chunk decoder.
  The earlier claim that it was an update-validation lead was wrong; do not chase it.
- `FirmwareChkLib.c` @ `0x900FF874` is the **SHA-1 implementation** (finalize `FUN_9010052E` emits a 20-byte
  digest, matching `SHA1(body‖K8)`). Confirmed.
- But the SHA-1 finalize has **0 callers in the loaded image** (even after a1480/`0x10000000` was mapped),
  so the **top-level update validator is reached indirectly or lives in an un-loaded overlay** — it cannot
  be isolated for `harness.py` by static xref alone. **Acceptance emulation is still pending.**
- `header crc mismatch` @ `0x912FEF1C` was not reclassified; treat it as unconfirmed, not a proven lead.
- Still valid anchors: `FirmwareUpdateService` (`0x912D077C`), `CAM_DDB_UPDATE` (`0x901CE11C`).

### ⛔ Mod-build gate (explicit user instruction, 2026-12-14)

**Do NOT build, patch, repack, or flash any firmware until the user sends exactly:** `GO MODS NOW`
— with the specs and notices they will provide at that time. Until then: setup, static analysis,
disassembly and emulation only, always on copies. Nothing that writes a modified image, and nothing to the
camera. When the trigger arrives, follow the specs/notices given with it.

### Readiness checklist for mod-building (when GO is given)
- [x] Firmware decrypts + re-encrypts bit-exactly (`decrypt_firmware.py`, `repack_firmware.py --k8 --selftest`).
- [x] Base address / load map confirmed (flat `0x90000000`, §11).
- [x] Working decompiler (Ghidra 11.4.3 + JDK 21) and function/string export.
- [x] Faithful code emulator (`harness.py`, Unicorn) for testing a patch's acceptance before any flash.
- [x] Candidate feature list + risk tiers ([mods.md](mods.md), [experimentalmods.md](experimentalmods.md)).
- [ ] Per-mod: locate the exact bytes/table in `D3400_0113.dec`, patch, repack, re-verify, emulate — **only after GO**.
- [ ] Flash decision: user's call, spare body, accept-brick-risk (§7/§9c) — **not performed by this session**.

## 13. What "flashing" actually means on a D3400 (there is no USB flash)

Important correction for planning: **the D3400 cannot have its firmware flashed over USB from the PC.**
Nikon DSLRs of this generation update firmware **from an SD card, by the camera itself**:

1. Copy the firmware `.bin` to the **root of an SD card** (FAT/exFAT as the camera formats it).
2. Insert the card, charged battery, and on the camera go **Setup menu → Firmware version → Update**.
3. **The camera's own bootloader writes the image to internal flash.** The PC is not involved in the write.

So the image we build is an **SD-card payload**, and the actual flash is a manual, in-camera step. USB to
the PC on this body is **PTP/MTP only** (photo transfer / tethering) — that's the read-only link gphoto2
uses; it is not a firmware-write channel, and there is no DFU/recovery USB mode. That is exactly why a bad
flash is unrecoverable without board-level service (§7/§9c): nothing on the PC side can re-drive the flash.

**Consequence for this project:** "build images" = produce a complete, structurally-valid `.bin` that *would*
go on an SD card, and verify it offline (repack + CRC + bit-exact round-trip, and later validator emulation).
Whether to ever put that `.bin` on a card and run the in-camera update is a separate, manual, user-only
decision on a spare body — not something this project does.

## 14. ⚠️ DECISIVE (2026-12-15): the flash gate is an ASYMMETRIC SIGNATURE, not the CRC/digest

Community evidence + a documented failed flash converge on why a modified D3400 image will **not run** — and
it is **not** the CRC-16 or the K8 digest we reseal:

- **open-camera-firmware** (multi-brand Nikon/Lumix/Fuji CFW toolkit) classifies the **D3400 as
  READ-ONLY (NO CFW)**: *"cannot flash modified builds because the camera's bootloader enforces a
  cryptographic signature (**ECDSA P-256** or **XP5 Setup Envelope**)."* The `0x00..0x20` header digest is
  *"unverified for re-signing."* It lists ~17 Nikon bodies (EXPEED 5/6/7 + Z, **D3400 included**) read-only
  for this reason.
- **simeonpilgrim/nikon-firmware-tools issue #153** (the foremost Nikon-RE maintainer): a patched 1.13 image,
  flashed, *"starts the update but cancels without error after some seconds."* His analysis: it *"fails due
  to what appears to be a public key crypto check"*, and *"the existing camera firmware will not accept new
  firmware, that is also not signed. Short of an exploit."* Thread unresolved; **nobody has ever had a D3400
  patch accepted by the camera.**

**Implication.** The K8 keyed SHA-1 digest we reproduce is a *symmetric integrity hash*, NOT the acceptance
gate. The gate is an *asymmetric* (public-key) signature we cannot forge without Nikon's private key. This
also explains why the top-level validator was never reachable/emulable (§10–§12): it is the signature check,
reached indirectly / in an un-loaded overlay.

**Consequences:**
- A modified image — including the correctly-built #2 bitrate mod — is **REJECTED at flash** (update
  cancels), not run. The byte edits are correct; they simply can't be *accepted*.
- **"Make all 36 work by flashing" is not achievable** by anyone without Nikon's signing key (unobtainable)
  or a **bootloader/signature-verification exploit** (a major security-research effort — "short of an
  exploit"). This is why the whole D3400 / EXPEED-5+ generation is community-classified read-only, while
  *older* bodies (D3100/D3200/D3300/D5100), which lacked this check, were successfully patched (Nikon-Patch).
- Caution: on a *different* brand (Fujifilm X-H1), a patched image was **accepted then hard-bricked on
  reboot**. The D3400 appears to reject-and-cancel (safer), but there is **no recovery mode** — do not treat
  a flash as consequence-free.

This supersedes the "acceptance unproven" framing in §7/§9c: acceptance is now best understood as
**cryptographically blocked, pending an exploit.**

**Verification against our own image (2026-12-15, `find_crypto.py`):** searched the full decrypted image,
a1480 and b1480 for NIST P-256 curve constants (p, b, n, Gx, Gy — big- and little-endian) and for crypto
strings. **Found NO P-256 constants at all**, and essentially no crypto strings (only 2 generic "signature"
and 1 "Certif"; no `ecdsa`/`rsa`/`sha256`/`verify`/`pubkey`/`mbedtls`/`openssl`). Interpretation: the
signature machinery is **not plainly present in the firmware image** — consistent with the acceptance check
living in the **EXPEED mask/boot ROM or a secure overlay loaded from outside this file** (matches §10–§12:
the top-level validator had 0 callers in the loaded image). This *strengthens* the "blocked" verdict and, if
the gate is in boot ROM, means a **firmware-only (software) bypass likely isn't possible** — bypassing it
would be a hardware-level effort (e.g. voltage/clock glitching) or depend on a ROM bug. Caveat: absence in
the image is not proof; the constants could be packed/overlaid. The open question the session is scoping:
*where does the update verifier actually live — an in-image overlay (patchable) or below the firmware
(not patchable without hardware)?*

**ANSWERED (2026-12-15, mod-builder — `work/mods/SIGNATURE_SCOPE.md`):** independently re-confirmed — **zero
P-256 AND zero SHA-256 constants** in both modules (both are mathematically required for ECDSA-P256, so the
verifier cannot be executing from code in these images). The 2 "signature"/"Certif" strings are red herrings
(ICC colour-profile text; TLS/SnapBridge PKI), not the updater. **Verdict: a software-only patch-the-image
bypass is NOT plausible** — the deciding code isn't in the file we flash. The gate is in boot/mask ROM (or a
secure overlay); the only remaining avenues are **boot-ROM exploit or hardware glitching** — invasive,
per-body, high brick risk, and never demonstrated on a D3400. Matches simeonpilgrim #153 exactly.

**Patch library (`work/mods/PATCH_LIBRARY.md`):** value-signature identification confidently pins only **#2
bitrate** (built) and **#3 movie-mode table** (identified, but a risky edit — left uncatalogued as "ready").
Auto-ISO, timeouts, EC, beep, Picture-Control params have **no unique signature** (small config integers
recur across 24 MB; can't be pinned without a traced read, which r9-relative addressing blocks statically) —
all logged "needs dynamic analysis," none guessed.

### Bottom line for the project
- **Decrypt / analyse / modify the firmware:** ✅ done (keys, repack bit-exact, Ghidra, tables decoded).
- **Run a modified image on the camera:** earlier called ❌ "impossible (asymmetric signature)" — **now
  reassessed as LIKELY POSSIBLE but unproven; see §15.**

## 15. ⚠️ REASSESSMENT (2026-12-15): the "impossible / asymmetric signature" verdict was OVERSTATED

New evidence overturns the confidence (not the facts) of §14. Prompted by the sibling repo
**`LuisVergara-kun/d3500-expeed4-research`**, which claims a **custom firmware flashed and running on a real
Nikon D3500** (EXPEED 4, same generation as the D3400): version screen "C 6.71 / LD 2.018", feature unlocks
(Kelvin WB 2500–10000K, ADL levels, split long-exp/high-ISO NR, ISO 1/3-EV steps, video no-time-limit + up
to 48 Mbps, all 31 languages, JPEG DQT=1). Evidence is self-reported photos/video; no firmware, keys,
offsets, or method published (deliberately). **Unverified, but credible and directly on-point.**

Re-examining our own evidence, the honest reading flips:
- **The acceptance gate is more consistent with CRC-16 + a *keyed SHA-1* digest (K8) than an unforgeable
  *asymmetric* signature.** We found NO asymmetric (P-256/RSA/SHA-256) constants — which fits "there is no
  asymmetric signature" at least as well as "it's hidden in boot ROM."
- **Decisive tell:** the community *recovered a keyed-digest KEY (K8)* for the D3400 — which would be
  pointless against asymmetric crypto (you can't derive a private key). Recovering a symmetric key only
  helps if the gate is a *keyed hash* — i.e. exactly the mechanism K8 defeats.
- **Why others' patches were rejected (simeonpilgrim #153; open-camera-firmware "read-only"):** both state
  the header digest was *"unverified for re-signing"* — i.e. their tools **could not reseal the keyed
  digest**. That is precisely the step **we solved** (K8 recovered; `repack_firmware.py --k8 --selftest`
  round-trips bit-exact; `validate_firmware()` passes). So the obstacle that rejected everyone else is the
  one we already cleared.

**Revised verdict:** flashing a modified D3400 image is **plausibly possible** via the CRC + K8 keyed-digest
reseal we implemented — our #2 bitrate build is sealed the way theirs weren't. It is **NOT proven**; the only
proof is a flash on a (spare) body, which **bricks it if we're wrong** (no recovery mode). Separately,
*locating* most feature constants still needs **dynamic analysis** (the D3500 author's apparent method:
"RAM behaviour + CPU emulator"); statically we only pinned #2 bitrate. So: acceptance — probably yes;
building the full feature set — still gated on dynamic-analysis work we haven't done.

## 16. ✅ CONFIRMED ON HARDWARE (2026-12-16) — acceptance proven, mod works

The owner flashed the all-fps 64 Mbps image (`modfirmwares/02_movie-bitrate-64mbps/`, SHA f3ca4f59…) to a real
D3400. **The camera accepted the update and booted/records normally.** A 1080/**29.97p ★High** test clip
measured **54.0 Mbps** video (1920×1080, 29.97 fps) — exactly our target value, up from the 20/24 Mbps stock
cap (`scratchpad/mov_bitrate.py` on `H:\DCIM\101D3400\DSC_0001.MOV`).

This resolves the project's two deepest unknowns:
1. **Flash acceptance (§7, §14, §15): PROVEN YES.** A CRC-16 + K8 keyed-SHA-1 reseal is sufficient; there is
   **no asymmetric signature** blocking a resealed image. §14's "impossible/asymmetric" verdict is
   **definitively disproven**; §15's reassessment is confirmed.
2. **Do ROM-table edits take effect? YES.** The encoder read our edited bytes (hit the 54 Mbps target), so the
   value-signature + direct-ROM-edit method is validated — not just for #2 but as a general capability.

**Caveats that still hold:** no recovery mode; a *bad* edit or a failed write can still brick the body, so
acceptance-proven ≠ every future image is safe. Locating the remaining (tier-3) feature constants still needs
dynamic analysis — but it is now clearly worth doing, since anything we locate will actually work when flashed.

## 17. ⛔ FINAL (2026-12-17): menu/settings mods are blocked; boot emulator infeasible here

The last effort was to crack the **menu/settings data layer** so mods could be real selectable options
(full NR strength picker, split toggles, ranges), not just fixed value swaps. Outcome, with evidence:

- **Dynamic tracer built + validated** (`work/ghidra/emu_trace.py`): resolves runtime base+offset addresses
  that static RE can't — proven on the NR reader (`FUN_90144174` → CFG+0x38C/0x38D exactly).
- **Found the real structures:** the property-accessor table @0x9134E920 (NR = record 8, getter =
  `FUN_90144174`) and menu option-list tables @0x903113xx (`{duration_ms, index}` + `0xFFFFFFFF` sentinel).
- **But every one is reached by runtime base+offset with ZERO static anchor** (no word-literal, no MOVW/MOVT,
  no reachable dispatcher — proven across all three table types). So the bytes are visible/editable but the
  *wiring* (which table drives which setting) cannot be confirmed statically. Editing blind = brick, no
  recovery → refused.
- **Resolving the wiring needs the firmware booted in an emulator.** Attempted: the b1480 "reset" entry
  (0x903020EC) is not a cold entry — it's a mode/stage state machine keyed on `r8`, reading a pre-built
  stack frame (`r4/r5/r7/sl/sp` preset). b1480 is loaded by the on-chip **mask ROM**, which hands off CPU
  state, remapped vectors and initialized peripherals that **are not in this file**. Cold emulation diverges
  to pc=0 in 12 instructions. A full EXPEED-4 boot emulator would mean reconstructing undocumented-SoC state
  that we don't have — infeasible with the inputs available.

**Final project verdict:**
- ✅ **Decrypt / analyze / repack bit-exact / flash-accept:** solved and **hardware-confirmed** (§16).
- ✅ **Movie bitrate 64/54 Mbps (all 1080 fps):** built, flashed, measured 54 Mbps on hardware.
- ✅ **E1 High-ISO NR → HIGH:** built + emulation-verified (engine-side; sidesteps the menu). Cumulative
  image: `modfirmwares/combined_bitrate64-E1nrHIGH/`.
- ⛔ **All menu-selectable / split / range / OSD mods:** blocked on boot-base resolution (above). Not
  achievable with function-level tooling.
- ⛔ **Code-add features** (intervalometer, bracketing, spot metering, K-picker, etc.): require substantial
  new firmware, out of scope.

Decision (owner, 2026-12-17): stop here, publish the research, and move to a newer body. Full menu-RE
narrative + tools: `work/ghidra/MENU_RE_PROGRESS.md`.

## Next steps (cleanup)

1. When finished with the camera, restore its normal driver (INSTALLED.md, step 5) so Windows (File
   Explorer/Photos) sees it again.
2. Remove the other installed tools per INSTALLED.md (now includes Ghidra 12.2 and capstone).
