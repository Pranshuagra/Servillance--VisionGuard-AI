import logging
import threading
import time
from copy import deepcopy
from urllib.parse import urlparse

import cv2

from backend.app.services.event_service import save_events
from backend.app.services.redis_service import publish_event
from backend.app.vision.video_source import VideoSource
from backend.app.vision.detector import ObjectDetector
from backend.app.vision.event_detector import EventDetector

logger = logging.getLogger(__name__)


class MultiCameraManager:
    """
    Manages multiple video sources.

    Cameras can be added, removed, started and stopped while the manager
    is running. Capture is performed in one thread per camera; inference
    is performed by the manager loop using the newest available frame.
    """

    def __init__(self, camera_configs=None, model_path="yolo11n.pt"):
        self.camera_configs = list(camera_configs or [])
        self.cameras = {}
        self.model_path = model_path

        self.running = False
        self.initialized = False

        self.latest_frames = {}
        self.frame_lock = threading.RLock()
        self.camera_lock = threading.RLock()

        self.capture_threads = {}

        self.target_width = 480
        self.jpeg_quality = 75

    # ------------------------------------------------------------------
    # Camera creation and validation
    # ------------------------------------------------------------------

    def _validate_config(self, config):
        if not isinstance(config, dict):
            raise ValueError("Camera configuration must be a JSON object")

        camera_id = str(config.get("camera_id", "")).strip()
        name = str(config.get("name") or camera_id).strip()
        source_type = str(config.get("source_type", "")).strip().lower()
        source = config.get("source")

        if not camera_id:
            raise ValueError("camera_id is required")
        if not name:
            raise ValueError("Camera name is required")
        if source_type not in {"webcam", "video", "rtsp"}:
            raise ValueError("source_type must be webcam, video or rtsp")

        if source_type == "webcam":
            try:
                source = int(source)
            except (TypeError, ValueError):
                raise ValueError("Webcam source must be an integer device index")
            if source < 0:
                raise ValueError("Webcam source cannot be negative")

        elif source_type == "video":
            if not isinstance(source, str) or not source.strip():
                raise ValueError("Video source must be a non-empty file path")
            source = source.strip()

        elif source_type == "rtsp":
            if not isinstance(source, str) or not source.strip():
                raise ValueError("RTSP source URL is required")
            source = source.strip()
            parsed = urlparse(source)
            if parsed.scheme.lower() not in {"rtsp", "rtsps"} or not parsed.hostname:
                raise ValueError("Enter a valid RTSP/RTSPS URL")

        return {
            "camera_id": camera_id,
            "name": name,
            "source": source,
            "source_type": source_type,
            "zones": config.get("zones") or [],
            "enabled": bool(config.get("enabled", True)),
        }

    def _build_camera(self, config):
        camera_id = config["camera_id"]

        source = VideoSource(source=config["source"])
        detector = ObjectDetector(
            model_path=self.model_path,
            confidence=0.35
        )
        event_detector = EventDetector(
            zones=config.get("zones", []),
            loitering_seconds=10,
            camera_id=camera_id
        )

        return {
            "source": source,
            "detector": detector,
            "event_detector": event_detector,
            "name": config.get("name", camera_id),
            "source_type": config.get("source_type", "unknown"),
            "connected": False,
            "enabled": bool(config.get("enabled", True)),
            "removed": False,
            "stop_event": threading.Event(),
            "latest_frame": None,
            "frame_id": 0,
            "processed_frame_id": 0,
            "capture_fps": 0,
            "processing_fps": 0,
            "last_fps_time": time.monotonic(),
            "processed_count": 0,
        }

    def initialize(self):
        """Initialize configured cameras once. Disabled cameras are skipped."""
        with self.camera_lock:
            if self.initialized:
                return bool(self.cameras)

            for raw_config in self.camera_configs:
                if not raw_config.get("enabled", True):
                    continue

                try:
                    config = self._validate_config(raw_config)
                    camera_id = config["camera_id"]

                    if camera_id in self.cameras:
                        logger.warning("Duplicate camera ID skipped: %s", camera_id)
                        continue

                    self.cameras[camera_id] = self._build_camera(config)
                    logger.info("%s initialized", camera_id)

                except Exception:
                    logger.exception(
                        "Failed to initialize camera config: %s",
                        raw_config.get("camera_id", "unknown")
                    )

            self.initialized = True
            return len(self.cameras) > 0

    # ------------------------------------------------------------------
    # Camera worker lifecycle
    # ------------------------------------------------------------------

    def _start_capture_worker(self, camera_id, camera):
        with self.camera_lock:
            existing = self.capture_threads.get(camera_id)
            if existing and existing.is_alive():
                return True

            camera["stop_event"].clear()
            worker = threading.Thread(
                target=self.capture_camera,
                args=(camera_id, camera),
                name=f"Capture-{camera_id}",
                daemon=True
            )
            self.capture_threads[camera_id] = worker
            worker.start()
            return True

    def connect_all(self):
        """Start capture workers for all enabled configured cameras."""
        with self.camera_lock:
            camera_items = list(self.cameras.items())

        for camera_id, camera in camera_items:
            if camera.get("enabled", True) and not camera.get("removed", False):
                self._start_capture_worker(camera_id, camera)

    def start_camera(self, camera_id):
        """Start or reconnect one registered camera."""
        with self.camera_lock:
            camera = self.cameras.get(camera_id)
            if camera is None:
                return False, "Camera not found"
            if camera.get("removed"):
                return False, "Camera has been removed"

            camera["enabled"] = True
            camera["stop_event"].clear()

        self._start_capture_worker(camera_id, camera)
        return True, f"{camera_id} start requested"

    def stop_camera(self, camera_id):
        """Stop one camera but keep its configuration for a later restart."""
        with self.camera_lock:
            camera = self.cameras.get(camera_id)
            if camera is None:
                return False, "Camera not found"

            camera["enabled"] = False
            camera["stop_event"].set()
            worker = self.capture_threads.get(camera_id)

        if worker and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=3)

        try:
            camera["source"].release()
        except Exception:
            logger.exception("Camera release failed: %s", camera_id)

        camera["connected"] = False
        camera["latest_frame"] = None

        with self.frame_lock:
            self.latest_frames.pop(camera_id, None)

        with self.camera_lock:
            self.capture_threads.pop(camera_id, None)

        logger.info("%s stopped", camera_id)
        return True, f"{camera_id} stopped"

    def add_camera(self, raw_config):
        """Register a new camera and start it immediately if manager is running."""
        config = self._validate_config(raw_config)
        camera_id = config["camera_id"]

        with self.camera_lock:
            if camera_id in self.cameras:
                return False, f"Camera ID already exists: {camera_id}"

            camera = self._build_camera(config)
            self.cameras[camera_id] = camera
            self.camera_configs.append(deepcopy(config))

        logger.info("%s added at runtime", camera_id)

        if self.running and config["enabled"]:
            self._start_capture_worker(camera_id, camera)

        return True, f"{camera_id} added successfully"

    def remove_camera(self, camera_id):
        """Stop and permanently remove a camera from the active manager."""
        with self.camera_lock:
            camera = self.cameras.get(camera_id)
            if camera is None:
                return False, "Camera not found"

            camera["removed"] = True
            camera["enabled"] = False
            camera["stop_event"].set()
            worker = self.capture_threads.get(camera_id)

        if worker and worker.is_alive() and worker is not threading.current_thread():
            worker.join(timeout=3)

        try:
            camera["source"].release()
        except Exception:
            logger.exception("Camera release failed: %s", camera_id)

        with self.camera_lock:
            self.cameras.pop(camera_id, None)
            self.capture_threads.pop(camera_id, None)
            self.camera_configs = [
                item for item in self.camera_configs
                if str(item.get("camera_id")) != camera_id
            ]

        with self.frame_lock:
            self.latest_frames.pop(camera_id, None)

        logger.info("%s removed", camera_id)
        return True, f"{camera_id} removed successfully"

    def get_camera_status(self):
        """Return safe camera metadata; source URLs and credentials are excluded."""
        with self.camera_lock:
            return [
                {
                    "camera_id": camera_id,
                    "name": camera.get("name", camera_id),
                    "source_type": camera.get("source_type", "unknown"),
                    "connected": bool(camera.get("connected")),
                    "enabled": bool(camera.get("enabled")),
                    "processing_fps": round(
                        float(camera.get("processing_fps", 0)), 2
                    ),
                }
                for camera_id, camera in self.cameras.items()
            ]

    # ------------------------------------------------------------------
    # Frame capture and processing
    # ------------------------------------------------------------------

    def get_frame(self, camera_id):
        """Return the latest annotated JPEG frame."""
        with self.frame_lock:
            return self.latest_frames.get(camera_id)

    def capture_camera(self, camera_id, camera):
        """Capture frames independently for this camera."""
        logger.info("%s capture worker started", camera_id)

        source = camera["source"]
        is_video_file = camera.get("source_type") == "video"
        next_frame_time = time.monotonic()
        frame_interval = 0.0

        while self.running and not camera["stop_event"].is_set():
            try:
                if not camera["connected"]:
                    if not source.connect():
                        time.sleep(1)
                        continue

                    camera["connected"] = True
                    next_frame_time = time.monotonic()
                    logger.info("%s connected/reconnected", camera_id)

                if is_video_file and source.cap is not None:
                    fps = source.cap.get(cv2.CAP_PROP_FPS)
                    if not fps or fps < 1 or fps > 120:
                        fps = 25
                    frame_interval = 1.0 / fps

                frame = source.read()

                if frame is None:
                    camera["connected"] = False
                    time.sleep(0.1)
                    continue

                if is_video_file and frame_interval > 0:
                    next_frame_time += frame_interval
                    delay = next_frame_time - time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
                    else:
                        next_frame_time = time.monotonic()

                with self.frame_lock:
                    if camera["stop_event"].is_set():
                        break
                    camera["latest_frame"] = frame.copy()
                    camera["frame_id"] += 1

            except Exception:
                logger.exception("%s capture worker error", camera_id)
                camera["connected"] = False
                time.sleep(1)

        logger.info("%s capture worker stopped", camera_id)

    def process_camera_frame(self, camera_id, camera, frame):
        """Run detection, tracking, event processing and event publishing."""
        try:
            if camera.get("removed") or not camera.get("enabled"):
                return

            height, width = frame.shape[:2]

            if width > self.target_width:
                new_height = int(height * self.target_width / width)
                frame = cv2.resize(
                    frame,
                    (self.target_width, new_height),
                    interpolation=cv2.INTER_AREA
                )

            result = camera["detector"].track(frame)

            annotated_frame, object_count = (
                camera["detector"].draw_detections(frame, result)
            )

            annotated_frame, events, total_zone_count = (
                camera["event_detector"].process(annotated_frame, result)
            )

            cv2.putText(
                annotated_frame,
                f"{camera_id} | {camera['name']}",
                (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            camera["processed_count"] += 1
            now = time.monotonic()
            elapsed = now - camera["last_fps_time"]

            if elapsed >= 5:
                camera["processing_fps"] = camera["processed_count"] / elapsed
                camera["processed_count"] = 0
                camera["last_fps_time"] = now

                logger.info(
                    "%s | Processing FPS: %.2f | Objects: %s",
                    camera_id,
                    camera["processing_fps"],
                    object_count
                )

            cv2.putText(
                annotated_frame,
                f"FPS: {camera['processing_fps']:.1f}",
                (15, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 255, 255),
                2
            )

            success, buffer = cv2.imencode(
                ".jpg",
                annotated_frame,
                [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
            )

            if success and not camera.get("removed"):
                with self.frame_lock:
                    if not camera.get("removed"):
                        self.latest_frames[camera_id] = buffer.tobytes()

            if events and not camera.get("removed"):
                try:
                    saved_count = save_events(events)
                    logger.info(
                        "%s | PostgreSQL saved: %s",
                        camera_id,
                        saved_count
                    )
                except Exception:
                    logger.exception("PostgreSQL save failed: %s", camera_id)

                for event in events:
                    try:
                        message_id = publish_event(event)
                        if message_id:
                            logger.info(
                                "%s | Redis event published: %s",
                                camera_id,
                                message_id
                            )
                    except Exception:
                        logger.exception("Redis publishing failed: %s", camera_id)

        except Exception:
            logger.exception("Frame processing failed: %s", camera_id)

    # ------------------------------------------------------------------
    # Main processing loop and shutdown
    # ------------------------------------------------------------------

    def process_cameras(self):
        """Run the central inference loop while capture workers run independently."""
        if self.running:
            logger.warning("MultiCameraManager is already running")
            return

        self.running = True
        self.connect_all()

        logger.info("MultiCameraManager processing started")

        try:
            while self.running:
                with self.camera_lock:
                    camera_items = list(self.cameras.items())

                active_cameras = 0
                processed_any = False

                for camera_id, camera in camera_items:
                    if (
                        not self.running
                        or camera.get("removed")
                        or not camera.get("enabled")
                    ):
                        continue

                    if not camera["connected"]:
                        continue

                    active_cameras += 1

                    with self.frame_lock:
                        frame = camera["latest_frame"]
                        frame_id = camera["frame_id"]

                        if frame is None or frame_id == camera["processed_frame_id"]:
                            continue

                        frame = frame.copy()
                        camera["processed_frame_id"] = frame_id

                    processed_any = True
                    self.process_camera_frame(camera_id, camera, frame)

                if active_cameras == 0 or not processed_any:
                    time.sleep(0.02)

        except KeyboardInterrupt:
            logger.info("Camera processing interrupted")
        except Exception:
            logger.exception("Multi-camera processing error")
        finally:
            self.stop()

    def stop(self):
        """Stop all workers and release all camera resources safely."""
        if not self.running and not self.cameras:
            return

        logger.info("Stopping MultiCameraManager")
        self.running = False

        with self.camera_lock:
            camera_items = list(self.cameras.items())
            workers = list(self.capture_threads.items())

            for _, camera in camera_items:
                camera["stop_event"].set()

        for camera_id, worker in workers:
            if worker.is_alive() and worker is not threading.current_thread():
                worker.join(timeout=3)

        for camera_id, camera in camera_items:
            try:
                camera["source"].release()
            except Exception:
                logger.exception("Release failed: %s", camera_id)

            camera["connected"] = False

        with self.frame_lock:
            self.latest_frames.clear()

        with self.camera_lock:
            self.capture_threads.clear()

        try:
            cv2.destroyAllWindows()
        except Exception:
            logger.debug("OpenCV windows could not be destroyed", exc_info=True)

        logger.info("MultiCameraManager stopped")

    def run(self):
        if not self.initialize():
            logger.error("No cameras initialized")
            return

        self.process_cameras()
