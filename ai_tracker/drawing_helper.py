
    def _draw_tracking_target(self, frame, target):
        """추적 타겟만 강조 표시"""
        # 바운딩 박스
        x1, y1, x2, y2 = target.detection.bbox
        
        # 굵은 녹색 박스
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)
        
        # 코너 강조 (L자 모양)
        line_len = min(x2-x1, y2-y1) // 4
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

        # 정보 표시 패널 (박스 상단)
        info_text = f"TARGET: {target.detection.class_name.upper()}"
        conf_text = f"CONF: {target.detection.confidence:.2f}"
        dist_text = f"SIZE: {target.relative_size*100:.1f}%"
        
        # 텍스트 배경
        cv2.rectangle(frame, (x1, y1 - 60), (x1 + 200, y1), (0, 0, 0), -1)
        
        # 텍스트 출력 (흰색)
        cv2.putText(frame, info_text, (x1 + 5, y1 - 40), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.putText(frame, f"{conf_text} | {dist_text}", (x1 + 5, y1 - 15), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
