# SPDX-License-Identifier: GPL-3.0-only
"""Run the patched Turnip on Mesa's no-op Freedreno DRM shim and check the
command stream it records.

The driver is built for the host with the MSM backend and assertions. No GPU
executes the stream, so this shows what the driver asks the GPU to do and
nothing about the picture, speed or the KGSL backend.

usage: python3 tests/test_driver.py MESA_DIR [BUILD_DIR]
"""
from pathlib import Path
import gzip
import struct
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import android

HERE = Path(__file__).with_name('driver')
CHIPS = {'A840': 'ffff44050A31', 'A840 2-slice': 'ffff44050A21',
         'A830': '44050001', 'A740': '43050a01', 'A630': '6030001'}
# Device creation and a color/depth/color sequence for the remaining IDs.
EXTRA = {'A810': '44010000', 'A812': '44010200', 'A825': '44030000',
         'A829 A00': '44030a00', 'A829 A20': '44030a20', 'A829 fuse': 'ffff44030a00',
         'A830 rev0': '44050000', 'A831': '44050100'}
LIBRARY = 'src/freedreno/vulkan/libvulkan_freedreno.so'
SHIM = 'src/freedreno/drm-shim/libfreedreno_noop_drm_shim.so'
DUMP = 'src/freedreno/decode/cffdump'
SHADERS = [('full.vert', 'full.vert', ()), ('color.frag', 'color.frag', ()),
           ('empty.comp', 'empty.comp', ()), ('mrt.frag', 'mrt.frag', ()),
           ('prefetch.comp', 'prefetch.comp', ()), ('binding.vert', 'binding.vert', ()),
           ('sets023.comp', 'sets.comp', ('A=0', 'B=2', 'C=3')),
           ('sets012.comp', 'sets.comp', ('A=0', 'B=1', 'C=2')),
           ('sets039.comp', 'sets.comp', ('A=0', 'B=3', 'C=9', 'D=4')),
           ('sets1.vert', 'sets.vert', ('B=1',)), ('sets9.vert', 'sets.vert', ('B=9',)),
           ('sets0.frag', 'sets.frag', ('A=0',)),
           *((f'wrap{n}.comp', 'wrap.comp', (f'TYPE={t}', f'INDEX={i}', f'MEMBER={m}'))
             for n, t, i, m in (('4', 'uint', '0x40000003u', ''), ('12', 'Three', '0x15555556u', '.a'),
                                ('64', 'uint64_t', '0x20000001u', ''), ('dyn', 'uint', 'dst.value[0]', '')))]
OPTIONS = {'buildtype': 'debugoptimized', 'platforms': '', 'glx': 'disabled', 'egl': 'disabled',
           'gallium-drivers': '', 'vulkan-drivers': 'freedreno', 'freedreno-kmds': 'msm',
           'tools': 'freedreno,drm-shim', 'llvm': 'disabled', 'gbm': 'disabled', 'opengl': 'false',
           'gles1': 'disabled', 'gles2': 'disabled', 'video-codecs': '', 'wrap_mode': 'nodownload',
           'cpp_args': '''['-DRADIX_BUILD_VERSION="host-test"']'''}
# Mesa defaults android-strict to true. It then hides every extension that the
# CTS of the SDK version does not know. Filter the host driver the same way.
if android.OPTIONS.get('android-strict', 'true') != 'false':
    FILTER = f"'-DMESA_ANDROID_STRICT', '-DANDROID_API_LEVEL={android.OPTIONS['platform-sdk-version']}'"
    OPTIONS['c_args'] = f'[{FILTER}]'
    OPTIONS['cpp_args'] = OPTIONS['cpp_args'].replace(']', f', {FILTER}]')


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def build(mesa, out):
    # Archive timestamps before 1980 or after 2038 break the register headers.
    for f in (mesa / 'src/freedreno/registers/adreno').glob('*.xml'):
        os.utime(f)
    if not (out / 'build.ninja').is_file():
        subprocess.run(['meson', 'setup', out, mesa, *(f'-D{k}={v}' for k, v in OPTIONS.items())],
                       check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['ninja', '-C', out, '-j', os.getenv('BUILD_JOBS', '4'), LIBRARY, SHIM, DUMP],
                   check=True, stdout=subprocess.DEVNULL)


