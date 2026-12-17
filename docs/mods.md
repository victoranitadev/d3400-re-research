# D3400 mod candidates — table / flag flips (the safer tier)

Date: 2026-12-14. Companion to [NOTES.md](NOTES.md) (firmware analysis) and
[experimentalmods.md](experimentalmods.md) (the risky / code-change / hardware-gated ideas).

## Read this first

- **Every item here is a *candidate*, not a confirmed switch.** It still has to be *located* in the
  decrypted image (`work/D3400_0113.dec`) and proven to be a real constant/flag before it can be changed.
- **"Safer" is relative.** These are "safe-ish" because they change a value or a bit the firmware already
  understands, rather than adding code. **Flash *acceptance* is now PROVEN** (2026-12-16, [NOTES.md](NOTES.md)
  §16: a K8-resealed bitrate image flashed, booted, measured 54 Mbps) — superseding the earlier
  "asymmetric-signature wall" verdict (§14) and the stale "not flashable" headers in
  [work/mods/SIGNATURE_SCOPE.md](work/mods/SIGNATURE_SCOPE.md) / [work/mods/PATCH_LIBRARY.md](work/mods/PATCH_LIBRARY.md).
  But acceptance ≠ safe: **a *bad* edit or failed write can still brick the body, and there is no recovery
  mode.** Test on a spare body first. Current cumulative build:
  `modfirmwares/combined_bitrate64-E1nrHIGH/` (see [WORKING_MODS.md](WORKING_MODS.md)).
- **Platform reality.** The D3400 is EXPEED 4 / 24 MP DX / 11-pt AF / 1080p60 8-bit H.264 / EN-EL14a.
  Many entry-level omissions are *segmentation* (a flag the shared platform has but Nikon disables on the
  DX entry body), which is exactly what makes them flag-flip candidates. Anything needing hardware the
  D3400 does not have belongs in [experimentalmods.md](experimentalmods.md), not here.
- Risk key: 🟢 low (single constant, reversible by reflash), 🟡 medium (feature-enable flag that touches a
  menu/subsystem), 🔴 see experimentalmods.

## Research update (2026-12-14) — read before trusting the tier labels

New evidence from the Ghidra export (`work/ghidra/strings.txt`, 22,640 functions) and the community:

- **Nikon-Patch has NO actual D3400 patches.** The D3400 1.12/1.13 entries exist but are empty, and the
  changelog never mentions the D3400. The proven entry-level DSLR work is on *siblings*: D3300 got
  "Video 1080 HQ 64 Mbps Bit-rate – Alpha"; D3100/D3200/D5100 got 36/54 Mbps bitrate, "Remove Time Based
  Video Restrictions", "Clean HDMI & LCD Liveview", extended LiveView, and "Multi-Language Support". So our
  video/time-limit/HDMI mods are **ports of sibling patches**, not a ready-made D3400 set. (Src: NikonHacker
  / Nikon-Patch, simeonpilgrim.com; 2014-era DSLR work.)
- **Several segmentation "unlocks" have NO matching strings in the D3400 image** — specifically
  **bracketing (BKT/AEBKT), intervalometer / time-lapse, spot metering, and exposure-delay/EFCS/mirror-up**
  all returned *zero* hits. Strong signal these features are **genuinely absent (code-add), not just a
  hidden menu flag.** They are reclassified below and largely belong in [experimentalmods.md](experimentalmods.md).
  (Caveat: string search is not proof — a feature could use tokenized resource IDs — but combined with the
  entry-level segmentation history this is persuasive.)
- **Features whose code IS present** (good flag/data candidates): **Kelvin WB** —
  `N9ImageCalc22CWhiteBalanceColorTempE` confirms the pipeline computes colour temperature; **audio level
  control** — `AudioService SetAdjustment`, `AudioApplication InitOutputLevel`, `SetAudioOutPutLineVolume`;
  **vignette control + focal-length lens data** — `VIGNETTE CTRL`, `FOCAL LENGTH`, `MipuVignetteCtrl`;
  **Hi-ISO expansion** — `HI ISO,HIGH/NORM/LOW`, `HI ISO/LONG EXP.`; **menu is enum-table-driven** —
  `eDSID_SetupMenu_HDMIControl / AirplaneMode / …` (so reorder/hide is a table edit); **in-camera movie
  trim** — `Is_Enable_CutMovie_MenuStartUp_Detail` (a flag).
