(function () {
    var statusButtons = document.querySelectorAll("[data-status-filter]");
    var search = document.getElementById("assignmentSearch");
    var subject = document.getElementById("assignmentSubject");
    var rows = document.querySelectorAll(".assignment-row");
    var activeStatus = "all";

    function applyFilters() {
        var query = (search ? search.value : "").trim().toLowerCase();
        var subjectValue = subject ? subject.value : "";
        rows.forEach(function (row) {
            var status = row.dataset.status || "";
            var matchesStatus = activeStatus === "all"
                || (activeStatus === "evaluated" && status === "evaluated")
                || status === activeStatus;
            var matchesSearch = !query || (row.dataset.search || "").includes(query);
            var matchesSubject = !subjectValue || row.dataset.subject === subjectValue;
            row.hidden = !(matchesStatus && matchesSearch && matchesSubject);
        });
    }

    statusButtons.forEach(function (button) {
        button.addEventListener("click", function () {
            statusButtons.forEach(function (item) { item.classList.remove("active"); });
            button.classList.add("active");
            activeStatus = button.dataset.statusFilter;
            applyFilters();
        });
    });
    if (search) search.addEventListener("input", applyFilters);
    if (subject) subject.addEventListener("change", applyFilters);
})();
