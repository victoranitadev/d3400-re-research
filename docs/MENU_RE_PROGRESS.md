# Cracking the menu/resource system — dynamic analysis progress

Goal: make menu-level mods possible (selectable option lists, split toggles, new menu items) —
not just fixed single-value ROM swaps. This is the T3 wall from `LOCATABILITY_MAP.md`: the menu /
property system is reached via **runtime base-register + offset** (resource/ID-driven), so it has no
static xrefs, no absolute-pointer words, no MOVW/MOVT immediates, no literal-pool table. The way through
is **dynamic**: run the code in a CPU emulator and watch which addresses it resolves at runtime.

## 1. Tool built — memory-access tracer (`work/ghidra/emu_trace.py`) ✅ VALIDATED

Unicorn-based. Maps b1480 as ROM @0x90000000 + an 8 MiB RAM window (0x10000000, CFG lives at 0x10153150)
+ stack + lazily-mapped peripheral pages, runs a target function, and on **every memory read/write**
disassembles the accessing instruction, extracts the **base-register value** (= the table/struct base the
code computed at runtime), and flags far-ROM reads as candidate rodata tables. Read-only on the module;
pure in-process; never touches the camera.

Validated two ways:
- **Synthetic self-test** (`--selftest`, keystone-built known-answer stub): correctly reported a
  `ldr [r1,#0x38c]` as a read at `[0x101534DC]` with `base=0x10153150`. PASS.
- **Real firmware**: traced `FUN_90144174` (the NR reader) cold — it resolved the CFG pointer *itself*
  from its own global (nothing seeded) and reported reads at `[0x101534DC]` = CFG+0x38C (Hi-ISO NR level)
  and `[0x101534DD]` = CFG+0x38D (long-exp NR) — **exactly the two known NR bytes**, plus CFG+0xA / +0x17B
  / +0x3E4 in the same path. The tracer resolves base+offset chains on cold real code. Trustworthy.

Usage: `python -I emu_trace.py <module.bin> <va_hex> <thumb:0|1> [r0 r1 r2 r3]`  — or `--selftest`.

## 2. First crack — the PROPERTY-ACCESSOR descriptor table @ 0x9134E920 ✅ FOUND

`FUN_90144174` (the proven CFG+0x38C NR reader) has **0 direct callers** — it is dispatched via a
function-pointer table. Its thumb pointer `0x90144175` occurs exactly once in the whole image, as a word
at **0x9134E9A4**, inside a descriptor table:

- **Table:** ~0x9134E920 … 0x9134EA70, **16-byte records**, ≈21 entries. Record layout observed:
  `{ ptrA (code*), ptrB (code*), word(type/flags), word(param) }`.
- **NR = record index 8** @ 0x9134E9A0: `{ 0x90147637, 0x90144174, type=1, param=0 }`. The **getter slot
  (ptrB) = FUN_90144174** — our verified NR reader. Most other records' ptrB point to a tight generic
  cluster (~0x90147Axx); NR's is the dedicated reader, i.e. NR is a "special" property with custom accessors.
- ptrA entries sit in a dense cluster (~0x9014754x–0x901477xx, some only 4 B apart → thunks); not yet
  pinned as the setter — do not assume. Needs a trace to confirm roles.

This is the resource layer static RE could not see: pure data, pointers consumed by a generic dispatcher.

## 3. Confirmed: the dispatcher reaches the table by runtime base+offset (the real wall)

Searched the whole image: **0 word-aligned references** to the table base (or NR record), and **0 MOVW/MOVT
pairs** in the code range that build any address in the table region. So the dispatcher does
`rec = (base_reg + k)` where `base_reg` is loaded through a runtime pointer chain — invisible statically,
resolvable only by the tracer. This is exactly why the tool was built.

## 4. Next iteration (open leads, in order)

