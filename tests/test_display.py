# SPDX-License-Identifier: GPL-3.0-only
"""Run Radix's Android import policy against the real Freedreno layout engine."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def render(mesa):
    image = (mesa / 'src/freedreno/vulkan/tu_image.cc').read_text()
    device = (mesa / 'src/freedreno/vulkan/tu_device.cc').read_text()
    start = image.index('void\ntu_radix_android_layout(')
    body = image[start:image.index('\n}', start)+2]
    assert image.count('tu_radix_android_layout(') == 3
    assert device.count('tu_radix_android_layout(') == 1
    fallback = (mesa / 'src/util/u_gralloc/u_gralloc_fallback.c').read_text()
    first = fallback.index('   uint32_t gmsm =')
    legacy = fallback[first:fallback.index('#endif', first)]
    formats = (mesa / 'src/vulkan/util/vk_format.c').read_text()
    cases = []
    for name in re.findall(r'case (VK_FORMAT_\w+):', body):
        fmt = re.search(r'\[' + name + r'\]\s*=\s*(PIPE_FORMAT_\w+)', formats)
        cases.append('   case ' + name + ': return ' + fmt[1] + ';')
    return (Path(__file__).with_name('display.cc.in').read_text()
            .replace('// FORMAT_MAP', '\n'.join(cases)).replace('// RADIX_LAYOUT', body)
            .replace('// MESA_FALLBACK', legacy))


def configure(mesa, host, build):
    # Add a test target to a disposable copy only. The Android input is untouched.
    if not host.exists():
        shutil.copytree(mesa, host, symlinks=True,
                        ignore=shutil.ignore_patterns('.git', '__pycache__'))
    folder = host / 'src/freedreno/fdl'
    (folder / 'radix_layout.cc').write_text(render(mesa))
    project = folder / 'meson.build'
    if 'radix_layout.cc' not in project.read_text():
        with project.open('a') as f:
            f.write("""
executable('radix_layout', ['radix_layout.cc', freedreno_xml_header_files],
  link_with: libfreedreno_layout,
  dependencies: [idep_mesautil, idep_libfreedreno_common],
  include_directories: [inc_include, inc_src, inc_freedreno])
""")
    pins = json.loads((ROOT / 'upstream.json').read_text())
    os.environ.update(MESA_GIT_SHA1_OVERRIDE=pins['mesa'],
                      MESON_PACKAGE_CACHE_DIR=str(ROOT / 'sources/wraps'))
    if not (build / 'build.ninja').exists():
        subprocess.run(['meson', 'setup', build, host, '-Dplatforms=', '-Dglx=disabled',
                        '-Degl=disabled', '-Dgallium-drivers=', '-Dvulkan-drivers=',
                        '-Dtools=freedreno', '-Dllvm=disabled', '-Dgbm=disabled',
                        '-Dopengl=false', '-Dgles1=disabled', '-Dgles2=disabled',
                        '-Dvideo-codecs=', '--buildtype=debugoptimized', '--wrap-mode=nodownload'],
                       check=True)
    targets = ['src/freedreno/fdl/' + x for x in ('fd6_layout', 'radix_layout')]
    subprocess.run(['ninja', '-C', build, '-j', os.getenv('BUILD_JOBS', '4'), *targets],
                   check=True)
    for target in targets:
        subprocess.run([build / target], check=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        configure(Path(sys.argv[1]).resolve(), Path(tmp)/'host', Path(tmp)/'build')
