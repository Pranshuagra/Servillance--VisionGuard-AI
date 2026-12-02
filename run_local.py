
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

BACKEND_CMD = [
    sys.executable,
    "-m", "uvicorn",
    "backend.app.api_main:app",
    "--host", "127.0.0.1",
    "--port", "8000"
]

FRONTEND_CMD = [
    sys.executable,
    "frontend/app.py"
]

processes = []

def stop_servers():
    print("\nStopping VisionGuard AI servers...")

    for process in processes:
        if process.poll() is None:
            process.terminate()

    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()

    print("All servers stopped.")

try:
    print("=" * 50)
    print("       VISIONGUARD AI - LOCAL STARTUP")
    print("=" * 50)

    print("\nStarting FastAPI Backend...")
    backend = subprocess.Popen(BACKEND_CMD, cwd=BASE_DIR)
    processes.append(backend)

    time.sleep(3)

    if backend.poll() is not None:
        raise RuntimeError("Backend failed to start.")

    print("\nStarting Flask Frontend...")
    frontend = subprocess.Popen(FRONTEND_CMD, cwd=BASE_DIR)
    processes.append(frontend)

    print("\nVisionGuard AI is running!")
    print("Backend:  http://127.0.0.1:8000")
    print("Frontend: http://127.0.0.1:5000")
    print("\nPress CTRL+C to stop both servers.\n")

    while True:
        for process in processes:
            if process.poll() is not None:
                raise RuntimeError(
                    "One of the servers stopped unexpectedly."
                )
        time.sleep(1)

except KeyboardInterrupt:
    print("\nShutdown requested.")

except Exception as error:
    print(f"\nERROR: {error}")

finally:
    stop_servers()
