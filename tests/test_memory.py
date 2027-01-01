"""Run the patched heap and budget functions against a host-side fake BO backend."""
from pathlib import Path
import subprocess
import sys
import tempfile


def generate(mesa):
    device = (mesa / "src/freedreno/vulkan/tu_device.cc").read_text()
    vk = (mesa / "src/vulkan/runtime/vk_physical_device.h").read_text()

    def function(name, source=device):
        start = source.index("\n" + name + "(") + 1
        return source[start:source.index("\n}", start) + 2]

    cs = (mesa / 'src/freedreno/vulkan/tu_cs.cc').read_text()
    reset = cs[cs.index('#define TU_CS_RECLAIM_RESETS'):cs.index('\n}', cs.index('\ntu_cs_reset_bos(')) + 2]
    code = Path(__file__).with_name("memory.cc.in").read_text()
    return (code.replace("// RESET_BOS", reset)
            .replace("// RESERVE", function("radix_init_budget"))
            .replace("// BUDGET", function("vk_physical_device_heap_budget", vk))
            .replace("// AVAILABLE", function("radix_available_bytes"))
            .replace("// QUERY", function("tu_get_budget_memory"))
            .replace("// TRY_ADD", function("tu_heap_try_add"))
            .replace("// ALLOCATE", function("tu_alloc_heap_bo"))
            .replace("// CHARGE", function("tu_add_to_heap"))
            .replace("// LAZY", function("tu_allocate_lazy_memory"))
            .replace("// DESTROY", function("_tu_destroy_memory"))
            .replace("// COMMITTED", function("tu_GetDeviceMemoryCommitment"))
            .replace("// MSRTSS", function("tu_get_msrtss_temporary")))


def generate_kgsl(mesa):
    source = (mesa / "src/freedreno/vulkan/tu_knl_kgsl.cc").read_text()

    def between(first, last):
        start = source.index(f"\n{first}(struct tu_device *dev,")
        # The forward declaration of kgsl_bo_finish() is a single line.
        start = source.rindex("\n", 0, start) + 1
        return source[start:source.index(f"\n{last}(", start)].rpartition("\n")[0] + "\n"

    code = Path(__file__).with_name("kgsl.cc.in").read_text()
    return (code.replace("// ALLOCATE", between("kgsl_bo_user_map", "kgsl_bo_init_dmabuf"))
            .replace("// FINISH", between("kgsl_bo_finish", "kgsl_sparse_vma_finish")))


def generate_kgsl_sync(mesa):
    source = (mesa / "src/freedreno/vulkan/tu_knl_kgsl.cc").read_text()
    code = Path(__file__).with_name("kgsl_sync.cc.in").read_text()
    start = source.index("\nenum kgsl_syncobj_state {")
    return code.replace("// SYNC", source[start:source.index("\nstatic VkResult\nkgsl_syncobj_export(")])


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 tests/test_memory.py MESA_DIR ...")
    for directory in sys.argv[1:]:
        mesa = Path(directory)
        with tempfile.TemporaryDirectory() as tmp:
            for name, code in (("memory", generate(mesa)), ("kgsl", generate_kgsl(mesa)),
                               ("kgsl_sync", generate_kgsl_sync(mesa))):
                src = Path(tmp) / f"{name}.cc"
                src.write_text(code)
                exe = src.with_suffix(".test")
                subprocess.run(["c++", "-std=c++17", "-O2", "-pthread", "-I", mesa / "include",
                                "-I", mesa / "src/freedreno/vulkan", src, "-o", exe], check=True)
                subprocess.run([exe], check=True)
            print(directory, "heap, lazy allocation and memory budget checks passed")
