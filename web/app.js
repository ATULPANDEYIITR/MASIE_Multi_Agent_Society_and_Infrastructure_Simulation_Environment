"use strict";

const $ = (selector) => document.querySelector(selector);
const state = { currentRunId: null, currentRecord: null, pollTimer: null, summary: null };
const historyState = { offset: 0, limit: 25, total: 0, searchTimer: null };

const scenarioDescriptions = {
  baseline: "A balanced regional system with essential services and moderate capacity constraints.",
  growth: "Population and service demand increase by 18% while infrastructure capacity remains unchanged.",
  stress: "Compound electricity and water disruption, temporary demand surge, and stochastic asset failures.",
  recovery: "A mobility outage followed by resilient asset recovery and service restoration."
};

const metricLabels = {
  service_level: "Overall service",
  average_wellbeing: "Community wellbeing",
  average_trust: "Social trust",
  electricity_level: "Electricity",
  water_level: "Water",
  mobility_level: "Mobility",
  healthcare_level: "Healthcare"
};

function showAlert(message, kind = "error") {
  const alert = $("#global-alert");
  alert.textContent = message;
  alert.className = "alert " + (kind === "success" ? "alert-success" : "alert-error");
  alert.hidden = false;
}

function clearAlert() {
  $("#global-alert").hidden = true;
  $("#global-alert").textContent = "";
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    cache: "no-store",
    ...options,
    headers: { ...(options.headers || {}) }
  });
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok) {
    throw new Error(body && body.error ? body.error : "Request failed (" + response.status + ").");
  }
  return body;
}

function statusClass(status) {
  return ({
    queued: "status-queued",
    running: "status-running",
    completed: "status-completed",
    failed: "status-failed",
    cancelled: "status-failed"
  })[status] || "status-idle";
}

function statusLabel(status) {
  return (status || "ready").toUpperCase();
}

function percent(value) {
  return Number.isFinite(value) ? (value * 100).toFixed(1) + "%" : "—";
}

