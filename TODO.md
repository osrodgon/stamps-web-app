# TODO

Pending tasks and ideas for the application, backend or frontend.

All entries are written in English, even when a task or idea is described in
another language. Use `- [ ]` for open items and `- [x]` when done. Keep each
item short and specific; add context or acceptance notes under it when useful.

## Frontend

- [x] **Edit mode / view mode toggle (done 2026-12-23):** view mode is the default; the drawer
      `MODE` section and Settings `MODE` card switch editing on demand, with collection and detail
      editing controls gated and guarded. Plan archived at
      `memory-bank/archive/edit-view-mode-plan.md`; mockup removed.
- [ ] **Mobile performance follow-up (pending):** parallelize the series/detail API
      loads and cache conditions/locations; decode thumbnails with
      `cache_width`/`cache_height`; consider static-asset caching in the service
      worker and a lower `FLET_SESSION_TIMEOUT`.
- [x] **Mobile loading feedback (done 2026-12-28):** `LoadingFeedback` adds a pinned
      top progress bar plus a spinner chip on phones/tablets while requests run, and
      write buttons show a busy spinner; desktop keeps the existing fade/bar rule.
- [ ] **Mobile animation fluidity:** scroll and drawer animations feel less smooth
      than native apps on real phones. Investigate Flet WebSocket round-trips, remove
      redundant/double page updates after `drawer.toggle()`, drop `animate_size` and
      hover updates on touch, add `cache_width`/`cache_height` and thumbnails, simplify
      card shadows/opacity, virtualize list rows/tune batch size and scroll interval,
      test `CANVAS_KIT`/`SKWASM` renderer and local asset/PWA caching, and parallelize
      initial screen loads.
- [ ] **Full dark theme:** replace hardcoded light surfaces and inks with semantic
      theme tokens across screens, dialogs and inputs, then switch from
      `ThemeMode.LIGHT` to `ThemeMode.SYSTEM`.
- [x] **Installable PWA shell (done):** custom manifest, icon set, PWA metadata
      and network-first service worker in `frontend/assets/`.
- [ ] **PWA production check:** serve the public frontend over HTTPS so browsers
      offer the install prompt; verify the installed shell on Android Chrome and
      iOS Safari.
- [x] **Series list density on wide screens (done 2026-12-23):** option B compact cards (3
      columns ≥1400 px, 2 at 1024–1399 px) with the pill as progress (`3 de 6 · Faltan 3` /
      `5 de 5 · Completa`); current single card below 1024 px; mockups removed.
- [x] **Mobile series detail info (done 2026-12-23):** phones/tablets show only `País` and
      `Tipo de sello` in a compact card; `Ficha completa ›` opens the full record in a bottom
      sheet. Desktop keeps the full specs grid; mockups removed.
- [ ] **Collection card collage:** decide how many stamps to show (alternatives in
      `memory-bank/mockups/collections-collage-alternatives.html`) and implement the
      chosen layout.
- [ ] **B3b-2 series screen sizes:** add a numbered paginator, set the `h1` to
      26 px and raise the meta line one size.
- [ ] **Catalogue browser:** add a browser with "Select All in Series" (today the
      Add stamps dialog works one stamp, one series or one year at a time).
- [ ] **Language selector in settings:** let users choose Spanish or English from
      the Settings screen and persist the preference.
- [ ] **Editable profile:** from the Profile entry of the menu/settings, let users:
      - [ ] Change their password
      - [ ] Change their username
      - [ ] Change their personal details
- [ ] **User settings and profile:** implement the two drawer entries
      (`Settings`: language and rows per page; `Profile`: editable account details
      as above, persisted via `config_api` scoped by the JWT). Plan:
      `memory-bank/user-settings-plan.md`.
- [ ] **Frontend test debt:** unit tests exist for the auth components/pages and
      collections page; the remaining work is integration coverage for the Flet
      `_values` descriptor issue.
- [ ] **Frontend code quality:** fix pre-existing LSP type errors and add type
      hints to the remaining untyped functions.

## Backend

- [ ] **JWT validation on later requests:** validation currently runs only on the
      first page load; add API-level checks where needed.
- [x] **AI API inside DataDesk (done):** implemented in R0–R6: `/datadesk/research/`
      shows the evidence and applies supported changes through the change set;
      the pipeline lives in `ai_api/services/research.py`.

### DataDesk

- [ ] **S31 Backups screen:** list `backups/`, run a backup in a chosen mode and
      download it; ensure dumps survive container deploys (download or volume).
- [ ] **S32 Restore flow:** pre-restore dump, maintenance mode (503 for the rest of
      `/datadesk/`), `clear_data` + `loaddata` + sequences, typed confirmation, and
      only `stamps`/`full` modes in the panel.
- [ ] **S34b workbench footer and wording:** show the real total from the server,
      translate or replace the Tabulator pager buttons in Spanish, and rename the
      text from "issues" to "series" (URLs, templates and model names stay).
- [ ] **`?rows=N` on `mode=new`:** read `rows` from `request.GET` and clamp it into
      `NewRowSettings()` in `views/workspace.py`.

## Decisions

- [ ] **Fate of the Flet admin screen (`/stamps`):** decide whether to remove it
      once DataDesk is enabled in production, keeping shared components
      (`IssueHeaderSection`, `IssueSpecsGrid`, `TablePagination`, `ActionIcon`).

## Ideas

- [ ] Add new feature ideas, explorations or improvements here with the same
      checklist format.
