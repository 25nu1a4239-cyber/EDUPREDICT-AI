(function () {
    var toggle = document.querySelector(".ep-menu-toggle");
    var nav = document.getElementById("epPrimaryNav");
    if (toggle && nav) {
        toggle.addEventListener("click", function () {
            var open = nav.classList.toggle("open");
            toggle.setAttribute("aria-expanded", String(open));
        });
    }

    var profileButton = document.getElementById("profileMenuButton");
    var profileDropdown = document.getElementById("profileDropdown");

    function closeProfileMenu() {
        if (!profileDropdown || !profileButton) return;
        profileDropdown.hidden = true;
        profileButton.setAttribute("aria-expanded", "false");
        profileDropdown.classList.remove("open");
    }

    if (profileButton && profileDropdown) {
        profileButton.addEventListener("click", function (event) {
            event.stopPropagation();
            var willOpen = profileDropdown.hidden;
            profileDropdown.hidden = !willOpen;
            profileDropdown.classList.toggle("open", willOpen);
            profileButton.setAttribute("aria-expanded", String(willOpen));
        });
        profileDropdown.addEventListener("click", function (event) {
            event.stopPropagation();
        });
        document.addEventListener("click", closeProfileMenu);
    }

    var logoutDialog = document.getElementById("logoutConfirmation");
    var openLogout = document.getElementById("openLogoutDialog");
    var cancelLogout = document.getElementById("cancelLogout");
    if (openLogout && logoutDialog) {
        openLogout.addEventListener("click", function () {
            closeProfileMenu();
            if (typeof logoutDialog.showModal === "function") logoutDialog.showModal();
            else logoutDialog.setAttribute("open", "");
        });
    }
    if (cancelLogout && logoutDialog) {
        cancelLogout.addEventListener("click", function () {
            if (typeof logoutDialog.close === "function") logoutDialog.close();
            else logoutDialog.removeAttribute("open");
        });
    }

    function applyTheme(theme) {
        document.body.classList.toggle("theme-midnight", theme === "midnight");
        try { localStorage.setItem("campusmind-theme", theme); } catch (error) {}
    }

    var savedTheme = "vibrant";
    try { savedTheme = localStorage.getItem("campusmind-theme") || "vibrant"; } catch (error) {}
    applyTheme(savedTheme);

    function changeTheme() {
        var nextTheme = document.body.classList.contains("theme-midnight") ? "vibrant" : "midnight";
        applyTheme(nextTheme);
    }

    var themeButtons = [document.getElementById("changeThemeMenu"), document.getElementById("changeThemeAction")];
    themeButtons.forEach(function (button) {
        if (button) button.addEventListener("click", changeTheme);
    });
})();
