(function () {
    var input = document.getElementById("pdfInput");
    var zone = document.getElementById("pdfUploadZone");
    var empty = document.getElementById("pdfUploadEmpty");
    var uploaded = document.getElementById("pdfUploaded");
    var form = document.getElementById("quizConfigForm");
    var chapters = [];
    var topics = [];
    var previewUrl = null;

    function formatSize(bytes) {
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    }

    function upload(file) {
        if (!file || file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
            alert("Please select a PDF file.");
            return;
        }
        var data = new FormData();
        data.append("pdf", file);
        fetch("/student/pdf-quiz/upload", { method: "POST", body: data })
            .then(function (response) { return response.json().then(function (body) { if (!response.ok) throw new Error(body.error || "Upload failed."); return body; }); })
            .then(function (body) {
                chapters = body.chapters || [];
                topics = body.topics || [];
                empty.hidden = true;
                uploaded.hidden = false;
                document.getElementById("pdfName").textContent = body.name;
                document.getElementById("pdfSize").textContent = formatSize(body.size);
                if (previewUrl) URL.revokeObjectURL(previewUrl);
                previewUrl = URL.createObjectURL(file);
                var preview = document.getElementById("pdfPreview");
                preview.innerHTML = '<iframe title="PDF preview" src="' + previewUrl + '#toolbar=0"></iframe>';
            })
            .catch(function (error) { alert(error.message); });
    }

    document.getElementById("browsePdf").addEventListener("click", function () { input.click(); });
    document.getElementById("replacePdf").addEventListener("click", function () { input.click(); });
    input.addEventListener("change", function () { upload(input.files[0]); });
    ["dragenter", "dragover"].forEach(function (eventName) {
        zone.addEventListener(eventName, function (event) { event.preventDefault(); zone.classList.add("dragging"); });
    });
    ["dragleave", "drop"].forEach(function (eventName) {
        zone.addEventListener(eventName, function (event) { event.preventDefault(); zone.classList.remove("dragging"); });
    });
    zone.addEventListener("drop", function (event) { upload(event.dataTransfer.files[0]); });
    document.getElementById("removePdf").addEventListener("click", function () {
        fetch("/student/pdf-quiz/remove", { method: "POST" }).then(function () {
            empty.hidden = false;
            uploaded.hidden = true;
            chapters = [];
            topics = [];
            renderContentItems();
        });
    });

    var count = document.getElementById("questionCount");
    var custom = document.getElementById("customCount");
    count.addEventListener("change", function () {
        custom.hidden = count.value !== "custom";
        if (count.value === "custom") custom.focus();
    });

    function renderContentItems() {
        var selection = document.querySelector('input[name="content_selection"]:checked').value;
        var container = document.getElementById("contentItems");
        var items = selection === "Specific Chapters" ? chapters : (selection === "Specific Topics" ? topics : []);
        container.innerHTML = "";
        container.hidden = !items.length;
        items.forEach(function (item) {
            var label = document.createElement("label");
            var checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.name = "content_items";
            checkbox.value = item;
            label.appendChild(checkbox);
            label.appendChild(document.createTextNode(" " + item));
            container.appendChild(label);
        });
    }
    document.querySelectorAll('input[name="content_selection"]').forEach(function (radio) {
        radio.addEventListener("change", renderContentItems);
    });

    form.addEventListener("submit", function (event) {
        event.preventDefault();
        var error = document.getElementById("quizConfigError");
        var types = form.querySelectorAll('input[name="question_types"]:checked');
        if (count.value === "custom") {
            var countInput = document.querySelector('input[name="question_count"]');
            countInput.disabled = true;
        }
        var countValue = count.value === "custom" ? custom.value : count.value;
        if (!countValue || !form.elements.difficulty.value || !types.length || !form.elements.time_limit.value) {
            error.textContent = "PDF, question count, difficulty, question type and quiz time are required.";
            error.hidden = false;
            return;
        }
        var data = new FormData(form);
        data.set("question_count", countValue);
        var submit = form.querySelector(".generate-quiz-button");
        submit.disabled = true;
        submit.textContent = "Generating quiz...";
        fetch("/student/pdf-quiz/generate", { method: "POST", body: data })
            .then(function (response) { return response.json().then(function (body) { if (!response.ok) throw new Error(body.error || "Generation failed."); return body; }); })
            .then(function (body) { window.location.href = body.quiz_url; })
            .catch(function (generationError) {
                error.textContent = generationError.message;
                error.hidden = false;
                submit.disabled = false;
                submit.textContent = "✨ Generate AI Quiz";
            });
    });
})();
