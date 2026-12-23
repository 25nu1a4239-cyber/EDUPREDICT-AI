(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    var element = document.getElementById("learning-gaps-data");
    if (!element) return;
    var data = JSON.parse(element.textContent);
    Chart.defaults.color = "#8f9bb3";
    Chart.defaults.font.family = "Manrope, Arial, sans-serif";

    var subjectCanvas = document.getElementById("subjectGapChart");
    if (subjectCanvas) {
        new Chart(subjectCanvas, {
            type: "bar",
            data: {
                labels: data.labels,
                datasets: [{
                    label: "Subject average %",
                    data: data.scores,
                    backgroundColor: data.scores.map(function (score) {
                        return score < 60 ? "rgba(239,68,68,.78)" : (score >= 75 ? "rgba(52,211,153,.78)" : "rgba(251,146,60,.78)");
                    }),
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: { beginAtZero: true, suggestedMax: 100, ticks: { callback: function (value) { return value + "%"; } } },
                    x: { grid: { display: false } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }

    var topicCanvas = document.getElementById("topicGapChart");
    if (topicCanvas) {
        new Chart(topicCanvas, {
            type: "bar",
            indexAxis: "y",
            data: {
                labels: data.assessment_labels,
                datasets: [{
                    label: "Assessment label average %",
                    data: data.assessment_scores,
                    backgroundColor: "rgba(57,120,255,.78)",
                    borderRadius: 5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { x: { beginAtZero: true, suggestedMax: 100 } },
                plugins: { legend: { display: false } }
            }
        });
    }
})();