function dateLabel(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

function setStatus(status) {
  const pill = $("#run-status");
  pill.className = "status-pill " + statusClass(status);
  pill.textContent = statusLabel(status);
  const cancelButton = $("#cancel-run-button");
  if (cancelButton) cancelButton.hidden = !["queued", "running"].includes(status);
}

function renderSummary(record) {
  const summary = record.summary;
  if (!summary || !Array.isArray(summary.metrics)) return;
  state.summary = summary;
  state.currentRecord = record;

  $("#empty-state").hidden = true;
  $("#run-details").hidden = false;
  $("#detail-scenario").textContent = summary.scenario;
  $("#detail-policy").textContent = summary.policy;
  $("#detail-replications").textContent = String(summary.replications);
  $("#detail-tick").textContent = String(summary.final_tick);
  $("#run-id-label").textContent = "RUN " + record.id;
  renderRunMetadata(record);

  const preferred = summary.policy === "all" ? "none" : summary.policy;
  const policies = [...new Set(summary.metrics.map(row => row.policy))];
  const chartSelect = $("#chart-policy");
  chartSelect.replaceChildren();
  policies.forEach(policy => {
    const option = document.createElement("option");
    option.value = policy;
    option.textContent = policy;
    chartSelect.append(option);
  });
  chartSelect.value = policies.includes(preferred) ? preferred : policies[0];

  renderPolicySummary(chartSelect.value);
  $("#csv-download").href = "/api/runs/" + encodeURIComponent(record.id) + "/csv";
  $("#csv-download").hidden = false;
  $("#bundle-download").href = "/api/runs/" + encodeURIComponent(record.id) + "/bundle";
  $("#bundle-download").hidden = false;
  $("#report-download").href = "/api/runs/" + encodeURIComponent(record.id) + "/report";
  $("#report-download").hidden = false;
}

function renderPolicySummary(policy) {
  const rows = (state.summary?.metrics || []).filter(row => row.policy === policy);
  const byMetric = Object.fromEntries(rows.map(row => [row.metric, row]));
  $("#metric-service").textContent = percent(byMetric.service_level?.mean);
  $("#metric-wellbeing").textContent = percent(byMetric.average_wellbeing?.mean);
  $("#metric-trust").textContent = percent(byMetric.average_trust?.mean);

  const body = $("#summary-table");
  body.replaceChildren();
  Object.entries(metricLabels).forEach(([metric, label]) => {
    const row = byMetric[metric];
    if (!row) return;
    const tr = document.createElement("tr");
    [label, percent(row.mean), percent(row.sample_sd), percent(row.p05), percent(row.p95), percent(row.delta_vs_none_mean), String(row.paired_comparisons ?? 0)]
      .forEach(value => {
        const cell = document.createElement("td");
        cell.textContent = value;
        tr.append(cell);
      });
    body.append(tr);
  });
  drawChart(byMetric);
}

function drawChart(byMetric) {
  const canvas = $("#metrics-chart");
  const context = canvas.getContext("2d");
  const width = canvas.clientWidth || 760;
  const height = 300;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  context.scale(scale, scale);
  context.clearRect(0, 0, width, height);

  const keys = Object.keys(metricLabels);
  const values = keys.map(key => Math.max(0, Math.min(1, byMetric[key]?.mean ?? 0)));
  const left = 34, right = 14, top = 18, bottom = 74;
  const chartHeight = height - top - bottom;
  const chartWidth = width - left - right;
  context.font = "11px system-ui, sans-serif";
  context.textAlign = "right";
  context.fillStyle = "#8490a4";
  [0, 0.25, 0.5, 0.75, 1].forEach(mark => {
    const y = top + chartHeight * (1 - mark);
    context.strokeStyle = "rgba(148,163,184,.16)";
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(width - right, y);
    context.stroke();
    context.fillText(Math.round(mark * 100) + "%", left - 8, y + 4);
  });

  const slot = chartWidth / keys.length;
  const barWidth = Math.min(42, slot * 0.52);
  keys.forEach((key, index) => {
    const value = values[index];
    const barHeight = chartHeight * value;
    const x = left + slot * index + (slot - barWidth) / 2;
    const y = top + chartHeight - barHeight;
    context.fillStyle = index < 3 ? "#f05b57" : "#5f86ad";
    context.fillRect(x, y, barWidth, Math.max(2, barHeight));
    context.textAlign = "center";
    context.fillStyle = "#d8deea";
    context.fillText((value * 100).toFixed(0) + "%", x + barWidth / 2, Math.max(12, y - 8));
    context.fillStyle = "#9ca8bb";
    const label = metricLabels[key];
    const words = label.split(" ");
    if (words.length > 1 && label.length > 12) {
      context.fillText(words.slice(0, -1).join(" "), x + barWidth / 2, height - 42);
      context.fillText(words[words.length - 1], x + barWidth / 2, height - 26);
    } else {
      context.fillText(label, x + barWidth / 2, height - 30);
    }
  });
}

function renderRecord(record) {
  setStatus(record.status);
  if (record.status === "completed" && record.summary) {
    renderSummary(record);
    clearAlert();
  } else if (record.status === "failed" || record.status === "cancelled") {
    $("#empty-state").hidden = false;
    $("#run-details").hidden = true;
    showAlert(record.error || (record.status === "cancelled" ? "Experiment cancelled." : "The simulation failed."));
  }
}


function populateComparisonSelectors(runs) {
  const completed = runs.filter(record => record.status === "completed" && record.policy !== "all");
  for (const selectorId of ["#compare-reference", "#compare-candidate"]) {
    const select = $(selectorId);
    const previous = select.value;
    select.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Select a completed run";
    select.append(placeholder);
    completed.forEach(record => {
      const option = document.createElement("option");
      option.value = record.id;
      option.textContent = record.scenario + " · " + record.policy + " · " + record.id.slice(0, 8);
      select.append(option);
    });
    if (completed.some(record => record.id === previous)) select.value = previous;
  }
}

function renderRunMetadata(record) {
  $("#run-label").value = record.label || "";
  $("#run-tags").value = (record.tags || []).join(", ");
  $("#run-notes").value = record.notes || "";
  $("#run-pinned").checked = Boolean(record.pinned);
  const source = record.source_run_id ? " · RERUN OF " + record.source_run_id.slice(0, 8).toUpperCase() : "";
  $("#run-lineage").textContent = "RUN " + record.id.slice(0, 8).toUpperCase() + source;
  $("#rerun-run-button").disabled = record.status === "queued" || record.status === "running";
}

async function saveRunMetadata() {
  if (!state.currentRunId) return;
  const payload = {
    label: $("#run-label").value,
    tags: $("#run-tags").value.split(",").map(value => value.trim()).filter(Boolean),
    notes: $("#run-notes").value,
    pinned: $("#run-pinned").checked
  };
  try {
    const record = await api("/api/runs/" + encodeURIComponent(state.currentRunId) + "/metadata", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    state.currentRecord = record;
    renderRunMetadata(record);
    await loadHistory();
    showAlert("Run annotations saved to the local experiment catalog.", "success");
  } catch (error) {
    showAlert(error.message);
  }
}

async function rerunSelectedExperiment() {
  if (!state.currentRunId) return;
  const sourceId = state.currentRunId;
  const button = $("#rerun-run-button");
  button.disabled = true;
  button.textContent = "Starting rerun…";
  try {
    const record = await api("/api/runs/" + encodeURIComponent(sourceId) + "/rerun", { method: "POST" });
    state.currentRunId = record.id;
    renderRecord(record);
    showAlert("A new run has been created with the source configuration and linked provenance.", "success");
    await loadHistory();
    await pollRun(record.id);
  } catch (error) {
    button.disabled = false;
    button.textContent = "↻ Rerun configuration";
    showAlert(error.message);
  }
}

function historyQuery() {
  const query = new URLSearchParams();
  query.set("limit", String(historyState.limit));
  query.set("offset", String(historyState.offset));
  for (const [field, selector] of [
    ["q", "#history-search"],
    ["scenario", "#history-scenario"],
    ["policy", "#history-policy"],
    ["status", "#history-status"]
  ]) {
    const value = $(selector).value.trim();
    if (value) query.set(field, value);
  }
  if ($("#history-pinned").checked) query.set("pinned", "1");
  return query.toString();
}

function updateHistoryPager(result) {
  const first = result.total === 0 ? 0 : result.offset + 1;
  const last = result.offset + result.runs.length;
  $("#history-page-label").textContent = "Showing " + first + "–" + last + " of " + result.total;
  $("#history-prev").disabled = result.offset === 0;
  $("#history-next").disabled = !result.has_more;
}

function changeHistoryPage(delta) {
  historyState.offset = Math.max(0, historyState.offset + delta * historyState.limit);
  loadHistory();
}

async function compareSelectedRuns() {
  const reference = $("#compare-reference").value;
  const candidate = $("#compare-candidate").value;
  if (!reference || !candidate) {
    showAlert("Choose two completed experiment runs.");
    return;
  }
  try {
    const result = await api("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run_ids: [reference, candidate] })
    });
    $("#comparison-meta").textContent =
      result.scenario + " · " + result.ticks + " ticks · " + result.replications +
      " matched replications · " + result.reference.policy + " → " + result.candidate.policy;
    const body = $("#comparison-body");
    body.replaceChildren();
    result.metrics.forEach(metric => {
      const row = document.createElement("tr");
      const interval = metric.delta_bootstrap_ci95 || [null, null];
      const values = [
        metricLabels[metric.metric] || metric.metric,
        percent(metric.reference_mean),
        percent(metric.candidate_mean),
        (metric.delta_mean >= 0 ? "+" : "") + percent(metric.delta_mean),
        percent(metric.delta_sample_sd),
        (interval[0] >= 0 ? "+" : "") + percent(interval[0]) + " to " + (interval[1] >= 0 ? "+" : "") + percent(interval[1]),
        (metric.delta_p05 >= 0 ? "+" : "") + percent(metric.delta_p05),
        (metric.delta_p95 >= 0 ? "+" : "") + percent(metric.delta_p95),
        String(metric.paired_comparisons)
      ];
      values.forEach(value => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      });
      body.append(row);
    });
    $("#comparison-result").hidden = false;
    clearAlert();
  } catch (error) {
    showAlert(error.message);
  }
}

