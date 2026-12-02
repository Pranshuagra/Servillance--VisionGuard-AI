"""Frame processing shared by browser webcam and browser-uploaded video streams."""

import cv2


def process_browser_frame(frame, detector, event_detector, camera_id):
    """Run the existing YOLO/tracking/event pipeline on one decoded frame."""
    result = detector.track(frame)
    annotated, object_count = detector.draw_detections(frame.copy(), result)
    annotated, events, zone_count = event_detector.process(annotated, result)

    cv2.putText(
        annotated,
        f"{camera_id} | Objects: {object_count} | Zone count: {zone_count}",
        (12, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 255, 0),
        2,
    )

    ok, encoded = cv2.imencode(
        ".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 72]
    )
    if not ok:
        raise RuntimeError("Could not encode annotated frame")

    return encoded.tobytes(), events
