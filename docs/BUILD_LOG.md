# D3400 mod build log

Date: 2026-12-14/15. Companion to [../../NOTES.md](../../NOTES.md),
[../../mods.md](../../mods.md). **Offline file work only — no camera, no flash,
nothing committed.** All builds operate on copies under `work/`; originals
untouched.

## Pipeline (confirmed)

- `repack_firmware.py --selftest` on stock `work/D3400_0113.bin` → output
  **bit-identical** to stock (SHA-256 `4310b873…`). Round trip proven.
- VA→offset map proven: for module **b1480_113**, `.dec` file offset =
  `0xC0092 + (VA − 0x90000000)`; `--patch-module b1480_113:OFF:HEX` uses
  `OFF = VA − 0x90000000`. Verified against 5 known strings.
- Per-mod recipe: `--patch-module` (re-seals b1480 CRC-16, package CRC-16, and
  the packaging-B header digest `SHA1(body‖K8)`, K8 `<REDACTED: K8 recovered locally, not published>`) → re-decrypt
  output → diff plaintext vs stock `.dec` → `validate_firmware()` → record SHA-256.
  Scripts: scratchpad `locator.py`, `dump.py`, `verify.py`.

## BUILT images

| # | Name | Located? | Module | Off (VA) | Verify | Image SHA-256 | Risk | Status |
|---|------|----------|--------|----------|--------|---------------|------|--------|
| 30 | SD volume label `NO NAME`→`D3400` | ✅ exact | b1480_113 | `0x7B5C` (VA 0x90007B5C), 7 B of 11 | ✅ only intended 7 B + b1480 CRC16 + K8 digest changed; all CRCs + digest verify | `d37456b02548db34cf2d7474e4d11f11b69339e6ab8c24638cc1caa46f43f2fd` | 🟢 | BUILT, verified, **not flashed** |

Details: [30_volume-label/README.md](30_volume-label/README.md).

## Phase 1 — same-length string/label edits LOCATED but not built

All confidently located (exact VA, same-length), buildable + verifiable exactly
like #30. Held because each needs a user-chosen replacement string and/or has a
downstream tradeoff — not a pipeline limitation. One `--patch-module` each.

| Target | VA | `.dec` file off | Field | Hold reason |
|--------|----|-----------------|-------|-------------|
| EXIF **Model** `NIKON D3400` | 0x913335A8 | 0x13F363A | 11 B | Changing the Model written into photos silently disables raw-converter camera/lens profiles; also a device-provenance string, so the replacement should be the owner's deliberate choice, not one I invent. Make `NIKON CORPORATION`@0x91333594 left untouched (attribution). |
| Picture Control names `STANDARD`/`NEUTRAL`/`VIVID`/`MONOCHROME` | 0x901D12B0 / BC / C4 / CC | 0x291342… | 8/7/5/9 B | User-facing menu labels, but the PC name is embedded in NEF/JPEG metadata; renaming can break raw-converter PC matching. |
| Info/service labels `FOCAL LENGTH`/`LENS`/`AF / VR`/`FLASH TYPE`/`SYNC MODE` | 0x90F6B6C0 block | 0x102B752… | varies | Label+ID record table; on-screen visibility not confirmed. |
| Default filename prefix `DSC_` (templates `DSC_0000.NEF/.TIF/.JPG/.NDF`) | 0x9128E139 area | 0x134E1CB… | 3 B ×4 | Multi-site edit (4 template entries) and the D3400 menu already lets the user set a 3-char prefix — low value, higher fuss. |

