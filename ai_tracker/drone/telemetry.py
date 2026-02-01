"""
드론 텔레메트리 데이터 클래스
Unity DroneManager.cs의 DroneTelemetry 구조와 일치
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Vector3:
    """3D 벡터 (Unity 좌표계: Y-up)"""
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    
    @classmethod
    def from_dict(cls, data: dict) -> "Vector3":
        return cls(
            x=data.get("x", 0.0),
            y=data.get("y", 0.0),
            z=data.get("z", 0.0)
        )
    
    def __repr__(self) -> str:
        return f"({self.x:.2f}, {self.y:.2f}, {self.z:.2f})"


@dataclass
class Attitude:
    """드론 자세 (Roll, Pitch, Yaw in degrees)"""
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    
    @classmethod
    def from_dict(cls, data: dict) -> "Attitude":
        return cls(
            roll=data.get("roll", 0.0),
            pitch=data.get("pitch", 0.0),
            yaw=data.get("yaw", 0.0)
        )
    
    def __repr__(self) -> str:
        return f"(R:{self.roll:.1f}°, P:{self.pitch:.1f}°, Y:{self.yaw:.1f}°)"


@dataclass
class DroneTelemetry:
    """
    드론 텔레메트리 데이터
    Unity DroneManager.cs의 DroneTelemetry 구조와 매핑
    """
    time: float = 0.0
    mode: str = "Disarmed"
    is_armed: bool = False
    battery: float = 12.6
    dist_bottom: float = -1.0
    position: Vector3 = None
    velocity: Vector3 = None
    acceleration: Vector3 = None
    attitude: Attitude = None
    angular_vel: Attitude = None
    
    def __post_init__(self):
        if self.position is None:
            self.position = Vector3()
        if self.velocity is None:
            self.velocity = Vector3()
        if self.acceleration is None:
            self.acceleration = Vector3()
        if self.attitude is None:
            self.attitude = Attitude()
        if self.angular_vel is None:
            self.angular_vel = Attitude()
    
    @classmethod
    def from_dict(cls, data: dict) -> "DroneTelemetry":
        """JSON 딕셔너리에서 텔레메트리 객체 생성"""
        return cls(
            time=data.get("time", 0.0),
            mode=data.get("mode", "Disarmed"),
            is_armed=data.get("isArmed", False),
            battery=data.get("battery", 12.6),
            dist_bottom=data.get("dist_bottom", -1.0),
            position=Vector3.from_dict(data.get("position", {})),
            velocity=Vector3.from_dict(data.get("velocity", {})),
            acceleration=Vector3.from_dict(data.get("acceleration", {})),
            attitude=Attitude.from_dict(data.get("attitude", {})),
            angular_vel=Attitude.from_dict(data.get("angularVel", {}))
        )
    
    def __repr__(self) -> str:
        return (
            f"DroneTelemetry(\n"
            f"  time={self.time:.2f}s, mode={self.mode}, armed={self.is_armed}\n"
            f"  battery={self.battery:.2f}V, dist_bottom={self.dist_bottom:.2f}m\n"
            f"  position={self.position}\n"
            f"  velocity={self.velocity}\n"
            f"  attitude={self.attitude}\n"
            f")"
        )
