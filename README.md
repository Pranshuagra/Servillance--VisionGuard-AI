# 🛡️ VisionGuard AI
### Real-Time AI Vision Surveillance & Monitoring System

**VisionGuard AI** is an AI-powered video surveillance and monitoring system designed to detect objects, track their movements, identify suspicious activities, and generate real-time security events across multiple camera streams.

It combines computer vision, object tracking, multi-zone event detection, backend APIs, database storage, and a real-time monitoring dashboard into one integrated platform.

---
### 🌐 Live Demo

**VisionGuard AI – Live Dashboard**

[Visit VisionGuard AI](https://visionguard-ai-1-8ik6.onrender.com/)

The application is deployed on Render. Open the live dashboard to explore
camera monitoring, real-time security alerts, and event analytics.

## 📌 Project Overview

Traditional CCTV systems primarily record video footage and require manual monitoring. VisionGuard AI aims to make surveillance more intelligent by automatically analyzing camera feeds and detecting security-related activities.

The system supports webcam and video-file inputs, with an architecture designed to support RTSP camera streams.

It uses YOLO for object detection, ByteTrack for object tracking, and custom event-detection logic to identify activities such as restricted-zone entry, line crossing, and loitering.

## ✨ Key Features

### 1. AI-Powered Object Detection
- Real-time object detection using YOLO.
- Bounding-box visualization.
- Object class identification.
- Confidence-based detection.

### 2. Object Tracking
- ByteTrack-based object tracking.
- Persistent tracking IDs.
- Tracking objects across consecutive video frames.

### 3. Intelligent Event Detection
- Restricted Zone Entry Detection.
- Line Crossing Detection.
- Loitering Detection.
- Multi-zone event monitoring.
- Event generation with timestamps and tracking information.

### 4. Multi-Camera Management
- Manage multiple camera sources.
- Add cameras dynamically at runtime.
- Remove cameras dynamically.
- Start and stop individual cameras.
- Monitor camera connection status.
- Display camera-specific processing FPS.

### 5. Real-Time Event Processing
- Redis Streams integration.
- Event publishing and consumption.
- FastAPI WebSocket support.
- Real-time event updates.

### 6. Database Integration
- PostgreSQL database.
- Persistent security event records.
- Event history and status tracking.

### 7. Web-Based Monitoring Dashboard
- Live camera feeds.
- Camera management interface.
- System statistics.
- Event monitoring.
- Event history.
- Analytics dashboard.
- Real-time alert interface.

---

## 🏗️ System Architecture

```text
              VIDEO SOURCES
           ┌────────┬────────┐
           │ Webcam │ Video  │
           │        │ RTSP*  │
           └────┬───┴───┬────┘
                │
                ▼
          VIDEO INGESTION
                │
                ▼
          YOLO DETECTION
                │
                ▼
         BYTETRACK TRACKING
                │
                ▼
       MULTI-ZONE EVENT ENGINE
                │
         ┌──────┴──────┐
         ▼             ▼
    PostgreSQL     Redis Streams
         │             │
         ▼             ▼
    Event History   FastAPI
                       │
                    WebSocket
                       │
                       ▼
               FLASK DASHBOARD
                       │
                       ▼
                LIVE MONITORING
```

*RTSP support is an architectural target; actual deployment depends on camera access and network configuration.*

---

## 🧰 Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Computer Vision | OpenCV |
| Object Detection | Ultralytics YOLO |
| Object Tracking | ByteTrack |
| Backend Framework | Flask, FastAPI |
| Real-Time Communication | WebSocket |
| Event Streaming | Redis Streams |
| Database | PostgreSQL |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Containerization | Docker |
| Version Control | Git, GitHub |

---

## 📂 Project Structure

```text
VisionGuard-AI/
│
├── backend/
│   └── app/
│       ├── main.py
│       ├── api_main.py
│       │
│       ├── api/
│       │   └── routes/
│       │       └── events.py
│       │
│       ├── database/
│       │   └── database.py
│       │
│       ├── models/
│       │   └── event.py
│       │
│       ├── schemas/
│       │   └── event.py
│       │
│       ├── services/
│       │   ├── event_service.py
│       │   └── redis_service.py
│       │
│       └── vision/
│           ├── video_source.py
│           ├── detector.py
│           ├── event_detector.py
│           ├── zone_config.py
│           └── multi_camera_manager.py
│
├── frontend/
│   ├── app.py
│   ├── templates/
│   │   ├── dashboard.html
│   │   ├── events.html
│   │   └── analytics.html
│   │
│   └── static/
│       ├── css/
│       │   └── style.css
│       └── js/
│           ├── dashboard.js
│           ├── events.js
│           ├── analytics.js
│           └── alerts.js
│
├── camera_config.py
├── run_multi_camera.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## ⚙️ Installation & Setup

### Prerequisites

Install the following before running the project:

- Python 3.10 or newer.
- PostgreSQL.
- Redis.
- Docker Desktop (recommended for Redis).
- Git.
- VS Code (optional).

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/VisionGuard-AI.git

cd VisionGuard-AI
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root.

Example configuration:

```env
DATABASE_URL=postgresql://USERNAME:PASSWORD@localhost:5432/visionguard_db

REDIS_URL=redis://localhost:6379/0

SECRET_KEY=replace_with_a_secure_random_secret
```

Replace the example values with your actual configuration.

**Important:** Never upload `.env` or database credentials to GitHub.

### Step 5: Start Redis

If Redis is configured through Docker:

```bash
docker start visionguard-redis
```

If the container does not exist yet:

```bash
docker run -d --name visionguard-redis -p 6379:6379 redis:7-alpine
```

### Step 6: Configure PostgreSQL

Create the project database and configure the database credentials in `.env`.

The application uses PostgreSQL for storing security events.

### Step 7: Configure Camera Sources

Edit:

```text
camera_config.py
```

Configure your camera sources according to the project's camera configuration format.

Example camera sources:

- Laptop webcam.
- Video file.
- RTSP camera stream (when accessible).

### Step 8: Start the Backend

Run FastAPI:

```bash
python -m uvicorn backend.app.api_main:app --host 127.0.0.1 --port 8000
```

FastAPI documentation:

```text
http://127.0.0.1:8000/docs
```

### Step 9: Start the Dashboard

Open another terminal and run:

```bash
python frontend/app.py
```

Open the dashboard:

```text
http://127.0.0.1:5000
```

---

## 🔌 API Endpoints

The following endpoints are implemented in the Flask dashboard application.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Main dashboard |
| GET | `/api/stats` | System statistics |
| GET | `/api/events` | Retrieve security events |
| GET | `/api/analytics` | Event analytics |
| GET | `/api/cameras` | List registered cameras |
| POST | `/api/cameras` | Add a camera |
| DELETE | `/api/cameras/<camera_id>` | Remove a camera |
| POST | `/api/cameras/<camera_id>/start` | Start a camera |
| POST | `/api/cameras/<camera_id>/stop` | Stop a camera |
| GET | `/video_feed/<camera_id>` | Camera video feed |

### FastAPI

| Endpoint | Description |
|---|---|
| `/health` | Health check |
| `/docs` | Interactive API documentation |
| `/ws/events` | WebSocket event stream |

---

## 📊 Event Detection

VisionGuard AI currently focuses on the following security events:

| Event Type | Description |
|---|---|
| RESTRICTED_ZONE_ENTRY | Detects an object entering a restricted area |
| LINE_CROSSING | Detects an object crossing a defined line |
| LOITERING | Detects prolonged presence in a monitored area |

Each generated event can contain information such as:

- Event ID.
- Event type.
- Tracking ID.
- Zone ID.
- Zone name.
- Timestamp.
- Event status.

---

## 🖥️ Dashboard Modules

The web dashboard provides a centralized interface for:

1. Live Camera Monitoring.
2. Dynamic Camera Management.
3. Real-Time Security Alerts.
4. Event History.
5. Security Analytics.
6. Camera Status Monitoring.

---

## 🧪 Testing

Validate Python files:

```bash
python -m py_compile backend/app/vision/multi_camera_manager.py
```

Validate Flask application:

```bash
python -m py_compile frontend/app.py
```

Check FastAPI health:

```text
http://127.0.0.1:8000/health
```

Check camera registration:

```text
http://127.0.0.1:5000/api/cameras
```

---

## 🚀 Deployment

The project is being prepared for cloud deployment using GitHub and Render.

**Deployment considerations:**

- Render Free services can sleep after inactivity.
- CPU and memory limits affect YOLO inference performance.
- Local webcam and local video-file paths are not directly available to a cloud-hosted application.
- Redis and PostgreSQL need separately configured accessible services.
- Free hosting is intended for a demonstration, not continuous production surveillance.

Deployment instructions will be updated after the cloud deployment is tested.

---

## 🔮 Future Enhancements

- Face recognition and identity-based access control.
- Weapon and anomaly detection.
- Crowd density estimation.
- Advanced behavior analysis.
- Email and mobile notifications.
- Cloud-based camera management.
- Advanced security analytics.
- Role-based authentication.
- Improved multi-camera optimization.
- Scalable production deployment.

---

## 🎯 Project Goal

The primary goal of VisionGuard AI is to transform conventional video surveillance into an intelligent, automated monitoring platform that can detect, track, and report security-related activities with minimal manual intervention.

---

## 👨‍💻 Author

**VisionGuard AI — Real-Time AI Vision Surveillance & Monitoring System**

Built using Computer Vision, Deep Learning, Object Tracking, Backend Engineering, and Real-Time Data Processing.

---

## ⭐ Support

If you find this project interesting, consider giving the repository a star ⭐ on GitHub.

**Contributions, suggestions, and feedback are welcome!**
