(function () {
    var labelsElement = document.getElementById("studentMarksLabels");
    var dataElement = document.getElementById("studentMarksData");
    var canvas = document.getElementById("studentMarksChart");
    if (!labelsElement || !dataElement || !canvas || typeof Chart === "undefined") return;
    var labels = JSON.parse(labelsElement.textContent);
    var values = JSON.parse(dataElement.textContent);
    if (!labels.length) {
        canvas.parentElement.innerHTML = '<p class="card-empty">No subject marks available</p>';
        return;
    }
    Chart.defaults.color = "#596273";
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: labels,
            datasets: [{
                label: "Marks",
                data: values,
                backgroundColor: ["#315efb", "#557cff", "#7594ff", "#3aa0ff", "#2563eb"],
                borderColor: "#315efb",
                borderWidth: 1,
                borderRadius: 6,
                maxBarThickness: 58
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { ticks: { color:"#354052", font:{size:11} }, grid:{display:false} },
                y: { beginAtZero:true, suggestedMax:100, ticks:{color:"#596273", precision:0}, grid:{color:"#e8ebf1"} }
            },
            plugins: {
                legend: { labels:{color:"#354052"} },
                tooltip: { callbacks:{label:function(context){return " Marks: " + context.raw;}}}
            }
        }
    });
})();
