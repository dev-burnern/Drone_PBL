# AI Drone Tracker v2 구성
# Drone/My project 기준

# 네트워크 설정 (Unity DroneManager.cs 기본값 참조)
DRONE_IP = "127.0.0.1"
DRONE_CMD_PORT = 50100       # Python → Unity (명령 전송)
DRONE_TELEMETRY_PORT = 50200  # Unity → Python (텔레메트리 수신)

# 영상 설정
# 영상 설정
# 방식 1: CameraImageSender (JPEG UDP)
VIDEO_JPEG_PORT = 50300       # Unity → Python (JPEG 이미지)
VIDEO_WIDTH = 640             # Unity 스트림과 동일해야 함
VIDEO_HEIGHT = 480

# 방식 2: FFmpegStreamer (mpegts/H.264)
VIDEO_STREAM_PORT = 3333      # Unity FFmpeg → Python

# 어떤 영상 방식을 사용할지 선택
VIDEO_MODE = "FFMPEG"  # "JPEG" 또는 "FFMPEG"

# 조이스틱 설정
JOYSTICK_ENABLED = True           # 조이스틱 사용 여부
JOYSTICK_DEADZONE = 0.08          # 데드존 (낮출수록 민감)
JOYSTICK_SENSITIVITY = 1.0        # 감도 배수
JOYSTICK_MAX_VELOCITY = 15.0      # 최대 속도 (m/s)
JOYSTICK_MAX_YAW_RATE = 90.0      # 최대 회전 속도 (deg/s)

# 객체 탐지 설정
DETECTION_ENABLED = True          # 탐지 기능 사용 여부
DETECTION_MODEL = "yolov8m.pt"    # YOLOv8 Medium (PyTorch) - CPU에서 성능과 정확도 균형
DETECTION_CONFIDENCE = 0.20       # 최소 신뢰도 (더 낮춤)
DETECTION_DEVICE = "cpu"          # 'cpu' 또는 'cuda'

# 자동 추적 설정
TRACKING_SPEED = 5.0              # 추적 시 최대 속도 (m/s)
TRACKING_YAW_RATE = 30.0          # 추적 시 회전 속도 (deg/s)
TRACKING_TARGET_SIZE = 0.15       # 목표 객체 크기 비율
TRACKING_DEADZONE = 0.1           # 중앙 데드존
