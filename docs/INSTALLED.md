# Installed for this project — remove when done

Everything below was added to this PC during the D3400 firmware work (2026-12-14).
Undo in roughly reverse order. Admin commands need an elevated PowerShell.

| # | What | Where | How it got there |
|---|------|-------|------------------|
| 1 | Python venv (numpy 2.5.5, matplotlib 3.11.2) | `.\.venv` | `python -m venv .venv` + pip |
| 2 | binwalk 3.1.0 | `.\tools\bin\binwalk.exe` (+ `.\tools\.crates*.json`) | `cargo install binwalk --root ./tools` |
| 3 | Cargo download/build cache for binwalk | `%USERPROFILE%\.cargo\registry` | side effect of #2 |
| 4 | Zadig 2.9 (signed, Akeo Consulting) | `.\tools\zadig\zadig-2.9.exe` | GitHub pbatard/libwdi v1.5.1 |
| 5 | **WinUSB driver for the D3400** (USB 04B0:043D) | driver package `oem71.inf` (`nikon_dsc_d3400.inf`, libwdi) | Zadig, Replace Driver |
| 6 | MSYS2 | `C:\msys64` | `winget install MSYS2.MSYS2` |
| 7 | gphoto2 2.5.32 + libgphoto2 2.5.34 (+ deps) | inside `C:\msys64\ucrt64` | `pacman -S mingw-w64-ucrt-x86_64-gphoto2` |
| 8 | Nikon-Expeed-4-and-5-firmware-tool (LuoStickmin, GPL-3.0; Python) | `.\tools\nikon-expeed-tool` | `git clone --depth 1` from GitHub |
| 9 | capstone 5.0.7 + unicorn 2.1.4 (disassembler / CPU emulator) | in `.\.venv` | `pip install capstone unicorn` |
| 10 | Ghidra 12.2 (NSA, Apache-2.0) + its zip | `.\tools\ghidra_12.2_PUBLIC`, `.\tools\ghidra_12.2.zip` | downloaded from GitHub — **unusable here** (needs JDK25, crashes on it: Felix bug). Can delete. |
| 11 | **Ghidra 11.4.3** (NSA, Apache-2.0) + its zip — **the working one** | `.\tools\ghidra_11.4.3_PUBLIC`, `.\tools\ghidra_11.4.3.zip` | downloaded from GitHub; runs headless on JDK 21 |
| 12 | JDK 21 (pre-existing, not installed by us) | `C:\Program Files\Java\jdk-21` | already on the PC; Ghidra 11.4.3 points at it via `launch.properties` |

Project-local, no system changes: #8 and #10 are unpacked/cloned under `.\tools`; delete the folders to
remove them. #9 lives inside the venv (#1). Ghidra left a small user-config dir at
`%APPDATA%\ghidra\ghidra_12.2_PUBLIC` and `%LOCALAPPDATA%\ghidra` — safe to delete. (A temporary
`JAVA_HOME_OVERRIDE` edit to `tools\ghidra_12.2_PUBLIC\support\launch.properties` was reverted.)

Not installed, but note: `oem22.inf` (`winusb_generic_device.inf`, libwdi) was already
on the system before this work. It is not ours; leave it unless you know what it is for.

gphoto2 needs these per-shell env vars (nothing was set permanently):

```powershell
$env:IOLIBS = "C:\msys64\ucrt64\lib\libgphoto2_port\0.12.2"; $env:CAMLIBS = "C:\msys64\ucrt64\lib\libgphoto2\2.5.34"
```

## Uninstall

**5. Give the camera back to Windows (do this first; File Explorer/Photos need it).**
With the camera connected, in an elevated PowerShell:

```powershell
pnputil /delete-driver oem71.inf /uninstall /force
```

Then unplug and replug the camera; it should show as a portable device (MTP) again.
Check: `Get-PnpDevice -PresentOnly | ? InstanceId -like 'USB\VID_04B0*'` → Class `WPD`.

**6–7. MSYS2 and gphoto2** (removing MSYS2 removes gphoto2 with it):

```powershell
winget uninstall --id MSYS2.MSYS2
```

If `C:\msys64` is left behind afterwards, delete it.

**1, 2, 4, 8, 9, 10. Project-local tools:** delete `.\.venv` and `.\tools` (the latter includes the
cloned `nikon-expeed-tool`, the Ghidra 12.2 folder and its zip). Optionally delete
`%APPDATA%\ghidra` and `%LOCALAPPDATA%\ghidra`.

**3. Cargo cache (optional, shared with other Rust work):** `cargo cache` is not installed,
so leave it, or delete `%USERPROFILE%\.cargo\registry\cache` to reclaim space.

## Keep / decide

- `.\work\` — copies and outputs: `D3400_0113.bin` (encrypted copy), `D3400_0113.dec` (decrypted),
  `D3400_0113.repack.bin` (bit-identical repack selftest), `modules/` (sliced `a1480`/`b1480`),
  `analysis/` (functions.txt, strings.txt), `ghidra/README.txt`, `entropy_*.png`, and `camera_info.txt`
  (contains the camera serial number). The `.dec`/`.repack`/`modules`/`analysis` files are derived from
  Nikon's copyrighted firmware — keep them local, do not redistribute.
- Originals (`F-D3400-V113W.exe`, `D3400Update\`) were never modified.
