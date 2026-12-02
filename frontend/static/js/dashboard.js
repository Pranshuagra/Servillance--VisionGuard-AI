
// ============================================
// VISIONGUARD AI - DYNAMIC DASHBOARD
// ============================================


// Fetch camera list from Flask API
async function fetchCameraList() {
    const response = await fetch("/api/cameras", {
        cache: "no-store"
    });

    if (!response.ok) {
        throw new Error("Camera API failed");
    }

    const payload = await response.json();

    if (Array.isArray(payload)) return payload;
    if (Array.isArray(payload.cameras)) return payload.cameras;
    if (Array.isArray(payload.value)) return payload.value;

    return [];
}


// Safe HTML rendering
function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[char]));
}


// ============================================
// DASHBOARD STATISTICS
// ============================================

async function loadDashboardStats() {
    try {
        const response = await fetch("/api/stats");

        if (!response.ok) {
            throw new Error("Dashboard API failed");
        }

        const data = await response.json();

        document.getElementById("total-events").textContent =
            data.total_events ?? 0;

        const cameraEvents = data.camera_events || {};

        const cam01 = document.getElementById("cam01-events");
        const cam02 = document.getElementById("cam02-events");

        if (cam01) {
            cam01.textContent = cameraEvents.CAM_01 ?? 0;
        }

        if (cam02) {
            cam02.textContent = cameraEvents.CAM_02 ?? 0;
        }

    } catch (error) {
        console.error("Dashboard stats error:", error);
    }
}


// ============================================
// CAMERA MANAGEMENT MESSAGE
// ============================================

function showCameraMessage(message, isError = false) {
    const target = document.getElementById("camera-message");

    if (!target) return;

    target.textContent = message;

    target.className = isError
        ? "mt-2 small text-danger"
        : "mt-2 small text-success";
}


// ============================================
// CAMERA MANAGEMENT LIST
// ============================================

function renderCameraManagement(cameras) {
    const target = document.getElementById(
        "camera-management-list"
    );

    if (!target) return;

    if (cameras.length === 0) {
        target.innerHTML =
            '<div class="text-secondary">No cameras configured.</div>';
        return;
    }

    target.innerHTML = cameras.map(camera => {

        const id = escapeHtml(camera.camera_id);
        const name = escapeHtml(camera.name);
        const type = escapeHtml(camera.source_type || "unknown");

        const connected = camera.connected === true;
        const enabled = camera.enabled === true;

        const fps = Number(
            camera.processing_fps || 0
        ).toFixed(2);

        return `
            <div class="camera-control-row d-flex flex-wrap
                        justify-content-between align-items-center
                        gap-3 mb-2">

                <div>
                    <div class="d-flex gap-2 align-items-center flex-wrap">

                        <strong>${id}</strong>

                        <span class="badge ${
                            connected ? "bg-success" : "bg-secondary"
                        }">
                            ${connected ? "CONNECTED" : "OFFLINE"}
                        </span>

                        <span class="badge ${
                            enabled ? "bg-info text-dark" : "bg-warning text-dark"
                        }">
                            ${enabled ? "ENABLED" : "STOPPED"}
                        </span>

                    </div>

                    <div>${name}</div>

                    <div class="camera-control-meta">
                        ${type.toUpperCase()}
                        · Processing FPS: ${fps}
                    </div>
                </div>

                <div class="camera-control-actions">

                    ${
                        enabled
                        ? `<button class="btn btn-outline-warning btn-sm"
                            data-camera-action="stop"
                            data-camera-id="${id}">
                            Stop
                           </button>`
                        : `<button class="btn btn-outline-success btn-sm"
                            data-camera-action="start"
                            data-camera-id="${id}">
                            Start
                           </button>`
                    }

                    <button class="btn btn-outline-danger btn-sm"
                        data-camera-action="remove"
                        data-camera-id="${id}">
                        Remove
                    </button>

                </div>

            </div>
        `;

    }).join("");
}


// ============================================
// LIVE CAMERA FEEDS
// ============================================

