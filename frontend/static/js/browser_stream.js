(() => {
    const byId = (id) => document.getElementById(id);
    const video = byId("browser-source-video");
    const canvas = byId("browser-frame-canvas");
    const output = byId("browser-processed-frame");
    const status = byId("browser-stream-status");
    const fileInput = byId("browser-video-file");
    const startWebcamButton = byId("start-browser-camera");
    const startVideoButton = byId("start-browser-video");
    const stopButton = byId("stop-browser-stream");
    const videoName = byId("browser-video-name");

    if (!video || !canvas || !output || !status) return;

    const apiBase = (window.VISIONGUARD_API_BASE || "http://127.0.0.1:8000").replace(/\/$/, "");
    const apiUrl = new URL(apiBase);
    const wsProtocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
    const wsBase = `${wsProtocol}//${apiUrl.host}`;

    let socket = null;
    let mediaStream = null;
    let selectedVideoUrl = null;
    let animationId = null;
    let lastFrameAt = 0;
    let lastOutputUrl = null;
    let active = false;

    function setStatus(label, className = "bg-secondary") {
        status.textContent = label;
        status.className = `badge ${className}`;
    }

    function setControls(running) {
        startWebcamButton.disabled = running;
        startVideoButton.disabled = running || !fileInput.files?.length;
        stopButton.disabled = !running;
    }

    function stopStream(message = "STOPPED") {
        active = false;
        if (animationId !== null) cancelAnimationFrame(animationId);
        animationId = null;
        if (socket) {
            socket.onclose = null;
            socket.close();
            socket = null;
        }
        if (mediaStream) {
            mediaStream.getTracks().forEach((track) => track.stop());
            mediaStream = null;
        }
        video.pause();
        video.srcObject = null;
        if (selectedVideoUrl) {
            URL.revokeObjectURL(selectedVideoUrl);
            selectedVideoUrl = null;
        }
        if (lastOutputUrl) {
            URL.revokeObjectURL(lastOutputUrl);
            lastOutputUrl = null;
        }
        setStatus(message, "bg-secondary");
        setControls(false);
    }

    function sendFrames() {
        if (!active || !socket || socket.readyState !== WebSocket.OPEN) return;
        const now = performance.now();
        // Target up to ~8 FPS to keep bandwidth and cloud CPU bounded.
        if (now - lastFrameAt >= 250 && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && video.videoWidth) {
            const scale = Math.min(1, 640 / video.videoWidth);
            canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
            canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
            const context = canvas.getContext("2d", { alpha: false });
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            if (socket.bufferedAmount < 750000) {
                canvas.toBlob((blob) => {
                    if (blob && active && socket && socket.readyState === WebSocket.OPEN) {
                        socket.send(blob);
                    }
                }, "image/jpeg", 0.60);
                lastFrameAt = now;
            }
        }
        animationId = requestAnimationFrame(sendFrames);
    }

    function connectAndStream(cameraId) {
        return new Promise((resolve, reject) => {
            const url = `${wsBase}/ws/camera/${encodeURIComponent(cameraId)}`;
            socket = new WebSocket(url);
            socket.binaryType = "blob";
            socket.onopen = () => {
                active = true;
                setStatus("CONNECTING AI...", "bg-info text-dark");
                setControls(true);
                sendFrames();
                resolve();
            };
            socket.onmessage = (event) => {
                if (event.data instanceof Blob) {
                    const nextUrl = URL.createObjectURL(event.data);
                    output.src = nextUrl;
                    if (lastOutputUrl) URL.revokeObjectURL(lastOutputUrl);
                    lastOutputUrl = nextUrl;
                    setStatus("AI LIVE", "bg-success");
                    return;
                }
                try {
                    const message = JSON.parse(event.data);
                    if (message.type === "error") {
                        setStatus(message.message || "STREAM ERROR", "bg-danger");
                    } else if (message.type === "ready") {
                        setStatus("AI READY", "bg-success");
                    }
                } catch (_) {
                    console.warn("Unexpected camera stream message", event.data);
                }
            };
            socket.onerror = () => {
                setStatus("CONNECTION ERROR", "bg-danger");
                reject(new Error("Could not connect to the VisionGuard AI stream service."));
            };
            socket.onclose = (event) => {
                if (active) {
                    active = false;
                    setControls(false);
                    setStatus(event.reason || "DISCONNECTED", "bg-warning text-dark");
                }
            };
        });
    }

    startWebcamButton?.addEventListener("click", async () => {
        stopStream("STARTING CAMERA...");
        try {
            if (!navigator.mediaDevices?.getUserMedia) {
                throw new Error("Browser camera access requires HTTPS or localhost and a supported browser.");
            }
            mediaStream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 640 }, height: { ideal: 480 },frameRate: { ideal: 15, max: 20 }, facingMode: "user" },
                audio: false
            });
            video.srcObject = mediaStream;
            await video.play();
            await connectAndStream("BROWSER_CAM");
        } catch (error) {
            stopStream("CAMERA START FAILED");
            setStatus(error.message, "bg-danger");
            console.error("Browser webcam error:", error);
        }
    });

    fileInput?.addEventListener("change", () => {
        const file = fileInput.files?.[0];
        startVideoButton.disabled = !file || active;
        videoName.textContent = file ? file.name : "No video selected";
    });

    startVideoButton?.addEventListener("click", async () => {
        const file = fileInput.files?.[0];
        if (!file) return;
        stopStream("LOADING VIDEO...");
        try {
            selectedVideoUrl = URL.createObjectURL(file);
            video.src = selectedVideoUrl;
            video.loop = false;
            video.muted = true;
            await video.play();
            await connectAndStream("UPLOAD_VIDEO");
            video.onended = () => stopStream("VIDEO FINISHED");
        } catch (error) {
            stopStream("VIDEO START FAILED");
            setStatus(error.message, "bg-danger");
            console.error("Uploaded video stream error:", error);
        }
    });

    stopButton?.addEventListener("click", () => stopStream());
    window.addEventListener("beforeunload", () => stopStream("PAGE CLOSED"));
})();
