"""
T.16000 M FCS 조이스틱 입력 핸들러
pygame을 사용하여 조이스틱 입력을 처리합니다.
"""
import pygame
from dataclasses import dataclass
from typing import Optional, Callable


@dataclass
class JoystickState:
    """조이스틱 현재 상태"""
    # 축 (Axes) - 범위: -1.0 ~ 1.0
    roll: float = 0.0       # X축 (좌/우 이동)
    pitch: float = 0.0      # Y축 (전/후 이동)
    yaw: float = 0.0        # 트위스트 (회전)
    throttle: float = 0.0   # 스로틀 (고도)
    
    # 버튼 (Buttons): True/False
    trigger: bool = False   # 트리거 (이륙/착륙)
    button2: bool = False   # 버튼 2
    button3: bool = False   # 버튼 3
    button4: bool = False   # 버튼 4


class JoystickHandler:
    """
    T.16000 M FCS 조이스틱 핸들러
    
    축 매핑 (T.16000 M):
    - Axis 0: X축 (Roll)
    - Axis 1: Y축 (Pitch)  
    - Axis 2: 트위스트 (Yaw)
    - Axis 3: 스로틀 (Throttle)
    
    버튼 매핑 (T.16000 M):
    - Button 0: 트리거
    - Button 1~15: 추가 버튼
    """
    
    def __init__(self, deadzone: float = 0.1, sensitivity: float = 1.0):
        """
        Args:
            deadzone: 데드존 (0.0 ~ 1.0), 이 범위 내의 입력은 무시
            sensitivity: 감도 배수
        """
        self.deadzone = deadzone
        self.sensitivity = sensitivity
        self.joystick: Optional[pygame.joystick.Joystick] = None
        self.state = JoystickState()
        self._connected = False
        
        # 버튼 이벤트 콜백
        self._on_trigger_press: Optional[Callable] = None
        self._on_trigger_release: Optional[Callable] = None
        self._prev_trigger = False
    
    def init(self) -> bool:
        """조이스틱 초기화"""
        pygame.init()
        pygame.joystick.init()
        
        count = pygame.joystick.get_count()
        if count == 0:
            print("[Joystick] No joystick found!")
            return False
        
        # 첫 번째 조이스틱 사용
        self.joystick = pygame.joystick.Joystick(0)
        self.joystick.init()
        self._connected = True
        
        print(f"[Joystick] Connected: {self.joystick.get_name()}")
        print(f"[Joystick] Axes: {self.joystick.get_numaxes()}, Buttons: {self.joystick.get_numbuttons()}")
        
        # 스로틀 캘리브레이션: 현재 위치를 중립(0)으로 설정
        if self.joystick.get_numaxes() >= 4:
            pygame.event.pump()  # 이벤트 갱신
            self._throttle_center = self.joystick.get_axis(3)
            print(f"[Joystick] Throttle calibrated. Center: {self._throttle_center:.2f}")
        else:
            self._throttle_center = 0.0
        
        return True
    
    def close(self):
        """조이스틱 종료"""
        if self.joystick:
            self.joystick.quit()
        pygame.joystick.quit()
        pygame.quit()
        self._connected = False
        print("[Joystick] Disconnected")
    
    @property
    def connected(self) -> bool:
        """연결 상태"""
        return self._connected
    
    def set_trigger_callback(self, on_press: Callable = None, on_release: Callable = None):
        """트리거 버튼 콜백 설정"""
        self._on_trigger_press = on_press
        self._on_trigger_release = on_release
    
    def _apply_deadzone(self, value: float) -> float:
        """데드존 적용"""
        if abs(value) < self.deadzone:
            return 0.0
        # 데드존 이후 값을 0~1 범위로 재매핑
        sign = 1 if value > 0 else -1
        normalized = (abs(value) - self.deadzone) / (1.0 - self.deadzone)
        return sign * normalized * self.sensitivity
    
    def update(self) -> JoystickState:
        """
        조이스틱 상태 업데이트
        매 프레임마다 호출하세요.
        
        Returns:
            현재 조이스틱 상태
        """
        if not self._connected:
            return self.state
        
        # pygame 이벤트 처리 (필수)
        pygame.event.pump()
        
        # 축 읽기
        if self.joystick.get_numaxes() >= 4:
            self.state.roll = self._apply_deadzone(self.joystick.get_axis(0))
            self.state.pitch = self._apply_deadzone(self.joystick.get_axis(1))
            self.state.yaw = self._apply_deadzone(self.joystick.get_axis(2))
            # 스로틀: 캘리브레이션된 중심을 기준으로 상대값 계산
            # 위로 밀면 상승(+), 아래로 당기면 하강(-)
            raw_throttle = self.joystick.get_axis(3)
            relative_throttle = -(raw_throttle - self._throttle_center)  # 역방향 + 상대값
            # -1 ~ 1 범위로 클램핑
            relative_throttle = max(-1.0, min(1.0, relative_throttle))
            self.state.throttle = self._apply_deadzone(relative_throttle)
        
        # 버튼 읽기
        if self.joystick.get_numbuttons() >= 4:
            self.state.trigger = self.joystick.get_button(0)
            self.state.button2 = self.joystick.get_button(1)
            self.state.button3 = self.joystick.get_button(2)
            self.state.button4 = self.joystick.get_button(3)
        
        # 트리거 이벤트 처리
        if self.state.trigger and not self._prev_trigger:
            if self._on_trigger_press:
                self._on_trigger_press()
        elif not self.state.trigger and self._prev_trigger:
            if self._on_trigger_release:
                self._on_trigger_release()
        self._prev_trigger = self.state.trigger
        
        return self.state
    
    def get_drone_commands(self, max_velocity: float = 5.0, max_yaw_rate: float = 45.0) -> dict:
        """
        조이스틱 상태를 드론 명령으로 변환
        
        Args:
            max_velocity: 최대 속도 (m/s)
            max_yaw_rate: 최대 회전 속도 (deg/s)
            
        Returns:
            드론 명령 딕셔너리 (vx, vy, vz, yaw_rate)
        """
        return {
            'vx': self.state.roll * max_velocity,       # 좌/우
            'vy': self.state.throttle * max_velocity,   # 상/하 (스로틀: 위=상승, 아래=하강)
            'vz': -self.state.pitch * max_velocity,     # 전/후 (Y축 역방향)
            'yaw_rate': self.state.yaw * max_yaw_rate   # 회전
        }


def test_joystick():
    """조이스틱 테스트"""
    handler = JoystickHandler(deadzone=0.1)
    
    if not handler.init():
        print("조이스틱을 연결하세요!")
        return
    
    def on_trigger():
        print("🔫 TRIGGER PRESSED!")
    
    handler.set_trigger_callback(on_press=on_trigger)
    
    print("\n조이스틱 테스트 시작 (Ctrl+C로 종료)")
    print("-" * 50)
    
    try:
        while True:
            state = handler.update()
            
            # 화면 출력
            print(f"\rRoll:{state.roll:+.2f} Pitch:{state.pitch:+.2f} "
                  f"Yaw:{state.yaw:+.2f} Throttle:{state.throttle:.2f} "
                  f"Trigger:{state.trigger}", end="", flush=True)
            
            pygame.time.wait(50)  # 20 FPS
            
    except KeyboardInterrupt:
        print("\n\n테스트 종료")
    finally:
        handler.close()


if __name__ == "__main__":
    test_joystick()
