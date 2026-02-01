"""
YOLOv8 객체 탐지 모듈
배(boat)와 자동차(car)를 실시간으로 탐지합니다.
"""
from ultralytics import YOLO
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class Detection:
    """탐지된 객체 정보"""
    class_id: int           # 클래스 ID (COCO)
    class_name: str         # 클래스 이름
    confidence: float       # 신뢰도 (0~1)
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    center: Tuple[int, int]  # 중심 좌표 (cx, cy)
    area: int               # 바운딩 박스 면적


class ObjectDetector:
    """YOLOv8 기반 객체 탐지기"""
    
    # COCO 클래스 중 추적 대상
    TARGET_CLASSES = {
        2: 'car',
        5: 'bus',
        7: 'truck',
        8: 'boat',
    }
    
    def __init__(
        self, 
        model_path: str = 'yolov8n.pt',  # nano 모델 (빠름)
        confidence_threshold: float = 0.5,
        device: str = 'cpu'  # 'cuda' for GPU
    ):
        """
        Args:
            model_path: YOLOv8 모델 경로 (또는 모델 이름)
            confidence_threshold: 최소 신뢰도
            device: 추론 디바이스 ('cpu' 또는 'cuda')
        """
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.model: Optional[YOLO] = None
        self._initialized = False
        self._model_path = model_path
    
    def init(self) -> bool:
        """모델 초기화"""
        try:
            print(f"[Detector] Loading YOLOv8 model: {self._model_path}")
            
            # Standard PyTorch loading
            self.model = YOLO(self._model_path)
            
            self._initialized = True
            print(f"[Detector] Model loaded successfully (path: {self._model_path})")
            return True
        except Exception as e:
            print(f"[Detector] Failed to load model: {e}")
            return False
    
    def detect(self, frame: np.ndarray) -> List[Detection]:
        """
        프레임에서 객체 탐지
        
        Args:
            frame: BGR 이미지 (numpy array)
            
        Returns:
            탐지된 객체 리스트
        """
        if not self._initialized or self.model is None:
            return []
        
        # YOLOv8 추론
        results = self.model.predict(
            frame,
            conf=self.confidence_threshold,
            device=self.device,
            verbose=False
        )
        
        detections = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
                
            for i in range(len(boxes)):
                class_id = int(boxes.cls[i])
                confidence = float(boxes.conf[i])
                
                # [DEBUG] 탐지된 모든 객체 출력 (무엇으로 오인하는지 확인)
                # print(f"[DEBUG] Raw detention: {self.model.names[class_id]} ({confidence:.2f})")
                
                # 타겟 클래스만 필터링
                if class_id not in self.TARGET_CLASSES:
                    continue
                
                x1, y1, x2, y2 = map(int, boxes.xyxy[i])
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                area = (x2 - x1) * (y2 - y1)
                
                detections.append(Detection(
                    class_id=class_id,
                    class_name=self.TARGET_CLASSES[class_id],
                    confidence=confidence,
                    bbox=(x1, y1, x2, y2),
                    center=(cx, cy),
                    area=area
                ))
        
        return detections
    
    def close(self):
        """리소스 정리"""
        self.model = None
        self._initialized = False
        print("[Detector] Closed")


def draw_detections(frame: np.ndarray, detections: List[Detection]) -> np.ndarray:
    """
    프레임에 탐지 결과 그리기
    
    Args:
        frame: 원본 프레임
        detections: 탐지된 객체 리스트
        
    Returns:
        바운딩 박스가 그려진 프레임
    """
    import cv2
    
    output = frame.copy()
    
    colors = {
        'car': (0, 255, 0),    # 초록
        'bus': (0, 200, 0),
        'truck': (0, 150, 0),
        'boat': (255, 0, 0),   # 파랑
    }
    
    for det in detections:
        x1, y1, x2, y2 = det.bbox
        color = colors.get(det.class_name, (255, 255, 255))
        
        # 바운딩 박스
        cv2.rectangle(output, (x1, y1), (x2, y2), color, 2)
        
        # 중심점
        cv2.circle(output, det.center, 5, color, -1)
        
        # 라벨
        label = f"{det.class_name} {det.confidence:.2f}"
        (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(output, (x1, y1 - 20), (x1 + w, y1), color, -1)
        cv2.putText(output, label, (x1, y1 - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    
    return output


if __name__ == "__main__":
    import cv2
    
    detector = ObjectDetector()
    if not detector.init():
        exit(1)
    
    # 웹캠 테스트
    cap = cv2.VideoCapture(0)
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        detections = detector.detect(frame)
        output = draw_detections(frame, detections)
        
        cv2.imshow("YOLOv8 Detection", output)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
    detector.close()
