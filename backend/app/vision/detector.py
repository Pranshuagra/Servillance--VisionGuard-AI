
import cv2
import logging
from ultralytics import YOLO

logger = logging.getLogger(__name__)


class ObjectDetector:

    def __init__(self, model_path="yolo11n.pt", confidence=0.35):

        logger.info("Loading YOLO model...")

        self.model = YOLO(model_path)
        self.confidence = confidence
        self.image_size = 480

        logger.info("YOLO model loaded successfully")

    def detect(self, frame):

        results = self.model.predict(
            source=frame,
            conf=self.confidence,
            imgsz=self.image_size,
            device="cpu",
            verbose=False
        )

        return results[0]

    def track(self, frame):

        results = self.model.track(
            source=frame,
            persist=True,
            tracker="bytetrack.yaml",
            conf=self.confidence,
            imgsz=self.image_size,
            device="cpu",
            verbose=False
        )

        result = results[0]

        if result.boxes is not None:
            logger.info(
                "YOLO detections: %d",
                len(result.boxes)
            )
        else:
            logger.info("YOLO detections: 0")

        return result


    def draw_detections(self, frame, result):

        object_count = 0
        boxes = result.boxes

        if boxes is None:
            return frame, object_count

        for index, box in enumerate(boxes):

            x1, y1, x2, y2 = map(
                int, box.xyxy[0].tolist()
            )

            class_id = int(box.cls[0].item())
            class_name = result.names[class_id]
            confidence = float(box.conf[0].item())

            track_id = None

            if boxes.id is not None:
                track_id = int(boxes.id[index].item())

            object_count += 1

            label = (
                f"{class_name} ID:{track_id} {confidence * 100:.1f}%"
                if track_id is not None
                else f"{class_name} {confidence * 100:.1f}%"
            )

            cv2.rectangle(
                frame, (x1, y1), (x2, y2),
                (0, 255, 0), 2
            )

            cv2.putText(
                frame, label,
                (x1, max(y1 - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6, (0, 255, 0), 2
            )

        return frame, object_count