- **Safest to actually BUILD + verify** (we have exact VAs → file offsets from Ghidra): **same-length
  string/label edits** and **single numeric constants**. Those can be patched, repacked, and verified
  byte-for-byte (only the intended bytes + recomputed CRC change). Start there.

## A. Video / movie

| # | Mod | Likely mechanism | Risk | Notes |
|---|-----|------------------|------|-------|
| 1 | Remove/extend the clip time limit (the ~10 min @60p / ~20 min @30p cap) | duration constant in the movie-record limiter | ⬛ | **DECLINED by owner** — code-enforced (high brick risk), and the FAT32 4 GB cap fills in ~10 min at our 54-64 Mbps anyway, so little payoff. Just press record again. |
| 2 | Raise H.264 bitrate / "high quality" ceiling | bitrate table @VA 0x90335B00 | 🟡 | **✅✅ DONE — CONFIRMED WORKING ON REAL HARDWARE (2026-12-16).** All 1080 fps (60/50/30/25/24p) → 64/54 Mbps; flashed to a D3400, 30p ★High measured **54 Mbps** (stock cap was 24). `modfirmwares/02_movie-bitrate-64mbps/` SHA f3ca4f59…. Variant: **76 Mbps all-fps `02b_…EXPERIMENTAL/`** — built & verified, ⏳ pending owner hardware test (above proven ceiling / near U1 card limit). |
| 2a | Audio record / output level control (if menu-gated) | audio-level flag/const | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Only *output/playback* volume code exists (`SetAudioOutPutLineVolume`, `InitOutputLevel`); **no mic-input/record-gain path** → manual record level is a code-add (uncertain, built-in mic only). Not a flag flip. |
| 3 | Add/unlock extra frame-rate+resolution combos already in the encoder table (e.g. 1080/24p where hidden) | movie-mode table rows | ⬛ | **ASSESSED — PASS (no upside).** Full encoder table (0x90335B00) dumped: combos top out at 1080/60p — 1080 @60/50/30/25/24p, 720 @60/50/30/25p, 640×424 @30/25p. No slow-mo, no >1080, nothing above the menu. Only menu-unexposed rows (720/30p-25p, 640×424) are *lower* quality → unlocking = downgrade clutter only. |
| 4 | Change the record-limit *warning* behaviour / countdown | UI flag/constant | ⬛ | **ASSESSED — PASS.** No countdown/warning/remaining string anchors exist; the remaining-time indicator is baked into the same code-enforced record OSD path as #1 (declined, risky). No flag/constant to flip, purely cosmetic, and we keep the limit anyway → not worth it. |
| 5 | Disable info/overlay burn-in on the LCD during movie (cleaner preview) | display-overlay flag | ⬛ | **ASSESSED — PASS.** No overlay/info-display flag strings exist; LCD overlays already cycle off via the **Info button** (no mod needed). Clean *HDMI* output remains the separate hard story (experimentalmods). |

## B. Stills capture limits

