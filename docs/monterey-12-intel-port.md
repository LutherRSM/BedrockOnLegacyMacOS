# Monterey 12 Intel port

Target: Intel x86_64 Macs running macOS 12 Monterey, initially the 2017
MacBook Air with Intel HD Graphics 6000.

## Current status

The existing Intel app is not a Monterey build. Its release metadata and
runtime-selection documentation declare macOS 15+, and the pinned Intel
runtime has not yet been demonstrated on Monterey. Lowering
`LSMinimumSystemVersion` alone would be unsafe: every bundled Mach-O,
Python/native dependency, Wine component and graphics library must also load
on macOS 12.

The supported renderer candidate is `intel-dxvk` (Direct3D 9–11 through
DXVK and MoltenVK). Do not enable `intel-vkd3d` on Intel HD Graphics 6000:
the existing backend explicitly requires an AMD Radeon GPU for its D3D12
path. This port must preserve that restriction.

## Required work before a Monterey release

1. Build the launcher and sign-in components with a macOS 12 deployment
   target while keeping the normal release configuration unchanged.
2. Rebuild or replace every native dependency whose Mach-O load commands
   require macOS 13 or later. In particular, inspect the bundled Python,
   OpenSSL, SQLite, XZ, mpdecimal, Sparkle and helper binaries.
3. Inspect the pinned Intel Wine runtime and all MoltenVK/DXVK binaries.
   Rebuild Wine and graphics components against macOS 12 if any dependency
   requires a newer system. Never edit a Mach-O minimum version with
   `install_name_tool` as a substitute for rebuilding an incompatible binary.
4. Keep the Monterey build on the `intel-dxvk` path. Disable the D3D12
   VKD3D-Proton option on Intel Macs and retain the existing GPU capability
   checks.
5. Run static bundle checks, then test Microsoft sign-in, Store licensing,
   game download/update, first launch, input, audio, window/fullscreen,
   multiplayer and long-session stability on a real Monterey Intel Mac.

## Static preflight

After building a candidate app, run:

```sh
python3 scripts/audit-macos-app.py "/path/to/Blockintosh Monterey Intel.app" --minimum 12.0
```

The audit checks the app's declared minimum OS, every bundled Mach-O
architecture and deployment target, and the presence of the Intel Wine and
MoltenVK runtime files. It is a preflight, not proof of graphics or gameplay
compatibility. A successful Monterey release still requires an on-device test.

## Important limitation

The project cannot honestly claim Monterey support until the pinned runtime
and graphics stack pass on macOS 12. If the Intel HD 6000 driver cannot expose
the Vulkan features required by the chosen DXVK/MoltenVK versions, the
fallback is to evaluate an older compatible DXVK/MoltenVK pair; lowering the
launcher deployment target will not solve a GPU/API limitation.
