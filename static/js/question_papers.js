(function () {
    "use strict";
    var form = document.getElementById("questionPaperForm");
    var subjectSelect = document.getElementById("questionSubject");
    var subjectName = document.getElementById("subjectName");
    var courseCode = document.getElementById("courseCode");
    var rows = document.getElementById("distributionRows");
    var totalLabel = document.getElementById("distributionTotal");
    var warning = document.getElementById("distributionWarning");
    var createButton = document.querySelector(".generate-paper");
    var previewEmpty = document.getElementById("paperPreviewEmpty");
    var previewContent = document.getElementById("paperPreviewContent");
    var actions = document.getElementById("paperActions");
    var quality = document.getElementById("qualityAnalysis");
    var summary = document.getElementById("generationSummary");
    var balance = document.getElementById("balanceAnalysis");
    var generatedPaper = null;
    var lightPreviewRequested = false;

    var previewModeToggle = document.getElementById("togglePreviewMode");
    if (previewModeToggle) {
        previewModeToggle.addEventListener("click", function () {
            lightPreviewRequested = !lightPreviewRequested;
            var examPreview = previewContent ? previewContent.querySelector(".exam-paper-preview") : null;
            if (examPreview) examPreview.classList.toggle("light-preview", lightPreviewRequested);
            previewModeToggle.setAttribute("aria-pressed", lightPreviewRequested ? "true" : "false");
            previewModeToggle.textContent = lightPreviewRequested ? "Use dark paper preview" : "Use light paper preview";
        });
    }

    if (subjectSelect) {
        subjectSelect.addEventListener("change", function () {
            var option = subjectSelect.options[subjectSelect.selectedIndex];
            if (option && option.value) {
                subjectName.value = option.dataset.name || "";
                courseCode.value = option.dataset.code || "";
            }
        });
    }

    function distributionTotal() {
        var total = 0;
        document.querySelectorAll(".distribution-row").forEach(function (row) {
            var count = Number(row.querySelector("[name='section_count']").value) || 0;
            var marks = Number(row.querySelector("[name='section_marks']").value) || 0;
            total += count * marks;
        });
        if (totalLabel) totalLabel.textContent = "Calculated total: " + total;
        var selectedMarks = Number(form.elements.custom_marks.value || form.elements.total_marks.value) || 0;
        if (warning) {
            warning.textContent = total === selectedMarks ? "Marks distribution matches selected total." : "Marks distribution must total " + selectedMarks + ".";
        }
        if (createButton) createButton.disabled = total !== selectedMarks;
    }

    if (rows) {
        rows.addEventListener("input", distributionTotal);
        rows.addEventListener("click", function (event) {
            if (event.target.classList.contains("remove-distribution")) {
                event.target.closest(".distribution-row").remove();
                distributionTotal();
            }
        });
    }
    var addDistribution = document.getElementById("addDistribution");
    if (addDistribution) {
        addDistribution.addEventListener("click", function () {
            var row = document.createElement("div");
            row.className = "distribution-row";
            row.innerHTML = '<input name="section_name" value="Section"><input type="number" name="section_count" value="1" min="1"><input type="number" name="section_marks" value="1" min="1"><button type="button" class="remove-distribution">Remove</button>';
            rows.appendChild(row);
            distributionTotal();
        });
    }

    function renderPaper(paper) {
        if (!paper || !previewContent) return;
        previewEmpty.hidden = true;
        previewContent.hidden = false;
        var html = '<div class="exam-paper-preview"><div class="exam-header"><h2>' + (paper.institution || "CampusMind ECAP") + '</h2><p>' + (paper.department || "") + '</p><h3>' + (paper.subject_name || "") + ' (' + (paper.course_code || "") + ')</h3><div><span>' + (paper.exam_type || "") + '</span><span>Duration: ' + (paper.duration || "") + '</span><span>Maximum marks: ' + (paper.total_marks || "") + '</span></div></div><p class="exam-instructions"><b>Instructions:</b> ' + (paper.instructions || "") + '</p>';
        (paper.sections || []).forEach(function (section) {
            html += '<section><h4>' + (section.name || "Section") + '</h4><ol>';
            (section.questions || []).forEach(function (question) {
                html += '<li><div><p>' + (question.text || "") + '</p><small>' + (question.unit || "") + ' · ' + (question.type || "") + ' · Bloom: ' + (question.bloom_level || "") + '</small></div><b>(' + (question.marks || "") + ' marks)</b></li>';
            });
            html += '</ol></section>';
        });
        html += '</div>';
        previewContent.innerHTML = html;
        var examPreview = previewContent.querySelector(".exam-paper-preview");
        if (examPreview) examPreview.classList.toggle("light-preview", lightPreviewRequested);
        if (actions) actions.hidden = false;
        var questionCount = (paper.sections || []).reduce(function (total, section) { return total + (section.questions || []).length; }, 0);
        if (quality) quality.innerHTML = '<p><b>Question count:</b> ' + questionCount + '</p><p><b>Total marks:</b> ' + (paper.total_marks || "") + '</p>';
        if (summary) summary.innerHTML = '<p><b>Generated questions:</b> ' + questionCount + '</p><p><b>Units:</b> ' + (document.querySelectorAll("[name='units']:checked").length + " selected") + '</p><p><b>Question types:</b> ' + ([].concat(document.querySelectorAll("[name='question_types']:checked")).map(function (input) { return input.value; }).join(", ") || "Not selected") + '</p>';
        if (balance) balance.innerHTML = '<p>Review unit coverage, marks distribution and Bloom-level balance before saving.</p>';
    }

    function paperText(paper) {
        var text = (paper.institution || "CampusMind ECAP") + "\n";
        text += (paper.subject_name || "") + " (" + (paper.course_code || "") + ")\n";
        text += (paper.exam_type || "") + " · " + (paper.duration || "") + " · " + (paper.total_marks || "") + " marks\n\n";
        text += "Instructions: " + (paper.instructions || "") + "\n\n";
        (paper.sections || []).forEach(function (section) {
            text += (section.name || "Section") + "\n";
            (section.questions || []).forEach(function (question, index) {
                text += (index + 1) + ". " + (question.text || "") + " (" + (question.marks || "") + " marks)\n";
            });
            text += "\n";
        });
        return text;
    }

    function downloadText(filename, text, type) {
        var blob = new Blob([text], {type:type || "text/plain"});
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    }

    var regenerate = document.getElementById("regeneratePaper");
    if (regenerate) regenerate.addEventListener("click", function () { if (form) form.requestSubmit(); });
    var editQuestions = document.getElementById("editQuestions");
    if (editQuestions) editQuestions.addEventListener("click", function () {
        if (!generatedPaper) return;
        var text = prompt("Edit generated questions (one question per line):", (generatedPaper.sections || []).flatMap(function (section) { return (section.questions || []).map(function (question) { return question.text || ""; }); }).join("\n"));
        if (text === null) return;
        var lines = text.split("\n").filter(function (line) { return line.trim(); });
        if (generatedPaper.sections && generatedPaper.sections[0]) {
            generatedPaper.sections[0].questions = lines.map(function (line, index) {
                return {number:index + 1, text:line, marks:generatedPaper.sections[0].questions[index] ? generatedPaper.sections[0].questions[index].marks : 1};
            });
            renderPaper(generatedPaper);
        }
    });
    var answerKey = document.getElementById("generateAnswerKey");
    if (answerKey) answerKey.addEventListener("click", function () {
        if (!generatedPaper) return;
        var answerKeyText = "ANSWER KEY\n\n";
        (generatedPaper.sections || []).forEach(function (section) {
            (section.questions || []).forEach(function (question, index) {
                answerKeyText += (index + 1) + ". Suggested answer: Provide a concise, subject-appropriate answer to: " + (question.text || "") + "\n";
            });
        });
        downloadText("answer-key.txt", answerKeyText, "text/plain");
    });
    var downloadPdf = document.getElementById("downloadPdf");
    if (downloadPdf) downloadPdf.addEventListener("click", function () {
        if (!generatedPaper) return;
        if (downloadPdf.getAttribute("href") && downloadPdf.getAttribute("href").indexOf("/pdf") !== -1) return;
        window.print();
    });
    var downloadDocx = document.getElementById("downloadDocx");
    if (downloadDocx) downloadDocx.addEventListener("click", function () {
        if (!generatedPaper) return;
        if (downloadDocx.getAttribute("href") && downloadDocx.getAttribute("href").indexOf("/docx") !== -1) return;
        downloadText("question-paper.doc", paperText(generatedPaper), "application/msword");
    });
    var printPaper = document.getElementById("printPaper");
    if (printPaper) printPaper.addEventListener("click", function () { window.print(); });
    var savePaper = document.getElementById("savePaper");
    if (savePaper) savePaper.addEventListener("click", function () {
        if (!generatedPaper) return;
        var status = document.getElementById("paperGenerateStatus");
        if (status) status.textContent = "Paper is saved automatically after generation.";
    });

    if (form) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            var selectedMarks = Number(form.elements.custom_marks.value || form.elements.total_marks.value) || 0;
            var calculated = 0;
            document.querySelectorAll(".distribution-row").forEach(function (row) {
                calculated += (Number(row.querySelector("[name='section_count']").value) || 0) * (Number(row.querySelector("[name='section_marks']").value) || 0);
            });
            if (calculated !== selectedMarks) {
                if (warning) warning.textContent = "Marks distribution must total " + selectedMarks + ".";
                return;
            }
            var status = document.getElementById("paperGenerateStatus");
            if (status) status.textContent = "Generating question paper...";
            var formData = new FormData(form);
            fetch("/faculty/question-papers/generate", {method:"POST", body:formData})
                .then(function (response) {
                    if (!response.ok) return response.json().then(function (body) { throw new Error(body.error || "Generation failed"); });
                    return response.json();
                })
                .then(function (data) {
                    generatedPaper = data.paper;
                    if (status) status.textContent = "Generated using " + data.source + ".";
                    var pdfLink = document.getElementById("downloadPdf");
                    var docxLink = document.getElementById("downloadDocx");
                    if (pdfLink && data.paper_id) pdfLink.setAttribute("href", "/faculty/question-papers/" + data.paper_id + "/pdf");
                    if (docxLink && data.paper_id) docxLink.setAttribute("href", "/faculty/question-papers/" + data.paper_id + "/docx");
                    renderPaper(data.paper);
                })
                .catch(function (error) {
                    if (status) status.textContent = error.message;
                });
        });
    }

    distributionTotal();
})();
