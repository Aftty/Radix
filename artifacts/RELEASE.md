Galaxy S26 Ultra의 **Adreno 840**에서 화면 호환성과 장시간 플레이를 비교하기 위한 Android ARM64/KGSL 시험판입니다. Android 11(API 30) 이상과 사용자 GPU 드라이버를 지원하는 앱이 필요합니다.

**[dev.4 Android ZIP 다운로드](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.4/Radix-v1.1.0-dev.4-Android.zip)** · [기존 dev.3 ZIP](https://github.com/Aftty/Radix/releases/download/v1.1.0-dev.3/Radix-v1.1.0-dev.3-Android.zip)

ZIP을 풀지 않고 앱의 사용자 GPU 드라이버 메뉴에서 가져오세요. 앱을 완전히 종료한 뒤 다시 시작하고 드라이버 정보에서 **Radix 1.1.0-dev.4**를 확인하세요.

### 변경점

- dev.3의 Android 화면 버퍼 판별과 UBWC 요청 기본값을 유지했습니다.
- A840에서 드로우 또는 디스패치 전에 여러 번 바뀐 정점 버퍼와 동적 디스크립터의 중간 상태를 반복해서 기록하는 작업을 줄였습니다. 앱의 FPS 제한, 프레임 생성과 발열 보호 설정은 건드리지 않습니다.
- ARM64 빌드 두 번의 ZIP이 일치했습니다. 호스트의 분할 바인딩 시험에서 일부 명령 버퍼의 추가 메모리 할당량과 기록 시간이 줄었습니다. 한 번에 바인딩한 대조군에서는 기록 시간이 소폭 늘었습니다. **dev.4의 실기기 화면, 발열 감소와 프레임 개선은 확인 전입니다.**

### 기기에서 비교하기

1. 첫 프레임, 메뉴에서 미션 진입, 백그라운드에서 복귀, 화면 재생성을 먼저 확인하세요.
2. 같은 저장 지점, 해상도, FPS 제한과 발열 보호 설정으로 dev.3과 비교하세요. 하위 1% FPS, 프레임 시간 P95, 100 ms 이상 멈춤, 발열 제한 구간, 렌더 프레임당 에너지를 함께 확인하세요.
3. 화면이 깨지거나 멈추면 dev.3을 다시 선택하고 앱을 재시작하세요. 환경변수 설정이 가능하면 앱을 시작하기 전에 `TU_A840_BATCH_BINDINGS=0`을 지정해 새 기능만 끌 수 있습니다.

**Android ZIP SHA-256**
```
5af7cd7e763e300dce6eb68638a4abcd35471acfa7413c7b3cb158f64644eda5
```

[검증 보고서](https://github.com/Aftty/Radix/blob/v1.1.0-dev.4/docs/1.1-dev4-validation.md) · [Claude Code 지시서와 기기 시험표](https://github.com/Aftty/Radix/blob/v1.1.0-dev.4/docs/claude-dev4.md) · [소스와 빌드 방법](https://github.com/Aftty/Radix/tree/v1.1.0-dev.4) · [고지](https://github.com/Aftty/Radix/blob/v1.1.0-dev.4/NOTICE)

### Credits
DD-Turnip을 만든 Droid-Deck 팀과 모든 기여자분들께 감사드립니다. Mesa와 Freedreno 개발자분들께도 감사드립니다.

Special thanks to the Droid-Deck team, DD-Turnip contributors and the Mesa and Freedreno developers.

오프라인 빌드에는 이 태그의 소스에 [기준 소스 압축본](https://github.com/Aftty/Radix/releases/download/v1.0.0-r2-credits/Radix-v1.0.0-r2-credits-source.tar.xz)의 `sources/` 폴더만 복사하세요.
