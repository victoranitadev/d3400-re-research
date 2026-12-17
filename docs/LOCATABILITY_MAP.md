# D3400 v1.13 — master locatability map (what the static foundation can reach)

Date: 2026-12-17. Companion to [RE_RECIPE.md](RE_RECIPE.md), [../../experimentalmods.md](../../experimentalmods.md).
Purpose: the one-time triage so forward mod work is "pick a T1/T2 item and build it," not "re-discover the wall."

## The method tiers (how a mod's lever is reached)

| Tier | Lever | Reachable? | Proven by |
|------|-------|-----------|-----------|
| **T1** | **Greppable data table / value-signature** — engine parameters stored as a table you can find by its known byte values, then edit as *data* | ✅ **YES, proven** | #2 bitrate table @0x90335B00 — found by value, flashed, measured 54 Mbps on real hardware |
| **T2** | **Reporter-anchored CFG byte** — a setting stored in the live config struct, located because a debug/label *reporter* function reads it with a direct string ref | ✅ **YES, for the few with reporters** | NR: `FUN_90144174` → `CFG+0x38C`. CFG base `*DAT_901aee74`=0x10153150, emulation-validated |
| **T3** | **Base+offset / resource / ID-driven** — menu option tables, enum/clamp tables, the OSD render loop, service dispatch. The anchor exists but nothing references it by a static address | ❌ **NO (statically)** — needs **dynamic analysis** | See "the wall," below |

## The wall (why most menu/OSD mods are T3) — proven four ways

The shooting-menu label table (`WHITE BALANCE` 0x90F6B900, `PICTURE CTRL` 0x90F6B948, `SHARPENING`,
`CLARITY`, `CONTRAST`, `BRIGHTNESS`, `SATURATION`, `NOISE REDUC.` …) is reached by a computed
base+index load whose base is **not stored anywhere findable in b1480**:

1. **Code xref (Ghidra, aggressive):** 0 references to each label.
2. **Absolute-pointer scan (module-wide):** 0 occurrences of each label's VA as a 4-byte LE pointer.
3. **Thumb-2 MOVW/MOVT scan** for any loader producing an address in 0x90F6B000–0x90F6C000: **0 hits.**
4. **Literal-pool / any-pointer-into-region scan:** 1 stray hit (0x9137835C→0x90F6B984), not a label table.

Same result for the service/class registry (`Display`, `GuiApplication`, `CImageCalcMainLv`, …) and the
Kelvin class typeinfo (`CWhiteBalanceColorTemp` 0x9128881E): 0 static refs. The menu/OSD systems are
resource/ID-driven; the string table base is set up from data the static tools don't resolve (likely a
resource blob or cross-module init). **Conclusion: the T3 majority cannot be located by any static method
available here.** Cracking them needs **dynamic analysis** — running the firmware and
watching which addresses the menu/OSD code actually touches at runtime.

**UPDATE (2026-12-17) — the wall has been partly breached; see [MENU_RE_PROGRESS.md](MENU_RE_PROGRESS.md).**
A validated **memory-access tracer** (`emu_trace.py`) now resolves base+offset addresses at runtime for any
function that self-resolves its globals (proven on the NR reader → CFG+0x38C). Using it we located the
**property-accessor descriptor table @0x9134E920** (NR = record 8, getter = `FUN_90144174`). That table has
no static anchor, so its live base is **boot-established**. Net effect: the T3 blocker has **narrowed** from
"need a full QEMU-class system emulator" to "**resolve one boot-established base pointer**" (via boot/reset
copy-routine RE, or partial-boot emulation) — then the tracer takes over. Not yet done; paused by choice.

## CFG settings-struct storage map (from `FUN_90085304`, the generic settings applier)

`FUN_90085304` walks a descriptor array `puVar15[N]` (= `*(settingsRoot+0x2c)`) and copies each saved
setting into the live CFG struct at `iVar4 = DAT_900855ec` (= CFG base 0x10153150). So **every persistent
setting's storage offset is known**; only the *label* per offset needs its reporter. Single-word settings:

