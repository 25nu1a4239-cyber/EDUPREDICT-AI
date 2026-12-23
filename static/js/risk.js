(function () {
    var element = document.getElementById("riskCounts");
    var canvas = document.getElementById("riskDistribution");
    if (!element || !canvas || typeof Chart === "undefined") return;
    var counts = JSON.parse(element.textContent);
    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: ["Low", "Medium", "High"],
            datasets: [{data:[counts.LOW, counts.MEDIUM, counts.HIGH], backgroundColor:["#34d399","#f59e0b","#ef4444"], borderWidth:4, borderColor:"#11192e"}]
        },
        options:{responsive:true,maintainAspectRatio:false,cutout:"68%",plugins:{legend:{position:"bottom"}}}
    });
})();
