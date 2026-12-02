
let currentPage = 1;
let totalPages = 1;

async function loadEvents(page = 1) {

    const camera = document.getElementById("camera-filter").value;
    const eventType = document.getElementById("event-filter").value;

    const params = new URLSearchParams({
        page: page,
        per_page: 10
    });

    if (camera) params.append("camera_id", camera);
    if (eventType) params.append("event_type", eventType);

    const tbody = document.getElementById("events-table-body");

    tbody.innerHTML = `
        <tr>
            <td colspan="6" class="text-center">Loading...</td>
        </tr>
    `;

    try {

        const response = await fetch(`/api/events?${params}`);

        if (!response.ok) {
            throw new Error("Failed to fetch events");
        }

        const data = await response.json();

        currentPage = data.page;
        totalPages = data.total_pages;

        document.getElementById("history-total").textContent =
            data.total;

        document.getElementById("current-page").textContent =
            currentPage;

        document.getElementById("total-pages").textContent =
            totalPages;

        document.getElementById("page-info").textContent =
            `Page ${currentPage} of ${totalPages}`;

        document.getElementById("prev-btn").disabled =
            currentPage <= 1;

        document.getElementById("next-btn").disabled =
            currentPage >= totalPages;

        if (data.events.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="text-center">
                        No events found
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = data.events.map(event => {

            const date = new Date(event.timestamp);

            return `
                <tr>
                    <td>${event.id}</td>
                    <td>${event.camera_id || "Unknown"}</td>
                    <td>${formatEvent(event.event_type)}</td>
                    <td>${event.track_id ?? "--"}</td>
                    <td>${event.zone_name || "--"}</td>
                    <td>${date.toLocaleString("en-IN")}</td>
                </tr>
            `;

        }).join("");

    } catch (error) {

        console.error(error);

        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="text-danger text-center">
                    Unable to load events
                </td>
            </tr>
        `;
    }
}

function formatEvent(type) {
    const labels = {
        LINE_CROSSING: "Line Crossing",
        LOITERING_DETECTED: "Loitering",
        RESTRICTED_ZONE_ENTRY: "Restricted Zone Entry"
    };

    return labels[type] || type;
}

function changePage(direction) {

    const nextPage = currentPage + direction;

    if (nextPage >= 1 && nextPage <= totalPages) {
        loadEvents(nextPage);
    }
}

loadEvents();
