
import logging

from camera_config import CAMERA_CONFIGS
from backend.app.vision.multi_camera_manager import MultiCameraManager
import torch

torch.set_num_threads(2)
torch.set_num_interop_threads(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def main():
    manager = MultiCameraManager(
        camera_configs=CAMERA_CONFIGS,
        model_path="yolo11n.pt"
    )

    manager.run()


if __name__ == "__main__":
    main()
