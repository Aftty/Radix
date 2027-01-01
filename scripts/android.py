# SPDX-License-Identifier: GPL-3.0-only
"""Build the Android KGSL ICD from an already patched Mesa checkout."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = json.loads((ROOT / 'upstream.json').read_text())
LIB = 'libvulkan_freedreno.so'
# android-strict limits the extensions to those that the CTS of the SDK version
# knows. DXVK and VKD3D-Proton need newer ones, which Turnip supports.
OPTIONS = {'platforms': 'android', 'platform-sdk-version': '34',
           'android-strict': 'false', 'android-stub': 'true',
           'android-libbacktrace': 'disabled', 'vulkan-drivers': 'freedreno',
           'freedreno-kmds': 'kgsl', 'gallium-drivers': '', 'video-codecs': '',
           'vulkan-beta': 'true', 'egl': 'disabled', 'b_ndebug': 'true'}


def glslang_version(compiler):
    output = subprocess.check_output([compiler, '--version'], text=True)
    match = re.search(r'^Glslang Version: [0-9]+:(\S+)$', output, re.M)
    version = match[1] if match else 'unknown'
    if version != '15.1.0':
        raise ValueError(f"Expected glslang 15.1.0, got {version} from {compiler}")
    return version


def configure(work, ndk, compiler):
    revision = (ndk / 'source.properties').read_text().splitlines()
    if not any(k.strip() == 'Pkg.Revision' and v.strip() == PIN['ndk']
               for k, _, v in (line.partition('=') for line in revision)):
        raise ValueError("Set ANDROID_NDK_HOME to the Linux x86_64 Android NDK r26d")
    binaries = ndk / 'toolchains/llvm/prebuilt/linux-x86_64/bin'
    triple = f"aarch64-linux-android{PIN['api']}-"
    compilers = {'c': triple + 'clang', 'cpp': triple + 'clang++',
                 'ar': 'llvm-ar', 'strip': 'llvm-strip'}
    version = (ROOT / 'VERSION').read_text().strip()
    if not re.fullmatch(r'[0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9.-]+)?', version):
        raise ValueError('Invalid Radix version')
    cross = work / 'android.ini'
    lines = ['[binaries]']
    for tool, name in compilers.items():
        path = binaries / name
        if not path.is_file() or "'" in str(path):
            raise ValueError(f"Unsupported toolchain path {path}")
        lines.append(f"{tool} = '{path}'")
    lines.extend(["pkg-config = ['env', 'PKG_CONFIG_LIBDIR=/nonexistent', 'PKG_CONFIG_PATH=', 'pkg-config']",
                  "[host_machine]", "system = 'android'", "cpu_family = 'aarch64'",
                  "cpu = 'armv8-a'", "endian = 'little'", "[built-in options]",
                  "c_args = ['-Wno-error=gnu-empty-initializer']",
                  f"""cpp_args = ['-fno-exceptions', '-fno-rtti', '-DRADIX_BUILD_VERSION="{version}"']""",
                  "c_link_args = ['-Wl,-z,max-page-size=16384']",
                  "cpp_link_args = ['-static-libstdc++', '-Wl,-z,max-page-size=16384']"])
    cross.write_text('\n'.join(lines) + '\n')
    # Mesa finds glslangValidator as a native tool even for cross builds.
    native = work / 'native.ini'
    native.write_text(f"[binaries]\nglslangValidator = '{compiler}'\n")
    subprocess.run(['meson', 'setup', work / 'build', work / 'mesa', '--cross-file', cross,
                    '--native-file', native,
                    '--wrap-mode=nodownload', '--buildtype=release', '--prefix=/usr/local', '--libdir=lib',
                    *(f'-D{k}={v}' for k, v in OPTIONS.items())], check=True)


def build(work):
    ndk = Path(os.environ['ANDROID_NDK_HOME']).resolve()
    os.environ.update(MESA_GIT_SHA1_OVERRIDE=PIN['mesa'],
                      MESON_PACKAGE_CACHE_DIR=str(ROOT / 'sources/wraps'))
    compiler = shutil.which('glslangValidator')
    if not compiler or "'" in compiler:
        raise ValueError("Missing or unsupported glslangValidator path")
    compiler = os.path.abspath(compiler)
    version = glslang_version(compiler)
    configure(work, ndk, compiler)
    jobs = int(os.getenv('BUILD_JOBS', '4'))
    if jobs < 1:
        raise ValueError("BUILD_JOBS must be positive")
    subprocess.run(['ninja', '-C', work / 'build', '-j', str(jobs)], check=True)
    # Install in a private DESTDIR so Meson clears the build-only stub RUNPATH.
    staging = work / 'installed'
    subprocess.run(['meson', 'install', '-C', work / 'build', '--no-rebuild',
                    '--destdir', staging], check=True)
    out = work / 'out'
    out.mkdir(exist_ok=True)
    strip = ndk / 'toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip'
    subprocess.run([strip, '--strip-unneeded', '-o', out / LIB,
                    staging / 'usr/local/lib' / LIB], check=True)
    (out / 'glslang-version').write_text(version + '\n')


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
