"""
영상 수신 모듈 v2
CameraImageSender (JPEG UDP) 및 FFmpegStreamer (mpegts) 모두 지원
"""
import socket
import threading
import subprocess
import numpy as np
import cv2
from typing import Optional


class JpegVideoReceiver:
    """
    Unity CameraImageSender에서 JPEG 이미지를 UDP로 수신
    """
    
    def __init__(self, port: int = 50300, width: int = 640, height: int = 480):
        self.port = port
        self.width = width
        self.height = height
        
        self._socket: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        
        self._latest_frame: Optional[np.ndarray] = None
        self._frame_lock = threading.Lock()
        self._frame_count = 0
    
    def start(self) -> bool:
        """영상 수신 시작"""
        if self._running:
            return True
        
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._socket.bind(("0.0.0.0", self.port))
            self._socket.settimeout(0.5)
            
            self._running = True
            self._thread = threading.Thread(target=self._receive_loop, daemon=True)
            self._thread.start()
            
            print(f"[JpegVideoReceiver] Started. Listening on udp://0.0.0.0:{self.port}")
            return True
            
        except Exception as e:
            print(f"[JpegVideoReceiver] Failed to start: {e}")
            return False
    
    def stop(self):
        """영상 수신 종료"""
        self._running = False
        if self._socket:
            self._socket.close()
            self._socket = None
        print("[JpegVideoReceiver] Stopped")
    
    def _receive_loop(self):
        """JPEG 수신 루프"""
        while self._running:
            try:
                # UDP 패킷 수신 (최대 65KB)
                data, _ = self._socket.recvfrom(65535)
                
                # JPEG 디코딩
                frame = cv2.imdecode(
                    np.frombuffer(data, dtype=np.uint8),
                    cv2.IMREAD_COLOR
                )
                
                if frame is not None:
                    with self._frame_lock:
                        self._latest_frame = frame
                        self._frame_count += 1
                        
            except socket.timeout:
                continue
            except Exception as e:
                if self._running:
                    print(f"[JpegVideoReceiver] Receive error: {e}")
    
    def get_frame(self) -> Optional[np.ndarray]:
        """최신 프레임 반환"""
        with self._frame_lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None
    
    @property
    def frame_count(self) -> int:
        return self._frame_count


class FFmpegVideoReceiver:
    """
    Unity FFmpegStreamer에서 H.264/mpegts 스트림 수신
    """
    
    def __init__(self, port: int = 3333, width: int = 640, height: int = 480):
        self.port = port
        self.width = width
        self.height = height
        
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        
        self._latest_frame: Optional[np.ndarray] = None
        self._frame_lock = threading.Lock()
        self._frame_count = 0
    
    def start(self) -> bool:
        """FFmpeg 프로세스 시작"""
        if self._running:
            return True
        
        try:
            # FFmpeg 명령어
            cmd = [
                "ffmpeg",
                "-fflags", "nobuffer",
                "-flags", "low_delay",
                "-i", f"udp://0.0.0.0:{self.port}",
                "-f", "rawvideo",
                "-pix_fmt", "bgr24",
                "-an",
                "-sn",
                "pipe:1"
            ]
            
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=10**8
            )
            
            self._running = True
            self._thread = threading.Thread(target=self._read_frames, daemon=True)
            self._thread.start()
            
            print(f"[FFmpegVideoReceiver] Started. Listening on udp://0.0.0.0:{self.port}")
            return True
            
        except Exception as e:
            print(f"[FFmpegVideoReceiver] Failed to start: {e}")
            return False
    
    def stop(self):
        """FFmpeg 프로세스 종료"""
        self._running = False
        if self._process:
            self._process.terminate()
            self._process = None
        print("[FFmpegVideoReceiver] Stopped")
    
    def _read_frames(self):
        """FFmpeg 출력에서 프레임 읽기"""
        frame_size = self.width * self.height * 3
        
        while self._running and self._process:
            try:
                raw = self._process.stdout.read(frame_size)
                if len(raw) != frame_size:
                    continue
                
                frame = np.frombuffer(raw, dtype=np.uint8).reshape(
                    (self.height, self.width, 3)
                )
                
                with self._frame_lock:
                    self._latest_frame = frame
                    self._frame_count += 1
                    
            except Exception as e:
                if self._running:
                    print(f"[FFmpegVideoReceiver] Read error: {e}")
    
    def get_frame(self) -> Optional[np.ndarray]:
        """최신 프레임 반환"""
        with self._frame_lock:
            return self._latest_frame.copy() if self._latest_frame is not None else None
    
    @property
    def frame_count(self) -> int:
        return self._frame_count


# 기존 호환성을 위한 alias
VideoReceiver = FFmpegVideoReceiver


def create_video_receiver(mode: str = "JPEG", **kwargs):
    """
    설정에 따라 적절한 VideoReceiver 생성
    
    Args:
        mode: "JPEG" 또는 "FFMPEG"
        **kwargs: port, width, height 등
    """
    if mode.upper() == "JPEG":
        return JpegVideoReceiver(**kwargs)
    else:
        return FFmpegVideoReceiver(**kwargs)
