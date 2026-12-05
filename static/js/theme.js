(function () {
    var storageKey = "barangaycare-theme";
    var root = document.documentElement;
    var systemPreference = window.matchMedia
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;

    function readSavedTheme() {
        try {
            var savedTheme = localStorage.getItem(storageKey);
            return savedTheme === "light" || savedTheme === "dark" ? savedTheme : null;
        } catch (error) {
            return null;
        }
    }

    function getSystemTheme() {
        return systemPreference && systemPreference.matches ? "dark" : "light";
    }

    function updateToggle(theme) {
        var button = document.querySelector("[data-theme-toggle]");
        if (!button) return;

        var isDark = theme === "dark";
        var icon = button.querySelector(".theme-toggle-icon");
        var label = button.querySelector(".theme-toggle-label");

        if (icon) icon.textContent = isDark ? "☀" : "☾";
        if (label) label.textContent = isDark ? "Light theme" : "Dark theme";

        button.setAttribute("aria-label", "Switch to " + (isDark ? "light" : "dark") + " theme");
        button.setAttribute("aria-pressed", String(isDark));
    }

    function applyTheme(theme) {
        root.setAttribute("data-theme", theme);
        updateToggle(theme);
    }

    function initializeThemeToggle() {
        var savedTheme = readSavedTheme();
        applyTheme(savedTheme || getSystemTheme());

        var button = document.querySelector("[data-theme-toggle]");
        if (button) {
            button.addEventListener("click", function () {
                var nextTheme = root.getAttribute("data-theme") === "dark" ? "light" : "dark";

                try {
                    localStorage.setItem(storageKey, nextTheme);
                } catch (error) {
                    // The theme still changes for this page when storage is unavailable.
                }

                applyTheme(nextTheme);
            });
        }

        if (systemPreference) {
            var followSystemPreference = function (event) {
                if (!readSavedTheme()) {
                    applyTheme(event.matches ? "dark" : "light");
                }
            };

            if (systemPreference.addEventListener) {
                systemPreference.addEventListener("change", followSystemPreference);
            } else if (systemPreference.addListener) {
                systemPreference.addListener(followSystemPreference);
            }
        }
    }

    document.addEventListener("DOMContentLoaded", initializeThemeToggle);
})();
