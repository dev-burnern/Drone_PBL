"""
드론 제어 클라이언트
Unity DroneManager.cs와 UDP 통신을 통해 드론 제어
"""
import socket
import json
import threading
import math
from typing import Callable, Optional
from dataclasses import dataclass

from .telemetry import DroneTelemetry


@dataclass
class DroneCommand:
    """
    드론 명령 패킷
    Unity DroneManager.cs의 DroneCommand 구조와 일치
    """
    type: str = "CMD"     # "MODE" or "CMD"
    mode: str = "POS"     # "POS", "VEL", "TAKEOFF", "LAND"
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    yaw: float = 0.0
    yaw_rate: float = 0.0
    
    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "mode": self.mode,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "yaw": self.yaw if not math.isnan(self.yaw) else "NaN",
            "yaw_rate": self.yaw_rate
        }


class DroneController:
    """
    드론 제어 클라이언트
    
    Usage:
        controller = DroneController()
        controller.connect()
        controller.takeoff()
        controller.move_to(0, 10, 5)  # x=0, y=10(높이), z=5(앞쪽)
        controller.land()
        controller.disconnect()
    """
    
    def __init__(
        self,
        target_ip: str = "127.0.0.1",
        cmd_port: int = 50100,
        telemetry_port: int = 50200
    ):
        self.target_ip = target_ip
        self.cmd_port = cmd_port
        self.telemetry_port = telemetry_port
        
        self._cmd_socket: Optional[socket.socket] = None
        self._telemetry_socket: Optional[socket.socket] = None
        self._telemetry_thread: Optional[threading.Thread] = None
        self._running = False
        
        self._latest_telemetry: Optional[DroneTelemetry] = None
        self._telemetry_lock = threading.Lock()
        self._telemetry_callbacks: list[Callable[[DroneTelemetry], None]] = []
    
    @property
    def telemetry(self) -> Optional[DroneTelemetry]:
        """최신 텔레메트리 데이터 반환"""
        with self._telemetry_lock:
            return self._latest_telemetry
    
    @property
    def is_connected(self) -> bool:
        return self._running
    
    @property
    def is_armed(self) -> bool:
        t = self.telemetry
        return t.is_armed if t else False
    
    def connect(self) -> bool:
        """드론 시뮬레이터에 연결"""
        if self._running:
            print("[DroneController] Already connected")
            return True
        
        try:
            # 명령 전송용 소켓
            self._cmd_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            
            # 텔레메트리 수신용 소켓
            self._telemetry_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._telemetry_socket.bind(("0.0.0.0", self.telemetry_port))
            self._telemetry_socket.settimeout(0.5)
            
            # 텔레메트리 수신 스레드 시작
            self._running = True
            self._telemetry_thread = threading.Thread(
                target=self._receive_telemetry_loop,
                daemon=True
            )
            self._telemetry_thread.start()
            
            print(f"[DroneController] Connected to {self.target_ip}:{self.cmd_port}")
            print(f"[DroneController] Listening telemetry on port {self.telemetry_port}")
            return True
            
        except Exception as e:
            print(f"[DroneController] Connection failed: {e}")
            self._cleanup()
            return False
    
    def disconnect(self):
        """연결 해제"""
        self._running = False
        self._cleanup()
        print("[DroneController] Disconnected")
    
    def _cleanup(self):
        """리소스 정리"""
        if self._cmd_socket:
            self._cmd_socket.close()
            self._cmd_socket = None
        if self._telemetry_socket:
            self._telemetry_socket.close()
            self._telemetry_socket = None
    
    def _receive_telemetry_loop(self):
        """텔레메트리 수신 루프 (백그라운드 스레드)"""
        while self._running:
            try:
                data, _ = self._telemetry_socket.recvfrom(4096)
                
                # JSON이 아닌 데이터 (영상 등) 빠르게 필터링
                if not data.startswith(b'{'):
                    continue
                    
                try:
                    packet = json.loads(data.decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue  # 잘못된 형식은 무시
                
                telemetry = DroneTelemetry.from_dict(packet)
                
                with self._telemetry_lock:
                    self._latest_telemetry = telemetry
                
                # 콜백 호출
                for callback in self._telemetry_callbacks:
                    try:
                        callback(telemetry)
                    except Exception as e:
                        print(f"[DroneController] Callback error: {e}")
                        
            except socket.timeout:
                continue
            except Exception as e:
                if self._running:
                    print(f"[DroneController] Telemetry receive error: {e}")
    
    def add_telemetry_callback(self, callback: Callable[[DroneTelemetry], None]):
        """텔레메트리 수신 시 호출될 콜백 등록"""
        self._telemetry_callbacks.append(callback)
    
    def remove_telemetry_callback(self, callback: Callable[[DroneTelemetry], None]):
        """콜백 제거"""
        if callback in self._telemetry_callbacks:
            self._telemetry_callbacks.remove(callback)
    
    def _send_command(self, command: DroneCommand):
        """명령 전송"""
        if not self._cmd_socket:
            print("[DroneController] Not connected")
            return
        
        try:
            payload = json.dumps(command.to_dict()).encode("utf-8")
            print(f"[DEBUG] Sending to {self.target_ip}:{self.cmd_port}: {payload.decode()}")
            self._cmd_socket.sendto(payload, (self.target_ip, self.cmd_port))
        except Exception as e:
            print(f"[DroneController] Send error: {e}")
    
    # ============ 모드 변경 명령 ============
    
    def takeoff(self):
        """이륙 명령"""
        print("[DroneController] Takeoff")
        self._send_command(DroneCommand(type="MODE", mode="TAKEOFF"))
    
    def land(self):
        """착륙 명령"""
        print("[DroneController] Land")
        self._send_command(DroneCommand(type="MODE", mode="LAND"))
    
    def set_position_mode(self):
        """위치 제어 모드로 전환"""
        print("[DroneController] Position Mode")
        self._send_command(DroneCommand(type="MODE", mode="POS"))
    
    def set_velocity_mode(self):
        """속도 제어 모드로 전환"""
        print("[DroneController] Velocity Mode")
        self._send_command(DroneCommand(type="MODE", mode="VEL"))
    
    # ============ 위치 제어 명령 (Position Mode) ============
    
    def move_to(self, x: float, y: float, z: float, yaw: float = 0.0):
        """
        목표 위치로 이동 (Home 기준 좌표)
        
        Args:
            x: 좌우 위치 (오른쪽 +)
            y: 높이 (위쪽 +)
            z: 전후 위치 (앞쪽 +)
            yaw: 목표 방향 (degree)
        """
        self._send_command(DroneCommand(
            type="CMD",
            x=x, y=y, z=z, yaw=yaw
        ))
    
    # ============ 속도 제어 명령 (Velocity Mode) ============
    
    def set_velocity(self, vx: float, vy: float, vz: float, yaw: float = 0.0):
        """
        목표 속도 설정 (월드 좌표계 기준)
        
        Args:
            vx: 좌우 속도 (m/s)
            vy: 상승 속도 (m/s)
            vz: 전진 속도 (m/s)
            yaw: 목표 방향 (degree)
        """
        self._send_command(DroneCommand(
            type="CMD",
            x=vx, y=vy, z=vz, yaw=yaw
        ))
    
    def set_velocity_with_yaw_rate(
        self, vx: float, vy: float, vz: float, yaw_rate: float
    ):
        """
        목표 속도 설정 + Yaw 회전 속도
        
        Args:
            vx, vy, vz: 목표 속도 (m/s)
            yaw_rate: Yaw 회전 속도 (deg/s)
        """
        self._send_command(DroneCommand(
            type="CMD",
            mode="VEL",  # 속도 제어 모드
            x=vx, y=vy, z=vz,
            yaw=float("nan"),  # NaN으로 설정하면 yaw_rate만 사용
            yaw_rate=yaw_rate
        ))
    
    def stop(self):
        """정지 (현재 위치 유지)"""
        t = self.telemetry
        if t:
            self.move_to(t.position.x, t.position.y, t.position.z, t.attitude.yaw)
        else:
            self.set_velocity(0, 0, 0)


# 테스트 코드
if __name__ == "__main__":
    import time
    
    controller = DroneController()
    
    if controller.connect():
        # 텔레메트리 출력 콜백
        def print_telemetry(t: DroneTelemetry):
            print(f"\r[{t.time:.1f}s] Mode={t.mode}, Pos={t.position}, Armed={t.is_armed}", end="")
        
        controller.add_telemetry_callback(print_telemetry)
        
        print("\n[Test] Waiting for telemetry...")
        time.sleep(2)
        
        print("\n[Test] Takeoff")
        controller.takeoff()
        time.sleep(5)
        
        print("\n[Test] Move to (5, 10, 10)")
        controller.move_to(5, 10, 10)
        time.sleep(5)
        
        print("\n[Test] Land")
        controller.land()
        time.sleep(5)
        
        controller.disconnect()