class Draw(dict):
    """Registers at a draw or dispatch, with the packets and shader
    instructions since the previous one."""
    def __init__(self, regs, count, packets, bases, code):
        super().__init__(regs)
        self.count, self.packets, self.bases, self.code = count, packets, bases, code


def parse(text):
    regs, packets, bases, code, draws, draw = {}, [], set(), [], [], None
    bindless = False
    for line in text.splitlines():
        opcode = re.match(r'\s+opcode: (CP_\w+)', line)
        reg = re.match(r'\s+([A-Z][A-Z0-9_]+(?:\[\w+\])?(?:[.]\w+)?): (.*)', line)
        count = re.match(r'\s+\{ NUM_INDICES = (\w+) \}|\s+\{ NGROUPS_X = (\w+) \}', line)
        if 'STATE_SRC = SS6_BINDLESS' in line:
            bindless = True
        elif bindless and (src := re.search(r'EXT_SRC_ADDR = (\w+)', line)):
            packets.append(f'bindless-{int(src[1], 0):x}')
            bindless = False
        if opcode:
            bindless = False
            packets.append(opcode[1])
            draw = opcode[1] if opcode[1].startswith(('CP_DRAW_', 'CP_EXEC_CS')) else None
            if draw and draw != 'CP_DRAW_INDX_OFFSET' and draw != 'CP_EXEC_CS':
                draws.append(Draw(regs, 0, packets, bases, code))
                packets, bases, code, draw = [], set(), [], None
        elif event := re.match(r'\s+event (\w+)', line):
            packets.append(event[1])
        elif count and draw:
            draws.append(Draw(regs, int(count[1] or count[2], 0), packets, bases, code))
            packets, bases, code, draw = [], set(), [], None
        elif reg:
            regs[reg[1]] = reg[2]
        elif re.match(r'\s+:\d:', line):
            code.append(line.partition('] ')[2])
            bases |= {int(n) for n in re.findall(r'[.]base(\d)', line)}
    return draws


class Runner:
    def __init__(self, build, tmp):
        self.build, self.tmp = build, tmp
        self.exe, self.spv = tmp / 'driver', tmp / 'spv'
        self.spv.mkdir()
        for name, source, defines in SHADERS:
            subprocess.run(['glslangValidator', '-V', '--target-env', 'vulkan1.3',
                            *('-D' + d for d in defines), HERE / 'shaders' / source,
                            '-o', self.spv / (name + '.spv')], check=True, stdout=subprocess.DEVNULL)

    def compile(self, mesa):
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-I', mesa / 'include',
                        HERE / 'driver.cc', '-o', self.exe, '-ldl', '-rdynamic'], check=True)

    def __call__(self, scenario, chip, dump=True, memory=None, **env):
        with tempfile.TemporaryDirectory(dir=self.tmp) as out:
            env = dict(os.environ, FD_CHIP_ID=(CHIPS | EXTRA)[chip], MESA_SHADER_CACHE_DISABLE='true',
                       FD_RD_DUMP='enable' if dump else '', FD_RD_DUMP_PATH=out, LD_PRELOAD=str(self.build / SHIM), **env)
            run = subprocess.run([self.exe, self.build / LIBRARY, self.spv, scenario],
                                 env=env, capture_output=True, text=True)
            check(run.returncode == 0, f'{scenario} on {chip}: {run.returncode} {run.stderr[-600:]}')
            draws = []
            for rd in sorted(Path(out).glob('*.rd')):
                text = subprocess.run([self.build / DUMP, '--no-color', rd], check=True,
                                      capture_output=True).stdout.decode(errors='replace')
                if memory is not None:
                    memory.update(rd_buffers(rd))
                draws += parse(text)
        return draws, run.stdout


def app_draws(draws):
    # vkCmdDraw in driver.cc uses 3, 6 and 9 vertices. Clears use 2 (rectangles).
    return {d.count: d for d in draws if d.count in (3, 6, 9)}


