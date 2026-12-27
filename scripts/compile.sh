#!/usr/bin/env bash
# DD-Turnip build recipe adapted for Radix by Aftty, 2026-12-27. See NOTICE.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
work=$1
out=$2
ndk="${ANDROID_NDK_HOME:?Set ANDROID_NDK_HOME}/toolchains/llvm/prebuilt/linux-x86_64/bin"
api=34
mkdir -p "$out"
export MESA_GIT_SHA1_OVERRIDE=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["mesa"])' "$root/upstream.json")
export MESON_PACKAGE_CACHE_DIR="$root/sources/wraps"
export LDFLAGS="-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384"
export PYTHONDONTWRITEBYTECODE=1
cp -a "$root/sources/mesa" "$work/mesa"
git -C "$work/mesa" init -q
python3 "$root/scripts/apply_patches.py" android "$work/mesa" 2>&1 | tee "$work/patch.log"

cat > "$work/cross.ini" <<INI
[binaries]
ar = '$ndk/llvm-ar'
c = ['$ndk/aarch64-linux-android$api-clang']
cpp = ['$ndk/aarch64-linux-android$api-clang++', '-fno-exceptions', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables', '--start-no-unused-arguments', '-static-libstdc++', '--end-no-unused-arguments']
c_ld = '$ndk/ld.lld'
cpp_ld = '$ndk/ld.lld'
strip = '$ndk/llvm-strip'
pkg-config = ['env', 'PKG_CONFIG_LIBDIR=$ndk/pkg-config', '/usr/bin/pkg-config']

[host_machine]
system = 'android'
cpu_family = 'aarch64'
cpu = 'armv8'
endian = 'little'
INI

cat > "$work/native.ini" <<INI
[binaries]
c = '$ndk/clang'
cpp = '$ndk/clang++'
ar = '$ndk/llvm-ar'
strip = '$ndk/llvm-strip'
c_ld = '$ndk/ld.lld'
cpp_ld = '$ndk/ld.lld'
INI

flags="-D__ANDROID__ -Wno-error -Wno-deprecated-declarations -Wno-incompatible-pointer-types-discards-qualifiers -Wno-incompatible-pointer-types"
CFLAGS="$flags" CXXFLAGS="$flags" meson setup "$work/build" "$work/mesa" \
  --cross-file "$work/cross.ini" --native-file "$work/native.ini" --prefix "$work/install" \
  --wrap-mode=nodownload -Dbuildtype=release -Dstrip=true -Dplatforms=android -Dplatform-sdk-version=36 -Dandroid-stub=true \
  -Dandroid-libbacktrace=disabled -Dgallium-drivers= -Dvulkan-drivers=freedreno -Dvulkan-beta=true \
  -Dfreedreno-kmds=kgsl -Degl=disabled -Dvideo-codecs=
ninja -C "$work/build" -j "${BUILD_JOBS:-$(nproc)}" install
cp "$work/install/lib/libvulkan_freedreno.so" "$out/"
