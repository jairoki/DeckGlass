# DeckGlass

SteamOS 게임 모드와 KDE Wayland의 가상 화면을 USB로 안드로이드 태블릿에 전송하는 비공식 프로젝트입니다. 태블릿에서 화면과 소리를 받고 터치 입력을 스팀덱으로 보낼 수 있습니다.

**[설치 파일과 가이드 받기](https://github.com/jairoki/DeckGlass/releases/latest)** · [설치 프로그램](External/release/setup.py) · [안드로이드 앱 소스](External/android) · [스팀덱 서비스](External/host)

## 빠른 설치

1. Releases에서 **DeckGlass-1.5.zip**을 받습니다. GitHub가 자동으로 만든 Source code ZIP에는 서명된 앱이 포함되지 않습니다.
2. 게임을 저장하고 스팀덱의 데스크톱 모드에서 압축을 풉니다. 동봉된 **Guide.html**을 브라우저에서 열면 자세한 설명을 볼 수 있습니다.
3. Android 13 이상 휴대폰 또는 태블릿에서 개발자 옵션과 USB 디버깅을 켜고 데이터 전송용 USB 케이블로 연결합니다. 신뢰하는 스팀덱에서만 인증을 허용하세요.
4. 압축을 푼 폴더에서 **Start.sh**를 실행하세요. 터미널에서는 `bash Start.sh`를 입력합니다. **호환성 검사 → 설치 또는 업데이트** 순서로 진행하세요. 설치 도구가 연결된 태블릿에 APK를 설치합니다. ADB가 없으면 동의 후 Google에서 다운로드합니다.
5. KDE 화면 공유 창에서 가상 화면을 선택합니다. 태블릿을 연결한 채 게임 모드로 돌아가세요.

## 게임 모드 해상도

**게임 모드 설정**에서 선택합니다. 게임 모드 외부 화면에서는 즉시 전환을 시도하고 송출 영상 크기를 확인합니다. 그 밖에는 다음 게임 모드 진입 시 적용됩니다. 기기 화면 크기와 비율에 따라 네 단계의 해상도가 달라집니다. 게임 내부 렌더링 해상도는 별도 설정이 필요할 수 있습니다. 아래는 Galaxy Tab S9 Ultra 기준입니다.

| 단계 | 출력 해상도 | 용도 |
| --- | --- | --- |
| 1 고프레임 | 1600 × 998 | 빠른 화면 전환 |
| 2 균형 | 1920 × 1200 | 일반 게임 |
| 3 선명 | 2240 × 1400 | 작은 글자와 UI |
| 4 초고화질 | 2560 × 1600 | 세부 묘사 |

## 확인할 사항

- Steam Deck LCD와 Galaxy Tab S9 Ultra에서 시험했습니다. SteamOS 업데이트나 다른 기기에서는 동작이 달라질 수 있습니다.
- Gamescope의 가상 외부 출력과 USB 압축 영상 전송을 사용합니다. 물리 DisplayPort 입력과 다르며 120Hz 설정이 120fps 전송을 보장하지 않습니다. 지연이 커질 때 일부 프레임이 생략됩니다.
- USB 디버깅은 기기 제어 권한을 부여합니다. 같은 APK가 설치된 승인 기기에 자동으로 화면과 소리가 전송될 수 있습니다. 한 번에 한 대만 연결하세요.
- 실행 중 해상도나 캡처 경로를 변경하면 게임이 종료될 수 있습니다. 게임을 저장한 후 모드를 전환하세요. 화면이 돌아오지 않으면 케이블을 분리하고 35초 정도 기다린 후 필요시 다시 시작하세요.
- 제거하려면 데스크톱 모드에서 Start.sh의 **스팀덱에서 제거**를 실행하고 태블릿 설정에서 DeckGlass를 삭제하세요.

## 개발

Windows PowerShell에서 루트의 build 폴더 아래에 JDK 17을 jdk17로 시작하는 폴더에, Android SDK Build Tools를 android-14에, API 34의 android.jar를 android-34에 배치합니다.

```powershell
./External/build.ps1
python External/package.py
python -X utf8 External/test_release.py
python External/host/test_tablets.py
```

처음 빌드할 때 로컬 서명 키가 생성됩니다. 서명 키와 비밀번호를 공개하지 마세요. 직접 빌드한 APK는 공식 배포본과 서명이 다르므로 기존 앱을 제거하고 직접 만든 ZIP과 APK를 함께 사용하세요.
