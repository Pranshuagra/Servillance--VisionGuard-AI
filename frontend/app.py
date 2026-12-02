
import sys
import logging
import threading
import atexit
import os
from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, render_template, jsonify, request, Response
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.database import engine
from backend.app.vision.multi_camera_manager import MultiCameraManager
from camera_config import CAMERA_CONFIGS

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


@app.context_processor
def inject_runtime_config():
    return {"api_base_url": API_BASE_URL}

manager = MultiCameraManager(
    camera_configs=CAMERA_CONFIGS,
    model_path="yolo11n.pt"
)

manager_thread = None


def start_camera_manager():
    global manager_thread

    # Render hosts cannot access a developer's physical webcam. Browser frames
    # are processed by the FastAPI WebSocket service instead.
    if os.getenv("VISIONGUARD_BROWSER_STREAM_ONLY", "false").lower() == "true":
        app.logger.info("Local OpenCV camera workers disabled; browser streaming is enabled")
        return

    if manager_thread and manager_thread.is_alive():
        return

    def run_manager():
        if not manager.initialize():
            app.logger.error("No cameras initialized")
            return

        manager.process_cameras()

    manager_thread = threading.Thread(
        target=run_manager,
        daemon=True
    )

    manager_thread.start()


def generate_frames(camera_id):
    while manager.running:
        frame = manager.get_frame(camera_id)

        if frame is None:
            threading.Event().wait(0.05)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame
            + b"\r\n"
        )

        threading.Event().wait(0.03)


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/video_feed/<camera_id>")
def video_feed(camera_id):

    if camera_id not in manager.cameras:
        return jsonify({"error": "Camera not found"}), 404

    return Response(
        generate_frames(camera_id),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


@app.route("/api/stats")
def get_stats():
    try:
        with engine.connect() as connection:

            total_events = connection.execute(
                text("SELECT COUNT(*) FROM events")
            ).scalar()

            camera_events = connection.execute(
                text("""
                    SELECT camera_id, COUNT(*)
                    FROM events
                    WHERE camera_id IS NOT NULL
                    GROUP BY camera_id
                """)
            ).fetchall()

        return jsonify({
            "total_events": total_events,
            "total_cameras": len(manager.get_camera_status()),
            "camera_events": {
                row[0]: row[1] for row in camera_events
            },
            "database_status": "Connected"
        })

    except Exception:
        app.logger.exception("Dashboard database error")
        return jsonify({"error": "Database connection failed"}), 500

@app.route("/api/events")
def get_events():
    try:
        camera_id = request.args.get("camera_id", "").strip()
        event_type = request.args.get("event_type", "").strip()

        page = max(request.args.get("page", 1, type=int), 1)
        per_page = min(
            max(request.args.get("per_page", 10, type=int), 1),
            100
        )

        conditions = []
        params = {
            "limit": per_page,
            "offset": (page - 1) * per_page
        }

        if camera_id:
            conditions.append("camera_id = :camera_id")
            params["camera_id"] = camera_id

        if event_type:
            conditions.append("event_type = :event_type")
            params["event_type"] = event_type

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        with engine.connect() as connection:

            total = connection.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM events
                    {where_clause}
                """),
                params
            ).scalar()

            rows = connection.execute(
                text(f"""
                    SELECT
                        id,
                        event_type,
                        camera_id,
                        track_id,
                        zone_id,
                        zone_name,
                        timestamp
                    FROM events
                    {where_clause}
                    ORDER BY timestamp DESC, id DESC
                    LIMIT :limit OFFSET :offset
                """),
                params
            ).mappings().all()

        events = []

        for row in rows:
            event = dict(row)

            if event["timestamp"] is not None:
                event["timestamp"] = event["timestamp"].isoformat()

            events.append(event)

        return jsonify({
            "events": events,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page
        })

    except Exception:
        app.logger.exception("Event history API failed")
        return jsonify({
            "error": "Unable to fetch event history"
        }), 500


@app.route("/api/analytics")
def get_analytics():
    try:
        from datetime import date

        # Read filters
        start_date = request.args.get("start_date", "").strip()
        end_date = request.args.get("end_date", "").strip()
        camera_id = request.args.get("camera_id", "").strip()
        event_type = request.args.get("event_type", "").strip()

        # Validate dates
        if start_date:
            date.fromisoformat(start_date)

        if end_date:
            date.fromisoformat(end_date)

        if start_date and end_date and start_date > end_date:
            return jsonify({
                "error": "Start date cannot be after end date"
            }), 400

        # Build safe SQL conditions
        conditions = []
        params = {}

        if start_date:
            conditions.append("timestamp >= CAST(:start_date AS DATE)")
            params["start_date"] = start_date

        if end_date:
            conditions.append(
                "timestamp < (CAST(:end_date AS DATE) + INTERVAL '1 day')"
            )
            params["end_date"] = end_date

        if camera_id:
            conditions.append("camera_id = :camera_id")
            params["camera_id"] = camera_id

        if event_type:
            conditions.append("event_type = :event_type")
            params["event_type"] = event_type

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        with engine.connect() as connection:

            # 1. Total filtered events
            total_events = connection.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM events
                    {where_clause}
                """),
                params
            ).scalar() or 0

            # 2. Event type distribution
            event_types = connection.execute(
                text(f"""
                    SELECT
                        COALESCE(event_type, 'Unknown') AS name,
                        COUNT(*) AS total
                    FROM events
                    {where_clause}
                    GROUP BY event_type
                    ORDER BY total DESC
                """),
                params
            ).mappings().all()

            # 3. Camera-wise distribution
            cameras = connection.execute(
                text(f"""
                    SELECT
                        COALESCE(camera_id, 'Unknown') AS name,
                        COUNT(*) AS total
                    FROM events
                    {where_clause}
                    GROUP BY camera_id
                    ORDER BY total DESC
                """),
                params
            ).mappings().all()

            # 4. Zone-wise distribution
            zones = connection.execute(
                text(f"""
                    SELECT
                        COALESCE(zone_name, 'No Zone') AS name,
                        COUNT(*) AS total
                    FROM events
                    {where_clause}
                    GROUP BY zone_name
                    ORDER BY total DESC
                """),
                params
            ).mappings().all()

            # 5. Daily trend
            trend_conditions = list(conditions)
            trend_params = dict(params)

            # Default trend: last 7 days
            if not start_date and not end_date:
                trend_conditions.append(
                    "timestamp >= CURRENT_DATE - INTERVAL '6 days'"
                )

            trend_where = (
                "WHERE " + " AND ".join(trend_conditions)
                if trend_conditions else ""
            )

            daily_trend = connection.execute(
                text(f"""
                    SELECT
                        DATE(timestamp) AS event_date,
                        COUNT(*) AS total
                    FROM events
                    {trend_where}
                    GROUP BY DATE(timestamp)
                    ORDER BY event_date
                """),
                trend_params
            ).mappings().all()

        # Count currently connected cameras
        active_cameras = sum(
            1 for camera in manager.cameras.values()
            if camera.get("connected", False)
        )

        return jsonify({
            "total_events": total_events,
            "active_cameras": active_cameras,

            "event_types": [
                {
                    "name": row["name"],
                    "total": row["total"]
                }
                for row in event_types
            ],

            "cameras": [
                {
                    "name": row["name"],
                    "total": row["total"]
                }
                for row in cameras
            ],

            "zones": [
                {
                    "name": row["name"],
                    "total": row["total"]
                }
                for row in zones
            ],

            "daily_trend": [
                {
                    "date": row["event_date"].isoformat(),
                    "total": row["total"]
                }
                for row in daily_trend
            ]
        })

    except ValueError:
        return jsonify({
            "error": "Invalid date format. Use YYYY-MM-DD."
        }), 400

    except Exception:
        app.logger.exception("Analytics API failed")

        return jsonify({
            "error": "Unable to fetch analytics data"
        }), 500



