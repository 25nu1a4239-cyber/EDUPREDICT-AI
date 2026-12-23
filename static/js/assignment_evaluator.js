(function () {
    "use strict";
    var form = document.getElementById("assignmentCreateForm");
    var rubricRows = document.getElementById("rubricRows");
    var rubricTotal = document.getElementById("rubricTotal");
    var rubricJson = document.getElementById("rubricJson");
    var createButton = document.getElementById("createAssignment");
    var generateButton = document.getElementById("generateAssignment");
    var status = document.getElementById("generateStatus");

    function updateRubric() {
        var rows = rubricRows.querySelectorAll(".rubric-row");
        var total = 0;
        var criteria = [];
        rows.forEach(function (row) {
            var name = row.querySelector("[name='criterion_name']").value.trim();
            var description = row.querySelector("[name='criterion_description']").value.trim();
            var weight = Number(row.querySelector("[name='criterion_weight']").value) || 0;
            total += weight;
            if (name) criteria.push({name:name, description:description, weight:weight});
        });
        rubricTotal.textContent = total + "%";
        rubricTotal.className = total === 100 ? "valid" : "invalid";
        if (rubricJson) rubricJson.value = JSON.stringify(criteria);
        if (createButton) createButton.disabled = total !== 100;
    }

    function addRubricRow() {
        var row = document.createElement("div");
        row.className = "rubric-row";
        row.innerHTML = '<input name="criterion_name" required placeholder="Criterion name"><textarea name="criterion_description" placeholder="Criterion description"></textarea><input class="rubric-weight" type="number" name="criterion_weight" value="0" min="0" max="100" required><button type="button" class="remove-rubric">Remove</button>';
        rubricRows.appendChild(row);
        updateRubric();
    }

    if (rubricRows) {
        rubricRows.addEventListener("input", updateRubric);
        rubricRows.addEventListener("click", function (event) {
            if (event.target.classList.contains("remove-rubric")) {
                event.target.closest(".rubric-row").remove();
                updateRubric();
            }
        });
    }
    var addButton = document.getElementById("addRubric");
    if (addButton) addButton.addEventListener("click", addRubricRow);

    if (generateButton) {
        generateButton.addEventListener("click", function () {
            var subject = document.getElementById("subjectSelect");
            var difficulty = form.elements.difficulty.value;
            var type = form.elements.assignment_type.value;
            var semester = form.elements.semester.value;
            var language = form.elements.programming_language.value;
            if (!subject.value) {
                if (status) status.textContent = "Select a subject first.";
                return;
            }
            if (status) status.textContent = "Generating assignment...";
            fetch("/faculty/assignments/generate", {
                method:"POST",
                headers:{"X-Requested-With":"XMLHttpRequest"},
                body:new URLSearchParams({
                    subject_id:subject.value,
                    difficulty:difficulty,
                    assignment_type:type,
                    semester:semester,
                    programming_language:language
                })
            })
                .then(function (response) { if (!response.ok) throw new Error("Generation failed"); return response.json(); })
                .then(function (data) {
                    var content = data.content;
                    form.elements.title.value = content.title || "";
                    form.elements.description.value = content.description || "";
                    form.elements.instructions.value = content.instructions || "";
                    form.elements.reference_answer.value = content.reference_answer || "";
                    form.elements.questions.value = (content.questions || []).join("\n");
                    if (status) status.textContent = "Generated via " + data.source + ". Review and edit before creating.";
                })
                .catch(function () {
                    if (status) status.textContent = "Generation failed. Enter content manually.";
                });
        });
    }

    var search = document.getElementById("assignmentSearch");
    var sectionFilter = document.getElementById("assignmentSectionFilter");
    var subjectFilter = document.getElementById("assignmentSubjectFilter");
    function filterAssignments() {
        var value = search ? search.value.toLowerCase() : "";
        var section = sectionFilter ? sectionFilter.value : "";
        var subject = subjectFilter ? subjectFilter.value : "";
        document.querySelectorAll(".assignment-card").forEach(function (card) {
            var matchesSearch = !value || card.dataset.search.includes(value);
            var matchesSection = !section || card.dataset.section === section;
            var matchesSubject = !subject || card.dataset.subject === subject;
            card.hidden = !(matchesSearch && matchesSection && matchesSubject);
        });
    }
    if (search) {
        search.addEventListener("input", filterAssignments);
    }
    if (sectionFilter) sectionFilter.addEventListener("change", filterAssignments);
    if (subjectFilter) subjectFilter.addEventListener("change", filterAssignments);

    updateRubric();
})();