1. **Find & trace the dispatcher** to resolve the table base dynamically and confirm the chain
   `index 8 → record → ptrB == FUN_90144174`. Approaches: (a) trace candidate menu/property functions and
   watch for a far-ROM read landing in 0x9134E920–0x9134EA70 (the tracer flags these); (b) widen the
   MOVW/MOVT + ADR scan; (c) walk callers of the generic ptrB cluster.
2. **Find the MENU-ITEM table** that references property index 8 (or an NR property ID) and decode its
   **option-list encoding** — the list that currently offers only {On, Off}.
3. **Design the patch**: extend NR's option list to {Off, Low, Normal, High} (engine already accepts
   levels 0–4 at CFG+0x38C per `E1_PATCH_SPEC.md`), wire each option to its level value. Build + emulate +
   byte-verify as usual; flash on a spare body.

## 5. Dispatcher hunt (2026-12-17 cont.) — the table base is boot-established

Exhausted the static ways the table at 0x9134E920 could be anchored:
- **Word-literal to the base:** 0 (searched whole image; the one word landing near it, 0x9134EA2C @0x90A5C28C, is in a data region and points to a param slot — noise).
- **MOVW/MOVT** building any address in the table region: 0.
- **Reachable stride-16 (`lsl #4`) dispatchers** in the property module (0x90140000–0x90170000): 6 found, but they index **ISP coefficient tables** (0x903AD330, 0x903AC4C0 — dense color/tuning numerics loaded from pc-literals), **not** this descriptor table. Dead end.
- The 9 code-area words pointing into the 0x9134xxxx region are data words / function pointers in data, none a table-base load. (Note 0x91340000 + 0xE920 = 0x9134E920, but the 0x91340001 word @0x903F8F9C sits in a data region, not a literal pool.)

**Diagnosis (firm):** the property-accessor table is reached via a **runtime base pointer the boot process establishes** — most consistent with a **boot-time section copy into RAM** (so no code ever references the ROM address 0x9134E920 directly) or a resource-manager global initialized through a computed chain. Cold function emulation can't reach it, because the base lives in an uninitialized RAM global until boot runs.

**Defined next step (lighter of the two):** find the **boot section-loader** — the `{src, dst, size}` copy-descriptor table processed early in boot — and check whether a descriptor's src range covers 0x9134E920. If so, its `dst` is the live RAM base; the tracer then takes over from there. If no section copy covers it, the fallback is **partial-boot emulation** (run init far enough to populate the resource-manager global), the heavier QEMU-class tier from `T3_DYNAMIC_SCOPING.md`.

**Section-loader blind scan (tried, inconclusive):** scanned the whole image for `{src,dst,size}` triples (both orderings) whose src range covers 0x9134E920. 27 matches, all false positives (implausible sizes like 0x16E3600, nonsensical dst ranges) — the pattern isn't distinctive enough to pick the real descriptor blindly. A real section table must be found by **following the boot/reset copy routine** (disassemble the entry path and read the descriptor pointer it uses), not by scanning. That, or partial-boot emulation, is the heavy-tier work the remaining steps are gated behind.

**Separately, for the actual menu layer:** the menu-item → option-list table (what shows {On, Off} for NR) is still to be found; it likely references a property ID/index rather than the accessor table directly. Approach it after the live base is resolved, or by locating the menu-page build code via the same tracer once an entry point is in hand.

## 6. Boot-path attempt (2026-12-17) — confirms full-NR is gated on a partial-boot harness

Pushed toward resolving the live base three ways; all three converge on the same conclusion:
- **Dynamic cold sweep** (`sweep_table.py`): ran all 89 function prologues in 0x90140000–0x90160000 cold
  under the tracer, watching for any read into [0x9134E900,0x9134EA80). **0 hits.** Consumers need the
  RAM-global base already populated, so cold runs can't reach it — consistent with a RAM-resident base.
