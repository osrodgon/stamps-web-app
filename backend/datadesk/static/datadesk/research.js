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
  const progress = document.getElementById("batch-progress");
  const results = document.getElementById("batch-results");
  const words = document.getElementById("batch-words");
  const csrf = document.querySelector('meta[name="csrf-token"]');

  let stopping = false;

  const lines = () =>
    field.value
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line !== "");

  const word = (key) => (words ? words.dataset[key] || key : key);

  const say = () => {
    const total = lines().length;
    count.textContent = total ? `${total} ${word("lines")}` : "";
  };

  const row = (query) => {
    const item = document.createElement("li");
    item.className = "dd-batch-row";
    for (const part of ["query", "status", "reason", "link"]) {
      const span = document.createElement("span");
      span.className = `dd-batch-${part}`;
      item.appendChild(span);
    }
    item.querySelector(".dd-batch-query").textContent = query;
    results.appendChild(item);
    return item;
  };

  const fill = (item, answer) => {
    item.dataset.status = answer.status;
    item.querySelector(".dd-batch-status").textContent = answer.label || answer.status;
    item.querySelector(".dd-batch-reason").textContent = answer.reason || "";
    const link = item.querySelector(".dd-batch-link");
    if (answer.url) {
      const anchor = document.createElement("a");
      anchor.href = answer.url;
      anchor.textContent = answer.series || "↗";
      link.appendChild(anchor);
    }
  };

  const ask = async (query) => {
    const response = await fetch(batch.dataset.url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrf ? csrf.content : "",
      },
      body: JSON.stringify({ query }),
    });
    return response.json().catch(() => ({ status: "failed", label: "", reason: "" }));
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const queries = lines();
    if (!queries.length) {
      return;
    }

    results.replaceChildren();
    stopping = false;
    start.disabled = true;
    stop.hidden = false;
    stop.disabled = false;
    progress.hidden = false;

    const done = { updated: 0, skipped: 0, failed: 0 };
    for (let index = 0; index < queries.length; index += 1) {
      if (stopping) {
        break;
      }
      progress.textContent = `${index + 1} / ${queries.length}`;
      const item = row(queries[index]);
      const answer = await ask(queries[index]);
      if (answer.status === "expand" && Array.isArray(answer.candidates)) {
        /* A title with two emissions: one line becomes one research per code. */
        item.remove();
        for (const candidate of answer.candidates) {
          if (stopping) {
            break;
          }
          const sub = row(candidate.code);
          const subAnswer = await ask(candidate.code);
          fill(sub, subAnswer);
          done[subAnswer.status] = (done[subAnswer.status] || 0) + 1;
        }
        continue;
      }
      fill(item, answer);
      done[answer.status] = (done[answer.status] || 0) + 1;
    }

    progress.textContent = [
      `${done.updated} ${word("updated")}`,
      `${done.skipped} ${word("skipped")}`,
      `${done.failed} ${word("failed")}`,
      stopping ? `· ${word("stopped")}` : "",
    ]
      .filter(Boolean)
      .join(" · ");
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
    const outcome = { updated: 0, skipped: 0, failed: 0, missing: 0 };
    let asked = 0;
    let index = 0;

    results.replaceChildren();
    start.disabled = true;
    stop.hidden = false;
    stop.disabled = false;
    progress.hidden = false;
    stopping = false;

    while (index < codes.length && !stopping) {
      const code = codes[index];
      if (covered.has(normal(code))) {
        index += 1;
        continue;
      }

      asked += 1;
      const left = codes.filter((other, position) => position >= index && !covered.has(normal(other))).length;
      progress.textContent = `${asked} ${word("asked")} · ${codes.length - left} / ${codes.length} ${word("covered")}`;

      const item = row(code);
      const answer = await ask(code);
      fill(item, answer);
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

    progress.textContent = [
      `${asked} ${word("asked")}`,
      `${outcome.updated} ${word("updated")}`,
      `${outcome.skipped} ${word("skipped")}`,
      `${outcome.failed} ${word("failed")}`,
      `${outcome.missing} ${word("missing")}`,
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
        button.textContent = button.dataset.busy;
      }
    });
  });
})();
