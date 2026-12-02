# Browser camera and video streaming deployment

## What this adds

- Browser webcam capture through `getUserMedia()` (requires HTTPS in production).
- Browser-selected video files are played locally in the browser and streamed as JPEG frames; the original video file is not stored on the server.
- FastAPI receives frames at up to about 8 FPS, runs the existing YOLO + ByteTrack + zone-event pipeline, and returns annotated JPEG frames over the same WebSocket.
- Events continue through the existing PostgreSQL and Redis services.
- Only one inference stream is accepted at a time to limit memory use on small hosts.

## Local development

1. Start PostgreSQL and Redis, and set the values in your local `.env` using `.env.example` as a guide.
2. Ensure the `events` table exists: `python create_tables.py`.
3. Start the FastAPI service: `uvicorn backend.app.api_main:app --host 127.0.0.1 --port 8000`.
4. Start the Flask dashboard: `python frontend/app.py`.
5. Open `http://127.0.0.1:5000`, then use **Start Webcam** or **Choose Video → Process Video**.

## Render services

Use two Web Services from the same repository and Dockerfile:

### Flask dashboard service

- Use the Dockerfile's default command (Gunicorn / Flask).
- Set `API_BASE_URL` to the public HTTPS URL of the FastAPI service, without a trailing slash.
- Set `VISIONGUARD_BROWSER_STREAM_ONLY=true` so the cloud Flask process does not try to open local OpenCV camera devices.
- Set `DATABASE_URL` and either `REDIS_URL` or `REDIS_HOST` + `REDIS_PORT`.

### FastAPI inference service

- Use the same Dockerfile and set the Docker Command to:
  `sh -c 'uvicorn backend.app.api_main:app --host 0.0.0.0 --port ${PORT:-10000}'`
- Set `DATABASE_URL`, `REDIS_URL` (recommended), `REDIS_STREAM`, and `YOLO_MODEL_PATH=/app/yolo11n.pt`.
- The `yolo11n.pt` file must be present in the repository/image at `/app/yolo11n.pt`.

### Database setup

Create the schema once against the Render PostgreSQL database using a machine that can reach its external database URL:

`python create_tables.py`

Do not put database URLs or passwords in source files, screenshots, chat, or Git. Rotate any credential that has been exposed.

## Important hosting limits

- Render's free web instances may not have enough RAM/CPU for PyTorch + YOLO inference. Validate with one stream first; a paid instance or separate inference host may be required.
- The browser stream currently permits one active inference stream at a time. It is a first deployment implementation, not a multi-user production scheduler.
- Add user authentication, per-user authorization, rate limits, and an allowed-origin policy before exposing this inference endpoint to the public internet.
- Browser webcam permission works on HTTPS (Render provides HTTPS) or localhost.
- The uploaded video is not persisted server-side; the browser sends frames from the selected local file.
