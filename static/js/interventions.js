(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    var dataElement = document.getElementById("intervention-dashboard-data");
    var canvas = document.getElementById("interventionStatusChart");
    if (!dataElement || !canvas) return;
    var counts = JSON.parse(dataElement.textContent);
    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: ["Pending", "Completed", "Overdue"],
            datasets: [{
                data: [counts.pending, counts.completed, counts.overdue],
                backgroundColor: ["#fb923c", "#34d399", "#ef4444"],
                borderColor: "#11192e",
                borderWidth: 5
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "68%",
            plugins: { legend: { position: "bottom" } }
        }
    });
})();
