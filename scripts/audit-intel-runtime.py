#!/usr/bin/env python3
"""Audit the Intel DXVK runtime for Monterey; skip the separate macOS 15 AMD-only VKD3D lane."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

MAGIC = {bytes.fromhex(x) for x in (
    "feedface", "feedfacf", "cefaedfe", "cffaedfe", "cafebabe", "bebafeca", "cafebabf", "bfbafeca"
)}


def macho(path):
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open("rb") as stream:
            return stream.read(4) in MAGIC
    except OSError:
        return False


def version_tuple(value):
    parts = tuple(int(x) for x in value.split("."))
    return parts + (0,) * (3 - len(parts))


def inspect(path):
    arch = subprocess.run(["/usr/bin/lipo", "-archs", str(path)],
                          capture_output=True, text=True)
    if arch.returncode:
        return [], [], "lipo failed: " + arch.stderr.strip()
    load = subprocess.run(["/usr/bin/otool", "-l", str(path)],
                          capture_output=True, text=True)
    if load.returncode:
        return arch.stdout.split(), [], "otool failed: " + load.stderr.strip()
    lines, minima = load.stdout.splitlines(), []
    for i, line in enumerate(lines):
        if line.strip() == "cmd LC_BUILD_VERSION":
            block = "\n".join(lines[i:i + 12])
            if re.search(r"platform\s+1(?:\s|$)", block):
                match = re.search(r"minos\s+(\d+(?:\.\d+)*)", block)
                if match:
                    minima.append(match.group(1))
        elif line.strip() == "cmd LC_VERSION_MIN_MACOSX":
            block = "\n".join(lines[i:i + 8])
            match = re.search(r"version\s+(\d+(?:\.\d+)*)", block)
            if match:
                minima.append(match.group(1))
    return arch.stdout.split(), minima, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path, help="Extracted Blockintosh Wine Intel.app")
    parser.add_argument("--minimum", default="12.0")
    parser.add_argument("--architecture", default="x86_64")
    args = parser.parse_args()
    root = args.runtime.resolve()
    if not root.exists():
        parser.error("runtime path does not exist")
    files = sorted(path for path in root.rglob("*") if macho(path))
    if not files:
        raise SystemExit("No Mach-O files found in runtime")
    failures = []
    print(f"Runtime: {root}")
    print(f"Target: macOS {args.minimum}, {args.architecture}")
    print(f"Mach-O files: {len(files)}")
    for path in files:
        relative = path.relative_to(root)
        # The separate VKD3D-Proton renderer is D3D12/AMD-only and its own MoltenVK
        # requires macOS 15. Monterey builds omit this lane; it is not part of DXVK.
        if version_tuple(args.minimum) < version_tuple('15.0') and relative.as_posix().startswith('Contents/lib/moltenvk-vkmt/'):
            print(f"[SKIP] {relative} | optional AMD-only VKD3D renderer (requires macOS 15)")
            continue
        archs, minima, error = inspect(path)
        status = "OK"
        if error:
            failures.append(f"{relative}: {error}")
            status = "ERROR"
        if args.architecture not in archs:
            failures.append(f"{relative}: missing {args.architecture} slice ({' '.join(archs) or 'unknown'})")
            status = "FAIL"
        if not minima:
            failures.append(f"{relative}: no macOS deployment target found")
            status = "FAIL"
        for minimum in minima:
            if version_tuple(minimum) > version_tuple(args.minimum):
                failures.append(f"{relative}: requires macOS {minimum}")
                status = "FAIL"
        print(f"[{status}] {relative} | arch={','.join(archs)} | min={','.join(minima) or 'unknown'}")
    if failures:
        print("\nMonterey runtime audit FAILED:", file=sys.stderr)
        for failure in failures:
            print(" - " + failure, file=sys.stderr)
        return 1
    print("\nMonterey runtime audit passed. This checks load-command metadata only; it does not prove GPU or game compatibility.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
