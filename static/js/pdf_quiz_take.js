(function () {
    var questions = Array.prototype.slice.call(document.querySelectorAll(".quiz-question"));
    var current = 0;
    var previous = document.getElementById("previousQuestion");
    var next = document.getElementById("nextQuestion");
    var counter = document.getElementById("questionCounter");
    var progress = document.getElementById("quizProgressBar");
    var navigation = document.querySelector(".quiz-navigation");
    if (navigation.dataset.navigation !== "true") {
        previous.hidden = true;
        next.hidden = true;
    }

    function show(index) {
        current = Math.max(0, Math.min(index, questions.length - 1));
        questions.forEach(function (question, questionIndex) { question.hidden = questionIndex !== current; });
        counter.textContent = "Question " + (current + 1);
        progress.style.width = ((current + 1) / questions.length * 100) + "%";
        previous.disabled = current === 0;
        next.hidden = current === questions.length - 1;
    }
    previous.addEventListener("click", function () { show(current - 1); });
    next.addEventListener("click", function () { show(current + 1); });
    show(0);

    var timer = document.getElementById("quizTimer");
    var limit = parseInt(timer.dataset.limit, 10);
    if (limit > 0) {
        var remaining = limit * 60;
        var interval = setInterval(function () {
            var minutes = Math.floor(remaining / 60);
            var seconds = remaining % 60;
            timer.textContent = minutes + ":" + (seconds < 10 ? "0" : "") + seconds;
            if (remaining <= 0) {
                clearInterval(interval);
                document.getElementById("pdfQuizTakeForm").submit();
            }
            remaining -= 1;
        }, 1000);
    }
})();
