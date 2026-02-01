# AI Drone Object Tracker (AI 드론 객체 추적 시스템)

PX4 드론과 YOLOv8 AI를 활용하여 특정 객체(자동차, 보트 등)를 실시간으로 탐지하고 추적하는 시스템입니다. Unity 시뮬레이터 환경에서 개발 및 테스트되었습니다.

---

## 📋 목차 (Table of Contents)

1. [프로젝트 개요 (Overview)](#1-프로젝트-개요-overview)
2. [주요 기능 (Key Features)](#2-주요-기능-key-features)
3. [기술 스택 (Tech Stack)](#3-기술-스택-tech-stack)
4. [설치 및 실행 방법 (Installation & Usage)](#4-설치-및-실행-방법-installation--usage)
5. [개발 과정 및 아키텍처 (Development Process)](#5-개발-과정-및-아키텍처-development-process)
6. [트러블 슈팅 (Troubleshooting & Lessons Learned)](#6-트러블-슈팅-troubleshooting--lessons-learned)

---

## 1. 프로젝트 개요 (Overview)

이 프로젝트는 무인 항공기(Drone)가 카메라 영상을 통해 특정 물체를 인식하고, 지정된 거리와 각도를 유지하며 자율적으로 비행하도록 제어하는 시스템을 구축하는 것을 목표로 합니다.
초기에는 Intel NPU(OpenVINO)를 활용한 엣지 컴퓨팅 가속을 시도했으나, 환경적 제약으로 인해 CPU 기반의 최적화된 YOLOv8 모델을 사용하여 실시간성을 확보했습니다.

## 2. 주요 기능 (Key Features)

*   **실시간 객체 탐지 (Real-time Detection)**: YOLOv8 모델을 사용하여 Car, Truck, Bus, Boat 등을 실시간으로 탐지합니다.
*   **자율 추적 비행 (Autonomous Tracking)**:
    *   선택된 타겟을 화면 중앙에 유지하기 위해 Yaw(회전) 및 고도(Throttle)를 제어합니다.
    *   타겟과의 거리에 따라 전/후진 속도를 조절하여 일정 거리를 유지합니다.
*   **UI/UX 최적화**:
    *   추적 중인 타겟을 명확히 식별할 수 있는 직관적인 오버레이 (Target Lock-on UI).
    *   FPS 모니터링 및 실시간 드론 텔레메트리(고도, 속도, 자세) 표시.
*   **이중 제어 모드**:
    *   **Keyboard**: WASD 키를 이용한 간편한 디버깅 및 제어.
    *   **Joystick**: T.16000M 조이스틱 지원으로 정밀한 수동 제어 가능.

## 3. 기술 스택 (Tech Stack)

| 구분 | 기술 | 설명 |
| :--- | :--- | :--- |
| **Language** | Python 3.9+ | 메인 제어 로직 구현 |
| **AI/ML** | YOLOv8 (Ultralytics) | 객체 탐지 모델 (PyTorch 기반) |
| **Drone Control** | MAVSDK | PX4 드론과의 비동기 통신 및 제어 |
| **Vision** | OpenCV | 영상 처리, UI 오버레이 그리기 |
| **Simulation** | Unity | 드론 물리 엔진 및 가상 환경 시뮬레이션 |
| **Input** | Pygame | 조이스틱 입력 처리 |
| **Communication** | TCP/UDP | Unity ↔ Python 영상 및 제어 신호 송수신 |

## 4. 설치 및 실행 방법 (Installation & Usage)

### 사전 요구 사항
*   Python 3.9 이상
*   Unity Editor (시뮬레이터 빌드용)

### 설치
1.  저장소를 클론합니다.
2.  가상 환경을 생성하고 의존성을 설치합니다.
    ```bash
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    ```
3.  YOLOv8 모델을 다운로드합니다.
    ```bash
    python setup_model.py
    ```

### 실행
1.  **Unity 시뮬레이터**를 실행하고 Play 버튼을 누릅니다. (Server Mode)
2.  **Python 프로그램**을 실행합니다.
    ```bash
    python main.py
    ```

### 조작 키
*   `T`: 이륙 (Takeoff)
*   `L`: 착륙 (Land)
*   `R`: 자동 추적 모드 켜기/끄기 (Toggle Tracking)
*   `WASD`: 수동 드론 이동
*   `마우스 클릭`: 추적할 타겟 선택

## 5. 개발 과정 및 아키텍처 (Development Process)

1.  **초기 설계**: MAVSDK를 사용하여 드론의 상태(Telemetry)를 받아오고, OpenVINO를 통해 영상 처리를 가속화하려는 계획 수립.
2.  **통신 모듈 구현**: Unity에서 보내주는 MJPEG/Stream 영상을 비동기로 수신하는 `VideoReceiver` 클래스 구현.
3.  **Core 구현**: `Detector`(탐지) -> `Tracker`(추적 로직) -> `Controller`(명령 전송)으로 이어지는 데이터 파이프라인 구축.
4.  **최적화**: NPU 사용 이슈 발생으로 CPU 경량화 모델(`yolov8m`) 선정 및 UI 스레드 최적화.

## 6. 트러블 슈팅 (Troubleshooting & Lessons Learned)

프로젝트 진행 중 발생한 주요 기술적 이슈와 해결 과정입니다.

### 🛑 Issue 1: OpenVINO 경로 인코딩 문제 (UnicodeDecodeError)
*   **현상**: `openvino` 패키지를 사용하여 모델을 로드하려고 할 때, `ov.Core()` 초기화 단계에서 `UnicodeDecodeError`가 발생하며 프로그램이 강제 종료됨.
*   **원인 분석**: 프로젝트 경로에 한글(`바탕 화면`)이 포함되어 있었음. OpenVINO의 C++ 백엔드 바인딩이 Windows 환경의 non-ASCII 경로를 제대로 처리하지 못하는 버그로 파악됨. `PYTHONUTF8=1` 환경 변수를 설정해보았으나 해결되지 않음.
*   **해결**:
    *   **Plan A**: 프로젝트 전체를 영문 경로(`C:\Project\Drone`)로 이동 (가장 확실하나 번거로움).
    *   **Plan B (채택)**: OpenVINO 하드웨어 가속을 포기하고 **표준 PyTorch (`cpu`)** 모드로 전환.
    *   **Lesson**: 크로스 플랫폼 라이브러리(특히 하드웨어 제어 관련) 사용 시 파일 경로는 반드시 **ASCII(영어)**로 유지하는 것이 정신 건강에 이롭다.

### 🛑 Issue 2: 해상도 불일치로 인한 화면 깨짐 (Stride Mismatch)
*   **현상**: Python에서 수신한 영상이 6개의 분할된 화면처럼 깨져서 나오거나(Ghosting), 기울어져서 출력됨.
*   **원인**: Unity(송신측)는 640x480으로 보내고 있는데, Python(수신측) 설정을 고화질 1280x720으로 변경하면서 **Memory Stride(Pitch)**가 맞지 않아 발생. 바이트 스트림을 해석할 때 한 줄의 길이를 잘못 계산함.
*   **해결**: Python 수신 설정을 Unity와 동일한 **640x480**으로 롤백하여 해결. 추후 고화질이 필요하면 Unity 스크립트(`FFmpegStreamer.cs`)를 먼저 수정하고 리빌드해야 함을 확인.

### 🛑 Issue 3: 모델 크기와 실시간성의 트레이드오프 (FPS Drop)
*   **현상**: 원거리 인식률을 높이기 위해 `yolov8l` (Large) 모델을 적용했으나, CPU 환경에서 FPS가 **1.3**까지 떨어져 실시간 제어가 불가능해짐. (드론이 명령에 늦게 반응하여 진동 발생)
*   **해결**:
    *   모델을 **`yolov8m` (Medium)**으로 타협. (Large 대비 속도 4~5배 향상, Small 대비 정확도 우수)
    *   대신 **Confidence Threshold(신뢰도 임계값)**를 `0.4` -> `0.20`으로 과감하게 낮춰, 작은 물체도 놓치지 않고 잡도록 튜닝.
    *   **FPS 카운터**를 UI 좌측 상단에 배치하여 성능을 상시 모니터링할 수 있도록 개선.

### 🛑 Issue 4: Python 지역 변수 범위(Scope) 오류 (UnboundLocalError)
*   **현상**: 코드 수정 중 `run()` 함수 내에서 `import time`을 사용했는데, 이로 인해 함수 전체 스코프에서 `time`이 지역 변수로 간주되어, 상단에서 전역 모듈 `time`을 호출하던 코드에서 `UnboundLocalError` 발생.
*   **해결**: 함수 내부의 `import time`을 제거하고, 파일 최상단의 `import time`을 사용하도록 통일. Python의 스코프 규칙(LEGB)을 다시 한번 상기하는 계기가 됨.
