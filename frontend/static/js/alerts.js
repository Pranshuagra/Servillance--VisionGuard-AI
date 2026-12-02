
const alertList = document.getElementById("event-alert-list");
const websocketStatus = document.getElementById("websocket-status");

let eventSocket = null;
let reconnectTimer = null;

const MAX_ALERTS = 50;

function setConnectionStatus(status) {
    const labels = {
        connected: "LIVE ALERTS CONNECTED",
        connecting: "CONNECTING...",
        disconnected: "RECONNECTING...",
        error: "CONNECTION ERROR"
    };

    websocketStatus.innerHTML =
        `<span class="status-dot"></span>${labels[status]}`;
}

// Format event timestamp
function formatEventTime(timestamp) {
    if (!timestamp) {
        return new Date().toLocaleString();
    }

    const parsed = new Date(timestamp);

    return isNaN(parsed.getTime())
        ? new Date().toLocaleString()
        : parsed.toLocaleString();
}

// Determine alert severity for display
function getSeverity(eventType) {
    const type = String(eventType || "").toUpperCase();

    if (type.includes("RESTRICTED_ZONE")) {
        return {
            label: "HIGH",
            className: "severity-high"
        };
    }

    if (type.includes("LOITERING")) {
        return {
            label: "MEDIUM",
            className: "severity-medium"
        };
    }

    return {
        label: "INFO",
        className: "severity-info"
    };
}

// Remove empty message
function removeEmptyMessage() {
    const emptyMessage = alertList.querySelector(".empty-alert");

    if (emptyMessage) {
        emptyMessage.remove();
    }
}

// Display incoming event
function displayEvent(message) {
    const event = message.event || {};

    const eventType = event.event_type || "UNKNOWN_EVENT";
    const cameraId = event.camera_id || "Unknown Camera";
    const zoneName = event.zone_name || "No Zone";
    const trackId = event.track_id ?? "--";

    const severity = getSeverity(eventType);

    removeEmptyMessage();

    const alert = document.createElement("div");
    alert.className = `event-alert ${severity.className}`;

    const title = document.createElement("strong");
    title.textContent = eventType.replaceAll("_", " ");

    const badge = document.createElement("span");
    badge.className = "severity-badge";
    badge.textContent = severity.label;

    const header = document.createElement("div");
    header.className = "alert-header";

    header.append(title, badge);

    const details = document.createElement("div");
    details.className = "alert-details";

    const detailItems = [
        `Camera: ${cameraId}`,
        `Zone: ${zoneName}`,
        `Track ID: ${trackId}`,
        `Time: ${formatEventTime(event.timestamp)}`
    ];

    detailItems.forEach(item => {
        const line = document.createElement("div");
        line.textContent = item;
        details.appendChild(line);
    });

    alert.append(header, details);

    alertList.prepend(alert);

    // Keep latest 50 alerts in browser
    while (alertList.children.length > MAX_ALERTS) {
        alertList.lastElementChild.remove();
    }
}

// Connect to FastAPI WebSocket
function connectEventSocket() {
    clearTimeout(reconnectTimer);

    setConnectionStatus("connecting");

    const apiBase = (window.VISIONGUARD_API_BASE || "http://127.0.0.1:8000").replace(/\/$/, "");
    const apiUrl = new URL(apiBase);
    const protocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
    const socketURL = `${protocol}//${apiUrl.host}/ws/events`;

    eventSocket = new WebSocket(socketURL);

    eventSocket.onopen = () => {
        console.log("VisionGuard WebSocket connected");
        setConnectionStatus("connected");
    };

    eventSocket.onmessage = (message) => {
        try {
            const data = JSON.parse(message.data);

            displayEvent(data);

        } catch (error) {
            console.error("Invalid WebSocket event:", error);
        }
    };

    eventSocket.onerror = (error) => {
        console.error("WebSocket error:", error);
        setConnectionStatus("error");
    };

    eventSocket.onclose = () => {
        console.log("WebSocket disconnected");

        setConnectionStatus("disconnected");

        reconnectTimer = setTimeout(
            connectEventSocket,
            3000
        );
    };
}

// Clear visible alerts
document.getElementById("clear-alerts").addEventListener(
    "click",
    () => {
        alertList.innerHTML = `
            <div class="empty-alert">
                <i class="bi bi-shield-check"></i>
                <p>Waiting for new security events...</p>
            </div>
        `;
    }
);

// Start WebSocket connection
connectEventSocket();