- **Reset-handler trace** (`watch_boot.py` from 0x903020EC, ARM): runs **12 instructions** then branches to
  pc=0 — the reset handler is a *staged* handler expecting boot-stage registers/stack, not a cold entry.
  Function-level Unicorn cannot cold-boot it (no vector/stack setup, peripherals, MMU, RTOS init).
- Earlier: no static anchor to the table at all.

**Conclusion (evidence-backed):** the full menu-selectable NR image is gated on a **partial-boot emulation
harness** — set initial CPU/boot state, stub the peripherals init touches, and follow the real init chain
until the property/menu resource globals populate; then the tracer resolves the live base and the rest
follows. This is a real multi-session engineering effort (the likely route the D3500 author took), not a
quick trace. Tools in place for it: `emu_trace.py` (tracer), `sweep_table.py`, `watch_boot.py`.

## 7. Option-list tables found — but the same wall (2026-12-17)

Hunting the movie time-limit surfaced **menu option-list tables** at 0x903113C8–0x903114D0, in a clean
`{duration_ms, enum_index}` format terminated by `0xFFFFFFFF`. Examples (timer/auto-off style option sets):
`{3,5,10,15,20,30 min}` @0x90311448; `{4s,6s,8s,10s,20s,30s,1m,5m,10m,30m}` @0x90311480; several `{2s…10min}`
lists. So **some menu enums ARE statically visible** by value-signature (unlike the property-accessor table).

**But the same wall:** searched for code literals pointing at any of these table starts → **0**. They are read
by runtime base+offset too. So I can SEE and edit the bytes, but I **cannot statically confirm which setting
each table drives** (several timers look alike), and the D3400 has no recovery mode — a blind edit to the
wrong table bricks. Per the project's hard safety rule, these are **not shippable without dynamic
confirmation** of ownership (same boot-base resolution as everything else).

**The movie time-limit constant itself is NOT in these tables** (they're selectable-duration option sets, not
the fixed movie cap); it lives in the movie-record state machine, unlocated.

## 8. Consolidated engineering verdict (2026-12-17)

The recurring wall has one root cause, now proven across three different table types (bitrate — the exception;
property accessors; option lists): **the entire D3400 menu/settings data layer is reached by runtime
base+offset with no static anchors.** Resolving any of them to *verify wiring before editing* needs the
firmware's boot init run in an emulator. Function-level Unicorn cannot (reset handler diverges in 12 insns);
full EXPEED-4 boot emulation (custom SoC peripherals + RTOS) is a large, uncertain project with no guarantee
of success on this undocumented silicon.

**Net, by mod class:**
- **Shippable value-edits (unique signature, verifiable):** movie bitrate (done, hw-confirmed). Bitrate is the
  clean case; most other constants lack a unique signature.
- **Engine-side bypass (no menu needed):** E1 NR→HIGH (built, emulation-verified) — forces strong NR via the
  ISP path, sidestepping the menu.
- **Menu-selectable / split-toggle / range mods** (full NR picker, ISO/EC/timer ranges, etc.): data is visible
  but ownership-unverifiable → **gated on boot-harness dynamic analysis** (heavy, uncertain).
- **OSD/overlay family:** gated on the render-hook + boot harness → same gate.
- **Code-adds** (intervalometer, bracketing, spot metering, K-picker UI, etc.): require substantial new
  firmware, not value-edits.

**Bottom line:** the tracer + table finds are real and reusable, but "make all experimental mods work" is not
achievable with function-level tooling — the decisive capability (boot-base resolution to verify menu wiring)
needs a boot emulator that may not be buildable here. Shipping blind edits is refused (brick risk, no
recovery). The safe, proven deliverables stand: the cumulative bitrate + E1 image.

## Status vs the "D3500 guy"
Their self-reported unlocks include "split long-exp/high-ISO NR" — exactly this. Method unpublished;
inferred "RAM behaviour + CPU emulator," which is the route now stood up here. The tracer + the property
table are the first concrete rungs; the menu-item/option layer is the remaining climb.