def address(value):
    m = re.search(r'ADDR = (\w+)', value)
    return int(m[1], 0) if m else None


def blend(run, chip):
    for mode in ('control', 'depth', 'same', 'static'):
        draws = app_draws(run('blend-' + mode, chip)[0])
        reg = next(k for k in draws[9] if k.startswith('RB_BLEND_CONSTANT_RED'))
        for n in (3, 9):
            check(float(draws[n][reg]) == 0.25, f'{chip} {mode}: draw {n} has {draws[n][reg]}')
        if mode == 'static':
            check(float(draws[6][reg]) == 0.125, f'{chip}: static blend constant')


def indirect(run, chip):
    # Mesa's invalidate code: A7xx indirect draws wait for the ME implicitly,
    # A8xx and the A6xx parts with the firmware quirk do not.
    packets = ['CP_WAIT_FOR_IDLE'] + ['CP_WAIT_FOR_ME'] * (not chip.startswith('A7'))
    for mode in ('same', 'split', 'suspend'):
        draws, _ = run('indirect-' + mode, chip)
        first = next(i for i, d in enumerate(draws) if 'CP_EXEC_CS' in d.packets)
        last = next(i for i, d in enumerate(draws) if any(p.startswith('CP_DRAW_INDIRECT') for p in d.packets))
        between = [p for d in draws[first + 1:last + 1] for p in d.packets]
        for packet in packets:
            check(packet in between, f'{chip} {mode}: no {packet} before the indirect draw')


def sets(run, chip):
    def slots(draw, stage):
        return {i: a for i in range(8)
                if (a := address(draw.get(f'SP_{stage}_BINDLESS_BASE[{hex(i) if i else 0}].DESCRIPTOR', '')))}

    reserved = 4 if chip.startswith('A6') else 7
    limits = run('sets-limit', chip, dump=False)[1]
    check(f'maxBoundDescriptorSets {reserved}\n' in limits, f'{chip}: changed public limit')
    dispatches = [d for d in run('sets-compute', chip)[0] if 'CP_EXEC_CS' in d.packets]
    check([d.count for d in dispatches] == [1, 2, 3], f'{chip}: dispatches')
    a, b, c = (slots(d, 'CS') for d in dispatches)
    for s in (a, b, c):
        # Allocated in reverse order, so set A has the highest address.
        check(s[0] > s[1] > s[2], f'{chip}: slots {s}')
        check([s[i] for i in range(3)] == [a[i] for i in range(3)], f'{chip}: slots changed')
    check(reserved not in a and reserved in b, f'{chip}: dynamic descriptors')
    check(dispatches[0].bases == {0, 1, 2}, f'{chip}: shader sets {dispatches[0].bases}')
    check(dispatches[1].bases == {0, 1, 2, reserved}, f'{chip}: shader sets {dispatches[1].bases}')
    for mode in ('cache', 'cache-reverse'):
        dispatches = [d for d in run('sets-' + mode, chip)[0] if 'CP_EXEC_CS' in d.packets]
        check([d.count for d in dispatches] == ([2] if mode == 'cache' else [1]),
              f'{chip} {mode}: missing dispatch')
        for d in dispatches:
            expected = {0, 1, 2} if d.count == 1 else {0, 2, 3}
            bound = slots(d, 'CS')
            check(d.bases == expected and expected <= bound.keys(),
                  f'{chip} {mode}: shader {d.bases}, bound {bound}, expected {expected}')
    for mode in ('graphics', 'library', 'independent', 'combined'):
        draw = app_draws(run('sets-' + mode, chip)[0])[3]
        s = slots(draw, 'GFX')
        check(0 in s and 1 in s and s[0] > s[1], f'{chip} {mode}: slots {s}')
        check(draw.bases == {0, 1}, f'{chip} {mode}: shader sets {draw.bases}')


