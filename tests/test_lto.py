"""Exercise the A840 lookup branches from a patched Mesa tree using deterministic test doubles.

Usage: python test_lto.py path/to/work/android/mesa
Requires Python 3.10+ and a host C++17 compiler. No GPU or Vulkan loader is used.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def between(src, start, stop):
    i = src.index(start)
    return src[i:src.index(stop, i)]


def generate(mesa):
    source = mesa / "src/freedreno/vulkan"
    device = (source / "tu_device.cc").read_text()
    s = (source / "tu_pipeline.cc").read_text()
    mesh = "bool has_mesh = stage_infos[MESA_SHADER_MESH]" in s
    return (Path(__file__).with_name("lookup.cc.in").read_text()
            .replace("// DEVICE", between(device, "device->a840_defer_lto_nir =", "\n"))
            .replace("// HASH", between(s, "static void\ntu_hash_stage(", "static struct tu_shader *\ntu_pipeline_cache_lookup("))
            .replace("// ARRAYS", between(s, "const struct tu_serialized_nir *nir[ARRAY_SIZE(stage_infos)]", "   nir_shader *post_link_nir"))
            .replace("// IMPORT", between(s, "   if (builder->create_flags &\n       VK_PIPELINE_CREATE_2_LINK_TIME_OPTIMIZATION_BIT_EXT)", "   if (builder->state &"))
            .replace("// LOOKUP", between(s, "   unsigned char pipeline_blake3[BLAKE3_KEY_LEN];\n   tu_hash_shaders", "      if (result != VK_SUCCESS)"))
            .replace("// FAILURE", between(s, "fail_lookup:", "\n}\n"))
            .replace("MESH_AVAILABLE", str(int(mesh))))


def generate_ownership(mesa):
    source = mesa / "src/freedreno/vulkan"
    s = (source / "tu_pipeline.cc").read_text()
    shader = (source / "tu_shader.cc").read_text()
    mesh = "bool has_mesh = stage_infos[MESA_SHADER_MESH]" in s
    return (Path(__file__).with_name("ownership.cc.in").read_text()
            .replace("// COMPILE_FAIL", between(shader, "fail:\n   ralloc_free(mem_ctx);", "\n}\n"))
            .replace("// CACHED", between(s, "      uint32_t cached_stages = 0;", "      result = tu_compile_shaders("))
            .replace("// INSERT", between(s, "      if (retain_nir) {\n         nir_shaders =\n            tu_nir_shaders_init(", "\ndone:"))
            .replace("// FAILURE", between(s, "fail_lookup:", "\n}\n"))
            .replace("MESH_AVAILABLE", str(int(mesh))))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for root in sys.argv[1:]:
        print(root, flush=True)
        for name, make in (("lookup", generate), ("ownership", generate_ownership)):
            code = make(Path(root))
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / (name + ".cc")
                f.write_text(code)
                exe = f.with_suffix(".exe")
                if shutil.which("cl"):
                    args = ["cl", "/std:c++17", "/EHsc", "/nologo", "/Fe:" + str(exe), str(f)]
                else:
                    args = ["c++", "-std=c++17", "-O2", str(f), "-o", str(exe)]
                subprocess.run(args, cwd=tmp, check=True)
                subprocess.run([str(exe)], cwd=tmp, check=True)
