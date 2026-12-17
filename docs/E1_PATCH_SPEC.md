# E1 (High-ISO NR strength) — patch-ready spec

Date: 2026-12-17. Status: **BUILT on a copy + EMULATION-VERIFIED. Not flashed (user flashes a spare body).**
Patched copy: `work/mods_e1/b1480_e1.bin` (12 bytes differ from the original; original untouched).

## VERIFICATION RESULTS (emulation, `scratchpad/e1_emu.py`)
Emulated the site-A NR-programming snippet and captured the value handed to the ISP setter `FUN_901531d8`:
- **Original**, seed `CFG+0x38C`=0x02 (NORM) → setter receives **r1=0x00000002** (config value flows through).
- **Patched**, same seed → setter receives **r1=0x00000003** (forced HIGH, config ignored). ✅ intended effect.
- Both runs execute **identically clean** through the snippet (the only fault is the harness not seeding a
  return after the tail call — not patch-induced). The patch adds no new fault.
- **Long-exp caveat now CONFIRMED (not hypothetical):** `FUN_901531d8(obj,value,desc)` writes the *full
  32-bit value* to an ISP register (`FUN_901ad7ac(value,handle)`, no masking). Seed test with long-exp set
  (`0x102`) showed the whole word passes through. So forcing the word to `0x3` sets level=HIGH **and clears
  the long-exp byte (0x38D)** — if long-exp NR shares that register word, this disables it while active.
- Also by construction: the in-place `mov.w rX,#3` **forces NR always-HIGH** — the menu Off/On no longer
  gates these sites (the config read is gone).

## CODE-CAVE VERSION (clean) — BUILT + EMULATION-VERIFIED 2026-12-17
Patched copy: `work/mods_e1/b1480_e1_cave.bin` (78 bytes differ; original untouched). Each site's `ldr.w`
is replaced by `b.w` to a per-site stub in the zero-padding cave at **0x902E4078** (in the 0x90 RX image):
```
ldr.w  rX,[r0,#0x38c]      ; load NR word
tst.w  rX,#0xff            ; level byte (low 8 bits)
itt    ne                  ; if NR on (byte != 0):
bicne  rX,rX,#0xff         ;   clear level byte
orrne  rX,rX,#3            ;   set HIGH (3)
b.w    <return>            ; back to instr after the original ldr.w
```
Caves: site A 0x901503BC→0x902E4078 (r5, ret 0x901503C0); site B 0x90150516→0x902E4090 (r6, ret 0x9015051A);
site C 0x90152F78→0x902E40A8 (r5, ret 0x90152F7C). **Emulation (site A, `e1_emu.py`) proved the logic:**
seed 0x0→setter 0x0 (Off respected), 0x2→0x3 (boosted), **0x102→0x103 (long-exp byte preserved)**. Sites
B/C are byte-identical stubs (verified by re-disassembly). This version respects Off AND keeps long-exp — the
daily-use build.

**RESIDUAL RISK (the one thing emulation cannot verify):** the cave at 0x902E4078 sits in the rodata portion
of the 0x90 image. The harness maps the whole module executable, so it can't confirm the real EXPEED MMU
marks that page executable. Code is interleaved with data across the whole 0x90 image (functions up to
0x90363FCC), which strongly implies a coarse RX mapping — but if that page is NX on hardware, the `b.w` into
it faults. **Verify on a spare body.** Fallback if it faults: the in-place always-HIGH patch below
(cave-free, in known-executable .text, but with the Off/long-exp tradeoffs).

## Recommendation from verification
- **As an experiment to SEE stronger NR:** the current 3-site patch is valid and verified — build the
  cumulative image (bundle with bitrate) and flash on a spare body to observe the effect.
- **For daily use (respect Off, preserve long-exp):** needs a **code-cave** patch (redirect the `ldr.w`,
  do `ldr r5,[r0,#0x38c]; (if r5&0xff != 0) r5=(r5&~0xff)|3; <write back>`, return) — can't fit in the 4-byte
  in-place slot. That's the clean version; the in-place swap is the quick experiment.

