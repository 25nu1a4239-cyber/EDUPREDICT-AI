(function () {
    var toggle = document.getElementById("togglePassword");
    var password = document.getElementById("password");
    if (toggle && password) {
        toggle.addEventListener("click", function () {
            var visible = password.type === "text";
            password.type = visible ? "password" : "text";
            toggle.textContent = visible ? "Show" : "Hide";
        });
    }
    var form = document.getElementById("loginForm");
    var error = document.getElementById("loginError");
    if (form) {
        form.addEventListener("submit", function (event) {
            var loginId = form.elements.login_id.value.trim();
            var pass = password ? password.value : "";
            if (!loginId || !pass) {
                event.preventDefault();
                if (error) error.textContent = "Login ID and password are required.";
            }
        });
    }
})();
