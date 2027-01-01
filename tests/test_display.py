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


def size_helper(android):
    start = android.index('VkDeviceSize\nvk_android_dma_buf_size(')
    return android[start:android.index('\n}', start)+2]


def check_ahb_size(mesa):
    android = (mesa / 'src/vulkan/runtime/vk_android.c').read_text()
    device = (mesa / 'src/freedreno/vulkan/tu_device.cc').read_text()

    def after_handle(source, handle, end):
        pos = source.index('const native_handle_t *handle = AHardwareBuffer_getNativeHandle(' + handle + ');')
        return source[source.index('\n', pos):source.index(end, pos)]

    code = (Path(__file__).with_name('ahb_size.cc.in').read_text()
            .replace('// SIZE_HELPER', size_helper(android))
            .replace('// PROPERTIES', after_handle(android, 'buffer', 'VkMemoryFdPropertiesKHR fd_props'))
            .replace('// IMPORT', after_handle(device, 'mem->vk.ahardware_buffer', '#else')))
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'ahb_size.cc'
        src.write_text(code)
        exe = src.with_suffix('')
        subprocess.run(['c++', '-std=c++17', '-I', mesa / 'include', src, '-o', exe], check=True)
        subprocess.run([exe], check=True)


def render(mesa):
    image = (mesa / 'src/freedreno/vulkan/tu_image.cc').read_text()
    device = (mesa / 'src/freedreno/vulkan/tu_device.cc').read_text()
    android = (mesa / 'src/vulkan/runtime/vk_android.c').read_text()
    gralloc = (mesa / 'src/util/u_gralloc/u_gralloc.c').read_text()
    fallback = (mesa / 'src/util/u_gralloc/u_gralloc_fallback.c').read_text()

    internal = (mesa / 'src/util/u_gralloc/u_gralloc_internal.c').read_text()

    def function(src, name):
        start = src.index('\n' + name + '(')
        return src[start:src.index('\n}', start)+2]

    def between(src, start, end):
        a = src.index(start)
        return src[a:src.index(end, a)]

    body = between(image, 'struct radix_mapper {', '/* Deferred ANB image')
    assert image.count('tu_radix_android_layout(') == 3
    assert device.count('tu_radix_android_layout(') == 1
    assert 'img->vk.android_deferred_create_info->pNext =' not in image
    formats = (mesa / 'src/vulkan/util/vk_format.c').read_text()
    cases = []
    for name in re.findall(r'case (VK_FORMAT_\w+):', body):
        fmt = re.search(r'\[' + name + r'\]\s*=\s*(PIPE_FORMAT_\w+)', formats)
        cases.append('   case ' + name + ': return ' + fmt[1] + ';')
    # Exercise the actual call statements with a fake Android dispatcher.
    request = (mesa / 'src/freedreno/vulkan/tu_formats.cc').read_text()
    fragments = {
        'REQUEST': 'static int' + function(request, 'radix_allocate'),
        'FORMAT_MAP': '\n'.join(cases),
        'SIZE_HELPER': size_helper(android),
        'RADIX_LAYOUT': body,
        'MODIFIER_LOGIC': between(image, '   /* Layout computation begins here */',
                                  '   /* R8G8 images have a special tiled layout'),
        'FDL_INIT': between(image, '      struct fdl_explicit_layout plane_layout;',
                            '      if (TU_DEBUG(LAYOUT))'),
        'MESA_FALLBACK': between(fallback, '   uint32_t gmsm =', '#endif'),
        'HAL_FOURCC': 'static int' + function(internal, 'get_fourcc_from_hal_format'),
        'GRALLOC': 'static int' + function(gralloc, 'u_gralloc_get_buffer_basic_info'),
        'ANDROID': 'static VkResult' + function(android, 'vk_gralloc_to_drm_explicit_layout'),
        'ANB': between(image, '      result = tu_radix_android_layout(device, image,', '\n   } else'),
        'ALIAS': between(image, '   VkImageCreateInfo local = *img->vk.android_deferred_create_info;',
                         '   if (result != VK_SUCCESS)'),
        'DEDICATED': between(device, '      VkImageCreateInfo local = *mem->image->vk.android_deferred_create_info;',
                             '      if (result == VK_SUCCESS && mem->image->total_size'),
    }
    source = Path(__file__).with_name('display.cc.in').read_text()
    for key, value in fragments.items():
        assert '// ' + key in source
        source = source.replace('// ' + key, value)
    return source


def render_ir3(mesa):
    p = mesa / 'src/freedreno/ir3'

    def body(path, name):
        s = (p / path).read_text()
        a = s.index('\n' + name + '(')
        return s[a:s.index('\n}', a) + 2]
    return (Path(__file__).with_name('devices.c.in').read_text()
            .replace('// CAPACITY', body('../vulkan/tu_device.cc', 'radix_gmem_policy'))
            .replace('// PARSE', body('tests/delay.c', 'parse_asm'))
            .replace('// TEX_TYPE', body('ir3_compiler_nir.c', 'get_tex_dest_type')))


def configure(mesa, host, build):
    check_ahb_size(mesa)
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
    ir3 = host / 'src/freedreno/ir3'
    (ir3 / 'radix_ir3.c').write_text(render_ir3(mesa))
    project = ir3 / 'meson.build'
    if 'radix_ir3.c' not in project.read_text():
        with project.open('a') as f:
            f.write("""
executable('radix_ir3', 'radix_ir3.c', link_with: libfreedreno_ir3,
  dependencies: [idep_mesautil, idep_nir], include_directories: [inc_freedreno, inc_include, inc_src])
""")
    pins = json.loads((ROOT / 'upstream.json').read_text())
    os.environ.update(MESA_GIT_SHA1_OVERRIDE=pins['mesa'],
                      MESON_PACKAGE_CACHE_DIR=str(ROOT / 'sources/wraps'))
    # Softpipe enables full native NIR for IR3 instead of nir_stub. Android is separate.
    if not (build / 'build.ninja').exists():
        subprocess.run(['meson', 'setup', build, host, '-Dplatforms=', '-Dglx=disabled',
                        '-Degl=disabled', '-Dgallium-drivers=softpipe', '-Dvulkan-drivers=',
                        '-Dtools=freedreno', '-Dllvm=disabled', '-Dgbm=disabled',
                        '-Dopengl=true', '-Dgles1=disabled', '-Dgles2=disabled',
                        '-Dvideo-codecs=', '--buildtype=debug', '--wrap-mode=nodownload'],
                       check=True)
    targets = ['src/freedreno/fdl/' + x for x in ('fd6_layout', 'radix_layout')]
    targets.append('src/freedreno/ir3/radix_ir3')
    subprocess.run(['ninja', '-C', build, '-j', os.getenv('BUILD_JOBS', '4'), *targets],
                   check=True)
    for target in targets:
        subprocess.run([build / target], check=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        configure(Path(sys.argv[1]).resolve(), Path(tmp)/'host', Path(tmp)/'build')
