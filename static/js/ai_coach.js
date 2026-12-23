(function () {
    "use strict";

    var page = document.querySelector(".ai-coach-page");
    var form = document.getElementById("coachForm");
    var input = document.getElementById("coachInput");
    var messages = document.getElementById("coachMessages");
    var typing = document.getElementById("typingIndicator");
    var sendButton = form ? form.querySelector('button[type="submit"]') : null;

    function escapeHtml(value) {
        return value.replace(/[&<>"']/g, function (character) {
            return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[character];
        });
    }

    function renderMarkdown(element) {
        var text = element.textContent || "";
        if (window.marked && window.DOMPurify) {
            element.innerHTML = window.DOMPurify.sanitize(window.marked.parse(text));
        } else {
            element.innerHTML = escapeHtml(text).replace(/\n/g, "<br>");
        }
        if (window.hljs) window.hljs.highlightAll();
    }

    document.querySelectorAll(".message-content").forEach(renderMarkdown);

    function scrollMessages() {
        if (messages) messages.scrollTop = messages.scrollHeight;
    }

    function appendMessage(role, text, source) {
        var article = document.createElement("article");
        article.className = "coach-message " + role;
        var avatar = document.createElement("div");
        avatar.className = "message-avatar";
        avatar.textContent = role === "user" ? "You" : "AI";
        var bubble = document.createElement("div");
        bubble.className = "message-bubble";
        var content = document.createElement("div");
        content.className = "message-content";
        content.textContent = text;
        renderMarkdown(content);
        var meta = document.createElement("small");
        meta.textContent = source || "";
        bubble.appendChild(content);
        bubble.appendChild(meta);
        article.appendChild(avatar);
        article.appendChild(bubble);
        if (typing) messages.insertBefore(article, typing);
        scrollMessages();
    }

    document.querySelectorAll("[data-prompt]").forEach(function (button) {
        button.addEventListener("click", function () {
            if (input) {
                input.value = button.dataset.prompt;
                input.focus();
            }
        });
    });

    if (form && page && page.dataset.conversationId && input) {
        form.addEventListener("submit", function (event) {
            event.preventDefault();
            var message = input.value.trim();
            if (!message) return;
            appendMessage("user", message, "student");
            input.value = "";
            if (sendButton) sendButton.disabled = true;
            if (typing) typing.hidden = false;
            fetch(form.action, {
                method: "POST",
                headers: {"X-Requested-With": "XMLHttpRequest"},
                body: new URLSearchParams({message: message})
            })
                .then(function (response) {
                    if (!response.ok) throw new Error("Request failed");
                    return response.json();
                })
                .then(function (data) {
                    if (typing) typing.hidden = true;
                    appendMessage("assistant", data.reply, data.source);
                })
                .catch(function () {
                    if (typing) typing.hidden = true;
                    appendMessage("assistant", "The coach could not respond right now. Please try again.", "error");
                })
                .finally(function () {
                    if (sendButton) sendButton.disabled = false;
                });
        });
    }

    scrollMessages();
})();
