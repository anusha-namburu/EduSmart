(function () {
  "use strict";

  // Theme initialization & toggle
  const htmlEl = document.documentElement;
  const savedTheme = localStorage.getItem("edusmart-theme") || "light";
  htmlEl.setAttribute("data-theme", savedTheme);

  function updateThemeIcon(theme) {
    document.querySelectorAll("[data-theme-icon]").forEach((icon) => {
      icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    });
  }
  updateThemeIcon(savedTheme);

  document.addEventListener("click", (e) => {
    const toggleBtn = e.target.closest("[data-theme-toggle]");
    if (!toggleBtn) return;
    const current = htmlEl.getAttribute("data-theme") || "light";
    const next = current === "dark" ? "light" : "dark";
    htmlEl.setAttribute("data-theme", next);
    localStorage.setItem("edusmart-theme", next);
    updateThemeIcon(next);
  });

  // Helper to get CSRF token from meta tag
  window.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };
})();
