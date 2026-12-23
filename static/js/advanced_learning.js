(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    var labelsElement = document.getElementById("advancedSubjectLabels");
    var scoresElement = document.getElementById("advancedSubjectScores");
    var canvas = document.getElementById("advancedSubjectChart");
    if (!labelsElement || !scoresElement || !canvas) return;
    var labels = JSON.parse(labelsElement.textContent);
    var scores = JSON.parse(scoresElement.textContent).map(function (score) {
        return score === null ? null : score;
    });
    if (!labels.length) return;
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: labels,
            datasets: [{
                label: "Recorded subject evidence %",
                data: scores,
                backgroundColor: "rgba(49,94,251,.78)",
                borderColor: "#315efb",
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
