# SPDX-License-Identifier: GPL-3.0-only
"""Build the optional standalone Android probe outside the driver's ZIP."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def build(mesa, out):
    source = Path(__file__).with_name('android_probe.c')
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'ids'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                        '-DRADIX_PROBE_TEST', source, '-o', exe], check=True)
        subprocess.run([exe], check=True)
        lifetime = Path(tmp) / 'lifetime'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror',
                        '-isystem', mesa / 'include/android_stub', '-isystem', mesa / 'include',
                        '-isystem', mesa / 'src/freedreno/vulkan',
                        source.with_name('probe_lifetime.c'), '-ldl', '-o', lifetime], check=True)
        subprocess.run([lifetime], check=True)
    clang = (Path(os.environ['ANDROID_NDK_HOME']) / 'toolchains/llvm/prebuilt/linux-x86_64/bin' /
             'aarch64-linux-android30-clang')
    subprocess.run([clang, '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-isystem', mesa / 'include/android_stub', '-isystem', mesa / 'src/freedreno/vulkan',
                    source, '-o', out, '-lnativewindow', '-ldl', '-Wl,-z,max-page-size=16384'], check=True)
    print('Built ARM64 API 30 standalone KGSL / AHB probe')


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