(The banner `D3400  Firmware A Copyright Nikon Corp.` is in module **a1480**
at `.dec` file 0x1F98 and embeds Nikon's copyright — deliberately not altered.)

## Phase 2 — functional constants via Ghidra xref: NOT LOCATED (evidence-backed)

Goal: pin #28 LV timeout, #29 power/standby timeouts, #26 EC range, #6/#7
Auto-ISO, #16 Kelvin-WB enable, #2a audio level by decompiling the handlers that
reference each feature's strings. **Result: none can be confidently pinned**, so
per the no-guessing rule none were built.

What was done (this closes the gap the earlier sessions left open):
- **Reused the prior analyzed Ghidra 11.4.3 project** (b1480 @ 0x90000000) and
  **loaded a1480 as `ram10` at 0x10000000** — proven to be the RAM-resident
  region the 1,406 thunks point into (valid Thumb-2 at every thunk target;
  e.g. VA 0x1002F250 = `pop.w{r4,lr}; push.w{r4-r8,lr}`). Full re-analysis then
  built **3,089 functions in 0x10000000** (total 22,640 → 25,795) and cross-module
  references. Project kept at scratchpad `ghproj113b`; scripts in
  scratchpad `ghidra_scripts/` (`AddA1480.java`, `XrefDump.java`, `Diag2.java`).
- **Method validated by positive controls:** `FirmwareChkLib.c`@0x900FF874 → 4
  refs; `CRC error`@0x91300240 → 1 ref; thunk target 0x10031592 → 2 refs. So a
  "0 refs" result below is a true negative, not a tooling miss.

Per-feature verdict:

| Mod | Anchor string | Refs in loaded image | Verdict |
|-----|---------------|----------------------|---------|
| #26 EC range | `Exposure compensation`@0x9128A637 | **0** | Anchor is an unreferenced debug/RTTI-name symbol → handler not reachable. NOT LOCATED. (Also: D3400 EC is already ±5 EV, so likely moot.) |
| #2a audio level | `AudioApplication InitOutputLevel`@0x912C2320, `AudioService SetAdjustment`@0x912C2590 | **0** | Same — unreferenced debug names. NOT LOCATED. (D3400 has no mic jack.) |
| #16 Kelvin WB | `N9ImageCalc22CWhiteBalanceColorTempE`@0x9128881E | **0** | C++ mangled type-name, unreferenced. Pipeline exists but the menu-enable flag is not anchored. NOT LOCATED. |
| #28 LV timeout | — | n/a | **No string anchor exists** in the image. NOT LOCATED. |
| #29 power/standby timeouts | — | n/a | No anchor. NOT LOCATED. |
| #6/#7 Auto-ISO limits | — | n/a | No anchor. NOT LOCATED. |

Root cause: the D3400 menu/value logic is **numeric-CSID/enum-table driven**; the
selectable values (timeout seconds, EC/ISO limits) live in tables reached by
numeric ID, and the feature-name strings in the 0x9128xxxx block are a
**diagnostic symbol table** that live code does not load via MOVW/MOVT. With no
referenceable anchor, pinning a value would be guessing a raw offset in a 23 MB
image — refused (brick risk, NOTES §7/§13). This matches both prior full-Ghidra
sessions, which also did not pin these.

To pin them would require tracing the CSID dispatch for each menu item through
indirect/function-pointer calls (the handlers are reached indirectly, see the
validator note below) — a much deeper effort with the index-vs-raw-value
ambiguity still to resolve, and no guarantee of a clean constant at the end.

## Bonus — update validator (progress + a correction)

- `FirmwareChkLib.c`@0x900FF874 is a **SHA-1 implementation**: FUN_9010052e is
  the SHA-1 finalize (0x80 pad, 64-bit length append, emits a **20-byte digest**),
  FUN_9010040a is the SHA-1 update. Consistent with the container's
  `SHA1(body‖K8)` 20-byte header digest.
- **Correction to NOTES §12:** `CRC error`@0x91300240 is **not** the update
  validator — its one caller (FUN_912fff18) is the **PNG/zlib chunk decoder**
  (1024-byte chunk loop + chunk CRC, next to `insufficient memory to read chunk`).
  `header crc mismatch`@0x912FEF1C has 0 direct refs.
- The SHA-1 finalize **has 0 callers** in the loaded image (b1480 + a1480), so the
  top-level update validator is reached **indirectly** (dispatch/function pointer)
  or lives in an overlay not loaded. It could not be isolated for `harness.py`
  emulation by static xref. **Acceptance emulation remains pending**, as in
  NOTES §10–§12.

## Phase E — signature-wall scope + patch library (2026-12-15)

Two recon deliverables (see their own files):
- **`SIGNATURE_SCOPE.md`** — Task A verdict: the asymmetric flash-signature
  verifier is **NOT in the loaded image**. Decisive: **0** P-256 curve constants
  and **0** SHA-256 constants in b1480/a1480 (both mathematically required for
  ECDSA-P256) — independently re-confirmed. The only "crypto" strings are red
  herrings: `"signature"`@0x912EB994 is ICC color-profile text (0 refs);
  `"Certification Authority"`@0x902AD55C is TLS/PKI (SnapBridge), referenced only
  by local FUN_902AD1F4. FirmwareChkLib = SHA-1 keyed-digest path (0 in-image
  callers). Classification: (a) in-image RULED OUT; (c) mask/boot-ROM most
  consistent; (b) secure overlay possible but unconfirmed. **Software-only
  patch-the-image bypass NOT plausible; only exploit/hardware avenues, none ever
  done on a D3400.** Modified images are correctly K8-sealed but rejected at the
  asymmetric gate (matches simeonpilgrim #153).
- **`PATCH_LIBRARY.md`** — Task B catalog. Value-signature method confidently
  identifies only **#2 movie bitrate** (built) and structurally **#3 movie-mode
  table** (identified, not a safe flip). Everything else (#1 record-limit,
  #6/#7/#11 ISO, #26 EC, #28/#29 timeouts, #33 beep, #17 PC params) has **no
  unique signature** (small common ints / names-followed-by-code) → logged
  "needs dynamic analysis", NOT guessed. Method only works for intrinsically
  distinctive tables (resolutions/bitrates).

## Phase D — relocation-map recovery → the real mechanism (2026-12-15)

Went after the relocation map (user: "recover reloc map"). Result: the map isn't
the point — found the actual addressing mechanism, which both explains the wall
and VALIDATES a confident pin for #2.

- **No scatter-load relocation table** in the ARMCC `{src,dst,size,fn}` format
  (the 267 "hits" are repeated dispatch descriptors, dst = small index not RAM).
- **No MOVW/MOVT anywhere constructs** 0x90335B00 or 0x9030F040, and **no
  literal-pool pointer** to them (both scanned raw, independent of Ghidra).
- Conclusion: static data is addressed **r9/SB-relative** (position-independent:
  `[r9, #fixed_offset]`), the EXPEED norm. So **no absolute table address ever
  appears in code** → every xref is 0 **by construction**.
  **AIRTIGHT (4 independent checks, both modules):** 0 Ghidra refs, 0 literal-
  pool dword pointers, 0 ARM MOVW/MOVT pairs, 0 Thumb MOVW/MOVT pairs building
  0x90335B00 or 0x9030F040. Nothing constructs these addresses anywhere.
  => **runtime-xref confirmation is IMPOSSIBLE for any data table in this
  firmware.** A plan that says "confirm each mod by xref at its runtime address"
  cannot be executed — not for lack of trying; the info does not exist in
  statically-analyzable form. The only confidence path is structural identity +
  uniqueness + exact spec-match (dynamic analysis on hardware is the only way to
  get a traced read). The 0-ref wall
  through this whole project is an addressing artifact, **NOT** evidence the
  tables/strings are dead. Static "traced read" confirmation is therefore
  **impossible** for this firmware's data — structural identification +
  uniqueness + spec-match is the real confidence ceiling.
- Patching still works: the camera reads ROM-sourced values (in place, or a
  boot copy seeded from these same ROM bytes), so editing the ROM bytes takes
  effect. The only residual question is **uniqueness** (one table vs many).

### ✅ BUILT (2026-12-15): #2 movie bitrate → 64/54 Mbps
`work/mods/02_movie-bitrate/D3400_movie-bitrate-64mbps.bin`
SHA-256 `6450bdf61d3660046ecea6f7240f0ff459fcbf5f0b9baf80cb400d3fe655d3c6`.
Raised ★High 1080/60p & 1080/50p: max 42→64 Mbps (@VA 0x90335B10, 0x90335B48),
target 35→54 Mbps (@VA 0x90335B14, 0x90335B4C). User chose "highest supported on
a U1 card + by the camera": 64 Mbps = 8 MB/s (under U1's 10 MB/s floor) and the
proven D3300-alpha ceiling. VERIFIED by re-decrypt diff — only these changed vs
stock: 20 B K8/SHA-1 digest, 2×8 B bitrate edits, 2 B b1480 CRC-16 (567C→104B);
package CRC 0x40EE unchanged (tool-verified correct); round-trip bit-identical.
Single-mod image (only #2 qualified), saved under 02_movie-bitrate/ per the
30_volume-label convention rather than ALL_LOWRISK/ since it is not multi-mod.
Confidence = structural identity + uniqueness + exact spec-match (NOT code-
confirmed; impossible here — r9-relative). See 02_movie-bitrate/README.md.

### ✅ BUILT (2026-12-16): #38 JPEG quality + combined #2+#38
Pursued the **D3500 author's proven feature list** as the target map (user: "if he
could do it we can too"). Value-signature hunt (`scratchpad/hunt_d3500.py`,
`dqt_dump.py`, `dqt_context.py`) outcome:
- **JPEG quant tables — LOCATED (new).** The JPEG **Annex-K standard luma+chroma**
  matrices appear as exactly **two** contiguous 128-byte pairs, each with the
  standard **Huffman (DHT)** tables immediately after → unmistakable DQT+DHT
  signature, unique in the image:
  - **Pair A @VA 0x9032AD34** = the **main** JPEG table set (no thumbnail strings
    nearby). → the edit target.
  - **Pair B @VA 0x90334A08** = the **thumbnail/preview** set (surrounded by
    `A:\T_Lx` / `B:\T_Lx` thumbnail-level paths + a tone LUT). **Left stock** to
    avoid corrupting playback thumbnails.
- **Kelvin WB — NOT cleanly locatable.** No tidy 31-step 2500→10000K ladder; the 63
  "rising u16 ladders" are data noise. Matches prior "WB is code/flag-gated".
- **Record time-limit (#1) — reconfirmed NOT pinnable.** 10/20/29/600/1800 recur
  heavily near the movie tables with no clean `{mode→seconds}` structure.

**#38 JPEG quality** `work/mods/38_jpeg-quality/D3400_jpeg-quality-hi.bin`,
staged `modfirmwares/38_jpeg-quality-hi/D3400_0113.bin`
SHA-256 `c9f0cf7386b0efd80d994db7f89507ac70e275dd3d58fb11c1c991fcf329d3e5`.
Scales the **main** quant table (VA 0x9032AD34, 128 B) ÷2 (floor 1) = higher JPEG
quality. VERIFIED: only 3 runs differ vs stock — 20 B K8 digest, 128 B quant
@0x3EADC6, 2 B b1480 CRC @0x17054F2; package CRC unchanged; round-trip bit-exact.
Confidence: **location high (unique std-JPEG signature), effect medium/unverified**
(r9-relative → can't prove the stills encoder reads this copy vs. scales it at
runtime vs. a software/wifi path). NOT a boot-path lever (image data), so a wrong
guess → "JPEGs/previews look off", reversible by reflash, not a brick (🟡).

**Combined #2+#38** `work/mods/combined_02_38/D3400_combined.bin`,
staged `modfirmwares/combined_02_38/D3400_0113.bin`
SHA-256 `06b77beec6644927a90a4c93010d2e2c76ff8be2f2901063e4d0946768990bc6`.
Both located mods in one flashable image. VERIFIED: 5 runs differ (digest, 128 B
JPEG quant, 2×8 B bitrate @0x90335B10/0x90335B48, 2 B CRC). Build scripts:
`scratchpad/build_jpeg.py`, `scratchpad/build_combined.py`.

**Doc reconciliation (2026-12-16):** the pre-§15 "rejected at flash by an
asymmetric signature" framing in `modfirmwares/README.md` (and echoed in
`02_movie-bitrate/README.md` / `SIGNATURE_SCOPE.md`) was **overstated** — corrected
per NOTES §15 to "flashing plausible but UNPROVEN; symmetric keyed-digest gate we
reseal; D3500 precedent on same SoC". Brick-risk / no-recovery / spare-body / owner's-
risk warnings unchanged.

## Phase F — toward dynamic/emulation location (2026-12-16): wall re-framed

User greenlit the emulator path and refocused scope to **real video/RAW quality**
(explicitly NOT JPEG — JPEG #38/combined staged images removed from modfirmwares/;
build artifacts kept under work/mods/). Scripts: scratchpad `find_r9.py`,
`disasm_reset.py`, `find_base_ptrs.py`. Tooling: **capstone 5.0.7 + unicorn 2.1.4
in `.venv`** (system python has neither — use `.venv/Scripts/python.exe`).

### The addressing wall, correctly characterised (supersedes "r9/SB-relative")
- **There is NO single r9/SB static base.** r9 is a general register loaded
  per-function from literal pools with *many* pointers: mostly into **working RAM
  0x10xxxxxx** (the a1480 region), some into HW/peripheral regions
  (0x20xxxxxx, 0xA0604000–0xA060B000), and **some into ROM 0x90xxxxxx**
  (e.g. 0x9036D444, 0x9032B108, 0x90A255A4). So absolute ROM-data addressing *does*
  occur — the earlier "no absolute address ever appears" was too strong.
- **Why known tables still show 0 exact-address refs:** they are reached via a
  **section base + offset**, not their exact address. Decisive: a scan of pointer
  literals in [0x9030C000,0x90340000] found the hottest base is **0x90330000 (×14)**
  — a clean 64 KB section base; the bitrate table at 0x90335B00 = 0x90330000+0x5B00
  sits inside that referenced page. (ARM's ±0xFFF LDR offset means the final hop is
  register-computed, so 0x90335B00 itself never appears.) This both lends
  confidence to #2 and gives the real **method**: map section bases → the config
  structs they cover. Movie-mode 0x9030F040 and JPEG 0x9032AD34 likewise have
  near-base literals (0x9030E982 / 0x9032A757).
- **Boot-emulation was a red herring.** The reset vector at 0x90000020 points to
  0x903020EC, but that disassembles as an ordinary C function (epilogue
  `pop {...,sb,sl,fp,pc}`) — reset is really handled upstream in a1480/mask ROM, so
  there is no clean b1480 scatter-load loop to emulate for a ROM→RAM map. The
  productive dynamic step is **targeted function emulation** (emulate a specific
  setting/encoder handler in Unicorn, log its memory reads), not booting the SoC.

### RAW quality verdict (expectation-setting — important)
User wants RAW/video quality. **RAW is largely NOT firmware-reachable on the D3400:**
- **No** `14-bit`/`12-bit` strings; **no** NEF bit-depth or NEF compression-type
  menu strings anywhere. All `compress*`/`bit depth` strings are **PNG/zlib**
  (png_set_filler, iCCP, deflate errors), not NEF. `RAW+BASIC/NORMAL/FINE`
  (0x901CFF24+) are NEF**+JPEG** combos, i.e. JPEG-side, not RAW depth.
- D3400 ships 12-bit compressed NEF only, with no depth/compression menu. Unlocking
  **14-bit / uncompressed / lossless NEF** is therefore **not a flag flip** — at best
  a code-add touching the sensor-readout + NEF-writer path, at worst **hardware-gated**
  by the sensor ADC readout mode. High-effort/high-risk tier, not the simple tier.
- **Video is the reachable area:** #2 bitrate (built); #1 record-time-limit removal
  (a real feature, still needs locating via the section/emulation method); possibly
  #3 extra fps/res combos (risky). Clean-HDMI is harder.

### Honest feasibility of "the rest 34"
Three buckets: (a) ~6–8 **hardware-gated** → impossible (10-bit, 4K, H.265, eye-AF,
and most likely 14-bit RAW); (b) ~6–8 **code-adds** → large per-feature code
projects, highest risk (intervalometer, bracketing, spot meter, EFCS, time-lapse,
a 14-bit NEF writer); (c) ~15–20 **locate-then-flip** → blocked only on finding the
byte, now partially attackable via section-base analysis + targeted Unicorn
emulation, but slow per-mod. Over all of it still hangs the unproven question of
whether the camera accepts ANY resealed flash — the cheapest de-risk is to flash one
already-verified image (#2) on a spare body before investing further.

### ✅ BUILT (2026-12-16): #2 all-fps (canonical) + 76 Mbps experimental
Decoded the FULL bitrate table (`scratchpad/decode_bitrate.py`): **22 records**, each
1080 mode = a ★High + a Normal row. Key finding: stock caps **1080/30p, 25p, 24p at
only 24 Mbps even at ★High** (recs 4,6,8), vs 42 for 60p/50p (recs 0,2). The original
#2 lifted only 60p/50p — incomplete. Rebuilt across all five ★High 1080 rows:
- **Canonical / everyday:** all 5 → **64/54 Mbps** (proven ceiling, U1 headroom).
  `modfirmwares/02_movie-bitrate-64mbps/D3400_0113.bin` **SHA f3ca4f598dba5e75e9132d0bc26083c257d746423a8d7a9aced055578c9034a0**.
  Replaces the 60/50p-only image (old SHA 6450bdf6…, superseded). VERIFIED: 7 runs
  differ; all 5 rows value-checked == 64/54; round-trip bit-exact. `scratchpad/build_allfps64.py`.
- **Experimental:** all 5 → **76/64 Mbps** (9.5 MB/s). `modfirmwares/02b_movie-bitrate-ALLfps-76mbps-EXPERIMENTAL/`
  **SHA af0e04f4…9db09552**. 76 is ABOVE the proven-64 ceiling and ~U1 card limit →
  recording-reliability risk (drop-outs / encoder clamp), NOT a brick risk, reversible.
  `scratchpad/build_allfps.py`.

**Modlist reconciliation (2026-12-16):** #2 entries in mods.md / PATCH_LIBRARY updated
to all-fps. **#38 JPEG DROPPED** per owner (JPEG quant edit only enlarges files, not a
feature); its built images (38_jpeg-quality-hi, combined_02_38) **removed** from
modfirmwares/; #38 kept in the catalogs only as a located-table record.

## ✅✅ CONFIRMED ON REAL HARDWARE (2026-12-16) — the landmark result
The owner flashed `modfirmwares/02_movie-bitrate-64mbps/D3400_0113.bin` (all-fps 64,
SHA f3ca4f59…) to a real D3400. **The camera accepted the update, booted, and records
normally.** Verification: a 1080/**29.97p ★High** test clip (`H:\DCIM\101D3400\DSC_0001.MOV`,
measured with `scratchpad/mov_bitrate.py`) = **54.0 Mbps video stream, 1920×1080, 29.97 fps**
— exactly our **target** value (stock cap was 20/24 Mbps). This proves, end-to-end:
1. **Resealed modified firmware IS accepted** by the D3400 flasher (CRC-16 + K8 SHA-1
   reseal suffices; NO asymmetric gate blocks it). NOTES §14's early "asymmetric /
   impossible" verdict is now **definitively disproven**; §15's reassessment confirmed.
2. **Editing the ROM data tables changes real runtime behaviour** — the encoder read
   OUR edited bytes (landed on the 54 Mbps target). The long-standing "does the encoder
   read this copy vs a RAM copy?" question is answered YES for this table; the
   value-signature + direct-ROM-edit method is validated.
3. The clip sat at target (54) not max (64) because the scene was calm — expected VBR
   behaviour; busy motion pushes toward 64.

Implication: every confidently-located table mod is now a **real working capability**,
and the tier-3 "locate-then-flip" mods (record time-limit #1, etc.) are worth the
dynamic-location effort. Brick caveat persists: no recovery mode; a bad edit/failed
write can still brick — acceptance proven ≠ every image safe.

### Encoder bitrate ceiling finding (2026-12-16) — 76 Mbps variant RETIRED
Tested the 76/64 all-fps variant on hardware. 1080/30p measurements: 21 Mbps (calm
scene), 33 Mbps (busy scene) — both **below** the 54 Mbps the 64/54 build reached on a
busy scene. The encoder tracks scene complexity normally but never climbs toward the
64/76 ceiling. **Conclusion: this EXPEED-4 H.264 encoder has a real internal cap around
the low-50s Mbps; 64/54 is the practical hardware maximum, and setting a higher table
value yields no gain (and may mis-target lower).** So further bitrate increases are a
dead end — don't retry. The 76 image (`02b_…EXPERIMENTAL/`) was removed; canonical
remains the 64/54 all-fps build (SHA f3ca4f59…). Owner reflashing 64.

### #2 movie bitrate — CONFIDENTLY PINNED (table @ 0x90335B00)
Fully decoded; 28-byte records `{u16 w, u16 h, u32 fps_num, u32 fps_den, u32
gop, u32 bitrate_max, u32 bitrate_tgt, u32 flag}`. All 12 records map EXACTLY to
real D3400 movie modes & Nikon High/Normal quality tiers:
```
1080/59.94p  ★High 42/35 Mbps   Normal 24/20   (recs 0,1)  br_max@0x90335B10 / @0x90335B48
1080/50p     ★High 42/35        Normal 24/20   (recs 2,3)
1080/29.97p       24/20              12/10      (recs 4,5)
1080/25p          24/20              12/10      (recs 6,7)
1080/23.98p       24/20              12/10      (recs 8,9)
720/59.94p        24/20              12/10      (recs 10,11)
```
**Unique**: the full `{1920,1080,60000,1001}` signature and the 42,000,000 value
exist ONLY in this block — no duplicate/competing table in the image. This is
the single confident functional mod. Patch = raise the ★High 1080 `bitrate_max`
(42M @0x90335B10 and @0x90335B48) and proportionally `bitrate_tgt` (35M @
0x90335B14/0x90335B4C). Target value is the user's call (54 Mbps conservative,
within proven sibling range; 64 Mbps = D3300 alpha, needs a U3 card).

### Other functional mods — NOT confidently identifiable (stay OUT)
- #6/#7 Auto-ISO: ISO ladder (400/800/1600/3200) NOT stored as plain ints →
  APEX/index encoding, no distinctive signature. Not pinnable.
- #1 clip limit: only a lone `300` near the movie region; no confirmed limiter
  structure. Not pinnable.
- #26 EC range, #28/#29 timeouts, #16 WB, #2a audio, #17 PC, #22 lens, #33 beep:
  no distinctive value signature + r9-relative (no xref) → not pinnable without
  dynamic analysis. All logged not-located.

## Phase C — "build all functional low-risk mods" (2026-12-15): ROOT CAUSE found

User wants ALL 🟢/🟡 functional mods in one SD-card image to flash. Pushed the
dispatch/value-table trace hard. **Genuine progress + a root-cause breakthrough,
but still 0 functional mods safely pinnable. Nothing functional shipped
(no-guessing rule; user will flash; D3400 has no recovery mode).**

### Real tables decoded (by value signature, not by name)
- **Movie-mode table @ VA 0x9030F040** — 12-byte records `{u32 fps, u16 width,
  u16 height, u32 index}`: 60/50/30/25/24 fps × {1920×1080, 1280×720, 720×480,
  720×576}. Matches the D3400's movie modes exactly. (No bitrate field here.)
- **Movie bitrate table @ VA 0x90335B00** — records
  `{u16 w=1920, u16 h=1080, u32 fps_num=60000, u32 fps_den=1001, u32 30,
  u32 42000000, u32 35000000, u32 flag}` and a `24000000 / 20000000` variant.
  Textbook H.264 target-bitrate config (= mod #2). STRONG structural match.

### ROOT CAUSE of every "0 refs" result (the breakthrough)
Cross-checked against NOTES.md §11 (lines 347, 382): **b1480 runs its code in
place at 0x90000000, but copies its initialized data/tables into working RAM at
boot** (ROM→RAM scatter-load in the reset handler @ 0x903020EC). Therefore the
operative code references every table at its **relocated runtime address**, NOT
its file-image 0x90xxxxxx address. A static xref on a table's FILE address is
guaranteed 0 refs even for a live table. So:
- the 0-ref results through this whole investigation are an ARTIFACT of
  relocation, **not** proof the tables/strings are dead;
- the bitrate/movie tables above are very likely genuine — I just can't xref
  them at their file addresses to CONFIRM which copy the encoder reads;
- confirming any one (needed before flashing) requires the **relocation map**.

### The unlock (documented next step, NOT yet done)
Recover the segment/relocation map from the reset-handler copy loops @
0x903020EC (find the `{src=0x90xxxxxx, dst=RAM, len}` scatter table). Then
translate code-refs (runtime addrs) ↔ file-image tables, re-xref each table at
its runtime address, and confirm the encoder/menu path reads it. THEN #2 (and
others) become confidently pinnable. This is a substantial, careful RE sub-task;
a WRONG map that falsely "confirms" a table before a no-recovery flash is worse
than no map, so it was not rushed in this pass.

### Community offset: none usable
NOTES §ground-truth (line 165): the only real-hardware D3400 data point is a
single anonymous Discord report of an LV-timeout change with **no version,
offset, value or procedure, not reproduced**. Nothing to replicate.

### Net for Phase C
Confidently pinnable right now: only same-length STRING edits (cosmetic; user
explicitly rejected the volume label). Functional mods (#1/#2/#3/#6/#7/#16/#26/
#28/#29/#2a/#17/#22/#33/#11x/#35): all EXCLUDED — identifiable in some cases,
not CONFIRMED, blocked on the relocation map. No combined functional image built.

## Phase 2b — CSID dispatch trace (deep attempt, 2026-12-15): rigorous wall

Followed the settings/custom-setting (CSID) dispatch end-to-end to try to pin a
functional constant from the dispatch rather than from a feature string. Result:
**still not confidently pinnable; no mod built. Evidence, not a guess.**

- The settings database (**DDB**) subsystem is the dispatch. Its only live anchor
  is the task-name string `DDBserv`@0x90243E58 (2 refs → the DDB service setup
  FUN_90243b42, and the boot state-machine FUN_9021a6aa).
- Decompiled it: the DDB service brings up the settings store and references every
  setting by an **opaque numeric ID** (e.g. 0xc01, 0xc17, 0xc18, 0x1001, 0x1002,
  0x100b, 0xc44, 0xc56, 0xc5a, 0xc7a…). There is **no labeled per-setting bounds
  table** and **no live ID→name map** in the loaded image.
- Every human-readable **name** needed to say "this CSID = LV timeout / Auto-ISO /
  EC" lives only in the **unreferenced diagnostic string tables** (verified: the
  CAM_* event names @0x901CDC00–0x901CF000 and the feature/enum names
  @0x91288000+ have no code refs to the individual name strings; the broad-range
  ref hits are calls to adjacent code and reads of other data, not the names).
- So mapping an operational numeric CSID to a named feature is impossible
  statically without the camera's symbol map or dynamic observation. Labelling a
  CSID by matching its option values to a known menu would be inference →
  guessing an offset → refused (brick risk, NOTES §7/§13).

**ID→name-map reconstruction (2026-12-15) — attempted 4 ways, all negative:**
(1) scanned the whole image for a `const char*[]` pointer table into the
name region 0x91288000–0x91290000 → only 17 scattered dwords, **no contiguous
run** (no pointer table); (2) the eDSID/eSyscCommandId name blocks are **packed
null-terminated names with no embedded IDs** (ordinal-only; the enum definition
is compile-time, not in the data); (3) raw-searched for D3400 menu text
(`Auto off`, `ISO sensitivity`, `Auto ISO`, `Minimum shutter`, `Monitor off`,
`Self-timer`…) → **absent** (menu UI text is a localized glyph/resource system,
not ASCII); (4) inspected the *referenced* objects just past the block
(0x912906E4/0x912907FC/0x912A1728) → a float/math table, data descriptors, and
ARM code — **not** a name table. Conclusion: the ID→name map is **not
statically recoverable**; the names are an index-less, unreferenced diagnostic
blob. The only remaining avenues are dynamic (observe the running camera —
out of scope, touches hardware) or an external symbol map (unavailable).

Net of the deep trace: the CSID dispatch **was** traced (region 0x10000000
loaded, DDB service decompiled), and it is provably numeric-ID-driven with the
name map only in dead diagnostic strings (and that map is unrecoverable, above). Pinning #28/#29/#26/#6/#7/#16/#2a would
require reconstructing the ID→name map and then each setting's value table and
resolving stored-index-vs-raw-duration — multiple inferential leaps, none
"confident." Logged not-located, per the no-guessing rule. **Unlock path for a
future session:** recover the ID→name map (find the logging indexer that reads
`name_table[id]`, if one exists, or use dynamic analysis / the community's
reported LV-timeout procedure), then the specific value table becomes anchorable.

## Code-add / hardware-gated — SKIPPED (per task + mods.md)

#12 intervalometer, #13 time-lapse, #14 bracketing, #15 spot metering, #18 EFCS —
zero strings in the image → new code, not flags → experimentalmods.md.

## Net

Low-risk set is exhausted: **1 built + verified** (volume label); **4 string
targets located** and buildable on request; **6 functional constants confidently
blocked** with evidence (not guessed); validator advanced (SHA-1 confirmed, a
NOTES error corrected) but acceptance emulation still blocked. Nothing flashed;
camera never touched.

---
## 2026-12-17 — Cumulative build: bitrate 64/54 + E1 High-ISO-NR code-cave
- **Image:** `modfirmwares/combined_bitrate64-E1nrHIGH/D3400_0113.bin` SHA-256 `0e656a5c…aceef0`.
- **Inputs:** stock `work/D3400_0113.bin`; combined module `work/mods_e1/b1480_combined.bin`
  (= `b1480_e1_cave.bin` [E1 code-cave] + 5 bitrate rows max=64000000 tgt=54000000).
- **Repack:** `repack_firmware.py --firmware <stock.bin> --key key_all.json
  --replace-module b1480_113=<combined> --k8 keys/d3400_0113_k8.json --encrypt`. Strict verify OK;
  `decrypt(repack)==plaintext` bit-identical.
- **Independent byte-diff (decrypt output vs stock .dec): 13 runs / 137 B, all intended** — 20 B K8 digest
  (header); E1 3×4 B site branches (0x901503BC/0x90150516/0x90152F78) + 3×22 B cave stubs (0x902E4078/90/A8);
  bitrate 5 rows (0x90335B10+, 37 B); 2 B b1480 CRC-16 (.dec 0x17054F2). No stray changes.
- **Status:** bitrate ✅ confirmed (prior); E1 ⏳ built + emulation-verified, pending hardware test
  (residual risk: cave-page executability). Not flashed by Claude — owner flashes a spare body.
