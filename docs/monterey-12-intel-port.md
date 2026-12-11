# Monterey 12 Intel port

Target: Intel x86_64 Macs running macOS 12 Monterey, initially the 2017
MacBook Air with Intel HD Graphics 6000.

## Current status

The existing Intel app is not a Monterey build. Its release metadata and
runtime-selection documentation declare macOS 15+, and the pinned Intel
DXVK runtime's static Mach-O audit now passes for macOS 12.0 after excluding
the optional AMD-only D3D12 lane. This does not establish Intel HD 6000 Vulkan
feature support or actual Bedrock gameplay. Lowering `LSMinimumSystemVersion`
alone would be unsafe: every bundled Mach-O, Python/native dependency, Wine
component and graphics library must also load on macOS 12.

The supported renderer is `intel-dxvk` (Direct3D 9–11 through DXVK and
MoltenVK). The separate `intel-vkd3d` renderer is an AMD-only D3D12 path and
its VKD3D MoltenVK binary requires macOS 15. Monterey packaging therefore
removes `lib/moltenvk-vkmt` and `share/blockintosh/vkd3d` after verifying the
original runtime receipt. The normal DXVK MoltenVK library remains bundled.

The Monterey runtime audit checks every x86_64 Mach-O used by DXVK and explicitly reports the optional AMD-only VKD3D MoltenVK as skipped; the Monterey app builder removes that component before its complete bundle audit.\n\nThe pinned [Blockintosh Wine 7.0 Intel release notes](https://github.com/aaf2tbz/blockintosh-wine/releases/tag/v7.0)
state that its Direct3D 11/DXVK path targets macOS 10.15 and later. The same
notes say the Intel package was tested under Rosetta on Apple silicon, while
the Intel-Mac test reported there used an AMD Radeon Pro 5500M on the separate
D3D12 path; the exact package had not yet been tested on an Intel Mac. This is
encouraging for Monterey, but it does not establish compatibility with the
Intel HD Graphics 6000.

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

## Separate Monterey build path

The Intel builder now accepts an explicit deployment target. The default remains
the release's existing macOS 15.0 target; this override does not modify
`release.json`:

```sh
python3 scripts/install-metalsharp.py --arch intel
python3 scripts/prepare-launcher-auth.py --architecture x86_64
python3 scripts/build-static-openssl.py --architecture x86_64 --minimum-macos 12.0
python3 scripts/build-unified-auth.py --architecture x86_64 --minimum-macos 12.0 --stage-only
python3 scripts/build-unified-auth.py --architecture x86_64 --minimum-macos 12.0 --build-staged --ad-hoc
python3 scripts/build-intel-app.py --minimum-macos 12.0
```

The build also needs the repository's existing GDK, WinRT, Arke bridge and
icon inputs. Supply `--base-app` to the Intel builder when those Windows-side
inputs should be copied from a published Blockintosh app. The resulting app
sets the Intel DXVK gameplay minimum to macOS 12.0; VKD3D remains separately
gated and is not a renderer for the Intel HD 6000.

CI now compiles the x86_64 Swift launcher with a macOS 12.0 deployment target.
That catches unavailable SwiftUI APIs at compile time. The Monterey app build
also runs the complete bundle audit before it can be emitted.

## Important limitation

The project cannot honestly claim Monterey support until the pinned runtime
and graphics stack pass on macOS 12. If the Intel HD 6000 driver cannot expose
the Vulkan features required by the chosen DXVK/MoltenVK versions, the
fallback is to evaluate an older compatible DXVK/MoltenVK pair; lowering the
launcher deployment target will not solve a GPU/API limitation.
