# Credits

This project was a two-sided effort. Neither side could have produced it alone, so the credit is split
honestly below.

## The owner — `<victoranitadev>`

- **Owned the problem and the hardware.** The camera, the firmware, and the goal were all yours. Every
  direction this research took was your call.
- **Did the only thing that proves any of it: flashing real firmware on a real camera.** You took the
  genuine risk (the D3400 has no recovery mode) and flashed the modified image onto hardware — then
  measured the result (54.0 Mbps). That single act is the backbone of the whole project.
- **Disproved the dead end.** An earlier analysis had concluded a cryptographic signature made modified
  firmware un-flashable. Your hardware test killed that theory outright and reopened the entire effort.
  Without it, this would have stopped at "probably impossible."
- **Refused to settle.** You kept pushing past single-value swaps toward real menu-level mods ("this is what
  makes us make most of the experimental mods") — which is exactly what drove the dynamic-analysis tooling
  that found the property and menu tables. The wall we hit is a real one, but we only *know* that because
  you insisted on trying.
- **Made the honest call to stop and publish** rather than chase an infeasible boot emulator forever.

## Claude (Anthropic, Opus 4.8, used because anything above it hit safeguards)

- **The reverse engineering.** Static analysis in Ghidra and dynamic analysis in Unicorn: decrypting the
  firmware, mapping the module layout and addressing, and locating the structures behind each mod — the
  movie-bitrate table, the high-ISO NR engine (CFG+0x38C via `FUN_90144174`), the property-accessor table,
  and the menu option-list tables.
- **The tooling.** Wrote the analysis and build scripts in `tools/`, including `emu_trace.py` — the
  memory-access tracer that resolves runtime base+offset addresses static RE can't see, and the one tool
  that cracked the NR engine's wiring.
- **The builds.** Produced and byte-verified the modified images (bitrate 64/54 Mbps and the E1 NR
  code-cave), reproduced the CRC-16 + keyed-digest seal, and confirmed each image differed from stock only
  in the intended bytes.
- **The diagnosis and the docs.** Traced the base+offset wall, proved the boot/mask-ROM emulation
  infeasible with the available inputs, and wrote the research up (`NOTES.md`, `MENU_RE_PROGRESS.md`,
  `LOCATABILITY_MAP.md`, and the rest).

## Prior art this stands on

- **simeonpilgrim** and the broader Nikon firmware-tools community — foundational Nikon RE.
- **NikonHacker / Nikon-Patch** — the sibling-body patch tradition that showed what's possible.
- **LuoStickmin** — the GPL-3.0 Nikon-Expeed-4-and-5 firmware tool used to decrypt and repack.
- **The D3500 EXPEED-4 custom-firmware work** — the sibling-camera results that set the bar for "real" mods
  and motivated the menu investigation.

---

*The reverse engineering, tools, and documentation here were produced collaboratively by the owner and
Claude. The camera, firmware, and all hardware testing were the owner's.*