function renderCameraFeeds(cameras) {

    const grid = document.getElementById("camera-grid");

    if (!grid) return;

    if (cameras.length === 0) {
        grid.innerHTML = `
            <div class="col-12">
                <div class="operation-card text-center">
                    No camera sources configured.
                </div>
            </div>
        `;
        return;
    }

    grid.innerHTML = cameras.map((camera, index) => {

        const id = escapeHtml(camera.camera_id);
        const name = escapeHtml(camera.name);

        const connected = camera.connected === true;
        const enabled = camera.enabled === true;

        const feed =
            `/video_feed/${encodeURIComponent(camera.camera_id)}`;

        let eventId = "";

        if (camera.camera_id === "CAM_01") {
            eventId = "cam01-events";
        } else if (camera.camera_id === "CAM_02") {
            eventId = "cam02-events";
        }

        return `
            <div class="col-xl-6 col-lg-6">

                <div class="surveillance-card">

                    <div class="camera-header">

                        <div class="camera-title">

                            <span class="camera-number">
                                ${String(index + 1).padStart(2, "0")}
                            </span>

                            <div>
                                <h5>${id}</h5>
                                <small>${name}</small>
                            </div>

                        </div>

                        <div class="camera-status">
                            <span class="status-dot"></span>
                            ${connected ? "LIVE" : "OFFLINE"}
                        </div>

                    </div>

                    <div class="camera-screen">

                        ${
                            connected
                            ? `
                                <img
                                    src="${feed}?t=${Date.now()}"
                                    class="live-feed"
                                    alt="${id} Live Feed"
                                >
                            `
                            : `
                                <div class="camera-offline">
                                    ${
                                        enabled
                                        ? "DISCONNECTED"
                                        : "CAMERA STOPPED"
                                    }
                                </div>
                            `
                        }

                        <div class="feed-overlay top-left">
                            ${id} / ${escapeHtml(
                                (camera.source_type || "source").toUpperCase()
                            )}
                        </div>

                        <div class="feed-overlay bottom-left">
                            AI DETECTION ${connected ? "ENABLED" : "UNAVAILABLE"}
                        </div>

                    </div>

                    <div class="camera-footer">

                        <div>
                            <small>CAMERA EVENT COUNT</small>

                            <h5 ${
                                eventId ? `id="${eventId}"` : ""
                            }>
                                ${eventId ? "--" : "—"}
                            </h5>
                        </div>

                        <div class="camera-footer-status">
                            <i class="bi bi-cpu"></i>
                            YOLO + BYTETRACK
                        </div>

                    </div>

                </div>

            </div>
        `;

    }).join("");
}


// ============================================
// LOAD CAMERA STATUS
// ============================================

async function loadCameraStatus() {

    try {

        const cameras = await fetchCameraList();

        const connectedCameras = cameras.filter(
            camera => camera.connected === true
        );

        document.getElementById("live-cameras").textContent =
            connectedCameras.length;

        document.getElementById("total-cameras").textContent =
            cameras.length;

        renderCameraManagement(cameras);
        renderCameraFeeds(cameras);

    } catch (error) {

        console.error("Camera status error:", error);

        document.getElementById("live-cameras").textContent = "--";

        showCameraMessage(
            "Unable to load camera status.",
            true
        );
    }
}


// ============================================
// REFRESH DASHBOARD
// ============================================

async function refreshDashboard() {

    await Promise.all([
        loadDashboardStats(),
        loadCameraStatus()
    ]);

}


// ============================================
// ADD CAMERA
// ============================================