async function loadHistory() {
  const body = $("#history-body");
  try {
    const result = await api("/api/runs?" + historyQuery());
    historyState.total = result.total;
    body.replaceChildren();
    updateHistoryPager(result);
    if (!result.runs.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 7;
      td.className = "table-empty";
      td.textContent = result.total === 0 && !$("#history-search").value
        ? "No experiments yet. Configure your first run above."
        : "No experiments match these history filters.";
      tr.append(td);
      body.append(tr);
      return;
    }

    const comparisonHistory = await api("/api/runs?limit=50&status=completed");
    populateComparisonSelectors(comparisonHistory.runs);
    result.runs.forEach(record => {
      const tr = document.createElement("tr");
      const runCell = document.createElement("td");
      const id = document.createElement("span");
      id.className = "small-run-id";
      id.textContent = (record.pinned ? "★ " : "") + record.id.slice(0, 8).toUpperCase();
      runCell.append(id);
      if (record.label) {
        const label = document.createElement("small");
        label.className = "history-label";
        label.textContent = record.label;
        runCell.append(label);
      }
      if (Array.isArray(record.tags) && record.tags.length) {
        const tags = document.createElement("small");
        tags.className = "history-tags";
        tags.textContent = record.tags.join(" · ");
        runCell.append(tags);
      }
      const scenario = document.createElement("td");
      scenario.textContent = record.scenario;
      const policy = document.createElement("td");
      policy.textContent = record.policy;
      const reps = document.createElement("td");
      reps.textContent = String(record.replications);
      const created = document.createElement("td");
      created.textContent = dateLabel(record.created_at);
      const status = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = "status-pill " + statusClass(record.status);
      badge.textContent = statusLabel(record.status);
      status.append(badge);
      const action = document.createElement("td");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "view-button";
      button.textContent = "View";
      button.addEventListener("click", () => selectRun(record.id));
      action.append(button);
      tr.append(runCell, scenario, policy, reps, created, status, action);
      body.append(tr);
    });
  } catch (error) {
    body.replaceChildren();
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "table-empty";
    td.textContent = "Experiment history could not be loaded: " + error.message;
    $("#history-page-label").textContent = "History unavailable";
    $("#history-prev").disabled = true;
    $("#history-next").disabled = true;
    tr.append(td);
    body.append(tr);
  }
}

