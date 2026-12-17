# D3400 simple-mod patch library (Task B, 2026-12-15)

Catalog of mods identifiable by the **value-signature method** (identify a table
by its unique, decodable contents — NOT by xref, which is impossible here;
see SIGNATURE_SCOPE.md §4). **HARD RULE:** an entry is listed as *confirmed-
identifiable* only if its table is decodable AND unique in the image. Anything
without a unique signature is logged "needs dynamic analysis" and NOT guessed.

> **⚠️ SUPERSEDED 2026-12-17 — these mods ARE flashable.** The "not flashable / rejects modified images"
> premise below (from the §14 asymmetric-signature phase) was **disproven on hardware**: a K8-resealed
> bitrate image flashed, booted, and measured 54 Mbps (NOTES.md §16, 2026-12-16). The CRC-16 + K8 keyed-SHA-1
> reseal is sufficient; there is no asymmetric gate. Treat the "staged for if a bypass exists" wording below
> as historical. Brick risk from a *bad* edit / no recovery mode still stands.

All offsets are b1480 VA; file offset = `0xC0092 + (VA −
0x90000000)`; `--patch-module b1480_113:<VA−0x90000000>:<LE-hex>`.

## ✅ Confirmed-identifiable (unique, decoded)

### #2 — Movie H.264 bitrate  **[BUILT + VERIFIED]**
Table @VA 0x90335B00, 28-byte records `{u16 w,u16 h,u32 fps_num,u32 fps_den,
u32 gop,u32 bitrate_max,u32 bitrate_tgt,u32 flag}`, **22 records** = every D3400
movie mode (1080/60p,50p,30p,25p,24p; 720/60p,50p,30p,25p; 640×424) with
High/Normal tiers (42/35, 24/20, 12/10, 8/6 Mbps). **Unique** in image.
- 1080 ★High rows: recs 0,2,4,6,8 — max@+0x10, tgt@+0x14 (VAs 0x90335B10/B48/B80/BB8/BF0).
  Stock caps 30/25/24p (recs 4,6,8) at only 24 Mbps even at ★High.
- **BUILT (canonical): ALL five 1080 ★High rows → 64/54 Mbps** (`modfirmwares/02_movie-bitrate-64mbps/`,
  SHA f3ca4f59…). Experimental 76/64 all-fps variant: `modfirmwares/02b_…EXPERIMENTAL/`.
- Editable fields per record: bitrate_max (+0x10), bitrate_tgt (+0x14).

### #38 — JPEG quality (quantization table)  **[LOCATED — but DROPPED, images removed]**
> Dropped 2026-12-16 per owner's direction: lowering the quant table only enlarges JPEGs, not a real
> feature. Built images removed from modfirmwares/. Kept below as a located-table record only.

Main JPEG table set @VA 0x9032AD34: contiguous **64-byte luma + 64-byte chroma**
quant matrices, byte-exact the **JPEG Annex-K standard tables**, with the standard
**Huffman (DHT)** tables immediately following. **Unique** DQT+DHT signature — only
two copies in the image: this **main** set and a **thumbnail** set @VA 0x90334A08
(the latter surrounded by `A:\T_Lx`/`B:\T_Lx` thumbnail-level paths → left stock).
- Edit: scale the 128 bytes down (÷2, floor 1) for higher quality; all-1s = D3500
  "DQT=1" max quality (aggressive). `--patch-module b1480_113:0x32AD34:<128B hex>`.
- Built example (÷2): see `modfirmwares/38_jpeg-quality-hi/`.
- Confidence: **location high** (unique std-JPEG signature); **effect medium** —
  r9-relative, so not statically provable whether the stills encoder uses this copy
  directly, scales it at runtime, or whether a software/wifi path consumes it.
  Not a boot-path lever → wrong guess is reversible by reflash (🟡).

### #3 — Movie mode / framerate-resolution table  (identified; NOT a safe flip)
Table @VA 0x9030F040, 12-byte records `{u32 fps, u16 w, u16 h, u32 index}`:
60/50/30/25/24 fps × {1920×1080, 1280×720, 720×480, 720×576}. Decoded + unique.
- *Not catalogued as a ready edit:* adding/altering rows enables combos the
  rest of the UI/encoder may not expect (risk beyond a value flip). Listed for
  completeness; needs per-row dynamic validation before any edit.

## ❌ Not confidently identifiable — needs dynamic analysis (logged, NOT guessed)

| Mod | Why excluded |
|---|---|
| #1 movie record-limit | Post-table region (0x90335D80+) is mixed config values (720,480,30,150,4,10,33,120,1000,…); no clean `{mode→max_seconds}` limiter structure. Lone `300` @0x90335E00 unconfirmed. |
| #6/#7 Auto-ISO ceiling/floor | ISO ladder NOT stored as plain ints (400/800/1600/3200 absent); 25600/12800/6400 each appear 31+ times scattered → no unique table. APEX/index encoding. |
| #11a/b/c expanded/finer ISO | same as #6/#7 — ISO not plain-integer; no unique signature. |
| #26 EC range | EC limit is a small integer (±5 EV / ±15 thirds) with no distinctive multi-field signature; not uniquely locatable. |
| #28 LV timeout / #29 power timeouts | Timeout options (4/8/15/20/30/60/300/600 s) are common small ints appearing throughout; no unique timer table. The one community-reported mod, but its offset was never published (NOTES §14). |
| #33 beep / AF-assist | on/off flag + small volume/pitch values; no distinctive signature. |
| #17 Picture-Control params | PC name block @0x901D12B0 (STANDARD/NEUTRAL/VIVID/MONOCHROME) is immediately followed by code, not a param table; defaults are elsewhere, r9-relative, unsignatured. |

## Method note
Value-signature identification is reliable only for tables whose contents are
*intrinsically distinctive and unique* (video resolutions, H.264 bitrates — #2).
Small-integer config values (ISO steps, timeouts in seconds, EC thirds, beep
levels) recur across the 24 MB image and cannot be uniquely pinned without a
traced read — which r9/SB-relative addressing makes impossible statically. Those
require **dynamic analysis on hardware** (observe which byte changes when a menu
setting changes) to locate safely. Do not guess them into any image.