This is the one experimental mod (besides the already-built bitrate) that reaches "ready to change."

## What the engine actually does (capstone-confirmed)

NR config lives in the CFG struct (`*DAT_901aee74` = 0x10153150): `CFG+0x38C` word packs the Hi-ISO NR
level byte (0=none,1=LOW,2=NORM,3=HIGH,4=extra) + long-exp NR byte (0x38D). Three near-identical **ISP/MIPU
parameter-programming** sites read that word and hand it straight to the ISP param-setter
`FUN_901531d8(ctx, paramID, value)` (paramID from the ID-lookup `FUN_901ad56e`, IDs 0xcf7/0xcf8/0xd2e/0xd30):

```
901503B8  add.w   r0, r4, #0xb8          ; r0 -> CFG region
901503BC  ldr.w   r5, [r0, #0x38c]       ; r5 = NR-level word   <-- PATCH POINT A
901503C4  ldr.w   r1, [r0, #0x37c]       ; r1 = companion param
...        bl      FUN_901531d8           ; program ISP param from the value
```

**Key consequence:** NR strength is computed *inside the ISP* from the level number handed to it — there is
**no firmware strength-curve table to edit** (unlike the bitrate table). The only firmware lever is the
*value* that reaches the setter. Since the stored level is NVRAM settings data (no code constant — see
`FUN_90085304`), the engine-side lever is these three `ldr.w` loads.

## The three sites (exact bytes)

| Site VA | .dec offset | current bytes | instruction |
|---------|------------|---------------|-------------|
| 0x901503BC | 0x21044E | `D0 F8 8C 53` | `ldr.w r5,[r0,#0x38c]` |
| 0x90150516 | 0x2105A8 | `D0 F8 8C 63` | `ldr.w r6,[r0,#0x38c]` |
| 0x90152F78 | 0x21300A | `D0 F8 8C 53` | `ldr.w r5,[r0,#0x38c]` |

(Three variants — almost certainly still-photo / live-view / movie NR programming. Confirm which during build.)

## Candidate patch (force Hi-ISO NR = HIGH)

Replace each `ldr.w` (4 bytes) with an immediate load of the same destination register (4 bytes, exact fit):

| Site | replace with | bytes |
|------|-------------|-------|
| 0x901503BC | `mov.w r5,#3` | `4F F0 03 05` |
| 0x90150516 | `mov.w r6,#3` | `4F F0 03 06` |
| 0x90152F78 | `mov.w r5,#3` | `4F F0 03 05` |

## CAVEATS — read before building (why this is a candidate, not a finished patch)

1. **Forces NR always-HIGH**, overriding the user's menu Off/On choice at these sites (the read is replaced
   by a constant). That may be undesirable UX. A proper "strength submenu" is a **T3 menu-table task**, not
   this engine patch.
2. **Writing the whole word = 3 zeroes the long-exp-NR byte (0x38D)** carried in the same word, so long-exp
   NR could be disabled at these sites. If the setter only uses the low byte this is moot — **verify in
   emulation** which bytes `FUN_901531d8` consumes before trusting it. A byte-only patch (keep the ldr, add a
   strb of the level) would need extra instruction space (not a clean in-place swap).
3. **Value 3 vs 4:** the reporter treats 4 as "extra/→LOW"; 3 is the documented HIGH. Start with 3.

## Build/verify plan (the "changing" steps, when authorized — build/emulate only, never flash here)

1. Copy `work/modules/b1480_113.bin` → a scratch copy; apply the 3-byte-triple patch at the module offsets
   (VA−0x90000000). (Or patch the `.dec` at the offsets above; keep both in sync.)
2. **Emulate** with `emu_func.py` from each site's enclosing entry, hooking the `bl FUN_901531d8` to log
   `(r1=paramID, r2/value)` — confirm the forced level reaches the setter and the site runs CLEAN.
3. Decide 1 vs 3 sites (maybe only the stills path is wanted) and whether the always-HIGH tradeoff is acceptable.
4. Only then rebuild the cumulative image (bundle with the bitrate mod per the one-image rule) and hand the
   image to the user to flash on a spare body. **Claude does not flash.**
