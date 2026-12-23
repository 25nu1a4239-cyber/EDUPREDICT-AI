(function () {
    "use strict";

    const sidebar = document.getElementById("sidebar");
    const menuToggle = document.getElementById("menuToggle");
    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", function () {
            const open = sidebar.classList.toggle("open");
            menuToggle.setAttribute("aria-expanded", String(open));
        });
    }

    document.addEventListener("keydown", function (event) {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
            event.preventDefault();
            const search = document.querySelector(".global-search input");
            if (search) search.focus();
        }
    });

    document.querySelectorAll("[data-count]").forEach(function (element) {
        const target = Number(element.dataset.count) || 0;
        const decimals = String(element.dataset.count).includes(".") ? 1 : 0;
        const duration = 700;
        const started = performance.now();
        function update(now) {
            const progress = Math.min((now - started) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            element.textContent = (target * eased).toFixed(decimals);
            if (progress < 1) requestAnimationFrame(update);
        }
        element.textContent = "0";
        requestAnimationFrame(update);
    });

    const dataElement = document.getElementById("dashboard-data");
    if (!dataElement || typeof Chart === "undefined") return;

    const dashboardData = JSON.parse(dataElement.textContent);
    Chart.defaults.color = "#7f8da8";
    Chart.defaults.font.family = "Manrope, Arial, sans-serif";

    const riskCanvas = document.getElementById("riskChart");
    if (riskCanvas) {
        new Chart(riskCanvas, {
            type: "doughnut",
            data: {
                labels: dashboardData.risk.labels,
                datasets: [{
                    data: dashboardData.risk.values,
                    backgroundColor: ["#34d399", "#fb923c", "#ef4444"],
                    borderColor: "#11192e",
                    borderWidth: 5,
                    hoverOffset: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "70%",
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: (context) => ` ${context.label}: ${context.raw}` } }
                },
                animation: { animateRotate: true, duration: 900 }
            }
        });

        const legend = document.getElementById("riskLegend");
        if (legend) {
            const colors = ["#34d399", "#fb923c", "#ef4444"];
            legend.innerHTML = dashboardData.risk.labels.map(function (label, index) {
                return `<span><i style="background:${colors[index]}"></i>${label} ${dashboardData.risk.values[index]}</span>`;
            }).join("");
        }
    }

    const subjectCanvas = document.getElementById("subjectChart");
    if (subjectCanvas) {
        new Chart(subjectCanvas, {
            type: "bar",
            data: {
                labels: dashboardData.subjects.labels,
                datasets: [{
                    label: "Average %",
                    data: dashboardData.subjects.values,
                    backgroundColor: "rgba(57,120,255,.78)",
                    borderColor: "#3978ff",
                    borderWidth: 1,
                    borderRadius: 5,
                    maxBarThickness: 38
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false }, ticks: { font: { size: 9 } } },
                    y: {
                        beginAtZero: true,
                        suggestedMax: 100,
                        border: { display: false },
                        grid: { color: "rgba(148,163,184,.09)" },
                        ticks: { callback: (value) => `${value}%`, font: { size: 9 } }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: (context) => ` ${context.raw}% average` } }
                },
                animation: { duration: 850 }
            }
        });
    }
})();
