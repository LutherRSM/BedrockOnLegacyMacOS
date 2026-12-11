#!/usr/bin/env python3
"""Audit a macOS app bundle for architecture and deployment-target compatibility.

This is a static preflight only: it cannot prove that Wine, MoltenVK or a game
will render correctly on a particular GPU. Run it on the completed .app before
attempting gameplay on the target Mac.
"""
import argparse
import plistlib
import re
import subprocess
import sys
from pathlib import Path

MACHO_MAGIC = {
    bytes.fromhex(value) for value in
    ("feedface", "feedfacf", "cefaedfe", "cffaedfe", "cafebabe", "bebafeca", "cafebabf", "bfbafeca", "cafebabf", "bfbafeca")
}


def is_macho(path):
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open("rb") as stream:
            return stream.read(4) in MACHO_MAGIC
    except OSError:
        return False


def version_tuple(value):
    parts = tuple(int(part) for part in value.split("."))
    return parts + (0,) * (3 - len(parts))


def minimum_os(binary):
    result = subprocess.run(
        ["/usr/bin/otool", "-l", str(binary)],
        capture_output=True, text=True
    )
    if result.returncode:
        raise RuntimeError(f"otool failed for {binary}: {result.stderr.strip()}")
    lines = result.stdout.splitlines()
    found = []
    for index, line in enumerate(lines):
        if line.strip() == "cmd LC_BUILD_VERSION":
            block = "\n".join(lines[index:index + 12])
            if re.search(r"platform\s+1(?:\s|$)", block):
                match = re.search(r"minos\s+(\d+(?:\.\d+)*)", block)
                if match:
                    found.append(match.group(1))
        elif line.strip() == "cmd LC_VERSION_MIN_MACOSX":
            block = "\n".join(lines[index:index + 8])
            match = re.search(r"version\s+(\d+(?:\.\d+)*)", block)
            if match:
                found.append(match.group(1))
    return found


def architectures(binary):
    result = subprocess.run(
        ["/usr/bin/lipo", "-archs", str(binary)],
        capture_output=True, text=True
    )
    return result.stdout.split() if result.returncode == 0 else []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path, help="Completed .app bundle")
    parser.add_argument("--minimum", default="12.0",
                        help="Maximum permitted deployment target (default: 12.0)")
    parser.add_argument("--architecture", default="x86_64",
                        help="Required Mach-O architecture (default: x86_64)")
    args = parser.parse_args()
    app = args.app.resolve()
    if not app.is_dir() or app.suffix != ".app":
        parser.error("app must be an existing .app bundle")
    failures = []
    app_bundles = [app, *sorted(path for path in app.rglob("*.app") if path.is_dir())]
    for bundle in app_bundles:
        plist_path = bundle / "Contents/Info.plist"
        if not plist_path.is_file():
            failures.append(f"{bundle.relative_to(app)}: missing Contents/Info.plist")
            continue
        info = plistlib.loads(plist_path.read_bytes())
        declared = info.get("LSMinimumSystemVersion")
        if not declared:
            failures.append(f"{bundle.relative_to(app)}: Info.plist has no LSMinimumSystemVersion")
        elif version_tuple(declared) > version_tuple(args.minimum):
            failures.append(f"{bundle.relative_to(app)}: declares macOS {declared}; target is {args.minimum}")

    binaries = [path for path in app.rglob("*") if is_macho(path)]
    if not binaries:
        failures.append("No Mach-O binaries found")
    for binary in binaries:
        archs = architectures(binary)
        if args.architecture not in archs:
            failures.append(f"{binary.relative_to(app)}: missing {args.architecture} slice ({' '.join(archs) or 'unknown'})")
        minima = minimum_os(binary)
        if not minima:
            failures.append(f"{binary.relative_to(app)}: could not read a macOS deployment target")
        for minimum in minima:
            if version_tuple(minimum) > version_tuple(args.minimum):
                failures.append(f"{binary.relative_to(app)}: requires macOS {minimum} (target {args.minimum})")

    backend = app / "Contents/Resources/backend"
    required = (
        "runtime/wine/bin/wine",
        "runtime/wine/bin/wineserver",
        "runtime/wine/lib/libMoltenVK.dylib",
    )
    for relative in required:
        if not (backend / relative).is_file():
            failures.append(f"Missing Intel runtime component: {relative}")

    if failures:
        print("Monterey compatibility audit: FAILED", file=sys.stderr)
        for failure in failures:
            print(" - " + failure, file=sys.stderr)
        return 1
    print(f"Static audit passed: {len(binaries)} Mach-O files, "
          f"{args.architecture}, deployment targets <= macOS {args.minimum}.")
    print("This does not replace an on-device Wine/graphics/gameplay test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
