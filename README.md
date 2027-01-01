# Radix v1.2.1

Aftty의 Android ARM64용 Mesa Turnip Vulkan 드라이버입니다. Adreno 840과 KGSL 커널을 우선 대상으로 합니다. Android 11(API 30) 이상에서 사용자 GPU 드라이버를 불러올 수 있는 앱에 적용합니다.

**v1.2.1 출시 후보** · 로더 개정 10 · [빌드와 검증](#빌드와-검증) · [이전 정식판 v1.2.0](https://github.com/Aftty/Radix/releases/tag/v1.2.0)

## 설치와 복구

1. 사용 중인 드라이버를 보관하고 앱의 사용자 GPU 드라이버 메뉴에서 `Radix-v1.2.1-Android.zip`을 압축 그대로 가져오세요.
2. **Radix v1.2.1**을 선택한 뒤 앱을 완전히 종료하고 다시 시작하세요. 드라이버 정보의 `Radix 1.2.1`을 확인하세요.
3. 첫 화면과 미션 진입, 백그라운드 복귀, 화면 재생성을 확인하세요. 검은 화면이나 색 타일, 멈춤이 생기면 [v1.2.0 ZIP](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-Android.zip) 또는 HITMAN 화면이 확인된 [dev.3 ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)을 다시 선택하고 앱을 재시작하세요. 게임 데이터는 그대로 두세요.

## 변경점과 검증 범위

- **구형 커널** — AHB 속성 조회와 가져오기에서 `fstat`이 0 이하 크기를 돌려줄 때만 `lseek`으로 확인합니다. 읽을 수 있는 파일 위치는 복원하며, 현재 위치 조회를 지원하지 않는 구형 dma-buf는 0으로 되감습니다.
- **명령 버퍼** — 초기 용량을 기기 페이지 크기로 올림해 한 페이지짜리 autotune 펜스 버퍼의 반복 해제를 방지합니다. 큰 버퍼의 회수 조건은 유지합니다.
- **빌드** — Expat 예비 주소의 태그를 수정했습니다. glslang 15.1.0을 사용하며 패키지 검사에서 버전 누락과 불일치를 거부합니다.
- **화면 버퍼** — A840에서 Vulkan과 Android가 서로 다른 RGB 채널 순서나 비트 폭을 지정했을 때 구형 핸들의 플래그만으로 압축을 판단하던 경로를 차단했습니다. 정상 조합은 기존의 명시적 LINEAR·UBWC 정보와 Mapper 5, 크기 및 메모리 배치 검사를 사용합니다.
- **명령 기록** — dev.4의 A840 연속 바인딩 최적화를 유지했습니다. 앱의 FPS 제한, 프레임 생성, 발열 보호 설정은 바꾸지 않습니다.
- **호환성** — dev.3에서 도입한 블렌드 상태 복원, 디스크립터 슬롯과 셰이더 캐시 일치 검사, 할당 실패 처리를 포함합니다. 패키지 검사에서는 최종 ZIP 안의 HMI와 정확한 드라이버 버전, 패치 순서도 대조합니다.
- **실기기** — Galaxy S26 Ultra에서 HITMAN 화면이 정상이라는 사용자 보고는 dev.3에 해당합니다. v1.2.0과 v1.2.1의 실기기 출력과 장시간 안정성, 전력 및 스왑 변화는 미검증입니다. Adreno 810·812·825·829·830·831은 호스트에서 기기 생성까지 확인했습니다. 845·850은 등록하지 않았습니다.

## v1.2.1 이후 변경 (미출시)

- **DXVK·VKD3D-Proton** — Mesa의 `android-strict` 기본값 때문에 드라이버가 지원하는 확장 24개가 목록에서 빠졌습니다. 그중 `VK_KHR_load_store_op_none`, `VK_KHR_maintenance5`, `VK_KHR_maintenance6`은 DXVK 3.2.1의 필수 확장이어서 `No adapters found`로 끝났습니다. Android 빌드에서 이 필터를 끕니다.
- **화면 버퍼** — 배치 정보가 없는 전용 AHB에 CPU 접근 용도가 있으면 UBWC로 가정하지 않고 LINEAR로 가져옵니다. Galaxy S26 Ultra의 64×64 RGBA8 버퍼(16,384바이트)가 `VK_ERROR_INVALID_EXTERNAL_HANDLE`로 거부되던 조건을 호스트에서 재현했습니다. 명시된 배치와 Mapper 5 정보가 우선하며 CPU 접근이 없는 버퍼의 판단은 그대로입니다.
- 두 변경 모두 호스트에서 확인했습니다. 실기기 결과는 미검증입니다.

## 주요 옵션

- A840에서는 드로우나 디스패치 전까지 연속으로 바뀐 정점 버퍼와 동적 디스크립터의 GPU용 표를 한 번만 만듭니다. 기본 켜짐입니다. 환경변수를 지원하는 앱에서 시작 전 `TU_A840_BATCH_BINDINGS=0`을 설정하면 dev.3과 같이 바인딩할 때마다 기록합니다.
- A840 버퍼 가져오기 판별은 기본 동작입니다. 별도 할당 훅을 쓰는 로더에서만 `TU_A840_UBWC_REQUEST=1`로 압축 할당을 시도합니다. 기본값은 꺼짐입니다.
- 색상 첨부가 없는 패스 뒤의 블렌드 복원과 빈 세트를 건너뛰는 슬롯 매핑은 기본 동작입니다. 공개 Vulkan 한도는 그대로입니다.
- 큰 명령 스트림 버퍼의 회수는 기본 켜짐입니다. `TU_CS_RECLAIM=0`으로 끕니다. SSBO의 32비트 바이트 오프셋 순환은 `TU_SSBO_OFFSET_WRAP=1`로 켭니다. 기본값은 꺼짐이며 셰이더 캐시 키가 달라집니다.
- `TU_A810_SHORT_GMEM_SYSMEM=1`, `TU_A829_SHORT_GMEM_SYSMEM=1`은 해당 칩의 GMEM 용량이 부족할 때만 적용됩니다. `TU_A83X_CP2077_SPLIT=1`은 830·831에서 조건에 맞는 Cyberpunk2077.exe 직접 드로우만 분할합니다. 세 옵션 모두 기본 꺼짐입니다. 845·850은 드라이버에 등록하지 않았습니다.

## 빌드와 검증

Mesa 27.0.0-devel `378259423449d7b45f335ae4c6b4b7d10ba61549`와 NDK r26d `26.3.11579264`를 사용합니다. [고정 입력](upstream.json)을 확인하고 원본 `sources/mesa`는 그대로 두세요. [패치 목록](patches/series.json)의 36개 패치는 작업 사본에 순서대로 적용됩니다.

Linux x86-64에서 C/C++17 컴파일러, Git, curl, pkg-config, binutils, flex, bison, m4, glslangValidator 15.1.0, zlib·libdrm·libarchive·libxml2·Lua 5.4 개발 패키지, Python 3.10 이상과 Meson, Ninja, Mako, PyYAML, packaging이 필요합니다. lxml과 spirv-val이 있으면 추가 검사를 수행합니다.

[glslang 15.1.0](https://github.com/KhronosGroup/glslang/releases/tag/15.1.0)의 `glslangValidator`를 PATH 앞에 두세요. `glslangValidator --version`의 첫 줄에서 `Glslang Version: 11:15.1.0`을 확인하세요. 패키지 이름과 실행 파일의 버전이 다를 수 있습니다. 같은 소스라도 16.7.0으로 컴파일하면 내장 SPIR-V와 ZIP 해시가 달라집니다. 빌드는 15.1.0을 요구하며 Android 빌드에 사용한 실행 파일의 버전을 ZIP의 `BUILD.txt`에 기록합니다.

전체 소스 압축본에는 Mesa와 Expat 입력이 포함됩니다. 오프라인에서는 압축을 푼 디렉터리에서 실행하세요. Git으로 내려받은 경우 첫 실행에 원본을 가져옵니다.

```sh
set -euo pipefail
test -d sources/mesa || bash scripts/fetch.sh
export ANDROID_NDK_HOME=/path/to/android-ndk-r26d
BUILD_JOBS=4 bash build.sh
unzip -t dist/Radix-v1.2.1-Android.zip
sha256sum dist/Radix-v1.2.1-Android.zip
```

이 소스에서 `python3 tests/check_zip.py /path/to/Radix-v1.2.1-Android.zip`으로 후보 패키지도 확인할 수 있습니다. 두 작업 트리에서 독립적으로 빌드한 ZIP의 SHA-256을 대조하세요. 호스트 시험에는 Mesa의 no-op DRM shim을 사용합니다. 휴대전화의 실제 GPU 실행과 화면 출력은 기기에서 따로 확인해야 합니다.

이전 기록은 [v1.2.0](docs/1.2-validation.md), [dev.4](docs/1.1-dev4-validation.md), [dev.3](docs/1.1-validation.md), [dev.1과 dev.2](docs/1.1-handoff.md), [r2](https://github.com/Aftty/Radix/blob/v1.0.0-r2-credits/README.md)에서 확인할 수 있습니다.

## Credits

Special thanks to the [Droid-Deck team](https://github.com/Droid-Deck/Drivers) and everyone who contributed to [DD-Turnip](https://github.com/Droid-Deck/Drivers/releases/tag/DD-Turnip-v1.9.0). Your Android patches and build scripts made the first release of Radix possible.

DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. 여러분이 공개한 Android 패치와 빌드 스크립트 덕분에 Radix의 첫 버전을 출시할 수 있었습니다.

Thank you to the Mesa and Freedreno developers for continuing to build and maintain Turnip. See [the credits](CREDITS.txt) and [project history](NOTICE).

## License

Radix changes use GPL-3.0-only. Third-party components retain their original licenses. Keep [LICENSE](LICENSE), [NOTICE](NOTICE) and the matching source archive with this release.
