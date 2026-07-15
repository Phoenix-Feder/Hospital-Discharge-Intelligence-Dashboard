// Hospital Discharge Process Analytics Dashboard — client-side behavior

(function () {
  "use strict";

  // ---- Dark / light theme toggle -----------------------------------
  const THEME_KEY = "hdpad_theme"; // in-memory only (no localStorage per policy elsewhere,
                                    // but this artifact is a Flask app served to the browser,
                                    // so a plain cookie-free in-memory toggle is used instead).
  let currentTheme = "light";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    currentTheme = theme;
    const btn = document.getElementById("themeToggle");
    if (btn) btn.textContent = theme === "dark" ? "☀" : "☾";
  }

  document.addEventListener("DOMContentLoaded", function () {
    applyTheme("light");
    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.addEventListener("click", function () {
        applyTheme(currentTheme === "light" ? "dark" : "light");
      });
    }

    // ---- Auto-submit filter bar on change ---------------------------
    const filterForm = document.getElementById("filterForm");
    if (filterForm) {
      filterForm.querySelectorAll("select").forEach((el) => {
        el.addEventListener("change", () => filterForm.submit());
      });
    }

    // ---- Patient detail modal (outliers page) -----------------------
    document.querySelectorAll("[data-patient-row]").forEach((el) => {
      el.addEventListener("click", function () {
        const rowIndex = this.getAttribute("data-patient-row");
        fetch(`/api/patient/${rowIndex}`)
          .then((res) => res.json())
          .then((data) => showPatientModal(data))
          .catch(() => {});
      });
    });
  });

  function showPatientModal(data) {
    let modal = document.getElementById("patientModal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "patientModal";
      modal.style.cssText =
        "position:fixed;inset:0;background:rgba(14,34,38,.55);display:flex;" +
        "align-items:center;justify-content:center;z-index:1000;";
      document.body.appendChild(modal);
      modal.addEventListener("click", function (e) {
        if (e.target === modal) modal.remove();
      });
    }

    if (data.error) {
      modal.innerHTML = `<div class="card" style="max-width:420px;">Patient detail not available.</div>`;
      return;
    }

    const stagesHtml = (data.stages || [])
      .map(
        (s) =>
          `<tr><td>${s.stage}</td><td class="mono">${s.timestamp}</td></tr>`
      )
      .join("");

    const dimsHtml = Object.entries(data.dimensions || {})
      .map(([k, v]) => `<span class="badge-dim" style="margin:2px;">${k}: ${v}</span>`)
      .join(" ");

    modal.innerHTML = `
      <div class="card" style="max-width:560px;width:92%;max-height:80vh;overflow-y:auto;">
        <div class="card-header-row">
          <h3 style="margin:0;">Patient Case Detail</h3>
          <button class="btn btn-sm" onclick="document.getElementById('patientModal').remove()">Close</button>
        </div>
        <div style="margin-bottom:12px;">${dimsHtml}</div>
        <table class="data-table">
          <thead><tr><th>Stage</th><th>Timestamp</th></tr></thead>
          <tbody>${stagesHtml}</tbody>
        </table>
      </div>`;
  }

  window.renderPlotlyChart = function (elementId, chartJson) {
    if (!chartJson) return;
    const parsed = typeof chartJson === "string" ? JSON.parse(chartJson) : chartJson;
    Plotly.newPlot(elementId, parsed.data, parsed.layout, { responsive: true, displaylogo: false });
  };
})();
