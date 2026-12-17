# D3400 RE foundation — working recipe (Ghidra headless xref + decompile)

**Status: OPERATIONAL (2026-12-16).** The decompiler/xref engine that was the long-standing blocker now
works headless. This supersedes the stale "Ghidra blocked / decompiler unavailable" notes (those were the
Ghidra-12.2-on-JDK-25 Felix crash; the fix is below).

## What makes it work
- **Ghidra 11.4.3** (`tools/ghidra_11.4.3_PUBLIC`), **pinned to JDK 21** via its
  `support/launch.properties` (`JAVA_HOME_OVERRIDE=C:/Program Files/Java/jdk-21`). This avoids the JDK-25
  Felix OSGi crash that blocks Ghidra 12.2 and `-postScript` on this PC. (JDK 17/21/25 are all installed;
  21 is the one to use.)
- The firmware is already auto-analyzed: project **`ghproj113`** (in the session scratchpad),
  program **`b1480_113.bin`** loaded flat at **base 0x90000000**, processor **ARM:LE:32:v7 (Thumb-2)**,
  **22,640 recovered functions**. VA space matches our `.dec` hunts exactly (b1480 = `.dec` minus the
  0xC0092 prefix), so string/table VAs from Python map straight onto Ghidra functions.
- **If the scratchpad project is cleared:** re-import with `tools/re-scripts/run_ghidra113.bat`
  (analyzeHeadless import + auto-analysis, ~a few minutes), then query as below.

## Query scripts (durable, in `tools/re-scripts/`)
- **`Xrefs.java`** — `args[0]=outfile`, rest = hex addresses. Lists the function containing each address and
  every reference to it (from-addr + containing function).
- **`Decompile.java`** — `args[0]=outfile`, rest = hex addresses. Decompiles the function containing each
  address to C.
- `ExportInfo.java` — bulk dump (functions.csv + strings.txt + memmap.txt).

## How to run a query (headless, no re-import, no re-analysis)
```
analyzeHeadless.bat <scratch>\ghproj113 b1480 -process -noanalysis ^
  -scriptPath <scratch>\ghidra_scripts -postScript Xrefs.java <out> <addr> [<addr>...]
```
Multiple `-postScript` may be chained in one run. Example runners saved in the scratchpad:
`run_xrefs.bat`, `run_w1.bat`, `run_tempget.bat`. (Call batch files by full path; the Bash shell won't `cd`
onto C:.)

## Coverage caveat (important)
Ghidra's default analysis resolves **direct** references (string/global loads via literal pools — e.g. the
temp format string → its caller was found) but **not** base+offset / table-indexed accesses. So data tables
like the bitrate table (0x90335B00) and the NR debug labels (0x901445C4) show **0 xrefs** even though code
uses them — their accessors compute the address at runtime. To reach those: either run **aggressive
re-analysis** (ARM aggressive instruction finder + decompiler-param-ID + scalar-operand references), or find
the accessor by other means and decompile it. Direct-reference features (sensor reads, printf sites) are
immediately reachable.

## First real result — W1 (overheat) temperature primitive LOCATED
- **`FUN_9020a5e6(ushort *out)`** — the temperature getter. Gates on `FUN_901ba41a(0x420)` (temp sensor
  present?). Reads raw via **`FUN_9004ae1c(channel, &raw)`** for channel **1 = SZ (sensor-zone)** and
  **0 = DG**. Decodes each: integer °C = `(short)((raw<<17>>16)>>9)` (sign-aware), fractional = `raw & 0xff`.
  Output layout: `out[0]=SZ °C`, `out[1]=SZ frac`, `out[2]=DG °C`, `out[3]=DG frac`.
- Used by the debug dumper `FUN_90189bb8` (formats `Temp SZ: %4d.%02d DG: %4d.%02d` @0x9018a018), itself
  called from `FUN_90189d16`.
- **For W1:** reading temperature is now solved — call `FUN_9020a5e6(&buf)`, compare `buf[0]` to a threshold.
  Remaining work = the OSD draw (the §F render-hook) + a poll point. The *sensing* half is done.

