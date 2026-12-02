
from pathlib import Path

from backend.app.vision.zone_config import ZONES


# Project video directory
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

VIDEO_PATH = BASE_DIR / r"video_2026-12-01_12-36-16.mp4"


CAMERA_CONFIGS = [

    {
        "camera_id": "CAM_01",
        "name": "Laptop Webcam",
        "source": 0,
        "source_type": "webcam",
        "zones": ZONES,
        "enabled": True
    },

    {
        "camera_id": "CAM_02",
        "name": "MKV Test Video",
        "source": str(VIDEO_PATH),
        "source_type": "video",
        "zones": [],
        "enabled": True
    }

]


def validate_camera_configs():

    for camera in CAMERA_CONFIGS:

        camera_id = camera["camera_id"]
        source = camera["source"]

        if not camera.get("enabled", True):
            continue

        if camera["source_type"] == "video":

            if not Path(source).is_file():
                raise FileNotFoundError(
                    f"{camera_id}: Video file not found: {source}"
                )

        print(
            f"[OK] {camera_id} | "
            f"{camera['name']} | "
            f"{camera['source_type']}"
        )


if __name__ == "__main__":
    validate_camera_configs()
