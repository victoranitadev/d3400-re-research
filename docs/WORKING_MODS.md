# D3400 — WORKING MODS (only what we actually introduced)

This is the clean status of mods **we built** — not the candidate brainstorm (that's [mods.md](mods.md)) and
not the research ideas ([experimentalmods.md](experimentalmods.md)). One row per mod we actually produced,
with its real on-camera status.

**Stock reference:** `D3400_0113.bin` v1.13, SHA-256
`4310b8739598f9ebd78021cb95158423eb1481e69eeab782dcf6c6435712f37a` — keep a copy to reflash back.
**Flash:** SD card root → **Setup menu → Firmware version → Update**. No USB, **no recovery mode**, spare
body advised. Acceptance of a resealed modified image is **CONFIRMED** on a real D3400 (2026-12-16); a *bad*
edit or failed write can still brick (no recovery), so care remains.

## Status legend
- ✅ **CONFIRMED** — flashed to a real D3400 and verified working by measurement
- ⏳ **BUILT, pending test** — byte-verified image ready; not yet tested on hardware
- 📋 **PLANNED** — not built; needs code (see experimentalmods.md)
- ⚪ **WITHDRAWN** — was built, then removed by owner's decision

## The mods

**★ Canonical everyday build (cumulative, per the one-image rule):**
`modfirmwares/combined_bitrate64-E1nrHIGH/D3400_0113.bin` · SHA-256 `0e656a5c…aceef0` — carries #2 (confirmed)
+ E1 (built, pending test). Built & byte-verified 2026-12-17.

| # | Mod | What it changes | Status | Image / SHA-256 |
|---|-----|-----------------|--------|-----------------|
| 2 | **Movie H.264 bitrate — all 1080 fps** | ★High 1080/60p·50p·30p·25p·24p → **64 / 54 Mbps** (stock capped 30/25/24p at 24) | ✅ **CONFIRMED** — 1080/30p ★High measured **54.0 Mbps** on hardware | `modfirmwares/02_movie-bitrate-64mbps/D3400_0113.bin` · `f3ca4f59…8c9034a0` (also in the combined build) |
| E1 | **High-ISO NR → HIGH (code-cave)** | forces Hi-ISO NR to HIGH **only when NR is on**, preserving long-exp; 3 ISP sites → cave @0x902E4078 | ⏳ **BUILT, pending test** — emulation-verified (Off→0, On→3, On+longexp 0x102→0x103); 1 residual risk = cave-page executability (verify on spare body) | in `modfirmwares/combined_bitrate64-E1nrHIGH/` · spec `work/ghidra/E1_PATCH_SPEC.md` |
| 2b | ~~Movie bitrate, all fps, 76 Mbps~~ | — | ⚪ **RETIRED** — tested, no benefit over 64 (see finding below); image removed. | (removed) |
| W1 | **Overheat warning** | read internal temp → threshold → on-screen warning | 📋 **PLANNED** (code-add; temp read already exists) | — |
| W2 | **Recording-stability warning** | poll buffer/card health → warn before dropped frames | 📋 **PLANNED** (code-add; buffer subsystem exists) | — |
| 38 | ~~JPEG quality (quant ÷2)~~ | lowered JPEG quant table | ⚪ **WITHDRAWN** — only enlarges files, not a real feature; images removed | (removed) |

## Detail

### #2 — Movie bitrate, all 1080 fps @ 64/54 Mbps ✅ CONFIRMED
Raises the ★High bitrate ceiling/target on every 1080 frame rate. Edits the bitrate table at VA 0x90335B00
(records 0,2,4,6,8; max@+0x10, tgt@+0x14). Verified byte-exact (only the 5 rows + b1480 CRC + K8 digest
changed). **Flashed and confirmed:** camera accepted + boots; a 1080/29.97p ★High clip measured 54.0 Mbps
video (= our target; stock cap 24) — proof the encoder reads our edited bytes. Details:
[modfirmwares/02_movie-bitrate-64mbps/README.md](modfirmwares/02_movie-bitrate-64mbps/README.md).

### #2b — 76 Mbps ⚪ RETIRED (tested 2026-12-16, no benefit)
Flashed and tested on real hardware. 1080/30p measurements: **21 Mbps** (calm scene), **33 Mbps** (busy
scene) — both **below the 54 Mbps the 64 build already reached**. The encoder responded to scene complexity
(healthy) but never climbed toward the 64/76 ceiling. **Finding: this encoder has a real internal bitrate cap
around the low-50s Mbps — the 64/54 build is already at the practical hardware maximum, and setting a higher
ceiling gives nothing (and may mis-target lower).** So raising bitrate further is a dead end; **64/54 is the
answer.** Image removed; owner reflashing the 64 build. The finding is the value here, not the image.

### W1 / W2 — warnings 📋 PLANNED
Both are code-adds (the D3400 has neither today). Sensing groundwork exists (temperature read; buffer-state
subsystem), but both need an on-screen-draw (OSD) API + a render-loop hook that isn't mapped yet — the first
milestone for any added UI. See [experimentalmods.md](experimentalmods.md) §4.

---
*Full candidate list: [mods.md](mods.md). Build/verification record: [work/mods/BUILD_LOG.md](work/mods/BUILD_LOG.md).
Firmware analysis: [NOTES.md](NOTES.md).*
