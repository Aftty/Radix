"""Validate one Android KGSL build and write a flat AdrenoTools ZIP."""
# SPDX-License-Identifier: GPL-3.0-only
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import zipfile

if __package__:
    from .prepare import verify_patches
else:
    from prepare import verify_patches

ROOT = Path(__file__).resolve().parents[1]
LIB = "libvulkan_freedreno.so"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify_elf(data):
    check(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01" and
          struct.unpack_from("<HH", data, 16) == (3, 183), "Expected ELF64 LE AArch64 DYN")
    offset, = struct.unpack_from("<Q", data, 32)
    size, count = struct.unpack_from("<HH", data, 54)
    check(size == 56 and offset + size * count <= len(data), "ELF program headers")
    loads = 0
    for i in range(count):
        kind, _, pos, addr, _, _, _, align = struct.unpack_from("<II6Q", data, offset + i * size)
        if kind == 1:
            check(align >= 16384 and align & (align - 1) == 0 and (addr - pos) % align == 0,
                  "Invalid 16 KiB load alignment")
            loads += 1
    check(loads, "No load segments")


def verify_layout(data):
    markers = (b'Radix/A840 via=%s hal=%d pitch=%llu result=%s', b'AIMapper_loadIMapper',
               b'mapper5', b'linear-only', b'cpu-linear', b'gmsm-8998')
    check(all(marker in data for marker in markers), "Android layout policy missing")


def verify_library(library):
    version = (ROOT / 'VERSION').read_text().strip()
    data = library.read_bytes()
    verify_elf(data)
    pins = json.loads((ROOT / "upstream.json").read_text())
    info = f"Mesa {pins['version']} (git-{pins['mesa'][:10]}) / Radix {version}\0"
    check(info.encode() in data, "Driver version mismatch")
    check(b"Adreno (TM) 840" in data and b"TU_A840_SYSMEM_FAST" in data, "A840 support missing")
    verify_layout(data)
    check(all(opt in data for opt in (b'TU_CS_RECLAIM', b'TU_SSBO_OFFSET_WRAP',
                                     b'TU_A840_BATCH_BINDINGS')),
          "Compatibility options missing")
    check(b'VK_KHR_shader_untyped_pointers' not in data and b'VK_EXT_descriptor_heap' not in data,
          "Unsupported extension name in Android driver")
    table = subprocess.check_output(["readelf", "-W", "--dyn-syms", library], text=True)
    check(re.search(r"OBJECT\s+GLOBAL\s+DEFAULT\s+[0-9]+\s+HMI$", table, re.M),
          "Missing Android HAL module entry point")
    check(re.search(r"FUNC\s+GLOBAL\s+DEFAULT\s+[0-9]+\s+radix_allocate_swapchain_ahb$", table, re.M),
          "Missing optional swapchain allocation hook")
    dynamic = subprocess.check_output(["readelf", "-dW", library], text=True)
    check("[libc.so]" in dynamic and "[libc.so.6]" not in dynamic, "Expected Android bionic")
    needed = set(re.findall(r'NEEDED.*?\[(.*?)\]', dynamic))
    check(needed <= {"libhardware.so", "liblog.so", "libnativewindow.so", "libsync.so",
                     "libm.so", "libz.so", "libdl.so", "libc.so", "libandroid.so"},
          f"Unexpected dependencies {needed}")
    check("RUNPATH" not in dynamic and "RPATH" not in dynamic, "Host path in shared library")
    versions = subprocess.check_output(["readelf", "-VW", library], text=True)
    symbols = set(re.findall(r"Name: (\S+)", versions.split(".gnu.version_r", 1)[-1]))
    check("LIBC_R" in symbols and symbols <= {"LIBC", "LIBC_N", "LIBC_O", "LIBC_P", "LIBC_Q", "LIBC_R"},
          f"Review minApi for {symbols}")
    return data


