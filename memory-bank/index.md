# Memory Bank Index

Context for working on the Stamps Web App. **Five files are live; the rest is history.**

## Read in this order

### 1. `opencode_rules.md`
The rules of the repo: classes instead of loose functions, reuse before writing, the standards of
each layer, and the conventions this project has chosen on top of them.

### 2. `productContext.md`
Why the app exists, who it is for, what it does.

### 3. `techContext.md`
Architecture, the environment (Docker, devcontainer, database) and the technical decisions that are
not obvious from the code.

### 4. `activeContext.md`
Where the work stands today, what to do next, and the **standing decisions** that govern the code —
read this before writing anything.

### 5. `progress.md`
**What is pending**, item by item, and a one-line index of what is done by area. Start here when
you need to choose a task.

### Plans
Three are open: **`user-settings-plan.md`** (E0–E6, the `Settings` and `Profile` entries of
the drawer), **`research-fdc-plan.md`** (D1–D5, first-day covers in DataDesk's research and the
date-group fix; mockup in `mockups/datadesk-research-covers.html`), and
**`sql-console-plan.md`** (S0–S6, DataDesk's read-only SQL console and data explorer with
joins; mockup in `mockups/datadesk-sql-alternatives.html`). The **edit/view mode plan**
closed on 2026-12-23 (ED0–ED7, ED6 skipped by decision) and moved to
`archive/edit-view-mode-plan.md`; its mockup was removed. The **mobile/tablet responsive plan**
closed on 2026-12-22 (M0–M11) and moved to `archive/mobile-plan.md`; its responsive mockups were
removed. A new piece of work gets its plan here while it is being built; when it closes, the plan
moves to `archive/` (the collection valuation closed on 2026-12-03, the stamps transfer and the
valuation's two screens on 2026-12-04).

### `frontend-testing-patterns.md`
How the frontend suite is written: mocking, fixtures, what can and cannot be built without a page.

## `archive/`
Closed work, kept as a record and never needed to start a session: the step-by-step log with every
decision and measurement, the old session log, and the plans of what is finished (DataDesk,
the AI API, the collection screens, the 2026-11-27 release). `archive/README.md` lists them one by
one.

## Rules of the house

- **Every session starts here**, then `activeContext.md`, then `progress.md`.
- **`activeContext.md` holds the present** (a screen or two of text); the moment a decision belongs
  to history it moves to `archive/`.
- **`progress.md` holds the pending work**; the detail of what is done goes to
  `archive/progress-log.md`.
- **Mockups are scaffolding**: they live in `memory-bank/mockups/` only while their screen is being
  built and are deleted when the step closes. On 2026-12-01 all of them went away, the responsive
  set went on 2026-12-22 when the mobile plan closed, and obsolete DataDesk mockups were removed on
  2026-12-22; the git history has them.
- Frontend: **Flet 0.84** (not NiceGUI — that was the old frontend and is gone).
  Backend: Django 6 + DRF.
