# Radix v1.3.1

Aftty의 Android ARM64용 Mesa Turnip Vulkan 드라이버입니다. Adreno 840과 KGSL 커널을 우선 대상으로 합니다. Android 11(API 30) 이상에서 사용자 GPU 드라이버를 불러올 수 있는 앱에 적용합니다.

**v1.3.1 출시 후보** · 로더 개정 12 · [빌드와 검증](#빌드와-검증) · [이전 정식판 v1.2.1](https://github.com/Aftty/Radix/releases/tag/v1.2.1)

## 설치와 복구

1. 사용 중인 드라이버를 보관하고 앱의 사용자 GPU 드라이버 메뉴에서 `Radix-v1.3.1-Android.zip`을 압축 그대로 가져오세요.
2. **Radix v1.3.1**을 선택한 뒤 앱을 완전히 종료하고 다시 시작하세요. 드라이버 정보의 `Radix 1.3.1`을 확인하세요.
3. 첫 화면과 미션 진입, 백그라운드 복귀, 화면 재생성을 확인하세요. 검은 화면이나 색 타일, 멈춤이 생기면 [v1.2.1 ZIP](https://github.com/Aftty/Radix/releases/download/v1.2.1/Radix-v1.2.1-Android.zip) 또는 HITMAN 화면이 확인된 [dev.3 ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)을 다시 선택하고 앱을 재시작하세요. 게임 데이터는 그대로 두세요.

## v1.3.1 변경점

- **DXVK 게임이 검은 화면에서 멈춤** — 윈레이터 계열 앱의 화면 레이어가 모든 세마포어에 `SYNC_FD` 내보내기를 붙이면, 드라이버가 DXVK의 타임라인 세마포어 생성을 거부했습니다. DXVK는 `Failed to create timeline semaphores`로 끝납니다. 이제 타임라인 세마포어에서는 쓸 수 없는 이 요청만 무시하고 만듭니다. 원인은 [Winlator-Ludashi 이슈 745](https://github.com/StevenMXZ/Winlator-Ludashi/issues/745)에 보고됐습니다.
- **여러 펜스 중 하나를 기다릴 때의 오류** — KGSL에서 아직 제출되지 않은 펜스가 섞여 있으면 바로 시간 초과를 돌려주거나, 나중에 제출된 펜스가 끝난 것을 놓쳤습니다. 제출될 때까지 기다리고 새로 제출된 펜스도 확인합니다.

## v1.3.0 변경점

### 화면 깨짐과 멈춤

- **Adreno 8xx** — 디스크립터를 바꾼 뒤 캐시를 비우는 명령이 8xx에 없는 레지스터를 썼습니다. 명령 버퍼 시작, 세트 바인딩, 3D 복사에서 8xx용 레지스터를 씁니다. NV12 같은 다중 평면 텍스처의 압축 정보 간격도 설정합니다.
- **Adreno 7xx** — 렌더 백엔드 레지스터를 렌더 스레드에서만 씁니다. 비닝 스레드에서 쓰면 GPU 오류가 날 수 있습니다.
- **Adreno 725·730·735** — 정점·컴퓨트 셰이더의 디스크립터 미리 읽기와 분기가 있는 early preamble을 끕니다(Mesa MR 45752).
- **Adreno 7xx 셰이더** — 상수를 256개 넘게 쓰는 정점·테셀레이션·지오메트리 셰이더에서 early preamble을 끕니다(Mesa 이슈 12957).
- **Adreno 750** — 압축 이미지를 정수 형식과 다른 형식으로 함께 볼 때 압축 표식(MUTABLEEN)을 켭니다.
- **앱이 바로 종료되는 조건** — 레이아웃이 없는 디스크립터 세트, 꺼진 논리 연산에 남은 값, 컴파일할 수 없는 셰이더, 4 GiB를 넘는 이미지를 오류 없이 처리하거나 Vulkan 오류로 돌려줍니다.
- **메모리** — 힙 사용량을 먼저 예약하고 커널에 요청합니다. 여러 스레드가 동시에 할당해도 한도를 넘지 않습니다. 할당이 중간에 실패했을 때 커널 버퍼가 남거나 해제한 버퍼를 다시 쓰던 경로도 고쳤습니다.
- **레이 쿼리를 쓰는 앱** — 가속 구조를 만들거나 복사한 뒤 앱의 컴퓨트 디스크립터 세트 연결이 끊길 수 있었습니다. 세트를 7개 넘게 선언한 파이프라인에서 생깁니다.
- **구형 커널의 화면 버퍼** — A840에서 `fstat`이 크기를 돌려주지 않는 버퍼를 거부하지 않고 `lseek`으로 확인합니다.

### 끊김과 CPU 사용량

- **셰이더 디스크 캐시** — 앱이나 로더가 `MESA_SHADER_CACHE_DIR` 또는 `XDG_CACHE_HOME`으로 폴더를 지정하면 자동으로 켜집니다. 이전에는 `MESA_SHADER_CACHE_DISABLE=false`도 필요했습니다. `true`로 끕니다.
- **A840 전용이던 기능 확대** — 연속 바인딩 묶기, 링크한 셰이더의 NIR 재사용, 256 KiB 파이프라인 블록을 다른 GPU에서도 씁니다. 메모리 예산의 100 ms 간격 조회는 7xx와 8xx에 적용됩니다.
- **큰 셰이더** — 분기 제거를 한 번에 처리해 컴파일 시간을 줄입니다(Mesa 2f8478ce0).

### v1.2.1 이후의 화면 수정

- **DXVK·VKD3D-Proton** — Mesa의 `android-strict` 기본값 때문에 드라이버가 지원하는 확장 24개가 목록에서 빠졌습니다. 그중 `VK_KHR_load_store_op_none`, `VK_KHR_maintenance5`, `VK_KHR_maintenance6`은 DXVK 3.2.1의 필수 확장이어서 `No adapters found`로 끝났습니다. Android 빌드에서 이 필터를 끕니다.
- **화면 버퍼** — 배치 정보가 없는 전용 AHB에 CPU 접근 용도가 있으면 UBWC로 가정하지 않고 LINEAR로 가져옵니다. Galaxy S26 Ultra의 64×64 RGBA8 버퍼(16,384바이트)가 `VK_ERROR_INVALID_EXTERNAL_HANDLE`로 거부되던 조건을 호스트에서 재현했습니다. 명시된 배치와 Mapper 5 정보가 우선합니다.

### 검증 범위

모든 변경은 PC에서 명령 스트림과 메모리 동작으로 확인했습니다. **실제 휴대전화에서는 아직 실행하지 않았습니다.** Galaxy S26 Ultra에서 HITMAN 화면이 정상이라는 사용자 보고는 dev.3에 해당합니다. 시험한 GPU와 결과는 [v1.3.1](docs/1.3.1-validation.md)과 [v1.3.0](docs/1.3-validation.md) 검증 기록에 있습니다.

## 주요 옵션

앱을 시작하기 전에 환경변수로 설정합니다. 환경변수를 쓸 수 없으면 Android 속성으로 지정합니다. 이름을 소문자로, `_`를 `.`으로 바꾸고 앞에 `debug.mesa.`을 붙입니다. `MESA_`로 시작하는 이름은 `debug.`만 붙입니다. 예: `debug.mesa.tu.cs.reclaim`, `debug.mesa.shader.cache.disable`.

| 옵션 | 기본값 | 동작 |
| --- | --- | --- |
| `MESA_SHADER_CACHE_DISABLE=true` | 꺼짐 | 셰이더 디스크 캐시를 끕니다. |
| `TU_A840_BATCH_BINDINGS=0` | 켜짐 | 바인딩할 때마다 표를 기록합니다. 이름과 달리 모든 GPU에 적용됩니다. |
| `TU_A840_BUDGET_RESERVE=0` | 켜짐 | 메모리 예산에서 물리 메모리의 1/8을 비워 두지 않습니다. 이름과 달리 7xx와 8xx에 적용됩니다. |
| `TU_CS_RECLAIM=0` | 켜짐 | 큰 명령 스트림 버퍼를 회수하지 않습니다. |
| `TU_A840_UBWC_REQUEST=1` | 꺼짐 | 별도 할당 훅을 쓰는 로더에서 압축 화면 버퍼를 요청합니다. |
| `TU_SSBO_OFFSET_WRAP=1` | 꺼짐 | SSBO의 32비트 바이트 오프셋 순환을 지킵니다. 셰이더 캐시 키가 달라집니다. |
| `TU_A810_SHORT_GMEM_SYSMEM=1`, `TU_A829_SHORT_GMEM_SYSMEM=1` | 꺼짐 | GMEM 용량이 부족한 810·829에서 SYSMEM을 씁니다. |
| `TU_A83X_CP2077_SPLIT=1` | 꺼짐 | 830·831에서 조건에 맞는 Cyberpunk2077.exe 드로우만 나눕니다. |

`TU_A840_`으로 시작하는 나머지 옵션은 실험용이며 모두 기본 꺼짐입니다. Adreno 845·850은 등록하지 않았습니다. 앱의 FPS 제한, 프레임 생성, 발열 보호 설정은 바꾸지 않습니다.

## 빌드와 검증

Mesa 27.0.0-devel `378259423449d7b45f335ae4c6b4b7d10ba61549`와 NDK r26d `26.3.11579264`를 사용합니다. [고정 입력](upstream.json)을 확인하고 원본 `sources/mesa`는 그대로 두세요. [패치 목록](patches/series.json)의 56개 패치는 작업 사본에 순서대로 적용됩니다.

Linux x86-64에서 C/C++17 컴파일러, Git, curl, pkg-config, binutils, flex, bison, m4, glslangValidator 15.1.0, zlib·libdrm·libarchive·libxml2·Lua 5.4 개발 패키지, Python 3.10 이상과 Meson, Ninja, Mako, PyYAML, packaging이 필요합니다. lxml과 spirv-val이 있으면 추가 검사를 수행합니다.

[glslang 15.1.0](https://github.com/KhronosGroup/glslang/releases/tag/15.1.0)의 `glslangValidator`를 PATH 앞에 두세요. `glslangValidator --version`의 첫 줄에서 `Glslang Version: 11:15.1.0`을 확인하세요. 패키지 이름과 실행 파일의 버전이 다를 수 있습니다. 같은 소스라도 16.7.0으로 컴파일하면 내장 SPIR-V와 ZIP 해시가 달라집니다. 빌드는 15.1.0을 요구하며 Android 빌드에 사용한 실행 파일의 버전을 ZIP의 `BUILD.txt`에 기록합니다.

전체 소스 압축본에는 Mesa와 Expat 입력이 포함됩니다. 오프라인에서는 압축을 푼 디렉터리에서 실행하세요. Git으로 내려받은 경우 첫 실행에 원본을 가져옵니다.

```sh
set -euo pipefail
test -d sources/mesa || bash scripts/fetch.sh
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
BUILD_JOBS=4 bash build.sh
unzip -t dist/Radix-v1.3.1-Android.zip
sha256sum dist/Radix-v1.3.1-Android.zip
```

이 소스에서 `python3 tests/check_zip.py /path/to/Radix-v1.3.1-Android.zip`으로 후보 패키지도 확인할 수 있습니다. 두 작업 트리에서 독립적으로 빌드한 ZIP의 SHA-256을 대조하세요. 호스트 시험에는 Mesa의 no-op DRM shim을 사용합니다. 휴대전화의 실제 GPU 실행과 화면 출력은 기기에서 따로 확인해야 합니다.

이전 기록은 [v1.2.0](docs/1.2-validation.md), [dev.4](docs/1.1-dev4-validation.md), [dev.3](docs/1.1-validation.md), [dev.1과 dev.2](docs/1.1-handoff.md), [r2](https://github.com/Aftty/Radix/blob/v1.0.0-r2-credits/README.md)에서 확인할 수 있습니다.

## Credits

Special thanks to the [Droid-Deck team](https://github.com/Droid-Deck/Drivers) and everyone who contributed to [DD-Turnip](https://github.com/Droid-Deck/Drivers/releases/tag/DD-Turnip-v1.9.0). Your Android patches and build scripts made the first release of Radix possible.

DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. 여러분이 공개한 Android 패치와 빌드 스크립트 덕분에 Radix의 첫 버전을 출시할 수 있었습니다.

Thank you to the Mesa and Freedreno developers for continuing to build and maintain Turnip. See [the credits](CREDITS.txt) and [project history](NOTICE).

## License

Radix changes use GPL-3.0-only. Third-party components retain their original licenses. Keep [LICENSE](LICENSE), [NOTICE](NOTICE) and the matching source archive with this release.
