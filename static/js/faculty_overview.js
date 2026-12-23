(function () {
    "use strict";
    var element = document.getElementById("weeklyChartData");
    var canvas = document.getElementById("weeklyWorkloadChart");
    if (!element || !canvas || typeof Chart === "undefined") return;
    var data = JSON.parse(element.textContent);
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: data.labels,
            datasets: [
                {
                    label: "Teaching periods",
                    data: data.periods,
                    backgroundColor: "rgba(30,160,125,.78)",
                    borderRadius: 6
                },
                {
                    label: "Due tasks",
                    data: data.due_tasks,
                    backgroundColor: "rgba(49,94,251,.78)",
                    borderRadius: 6
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { beginAtZero: true, ticks: { precision: 0 } }
            },
            plugins: {
                legend: { labels: { color: "#354052" } }
            }
        }
    });
})();