| # | Mod | Likely mechanism | Risk | Notes |
|---|-----|------------------|------|-------|
| 6 | Raise Auto-ISO maximum sensitivity ceiling | limit value in the Auto-ISO table | 🟧→exp | **RECHECKED — MOVED TO experimentalmods.md (§2).** Real sensitivity is hardware-capped at 25600 (already selectable); only digital-gain Hi 1/Hi 2 is code-doable (= #11b, noise, no real IQ gain). NB table also holds 1/3-stop values + Hi/Lo labels → see #11c, #11a. |
| 7 | Lower Auto-ISO minimum shutter floor / add finer steps | Auto-ISO table | 🟧→exp | **RECHECKED — MOVED TO experimentalmods.md (§2).** Code-doable to extend (slower floor, finer Auto bias) but no string/enum anchor (menu is numeric/code-driven) → needs disassembly/value-signature work, for marginal gain (existing 1/2000–1 s + Auto bias is already reasonable). |
| 8 | Extend the longest selectable shutter time beyond 30 s (shortcut to bulb) | shutter-range table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** `Bulb` proves the hardware does unlimited exposures, so a timed >30 s option is code-doable (UI + timer on the bulb path), but needs locating the un-anchored shutter-options table + long-exp-NR timing. Not a clean flag flip. |
| 9 | Raise/zero the self-timer and continuous-shooting internal limits | counter constants | ⬛ | **ASSESSED — PASS.** fps is hardware-capped (5 fps readout); continuous burst is RAM-bound (= #10); self-timer is already fully flexible (2/5/10/20 s, 1–9 shots) with no hidden drive mode and no string anchor found → nothing code-doable worth adding. (Rule-checked: the valuable part is hardware-bound, the doable part has no feature to gain.) |
| 10 | Change the continuous-shooting buffer depth gate (JPEG/NEF) | buffer-limit constant | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Buffer subsystem present (`ImageBufferService`); depth gate is a changeable constant (code-doable), but real gain needs DRAM headroom (doubtful on this body) and exceeding RAM overruns → corrupt/lockup. Un-anchored. |
| 11 | High-ISO NR strength (force HIGH) | NR level `CFG+0x38C`, ISP program sites | 🟡 | **✅ BUILT + EMULATION-VERIFIED 2026-12-17 (E1).** The engine lever was located: three ISP NR-programming sites (0x901503BC/0x90150516/0x90152F78) feed the NR-level word to the ISP setter `FUN_901531d8`. A **code-cave** patch (cave @0x902E4078) forces Hi-ISO NR = HIGH **only when NR is on**, preserving the long-exp byte (emulated: Off→0, On→3, On+longexp 0x102→0x103). Bundled in `modfirmwares/combined_bitrate64-E1nrHIGH/`; spec `work/ghidra/E1_PATCH_SPEC.md`. ⏳ pending hardware test (one residual risk: cave-page executability). *Not* a split-NR submenu (that's a menu-table/T3 task) — this strengthens the existing single NR toggle. |
| 11a | **Expanded ISO Lo** (below base 100 — "Lo 0.3/0.7/1.0", ≈ISO 50) | expanded-ISO table entry | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Lo labels present (Lo 0.3/0.5/0.7/1.0) but D3400 doesn't expose Lo; pipeline Lo-path support unconfirmed (no anchor). Code-doable (processing, not hardware-blocked); niche value, ~1-stop highlight penalty. |
| 11b | **Expanded ISO Hi** (above 25600 — "Hi 1/Hi 2", ≈51200/102400) | expanded-ISO table entry | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Hi 1/Hi 2 labels present, D3400 doesn't expose Hi; digital gain on the 25600 read (code-doable, not hardware-blocked) but very noisy, no real new sensitivity; pipeline Hi-path unconfirmed. |
| 11c | **Finer ISO step granularity** (e.g. add 1/2 or 1/6 EV steps) | ISO step table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** 1/3-stop values exist (labels + Auto-ISO), but ISO is index/APEX-encoded (no integer table found) and the manual full-stop restriction is in code → code-doable via disassembly, not a clean table flip. Modest value. |
| 11d | Change default/base ISO behaviour, ISO-display units | small table/flag | ⬛ | **ASSESSED — PASS (cosmetic).** Base ISO is sensor-fixed (100); "default/display units" is purely cosmetic/behavioural, no real feature. Code-doable (small flag) but cosmetic-tier like #4 → not worth experimental unless specifically wanted. |
| 38 | ~~JPEG quality boost~~ **DROPPED** (owner's direction) | main JPEG quant table @VA 0x9032AD34 | ⬛ | **DROPPED 2026-12-16** — lowering the quantization table just makes JPEGs bigger; it is not a real feature/quality gain the owner wants (focus is video + RAW). Located with certainty (unique std Annex-K DQT+DHT signature; thumbnail table @0x90334A08) and was built, but the built images were **removed** from modfirmwares/. Kept here only as a located-table record. |

## C. Segmentation features present on sibling bodies

These are the classic "why doesn't my D3400 have this" items — usually a disabled menu entry over a
capability the EXPEED-4 platform already has. High-value, medium risk (they wake a menu/subsystem).

| # | Mod | Likely mechanism | Risk | Notes |
|---|-----|------------------|------|-------|
| 12 | **Built-in intervalometer** (interval-timer shooting) | ~~menu flag~~ **code-add** | 🟧 exp | **in experimentalmods §2.** No interval/time-lapse strings → absent, not hidden → from-scratch capture-loop code-add. |
| 13 | **In-camera time-lapse movie** assembly | **code-add** | 🟧 exp | **in experimentalmods §2.** No strings; depends on #12. |
| 14 | **Exposure / WB / ADL bracketing** | ~~flag~~ **code-add** | 🟧 exp | **in experimentalmods §2.** No BKT strings → absent → auto-exposure-stepping code-add. |
| 15 | **Spot metering** (D3400 omits it) | ~~flag~~ **code-add** | 🟧 exp | **in experimentalmods §2.** No metering-mode strings (confirmed) → code-add + menu path. |
| 16 | **Kelvin (K) white-balance selection** | WB-menu flag/table | 🟧→exp | **RE'd 2026-12-16 — code-add (UI), see experimentalmods §2.** Color-temp engine confirmed (`CWhiteBalanceColorTemp`) but **no K value table / no K-picker UI** (D3400 WB = presets + A-B/G-M grid, no temp scale) → needs a new WB mode + K-picker widget + wiring, not a flip. Not the clean unlock first hoped. |
| 17 | Additional Picture Controls / finer PC parameter ranges | Picture-Control table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** `PictureControlService` present; PC params already menu-adjustable, so value = finer ranges or a hidden profile (e.g. Flat) — code-doable, needs locating the PC param table (no clean anchor). |
| 18 | Electronic front-curtain shutter (EFCS) if the codepath exists | shutter-mode flag | 🟥 exp | **ASSESSED — in experimentalmods §2.** No EFCS/exp-delay/mirror-up strings → absent + shutter-timing/hardware gated. |
| 19 | Highlight-weighted metering mode | metering table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** No metering-mode strings (Matrix/Center/Spot/Highlight) → not a flippable table; code-add to compute + expose a metering mode. |
| 20 | Additional AF-area modes / AF fine-tune menu | AF-menu flags | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Only `AF-S`/`AF-C` labels, no AF-area/fine-tune strings; AF-area set is PDAF-hardware-bound and AF fine-tune appears absent → mostly hardware / code-add. |
| 21 | U1/U2-style custom shooting banks | menu/settings-store flags | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Needs settings-store code (save/recall banks) — a code-add, no flag. |

## D. Exposure, metering, lens, flash

| # | Mod | Likely mechanism | Risk | Notes |
|---|-----|------------------|------|-------|
| 22 | Non-CPU lens data entry (focal length / max aperture) | menu flag + metering table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** No NonCPU/LensData strings → absent (higher-model feature) → code-add (menu + metering path). Useful for manual/adapted lenses. |
| 23 | Remove "press shutter without lens" / no-CPU-lens interlock | interlock flag | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Code-doable interlock flag but no string/enum anchor → needs disassembly to locate the release gate. |
| 24 | Flash exposure-compensation range / FV-lock enable | flash table/flag | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Code-doable (flash EC range / FV-lock) but no anchor → disassembly; bounded by the flash unit. |
| 25 | Faster/adjustable flash-sync constant (within hardware limit) | sync-timing constant | 🟥 exp | **ASSESSED — in experimentalmods (hardware).** Sync speed is a mechanical-shutter limit → not firmware-raisable. |
| 26 | Expand exposure-compensation range (e.g. ±5 EV) | EC range constant | ⬛ | **ASSESSED — PASS.** D3400 already offers ±5 EV compensation — nothing to expand (beyond is pointless). |
| 27 | Extra metering-timeout / "exposure delay mode" (anti-shake mirror-up delay) | timeout constants | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** No exp-delay/mirror-up strings → absent → code-add (shutter-timing delay + menu). |

## E. Power, UI, misc (constant/flag level only)

| # | Mod | Likely mechanism | Risk | Notes |
|---|-----|------------------|------|-------|
| 28 | Live-View auto-off timeout (**the one community-reported D3400 mod**) | LV timeout constant | ⬛ | **DECLINED by owner** — battery life matters more than a quick wake; tables located (0x903113xx) but not building |
| 29 | Standby/meter-off and LCD-off timeout ranges | power-timer constants | ⬛ | **DECLINED by owner** — same reason; these timers protect battery, leave them |
| 30 | Interface/menu language-table or region-gating changes | string/flag table | ⬛ | **ASSESSED — PASS (cosmetic).** Language/region is a resource-table edit — doable but no real feature gain for the owner. |
| 31 | Boot splash / menu-string / branding changes | resource + string edits | ⬛ | **ASSESSED — PASS (cosmetic).** PNGs are embedded/editable (binwalk), so a custom splash is doable — but cosmetic only; not a feature the owner wants. |
| 32 | Third-party battery (EN-EL14 clone) acceptance | battery-auth table | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Battery-auth gate is code-doable (no anchor → disassembly) and a real want, but carries a **safety/legal** caveat (bad cells). |
| 33 | Beep/AF-assist/illuminator default and range tweaks | small constants | ⬛ | **ASSESSED — PASS.** Already menu-adjustable (beep on/off, AF-assist on/off) — nothing gated. |
| 34 | Date/time, copyright/IPTC field length or default tweaks | string/const | ⬛ | **ASSESSED — PASS (cosmetic).** Field/default tweaks only, no real feature. |
| 35 | Menu **defaults, visibility and order** — hide/reorder/rename items, change default selections, drop "Guide" mode prominence | menu-definition table edits | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Menu-definition edits are code-doable *if* the menu tables are editable, but they're resource/enum-driven (no anchor) → disassembly. Light-touch cleanup only; not a Z-series redesign. |
| 36 | Remove menu transition/animation delay, lower redraw cost (if flag/const-controlled) | UI timing const | 🟧→exp | **ASSESSED — MOVED TO experimentalmods.md (§2).** Code-doable if a timing const controls it (un-anchored → disassembly); minor "feels snappier" value. |
| 37 | My Menu / recent-settings slots count, "OK button" role | menu flags | ⬛ | **ASSESSED — PASS (minor).** Workflow-convenience menu flags; no real capability, cosmetic-tier. |

## Recommended order of attack (revised after the 2026-12-14 research)

Build safest-first, where "safe to build" = we can *locate the exact bytes* and *verify the repack* without a
camera. That ordering is now:

1. **Same-length string/label edits** (#30 language-ish, #31 branding, #34 copyright) — we have exact VAs
   from Ghidra, the change is length-preserving, and the repack is verifiable byte-for-byte. The ideal
   first build: it exercises the whole patch→repack→verify pipeline with near-zero behavioural risk.
2. **Single numeric constants** — #28 LV timeout (community-reported), #29 power timeouts, #26 EC range,
   #6/#7 Auto-ISO limits. One value each, easy to locate and bound-check.
3. **Ported sibling video patches** — #1 record-limit removal, #2 bitrate raise (proven on D3300/D3200).
   Higher value, more involved (movie-mode table), still data-level.
4. **Confirmed-code segmentation** — #16 Kelvin WB, #2a audio level, #22 non-CPU lens data, #35 menu
   reorder. Code is present; these are flag/table work.
5. **Do NOT build here:** #12/#13/#14/#15/#18 (interval, time-lapse, bracketing, spot-meter, EFCS) — no
   strings found, likely code-adds → [experimentalmods.md](experimentalmods.md).

Each one: locate in `D3400_0113.dec` → change bytes in a module → `repack_firmware.py --k8 keys/ --selftest` →
re-decrypt and confirm **only the intended bytes + recomputed CRC changed** → (once the validator is pinned
in Ghidra) emulate it → only then would a spare-body flash even be considered. **No flashing in this project
until explicitly decided.**
