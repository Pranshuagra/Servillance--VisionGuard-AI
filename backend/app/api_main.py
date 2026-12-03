
import asyncio
import logging
import os
import re
from pathlib import Path

import cv2
import numpy as np

from datetime import datetime
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from backend.app.api.routes.events import router as events_router
from backend.app.services.redis_service import consume_events, publish_event
from backend.app.services.event_service import save_events
from backend.app.vision.detector import ObjectDetector
from backend.app.vision.event_detector import EventDetector
from backend.app.vision.browser_stream import process_browser_frame
from backend.app.vision.zone_config import ZONES


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = Path(os.getenv("YOLO_MODEL_PATH", str(PROJECT_ROOT / "yolo11n.pt")))
MAX_FRAME_BYTES = int(os.getenv("MAX_BROWSER_FRAME_BYTES", str(4 * 1024 * 1024)))
# One inference stream at a time avoids loading multiple YOLO models on small hosts.
_browser_stream_lock = asyncio.Lock()


# Create FastAPI application
app = FastAPI(
    title="VisionGuard AI API",
    description="Real-Time AI Vision Surveillance System",
    version="1.0.0"
)

# Register existing API routes
app.include_router(events_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to VisionGuard AI",
        "project": "Real-Time AI Surveillance System",
        "status": "Running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "VisionGuard API",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/v1/system/info")
def system_info():
    return {
        "project": "VisionGuard AI",
        "version": "1.0.0",
        "modules": {
            "object_detection": "YOLO11n",
            "object_tracking": "ByteTrack",
            "event_detection": "Active",
            "database": "PostgreSQL - Integrated",
            "redis": "Connected",
            "websocket": "Active"
        }
    }


@app.websocket("/ws/camera/{camera_id}")
async def browser_camera_stream(websocket: WebSocket, camera_id: str):
    """Receive JPEG frames from a browser camera or local video file."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", camera_id):
        await websocket.close(code=1008, reason="Invalid camera ID")
        return

    await websocket.accept()

    if _browser_stream_lock.locked():
        await websocket.send_json({"type": "error", "message": "Another AI stream is already active. Stop it before starting another."})
        await websocket.close(code=1013, reason="Inference capacity is busy")
        return

    async with _browser_stream_lock:
        detector = None
        try:
            if not MODEL_PATH.is_file():
                await websocket.send_json({"type": "error", "message": "YOLO model file is missing on the server."})
                await websocket.close(code=1011, reason="Model unavailable")
                return

            logger.info("Browser stream connected: %s", camera_id)
            detector = await asyncio.to_thread(ObjectDetector, str(MODEL_PATH), 0.15)
            event_detector = EventDetector(
                zones=ZONES,
                camera_id=camera_id,
                loitering_seconds=10,
            )
            await websocket.send_json({"type": "ready", "camera_id": camera_id})

            while True:
                payload = await websocket.receive_bytes()
                if not payload:
                    continue
                if len(payload) > MAX_FRAME_BYTES:
                    await websocket.send_json({"type": "error", "message": "Frame exceeds the configured size limit."})
                    continue

                frame = cv2.imdecode(
                    np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR
                )
                if frame is None:
                    await websocket.send_json({"type": "error", "message": "Invalid image frame received."})
                    continue

                annotated_jpeg, events = await asyncio.to_thread(
                    process_browser_frame,
                    frame,
                    detector,
                    event_detector,
                    camera_id,
                )

                if events:
                    await asyncio.to_thread(save_events, events)
                    for event in events:
                        await asyncio.to_thread(publish_event, event)

                await websocket.send_bytes(annotated_jpeg)

        except WebSocketDisconnect:
            logger.info("Browser stream disconnected: %s", camera_id)
        except Exception:
            logger.exception("Browser camera stream failed: %s", camera_id)
            try:
                await websocket.close(code=1011, reason="Camera processing failed")
            except Exception:
                pass
        finally:
            # Release model references when the stream ends; this matters on small hosts.
            detector = None
            logger.info("Browser stream stopped: %s", camera_id)


# Redis Streams -> WebSocket
@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):

    await websocket.accept()

    logger.info("WebSocket client connected")

    # Listen only to events published after connection
    last_id = "$"

    try:

        while True:

            # Run blocking Redis XREAD outside the event loop
            streams = await asyncio.to_thread(
                consume_events,
                last_id=last_id,
                count=10,
                block=5000
            )

            for stream_name, messages in streams:

                for message_id, event_data in messages:

                    await websocket.send_json({
                        "stream": stream_name,
                        "message_id": message_id,
                        "event": event_data
                    })

                    last_id = message_id

    except WebSocketDisconnect:

        logger.info("WebSocket client disconnected")

    except Exception:

        logger.exception("WebSocket connection error")

    finally:

        logger.info("WebSocket connection closed")