def pipeline(run, chip):
    for kind in ('host', 'device'):
        run('library-' + kind, chip, dump=False)
    dispatches = [d for d in run('prefetch', chip)[0] if 'CP_EXEC_CS' in d.packets]
    check(len(dispatches) == 1, f'{chip}: no dynamic dispatch')
    preloads = [p for p in dispatches[0].packets if p.startswith('bindless-')]
    expected = ['bindless-40000000', 'bindless-40000010'] if chip == 'A630' else []
    check(preloads == expected, f'{chip}: dynamic UBO and SSBO preloads {preloads}')


def wrap(run, chip):
    """Element which a constant index beyond 4 GiB reads."""
    def element(draw):
        values = {}
        for ins in draw.code:
            if m := re.search(r'mov[.]u32u32 (r\d+[.]\w), (0x\w+|\d+)$', ins):
                values[m[1]] = int(m[2], 0)
            elif m := re.search(r'(?:isam|ldib)[^ ]*base1\S* (?:\S+\))?r\S+, (r\d+[.]\w)(?:[+](\d+))?,', ins):
                return values[m[1]] + int(m[2] or 0)
        raise AssertionError(f'{chip}: no load in {draw.code}')

    for name, index in (('wrap4', 3), ('wrap12', 2), ('wrap64', 2)):
        off, on = (run(name, chip, TU_SSBO_OFFSET_WRAP=v) for v in '01')
        check(element(off[0][-1]) == 0x40000000 + index, f'{chip} {name}: default')
        check(element(on[0][-1]) == index, f'{chip} {name}: wrap')
        check(off[1] != on[1], f'{chip}: the pipeline cache UUID does not depend on the option')
    off, on = (run('wrapdyn', chip, TU_SSBO_OFFSET_WRAP=v)[0][-1].code for v in '01')
    masks = [[i for i in c if re.search(r'(and|shl|shr)[.]b', i)] for c in (off, on)]
    check(len(masks[1]) > len(masks[0]), f'{chip}: no mask for a dynamic index {on}')


def mrt(run, chip):
    draws = app_draws(run('mrt', chip)[0])
    enable = [[int(re.search(r'COMPONENT_ENABLE = (\w+)', draws[n][f'RB_MRT[{i}].CONTROL'])[1], 0)
               for i in ('0', '0x1')] for n in (3, 6, 9)]
    check(enable[0][1] == 0xf and enable[1:] == [[1, 6], [0, 0xf]], f'{chip}: write masks {enable}')
    empty = draws[3]['RB_MRT[0].BUF_INFO']
    check('COLOR_FORMAT = 0 ' in empty and 'LOSSLESS' not in empty, f'{chip}: unused slot {empty}')
    # LRZ must not be written where some channels keep the old colour.
    check('| LRZ_WRITE' not in draws[6]['GRAS_LRZ_CNTL'], f'{chip}: LRZ write with a partial mask')


def lrz(run, chip):
    if chip.startswith('A6'):
        return    # No direction tracking by the GPU.
    for name in ('lrz', 'lrz-stencil'):
        stream = run(name, chip)[0]
        order = [i for i, d in enumerate(stream) if d.count in (3, 6, 9)]
        check(len(order) == 3, f'{chip}: draws')
        before = [[p for d in stream[a + 1:b + 1] for p in d.packets]
                  for a, b in zip([-1] + order, order)]
        control = [stream[i]['GRAS_LRZ_CNTL'] for i in order]
        for i in (0, 2):
            check('LRZ_CLEAR' in before[i], f'{chip} {name}: pass {i} has no fast clear')
        for i in (1, 2):
            check(any(e in before[i] for e in ('LRZ_CACHE_FLUSH', 'LRZ_FLUSH')),
                  f'{chip} {name}: no LRZ flush before pass {i} {before[i]}')
        check('DIR = LRZ_DIR_LE' in control[0] and 'DIR = LRZ_DIR_GE' in control[1]
              and 'DIR_WRITE' in control[1], f'{chip} {name}: direction {control}')
        check('DISABLE_ON_WRONG_DIR' in stream[order[1]].get('GRAS_LRZ_CNTL2', '') + control[1],
              f'{chip} {name}: a reversed comparison keeps LRZ')
        check(('| LRZ_WRITE' in control[0]) == (name == 'lrz'), f'{chip} {name}: LRZ write {control[0]}')