@app.route("/api/cameras", methods=["GET", "POST"])
def cameras_api():
    """List registered cameras or add a camera at runtime."""
    if request.method == "GET":
        return jsonify(manager.get_camera_status())

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    required = ("camera_id", "source_type", "source")
    missing = [key for key in required if data.get(key) in (None, "")]
    if missing:
        return jsonify({"error": "Missing required fields", "fields": missing}), 400

    source_type = str(data.get("source_type", "")).strip().lower()
    if source_type == "video":
        video_path = Path(str(data.get("source", "")).strip()).expanduser()
        if not video_path.is_file():
            return jsonify({"error": "Video file does not exist"}), 400
        data["source"] = str(video_path.resolve())

    if source_type == "rtsp":
        parsed = urlparse(str(data.get("source", "")).strip())
        if parsed.scheme.lower() not in {"rtsp", "rtsps"} or not parsed.hostname:
            return jsonify({"error": "Enter a valid RTSP/RTSPS URL"}), 400

    try:
        success, message = manager.add_camera(data)
        if not success:
            return jsonify({"error": message}), 409
        return jsonify({"message": message, "cameras": manager.get_camera_status()}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Unable to add camera")
        return jsonify({"error": "Unable to add camera"}), 500


@app.route("/api/cameras/<camera_id>", methods=["DELETE"])
def delete_camera(camera_id):
    success, message = manager.remove_camera(camera_id)
    if not success:
        return jsonify({"error": message}), 404
    return jsonify({"message": message})


@app.route("/api/cameras/<camera_id>/start", methods=["POST"])
def start_one_camera(camera_id):
    success, message = manager.start_camera(camera_id)
    if not success:
        return jsonify({"error": message}), 404
    return jsonify({"message": message})


@app.route("/api/cameras/<camera_id>/stop", methods=["POST"])
def stop_one_camera(camera_id):
    success, message = manager.stop_camera(camera_id)
    if not success:
        return jsonify({"error": message}), 404
    return jsonify({"message": message})


@app.route("/api/start")
def start_cameras():
    start_camera_manager()
    return jsonify({"message": "Camera manager started"})

@atexit.register
def shutdown():
    manager.stop()
    
@app.route("/analytics")
def analytics_page():
    return render_template("analytics.html")

@app.route("/events")
def events_page():
    return render_template("events.html")

if __name__ == "__main__":
    start_camera_manager()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True,
        use_reloader=False
    )
