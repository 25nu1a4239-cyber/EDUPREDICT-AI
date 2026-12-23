(function () {
    "use strict";
    var search = document.getElementById("studentSearch");
    var choices = document.querySelectorAll(".student-choice");
    var selectAll = document.getElementById("selectAll");
    var form = document.getElementById("bulkFeedbackForm");
    var progress = document.getElementById("generationProgress");
    var summary = document.getElementById("studentAcademicSummary");

    function displaySummary(studentId) {
        if (!summary || !studentId) return;
        fetch("/faculty/feedback-generator/student/" + studentId + "/summary")
            .then(function (response) {
                if (!response.ok) throw new Error("Summary unavailable");
                return response.json();
            })
            .then(function (data) {
                summary.hidden = false;
                var values = {
                    attendance: data.data_available.attendance ? data.attendance + "%" : "Data unavailable",
                    average_marks: data.data_available.marks ? data.average_marks + "%" : "Data unavailable",
                    assignment_completion: data.data_available.assignments ? data.assignment_completion + "%" : "Data unavailable",
                    trend: data.data_available.trend ? data.performance_trend : "Data unavailable",
                    strongest: data.strongest_subject || "Data unavailable",
                    attention: data.attention_subject || "Data unavailable"
                };
                Object.keys(values).forEach(function (key) {
                    var element = summary.querySelector("[data-summary='" + key + "']");
                    if (element) element.textContent = values[key];
                });
            })
            .catch(function () {
                summary.hidden = false;
            });
    }

    if (search) {
        search.addEventListener("input", function () {
            var value = search.value.trim().toLowerCase();
            choices.forEach(function (choice) {
                choice.hidden = !choice.dataset.search.includes(value);
            });
        });
    }
    if (selectAll) {
        selectAll.addEventListener("change", function () {
            choices.forEach(function (choice) {
                var checkbox = choice.querySelector("input[type='checkbox']");
                if (checkbox && !choice.hidden) checkbox.checked = selectAll.checked;
            });
        });
    }
    choices.forEach(function (choice) {
        var checkbox = choice.querySelector("input[type='checkbox']");
        if (checkbox) {
            checkbox.addEventListener("change", function () {
                if (checkbox.checked) displaySummary(checkbox.value);
            });
        }
    });
    if (form && progress) {
        form.addEventListener("submit", function () {
            progress.hidden = false;
            var bar = progress.querySelector("progress");
            if (bar) bar.value = 35;
        });
    }
})();