def verify(work, library):
    names = verify_patches(work)
    data = verify_library(library)
    print(f"{len(names)} Radix patches, 16 KiB load alignment, {LIB} sha256={hashlib.sha256(data).hexdigest()}")
    return data


def notices(work):
    # Collect the copyright headers of the Mesa source files and dependencies
    # recorded by Ninja. Keep full upstream file contents in the source archive.
    files = set()
    mesa = (work / "mesa").resolve()
    build = work / "build"
    for line in subprocess.check_output(["ninja", "-t", "deps"], cwd=build, text=True).splitlines():
        if line.startswith("    ") and "mesa/" in line:
            path = (build / line.strip()).resolve()
            if path.is_relative_to(mesa) and path.is_file():
                files.add(path)
    groups = {}
    for f in sorted(files):
        text = f.read_text(errors="replace")
        blocks = re.findall(r"/\*.*?\*/|(?:^[ \t]*//[^\n]*\n)+", text, re.S | re.M)
        for block in blocks:
            if re.search(r"copyright|SPDX-License-Identifier|permission is hereby granted", block, re.I):
                groups.setdefault(block.strip(), []).append(f.relative_to(mesa).as_posix())
    check(len(groups) > 25, "Incomplete third-party notices")
    return "\n\n".join("\n".join(names) + "\n" + header for header, names in groups.items()).encode()


def main(work, out, dest):
    version = (ROOT / "VERSION").read_text().strip()
    name = "Radix v" + version
    # The short thank-you also appears in loaders that show meta.json.
    credits = (ROOT / "CREDITS.txt").read_bytes()
    thanks = credits.decode("utf-8").partition("\n")[0].strip()
    check(thanks, "Missing credit line")
    metadata = dict(schemaVersion=1, name=name, author="Aftty", vendor="Mesa",
                    description=f"Adreno 840 and other 6xx, 7xx and 8xx (Turnip, ARM64/KGSL). {thanks}",
                    packageVersion="11", driverVersion=version, minApi=json.loads((ROOT / "upstream.json").read_text())["api"], libraryName=LIB)
    files = {
        LIB: verify(work, out / LIB),
        "meta.json": (json.dumps(metadata, indent=2) + "\n").encode(),
        "NOTICE": (ROOT / "NOTICE").read_bytes(),
        "CREDITS.txt": credits,
        "BUILD.txt": (json.dumps({"upstream": json.loads((ROOT / "upstream.json").read_text()),
                                  "version": version,
                                  "glslang": (out / "glslang-version").read_text().strip(),
                                  "patches": {n: hashlib.sha256((ROOT / "patches" / n).read_bytes()).hexdigest()
                                              for n in json.loads((work / "applied.json").read_text())}},
                                 indent=2) + "\n").encode(),
        "LICENSE-GPL-3.0.txt": (ROOT / "LICENSE").read_bytes(),
        "LICENSE-mesa-license.rst": (work / "mesa/docs/license.rst").read_bytes(),
        "NOTICE-mesa.txt": notices(work),
    }
    licenses = work / "mesa/licenses"
    for path in licenses.rglob("*"):
        if path.is_file():
            files["LICENSE-mesa-" + "-".join(path.relative_to(licenses).parts)] = path.read_bytes()
    for path in ("COPYING", "LICENSE.build"):
        files["LICENSE-expat-" + path] = (work / "mesa/subprojects/expat-2.5.0" / path).read_bytes()
    for path in ("NOTICE", "NOTICE.toolchain"):
        files["NDK-" + path] = (Path(os.environ["ANDROID_NDK_HOME"]) / path).read_bytes()
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"Radix-v{version}-Android.zip"
    with zipfile.ZipFile(target, "w") as archive:
        for key, data in sorted(files.items()):
            item = zipfile.ZipInfo(key)
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as archive:
        check(archive.testzip() is None and all(archive.read(k) == v for k, v in files.items()), "ZIP check")
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
