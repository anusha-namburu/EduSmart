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
  function syncChartTheme(theme) {
    if (typeof Chart === "undefined") return;
    Chart.defaults.color = theme === "dark" ? "#cbd5e1" : "#475569";
    Chart.defaults.borderColor = theme === "dark" ? "rgba(148,163,184,0.16)" : "rgba(15,23,42,0.08)";
  }
  updateThemeIcon(savedTheme);
  syncChartTheme(savedTheme);

  document.addEventListener("click", (e) => {
    const toggleBtn = e.target.closest("[data-theme-toggle]");
    if (!toggleBtn) return;
    const current = htmlEl.getAttribute("data-theme") || "light";
    const next = current === "dark" ? "light" : "dark";
    htmlEl.setAttribute("data-theme", next);
    localStorage.setItem("edusmart-theme", next);
    updateThemeIcon(next);
    syncChartTheme(next);
  });

  // Helper to get CSRF token from meta tag
  window.getCsrfToken = function () {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  };
})();
