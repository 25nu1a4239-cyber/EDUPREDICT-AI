(function () {
    "use strict";
    if (typeof Chart === "undefined") return;
    var charts = {};
    var studentFilter = document.getElementById("studentFilter");
    var subjectFilter = document.getElementById("subjectFilter");
    var startDate = document.getElementById("startDate");
    var endDate = document.getElementById("endDate");
    var csvExport = document.getElementById("csvExport");

    function value(value) {
        return value === null || value === undefined ? "N/A" : value;
    }
    function queryString() {
        var params = new URLSearchParams();
        if (studentFilter.value) params.set("student_id", studentFilter.value);
        if (subjectFilter.value) params.set("subject_id", subjectFilter.value);
        if (startDate.value) params.set("start_date", startDate.value);
        if (endDate.value) params.set("end_date", endDate.value);
        return params.toString();
    }
    function destroyChart(id) {
        if (charts[id]) charts[id].destroy();
    }
    function chart(id, type, labels, datasets, options) {
        destroyChart(id);
        charts[id] = new Chart(document.getElementById(id), { type: type, data: { labels: labels, datasets: datasets }, options: options || {} });
    }
    function load() {
        var query = queryString();
        fetch("/api/reports" + (query ? "?" + query : ""))
            .then(function (response) { return response.json(); })
            .then(function (data) {
                if (data.error) { alert(data.error); return; }
                var rows = data.students || [];
                var summary = document.getElementById("reportSummary");
                var classSummary = data.class_summary || {};
                summary.innerHTML =
                    '<article><span>Students</span><strong>' + (classSummary.student_count || 0) + '</strong></article>' +
                    '<article><span>Assessment average</span><strong>' + value(classSummary.assessment_average) + (classSummary.assessment_average === null ? '' : '%') + '</strong></article>' +
                    '<article><span>Attendance</span><strong>' + value(classSummary.attendance_rate) + (classSummary.attendance_rate === null ? '' : '%') + '</strong></article>' +
                    '<article><span>Timetable completion</span><strong>' + value(classSummary.timetable_completion) + (classSummary.timetable_completion === null ? '' : '%') + '</strong></article>';

                var tbody = document.querySelector("#reportTable tbody");
                tbody.innerHTML = rows.map(function (row) {
                    return "<tr><td>" + row.student_name + "</td><td>" + row.assessment_count +
                        "</td><td>" + value(row.latest_assessment) +
                        "</td><td>" + value(row.previous_assessment) +
                        "</td><td>" + value(row.attendance_rate) +
                        "</td><td>" + value(row.assignment_completion) +
                        "</td><td>" + value(row.timetable_completion) +
                        "</td><td>" + row.completed_interventions + "/" + row.interventions +
                        "</td><td>" + row.feedback_history + "</td></tr>";
                }).join("") || '<tr><td colspan="9">No records match filters.</td></tr>';

                var assessmentLabels = [];
                var assessmentDatasets = [];
                rows.forEach(function (row) {
                    assessmentDatasets.push({
                        label: row.student_name,
                        data: row.assessment_history.map(function (item) { return item.score; }),
                        borderColor: "#3978ff",
                        tension: .25
                    });
                });
                var allDates = [];
                rows.forEach(function (row) { row.assessment_history.forEach(function (item) { if (allDates.indexOf(item.date) < 0) allDates.push(item.date); }); });
                allDates.sort();
                assessmentLabels = allDates;
                assessmentDatasets.forEach(function (dataset) {
                    dataset.data = allDates.map(function (date) {
                        var row = rows.find(function (candidate) { return candidate.student_name === dataset.label; });
                        var found = row.assessment_history.find(function (item) { return item.date === date; });
                        return found ? found.score : null;
                    });
                });
                chart("assessmentChart", "line", assessmentLabels, assessmentDatasets, { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, suggestedMax: 100 } } });

                var subjectLabels = [];
                var subjectData = [];
                rows.forEach(function (row) {
                    Object.keys(row.subject_scores).forEach(function (subject) {
                        if (subjectLabels.indexOf(subject) < 0) subjectLabels.push(subject);
                    });
                });
                subjectLabels.forEach(function (subject) {
                    var valuesFound = rows.map(function (row) { return row.subject_scores[subject]; }).filter(function (score) { return score !== undefined; });
                    subjectData.push(valuesFound.length ? valuesFound.reduce(function (a, b) { return a + b; }, 0) / valuesFound.length : null);
                });
                chart("subjectChart", "bar", subjectLabels, [{ label: "Recorded subject average", data: subjectData, backgroundColor: "#3978ff" }], { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, suggestedMax: 100 } } });

                chart("timetableChart", "bar", rows.map(function (row) { return row.student_name; }), [{
                    label: "Recorded completion %",
                    data: rows.map(function (row) { return row.timetable_completion; }),
                    backgroundColor: "#34d399"
                }], { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, suggestedMax: 100 } } });

                chart("interventionChart", "bar", rows.map(function (row) { return row.student_name; }), [
                    { label: "Completed", data: rows.map(function (row) { return row.completed_interventions; }), backgroundColor: "#34d399" },
                    { label: "Total", data: rows.map(function (row) { return row.interventions; }), backgroundColor: "#3978ff" }
                ], { responsive: true, maintainAspectRatio: false });

                csvExport.href = "/reports/csv" + (query ? "?" + query : "");
            });
    }
    document.getElementById("applyFilters").addEventListener("click", load);
    load();
})();
