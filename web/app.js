"use strict";

(function () {
  const API_BASE = "/api/logos";
  const EXAMPLES_BASE = "/examples";
  const MAX_RENDERED_ELEMENTS = 100;

  const apiStatusEl = document.getElementById("api-status");
  const exampleButtonsEl = document.getElementById("example-buttons");
  const exampleDescEl = document.getElementById("example-description");
  const editorFilenameEl = document.getElementById("editor-filename");
  const editorStatsEl = document.getElementById("editor-stats");
  const editorEl = document.getElementById("model-editor");
  const strictToggleEl = document.getElementById("strict-toggle");
  const validateBtn = document.getElementById("validate-btn");
  const downloadBtn = document.getElementById("download-btn");
  const latencyBadgeEl = document.getElementById("latency-badge");
  const resultBannerEl = document.getElementById("result-banner");
  const mElementsEl = document.getElementById("m-elements");
  const mSubjectsEl = document.getElementById("m-subjects");
  const mActionsEl = document.getElementById("m-actions");
  const mObjectsEl = document.getElementById("m-objects");
  const violationsSec = document.getElementById("violations-section");
  const violationsList = document.getElementById("violations-list");
  const errorsSec = document.getElementById("errors-section");
  const errorsList = document.getElementById("errors-list");
  const warningsSec = document.getElementById("warnings-section");
  const warningsList = document.getElementById("warnings-list");
  const elementsTbody = document.getElementById("elements-tbody");
  const elementsNote = document.getElementById("elements-note");

  let currentFilename = "level1_3.model";
  let manifestItems = [];

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function updateEditorStats() {
    const text = editorEl.value || "";
    const lines = text ? text.split(/\r?\n/).length : 0;
    const bytes = new TextEncoder().encode(text).length;
    editorStatsEl.textContent = `${lines.toLocaleString()} lines · ${bytes.toLocaleString()} bytes`;
  }

  async function checkApiHealth() {
    try {
      const resp = await fetch(`${API_BASE}/v1/health`, { method: "GET" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      apiStatusEl.textContent = `Logos API v${data.version || "1.0"} · online`;
      apiStatusEl.className = "pill pill-ok";
    } catch (_err) {
      apiStatusEl.textContent = "Logos API · offline";
      apiStatusEl.className = "pill pill-err";
    }
  }

  function renderIssueList(sectionEl, listEl, items) {
    clearChildren(listEl);
    if (!items || items.length === 0) {
      sectionEl.classList.add("hidden");
      return;
    }
    sectionEl.classList.remove("hidden");
    items.forEach((entry) => {
      const li = document.createElement("li");
      li.textContent = typeof entry === "string"
        ? entry
        : `Line ${entry.line}: ${entry.message}`;
      listEl.appendChild(li);
    });
  }

  function renderElements(elements) {
    clearChildren(elementsTbody);
    const total = elements ? elements.length : 0;
    const slice = (elements || []).slice(0, MAX_RENDERED_ELEMENTS);
    slice.forEach((el, idx) => {
      const tr = document.createElement("tr");
      [String(idx + 1), el.id || "", el.type || "", el.name || ""].forEach((val) => {
        const td = document.createElement("td");
        td.textContent = val;
        tr.appendChild(td);
      });
      elementsTbody.appendChild(tr);
    });
    if (total > MAX_RENDERED_ELEMENTS) {
      elementsNote.textContent = `Showing first ${MAX_RENDERED_ELEMENTS} of ${total.toLocaleString()} elements`;
    } else {
      elementsNote.textContent = `${total.toLocaleString()} elements`;
    }
  }

  async function runValidation() {
    const source = editorEl.value || "";
    if (!source.trim()) return;
    validateBtn.disabled = true;
    validateBtn.textContent = "Validating...";
    const t0 = performance.now();

    try {
      const resp = await fetch(`${API_BASE}/v1/validate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source,
          filename: currentFilename,
          strict: Boolean(strictToggleEl.checked),
        }),
      });
      const elapsed = Math.round(performance.now() - t0);
      latencyBadgeEl.textContent = `${elapsed} ms`;
      latencyBadgeEl.className = "pill pill-muted";

      if (!resp.ok) {
        const errText = await resp.text();
        resultBannerEl.className = "banner banner-err";
        resultBannerEl.textContent = `API error (HTTP ${resp.status}): ${errText}`;
        return;
      }

      const data = await resp.json();
      const elements = data.elements || [];
      const subjects = elements.filter((e) => e.type === "Subject").length;
      const actions = elements.filter((e) => e.type === "Action").length;
      const objects = elements.filter((e) => e.type === "Object").length;

      mElementsEl.textContent = String(data.element_count ?? elements.length);
      mSubjectsEl.textContent = String(subjects);
      mActionsEl.textContent = String(actions);
      mObjectsEl.textContent = String(objects);

      renderIssueList(violationsSec, violationsList, data.business_violations);
      renderIssueList(errorsSec, errorsList, data.errors);
      renderIssueList(warningsSec, warningsList, data.lint_warnings);
      renderElements(elements);

      if (data.valid) {
        resultBannerEl.className = "banner banner-ok";
        resultBannerEl.textContent = `PASS — ${data.element_count} elements validated deterministically with 0 ontological violations.`;
      } else {
        const vCount = (data.business_violations || []).length;
        const eCount = (data.errors || []).length;
        resultBannerEl.className = "banner banner-err";
        resultBannerEl.textContent = `FAIL — Found ${vCount} ontological violation(s) and ${eCount} compiler error(s).`;
      }
    } catch (err) {
      resultBannerEl.className = "banner banner-err";
      resultBannerEl.textContent = `Network error while contacting ${API_BASE}/v1/validate: ${err.message}`;
    } finally {
      validateBtn.disabled = false;
      validateBtn.textContent = "Validate Model";
    }
  }

  async function selectExample(item) {
    currentFilename = item.filename;
    editorFilenameEl.textContent = item.filename;
    exampleDescEl.textContent = `${item.title} — ${item.description}`;

    Array.from(exampleButtonsEl.querySelectorAll("button")).forEach((b) => {
      b.classList.toggle("active", b.dataset.exampleId === item.id);
    });

    try {
      const resp = await fetch(`${EXAMPLES_BASE}/${encodeURIComponent(item.filename)}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      editorEl.value = await resp.text();
      updateEditorStats();
      await runValidation();
    } catch (err) {
      resultBannerEl.className = "banner banner-err";
      resultBannerEl.textContent = `Could not load example ${item.filename}: ${err.message}`;
    }
  }

  async function loadManifest() {
    try {
      const resp = await fetch(`${EXAMPLES_BASE}/manifest.json`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      manifestItems = await resp.json();
      clearChildren(exampleButtonsEl);
      manifestItems.forEach((item) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.dataset.exampleId = item.id;
        btn.className = item.expected_valid ? "ex-btn" : "ex-btn flawed";
        btn.textContent = item.level > 0
          ? `L${item.level}: 3^${item.level} (${item.expected_elements.toLocaleString()})`
          : "Flawed Demo";
        btn.addEventListener("click", () => { selectExample(item); });
        exampleButtonsEl.appendChild(btn);
      });
      if (manifestItems.length > 0) {
        await selectExample(manifestItems[0]);
      }
    } catch (err) {
      exampleDescEl.textContent = `Failed to load examples manifest: ${err.message}`;
    }
  }

  downloadBtn.addEventListener("click", () => {
    const blob = new Blob([editorEl.value || ""], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = currentFilename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  });

  editorEl.addEventListener("input", updateEditorStats);
  validateBtn.addEventListener("click", runValidation);

  const yearEl = document.getElementById("copyright-year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  checkApiHealth();
  loadManifest();
})();
