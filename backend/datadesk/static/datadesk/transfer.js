/* The Transfer stamps page (T4).
 *
 * No interface text lives here: the labels, the messages and the URLs come from
 * the `transfer-config` JSON the template renders. Choosing the source series
 * lists all its stamps; the target turns the duplicate and picture checks on.
 */
(() => {
  const config = JSON.parse(
    document.getElementById("transfer-config").textContent
  );
  const text = (key, values = {}) => {
    const template = config.text[key] || key;
    return template.replace(/%\((\w+)\)s/g, (_, name) =>
      values[name] === undefined ? "" : String(values[name])
    );
  };

  const state = {
    source: config.source || null,
    target: config.target || null,
    mode: "move",
    preview: null,
    selected: new Map(),
    searchToken: { source: 0, target: 0 },
    timer: { source: null, target: null },
  };

  const csrf = () => {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
  };

  const errorBox = document.getElementById("transfer-error");
  const hint = document.getElementById("transfer-hint");
  const previewBox = document.getElementById("transfer-preview");
  const summaryBox = document.getElementById("transfer-summary");
  const warningsBox = document.getElementById("transfer-warnings");
  const rowsBox = document.getElementById("transfer-rows");
  const applyButton = document.getElementById("transfer-apply");
  const resultBox = document.getElementById("transfer-result");

  const pickers = {
    source: {
      input: document.getElementById("transfer-source-search"),
      results: document.getElementById("transfer-source-results"),
      selected: document.getElementById("transfer-source-selected"),
      name: document.getElementById("transfer-source-name"),
      meta: document.getElementById("transfer-source-meta"),
      change: document.getElementById("transfer-source-change"),
      placeholder: document.getElementById("transfer-source-placeholder"),
    },
    target: {
      input: document.getElementById("transfer-target-search"),
      results: document.getElementById("transfer-target-results"),
      selected: document.getElementById("transfer-target-selected"),
      name: document.getElementById("transfer-target-name"),
      meta: document.getElementById("transfer-target-meta"),
      change: document.getElementById("transfer-target-change"),
      placeholder: document.getElementById("transfer-target-placeholder"),
    },
  };

  /* ------------------------------------------------------------------ *
   * The two series
   * ---------------------------------------------------------------- */

  const metaOf = (series) => {
    const parts = [];
    if (series.year) parts.push(series.year);
    if (series.country) parts.push(series.country);
    parts.push(
      text(series.stamps === 1 ? "stampOne" : "stampMany", {
        count: series.stamps,
      })
    );
    return parts.join(" · ");
  };

  const show = (side, series) => {
    state[side] = series;
    const parts = pickers[side];
    parts.input.value = series.name;
    parts.name.textContent = series.name;
    parts.meta.textContent = metaOf(series);
    parts.selected.hidden = false;
    parts.placeholder.hidden = true;
    parts.results.hidden = true;
    parts.results.replaceChildren();
    showError("");
    loadStamps();
  };

  const clear = (side) => {
    state[side] = null;
    const parts = pickers[side];
    parts.input.value = "";
    parts.selected.hidden = true;
    parts.placeholder.hidden = false;
    parts.results.hidden = true;
    parts.results.replaceChildren();
    showError("");
    if (side === "source") resetPreview();
    else if (state.source) loadStamps();
    else resetPreview();
  };

  const renderResults = (side, results) => {
    const parts = pickers[side];
    parts.results.replaceChildren();
    if (!results.length) {
      const empty = document.createElement("p");
      empty.className = "dd-hint dd-transfer-no-result";
      empty.textContent = text("noSeries");
      parts.results.appendChild(empty);
    } else {
      results.forEach((series) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "dd-transfer-option";
        const name = document.createElement("span");
        name.className = "dd-transfer-result-name";
        name.textContent = series.name;
        const meta = document.createElement("span");
        meta.className = "dd-transfer-result-meta";
        meta.textContent = metaOf(series);
        button.append(name, meta);
        button.addEventListener("click", () => show(side, series));
        parts.results.appendChild(button);
      });
    }
    parts.results.hidden = false;
  };

  const search = async (side, query) => {
    const parts = pickers[side];
    if (!query.trim()) {
      parts.results.hidden = true;
      parts.results.replaceChildren();
      return;
    }
    const token = ++state.searchToken[side];
    const response = await fetch(
      `${config.searchUrl}?q=${encodeURIComponent(query.trim())}`,
      { headers: { Accept: "application/json" } }
    ).catch(() => null);
    if (token !== state.searchToken[side] || !response || !response.ok) {
      if (token === state.searchToken[side]) {
        showError(text("searchFailed"));
      }
      return;
    }
    const payload = await response.json().catch(() => null);
    if (token !== state.searchToken[side] || !payload) return;
    renderResults(side, (payload.data && payload.data.results) || []);
  };

  ["source", "target"].forEach((side) => {
    const parts = pickers[side];
    parts.input.addEventListener("input", () => {
      const query = parts.input.value;
      if (state.timer[side]) clearTimeout(state.timer[side]);
      state.timer[side] = setTimeout(() => search(side, query), 220);
    });
    parts.change.addEventListener("click", () => {
      clear(side);
      parts.input.focus();
    });
  });

  /* ------------------------------------------------------------------ *
   * Mode and table
   * ---------------------------------------------------------------- */

  const modeButtons = Array.from(document.querySelectorAll(".dd-transfer-mode"));

  const setMode = (mode) => {
    state.mode = mode;
    modeButtons.forEach((button) => {
      button.classList.toggle("is-on", button.dataset.mode === mode);
    });
    updateApply();
    if (state.preview) {
      renderSummary();
      renderWarnings();
    }
  };

  modeButtons.forEach((button) => {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  });

  const showError = (message) => {
    errorBox.textContent = message || "";
    errorBox.hidden = !message;
  };

  const resetPreview = () => {
    state.preview = null;
    state.selected.clear();
    previewBox.hidden = true;
    hint.hidden = false;
    rowsBox.replaceChildren();
    summaryBox.replaceChildren();
    warningsBox.replaceChildren();
    updateApply();
    showError("");
  };

  const fill = (key, values) => text(key, values);

  const addCell = (row, content, className = "") => {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    if (content instanceof Node) cell.appendChild(content);
    else cell.textContent = content === null || content === undefined ? "—" : content;
    row.appendChild(cell);
    return cell;
  };

  const stateLabel = (key) => {
    const span = document.createElement("span");
    span.className = `dd-transfer-state dd-transfer-state-${key}`;
    span.textContent = text(key);
    return span;
  };

  const checkbox = (row, checked) => {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "dd-transfer-check";
    box.checked = checked;
    box.addEventListener("change", () => {
      if (box.checked) state.selected.set(row.id, row);
      else state.selected.delete(row.id);
      updateApply();
      renderSummary();
      renderWarnings();
    });
    return box;
  };

  const renderRow = (row) => {
    const tr = document.createElement("tr");
    tr.className = `dd-transfer-row dd-transfer-row-${row.state}`;
    const checkCell = document.createElement("td");
    checkCell.className = "dd-transfer-check-col";
    if (row.state === "found") {
      checkCell.appendChild(checkbox(row, false));
    } else {
      checkCell.textContent = "—";
    }
    tr.appendChild(checkCell);

    addCell(tr, row.fesofi || "—", "dd-transfer-code");
    addCell(tr, row.edifil || "—", "dd-transfer-code");
    addCell(tr, row.name || "", "dd-transfer-stamp");
    addCell(tr, row.face_value || "—", "dd-transfer-num dd-transfer-face");
    addCell(tr, (row.colors || []).join(", ") || "—", "dd-transfer-colours");
    addCell(tr, row.items, "dd-transfer-num");
    addCell(
      tr,
      row.state === "ignored" || !state.target
        ? "—"
        : text(row.picture ? "pictureYes" : "pictureNo"),
      "dd-transfer-picture"
    );

    const stateCell = document.createElement("td");
    stateCell.appendChild(stateLabel(row.state));
    tr.appendChild(stateCell);
    rowsBox.appendChild(tr);
  };

  const renderSummary = () => {
    summaryBox.replaceChildren();
    if (!state.preview) return;
    const summary = state.preview.summary;
    const chosen = Array.from(state.selected.values());
    const selected = chosen.length;
    const items = chosen.reduce((count, row) => count + (row.items || 0), 0);
    const pictures = chosen.reduce(
      (count, row) => count + (row.picture ? 1 : 0),
      0
    );
    const collections = items ? summary.collections : 0;
    const parts = [
      fill("selected", { count: selected }),
      fill("ignoredCount", { count: summary.ignored }),
      state.mode === "copy"
        ? items === 1
          ? text("itemsStayOne")
          : fill("itemsStay", { count: items })
        : items === 1
          ? fill("itemsOne", { count: items, collections })
          : fill("items", { count: items, collections }),
      pictures === 1
        ? text("picturesOne")
        : fill("pictures", { count: pictures }),
      text("nothingWritten"),
    ];
    parts.forEach((part) => {
      const span = document.createElement("span");
      span.textContent = part;
      if (part === text("nothingWritten")) span.className = "dd-hint";
      summaryBox.appendChild(span);
    });
    updateApply();
  };

  const renderWarnings = () => {
    warningsBox.replaceChildren();
    if (!state.preview) return;
    const summary = state.preview.summary;
    const messages = [];
    if (!state.target) {
      messages.push({ key: "warn", text: text("chooseTarget") });
    }
    if (summary.ignored) {
      messages.push({
        key: "warn",
        text:
          summary.ignored === 1
            ? text("ignoredWarningOne")
            : fill("ignoredWarning", { count: summary.ignored }),
      });
    }
    if (state.target) {
      const noPicture = state.preview.rows
        .filter(
          (row) =>
            state.selected.has(row.id) && row.target_picture === false
        )
        .map((row) => row.fesofi || row.edifil || row.token);
      if (noPicture.length) {
        messages.push({
          key: "warn",
          text: fill("noPictureWarning", {
            codes: noPicture.join(", "),
            year: state.preview.target.year,
          }),
        });
      }
    }
    if (state.mode === "move" && state.selected.size) {
      const remaining = summary.source_stamps - state.selected.size;
      messages.push({
        key: remaining <= 0 ? "bad" : "warn",
        text:
          remaining <= 0
            ? text("sourceEmpty")
            : remaining === 1
              ? text("sourceKeepsOne")
              : fill("sourceKeeps", { count: remaining }),
      });
    }
    messages.forEach((message) => {
      const box = document.createElement("p");
      box.className = `dd-transfer-warning ${message.key}`;
      box.textContent = message.text;
      warningsBox.appendChild(box);
    });
  };

  const renderPreview = () => {
    rowsBox.replaceChildren();
    state.selected.clear();
    state.preview.rows.forEach(renderRow);
    previewBox.hidden = false;
    hint.hidden = true;
    resultBox.hidden = true;
    renderSummary();
    renderWarnings();
    updateApply();
  };

  const updateApply = () => {
    const count = state.selected.size;
    if (!state.target) {
      applyButton.textContent = text("chooseTarget");
      applyButton.disabled = true;
      return;
    }
    const key =
      state.mode === "move"
        ? count === 1
          ? "moveButtonOne"
          : "moveButton"
        : count === 1
          ? "copyButtonOne"
          : "copyButton";
    applyButton.textContent = text(key, { count });
    applyButton.disabled = count === 0;
  };

  const loadStamps = async () => {
    if (!state.source) {
      resetPreview();
      return;
    }
    resetPreview();
    const params = new URLSearchParams({
      source: state.source.id,
      mode: state.mode,
    });
    if (state.target) params.set("target", state.target.id);
    const response = await fetch(`${config.stampsUrl}?${params}`, {
      headers: { Accept: "application/json" },
    }).catch(() => null);
    const payload = response ? await response.json().catch(() => null) : null;
    if (!response || !response.ok || !payload || !payload.success) {
      resetPreview();
      showError((payload && payload.message) || text("listFailed"));
      return;
    }
    state.preview = payload.data;
    renderPreview();
  };

  /* ------------------------------------------------------------------ *
   * Writing
   * ---------------------------------------------------------------- */

  const workspaceUrl = (id) =>
    (config.workspaceUrl || "").replace("/0/", `/${id}/`);

  const renderResult = (data) => {
    resultBox.replaceChildren();
    resultBox.hidden = false;
    const line = document.createElement("p");
    line.className = "dd-transfer-result-line";
    if (!data.written) {
      line.textContent = text("nothing");
    } else if (data.mode === "move") {
      line.textContent = text(data.written === 1 ? "movedOne" : "movedMany", {
        count: data.written,
      });
    } else {
      line.textContent = text(data.written === 1 ? "copiedOne" : "copiedMany", {
        count: data.written,
      });
    }
    resultBox.appendChild(line);
    if (data.ignored) {
      const ignored = document.createElement("p");
      ignored.className = "dd-hint";
      ignored.textContent = fill("resultIgnored", { count: data.ignored });
      resultBox.appendChild(ignored);
    }
    const links = document.createElement("p");
    links.className = "dd-transfer-result-links";
    [
      ["sourceLink", data.source],
      ["targetLink", data.target],
    ].forEach(([key, series]) => {
      if (!series) return;
      const anchor = document.createElement("a");
      anchor.href = workspaceUrl(series.id);
      anchor.textContent = text(key);
      links.appendChild(anchor);
    });
    const activity = document.createElement("a");
    activity.href = config.activityUrl;
    activity.textContent = text("activityLink");
    links.appendChild(activity);
    resultBox.appendChild(links);
  };

  const apply = async () => {
    if (!state.target) {
      showError(text("chooseTarget"));
      return;
    }
    if (!state.selected.size) {
      showError(text("nothingSelected"));
      return;
    }
    showError("");
    applyButton.disabled = true;
    const current = applyButton.textContent;
    applyButton.textContent = text("working");
    const stamps = Array.from(state.selected.values()).map((row) => ({
      id: row.id,
      updated_at: row.updated_at,
    }));
    const response = await fetch(config.applyUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrf(),
        Accept: "application/json",
      },
      body: JSON.stringify({
        source: state.source.id,
        target: state.target.id,
        mode: state.mode,
        stamps,
      }),
    }).catch(() => null);
    const payload = response ? await response.json().catch(() => null) : null;
    applyButton.textContent = current;
    if (!response || !response.ok || !payload || !payload.success) {
      showError((payload && payload.message) || text("applyFailed"));
      applyButton.disabled = false;
      return;
    }
    applyButton.disabled = true;
    renderResult(payload.data);
  };

  applyButton.addEventListener("click", apply);

  if (state.source) show("source", state.source);
  if (state.target) show("target", state.target);
  if (!state.source && !state.target) resetPreview();
  setMode("move");
})();