async function selectRun(runId) {
  try {
    const record = await api("/api/runs/" + encodeURIComponent(runId));
    state.currentRunId = runId;
    renderRecord(record);
    if (record.status === "completed") renderSummary(record);
    if (record.status === "queued" || record.status === "running") pollRun(runId);
  } catch (error) {
    showAlert(error.message);
  }
}

async function pollRun(runId) {
  if (state.pollTimer) clearTimeout(state.pollTimer);
  try {
    const record = await api("/api/runs/" + encodeURIComponent(runId));
    if (state.currentRunId === runId) renderRecord(record);
    await loadHistory();
    const active = record.status === "queued" || record.status === "running";
    $("#run-button").disabled = active;
    $("#run-button").textContent = active ? "Experiment running…" : "▶ Run experiment";
    if (active) {
      state.pollTimer = setTimeout(() => pollRun(runId), 1500);
    } else {
      state.pollTimer = null;
    }
  } catch (error) {
    $("#run-button").disabled = false;
    showAlert(error.message);
  }
}

async function cancelCurrentRun() {
  if (!state.currentRunId) return;
  try {
    const record = await api("/api/runs/" + encodeURIComponent(state.currentRunId) + "/cancel", { method: "POST" });
    renderRecord(record);
    showAlert("Cancellation requested. The simulator process is being stopped.", "success");
    await pollRun(state.currentRunId);
  } catch (error) {
    showAlert(error.message);
  }
}

