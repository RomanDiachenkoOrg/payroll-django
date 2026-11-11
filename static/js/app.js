/* Small helpers shared by the server-rendered pages. */
(function () {
  "use strict";

  // Forms/buttons with data-confirm="..." ask before submitting.
  document.addEventListener("submit", function (event) {
    var form = event.target;
    var message = form.getAttribute("data-confirm");
    if (message && !window.confirm(message)) {
      event.preventDefault();
    }
  });

  // Weekly timesheet: keep the total in sync with the day inputs.
  function updateTimesheetTotal() {
    var inputs = document.querySelectorAll("input.day-hours");
    if (!inputs.length) return;
    var total = 0;
    inputs.forEach(function (input) {
      var v = parseFloat(input.value);
      if (!isNaN(v)) total += v;
    });
    var regular = Math.min(total, 40);
    var overtime = Math.max(total - 40, 0);
    var out = document.getElementById("timesheet-total");
    if (out) {
      out.textContent = total.toFixed(2) + " h (regular " + regular.toFixed(2) + ", overtime " + overtime.toFixed(2) + ")";
    }
  }
  document.addEventListener("input", function (e) {
    if (e.target.classList && e.target.classList.contains("day-hours")) updateTimesheetTotal();
  });
  document.addEventListener("DOMContentLoaded", updateTimesheetTotal);

  // Employee form: show the pay field that matches the pay type.
  function syncPayFields() {
    var payType = document.getElementById("id_pay_type");
    if (!payType) return;
    var salary = document.getElementById("id_annual_salary");
    var rate = document.getElementById("id_hourly_rate");
    if (!salary || !rate) return;
    var hourly = payType.value === "HOURLY";
    salary.closest(".mb-3").classList.toggle("d-none", hourly);
    rate.closest(".mb-3").classList.toggle("d-none", !hourly);
  }
  document.addEventListener("change", function (e) {
    if (e.target.id === "id_pay_type") syncPayFields();
  });
  document.addEventListener("DOMContentLoaded", syncPayFields);

  // Bar chart helper (Chart.js is loaded only on pages that need it).
  window.renderBarChart = function (canvasId, labelsId, valuesId, label) {
    var canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined") return;
    var labels = JSON.parse(document.getElementById(labelsId).textContent);
    var values = JSON.parse(document.getElementById(valuesId).textContent);
    new Chart(canvas, {
      type: "bar",
      data: { labels: labels, datasets: [{ label: label, data: values, backgroundColor: "rgba(13,110,253,.6)" }] },
      options: {
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { callback: function (v) { return "$" + v.toLocaleString(); } } } }
      }
    });
  };
})();
