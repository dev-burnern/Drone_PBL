"""
객체 추적 모듈
탐지된 객체를 선택하고 드론이 따라가도록 제어합니다.
"""
import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple, List
from .detector import Detection


@dataclass
class TrackingTarget:
    """추적 대상 정보"""
    detection: Detection
    offset_x: float         # 화면 중앙에서 X 오프셋 (-1 ~ 1)
    offset_y: float         # 화면 중앙에서 Y 오프셋 (-1 ~ 1)
    relative_size: float    # 화면 대비 상대 크기 (0 ~ 1)


@dataclass  
class TrackingCommand:
    """추적용 드론 명령"""
    vx: float   # 좌/우 속도
    vy: float   # 상/하 속도
    vz: float   # 전/후 속도
    yaw_rate: float  # 회전 속도


class ObjectTracker:
    """
    객체 추적기
    
    탐지된 객체 중 하나를 선택하고, 드론이 해당 객체를
    화면 중앙에 유지하도록 제어 명령을 생성합니다.
    """
    
    def __init__(
        self,
        frame_width: int = 640,
        frame_height: int = 480,
        tracking_speed: float = 5.0,      # 최대 추적 속도 (m/s)
        yaw_rate: float = 30.0,           # 최대 회전 속도 (deg/s)
        target_size_ratio: float = 0.15,  # 목표 객체 크기 비율
        deadzone: float = 0.1             # 중앙 근처 데드존
    ):
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.tracking_speed = tracking_speed
        self.yaw_rate = yaw_rate
        self.target_size_ratio = target_size_ratio
        self.deadzone = deadzone
        
        # 현재 추적 대상
        self._target: Optional[TrackingTarget] = None
        self._tracking_enabled = False
        self._last_target_center: Optional[Tuple[int, int]] = None
    
    @property
    def is_tracking(self) -> bool:
        return self._tracking_enabled and self._target is not None
    
    @property
    def target(self) -> Optional[TrackingTarget]:
        return self._target
    
    def enable_tracking(self):
        """추적 모드 활성화"""
        self._tracking_enabled = True
        print("[Tracker] Tracking ENABLED")
    
    def disable_tracking(self):
        """추적 모드 비활성화"""
        self._tracking_enabled = False
        self._target = None
        self._last_target_center = None
        print("[Tracker] Tracking DISABLED")
    
    def toggle_tracking(self):
        """추적 모드 토글"""
        if self._tracking_enabled:
            self.disable_tracking()
        else:
            self.enable_tracking()
    
    def select_target_at(self, x: int, y: int, detections: List[Detection]) -> bool:
        """
        화면 좌표에서 가장 가까운 객체를 추적 대상으로 선택
        
        Args:
            x, y: 클릭 좌표
            detections: 탐지된 객체 리스트
            
        Returns:
            성공 여부
        """
        if not detections:
            return False
        
        # 클릭 좌표와 가장 가까운 객체 찾기
        min_dist = float('inf')
        closest = None
        
        for det in detections:
            cx, cy = det.center
            dist = np.sqrt((cx - x)**2 + (cy - y)**2)
            
            # 바운딩 박스 내부 클릭이면 우선
            x1, y1, x2, y2 = det.bbox
            if x1 <= x <= x2 and y1 <= y <= y2:
                dist = 0
            
            if dist < min_dist:
                min_dist = dist
                closest = det
        
        if closest and min_dist < 100:  # 100픽셀 이내
            self._update_target(closest)
            self._tracking_enabled = True
            print(f"[Tracker] Target selected: {closest.class_name}")
            return True
        
        return False
    
    def select_largest_target(self, detections: List[Detection], class_name: Optional[str] = None) -> bool:
        """
        가장 큰 객체를 추적 대상으로 선택
        
        Args:
            detections: 탐지된 객체 리스트
            class_name: 선택할 클래스 (None이면 모두)
            
        Returns:
            성공 여부
        """
        if not detections:
            return False
        
        # 필터링
        if class_name:
            detections = [d for d in detections if d.class_name == class_name]
        
        if not detections:
            return False
        
        # 가장 큰 객체
        largest = max(detections, key=lambda d: d.area)
        self._update_target(largest)
        self._tracking_enabled = True
        print(f"[Tracker] Largest target selected: {largest.class_name}")
        return True
    
    def _update_target(self, detection: Detection):
        """추적 대상 업데이트"""
        cx, cy = detection.center
        frame_cx = self.frame_width // 2
        frame_cy = self.frame_height // 2
        
        # 정규화된 오프셋 (-1 ~ 1)
        offset_x = (cx - frame_cx) / (self.frame_width / 2)
        offset_y = (cy - frame_cy) / (self.frame_height / 2)
        
        # 상대 크기
        frame_area = self.frame_width * self.frame_height
        relative_size = detection.area / frame_area
        
        self._target = TrackingTarget(
            detection=detection,
            offset_x=offset_x,
            offset_y=offset_y,
            relative_size=relative_size
        )
        self._last_target_center = detection.center
    
    def update(self, detections: List[Detection]) -> Optional[TrackingTarget]:
        """
        프레임 업데이트 - 추적 대상 갱신
        
        Args:
            detections: 현재 프레임의 탐지 결과
            
        Returns:
            현재 추적 대상 (없으면 None)
        """
        if not self._tracking_enabled or not detections:
            return None
        
        # 이전 타겟이 있으면, 가장 가까운 같은 클래스 객체 찾기
        if self._target and self._last_target_center:
            last_cx, last_cy = self._last_target_center
            target_class = self._target.detection.class_name
            
            # 같은 클래스만 필터
            same_class = [d for d in detections if d.class_name == target_class]
            
            if same_class:
                # 이전 위치와 가장 가까운 객체
                closest = min(same_class, key=lambda d: 
                    np.sqrt((d.center[0] - last_cx)**2 + (d.center[1] - last_cy)**2))
                self._update_target(closest)
                return self._target
        
        # 타겟이 없으면 가장 큰 객체 선택
        if detections:
            largest = max(detections, key=lambda d: d.area)
            self._update_target(largest)
            return self._target
        
        return None
    
    def get_tracking_command(self) -> Optional[TrackingCommand]:
        """
        현재 추적 상태 기반으로 드론 제어 명령 생성
        
        Returns:
            드론 제어 명령 (추적 중이 아니면 None)
        """
        if not self.is_tracking or self._target is None:
            return None
        
        target = self._target
        
        # 데드존 적용
        def apply_deadzone(value: float) -> float:
            if abs(value) < self.deadzone:
                return 0.0
            sign = 1 if value > 0 else -1
            return sign * (abs(value) - self.deadzone) / (1.0 - self.deadzone)
        
        # X 오프셋 → Yaw 회전 (객체가 왼쪽이면 왼쪽으로 회전)
        yaw = apply_deadzone(target.offset_x) * self.yaw_rate
        
        # Y 오프셋 → 상하 이동 (객체가 위쪽이면 상승)
        vy = -apply_deadzone(target.offset_y) * self.tracking_speed * 0.5
        
        # 크기 기반 전후 이동 (객체가 작으면 전진)
        size_error = self.target_size_ratio - target.relative_size
        vz = np.clip(size_error * 20, -1, 1) * self.tracking_speed
        
        return TrackingCommand(
            vx=0.0,      # 좌우 이동은 Yaw로 대체
            vy=vy,
            vz=vz,
            yaw_rate=yaw
        )
