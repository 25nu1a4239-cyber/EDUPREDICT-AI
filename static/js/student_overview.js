(function () {
    "use strict";
    var labelsElement = document.getElementById("overviewMarksLabels");
    var valuesElement = document.getElementById("overviewMarksValues");
    var canvas = document.getElementById("overviewMarksChart");
    if (!labelsElement || !valuesElement || !canvas || typeof Chart === "undefined") return;
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: JSON.parse(labelsElement.textContent),
            datasets: [{
                label: "Recorded marks",
                data: JSON.parse(valuesElement.textContent),
                backgroundColor: "rgba(57,120,255,.78)",
                borderColor: "#3978ff",
                borderWidth: 1,
                borderRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { beginAtZero: true, suggestedMax: 100 } }
        }
    });
})();
