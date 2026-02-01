from ultralytics import YOLO
import shutil
import os

def setup_model():
    print("="*50)
    print("YOLOv8 Small Model Download")
    print("="*50)

    # 1. Download YOLOv8 Large model if not exists
    model_name = 'yolov8l.pt'
    if not os.path.exists(model_name):
        print(f"[1/3] Downloading {model_name}...")
        model = YOLO(model_name)
    else:
        print(f"[1/3] {model_name} already exists.")
        model = YOLO(model_name)

    print("\n[3/3] Setup complete!")
    print(f"Model path to use: {model_name}")
    print("NOTE: OpenVINO/ONNX export skipped due to Unicode path issues.")

if __name__ == "__main__":
    setup_model()
