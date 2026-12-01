/* The catalogue-price screen.
 *
 * The page is a series with its own two prices and one row per stamp. This
 * script does three things and nothing else: turn what is typed into the change
 * set the server already accepts, walk down the rows from the keyboard, and
 * follow the queue to the next series once the prices are written.
 *
 * No interface text lives here: titles, messages and the URLs come from the
 * `prices-config` JSON the template renders (the rule the workbench and the
 * workspace already follow).
 */
(() => {
  const config = JSON.parse(
    document.getElementById("prices-config").textContent
  );
  const card = document.getElementById("prices-card");
  const inputs = () =>
    Array.from(document.querySelectorAll(".dd-price-input"));
  const errorBox = document.getElementById("prices-error");
  const saveButton = document.getElementById("prices-save");
  const followButton = document.getElementById("prices-save-next");
  const sessionBox = document.getElementById("session-count");
  const sessionValue = document.getElementById("session-value");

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
    const whole = (decimal >= 0 ? text.slice(0, decimal) : text)
      .replace(/[.,]/g, "");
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
  const showPrice = (input) => {
    const parsed = parsePrice(input.value);
    if (parsed.invalid || parsed.value === null) {
      input.value = "";
      return;
    }
    input.value = new Intl.NumberFormat(config.lang || "en", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(Number(parsed.value));
  };

  /** The rows: the series first, then every stamp, each with its baseline. */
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

  /** Every typed price that differs from what the page loaded. */
  const changeSet = () => {
    const changes = new Map();
    const invalid = [];
    inputs().forEach((input) => {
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

  const dirty = () => {
    const { changes, invalid } = changeSet();
    return changes.length > 0 || invalid.length > 0;
  };

  const showError = (text) => {
    errorBox.textContent = text;
    errorBox.hidden = !text;
  };

  const markInvalid = (entries) => {
    entries.forEach((input) => input.classList.add("dd-cell-invalid"));
  };

  const clearMarks = () => {
    inputs().forEach((input) => input.classList.remove("dd-cell-invalid"));
  };

  /* ------------------------------------------------------------------ *
   * Saving
   * ---------------------------------------------------------------- */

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

  /** Writes what is typed and, when asked, walks on to the next series. */
  const save = async (follow = false) => {
    clearMarks();
    showError("");

    const { changes, invalid } = changeSet();
    if (invalid.length) {
      markInvalid(invalid);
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
        const selector = `[data-${change.model}-id="${change.object_id}"] .dd-price-input`;
        document
          .querySelectorAll(selector)
          .forEach((input) => input.classList.add("dd-cell-invalid"));
      });
      const first = (data.rejected || [])[0];
      const message = first && first.errors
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

  const moveTo = (input, offset) => {
    if (!input) {
      return;
    }
    const all = inputs();
    const index = all.indexOf(input);
    const target = all[index + offset];
    if (target) {
      target.focus();
      target.select();
    }
  };

  inputs().forEach((input) => {
    const row = input.closest(".dd-prices-row");
    input.addEventListener("focus", () => {
      document
        .querySelectorAll(".dd-prices-row.is-current")
        .forEach((other) => other.classList.remove("is-current"));
      if (row) {
        row.classList.add("is-current");
      }
      input.select();
    });
    input.addEventListener("blur", () => {
      showPrice(input);
    });
    input.addEventListener("input", () => {
      input.classList.remove("dd-cell-invalid");
    });
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        if (event.ctrlKey || event.metaKey) {
          save(true);
          return;
        }
        // Down to the next stamp, at its first box: the stamp a person is
        // pricing is finished once Enter is pressed.
        const all = inputs();
        const index = all.indexOf(input);
        const nextRowStart = all
          .slice(index + 1)
          .find((other) => other.dataset.target === "stamp" && other.closest(".dd-prices-row") !== row);
        if (nextRowStart) {
          nextRowStart.focus();
        } else {
          followButton.focus();
        }
      }
    });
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

  // The first box that has nothing when the page opens: typing starts there.
  const firstEmpty = inputs().find((input) => input.value === "");
  if (firstEmpty) {
    firstEmpty.focus();
  }
})();
