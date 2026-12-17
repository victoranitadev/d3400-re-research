# Nikon D3400 firmware (v1.13) — reverse-engineering research

Research notes and original tooling from a personal project to understand and mod the firmware of a
**Nikon D3400** (EXPEED 4, firmware `C:1.13`), on the owner's own camera. This repository is the **write-up
and the tools** — it is **analysis, not firmware**.

> ### ⚖️ Legal — read first
> This repo contains **no Nikon code, no firmware images, no decryption keys, and no serial numbers.** Those
> are Nikon's copyrighted material and stay on the researcher's machine. The redistributable third-party
> build tool used here (`Nikon-Expeed-4-and-5-firmware-tool` by LuoStickmin, GPL-3.0) is **referenced, not
> bundled** — get it from its own repository. Everything here (prose docs, Python tools) is original work
> describing *facts* discovered about the firmware (offsets, structures, methodology).
>
> ### ⚠️ Safety — read second
> The D3400 has **no firmware-recovery mode.** A bad edit or a failed write can **permanently brick** the
> body (mainboard replacement). Flash modified firmware only on a **spare/sacrificial body**, at the owner's
> own risk. Nothing here is endorsed by Nikon.

---

## TL;DR — what this project established

![Modding pipeline, proven on hardware](assets/pipeline.svg)

**Solved and hardware-confirmed:**
- Decrypt → analyze → **repack bit-exact** → re-seal (CRC-16 + K8 keyed-SHA-1) → **the camera accepts and
  boots the modified image.** This disproved the earlier belief that an asymmetric signature blocks modified
  D3400 firmware — the acceptance gate is the symmetric keyed digest, which can be resealed.
- **Movie bitrate mod:** raised the ★High 1080p bitrate for all frame rates to 64/54 Mbps (from a 24 Mbps
  cap at 30/25/24p). Flashed to a real D3400 and **measured 54.0 Mbps** on a test clip.
- **High-ISO NR → HIGH (engine-side):** a code-cave patch that forces strong high-ISO NR via the ISP path,
  bypassing the menu. Built and verified in a CPU emulator.

**Found but blocked:**
- The entire **menu / settings data layer** (property-accessor table, option-list tables) is reached by a
  **runtime base+offset with no static anchor** — you can read and edit the bytes, but you can't statically
  prove which setting each table drives. Confirming the wiring needs the firmware **booted in an emulator**,
  and b1480 is loaded by the on-chip **mask ROM** whose handoff state/peripherals aren't in the file — so a
  function-level emulator can't cold-boot it, and a full EXPEED-4 boot emulator is a research project of its
  own. This blocks all *menu-selectable* mods (NR strength picker, split toggles, ISO/EC/timer ranges, OSD
  overlays). Code-add features (intervalometer, bracketing, spot metering, …) need substantial new firmware.

The honest bottom line: the pipeline and value-table mods work; the menu layer is a wall that needs boot-level
dynamic analysis this toolchain can't reach.

![Why menu mods are blocked — the base+offset wall](assets/menu-wall.svg)

## Key technical findings

![Firmware layout and addressing](assets/memory-map.svg)

- **Platform:** EXPEED 4 (Fujitsu Milbeaut-derived), Thumb-2 ARM. Main code module `b1480` loads flat at
  **VA 0x90000000** (XIP). `.dec` file offset = `0xC0092 + (VA − 0x90000000)`.
- **Config:** live settings struct (`CFG`) at RAM 0x10153150; e.g. Hi-ISO NR level at `CFG+0x38C`, long-exp
  NR at `CFG+0x38D`. Generic settings applier `FUN_90085304` maps descriptors → CFG offsets.
- **Flash seal:** packaging-B header carries `SHA1(body ‖ K8)` (K8 = a recovered per-model 8-byte key, not
  published here) + CRC-16s. Reproducing the seal is what makes a modified image acceptable.
- **Locatability tiers** (see `docs/LOCATABILITY_MAP.md`): **T1** greppable data tables (buildable — bitrate),
  **T2** reporter-anchored CFG bytes (located — NR), **T3** base+offset/resource-driven (menu/OSD — the wall).

![Locatability tiers](assets/locatability-tiers.svg)
- **The dynamic tracer** (`tools/emu_trace.py`): a Unicorn harness that resolves base+offset addresses at
  runtime by extracting the base-register value on each memory access — the one tool that sees through T3 for
  functions that self-resolve their globals. It found the NR property table; the menu wiring still needs boot
  init (see `docs/MENU_RE_PROGRESS.md`).

## Repository layout

- **[`REPRODUCING.md`](REPRODUCING.md)** — start here to reproduce the mods on your own camera, or to push
  past the wall (it lists our furthest-forward addresses and the concrete routes through).
- **[`CREDITS.md`](CREDITS.md)** — who did what.
- `assets/` — the diagrams embedded above.
- `docs/` — the research write-ups:
  - `NOTES.md` — the running lab notebook (decrypt, repack, flash-acceptance saga, final verdict §17).
  - `LOCATABILITY_MAP.md` — the T1/T2/T3 triage of every candidate mod.
  - `MENU_RE_PROGRESS.md` — the menu/boot dynamic-analysis investigation and where it stalls.
  - `RE_RECIPE.md` — the Ghidra + Unicorn methodology.
  - `E1_PATCH_SPEC.md`, `PATCH_LIBRARY.md`, `BUILD_LOG.md` — specific mod specs and build records.
  - `SIGNATURE_SCOPE.md` — the (superseded) asymmetric-signature analysis, kept for the record.
  - `mods.md`, `experimentalmods.md`, `WORKING_MODS.md` — the mod candidate catalogs and status.
  - `INSTALLED.md` — the toolchain that was set up (for reproducibility).
- `tools/` — original Python: `emu_trace.py` (memory tracer), `emu_func.py` (function emulator),
  `sweep_table.py`, `watch_boot.py`, plus the disassembly/analysis/build helpers. They expect **your own**
  decrypted firmware/keys as inputs (paths are arguments); none ship Nikon data.

## Reproducing
You supply your own camera, firmware, and recovered keys. Use the GPL-3.0 Nikon-Expeed tool (LuoStickmin) to
decrypt/repack, Ghidra (NSA) + the JDK for static RE, and the `tools/` scripts here for emulation/analysis.
**Full step-by-step (and how to go further): [`REPRODUCING.md`](REPRODUCING.md).**

## Prior art & credit
- simeonpilgrim/nikon-firmware-tools (Nikon RE); NikonHacker / Nikon-Patch (sibling-body patches).
- LuoStickmin — Nikon-Expeed-4-and-5-firmware-tool (decrypt/repack; GPL-3.0).
- LuisVergara-kun/d3500-expeed4-research (sibling EXPEED-4 custom-firmware claims that motivated the menu work).

*Personal research, provided as-is, no warranty. Not affiliated with or endorsed by Nikon.*
