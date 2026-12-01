/* The catalogue-price screen.
 *
 * The page is a series with one row per stamp and, under them, the series' own
 * two prices — which by default are the sum of what is typed above. This script
 * does four things and nothing else: turn what is typed into the change set the
 * server already accepts, keep the two totals following the stamps (or leave them
 * alone once the editor types one), walk down the rows from the keyboard, and
 * follow the queue to the next series once the prices are written.
 *
 * No interface text lives here: titles, messages and the URLs come from the
 * `prices-config` JSON the template renders.
 */
(() => {
  const config = JSON.parse(
    document.getElementById("prices-config").textContent
  );
  const errorBox = document.getElementById("prices-error");
  const saveButton = document.getElementById("prices-save");
  const followButton = document.getElementById("prices-save-next");
  const sessionBox = document.getElementById("session-count");
  const sessionValue = document.getElementById("session-value");
  const note = document.getElementById("total-note");

  /** The two totals, by column: their state and the sum the server computed. */
  const totals = {};

  let saved = 0;

  const csrfToken = () => {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : "";
  };

  /** A typed price as the server wants it: `4,20` and `4.20` are the same. */
  const parsePrice = (raw) => {
    const text = String(raw || "").trim().replace(/\s|€/g, "");
    if (text === "") {
      return { value: null };
    }
    const lastComma = text.lastIndexOf(",");
    const lastDot = text.lastIndexOf(".");
    let decimal = -1;
    if (lastComma >= 0 && lastDot >= 0) {
      decimal = Math.max(lastComma, lastDot);
    } else if (lastComma >= 0) {
      decimal = lastComma;
    } else if (lastDot >= 0) {
      decimal = lastDot;
    }
    const whole = (decimal >= 0 ? text.slice(0, decimal) : text).replace(/[.,]/g, "");
    const fraction = decimal >= 0 ? text.slice(decimal + 1) : "";
    if (!/^\d*$/.test(whole) || !/^\d*$/.test(fraction) || fraction.length > 2) {
      return { invalid: true };
    }
    const number = Number(`${whole || "0"}.${fraction || "0"}`);
    if (!Number.isFinite(number)) {
      return { invalid: true };
    }
    return { value: number.toFixed(2) };
  };

  /** The same price, written the way the active language writes numbers. */
  const format = (value) =>
    new Intl.NumberFormat(config.lang || "en", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(Number(value));

  const showPrice = (input) => {
    const parsed = parsePrice(input.value);
    if (parsed.invalid || parsed.value === null) {
      input.value = "";
      return;
    }
    input.value = format(parsed.value);
  };

  const all = (selector) => Array.from(document.querySelectorAll(selector));
  const inputs = () => all(".dd-price-input");
  const stampInputs = (field) =>
    all(`[data-target="stamp"][data-field="${field}"]`);

  /* ------------------------------------------------------------------ *
   * The totals: the sum of the stamps, or what the editor typed
   * ---------------------------------------------------------------- */

  /** Sums one column of the table, and says how many stamps are missing. */
  const sumOf = (field) => {
    let total = 0;
    let missing = 0;
    stampInputs(field).forEach((input) => {
      const parsed = parsePrice(input.value);
      if (parsed.invalid || parsed.value === null) {
        missing += 1;
        return;
      }
      total += Number(parsed.value);
    });
    return { sum: missing ? null : total.toFixed(2), missing };
  };

  /** The note under the two totals: what the figure is, or what is missing. */
  const setNote = () => {
    const parts = [];
    const missing = ["mnh", "used"]
      .map((key) => sumOf(totals[key].field).missing)
      .reduce((worst, count) => Math.max(worst, count), 0);

    if (missing) {
      const form = missing === 1 ? config.text.missingOne : config.text.missingMany;
      parts.push(form.replace("%(count)s", String(missing)));
    } else if (totals.mnh.state === "computed" && totals.used.state === "computed") {
      parts.push(config.text.sumOfStamps);
    }

    // Overridden columns offer their way back. The link is built with the column
    // in `data-use-sum` and one listener on the note, because the note is
    // repainted on every keystroke and a listener on the link itself would be
    // lost with it (the click would land on a detached element).
    ["mnh", "used"].forEach((key) => {
      const state = totals[key];
      if (state.state !== "overridden") {
        return;
      }
      const { sum } = sumOf(state.field);
      if (sum === null) {
        return;
      }
      const link = document.createElement("a");
      link.href = "#";
      link.dataset.useSum = key;
      link.textContent = config.text.useSum.replace("%(value)s", format(sum));
      parts.push(link);
    });

    note.replaceChildren();
    parts.forEach((part, index) => {
      if (index > 0) {
        note.appendChild(document.createTextNode(" · "));
      }
      note.appendChild(
        typeof part === "string" ? document.createTextNode(part) : part
      );
    });
  };

  /** Repaints both totals from the table, without touching an overridden one. */
  const update = () => {
    ["mnh", "used"].forEach((key) => {
      const state = totals[key];
      const { sum } = sumOf(state.field);
      state.sum = sum;
      state.label.classList.toggle("is-computed", state.state === "computed");
      if (state.state === "computed") {
        state.input.value = sum === null ? "" : format(sum);
      }
    });
    setNote();
  };

  /* ------------------------------------------------------------------ *
   * The change set
   * ---------------------------------------------------------------- */

  /** One typed box, as the change the server takes. */
  const entryFor = (input) => {
    const baseline = parsePrice(input.dataset.initial).value;
    const current = parsePrice(input.value);
    if (current.invalid) {
      return { invalid: true };
    }
    if (current.value === baseline) {
      return null;
    }
    const row = input.closest("[data-issue-id], [data-stamp-id]");
    return {
      model: input.dataset.target,
      object_id: Number(row.dataset.issueId || row.dataset.stampId),
      patch: { [input.dataset.field]: current.value },
      expected_updated_at: row.dataset.updatedAt || null,
    };
  };

  /** The stamps that differ from what the page loaded. */
  const stampChanges = () => {
    const changes = new Map();
    const invalid = [];
    all('[data-target="stamp"]').forEach((input) => {
      const entry = entryFor(input);
      if (entry === null) {
        return;
      }
      if (entry.invalid) {
        invalid.push(input);
        return;
      }
      const key = `${entry.model}:${entry.object_id}`;
      const known = changes.get(key) || {
        model: entry.model,
        op: "update",
        object_id: entry.object_id,
        patch: {},
        expected_updated_at: entry.expected_updated_at,
      };
      known.patch = { ...known.patch, ...entry.patch };
      changes.set(key, known);
    });
    return { changes: Array.from(changes.values()), invalid };
  };

  /**
   * The series' own prices. A computed one is written when the sum differs from
   * what is stored — that is the whole point of the screen — and an overridden
   * one only when the editor changed it.
   */
  const seriesChange = () => {
    const patch = {};
    ["mnh", "used"].forEach((key) => {
      const state = totals[key];
      const current = parsePrice(state.input.value);
      if (current.invalid) {
        return;
      }
      if (state.state === "computed") {
        if (state.sum !== null && state.sum !== state.stored) {
          patch[state.field] = state.sum;
        }
        return;
      }
      if (current.value !== state.stored) {
        patch[state.field] = current.value;
      }
    });
    return Object.keys(patch).length ? patch : null;
  };

  const changeSet = () => {
    const { changes, invalid } = stampChanges();
    const patch = seriesChange();
    if (patch) {
      changes.push({
        model: "issue",
        op: "update",
        object_id: Number(document.getElementById("prices-card").dataset.issueId),
        patch,
        expected_updated_at:
          document.getElementById("prices-card").dataset.updatedAt || null,
      });
    }
    return { changes, invalid };
  };

  /** What would be lost if the tab left now: a typed price, never a computed one. */
  const dirty = () => {
    const { changes, invalid } = stampChanges();
    const typed = ["mnh", "used"].some((key) => {
      const state = totals[key];
      if (state.state !== "overridden") {
        return false;
      }
      return parsePrice(state.input.value).value !== state.stored;
    });
    return changes.length > 0 || typed || invalid.length > 0;
  };

  /* ------------------------------------------------------------------ *
   * Saving
   * ---------------------------------------------------------------- */

  const showError = (text) => {
    errorBox.textContent = text;
    errorBox.hidden = !text;
  };

  const clearMarks = () => {
    inputs().forEach((input) => input.classList.remove("dd-cell-invalid"));
  };

  const apply = async (changes) => {
    const response = await fetch(config.applyUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      body: JSON.stringify({ changes }),
    });
    return response.json().catch(() => ({ success: false }));
  };

  const save = async (follow = false) => {
    clearMarks();
    showError("");

    const { changes, invalid } = changeSet();
    if (invalid.length) {
      invalid.forEach((input) => input.classList.add("dd-cell-invalid"));
      showError(config.text.invalid);
      invalid[0].focus();
      return;
    }
    if (!changes.length) {
      if (follow && followButton.dataset.next) {
        window.location.href = followButton.dataset.next;
      } else {
        showError(config.text.nothing);
      }
      return;
    }

    saveButton.disabled = true;
    followButton.disabled = true;
    try {
      const answer = await apply(changes);
      const data = (answer && answer.data) || {};
      if (answer && answer.success) {
        saved += 1;
        sessionBox.hidden = false;
        sessionValue.textContent = String(saved);
        inputs().forEach((input) => {
          showPrice(input);
          input.dataset.initial = input.value;
        });
        ["mnh", "used"].forEach((key) => {
          totals[key].stored = parsePrice(totals[key].input.value).value;
        });
        if (follow) {
          window.location.href = followButton.dataset.next || config.backUrl;
          return;
        }
        showError(config.text.saved);
        return;
      }

      (data.rejected || []).forEach((rejection) => {
        const change = changes[rejection.index];
        if (!change) {
          return;
        }
        all(
          `[data-${change.model}-id="${change.object_id}"] .dd-price-input`
        ).forEach((input) => input.classList.add("dd-cell-invalid"));
      });
      const first = (data.rejected || [])[0];
      const message =
        first && first.errors
          ? String(Object.values(first.errors)[0][0] || "")
          : "";
      showError(message || config.text.refused);
    } catch (problem) {
      showError(config.text.failed);
    } finally {
      saveButton.disabled = false;
      followButton.disabled = false;
    }
  };

  /* ------------------------------------------------------------------ *
   * Keyboard: the whole point of the screen
   * ---------------------------------------------------------------- */

  inputs().forEach((input) => {
    const row = input.closest(".dd-prices-row");
    input.addEventListener("focus", () => {
      all(".dd-prices-row.is-current").forEach((other) =>
        other.classList.remove("is-current")
      );
      if (row) {
        row.classList.add("is-current");
      }
      input.select();
    });
    input.addEventListener("blur", () => {
      showPrice(input);
      update();
    });
    input.addEventListener("input", () => {
      input.classList.remove("dd-cell-invalid");
      if (input.dataset.target === "issue") {
        const key = input.dataset.field === "market_value_mnh" ? "mnh" : "used";
        const state = totals[key];
        const parsed = parsePrice(input.value);
        state.state =
          parsed.value !== null && parsed.value === state.sum
            ? "computed"
            : "overridden";
      }
      update();
    });
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") {
        return;
      }
      event.preventDefault();
      if (event.ctrlKey || event.metaKey) {
        save(true);
        return;
      }
      const index = inputs().indexOf(input);
      const next = inputs()
        .slice(index + 1)
        .find(
          (other) =>
            other.dataset.target === "stamp" &&
            other.closest(".dd-prices-row") !== row
        );
      (next || followButton).focus();
    });
  });

  // `mousedown`, not `click`: the note is repainted on every keystroke and on the
  // blur that the click itself causes, so by the time `click` would fire the link
  // has already been replaced and the event lands on a detached element.
  note.addEventListener("mousedown", (event) => {
    const link = event.target.closest("[data-use-sum]");
    if (!link) {
      return;
    }
    event.preventDefault();
    const state = totals[link.dataset.useSum];
    const { sum } = sumOf(state.field);
    if (sum === null) {
      return;
    }
    state.state = "computed";
    state.input.value = format(sum);
    update();
  });

  saveButton.addEventListener("click", () => save(false));
  followButton.addEventListener("click", () => save(true));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      save(true);
    }
  });

  window.addEventListener("beforeunload", (event) => {
    if (dirty()) {
      event.preventDefault();
      event.returnValue = config.text.dirty;
      return config.text.dirty;
    }
    return undefined;
  });

  /* ------------------------------------------------------------------ *
   * Start
   * ---------------------------------------------------------------- */

  ["mnh", "used"].forEach((key) => {
    const label = document.querySelector(`[data-total="${key}"]`);
    totals[key] = {
      field: key === "mnh" ? "market_value_mnh" : "market_value_used",
      input: label.querySelector(".dd-price-input"),
      state: label.dataset.state === "overridden" ? "overridden" : "computed",
      stored: parsePrice(label.querySelector(".dd-price-input").dataset.stored).value,
      sum: null,
    };
    totals[key].label = label;
  });

  update();

  // The first stamp that has nothing when the page opens: the work starts there.
  const firstEmpty = all('[data-target="stamp"]').find(
    (input) => input.value === ""
  );
  (firstEmpty || all('[data-target="stamp"]')[0] || followButton).focus();
})();
