(function () {
    if (typeof Chart === "undefined") return;
    var department = document.getElementById("facultyData");
    var risk = document.getElementById("facultyRiskData");
    var subjects = document.getElementById("facultySubjectData");
    if (department) {
        var d = JSON.parse(department.textContent);
        new Chart(document.getElementById("departmentChart"), {type:"doughnut",data:{labels:Object.keys(d),datasets:[{data:Object.values(d),backgroundColor:["#3978ff","#8b5cf6","#38bdf8","#34d399"]}]},options:{responsive:true}});
    }
    if (risk) {
        var r = JSON.parse(risk.textContent);
        new Chart(document.getElementById("riskChart"), {type:"doughnut",data:{labels:Object.keys(r),datasets:[{data:Object.values(r),backgroundColor:["#34d399","#fb923c","#ef4444"]}]},options:{responsive:true}});
    }
    if (subjects) {
        var s = JSON.parse(subjects.textContent);
        new Chart(document.getElementById("subjectChart"), {type:"bar",data:{labels:Object.keys(s),datasets:[{label:"Average marks",data:Object.values(s),backgroundColor:"#3978ff"}]},options:{responsive:true,scales:{y:{beginAtZero:true,suggestedMax:100}}}});
    }
})();
