(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    function json(id) {
        var element = document.getElementById(id);
        return element ? JSON.parse(element.textContent) : [];
    }
    var labels = json("performanceSubjectLabels");
    var marks = json("performanceSubjectMarks");
    var percentages = json("performanceSubjectPercentages");
    var historyLabels = json("performanceHistoryLabels");
    var historyValues = json("performanceHistoryValues");

    var bar = document.getElementById("subjectBarChart");
    if (bar) new Chart(bar, {
        type: "bar",
        data: {labels: labels, datasets: [{label:"Recorded marks",data:marks,backgroundColor:"rgba(57,120,255,.78)",borderRadius:6}]},
        options:{responsive:true,maintainAspectRatio:false,scales:{y:{beginAtZero:true,suggestedMax:100}}}
    });
    var line = document.getElementById("subjectLineChart");
    if (line) new Chart(line, {
        type:"line",
        data:{labels:labels,datasets:[{label:"Performance %",data:percentages,borderColor:"#38bdf8",backgroundColor:"rgba(56,189,248,.12)",tension:.35,fill:true}]},
        options:{responsive:true,maintainAspectRatio:false,scales:{y:{beginAtZero:true,suggestedMax:100}}}
    });
    var history = document.getElementById("historyChart");
    if (history) new Chart(history, {
        type:"line",
        data:{labels:historyLabels,datasets:[{label:"Assessment %",data:historyValues,borderColor:"#34d399",backgroundColor:"rgba(52,211,153,.12)",tension:.35,fill:true}]},
        options:{responsive:true,maintainAspectRatio:false,scales:{y:{beginAtZero:true,suggestedMax:100}}}
    });
})();