| desc | CFG off | | desc | CFG off | | desc | CFG off |
|------|---------|--|------|---------|--|------|---------|
| 0x03 | +0x84 | | 0x22 | +0x330 | | 0x39 | **+0x38C = Hi-ISO NR (byte) / +0x38D long-exp NR** |
| 0x04 | +0x88 | | 0x23 | +0x334 | | 0x3a | +0x390 |
| 0x12 | +0x1F4 | | 0x24 | +0x338 | | 0x3b | +0x394 |
| 0x13 | +0x1F8 | | 0x25 | +0x33C | | 0x3c | +0x398 |
| 0x14 | +0x1FC | | 0x26 | +0x340 | | 0x3d | +0x39C |
| 0x15 | +0x200 | | 0x27 | +0x344 | | 0x3e | +0x3A0 |
| 0x16 | +0x208 | | 0x28 | +0x348 | | 0x3f | +0x3A4 |
| 0x17 | +0x20C | | 0x29 | +0x34C | | 0x40 | +0x3A8 |
| 0x18 | +0x210 | | 0x2a | +0x350 | | 0x41 | +0x3AC |
| 0x19 | +0x214 | | 0x2b | +0x354 | | 0x45 | +0x3B8 |
| 0x1a | +0x218 | | 0x2c | +0x358 | | 0x46 | +0x3BC |
| 0x1f | +0x324 | | 0x2d | +0x35C | | 0x47 | +0x3C0 |
| 0x20 | +0x328 | | 0x2e–0x38 | +0x360…+0x388 (step 4) | | 0x48–0x56 | +0x3C4…+0x3FC (step 4) |
| 0x21 | +0x32C | | | | | 0x50 | +0x3E4, 0x3e4 also read by the NR reporter's `CFG+0x3e4==1` gate |

Multi-field blocks (structured settings — the high-value targets for "finer ranges"):
- **desc 0x11 → CFG +0x16C … +0x1DC** (~0x74 bytes, ~29 words): **Picture Control param block** (sharpening/
  contrast/brightness/saturation/hue + per-profile), plus spills to globals `DAT_90085b98/9c/a0/a4`. → **E9.**
- **desc 0x1c → CFG +0x264 … +0x308** (3 interleaved rows of ~11 words): large **AE / metering / exposure**
  block (the `bVar1` path also back-patches it). → candidate for **E6/E16/E17** storage.
- **desc 0x1e → `DAT_90085ba8` globals + `FUN_9008d3fe(dst,src,0x101/0x438)`**: loads tone/gamma **curves**
  (0x101- and 0x438-entry) — image-rendering curves. → candidate for **E7 ADL / E36 develop** data.
- **desc 0x05–0x10 → +0x8C…+0x168** (4 words each): twelve 4-word setting blocks (WB fine-tune grid, flash,
  bracketing-style groups — unlabeled; each needs its reporter to name).
- **desc 0x72–0x76 → `DAT_900862ac/b0/b8/66c8/66d0` globals**, gated by `bVar2` ("sensor/AF present"):
  five parallel AF/metering-sensor-zone blocks. → **E12–E17** sensor side (hardware-bound).

To **label** any offset: find its reporter (a fn that reads `CFG+off` and passes a label string to
`FUN_90309c54`/printf), decompile, read the label — the NR method. Reporters exist only for some settings.

## Per-mod triage (E1–E62)

