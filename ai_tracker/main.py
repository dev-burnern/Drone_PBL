"""
AI Drone Tracker - 메인 진입점
드론 통신 및 영상 수신 통합 테스트
"""
import sys
import time
import cv2

from drone import DroneController, DroneTelemetry
from vision.video_receiver import create_video_receiver
from vision.detector import ObjectDetector, draw_detections
from vision.tracker import ObjectTracker
from input import JoystickHandler
import config


class DroneTrackerApp:
    """
    AI 드론 추적 애플리케이션 메인 클래스
    """
    
    def __init__(self):
        self.drone = DroneController(
            target_ip=config.DRONE_IP,
            cmd_port=config.DRONE_CMD_PORT,
            telemetry_port=config.DRONE_TELEMETRY_PORT
        )
        
        # VIDEO_MODE에 따라 적절한 VideoReceiver 생성
        video_port = config.VIDEO_JPEG_PORT if config.VIDEO_MODE == "JPEG" else config.VIDEO_STREAM_PORT
        self.video = create_video_receiver(
            mode=config.VIDEO_MODE,
            port=video_port,
            width=config.VIDEO_WIDTH,
            height=config.VIDEO_HEIGHT
        )
        
        # 조이스틱 핸들러
        self.joystick = None
        if config.JOYSTICK_ENABLED:
            self.joystick = JoystickHandler(
                deadzone=config.JOYSTICK_DEADZONE,
                sensitivity=config.JOYSTICK_SENSITIVITY
            )
        
        # 객체 탐지기
        self.detector = None
        if config.DETECTION_ENABLED:
            self.detector = ObjectDetector(
                model_path=config.DETECTION_MODEL,
                confidence_threshold=config.DETECTION_CONFIDENCE,
                device=config.DETECTION_DEVICE
            )
        
        # 객체 추적기
        self.tracker = ObjectTracker(
            frame_width=config.VIDEO_WIDTH,
            frame_height=config.VIDEO_HEIGHT,
            tracking_speed=config.TRACKING_SPEED,
            yaw_rate=config.TRACKING_YAW_RATE,
            target_size_ratio=config.TRACKING_TARGET_SIZE,
            deadzone=config.TRACKING_DEADZONE
        )
        
        self._running = False
        self._is_flying = False  # 이륙 상태
        self._detections = []    # 현재 탐지 결과
    
    def start(self):
        """애플리케이션 시작"""
        print("=" * 50)
        print("  AI Drone Tracker")
        print("=" * 50)
        
        # 드론 연결
        print("\n[1/4] Connecting to drone simulator...")
        if not self.drone.connect():
            print("[ERROR] Failed to connect to drone")
            return False
        
        # 조이스틱 초기화
        print("[2/4] Initializing joystick...")
        if self.joystick:
            if self.joystick.init():
                # 트리거 콜백 설정
                self.joystick.set_trigger_callback(
                    on_press=self._on_trigger_press
                )
            else:
                print("[WARNING] Joystick not found, using keyboard only")
                self.joystick = None
        else:
            print("[INFO] Joystick disabled in config")
        
        # 객체 탐지기 초기화
        print("[3/4] Loading YOLOv8 model...")
        if self.detector:
            if not self.detector.init():
                print("[WARNING] Detector init failed, detection disabled")
                self.detector = None
        else:
            print("[INFO] Detection disabled in config")
        
        # 영상 수신 시작
        print("[4/4] Starting video receiver...")
        self.video.start()
        
        # 마우스 클릭 콜백 등록
        cv2.namedWindow("AI Drone Tracker")
        cv2.setMouseCallback("AI Drone Tracker", self._on_mouse_click)
        
        self._running = True
        print("\n[Ready] System initialized")
        print("[Controls]")
        print("  Keyboard: T=Takeoff, L=Land, WASD=Move, Q=Quit")
        print("  Tracking: R=Toggle Auto-Track, Click=Select Target")
        if self.joystick:
            print("  Joystick: Trigger=Takeoff/Land, Stick=Move")
        print()
        
        return True
    
    def stop(self):
        """애플리케이션 종료"""
        self._running = False
        self.video.stop()
        self.drone.disconnect()
        if self.joystick:
            self.joystick.close()
        if self.detector:
            self.detector.close()
        cv2.destroyAllWindows()
        print("\n[Shutdown] Application closed")
    
    def _draw_tracking_target(self, frame, target):
        """추적 타겟만 강조 표시"""
        # 바운딩 박스
        x1, y1, x2, y2 = target.detection.bbox
        
        # 굵은 녹색 박스
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
        
        # 코너 강조 (L자 모양)
        line_len = min(x2-x1, y2-y1) // 4
        
        # 좌표 유효성 검사
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        
        # 좌상단
        cv2.line(frame, (x1, y1), (x1 + line_len, y1), (0, 255, 0), 5)
        cv2.line(frame, (x1, y1), (x1, y1 + line_len), (0, 255, 0), 5)
        # 우상단
        cv2.line(frame, (x2, y1), (x2 - line_len, y1), (0, 255, 0), 5)
        cv2.line(frame, (x2, y1), (x2, y1 + line_len), (0, 255, 0), 5)
        # 좌하단
        cv2.line(frame, (x1, y2), (x1 + line_len, y2), (0, 255, 0), 5)
        cv2.line(frame, (x1, y2), (x1, y2 - line_len), (0, 255, 0), 5)
        # 우하단
        cv2.line(frame, (x2, y2), (x2 - line_len, y2), (0, 255, 0), 5)
        cv2.line(frame, (x2, y2), (x2, y2 - line_len), (0, 255, 0), 5)

        # 정보 표시 패널
        info_text = f"TARGET: {target.detection.class_name.upper()}"
        conf_text = f"CONF: {target.detection.confidence:.2f}"
        dist_text = f"SIZE: {target.relative_size*100:.1f}%"
        
        # 패널 위치 결정 (기본: 박스 위, 공간 부족시: 박스 아래)
        panel_h = 60
        if y1 < panel_h + 10:
            # 박스 아래에 표시
            bg_y1 = y2
            bg_y2 = y2 + panel_h
            text_y1 = bg_y1 + 25
            text_y2 = bg_y1 + 50
        else:
            # 박스 위에 표시
            bg_y1 = y1 - panel_h
            bg_y2 = y1
            text_y1 = bg_y1 + 25
            text_y2 = bg_y1 + 50
        
        cv2.rectangle(frame, (x1, bg_y1), (x1 + 220, bg_y2), (0, 0, 0), -1)
        
        # 텍스트 출력 (흰색)
        cv2.putText(frame, info_text, (x1 + 5, text_y1), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, f"{conf_text} | {dist_text}", (x1 + 5, text_y2), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    
    def _on_mouse_click(self, event, x, y, flags, param):
        """마우스 클릭 이벤트 처리 - 추적 대상 선택"""
        if event == cv2.EVENT_LBUTTONDOWN:
            if self._detections:
                if self.tracker.select_target_at(x, y, self._detections):
                    print(f"[TRACK] Target selected at ({x}, {y})")
                else:
                    print(f"[TRACK] No target at ({x}, {y})")
    
    def _on_trigger_press(self):
        """트리거 버튼 눌림 처리"""
        if self._is_flying:
            print("[JOYSTICK] Land")
            self.drone.land()
            self._is_flying = False
        else:
            print("[JOYSTICK] Takeoff")
            self.drone.takeoff()
            self._is_flying = True
            # 이륙 후 VEL 모드로 전환 (조이스틱 속도 제어용)
            time.sleep(0.5)  # 이륙 명령 처리 대기
            self.drone.set_velocity_mode()
            print("[JOYSTICK] Switched to Velocity Mode")
    
    def run(self):
        """메인 루프"""
        if not self.start():
            return
        
        # 현재 위치 오프셋 (Position Mode 용)
        pos_x, pos_y, pos_z, yaw = 0.0, 5.0, 0.0, 0.0
        move_step = 2.0  # 키보드 이동 단위 (m)
        yaw_step = 30.0  # 회전 단위 (deg)
        
        prev_time = time.time()
        
        try:
            while self._running:
                # 프레임 가져오기
                frame = self.video.get_frame()
                
                # 텔레메트리 가져오기
                telemetry = self.drone.telemetry
                
                # 객체 탐지 및 추적
                if self.detector and frame is not None:
                    # 1. 탐지 실행
                    self._detections = self.detector.detect(frame)
                    
                    # 2. 추적 업데이트
                    self.tracker.update(self._detections)
                    
                    # 3. 화면 표시 (UI 개선)
                    if self.tracker.is_tracking and self.tracker.target:
                        # 추적 중일 때는 타겟 박스만 강조 표시
                        self._draw_tracking_target(frame, self.tracker.target)
                    else:
                        # 추적 중이 아닐 때는 모든 탐지 결과 표시
                        frame = draw_detections(frame, self._detections)
                    
                    # 4. 추적 상태 오버레이 (십자선 등)
                    self._draw_tracking_overlay(frame)
                    
                    # 5. 자동 추적 제어
                    if self.tracker.is_tracking:
                        track_cmd = self.tracker.get_tracking_command()
                        if track_cmd:
                            # 추적 모드일 때는 조이스틱/키보드 무시하고 자동 제어
                            # (단, 이륙 상태여야 함)
                            if self._is_flying:
                                self.drone.set_velocity_with_yaw_rate(
                                    track_cmd.vx, track_cmd.vy, track_cmd.vz, track_cmd.yaw_rate
                                )
                
                # 프레임이 있으면 표시
                if frame is not None:
                    # FPS 계산 및 표시
                    curr_time = time.time()
                    fps = 1.0 / (curr_time - prev_time) if (curr_time - prev_time) > 0 else 0
                    prev_time = curr_time
                    
                    # FPS 텍스트 (좌측 상단, 빨간색으로 눈에 띄게)
                    cv2.putText(frame, f"FPS: {fps:.1f}", (10, 20), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    
                    # 추적 상태 텍스트 복구 (FPS 아래에 표시)
                    if self.tracker.is_tracking:
                        cv2.putText(frame, "TRACKING: ON", (10, 50), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    else:
                        cv2.putText(frame, "TRACKING: OFF", (10, 50), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

                    # 텔레메트리 오버레이
                    if telemetry:
                        self._draw_telemetry_overlay(frame, telemetry)
                    
                    # 조이스틱 상태 표시
                    if self.joystick:
                        self._draw_joystick_overlay(frame)
                    
                    cv2.imshow("AI Drone Tracker", frame)
                else:
                    # 영상이 없으면 검은 화면에 상태 표시
                    blank = self._create_status_screen(telemetry)
                    cv2.imshow("AI Drone Tracker", blank)
                
                # 조이스틱 입력 처리 (추적 중이 아닐 때만)
                if self.joystick:
                    self.joystick.update()
                    
                    if not (self.tracker and self.tracker.is_tracking) and self._is_flying:
                        cmd = self.joystick.get_drone_commands(
                            max_velocity=config.JOYSTICK_MAX_VELOCITY,
                            max_yaw_rate=config.JOYSTICK_MAX_YAW_RATE
                        )
                        
                        # 속도 모드로 드론 제어
                        # 입력이 없으면(0,0,0) 정지 명령을 보내야 함
                        if abs(cmd['vx']) > 0.05 or abs(cmd['vy']) > 0.05 or \
                           abs(cmd['vz']) > 0.05 or abs(cmd['yaw_rate']) > 0.05:
                            self.drone.set_velocity_with_yaw_rate(
                                cmd['vx'], cmd['vy'], cmd['vz'], cmd['yaw_rate']
                            )
                        else:
                             # 입력이 없으면 정지 (이륙 상태일 때만)
                             self.drone.set_velocity_with_yaw_rate(0, 0, 0, 0)
                
                # 키 입력 처리
                key = cv2.waitKey(33) & 0xFF  # ~30 FPS
                
                if key == ord('q'):
                    break
                elif key == ord('r'):  # 추적 모드 토글
                    if self.detector and self._detections:
                        # 화면 중앙에 가장 가까운 객체 선택 또는 가장 큰 객체 선택
                        if not self.tracker.is_tracking:
                            # 1. 화면 중앙(클릭 대신 키로) 근처 객체 찾기 시도
                            h, w = frame.shape[:2] if frame is not None else (480, 640)
                            if not self.tracker.select_target_at(w//2, h//2, self._detections):
                                # 2. 없으면 가장 큰 차/배 선택
                                self.tracker.select_largest_target(self._detections)
                        else:
                            self.tracker.disable_tracking()
                    else:
                        print("[CMD] No objects detected to track")
                elif key == ord('t'):
                    print("[CMD] Takeoff")
                    self.drone.takeoff()
                    self._is_flying = True
                    # 조이스틱/추적 사용을 위해 VEL 모드로 전환
                    if self.joystick or self.tracker:
                        time.sleep(0.3)
                        self.drone.set_velocity_mode()
                        print("[CMD] Switched to Velocity Mode")
                elif key == ord('l'):
                    print("[CMD] Land")
                    self.drone.land()
                    self._is_flying = False
                    if self.tracker:
                        self.tracker.disable_tracking()
                # 수동 이동 키 (추적 중이 아닐 때만)
                elif not (self.tracker and self.tracker.is_tracking):
                    if key == ord('w'):
                        pos_z += move_step
                        print(f"[CMD] Move forward: z={pos_z}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == ord('s'):
                        pos_z -= move_step
                        print(f"[CMD] Move backward: z={pos_z}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == ord('a'):
                        pos_x -= move_step
                        print(f"[CMD] Move left: x={pos_x}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == ord('d'):
                        pos_x += move_step
                        print(f"[CMD] Move right: x={pos_x}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == 82:  # Up arrow
                        pos_y += move_step
                        print(f"[CMD] Move up: y={pos_y}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == 84:  # Down arrow
                        pos_y -= move_step
                        pos_y = max(1.0, pos_y)  # 최소 높이 1m
                        print(f"[CMD] Move down: y={pos_y}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == 81:  # Left arrow
                        yaw -= yaw_step
                        print(f"[CMD] Rotate left: yaw={yaw}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                    elif key == 83:  # Right arrow
                        yaw += yaw_step
                        print(f"[CMD] Rotate right: yaw={yaw}")
                        self.drone.move_to(pos_x, pos_y, pos_z, yaw)
                
        except KeyboardInterrupt:
            print("\n[Interrupted] Ctrl+C detected")
        finally:
            self.stop()
    
    def _draw_telemetry_overlay(self, frame, t: DroneTelemetry):
        """프레임에 텔레메트리 정보 오버레이"""
        # 반투명 배경
        overlay = frame.copy()
        cv2.rectangle(overlay, (5, 5), (250, 120), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)
        
        # 텍스트
        color = (0, 255, 0) if t.is_armed else (0, 0, 255)
        texts = [
            f"Mode: {t.mode}",
            f"Armed: {'YES' if t.is_armed else 'NO'}",
            f"Pos: ({t.position.x:.1f}, {t.position.y:.1f}, {t.position.z:.1f})",
            f"Vel: ({t.velocity.x:.1f}, {t.velocity.y:.1f}, {t.velocity.z:.1f})",
            f"Yaw: {t.attitude.yaw:.1f}°"
        ]
        
        for i, text in enumerate(texts):
            cv2.putText(frame, text, (10, 25 + i * 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
    
    def _draw_joystick_overlay(self, frame):
        """조이스틱 상태 표시"""
        if not self.joystick:
            return
            
        state = self.joystick.state
        
        # 우측 하단에 조이스틱 상태 표시
        h, w = frame.shape[:2]
        x_base, y_base = w - 180, h - 80
        
        # 배경
        overlay = frame.copy()
        cv2.rectangle(overlay, (x_base - 5, y_base - 15), (w - 5, h - 5), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)
        
        # 상태 텍스트
        texts = [
            f"Roll:{state.roll:+.2f} Pitch:{state.pitch:+.2f}",
            f"Yaw:{state.yaw:+.2f} Throt:{state.throttle:.2f}",
            f"Trigger: {'ON' if state.trigger else 'OFF'}"
        ]
        
        for i, text in enumerate(texts):
            cv2.putText(frame, text, (x_base, y_base + i * 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
    
    def _draw_tracking_overlay(self, frame):
        """추적 상태 오버레이 (십자선)"""
        if not self.tracker:
            return
            
        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2
        
        # 화면 중앙 십자선 (검은색 테두리 + 흰색)
        # 추적 중일 때는 녹색, 아닐 때는 흰색
        color = (0, 255, 0) if self.tracker.is_tracking else (255, 255, 255)
        
        cv2.line(frame, (cx - 20, cy), (cx + 20, cy), (0, 0, 0), 3)
        cv2.line(frame, (cx, cy - 20), (cx, cy + 20), (0, 0, 0), 3)
        cv2.line(frame, (cx - 20, cy), (cx + 20, cy), color, 1)
        cv2.line(frame, (cx, cy - 20), (cx, cy + 20), color, 1)
        
        # "TRACKING: ON" 텍스트는 타겟 박스가 녹색으로 변하는 것으로 대체하여
        # 화면 상단 텍스트 겹침을 방지함
    
    def _create_status_screen(self, t: DroneTelemetry) -> any:
        """영상이 없을 때 상태 화면 생성"""
        import numpy as np
        frame = np.zeros((config.VIDEO_HEIGHT, config.VIDEO_WIDTH, 3), dtype=np.uint8)
        frame[:] = (30, 30, 30)  # 어두운 회색 배경
        
        # 중앙에 상태 텍스트
        cv2.putText(frame, "Waiting for video stream...", (150, 220),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (100, 100, 100), 2)
        cv2.putText(frame, "Start streaming in Unity simulator", (130, 260),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (80, 80, 80), 1)
        
        if t:
            status = f"Drone: {t.mode} | Armed: {'YES' if t.is_armed else 'NO'}"
            cv2.putText(frame, status, (180, 300),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0) if t.is_armed else (0, 0, 200), 1)
        
        # 조이스틱 상태
        if self.joystick:
            cv2.putText(frame, "Joystick: Connected", (220, 340),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1)
        
        return frame


def main():
    app = DroneTrackerApp()
    app.run()


if __name__ == "__main__":
    main()

