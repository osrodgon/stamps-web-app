/* The research screen: one job.
 *
 * The proposal is a form; the only thing that needs a script is the number on the
 * button, which has to say how many rows the ticks would write before they are
 * written. No interface text lives here: the count is a number in the page.
 */
(() => {
  const boxes = () => Array.from(document.querySelectorAll(".dd-check"));
  const counter = document.getElementById("tick-count");

  if (!counter) {
    return;
  }

  const update = () => {
    counter.textContent = String(
      boxes().filter((box) => box.checked).length
    );
  };

  boxes().forEach((box) => box.addEventListener("change", update));
  update();
})();

/* The block: one query per line, one request each, and the page says where it is.
 *
 * Everything a row shows — the status and its reason — comes from the server, so
 * there is no interface text here beyond the numbers of the progress line.
 */
(() => {
  const batch = document.getElementById("batch");
  if (!batch) {
    return;
  }

  const form = document.getElementById("batch-form");
  const field = document.getElementById("batch-queries");
  const count = document.getElementById("batch-count");
  const start = document.getElementById("batch-start");
  const stop = document.getElementById("batch-stop");
  const applyButton = document.getElementById("batch-apply");
  const applyCount = document.getElementById("batch-apply-count");
  const progress = document.getElementById("batch-progress");
  const results = document.getElementById("batch-results");
  const words = document.getElementById("batch-words");
  const csrf = document.querySelector('meta[name="csrf-token"]');

  let stopping = false;
  let applying = false;

  const lines = () =>
    field.value
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line !== "");

  const word = (key) => (words ? words.dataset[key] || key : key);

  const setBusy = (text) => {
    progress.hidden = false;
    progress.classList.add("is-busy");
    progress.textContent = text;
  };

  const clearBusy = () => {
    progress.classList.remove("is-busy");
  };

  const markBusy = (item, text) => {
    item.dataset.status = "busy";
    item.querySelector(".dd-batch-status").textContent = text;
  };

  const say = () => {
    const total = lines().length;
    count.textContent = total ? `${total} ${word("lines")}` : "";
  };

  const span = (className, text) => {
    const node = document.createElement("span");
    node.className = className;
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  };

  const fieldLine = (label, current, incoming) => {
    const line = document.createElement("span");
    line.className = "dd-batch-change-field";
    line.appendChild(span("dd-batch-field", label));
    line.appendChild(span("dd-batch-from", current || "—"));
    line.appendChild(span("dd-batch-arrow", "→"));
    line.appendChild(span("dd-batch-to", incoming || "—"));
    return line;
  };

  const updateApplyCount = () => {
    if (!applyButton) {
      return;
    }
    const boxes = Array.from(results.querySelectorAll(".dd-batch-pick"));
    const checked = boxes.filter((box) => box.checked).length;
    if (applyCount) {
      applyCount.textContent = String(checked);
    }
    applyButton.hidden = boxes.length === 0;
    applyButton.disabled = applying || checked === 0;
  };

  const pick = (attribute, value, checked = true) => {
    const label = document.createElement("label");
    label.className = "dd-batch-change";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "dd-check dd-batch-pick";
    box.checked = checked;
    box.dataset[attribute] = String(value);
    box.addEventListener("change", updateApplyCount);
    const body = span("dd-batch-change-body");
    label.appendChild(box);
    label.appendChild(body);
    return { label, body };
  };

  const row = (query) => {
    const item = document.createElement("li");
    item.className = "dd-batch-row";
    for (const part of ["query", "status", "reason", "link"]) {
      item.appendChild(span(`dd-batch-${part}`));
    }
    const details = document.createElement("div");
    details.className = "dd-batch-details";
    details.hidden = true;
    item.appendChild(details);
    item.querySelector(".dd-batch-query").textContent = query;
    results.appendChild(item);
    return item;
  };

  const fill = (item, answer) => {
    item.dataset.status = answer.status || "";
    item.querySelector(".dd-batch-status").textContent =
      answer.label || answer.status || "";
    item.querySelector(".dd-batch-reason").textContent = answer.reason || "";
    const link = item.querySelector(".dd-batch-link");
    link.replaceChildren();
    if (answer.url) {
      const anchor = document.createElement("a");
      anchor.href = answer.url;
      anchor.textContent = answer.series || "↗";
      link.appendChild(anchor);
    }
  };

  const fillPreview = (item, answer) => {
    fill(item, answer);
    const details = item.querySelector(".dd-batch-details");
    details.replaceChildren();
    details.hidden = true;
    item.dataset.token = "";
    if (answer.status !== "preview" || !answer.preview) {
      return;
    }
    item.dataset.token = answer.token || "";
    const facts = answer.preview.facts || [];
    const stamps = answer.preview.stamps || [];
    const covers = answer.preview.covers || [];
    const proofs = answer.preview.proofs || [];
    facts.forEach((fact) => {
      const { label, body } = pick("fact", fact.key, fact.ticked !== false);
      body.appendChild(fieldLine(fact.label, fact.current, fact.incoming));
      details.appendChild(label);
    });
    stamps.forEach((stamp) => {
      const { label, body } = pick("stamp", stamp.id);
      body.appendChild(
        span(
          "dd-batch-field",
          [stamp.code, stamp.name].filter(Boolean).join(" · ")
        )
      );
      const fields = span("dd-batch-change-fields");
      stamp.fields.forEach((field) => {
        fields.appendChild(
          fieldLine(field.label, field.current, field.incoming)
        );
      });
      body.appendChild(fields);
      details.appendChild(label);
    });
    covers.forEach((cover) => {
      const { label, body } = pick("cover", cover.code, false);
      body.appendChild(span("dd-batch-field", word("covers")));
      body.appendChild(
        span(
          "dd-batch-change-field",
          [
            cover.stamp_name || cover.code,
            cover.code,
            cover.format,
          ]
            .filter(Boolean)
            .join(" · ")
        )
      );
      details.appendChild(label);
    });
    proofs.forEach((proof) => {
      const { label, body } = pick("proof", proof.code, false);
      body.appendChild(span("dd-batch-field", word("proofs")));
      body.appendChild(
        span(
          "dd-batch-change-field",
          [proof.code, proof.stamp_name || proof.title, proof.type]
            .filter(Boolean)
            .join(" · ")
        )
      );
      details.appendChild(label);
    });
    details.hidden =
      !facts.length && !stamps.length && !covers.length && !proofs.length;
  };

  const ask = async (body) => {
    const response = await fetch(batch.dataset.url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrf ? csrf.content : "",
      },
      body: JSON.stringify(body),
    });
    const answer = await response.json().catch(() => ({}));
    if (!answer.status) {
      return {
        status: "failed",
        label: word("failed"),
        reason: answer.message || "",
      };
    }
    return answer;
  };

  const previewSummary = (done, stopped) =>
    [
      `${done.preview || 0} ${word("preview")}`,
      `${done.skipped || 0} ${word("skipped")}`,
      `${done.failed || 0} ${word("failed")}`,
      stopped ? `· ${word("stopped")}` : "",
    ]
      .filter(Boolean)
      .join(" · ");

  const applySelected = async () => {
    if (applying) {
      return;
    }
    const jobs = [];
    results
      .querySelectorAll('.dd-batch-row[data-status="preview"]')
      .forEach((item) => {
        const boxes = Array.from(
          item.querySelectorAll(".dd-batch-pick")
        ).filter((box) => box.checked);
        if (!boxes.length || !item.dataset.token) {
          return;
        }
        const facts = [];
        const stamps = [];
        const covers = [];
        const proofs = [];
        boxes.forEach((box) => {
          if (box.dataset.fact) {
            facts.push(box.dataset.fact);
          }
          if (box.dataset.stamp) {
            stamps.push(box.dataset.stamp);
          }
          if (box.dataset.cover) {
            covers.push(box.dataset.cover);
          }
          if (box.dataset.proof) {
            proofs.push(box.dataset.proof);
          }
        });
        jobs.push({
          item,
          token: item.dataset.token,
          facts,
          stamps,
          covers,
          proofs,
        });
      });
    if (!jobs.length) {
      return;
    }
    applying = true;
    start.disabled = true;
    stop.hidden = true;
    if (applyButton) {
      applyButton.disabled = true;
    }
    const done = { updated: 0, skipped: 0, failed: 0 };
    for (let index = 0; index < jobs.length; index += 1) {
      const job = jobs[index];
      setBusy(`${index + 1} / ${jobs.length} · ${word("applying")}`);
      markBusy(job.item, word("applying"));
      const answer = await ask({
        token: job.token,
        facts: job.facts,
        stamps: job.stamps,
        covers: job.covers,
        proofs: job.proofs,
      });
      fill(job.item, answer);
      const details = job.item.querySelector(".dd-batch-details");
      details.replaceChildren();
      details.hidden = true;
      job.item.dataset.token = "";
      done[answer.status] = (done[answer.status] || 0) + 1;
    }
    applying = false;
    clearBusy();
    updateApplyCount();
    progress.textContent = [
      `${done.updated} ${word("updated")}`,
      `${done.skipped} ${word("skipped")}`,
      `${done.failed} ${word("failed")}`,
    ].join(" · ");
    start.disabled = false;
  };

  if (applyButton) {
    applyButton.addEventListener("click", applySelected);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const queries = lines();
    if (!queries.length || applying) {
      return;
    }

    results.replaceChildren();
    stopping = false;
    start.disabled = true;
    stop.hidden = false;
    stop.disabled = false;
    progress.hidden = false;
    updateApplyCount();

    const done = { preview: 0, skipped: 0, failed: 0 };
    for (let index = 0; index < queries.length; index += 1) {
      if (stopping) {
        break;
      }
      setBusy(`${index + 1} / ${queries.length} · ${word("researching")}`);
      const item = row(queries[index]);
      markBusy(item, word("researching"));
      const answer = await ask({ query: queries[index], preview: true });
      if (answer.status === "expand" && Array.isArray(answer.candidates)) {
        /* A title with two emissions: one line becomes one research per code. */
        item.remove();
        for (const candidate of answer.candidates) {
          if (stopping) {
            break;
          }
          setBusy(word("researching"));
          const sub = row(candidate.code);
          markBusy(sub, word("researching"));
          const subAnswer = await ask({
            query: candidate.code,
            preview: true,
          });
          fillPreview(sub, subAnswer);
          done[subAnswer.status] = (done[subAnswer.status] || 0) + 1;
        }
        continue;
      }
      fillPreview(item, answer);
      done[answer.status] = (done[answer.status] || 0) + 1;
    }

    clearBusy();
    updateApplyCount();
    progress.textContent = previewSummary(done, stopping);
    start.disabled = false;
    stop.hidden = true;
  });

  stop.addEventListener("click", () => {
    stopping = true;
    stop.disabled = true;
  });

  field.addEventListener("input", say);
  say();

  /* ------------------------------------------------------------------ *
   * The two modes
   * ---------------------------------------------------------------- */

  const namesMode = document.getElementById("mode-names");
  const rangeMode = document.getElementById("mode-range");
  const rangeForm = document.getElementById("batch-range");
  const rangeCodes = document.getElementById("batch-range-codes");

  const showMode = (range) => {
    if (!namesMode || !rangeMode || !rangeForm) {
      return;
    }
    namesMode.classList.toggle("is-on", !range);
    rangeMode.classList.toggle("is-on", range);
    form.hidden = range;
    rangeForm.hidden = !range;
    start.hidden = range;
    count.hidden = range;
  };

  if (namesMode && rangeMode) {
    namesMode.addEventListener("click", () => showMode(false));
    rangeMode.addEventListener("click", () => showMode(true));
  }

  if (rangeCodes) {
    showMode(true);
    walk(JSON.parse(rangeCodes.textContent));
  }

  /* ------------------------------------------------------------------ *
   * The walk of a range: only the codes no series has covered yet
   * ---------------------------------------------------------------- */

  async function walk(codes) {
    if (!codes.length) {
      return;
    }
    const normal = (code) => String(Number(code));
    const covered = new Set();
    const outcome = { preview: 0, skipped: 0, failed: 0, missing: 0 };
    let asked = 0;
    let index = 0;

    results.replaceChildren();
    start.disabled = true;
    stop.hidden = false;
    stop.disabled = false;
    progress.hidden = false;
    stopping = false;
    updateApplyCount();

    while (index < codes.length && !stopping) {
      const code = codes[index];
      if (covered.has(normal(code))) {
        index += 1;
        continue;
      }

      asked += 1;
      const left = codes.filter(
        (other, position) => position >= index && !covered.has(normal(other))
      ).length;
      setBusy(
        `${asked} ${word("asked")} · ${codes.length - left} / ${codes.length} ${word("covered")} · ${word("researching")}`
      );

      const item = row(code);
      markBusy(item, word("researching"));
      const answer = await ask({ query: code, preview: true });
      fillPreview(item, answer);
      if (answer.codes) {
        answer.codes.forEach((found) => covered.add(normal(found)));
      }
      if (answer.status === "skipped" && !answer.codes) {
        outcome.missing += 1;
      }
      covered.add(normal(code));
      outcome[answer.status] = (outcome[answer.status] || 0) + 1;
      index += 1;
    }

    clearBusy();
    updateApplyCount();
    progress.textContent = [
      `${asked} ${word("asked")}`,
      `${outcome.preview || 0} ${word("preview")}`,
      `${outcome.skipped || 0} ${word("skipped")}`,
      `${outcome.failed || 0} ${word("failed")}`,
      `${outcome.missing || 0} ${word("missing")}`,
      stopping ? `· ${word("stopped")}` : "",
    ]
      .filter(Boolean)
      .join(" · ");
    start.disabled = false;
    stop.hidden = true;
  }
})();

/* The research takes seconds. When a form is sent, the old error goes away and
 * the button says it is working, so the page does not look stuck while the
 * pipeline runs (2026-12-14). */
(() => {
  const forms = document.querySelectorAll(
    "form.dd-research-ask, form.dd-research-proposal, " +
      "form.dd-research-candidate-form, #batch-range"
  );
  forms.forEach((form) => {
    form.addEventListener("submit", () => {
      document.querySelectorAll(".dd-alert").forEach((alert) => {
        alert.hidden = true;
      });
      const button = form.querySelector('button[type="submit"]');
      if (button && button.dataset.busy) {
        button.disabled = true;
        button.classList.add("is-busy");
        button.textContent = button.dataset.busy;
      }
    });
  });
})();
