# D3400 experimental mods — risky, code-level, and hardware-gated ideas

Date: 2026-12-14 (reorganized 2026-12-16). Companion to [mods.md](mods.md) (the safer table/flag-flip tier),
[WORKING_MODS.md](WORKING_MODS.md) (what's actually built) and [NOTES.md](NOTES.md).
**Nothing here is a flag flip.** These need new/patched ARM code, or they depend on hardware the D3400 does
not have. Read [NOTES.md](NOTES.md) §7/§9 on brick risk first.

## The honest framing

Flipping a constant the firmware already understands (mods.md) is one thing. **Adding behaviour** —
intervalometer code, a new AF routine, a webcam device, 10-bit anything — means writing ARM that hooks
into a 15,000-function RTOS firmware with no source and no SDK. On Canon, that is what Magic Lantern is:
a multi-year effort by a team on a *better-documented* platform. On Nikon EXPEED 4 the firmware was only
just decrypted; there is no public hook framework. So treat everything below as "research-grade, long
horizon," and several items as "the hardware simply can't, no matter the firmware."

## How this list is organized

- **E#** — a stable running number for every experimental item (referenced in chat/notes). The `(#N)` after a
  name is the matching row in [mods.md](mods.md); `(W#)` matches [WORKING_MODS.md](WORKING_MODS.md).
- **Grouped by category**, and within each category **sorted by risk**, best-odds first.

**Feasibility / risk key:**
- 🟨 **Plausible** — the capability likely exists in the shared platform; needs code work + RE, not new silicon.
- 🟧 **Hard** — substantial new code and deep RE; uncertain it works; high brick risk.
- 🟥 **Likely impossible on this hardware** — gated by sensor/ISP/encoder/controller the D3400 lacks.

All carry the unproven-flash brick risk on top of their own risk. (The #2 bitrate flash is proven to be
*accepted* — see [NOTES.md](NOTES.md) §16 — so a *correct* code patch will run; the blocker is writing it.)

---

## A. Exposure, ISO & noise reduction

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E1** | **High-ISO-NR strength + split NR** (#11) | 🟧 | **Best candidate in this group.** Owner confirms the menu is a single "Noise reduction" On/Off; higher bodies split it into High-ISO NR (with strength) + Long-exp NR. Firmware **debug/state strings** confirm the engine tracks both separately and the full level set (`HI ISO,LOW/NORM/HIGH`, `LONG EXP.`, `HI ISO/LONG EXP.`, + an `AUTO/EXTRA HIGH/HIGH/NORMAL/LOW` ladder @0x901445C4). Engine supports it; the D3400 just wires one toggle to it. Also the only real lever behind "cleaner ISO" (NR-curve tuning changes the *look*, not the signal). **CONFIG LOCATED 2026-12-16 (Ghidra aggressive):** NR state is a RAM struct (`CFG`=`*DAT_901aee74`=0x10153150): **CFG+0x38C** = hi-ISO NR level (0=none,1=LOW,2=NORM,3=HIGH,4=extra), **CFG+0x38D** = long-exp NR. Reader `FUN_90144174`; settings applied by the generic table-driven loader `FUN_90085304`; emulation-validated (`emu_func.py` ran the reader CLEAN). **BUILT + EMULATION-VERIFIED 2026-12-17 ([work/ghidra/E1_PATCH_SPEC.md](work/ghidra/E1_PATCH_SPEC.md); patched copy `work/mods_e1/b1480_e1.bin`).** Three ISP-programming sites (0x901503BC / 0x90150516 / 0x90152F78) load the `CFG+0x38C` NR-level word and feed it to ISP setter `FUN_901531d8`. No firmware strength curve-table (strength is computed in the ISP from the level), so the lever is these `ldr.w` loads; a 4-for-4 `mov.w rX,#3` swap forces HIGH. **Emulation proved it:** setter value 0x02→0x03 with the patch, clean execution, no new fault. **Confirmed tradeoffs:** forces NR *always*-HIGH (menu Off no longer gates it) and clears the long-exp byte in the same word (setter writes the full 32-bit value, unmasked). **Clean code-cave version now BUILT + VERIFIED** (`work/mods_e1/b1480_e1_cave.bin`): redirects each site to a stub (cave @0x902E4078) that forces HIGH only when NR is on and preserves the long-exp byte — emulation: Off→0, On→3, On+longexp 0x102→0x103. One residual risk (cave-page executability) can't be checked without the device → verify on a spare body; fallback is the in-place always-HIGH copy. Not flashed — user flashes a spare body. |
| **E2** | **Timed long exposure > 30 s** (#8) | 🟧 | `Bulb` mode exists, so the hardware already does unlimited exposures — a *timed* option past 30 s is a UI + timer addition on the bulb path. Needs locating the un-anchored shutter-options table + respecting long-exposure-NR timing. Genuinely useful for astro/long-exposure without holding bulb. |
| **E3** | **Finer 1/3-stop manual ISO steps** (#11c) | 🟧 | 1/3-stop ISO *values* exist (labels + Auto-ISO uses them), but ISO isn't a plain integer table — it's index/APEX-encoded and the manual full-stop restriction is in **code** → change the step stride / enable a step-value flag via disassembly, not a clean table edit. Modest value (1/3-stop manual precision). |
| **E4** | **Expanded ISO Lo ≈ 50** (#11a) | 🟧 | Full Lo label set present (`Lo 0.3/0.5/0.7/1.0`) but not exposed. Lo is downstream processing (scale base-100 down), so firmware-doable — **if** this body's pipeline has a working Lo gain path (unconfirmed, no anchor). If it exists → enum/table unlock (→ 🟨); else code-add. Niche, ~1-stop highlight/DR penalty. |
| **E5** | **Expanded ISO Hi ≈ 51200/102400** (#11b) | 🟧 | `Hi 1`/`Hi 2` labels present but not exposed. Hi = digital gain on the 25600 read — firmware-doable, **very noisy, no real new sensitivity**. Code-doable if the pipeline has a Hi path (unconfirmed); effectively low/no IQ value. |
| **E6** | **Auto-ISO min-shutter floor / finer bias** (#7) | 🟧 | Code-doable to extend (slower floor past 1 s, finer Auto bias) but **no string/enum anchor** (menu numeric/code-driven) → disassembly/value-signature work. Marginal: existing 1/2000–1 s + Auto bias is already reasonable. |
| **E7** | **Active D-Lighting + strength levels** (owner idea) | 🟧 | D3400 lacks shooting-time ADL, and unlike NR there's **no ADL engine evidence** — only a lone `ADL` tag @0x90097830, no level machinery/strings. From-scratch tone-mapping code-add + menu. Gives *apparent* DR in JPEG (not RAW); limited use to RAW shooters. |
| **E8** | **Raise Auto-ISO ceiling** (#6) | 🟧 digital / 🟥 real | Real sensitivity is hardware-capped at ISO 25600 (already Auto-ISO-selectable) — no more real range exists. Only code-doable "raise" is enabling digital-gain Hi 1/Hi 2 (= E5): brightening the 25600 read with heavy noise, **no real IQ gain**. |

> **"Cleaner ISO" / more real dynamic range:** you cannot make a given ISO physically cleaner, or add real DR,
> via firmware — read noise, full-well and the 12-bit ADC are fixed silicon (see §H). The only firmware lever
> is NR-curve tuning (E1), which trades detail for smoothing and does not add signal.

## B. White balance, Picture Control & color

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E9** | **Additional / finer Picture Control** (#17) | 🟧 | `PictureControlService` present; base PC params already menu-adjustable, so the unlock is finer param ranges or a hidden profile (e.g. Flat). Code-doable; needs locating the PC param table (no clean anchor). |
| **E10** | **Kelvin (K) white-balance selection** (#16) | 🟧 code-add | **Engine confirmed** — `CWhiteBalanceColorTemp` class (WB classes: AWB/PWB/MWB/ColorTemp) turns K→gains. **But no Kelvin value table and no K-picker UI** — the D3400 WB UI is presets + an A-B/G-M fine-tune *grid*, not a temperature scale; the color-temp class is used internally (AWB/preset→gains), not user-reachable. So manual K = a UI code-add (new WB mode + K-picker widget + wiring), not a menu flip. Engine presence de-risks the math; the UI is the work. |
| **E11** | **Spectral / multi-illuminant custom WB tables** | 🟧 | Beyond a K picker: arbitrary custom WB tables = new code + tuning data. |

## C. Autofocus

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E12** | **Viewfinder PDAF loop tuning** (micro-adjust / trap-focus-style) | 🟧 | VF PDAF speed is set by the Multi-CAM 1000 sensor + lens motor via an AF control loop. You can *tune* loop constants, but a genuinely faster algorithm is hardware-bounded, deep, risky RE with uncertain payoff. |
| **E13** | **Live-View CDAF retune** (step size / settling / termination) | 🟧 | The contrast-search routine could be retuned in principle, but it's complex code and easy to make *worse*. |
| **E14** | **AF-area modes / AF fine-tune menu** (#20) | 🟧–🟥 | Only `AF-S`/`AF-C` labels, no AF-area/fine-tune strings. AF-area set is PDAF-hardware-bound; AF fine-tune appears absent → mostly hardware / code-add. |
| **E15** | **Subject / eye-detect / 3D-tracking AF** | 🟥 | Needs AF-processor capability + algorithms not present. Not addable via firmware. (`SisFaceDetectService` exists but only feeds existing Auto/LV AF — not a trackable-subject engine.) |

## D. Metering & flash

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E16** | **Spot metering** | 🟧 | No spot-meter strings → a metering mode the platform may compute but this image doesn't expose; needs code + a menu path. |
| **E17** | **Highlight-weighted metering** (#19) | 🟧 | No metering-mode strings → not a flippable table; code-add + menu path. |
| **E18** | **Flash EC range / FV-lock** (#24) | 🟧 | Code-doable but un-anchored → disassembly; bounded by the flash unit. |

## E. Capture modes & drive

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E19** | **Intervalometer / time-lapse** | 🟧 | No codepath (strings absent) → a scripted capture loop hooked into the capture API: real new code. |
| **E20** | **Exposure / WB / ADL bracketing** | 🟧 | No BKT strings → auto-exposure-stepping loop + UI: new code. |
| **E21** | **Focus-shift / focus stacking** | 🟧 | Drive AF-P focus a step, shoot, repeat — intervalometer-plus-focus-stepping; conceptually feasible with AF-P lenses. |
| **E22** | **Deeper continuous-shooting buffer** (#10) | 🟧 | Buffer subsystem present (`ImageBufferService`, `Is_State_GetBuffer`); depth gate is a numeric constant, so raising it is code-doable. **But** real gain needs DRAM headroom beyond ~6-RAW/~100-JPEG (doubtful on this body), and overrunning RAM mid-burst → corrupt frames/lockup. No anchor → disassembly. |
| **E23** | **U1/U2-style custom shooting banks** (#21) | 🟧 | Needs settings-store code (save/recall banks) — a code-add, no flag. |
| **E24** | **Remove "release without lens" interlock** (#23) | 🟧 | Code-doable interlock flag but un-anchored → disassembly to find the release gate. |
| **E25** | **Non-CPU lens data entry** (#22) | 🟧 | No NonCPU/LensData strings → absent (higher-model feature) → code-add (menu + metering path for manual/adapted lenses). |
| **E26** | **Exposure-delay / EFCS / mirror-up** (#27) | 🟧–🟥 | No exp-delay/mirror-up strings → absent; exposure-delay is a shutter-timing code-add, EFCS is hardware/timing-gated. |

## F. Live-view & display overlays — the OSD render-hook family

> **Shared prerequisite (the real first milestone):** an on-screen-draw (OSD) API + a safe hook into the
> live-view / movie render loop. Every item in this group depends on it, so mapping it once unlocks the
> whole class — the highest-leverage next task.
>
> **Subsystem mapped (2026-12-16):** the overlay path is the `Display` driver + `GuiApplication` + `Graphic`
> services (service registry @0x912D06D7 / 0x912D0951 / 0x912D09BF), compositing over the
> `CImageCalcMainLv` / `CMipuMainLv` LiveView pixel pipeline (@0x912885F5 / 0x9128838A). The service-name
> and class strings carry *no* static reference (base+offset addressing), so the render loop must be reached
> through the decompiler, not grep. **The Ghidra decompiler/xref foundation is now operational** (2026-12-16,
> [work/ghidra/RE_RECIPE.md](work/ghidra/RE_RECIPE.md)) — the next concrete step is to decompile the
> `MovieRecord`/`Capture` application services and the `CImageCalcMainLv` path to find where overlays are
> composited, i.e. the hook point.

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E27** | **Overheat warning** (W1) | 🟧 | **Sensing half SOLVED (2026-12-16, Ghidra).** The temperature getter is `FUN_9020a5e6(&buf)` → `buf[0]` = sensor-zone °C (reads raw via `FUN_9004ae1c(ch,&raw)`, decodes `(raw<<17>>16)>>9`; gate `FUN_901ba41a(0x420)`). So reading temp for a threshold warning is a solved primitive (see [work/ghidra/RE_RECIPE.md](work/ghidra/RE_RECIPE.md)). Remaining = the OSD draw (§F render-hook) + a poll point. Best-grounded item in this group. |
| **E28** | **Recording-stability warning** (W2) | 🟧 | Read card/buffer health during high-bitrate video — synergistic with the #2 bitrate mods (warn before a slow card drops frames). Metric queryable (`ImageBufferService`, `Is_State_GetBuffer`, `buffer error`). Path: poll buffer fill → warn → OSD. *Not* a shake/VR warning (no IBIS, no shake-detect). |
| **E29** | **Focus peaking** | 🟧 | No codepath (no peaking strings) → new edge-detect overlay hooked into the LV render loop. |
| **E30** | **Highlight-clip / zebra overlay** ("clip peeking") | 🟧 | No codepath → new luma-threshold overlay in the LV render loop. |
| **E31** | **Live-view histogram** | 🟧 | No live-histogram codepath (only XMP metadata strings); D3400 shows a histogram only in playback. Compute luma/RGB distribution → draw overlay. Useful exposure aid; cheap once the hook exists. |
| **E32** | **Clean HDMI** (strip overlays, hold resolution) | 🟧 | `eDSID_SetupMenu_HDMIControl` menu confirmed (CEC). Suppress OSD on the HDMI output path — overlay/output-mode code, still bounded by the HDMI hardware (no 10-bit/clean 4:2:2 feed). |
| **E33** | **Video date-stamp / custom aspect-ratio overlay** (as Wonder Lantern on the Z30) | 🟧 | Same LV-overlay + encoder-metadata code; the Z30 is mirrorless, so it's a concept to re-implement, not a port. |

## G. Audio

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E34** | **Manual audio record level** (#2a) | 🟧 | Audio *output/playback* volume is controllable (`SetAudioOutPutLineVolume`, `InitOutputLevel`), but **no mic-input / record-gain path** (`InputLevel`/`MicGain`/`RecLevel` absent) — recording is auto-gain only. Manual level = code-add with uncertain ADC-gain control, and the body has only a built-in mic (no jack) → limited payoff. |

## H. Video pipeline & file format

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E35** | **Lossless / uncompressed 12-bit NEF** | 🟧 | A format-table unlock **if** the write codepath exists (some siblings only ever shipped 12-bit compressed, so it may be absent). Not 14-bit (that's hardware, §H-impossible). |
| **E36** | **In-camera RAW develop / modern NR-HDR merge** | 🟧–🟥 | Heavy new image-pipeline code; light versions *might* be scriptable, most not. |
| **E37** | **USB webcam / UVC mode** | 🟧–🟥 | USB block is PTP/MTP; a UVC isochronous device may exceed the controller/firmware. **Prefer the host-side route** (Nikon Webcam Utility / gphoto2 / digiCamControl) — zero brick risk. |
| **E38** | **10-bit video** | 🟥 | Video path is 8-bit 4:2:0 H.264 baked into the EXPEED-4 encoder; no 10-bit ISP→encoder pipeline, HDMI isn't a clean 10-bit feed. |
| **E39** | **4K / UHD video** | 🟥 | EXPEED 4 in this body tops out at 1080p; ISP/encoder throughput isn't there. |
| **E40** | **H.265/HEVC or AV1 recording** | 🟥 | Encoder is H.264-only 8-bit silicon. |
| **E41** | **N-Log / flat log profile** | 🟥 | Needs 10-bit + log processing that don't exist here. |
| **E42** | **Remove crop at higher frame rates** (owner idea) | 🟥 | Firmware-checked: no crop rectangle or readout-region selector; 1080 modes already use full DX width via fixed readout, no selectable crop to remove. |
| **E43** | **Full-sensor / open-gate readout** (owner idea) | 🟥 | Firmware-checked: would need reading+encoding far beyond 1080p; encoder is 1080-max, no readout-mode/binning control. Hardware-gated. |

## I. Menu & UI

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E44** | **Menu restructure: defaults / visibility / order** (#35) | 🟧 | Hide/reorder/rename, change defaults — menu-definition table edits, code-doable *only if* that table's format is RE'd (resource/enum-driven, no anchor). Easy to soft-lock the UI if wrong. Light-touch cleanup, not a Z redesign. |
| **E45** | **Menu animation / redraw delay** (#36) | 🟧 | Code-doable if a timing const controls it (un-anchored → disassembly); minor "feels snappier" value. |
| **E46** | **Cosmetic restyle** (icons / fonts / colours) | 🟧 | Edit embedded PNG resources + layout tables. Bounded by the fixed low-res non-touch LCD and EXPEED-4 render engine — restyling existing widgets, not replacing them. |
| **E47** | **True Z-series UI** (modern layout, animations, touch, info displays) | 🟥 | Different code for different hardware (higher-res touchscreen, newer GPU, more RAM). Can't be ported; recreating its feel = ground-up RTOS UI rewrite, Magic-Lantern-scale+. |
| **E48** | **Menu/battery gains via code "optimization"** | 🟥 | Hand-patching ARM across a huge RTOS for marginal gains; already responsive, ~1200 shots. No clear target, enormous effort, extreme brick risk, tiny payoff. (The only real wins are the timeout trims in mods.md #29.) |

## J. Power & connectivity

| E# | Feature (ref) | Risk | Why / what it takes |
|----|---------------|------|---------------------|
| **E49** | **SnapBridge / Bluetooth behaviour tweaks** | 🟨 | It's firmware; protocol/timeout tweaks are plausible. Full Wi-Fi is 🟥 (no Wi-Fi radio). |
| **E50** | **Lens-correction / newer-lens profile additions** | 🟨 | Profile-table data additions, if the format is understood. |
| **E51** | **Third-party battery (EN-EL14 clone) acceptance** (#32) | 🟧 | Battery-auth gate is code-doable (un-anchored → disassembly). Real want, but **safety/legal caveat** — only with quality cells. |
| **E52** | **USB-PD charging / bigger battery support** | 🟧 | Power-management firmware + possibly hardware-gated. |
| **E53** | **Scripting runtime** (Magic-Lantern-style) | 🟥 (effort) | The "do anything" dream; realistically years of community RE on this platform. |

## K. Sensor / hardware-gated — reference (not pursuable by firmware)

These are fixed by silicon. Listed so they're explicitly ruled out, not re-investigated.

| E# | Feature (ref) | Risk | Why |
|----|---------------|------|-----|
| **E54** | **14-bit RAW** | 🟥 | Sensor ADC/readout is 12-bit (an FX/higher-DX trait); no bit-depth anchors. |
| **E55** | **Dual base ISO** (borrow from shared-sensor body) | 🟥 | Dual base ISO = dual conversion-gain sensor hardware; no dual-gain machinery in firmware, this 24MP DX sensor is single-gain. Firmware can't add a gain circuit the sensor lacks. |
| **E56** | **Force more *real* dynamic range** | 🟥 | Fixed by full-well + read-noise + ADC. Only firmware-adjacent angle (14-bit) is itself hardware-gated (E54). *Apparent* DR = ADL (E7). |
| **E57** | **"Cleaner" ISO** (real sensor improvement) | 🟥 | Read noise/full-well/ADC are fixed. The only lever is NR tuning (E1), which changes look, not signal. |
| **E58** | **True FX / hardware-tied features** (full-frame FoV, FX frame rates, 153-pt AF, higher-end metering sensor) | 🟥 | Cannot be ported to a DX body. |
| **E59** | **AI subject/eye-detect AF, auto-ISO scene AI** | 🟥 | No NPU / AF-processor capability (same root as E15). |
| **E60** | **Virtual-horizon / electronic level** | 🟥 | No horizon/gyro/accel strings → no sensor path on this body. |
| **E61** | **Anti-flicker shooting** | 🟥 | No flicker strings → absent (higher-body feature). |
| **E62** | **Electronic / silent shutter** | 🟥 | No elec-shutter strings → mechanical-only hardware. |

> **Also checked, already present (no mod needed):** "HDR Painting" (a creative effect in EFFECTS mode, not
> exposure-HDR); face detection (`SisFaceDetectService`, used in Auto/LV AF); playback histogram.
> **Fn-button reassignment** has no custom-control strings (resource-driven, no clean anchor) — a 🟧 code
> task with little payoff, not separately numbered.

## Status & "if you pursue any of these"

1. **✅ DONE — flashing is proven.** The #2 bitrate mod flashed and ran on a real D3400 (2026-12-16,
   [NOTES.md](NOTES.md) §16, measured 54 Mbps). Code-adds are no longer gated on "will the camera accept a
   modified image" — only on writing correct code.
2. **RE foundation: OPERATIONAL** ([work/ghidra/RE_RECIPE.md](work/ghidra/RE_RECIPE.md), 2026-12-16).
   Ghidra 11.4.3 pinned to JDK 21 runs headless xref + decompile against the analyzed `b1480` project
   (22,640 functions, base 0x90000000, Thumb-2). This is what the string/table grep could not do. First
   result: W1's temperature primitive (`FUN_9020a5e6`) located and decoded. **Coverage caveat:** default
   analysis resolves direct string/global refs but not base+offset/table accesses — reaching the bitrate
   table, NR config, and menu enums needs aggressive re-analysis or finding the accessor another way, then
   decompiling it.
3. **Locatability triage — DONE (2026-12-17, [work/ghidra/LOCATABILITY_MAP.md](work/ghidra/LOCATABILITY_MAP.md)).**
   A full pass settled what the static foundation can reach. **T1 (buildable now, data/constant edit — the
   proven bitrate class):** E2, E6, E18, E22, E51 (clamp constants via value-signature), E35/E50 (format/
   profile tables), and E1 once the NR strength table is value-sig'd. **T2 (reporter-anchored CFG):** NR
   storage located (CFG+0x38C); the full settings→CFG offset map is extracted from `FUN_90085304`.
   **T3 (statically WALLED):** the entire §F OSD/overlay family and every menu-enum unlock (E3–E5, E9 ranges,
   E10, E14, E16/E17, E23–E26, E44–E46). The menu/OSD label tables are base+index with no findable base —
   proven four ways (0 xref, 0 pointer, 0 MOVW/MOVT, 0 literal). **T3 needs dynamic analysis** (full-system
   EXPEED-4 emulation to trace live memory accesses); static grep/Ghidra/Unicorn cannot crack it.
   So: harvest the T1 constants next; the big §F/menu block is blocked until a system emulator exists.
4. **Spare/sacrificial body, always**, for anything in this file. No recovery mode exists.
5. **Prefer host-side solutions** where they exist (webcam via Nikon's Webcam Utility, tethered capture via
   gphoto2/digiCamControl) — the capability with **zero** brick risk.
