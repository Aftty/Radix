# Radix

Radix is a Mesa Turnip Vulkan driver for Android ARM64 apps that support custom drivers through AdrenoTools. It includes Adreno 840 tuning and opt-in rendering diagnostics.

**[Download Radix v1.0.0 for Android](https://github.com/Aftty/Radix/releases/download/v1.0.0/Radix-v1.0.0-Android.zip)** · [Release notes and checksums](https://github.com/Aftty/Radix/releases/tag/v1.0.0) · [Complete source](https://github.com/Aftty/Radix/releases/download/v1.0.0/Radix-v1.0.0-source.tar.xz)

## Install

1. Keep your previous driver available for rollback.
2. In the app's GPU driver settings, import **Radix-v1.0.0-Android.zip** without extracting it.
3. Select **Radix v1.0.0** and restart the app. Leave all experimental options unset for the first run.
4. If the app fails to start or renders incorrectly, return to the system driver or the previous working driver.

The app loads the driver for its own process. Installation requires no system partition changes.

## Compatibility

| Requirement | v1.0.0 |
| --- | --- |
| OS and architecture | Android 11 or later (package minimum API 30), ARM64 process. ELF load segments support 16 KiB alignment. |
| GPU and kernel | A recognized Qualcomm Adreno GPU with a compatible KGSL kernel interface. The main target is Adreno 840. |
| Host app | Must support custom Vulkan drivers and provide the necessary Android loader integration. |
| Other devices | Detection uses GPU IDs. Other phones with Adreno 840 may work. Some Adreno 6xx, 7xx and 8xx models have driver paths, but support depends on the exact chip, firmware and app. |
| Unsupported | Mali, Immortalis, Xclipse, PowerVR, 32-bit apps and system-wide installation. |

**Hardware testing is pending.** A driver path or a successful import does not establish game compatibility. No FPS, thermal or visual improvement is claimed.

## What's included

Radix v1.0.0 uses Mesa 27.0.0-devel at `3782594234` and the Android patches from [DD-Turnip v1.9.0](https://github.com/Droid-Deck/Drivers/releases/tag/DD-Turnip-v1.9.0). It omits the upstream compositor allocator integration. The [ordered patch list](patches/series.json) contains 34 upstream entries and 17 Radix changes.

- A840 pipeline allocation and shader-cache handling, plus common Turnip fixes for allocation failures.
- Optional LRZ, GMEM, shader and render-pass diagnostics. Rendering and performance experiments are disabled by default.
- An Android-only build and a flat ZIP with notices, driver metadata and a single ARM64 library.

For an app already forcing SYSMEM, compare the default settings against `TU_A840_SYSMEM_FAST=1` on the same scene. Restart the process after changing any option. Use `TU_A840_TRACE_PASS=1` separately to record render passes. Logging can change timings.

## 한국어 설치 안내

앱의 사용자 GPU 드라이버 메뉴에서 **Radix-v1.0.0-Android.zip**을 압축 그대로 가져온 뒤 **Radix v1.0.0**을 선택하고 앱을 다시 시작하세요. 첫 실행은 추가 옵션 없이 진행하세요. 문제가 생기면 기본 드라이버나 이전 버전으로 돌아가세요.

기기 모델명 대신 GPU ID를 확인합니다. Adreno 840을 탑재한 다른 기기에서도 Android ARM64, KGSL, 앱의 사용자 드라이버 지원 조건이 맞으면 사용할 수 있습니다. 기기별 실측 결과는 아직 없습니다.

## Build from source

The **Radix-v1.0.0-source.tar.xz** release asset contains the full source tree with Mesa and Expat. GitHub's automatically generated archives contain the project files only.

Use Linux x86-64 with Android NDK **r26d**, Python 3.10+, Meson (tested with 1.13.1), Mako, PyYAML, packaging, Ninja, Git, binutils, pkg-config, flex, bison, glslangValidator and a host C++17 compiler. The toolchain targets Android API 34 and uses Mesa's Android stubs. The package minimum follows the imported bionic symbol versions.

```sh
tar -xf Radix-v1.0.0-source.tar.xz
cd Radix-v1.0.0
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
BUILD_JOBS=4 bash build.sh
python3 -m unittest discover -s tests
```

The build works offline once the toolchain and host dependencies are installed. From a Git checkout, first run `bash scripts/fetch.sh` with Git and curl available. This fetches the pinned Mesa revision and checks the Expat inputs against the Meson wrap hashes.

The output is `dist/Radix-v1.0.0-Android.zip`. The build checks patch order, reverse applicability of local patches, allocator behavior, shader ownership, render-pass keys, Android ABI, ELF alignment and ZIP integrity. To verify a downloaded release, put the Android ZIP, full source archive and SHA256SUMS together and run `sha256sum -c SHA256SUMS`.

## Licensing

The combined driver and Radix changes are provided under [GNU GPL version 3](LICENSE). Mesa and its components retain their own copyright and license notices. See [NOTICE](NOTICE) for modification dates, upstream credits and links. Radix is an independent project.
