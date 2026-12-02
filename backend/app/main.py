
import cv2
import os
import time
import argparse
import logging
from backend.app.vision.zone_config import ZONES
from dotenv import load_dotenv
from backend.app.services.event_service import save_events
from backend.app.vision.video_source import VideoSource
from backend.app.vision.detector import ObjectDetector
from backend.app.vision.event_detector import EventDetector
from backend.app.services.redis_service import publish_event

# Load environment variables
load_dotenv()

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--source",
        choices=["webcam", "rtsp"],
        default="webcam"
    )

    args = parser.parse_args()

    # Camera configuration
    camera_index = int(
        os.getenv("CAMERA_INDEX", 0)
    )

    rtsp_url = os.getenv("RTSP_URL", "")

    reconnect_delay = int(
        os.getenv("RECONNECT_DELAY", 2)
    )

    frame_width = int(
        os.getenv("FRAME_WIDTH", 960)
    )

    # Select video source
    if args.source == "webcam":

        source = camera_index

    else:

        if not rtsp_url:
            raise ValueError("RTSP_URL is not configured")

        source = rtsp_url

    # Initialize video source
    video = VideoSource(
        source=source,
        reconnect_delay=reconnect_delay
    )

    # Initialize YOLO detector
    detector = ObjectDetector(
        model_path="yolo11n.pt",
        confidence=0.35
    )

    # Initialize event detection engine
    event_detector = EventDetector(zones=ZONES,
        loitering_seconds=10
    )

    previous_time = time.perf_counter()

    last_event_message = ""
    last_event_time = 0

    logger.info("VisionGuard AI Phase 4 Started")

    try:

        while True:

            frame = video.read()

            if frame is None:
                continue

            # Resize frame
            height, width = frame.shape[:2]

            new_height = int(
                height * frame_width / width
            )

            frame = cv2.resize(
                frame,
                (frame_width, new_height)
            )

            # YOLO + ByteTrack
            result = detector.track(frame)

            # Draw detection and tracking information
            frame, object_count = detector.draw_detections(
                frame,
                result
            )

            # Activity and event detection
            frame, events, active_zone_count = (
                event_detector.process(
                    frame,
                    result
                )
            )

            if events:
                # Save events to PostgreSQL
                saved_count = save_events(events)

                if saved_count > 0:
                    logger.info(
                        "Database: %s events saved successfully",
                        saved_count
                    )

                # Publish events to Redis Streams
                for event in events:
                    message_id = publish_event(event)

                    if message_id:
                        logger.info(
                            "Redis: Event published successfully. ID: %s",
                            message_id
                        )
                    else:
                        logger.error(
                            "Redis: Failed to publish event: %s",
                            event.get("event_type")
                        )

            # Store latest event for display
            if events:

                latest_event = events[-1]
                zone_name = latest_event.get("zone_name")

                last_event_message = (
                    f"{latest_event['event_type']} "
                    f"ID:{latest_event['track_id']}"
                    f"Zone:{zone_name or 'N/A'}"
                )

                last_event_time = time.monotonic()

            # Calculate FPS
            current_time = time.perf_counter()

            elapsed = current_time - previous_time

            fps = 1 / elapsed if elapsed > 0 else 0

            previous_time = current_time

            # Display FPS
            cv2.putText(
                frame,
                f"FPS: {fps:.2f}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )

            # Display current objects
            cv2.putText(
                frame,
                f"Objects: {object_count}",
                (20, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2
            )

            # Display people inside zone
            cv2.putText(
                frame,
                f"People in zone: {active_zone_count}",
                (20, 120),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 0, 255),
                2
            )

            # Display latest event for 4 seconds
            if time.monotonic() - last_event_time < 4:

                cv2.putText(
                    frame,
                    last_event_message,
                    (20, 160),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 0, 255),
                    2
                )

            # Display source
            cv2.putText(
                frame,
                f"Source: {args.source.upper()}",
                (20, 200),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 0),
                2
            )

            # Display monitoring window
            cv2.imshow(
                "VisionGuard AI - Intelligent Monitoring",
                frame
            )

            # Press Q to exit
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    except KeyboardInterrupt:

        logger.info("Application interrupted")

    finally:

        video.release()

        cv2.destroyAllWindows()

        logger.info("VisionGuard AI Phase 4 Stopped")


if __name__ == "__main__":

    main()
