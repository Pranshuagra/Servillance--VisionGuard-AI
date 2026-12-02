
let charts = [];
let analyticsData = null;

const REFRESH_INTERVAL = 10000;

const CHART_COLORS = [
    "#38bdf8",
    "#fb7185",
    "#fbbf24",
    "#a78bfa",
    "#34d399",
    "#f97316",
    "#818cf8",
    "#e879f9"
];

// Get filter values
function getFilters() {
    return {
        start_date: document.getElementById("startDate").value,
        end_date: document.getElementById("endDate").value,
        camera_id: document.getElementById("cameraFilter").value,
        event_type: document.getElementById("eventFilter").value
    };
}

// Build API URL
function buildAnalyticsURL() {
    const filters = getFilters();
    const params = new URLSearchParams();

    Object.entries(filters).forEach(([key, value]) => {
        if (value) params.append(key, value);
    });

    return `/api/analytics?${params.toString()}`;
}

// Format date DD-MM-YYYY
function formatDate(dateString) {
    if (!dateString) return "";

    const parts = String(dateString).split("-");

    if (parts.length !== 3) return dateString;

    return `${parts[2]}-${parts[1]}-${parts[0]}`;
}

// Update KPI cards
function updateKPIs(data) {

    const eventTypes = data.event_types || [];
    const cameras = data.cameras || [];

    const totalEvents = eventTypes.reduce(
        (sum, item) => sum + Number(item.total || 0), 0
    );

    const knownCameras = cameras.filter(
        item => item.name !== "Unknown" &&
                item.name !== "No Camera"
    );

    const topEvent = [...eventTypes].sort(
        (a, b) => Number(b.total) - Number(a.total)
    )[0];

    const topCamera = [...knownCameras].sort(
        (a, b) => Number(b.total) - Number(a.total)
    )[0];

    document.getElementById("totalEvents").textContent =
        data.total_events ?? totalEvents;

    document.getElementById("activeCameras").textContent =
        data.active_cameras ?? knownCameras.length;

    document.getElementById("topEvent").textContent =
        topEvent ? topEvent.name : "--";

    document.getElementById("topCamera").textContent =
        topCamera ? topCamera.name : "--";
}

// Common chart options
function getChartOptions() {
    return {
        responsive: true,
        maintainAspectRatio: true,

        plugins: {
            legend: {
                labels: {
                    color: "#ffffff",
                    padding: 15
                }
            },

            tooltip: {
                enabled: true
            }
        },

        scales: {
            x: {
                ticks: {
                    color: "#cbd5e1"
                },
                grid: {
                    color: "#304158"
                }
            },

            y: {
                beginAtZero: true,

                ticks: {
                    color: "#cbd5e1",
                    precision: 0
                },

                grid: {
                    color: "#304158"
                }
            }
        }
    };
}

// Pie and Doughnut chart options
function getCircularChartOptions() {
    return {
        responsive: true,
        maintainAspectRatio: true,

        plugins: {
            legend: {
                position: "top",

                labels: {
                    color: "#ffffff",
                    padding: 12
                }
            },

            tooltip: {
                enabled: true
            }
        }
    };
}

// Destroy previous charts
function destroyCharts() {
    charts.forEach(chart => chart.destroy());
    charts = [];
}

