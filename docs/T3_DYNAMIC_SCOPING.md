# T3 block — what it takes to make the walled mods buildable (dynamic analysis)

Date: 2026-12-17. The large majority of the experimental list (the entire §F OSD/overlay family + every
menu-enum unlock + the un-anchored constants E2/E6/E18/E22/E51) cannot be located by any static method here
(proven four ways in [LOCATABILITY_MAP.md](LOCATABILITY_MAP.md)). This scopes the three ways out, honestly.

## Why these need something new
The menu/OSD/resource system resolves addresses at **runtime** from resource IDs + a base that's computed,
never stored as a findable pointer. To see where a label or an overlay is drawn, you must watch the code
**execute** and record the addresses it computes. The function-level Unicorn harness (`emu_func.py`) can't:
it runs one function against zeroed RAM, so the resource/menu init never happens and the computed bases are 0.

## Option ladder (cheapest → most definitive)

### Option 1 — Static resource-table tracing in Ghidra (proportionate; ~1–3 weeks; uncertain)
Follow the init chain that populates the menu/resource system, not the labels themselves. Concretely:
- Find the **resource manager**: the function that takes a resource/string ID and returns an address. It will
  read a descriptor table (id → section + offset) and add a section base. Locate it by decompiling callers of
  the few functions that DO touch the 0x90F6Bxxx region indirectly, and by looking for the id→offset table in
  data near 0x9137835C (the one stray pointer into the label region found in the scan).
- Once the resource manager + descriptor-table format are understood, every menu label/enum is addressable by
  ID → the menu-definition table becomes walkable statically after all.
- **Risk:** the base may come from a cross-module (a1480) or boot-resource blob the decryption didn't expose;
  if so, Option 1 stalls and you fall to Option 2.
- **Best first step** — it reuses the working Ghidra foundation and needs no new infrastructure.

### Option 2 — Partial re-hosting / full-system emulation (definitive; ~1–3 months; hard)
Boot the firmware far enough to run the menu/OSD code under an emulator and log memory accesses.
- **Core:** QEMU (or Unicorn + a bigger harness) with the K8-decrypted modules loaded at their VAs
  (b1480 @0x90000000, a1480, etc.), the ARM core configured, and a **peripheral-stub layer** answering the
  SoC's interrupt controller, timers, memory controller, and the custom ISP/MIPU/display/sensor/card blocks
  with plausible values so the RTOS boots past init.
- **No public EXPEED-4 QEMU machine exists** — the SoC (Fujitsu Milbeaut-derived, Nikon-custom) must be
  modelled peripheral-by-peripheral from the firmware's own MMIO accesses. This is the bulk of the effort.
- **Payoff:** once menu/LV code runs, instrument it to dump the menu-table base, the OSD draw calls, and the
  framebuffer address → the §F render hook and every menu-enum location fall out at once. This single
  investment unlocks the largest block.
- **Partial variant:** you don't need a *perfect* boot — just enough to reach the menu-render and LV-render
  tasks. Stub aggressively; accept crashes after the data you need is logged.

### Option 3 — On-camera dynamic logging (NOT advised here)
Flash a tiny logging stub that dumps the menu base / draw addresses at runtime over USB/card. **Chicken-and-
egg:** injecting a stub into the LV/OSD path needs the very hook we're trying to find, and it runs on the
only body with no recovery mode. Brick risk with little edge over Option 2. Skip unless a spare body exists
and Option 1/2 both stall.

## Recommendation
Do **Option 1 first** (static resource-table tracing) — it's proportionate, uses the existing foundation, and
if it cracks the resource manager it unlocks the menu-enum mods *and* gives the OSD code a static handle
without building an emulator. Treat **Option 2 as the fallback** for the OSD render hook specifically, since
drawing is the part most likely to stay runtime-only. Option 3 is off the table unless a sacrificial body is
in hand.

## What this unblocks (once either option lands)
§F: E27 overheat draw (sensing already solved), E28 stability, E29 peaking, E30 zebra, E31 histogram, E32
clean HDMI, E33 stamp. Menu-enum: E3 ISO step, E4/E5 ISO Lo/Hi, E9 PC ranges, E10 Kelvin UI, E14 AF-area,
E16/E17 metering, E23 banks, E24 lens interlock, E25 non-CPU lens, E26 exp-delay, E44–E46 menu edits.
Un-anchored constants E2/E6/E18/E22/E51 also become findable once their menu/handler code is reachable.
