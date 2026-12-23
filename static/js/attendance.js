(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    function json(id) {
        var element = document.getElementById(id);
        return element ? JSON.parse(element.textContent) : [];
    }
    var monthCanvas = document.getElementById("attendanceMonthChart");
    if (monthCanvas) new Chart(monthCanvas, {
        type:"line",
        data:{labels:json("attendanceMonths"),datasets:[{label:"Attendance %",data:json("attendanceMonthlyPercentages"),borderColor:"#38bdf8",backgroundColor:"rgba(56,189,248,.12)",tension:.35,fill:true}]},
        options:{responsive:true,maintainAspectRatio:false,scales:{y:{beginAtZero:true,suggestedMax:100}}}
    });
    var subjectCanvas = document.getElementById("attendanceSubjectChart");
    if (subjectCanvas) new Chart(subjectCanvas, {
        type:"bar",
        data:{labels:json("attendanceSubjects"),datasets:[{label:"Attendance %",data:json("attendanceSubjectPercentages"),backgroundColor:"#3978ff",borderRadius:6}]},
        options:{responsive:true,maintainAspectRatio:false,scales:{y:{beginAtZero:true,suggestedMax:100}}}
    });
})();