def extensions(run, chip):
    names = set(re.findall(r'^extension (\w+)$', run('translation-layers', chip, dump=False)[1], re.M))
    if chip.startswith('A840'):
        # Shader model 6.6 to 6.8 in VKD3D-Proton, and what DXVK uses if present.
        missing = {'VK_KHR_' + n for n in (
            'compute_shader_derivatives', 'shader_maximal_reconvergence', 'shader_quad_control',
            'shader_float_controls2', 'dynamic_rendering_local_read', 'index_type_uint8',
            'calibrated_timestamps', 'maintenance7', 'maintenance8', 'maintenance9',
            'unified_image_layouts')} - names
        check(not missing, f'{chip}: hidden {sorted(missing)}')


def memory(run, chip):
    for option in ('false', 'true'):
        out = run('memory', chip, dump=False, tu_expose_device_local_only_memory_type=option)[1]
        check('heaps 1\n' in out, f'{chip}: more than one heap for the same memory')
        types = [tuple(map(int, t)) for t in re.findall(r'type \d+ flags (\d+) allowed (\d) mapped (\d)', out)]
        for flags, allowed, mapped in types:
            check(flags & 1, f'{chip}: type without device-local flag')
            check(not allowed or mapped == (flags >> 1 & 1), f'{chip}: mapping differs from flags {flags}')
            check(allowed == (not flags & 16), f'{chip}: lazy type for a buffer')
        check(any(t[:2] == (1, 1) for t in types) == (option == 'true'), f'{chip}: device-local type {types}')


def reclaim(run, chip):
    # Autotune waits for fences that only a GPU writes, so its pool would grow.
    def measure(**env):
        return {k: int(v) for k, v in re.findall(r'^(\w+) (\d+)$', run('reclaim', chip, dump=False, TU_DEBUG='sysmem', **env)[1], re.M)}

    on, off = measure(), measure(TU_CS_RECLAIM='0')
    print(f"  {chip}: small {on['small']}, heavy {on['heavy']}, later {off['after']} -> {on['after']} bytes")
    check(off['after'] > off['heavy'] / 3, f'{chip}: TU_CS_RECLAIM=0 {off}')
    check(on['after'] < 2 * on['small'] and on['final'] < 2 * on['small'], f'{chip}: not returned {on}')
    check(on['release'] < 2 * on['small'], f'{chip}: explicit release {on}')
    check(on['steady'] <= off['steady'] and on['alternating'] <= off['alternating'] + 9,
          f'{chip}: BOs are not reused {on} {off}')
    check(on['failures'] >= 3, f'{chip}: no allocation failed')


def rd_buffers(path):
    # Mesa redump.h and tu_queue.cc write RD_GPUADDR followed by RD_BUFFER_CONTENTS.
    buffers = {}
    with gzip.open(path) as f:
        while header := f.read(8):
            kind, size = struct.unpack('<II', header)
            data = f.read(size)
            check(len(data) == size, 'truncated command dump')
            if kind == 3:
                lo, length, hi = struct.unpack('<III', data)
                base = (hi << 32) | lo
            elif kind == 12:
                check(size == length, 'incomplete BO')
                buffers[base] = data
    return buffers