## Companion primitives seen nearby (for later)
- `FUN_9020a63e` — reads an AF-related pair (gate `FUN_901ba41a(0x41f)`).
- `FUN_9020a664` — reads an AF/metering block (gate 0x41e) into an 8+ short struct.
- `FUN_901ba41a(id)` — generic "is subsystem/sensor `id` available?" check (ids 0x41e/0x41f/0x420 seen).
- `FUN_9004ae1c(channel, &out)` — low-level sensor/ADC read.

## E1 (NR strength/split) — config fully located (2026-12-16, aggressive project)

Aggressive re-analysis (25,150 funcs, project `ghproj113agg`) resolved the NR references that default
analysis missed. The NR configuration is a RAM struct:
- **CFG base** = `*DAT_901aee74` = **0x10153150** (getter `FUN_901aee08` / `thunk_FUN_901aee08`).
- **CFG+0x38C (byte)** = High-ISO NR level: `0`=none, `1`=LOW, `2`=NORM, `3`=HIGH, `4`=extra.
- **CFG+0x38D (byte)** = Long-exposure NR on/off.
- Reader/reporter: `FUN_90144174` (maps level→`HI ISO,LOW/NORM/HIGH` + `LONG EXP.` strings).
- Settings applier: `FUN_90085304` — **generic, table-driven**: walks setting descriptors
  (`puVar15[0x39]` → writes `CFG+0x38C` from the stored value). Defaults zeroed by `FUN_90158686`.
- Other readers: `FUN_9002e7c6` (reads +0x38D; large multi-purpose image-setup fn), and word-loads of
  +0x38C at 0x901503bc / 0x90150516 / 0x90152f78 (unrecovered functions — candidate engine reads).

**Emulation gate validated:** `emu_func.py` ran `FUN_90144174` CLEAN (57 insns, no fault; read the CFG
fields). The rig will catch a bad patch before any flash.

**Why E1 is NOT safely patchable yet:** the NR level is **NVRAM settings data** applied by a generic loader
— there is no "On=2" code constant to change. The clean, safe build would be the **MIPU NR strength
parameter table** (indexed by level 0–4) — a *data* edit like the bitrate table — but that table isn't
located yet. The alternative (boost at an engine read site) sits inside large multi-purpose functions with
collateral risk. **Next step for a safe E1:** trace from a confirmed engine read of CFG+0x38C (e.g. the
0x90150xxx word-loads, if they use the 0x10153150 base) into the MIPU NR block to find the strength table,
then edit data (safe) rather than patch code. Do NOT flash a guessed code patch onto the only body.

## OSD render-hook (§F) — still not pinned after aggressive analysis
Service/class names (`Display` 0x912D06D7, `GuiApplication` 0x912D0951, `CImageCalcMainLv` 0x912885F5)
still show **0 xrefs** even in the aggressive project — they're reached by base+offset/registry, not direct
refs. Pinning the render loop needs following the MovieRecord/Capture dispatch by decompilation, not xref.

## Locatability method + the four-way wall (2026-12-17) → see LOCATABILITY_MAP.md
Systematic locating pass established what the static foundation can and cannot reach:
- **Reporter method (T2):** a setting is located when a fn reads `CFG+off` and passes a label to
  `FUN_90309c54`/printf (NR: `FUN_90144174`→+0x38C). `FUN_90085304` is the generic settings applier —
  it maps every descriptor index → CFG offset (full table in LOCATABILITY_MAP.md), so storage offsets are
  known; only labels need reporters. WB is NOT a clean CFG byte — `FUN_901d0b28` is a WB-name *parser*
  (string-compares AUTO/INCANDESCENT/PRESET0-6/UNDERWATER), handled via the ImageCalc WB class system.
- **The wall (T3):** the shooting-menu label table (0x90F6B900+) and the service/class registry are reached
  by base+index with a base not findable statically — proven by 0 code-xrefs, 0 absolute-pointer hits, 0
  Thumb-2 MOVW/MOVT loaders into 0x90F6B000-0x90F6C000, and no literal-pool table. Menu-enum and OSD-render
  mods are therefore blocked on **dynamic analysis** (full-system emulation), not any static technique here.
