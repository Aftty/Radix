**[Radix v1.2.1 Android ZIP 다운로드](https://github.com/Aftty/Radix/releases/download/v1.2.1/Radix-v1.2.1-Android.zip)** · [전체 소스](https://github.com/Aftty/Radix/releases/download/v1.2.1/Radix-v1.2.1-source.tar.xz) · [SHA-256 목록](https://github.com/Aftty/Radix/releases/download/v1.2.1/Radix-v1.2.1-SHA256SUMS.txt)

Radix v1.2.1은 일부 구형 Android 커널의 버퍼 가져오기 오류와 작은 명령 버퍼의 반복 할당 문제를 수정한 정식 버전입니다. Adreno 840을 우선 대상으로 하는 Mesa Turnip 기반 ARM64/KGSL 드라이버입니다. Android 11(API 30) 이상과 사용자 GPU 드라이버를 지원하는 앱이 필요합니다.

## 업데이트 내역

### 드라이버
- **구형 커널 호환성** — 일부 커널에서 Android 하드웨어 버퍼(AHB)의 크기가 0으로 보고되면 속성 조회와 메모리 가져오기가 실패했습니다. 이제 보고된 크기가 0 이하일 때만 파일 끝 위치로 크기를 확인합니다. 기존 위치를 읽을 수 있으면 복원하고, 현재 위치 조회를 지원하지 않는 구형 dma-buf는 처음으로 되감습니다.
- **명령 버퍼 재사용** — 실제 기기의 메모리 페이지 크기를 반영해 작은 autotune 펜스 버퍼를 16회마다 불필요하게 해제하던 문제를 고쳤습니다. 큰 버퍼의 회수 기능은 유지합니다.

### 빌드 및 패키지
- **Expat 다운로드** — 기본 주소에 연결할 수 없을 때 올바른 WrapDB 태그에서 패치를 가져오고 고정 해시를 확인합니다.
- **빌드 재현성** — glslang을 15.1.0으로 고정하고 실행 파일이 보고한 버전을 ZIP의 `BUILD.txt`에 기록합니다. 패키지 검사에서 버전 누락과 불일치를 거부합니다. 로더 개정 번호는 9에서 10으로 올렸습니다.

A840 화면 버퍼 판별, RGB 비트 폭 충돌 거부, 정점 버퍼와 동적 디스크립터 바인딩 최적화를 유지했습니다. 발열 보호와 FPS 제한, 프레임 생성 설정은 바꾸지 않습니다. UBWC 할당 요청과 Cyberpunk 2077 실험 옵션은 기본 꺼짐입니다.

## 검증 범위

두 작업 트리에서 독립적으로 빌드한 ZIP이 바이트 단위로 일치했습니다. 패치 35개 적용·역적용, 단위 시험 15개, Android 버퍼 가져오기 2,796건, AHB 수명 관리 22건과 호스트 명령 스트림 시험 10종을 통과했습니다. 단일 ARM64 라이브러리, HMI, 16 KiB 정렬과 고지도 확인했습니다.

GPU 완료를 모사한 호스트 시험에서 A840 두 변형, A830, A740, A630 모두 예열 후 1,600회 제출 중 펜스 버퍼 재할당이 100회에서 0회로 줄었습니다. **실기기 화면과 장시간 안정성, FPS·발열·전력·스왑 변화는 미검증입니다.** A845·850은 등록하지 않았습니다.

## 설치와 복구

1. 앱의 사용자 GPU 드라이버 메뉴에서 `Radix-v1.2.1-Android.zip`을 압축 그대로 가져와 선택하세요.
2. 앱을 완전히 종료하고 다시 시작한 뒤 드라이버 정보에 **Radix 1.2.1**이 표시되는지 확인하세요.
3. 검은 화면, 색 타일이나 멈춤이 나타나면 [v1.2.0](https://github.com/Aftty/Radix/releases/download/v1.2.0/Radix-v1.2.0-Android.zip) 또는 Galaxy S26 Ultra에서 HITMAN 정상 출력이 확인된 [dev.3](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)을 다시 선택하고 앱을 재시작하세요.

**Android ZIP SHA-256**
```text
46215139ad655c27c8650d3b4710293295fd5f070d05ecc3255f9138aa5d181a
```

[검증한 커밋](https://github.com/Aftty/Radix/commit/c2e2a5d73b01d1ddd9366f53d56723397ebc2460) · [v1.2.0 이후 전체 변경 내역](https://github.com/Aftty/Radix/compare/v1.2.0...v1.2.1) · [빌드 방법](https://github.com/Aftty/Radix/tree/v1.2.1#빌드와-검증) · [고지](https://github.com/Aftty/Radix/blob/v1.2.1/NOTICE)

Mesa 27.0.0-devel `378259423449d7b45f335ae4c6b4b7d10ba61549` · Android NDK r26d · API 30 · glslang 15.1.0

### Credits

DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들, Mesa와 Freedreno 개발자분들께 감사드립니다.

Special thanks to the Droid-Deck team, DD-Turnip contributors and the Mesa and Freedreno developers.