// Create charts
function createCharts(data) {

    destroyCharts();

    const eventTypes = data.event_types || [];
    const cameras = data.cameras || [];
    const zones = data.zones || [];
    const dailyTrend = data.daily_trend || [];

    const chartOptions = getChartOptions();
    const circularOptions = getCircularChartOptions();

    // 1. Event Type Distribution
    charts.push(new Chart(
        document.getElementById("eventChart"),
        {
            type: "doughnut",

            data: {
                labels: eventTypes.map(x => x.name),

                datasets: [{
                    label: "Events",

                    data: eventTypes.map(
                        x => Number(x.total)
                    ),

                    backgroundColor: CHART_COLORS,

                    borderWidth: 2,
                    borderColor: "#1e293b",

                    hoverOffset: 12
                }]
            },

            options: circularOptions
        }
    ));

    // 2. Camera Comparison
    charts.push(new Chart(
        document.getElementById("cameraChart"),
        {
            type: "bar",

            data: {
                labels: cameras.map(x => x.name),

                datasets: [{
                    label: "Total Events",

                    data: cameras.map(
                        x => Number(x.total)
                    ),

                    backgroundColor: "#38bdf8",
                    borderColor: "#0ea5e9",

                    borderWidth: 1,
                    borderRadius: 5
                }]
            },

            options: chartOptions
        }
    ));

    // 3. Zone Distribution
    charts.push(new Chart(
        document.getElementById("zoneChart"),
        {
            type: "pie",

            data: {
                labels: zones.map(x => x.name),

                datasets: [{
                    label: "Zone Events",

                    data: zones.map(
                        x => Number(x.total)
                    ),

                    backgroundColor: CHART_COLORS,

                    borderWidth: 2,
                    borderColor: "#1e293b",

                    hoverOffset: 12
                }]
            },

            options: circularOptions
        }
    ));

    // 4. Daily Event Trend
    charts.push(new Chart(
        document.getElementById("trendChart"),
        {
            type: "line",

            data: {
                labels: dailyTrend.map(
                    x => formatDate(x.date)
                ),

                datasets: [{
                    label: "Events per Day",

                    data: dailyTrend.map(
                        x => Number(x.total)
                    ),

                    borderColor: "#38bdf8",
                    backgroundColor: "rgba(56, 189, 248, 0.15)",

                    pointBackgroundColor: "#38bdf8",
                    pointBorderColor: "#ffffff",

                    tension: 0.3,
                    fill: true,

                    borderWidth: 2,
                    pointRadius: 4
                }]
            },

            options: chartOptions
        }
    ));
}

// Main analytics loader
async function loadAnalytics() {

    try {

        const response = await fetch(buildAnalyticsURL());

        if (!response.ok) {
            throw new Error("Analytics API failed");
        }

        const data = await response.json();

        analyticsData = data;

        updateKPIs(data);
        createCharts(data);

        document.getElementById("lastUpdated").textContent =
            "Last updated: " +
            new Date().toLocaleTimeString();

    } catch (error) {

        console.error("Analytics error:", error);

        document.getElementById("lastUpdated").textContent =
            "Unable to refresh analytics";
    }
}

// Apply filters
document.getElementById("applyFilters").addEventListener(
    "click",
    () => {

        const startDate =
            document.getElementById("startDate").value;

        const endDate =
            document.getElementById("endDate").value;

        if (startDate && endDate && startDate > endDate) {
            alert("Start date cannot be after end date.");
            return;
        }

        loadAnalytics();
    }
);

// Reset filters
document.getElementById("resetFilters").addEventListener(
    "click",
    () => {

        document.getElementById("startDate").value = "";
        document.getElementById("endDate").value = "";

        document.getElementById("cameraFilter").value = "";
        document.getElementById("eventFilter").value = "";

        loadAnalytics();
    }
);

// Export analytics to CSV
document.getElementById("exportCSV").addEventListener(
    "click",
    () => {

        if (!analyticsData) {
            alert("No analytics data available.");
            return;
        }

        const rows = [
            ["Analytics Category", "Name", "Total Events"]
        ];

        const sections = [
            ["Event Type", analyticsData.event_types || []],
            ["Camera", analyticsData.cameras || []],
            ["Zone", analyticsData.zones || []],
            ["Daily Trend", analyticsData.daily_trend || []]
        ];

        sections.forEach(([category, items]) => {

            items.forEach(item => {

                rows.push([
                    category,
                    item.name || item.date || "Unknown",
                    item.total
                ]);

            });

        });

        const csvContent = rows.map(row =>
            row.map(value =>
                `"${String(value ?? "").replace(/"/g, '""')}"`
            ).join(",")
        ).join("\n");

        const blob = new Blob(
            ["\uFEFF" + csvContent],
            { type: "text/csv;charset=utf-8;" }
        );

        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");

        link.href = url;
        link.download = "visionguard_analytics.csv";

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(url);
    }
);

// Initial load
loadAnalytics();

// Auto refresh every 10 seconds
setInterval(loadAnalytics, REFRESH_INTERVAL);