def bindings(run, chip):
    def growth(mode, **env):
        output = run('bindings-' + mode, chip, dump=False, TU_DEBUG='sysmem', **env)[1]
        return int(re.search(r'^extra (\d+)$', output, re.M)[1])

    a840 = chip.startswith('A840')
    for mode in ('vb', 'ds'):
        before = growth(mode, TU_A840_BATCH_BINDINGS='0')
        after = growth(mode)
        forced = growth(mode, TU_A840_BATCH_BINDINGS='1')
        print(f'  {chip} {mode}: added live BO bytes {before} -> {after} (forced {forced})')
        check(after == forced and (after < before if a840 else after == before),
              f'{chip} {mode}: unexpected batching scope or allocation count')

    if not a840:
        return
    # BO capacity grows in steps. A smaller table footprint need not cross
    # an allocation boundary at every draw count.
    before = growth('ds-long', TU_A840_BATCH_BINDINGS='0')
    after = growth('ds-long')
    print(f'  {chip} ds 8192: added live BO bytes {before} -> {after}')
    check(after <= before, f'{chip}: increased dynamic BO use')
    for mode in ('vb', 'ds'):
        run('bindings-oom-' + mode, chip, dump=False, TU_DEBUG='sysmem')
    for debug in ('sysmem', 'gmem'):
        for option in ('0', '1'):
            memory = {}
            draws = run('bindings', chip, memory=memory, TU_DEBUG=debug,
                        TU_A840_BATCH_BINDINGS=option)[0]
            ctx = f'{chip} {debug} batch={option}'
            gfx = app_draws(draws)
            cs = [d for d in draws if 'CP_EXEC_CS' in d.packets]
            indexed = [d for d in draws if d.count == 12 and 'CP_DRAW_INDX_OFFSET' in d.packets]
            check(set(gfx) == {3, 6, 9} and indexed and [d.count for d in cs] == [1, 2, 1, 1], ctx)
            buf = int(gfx[3]['VFD_VERTEX_BUFFER[0].BASE'], 0) - 128

            def descriptors(draw, stage, ubo, ssbo):
                table = address(draw[f'SP_{stage}_BINDLESS_BASE[0x7].DESCRIPTOR'])
                for base, data in memory.items():
                    if base <= table and table + 128 <= base + len(data):
                        # A8xx byte addresses. Ignore the upper descriptor control bits.
                        actual = [struct.unpack_from('<Q', data, table - base + i)[0] & ((1 << 48) - 1)
                                  for i in (0, 64)]
                        check(actual == [buf + ubo, buf + ssbo], f'{ctx}: {stage} {actual}')
                        return
                raise AssertionError(f'{ctx}: missing descriptor storage')

            for count, offset, size, stride in ((3, 128, 512, 16), (6, 384, 768, 32), (9, 384, 768, 16)):
                d = gfx[count]
                values = [int(d['VFD_VERTEX_BUFFER' + k], 0) for k in
                          ('[0].BASE', '[0].SIZE', '[0].STRIDE', '[0x1].BASE', '[0x1].SIZE')]
                check(values == [buf + offset, size, stride, buf + 1024, 2048], f'{ctx}: {values}')
                check('VFD_VERTEX_BUFFER[0x7].BASE' not in d, f'{ctx}: reset VB leaked')
                descriptors(d, 'GFX', 512, 256 if count == 3 else 768)
            for d in indexed:
                check(int(d['VFD_VERTEX_BUFFER[0].BASE'], 0) == buf + 256, ctx)
                descriptors(d, 'GFX', 1280, 768)
            descriptors(cs[0], 'CS', 1536, 1792)
            descriptors(cs[1], 'CS', 2048, 1792)
            descriptors(cs[2], 'CS', 2304, 2560)
            descriptors(cs[3], 'CS', 2816, 3072)


CHECKS = [extensions, bindings, blend, indirect, mrt, lrz, memory, sets, pipeline, wrap, reclaim]


def main(mesa, out):
    build(mesa, out)
    with tempfile.TemporaryDirectory() as tmp:
        run = Runner(out, Path(tmp))
        run.compile(mesa)
        for chip in EXTRA:
            draws = app_draws(run('blend-depth', chip)[0])
            check(set(draws) == {3, 6, 9}, f'{chip}: incomplete draw sequence')
            reg = next(k for k in draws[9] if k.startswith('RB_BLEND_CONSTANT_RED'))
            check(float(draws[9][reg]) == 0.25, f'{chip}: lost blend constant')
        print('Device creation and color/depth/color commands passed on', ', '.join(EXTRA))
        for test in CHECKS:
            for chip in CHIPS:
                test(run, chip)
            print(f'{mesa} {test.__name__}: command stream checks passed on', ', '.join(CHIPS))


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    source = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        main(source, Path(sys.argv[2]).resolve())
    else:
        with tempfile.TemporaryDirectory() as directory:
            main(source, Path(directory))