async function submitCameraForm(event) {

    event.preventDefault();

    const cameraId =
        document.getElementById("camera-id").value.trim();

    const name =
        document.getElementById("camera-name").value.trim();

    const sourceType =
        document.getElementById("camera-source-type").value;

    const sourceInput =
        document.getElementById("camera-source").value.trim();

    let source;

    if (sourceType === "webcam") {

        source = sourceInput === ""
            ? 0
            : Number(sourceInput);

        if (!Number.isInteger(source) || source < 0) {
            showCameraMessage(
                "Enter a valid webcam device index.",
                true
            );
            return;
        }

    } else {

        source = sourceInput;

        if (!source) {
            showCameraMessage(
                "Please enter a video path or RTSP URL.",
                true
            );
            return;
        }

        if (
            sourceType === "rtsp" &&
            !/^rtsps?:\/\//i.test(source)
        ) {
            showCameraMessage(
                "RTSP URL must start with rtsp:// or rtsps://.",
                true
            );
            return;
        }
    }

    const button = document.getElementById("submit-camera");

    button.disabled = true;

    try {

        const response = await fetch("/api/cameras", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({

                camera_id: cameraId,
                name: name,
                source_type: sourceType,
                source: source,
                enabled: true,
                zones: []

            })

        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || result.message || "Camera addition failed"
            );
        }

        showCameraMessage("Camera added successfully!");

        document.getElementById("add-camera-form").reset();

        updateSourceInput();

        const modalElement =
            document.getElementById("addCameraModal");

        if (window.bootstrap) {
            const modal =
                bootstrap.Modal.getInstance(modalElement);

            if (modal) modal.hide();
        }

        await refreshDashboard();

    } catch (error) {

        showCameraMessage(error.message, true);

    } finally {

        button.disabled = false;

    }

}


// ============================================
// START / STOP / REMOVE CAMERA
// ============================================

async function runCameraAction(action, cameraId) {

    const encodedId = encodeURIComponent(cameraId);

    const urls = {

        start: `/api/cameras/${encodedId}/start`,

        stop: `/api/cameras/${encodedId}/stop`,

        remove: `/api/cameras/${encodedId}`

    };

    if (!urls[action]) return;

    if (
        action === "remove" &&
        !confirm(`Are you sure you want to remove ${cameraId}?`)
    ) {
        return;
    }

    try {

        const response = await fetch(urls[action], {

            method: action === "remove"
                ? "DELETE"
                : "POST"

        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || result.message || "Camera action failed"
            );
        }

        showCameraMessage(
            result.message || `Camera ${action} successful.`
        );

        await refreshDashboard();

    } catch (error) {

        showCameraMessage(error.message, true);

    }

}


// ============================================
// SOURCE TYPE CHANGE
// ============================================

function updateSourceInput() {

    const type =
        document.getElementById("camera-source-type").value;

    const input =
        document.getElementById("camera-source");

    const label =
        document.getElementById("camera-source-label");

    const help =
        document.getElementById("camera-source-help");

    if (type === "webcam") {

        label.textContent = "Device Index";

        input.placeholder = "0";
        input.value = "0";
        input.required = false;

        help.textContent =
            "Use 0 for the default webcam.";

    } else if (type === "rtsp") {

        label.textContent = "RTSP URL";

        input.placeholder =
            "rtsp://camera-host:554/stream";

        input.value = "";
        input.required = true;

        help.textContent =
            "Enter your private RTSP camera stream URL.";

    } else {

        label.textContent = "Video File Path";

        input.placeholder =
            "C:\\path\\to\\video.mp4";

        input.value = "";
        input.required = true;

        help.textContent =
            "Enter the complete local video file path.";

    }

}


// ============================================
// INITIALIZE DASHBOARD
// ============================================

document.addEventListener("DOMContentLoaded", () => {

    refreshDashboard();

    // Auto refresh every 5 seconds
    setInterval(refreshDashboard, 5000);

    // Refresh camera button
    document.getElementById("refresh-cameras")
        ?.addEventListener("click", loadCameraStatus);

    // Add camera form
    document.getElementById("add-camera-form")
        ?.addEventListener("submit", submitCameraForm);

    // Camera type selection
    document.getElementById("camera-source-type")
        ?.addEventListener("change", updateSourceInput);

    // Camera action buttons
    document.getElementById("camera-management-list")
        ?.addEventListener("click", event => {

            const button = event.target.closest(
                "[data-camera-action]"
            );

            if (!button) return;

            runCameraAction(
                button.dataset.cameraAction,
                button.dataset.cameraId
            );

        });

    updateSourceInput();

});