**READY NOW — patch candidate spec'd (build/emulate next):**
- **E1** Hi-ISO NR strength — **engine lever LOCATED 2026-12-17.** Three ISP-programming sites
  (0x901503BC/0x90150516/0x90152F78) load `CFG+0x38C` and feed it to the ISP param-setter `FUN_901531d8`.
  **No firmware strength curve-table exists** (strength is computed in the ISP from the level number), so the
  lever is these `ldr.w` loads. Clean 4-for-4 `mov.w rX,#3` patch spec'd in
  [E1_PATCH_SPEC.md](E1_PATCH_SPEC.md) with caveats (forces always-HIGH; verify long-exp byte in emulation).
  This is the only experimental mod besides the built bitrate that reaches ready-to-change.

**RETRACTED from "buildable now" (2026-12-17 — anchors proven walled this turn):**
- **E2, E6, E18, E22, E51** — earlier hoped to be value-signature constants, but their string/service anchors
  (`Is_State_GetBuffer`, `ImageBufferService`, `buffer error`, `Exposure compensation`, `Flash mode`,
  `KrComBattery*`) all return **0 xrefs** (base+offset), and the limits are small ints with no distinctive
  signature to grep. They are effectively **T3 — need dynamic analysis** (see T3_DYNAMIC_SCOPING.md), not a
  quick constant edit. Do not promise these as near-term.
- **E35** lossless NEF / **E50** lens profiles — still *possible* T1 IF a greppable format/profile table
  exists, but unverified; no anchor confirmed. Treat as "investigate," not "ready."

**T2 — locatable via a reporter (storage known or one decompile away):**
- NR (E1 storage) — done. Any setting whose menu shows a text value label has a reporter to anchor it.

**T3 — statically WALLED; need dynamic analysis (full-system emulation) before they're buildable:**
- **All of §F** (E27 overheat *draw*, E28 stability *draw*, E29 peaking, E30 zebra, E31 histogram, E32 clean
  HDMI, E33 stamp) — all gated on the OSD render hook, which is T3. *(E27 **sensing** is solved —
  `FUN_9020a5e6`; only the draw is walled.)*
- **Menu-option / enum unlocks:** E3 ISO step stride, E4/E5 ISO Lo/Hi expose, E9 PC finer ranges (block
  located, but the *option range* is menu-table), E10 Kelvin picker (UI), E14 AF-area menu, E16/E17 metering
  modes, E23 custom banks, E24 lens interlock, E25 non-CPU lens, E26 exp-delay, E44–E46 menu restyle.
  All need the menu-definition table, which is T3.
- **New-code features** (not a lever at all — need an injected code framework): E7 ADL engine, E11 custom WB
  tables, E19 intervalometer, E20 bracketing, E21 focus stacking, E34 mic gain, E36 RAW develop, E53 scripting.

**Hardware-gated (not firmware-addressable — final, no further RE):** E8(real), E12/E13 algorithmic ceilings,
E15 subject AF, E37–E43 video silicon, E47/E48 UI rewrite, E49 Wi-Fi, E52 USB-PD, E54–E62.

## Recommendation for "enable as many as possible" (revised 2026-12-17)

The honest tally after driving every candidate to ground:
1. **Built & flashed:** bitrate (#2).
2. **Ready to change now:** **E1** — patch candidate spec'd ([E1_PATCH_SPEC.md](E1_PATCH_SPEC.md)); next step
   is build-a-copy + emulate + decide the always-HIGH tradeoff. The only one.
3. **Everything else is gated on dynamic analysis.** The un-anchored constants (E2/E6/E18/E22/E51) and the
   whole menu-enum + §F OSD/overlay block all sit behind the runtime-resolved resource/menu system. Static
   grep/Ghidra/Unicorn cannot reach them (proven four ways). The path is **Option 1: static resource-table
   tracing** (proportionate, reuses the foundation) → fallback **Option 2: partial full-system emulation**
   for the OSD render hook. Full plan in [T3_DYNAMIC_SCOPING.md](T3_DYNAMIC_SCOPING.md).

**So "ready to start changing one by one" = E1 now; the rest need the resource-tracing/emulator investment
first.** There is no large set of quick static wins waiting — that was the hope; the evidence says otherwise.