async function startExperiment(event) {
  event.preventDefault();
  clearAlert();
  const form = $("#experiment-form");
  if (!form.reportValidity()) return;
  const payload = {
    scenario: $("#scenario").value,
    policy: $("#policy").value,
    ticks: Number($("#ticks").value),
    replications: Number($("#replications").value),
    seed: Number($("#seed").value)
  };

  $("#run-button").disabled = true;
  $("#run-button").textContent = "Starting experiment…";
  try {
    const record = await api("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    state.currentRunId = record.id;
    setStatus(record.status);
    showAlert("Experiment accepted. The simulation is running locally.", "success");
    await loadHistory();
    await pollRun(record.id);
  } catch (error) {
    $("#run-button").disabled = false;
    $("#run-button").textContent = "▶ Run experiment";
    showAlert(error.message);
  }
}


const templateState = { items: [] };

async function refreshTemplates() {
  const result = await api("/api/templates");
  templateState.items = result.templates;
  const select = $("#template-select");
  const selected = select.value;
  select.replaceChildren();
  if (!templateState.items.length) {
    const empty = document.createElement("option");
    empty.value = "";
    empty.textContent = "No saved templates";
    select.append(empty);
    return;
  }
  templateState.items.forEach(item => {
    const option = document.createElement("option");
    option.value = item.id;
    option.textContent = item.name;
    select.append(option);
  });
  if (templateState.items.some(item => item.id === selected)) select.value = selected;
}

function currentConfiguration() {
  return {
    scenario: $("#scenario").value,
    policy: $("#policy").value,
    ticks: Number($("#ticks").value),
    replications: Number($("#replications").value),
    seed: Number($("#seed").value)
  };
}

function applyConfiguration(configuration) {
  $("#scenario").value = configuration.scenario;
  $("#policy").value = configuration.policy;
  $("#ticks").value = String(configuration.ticks);
  $("#replications").value = String(configuration.replications);
  $("#seed").value = String(configuration.seed);
  $("#scenario-description").textContent = scenarioDescriptions[configuration.scenario] || "";
}

async function saveCurrentTemplate() {
  const name = $("#template-name").value.trim();
  try {
    const item = await api("/api/templates", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, configuration: currentConfiguration() })
    });
    await refreshTemplates();
    $("#template-select").value = item.id;
    showAlert("Experiment template saved.", "success");
  } catch (error) {
    showAlert(error.message);
  }
}

function loadSelectedTemplate() {
  const selected = templateState.items.find(item => item.id === $("#template-select").value);
  if (!selected) {
    showAlert("Select a saved template first.");
    return;
  }
  applyConfiguration(selected.configuration);
  clearAlert();
}

async function deleteSelectedTemplate() {
  const selected = templateState.items.find(item => item.id === $("#template-select").value);
  if (!selected) {
    showAlert("Select a saved template first.");
    return;
  }
  try {
    await api("/api/templates/" + encodeURIComponent(selected.id), { method: "DELETE" });
    await refreshTemplates();
    showAlert("Experiment template deleted.", "success");
  } catch (error) {
    showAlert(error.message);
  }
}

async function initialize() {
  try {
    const meta = await api("/api/meta");
    $("#version-label").textContent = "v" + meta.version;
    $("#footer-version").textContent = "v" + meta.version;
    $("#ticks").max = String(meta.limits.ticks);
    $("#replications").max = String(meta.limits.replications);
  } catch (error) {
    showAlert("Application metadata could not be loaded: " + error.message);
  }
  $("#cancel-run-button").addEventListener("click", cancelCurrentRun);
  $("#save-template-button").addEventListener("click", saveCurrentTemplate);
  $("#load-template-button").addEventListener("click", loadSelectedTemplate);
  $("#delete-template-button").addEventListener("click", deleteSelectedTemplate);
  $("#scenario").addEventListener("change", () => {
    $("#scenario-description").textContent = scenarioDescriptions[$("#scenario").value] || "";
  });
  $("#experiment-form").addEventListener("submit", startExperiment);
  $("#refresh-history").addEventListener("click", loadHistory);
  $("#compare-button").addEventListener("click", compareSelectedRuns);
  $("#save-run-metadata-button").addEventListener("click", saveRunMetadata);
  $("#rerun-run-button").addEventListener("click", rerunSelectedExperiment);
  $("#history-prev").addEventListener("click", () => changeHistoryPage(-1));
  $("#history-next").addEventListener("click", () => changeHistoryPage(1));
  $("#history-search").addEventListener("input", () => {
    if (historyState.searchTimer) clearTimeout(historyState.searchTimer);
    historyState.searchTimer = setTimeout(() => {
      historyState.offset = 0;
      loadHistory();
    }, 250);
  });
  for (const selector of ["#history-scenario", "#history-policy", "#history-status", "#history-pinned"]) {
    $(selector).addEventListener("change", () => {
      historyState.offset = 0;
      loadHistory();
    });
  }
  $("#chart-policy").addEventListener("change", event => renderPolicySummary(event.target.value));
  window.addEventListener("resize", () => {
    if (state.summary) renderPolicySummary($("#chart-policy").value);
  });
  await Promise.all([loadHistory(), refreshTemplates()]);
}

document.addEventListener("DOMContentLoaded", initialize);
