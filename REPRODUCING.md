# Reproducing this work — and taking it further

> This file is for someone who wants to **reproduce** the mods on their own D3400, or **push past the wall**
> we hit. It assumes you have read `README.md` (especially the legal and safety notices).

---

## ⚠️ Before anything

- **This repo ships NO Nikon material.** No firmware, no decryption keys, no module dumps. You must obtain
  the firmware yourself (Nikon publishes the official `F-D3400-V*.exe` updater) and recover the keys with
  the community tooling. Keep all of that **off GitHub** — the `.gitignore` here is set up to help.
- **Bricking is real and permanent.** The D3400 has no firmware-recovery mode. A bad write can kill the
  mainboard. Use a **spare/sacrificial body**. Everything below is at your own risk.
- All editing happens on **copies**. Never touch an original.

## 0. What you need

| Thing | Where |
|---|---|
| A D3400 (ideally a spare body) + an SD card | your own |
| Official firmware `F-D3400-V113W.exe` (or your version) | Nikon download center |
| Nikon-Expeed-4/5 firmware tool (GPL-3.0) | LuoStickmin's repo — decrypt/repack |
| Recovered per-model keys (XOR keystream + the K8 digest key) | recover with the community tooling; **not** in this repo |
| Ghidra + JDK 21 | NSA / Adoptium — static RE |
| Python 3 + `unicorn`, `capstone`, `keystone-engine` | pip, in a venv — for the `tools/` scripts |

## 1. The pipeline (proven)

```
stock .bin  --decrypt-->  .dec  --edit b1480 bytes-->  modified  --repack + K8 reseal + CRC-->  .bin  --> flash
```

1. **Decrypt** with the expeed tool (`--firmware stock.bin --key <keystream> --out stock.dec`).
2. **Addressing:** module `b1480` loads flat at **VA 0x90000000**. To edit a byte you see at a VA in Ghidra:
   `file offset in .dec = 0xC0092 + (VA − 0x90000000)`.
3. **Edit** the bytes for your mod on a copy of the module.
4. **Repack** with the expeed tool, giving it **both** the keystream key **and** the K8 digest key, with
   `--replace-module b1480_113=<patched> --encrypt`. The K8 reseal is what makes the camera accept the image
   (the gate is a symmetric keyed digest, **not** an asymmetric signature — confirmed on hardware).
5. **Verify before flashing:** independently decrypt your repacked image and diff it against the stock `.dec`.
   Every changed byte should be one you intended (plus the ~20-byte header digest and the module CRC-16).
   See `docs/BUILD_LOG.md` for the exact diff we expect.
6. **Flash** from the SD card via the camera's normal Setup → Firmware Update. (This is the one step only
   *you* can do — and the only step that carries brick risk.)

## 2. Reproducing the two working mods

- **Movie bitrate 64/54 Mbps** (T1): five 28-byte records near **VA 0x90335B00**. Set `max = 64000000`
  (`00 90 D0 03`) and `target = 54000000` (`80 F9 37 03`) on the 1080p rows. Full spec in
  `docs/PATCH_LIBRARY.md`. *Flashed and measured on hardware.*
- **High-ISO NR → HIGH** (T2): engine-side code-cave rather than a menu change. Three ISP-programming sites
  (`0x901503BC`, `0x90150516`, `0x90152F78`) are redirected to a cave that forces the strong-NR level into
  the ISP path. Spec in `docs/E1_PATCH_SPEC.md`. *Built and emulation-verified.*

## 3. The frontier — where it stops, and how to break through

Everything **menu-selectable** (a real NR strength picker, split toggles, ISO/EC/timer ranges, OSD overlays)
is blocked by one thing: those tables are reached by a **runtime base + offset with no static anchor**. We
*found the tables* — we just can't prove statically which setting each one drives. See
`docs/MENU_RE_PROGRESS.md` and `assets/menu-wall.svg`.

**Our furthest-forward findings (start here):**
- Property-accessor descriptor table @ **0x9134E920** — ~21 records × 16 bytes `{ptrA, getter, type, param}`.
  NR is **record 8** @ 0x9134E9A0, getter `FUN_90144174`.
- Menu option-list tables @ **0x903113C8–0x903114D0** — `{duration_ms, enum_index}` rows terminated by
  `0xFFFFFFFF` (e.g. the 3/5/10/15/20/30-min list @ 0x90311448).
- The NR config bytes live at **CFG+0x38C / +0x38D**, CFG @ runtime **0x10153150**.
- `tools/emu_trace.py` already resolves base+offset for any function that *self-resolves* its globals — it
  cracked the NR reader cold. The gap is only the globals the **boot path** populates.

**The blocker:** `b1480`'s entry is not a cold-reset entry — it's a staged state machine that assumes the
on-chip **mask ROM** already set up CPU state, remapped vectors, and initialized peripherals. None of that
is in the firmware file, so cold emulation diverges in ~12 instructions.

**Concrete routes a successor could take (in rough order of promise):**
1. **Capture the live base from hardware.** A JTAG/SWD or UART debug dump of RAM on a *running* camera would
   hand you the boot-established base value directly — then `emu_trace.py`'s approach resolves the rest
   offline. This sidesteps the emulator entirely and is probably the highest-leverage path.
2. **Dump and model the mask ROM.** If the EXPEED-4 mask ROM can be read, emulate it first so it hands
   `b1480` the state it expects. Hard, but it makes a *full* boot emulator possible.
3. **Partial-boot harness.** Stub the peripherals `b1480` touches early and hand-build the expected CPU/stack
   state, far enough to watch the menu tables get wired. Fragile, but no hardware needed.
4. **Cross-reference a sibling body.** The D3500 is the same SoC generation; a feature mapped there may
   reveal the equivalent D3400 structure by analogy.

## 4. Contributing back

If you get further — especially if you break the boot/base wall — the owner would genuinely like to hear
about it (open an issue). Please keep the same rule: **share findings, tools and addresses; never share
Nikon firmware, keys, or anyone's camera serial.**
