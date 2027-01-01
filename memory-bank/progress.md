# Progress Tracker

**Pending work first.** Everything that is done lives at the bottom as a one-line index; the
detail — decisions, numbers, what broke and why — is in `archive/progress-log.md`.

Suites at the last run (2027-01-01): **backend 2.433 · frontend 1.685**. The tree is uncommitted.

The user-facing backlog of pending tasks and ideas is `TODO.md` at the repo root (kept in English).

---

## Pending

### Theme

- [ ] **Full dark theme** (not started): the app is pinned to `ThemeMode.LIGHT` so a dark phone no longer mixes dark Material text/buttons with light cards. A real dark mode needs semantic color tokens across screens, dialogs and inputs before switching to `ThemeMode.SYSTEM`.

### DataDesk (`backend/datadesk/`)

DataDesk is finished and in use except for the items below. Plan and its implementation log:
`archive/datadesk-implementation-plan.md`.

- [ ] **S31 — Backups screen** (planned 2026-11-20): `POST /datadesk/backup` already runs
      `stamps_db_backup` in `stamps` mode. What is missing is the place: list what is in
      `backups/`, run one with a mode, download it. The dumps live inside the container
      (`BACKUP_DIR = BASE_DIR/backups`), so without download — or a volume in the production
      compose — they die on the next deploy. Real size: 11.6 MB / 12.763 objects for `stamps`,
      24 KB / 126 for `system`.
- [ ] **S32 — Restore with maintenance and a prior dump** (planned 2026-11-20): any real restore
      is pre-restore dump → maintenance mode (503 for the rest of `/datadesk/`) → `clear_data` +
      `loaddata` → sequences, with a typed confirmation, and only `stamps`/`full` in the panel
      (`system` resurrects closed sessions and a revoked API key). Two facts measured since:
      `loaddata` **does** reset the sequences in Django 6, and the content types have to be
      deleted before loading a `system` dump that carries their pks — see D5b in the log.
- [ ] **S34b — The workbench footer says the real total, and the word is "series"**: the footer
      says "Showing 1-100 of 2600 rows" while the counter says 2540, because Tabulator derives the
      total from pages × size in remote pagination and the endpoint's `total` never reaches it;
      the pager's `First/Prev/Next/Last` are the library's and stay English in Spanish; and the
      entity is *issues* in the menu and the counter while everything else says *series*. Plan:
      send the footer sentence from the server, translate or replace the four buttons, rename the
      text only (not the URL, not the template names, not the model).
- [ ] **`?rows=N` on `mode=new` does nothing**: `NewRowSettings()` is built with no arguments in
      `views/workspace.py`, so the control always shows 4. Fix is reading `rows` from
      `request.GET` and clamping it into the settings. Found while checking S29.

- [ ] **Run the colour cleanup in production** (2026-12-30): after deploying the split fix,
      run `manage.py datadesk_split_colors` (dry-run) and then `--apply`. The production dump
      has 20 compound `Color` rows used by 23 stamps; all split parts already exist.

### Frontend performance

- [ ] **Mobile animation fluidity** (added 2026-12-28, tracked in `TODO.md`): real phones
      feel less smooth than native apps on scroll and drawer animations; investigate Flet
      WebSocket round-trips, redundant updates after `drawer.toggle()`, `animate_size`/hover
      updates, image decode size, card shadows, list virtualization/batch size, renderer
      choice, asset/PWA caching and parallel initial loads.
- [ ] **Mobile performance follow-up** (2026-12-24): parallelize the series-page
      (collections/valuation/years/series) and detail-page (conditions/locations/issue)
      loads and cache conditions/locations; decode stamp thumbnails with
      `cache_width`/`cache_height`; consider static-asset caching in the service
      worker and a lower `FLET_SESSION_TIMEOUT` for production.

### Collections screens

- [ ] **Collection card collage — more than 3 stamps** (mockups 2026-12-18): alternatives in
      `memory-bank/mockups/collections-collage-alternatives.html` (3×3 overlapping strips,
      2×4 mosaic, long 5-stamp strip, hero + 2×3). Awaiting the user's choice before building.
- [ ] **B3b-2 — the three sizes the series screen still owes the design** (deferred 2026-11-27 on
      purpose, revisit with real data): a **numbered paginator** (`TablePagination` is the house
      one, only dressed as a card today), the `h1` at **26 px** instead of 24
      (`FONT_SIZE_HEADING`), and the meta line one step bigger. None of the three blocks using the
      screen.
- [ ] **Catalogue browser with "Select All in Series"** — out of scope so far. What exists today
      is the "Add stamps" dialog (one stamp, one series, one year).

### Labels in small caps (2026-12-02)

The house rule says labels wear the caps; they are moving from `.upper()` to real small
capitals, which only the font can do (Flet exposes no `font_features`).

- [x] **F1 — the faces, built and committed**: `Roboto-SmallCaps-Regular/Bold.ttf` in
      `frontend/assets/fonts/`, the same Roboto with `smcp` baked into the `cmap` by
      `tools/make_small_caps.py`, subset to Latin-1 (29 KB each). Only `smcp`, never `c2sc`: the
      capital keeps its size and the rest of the word rises to the small capitals — with both
      features every letter ends at the same height and the label reads as a flat line of tiny
      capitals, which is not the look. Seven tests in `test_small_caps_fonts.py`: both weights,
      the lowercase above its old height and under the capital, accents included, no `GSUB`
      left, the family named `Roboto SmallCaps`, the declared range present, and every character
      of both catalogues covered. Frontend **1057**.
- [x] **F2 — registered**: the two paths in `settings.py` (`FONT_SMALL_CAPS`,
      `FONT_SMALL_CAPS_BOLD`, beside the other font files) and the two families in
      `page.fonts`; the names the labels will ask for and the tracking (0.3, small capitals read
      tighter than capitals) live in `components/constants.py` as `FONT_FAMILY_SMALL_CAPS`,
      `FONT_FAMILY_SMALL_CAPS_BOLD` and `LABEL_LETTER_SPACING`. The size stays `FONT_SIZE_XS`
      (12). Two tests in `test_main` (the families are registered under the names the constants
      give, and every registered font is a file in `assets/`). Frontend **1059**.
- [x] **F3 — the component**: `components/text/label_text.py` (`LabelText`, a `ft.Text` at 12 with
      the small-caps family and 0.3 of tracking, `bold=True` for the bold face, and
      `LabelText.style()` for a field that paints its own label). `FieldStyle.label_style` now
      defaults to `LabelText.style()` through `default_factory`, so the house `TextField` and
      `Dropdown` wear it without being asked; `APP_HEADER` keeps its grey label. Checked in Flet
      in Chromium (a probe app, not the suite): the family paints small caps in a `LabelText`, in
      a bold label, and in the floating label of a field and a dropdown. 13 tests, frontend
      **1072**. *Found on the way*: `page.fonts` did nothing in a standalone probe until the app
      passed an absolute `assets_dir` — the real `main.py` already does.
- [x] **F4 — the 27 label sites**: the `.upper()` is gone from the stamp card (10), the specs
      grid (6), the summary band (4), the table header (2, now `LabelText(bold=True,
      color=WHITE)`), the stamp dialog (1), the stamp form (1) and the series filters (3); the
      fields just stop uppercasing and inherit the label from the house preset. Buttons, the
      `EN`/`ES` toggle and the option values keep their case. The labels of the admin's detail
      grid lose `Roboto-Black` (there is no Black small-caps face) and wear bold at 14.
- [x] **F5 — tests and the screen**: the tests that pinned `.upper()` rewritten as "the text is
      what the catalogue writes" plus, in the summary band, a pin that the label wears
      `FONT_FAMILY_SMALL_CAPS`. Checked in the running app (a local `main.py` against a check
      backend, mock login, a collection of three stamps): the collections overview, the series
      list at 1440 and 1024, and the series detail, with the band, the filters, the specs grid,
      the table header and the copy labels all in small capitals and no `.upper()` left in the
      frontend outside the buttons. Frontend **1072**; the test user, its collection and the check
      container were removed afterwards.

- [x] **F6 — the tests of the sizes the screen asked for**, after reviewing it: the labels went
      from 12 to 14 (`LabelText`'s default, and `LabelText.style()` follows, so a field's label is
      14 too), the filter card's four labels are `GREY_500` small caps,
      the pills of the completion row put both the word and its count at 14 (the count bold), and the meta line of
      a collection card and the counter of the overview wear the label face. Pinned by five tests,
      plus a guard that walks `components/` and `pages/` and fails if any label uppercases again —
      the only `.upper()` left is the buttons and the `EN`/`ES` toggle. Frontend **1077**.

### Settings and profile

- [ ] **User settings and profile — the two dead entries of the drawer** (planned 2026-11-28,
      option A: `Settings` with language and rows per page, `Profile` read-only, both persisted in
      `config_api` scoped by the JWT). The plan is live and is the only plan still in
      `memory-bank/`: **`user-settings-plan.md`**, steps E0–E6.

### Decisions to take

- [ ] **Decide the fate of the Flet admin screen** (`/stamps`): it covers what DataDesk covers
      (create, edit, add, delete, colours, clone, audit) but slower and with no history — some
      ~4.100 lines plus their tests. Recommendation: remove it in its own step once DataDesk is
      enabled in the deployment, keeping the shared components (`IssueHeaderSection`,
      `IssueSpecsGrid`, `TablePagination`, `ActionIcon`). Leaving it means catalog editing depends
      on DataDesk being switched on.

### Test debt and code quality

- [ ] Tier 6 auth components (`login_card`, `signup_card`) — deferred: the `ft.Container._values`
      issue needs an integration test.
- [ ] `login_page`, `signup_page`, `collections_page` — deferred: the `ft.View` `_values`
      descriptor issue.
- [ ] Fix the pre-existing LSP type errors in the frontend code.
- [ ] Add type hints to the remaining untyped functions (rule #2).

### Known gaps

- [ ] **JWT validation runs on the first page load only**; API-level checks are still TBD.
- [ ] In this devcontainer the **headless Chromium paints no Flutter images**, so a screen is
      checked with grey-box probes, real data and the app running — not with a screenshot of the
      stamp pictures.

---

## Done — index by area

### Batch research previews changes before applying (2027-01-01)

The “A list of series” card now previews every line instead of applying while
walking. `ResearchOneJsonView` accepts `preview: true` and returns `preview.facts`
(all series fields the research brings, with current/incoming/ticked — existing
values unticked so they are only overwritten if chosen), `preview.stamps`
(label, current, incoming), and `preview.covers`/`preview.proofs` (optional,
unticked), plus a one-hour cached token; no lookups are resolved and nothing is
written. `research.js` shows the fields, stamps, covers and proofs with checkboxes
and an `Apply selected` button; sending the token with the selected
`facts`/`stamps`/`covers`/`proofs` writes those through `apply_changes` and
`OfferCommit` (the shared cover/proof series creator). The actions row (Stop,
Apply selected, Research the list) lives outside the forms, so it stays visible
in *By Fesofi range* mode too. The progress line shows a spinner and
`Researching…` / `Working…` while waiting for the backend, and the current row
says the same; the single-research buttons wear the same spinner. Spanish
catalogue compiled; tests in `datadesk/tests/test_research.py`; backend
**2.433** green, `check` clean.

### Research proof details from filatelia (2026-12-31)

`ProofDetails` (`ai_api/sources/filatelia.py`) reads each proof product's HTML
description into the proof row: narrative `description` and technical `print_type`
(` y ` → ` + `), `printer` (`F.N.M.T.` → `Fábrica Nacional de Moneda y Timbre`),
`total_printed`,
`perforation` and `format`. `ProofOffers.payload()` writes the general description
(existing covered series, then research description, then the proof text),
technical fields and `note` (`Formato: …`) onto the created series, and each proof's
narrative onto its stamp. Tests in `test_filatelia.py` and `test_research.py`;
backend suite **2.428** passed.

### Research colour splitting and cleanup (2026-12-30)

Research writes compound source colours such as `Azul cobalto y oro` as separate
`Color` rows: `ColorNames` (`colors_api/services.py`) parses commas/semicolons and
Spanish `y`/`e`, folds duplicates and keeps `Multicolor*`, `Policrom*` and
`Cuatricomía` whole. `Creation`/`Proposal` write the full list of colour ids and
show the separated names; collection ingest and CSV import reuse the parser.
`datadesk_split_colors` (dry-run / `--apply`, audited) moves stamps from existing
compound rows to the individual colours and deletes the compound row. Dry-run
against the production dump: 20 rows, 23 stamps, all parts already exist. Backend
**2.425** · frontend **1.685** green.

### Drawer caption and series page size (2026-12-28)

Removed the explanatory caption from the drawer MODE switch (compact 44 px tile; Settings
keeps its explanation). The series list now defaults to 9 per page and offers `9, 15, 30, 50`
(`CollectionListState.size` default 9, `CollectionSeriesPage.PAGE_SIZE=9`).

### DataDesk proxied through the frontend origin (2026-12-28)

`core/datadesk_proxy.py` wraps the exported Flet ASGI app in `FrontendApp` and forwards
`/datadesk/` plus `/static/datadesk/` to `stamps-backend:8000` over the Docker network,
preserving cookies, CSRF/origin headers, redirects and multiple `Set-Cookie` headers.
Flet remains the fallback for `/`, `/ws` and its assets; the service worker excludes
DataDesk paths and bumps its cache to v2. `main.py` serves the wrapper through uvicorn;
`httpx` added to frontend requirements. Tests: `test_datadesk_proxy.py` and
`test_pwa_assets.py`; frontend suite **1.684** green.

### DataDesk collection users module (2026-12-28)

`/datadesk/users/` manages `UserCollection` accounts from DataDesk: list, create, edit,
reset password, toggle active and delete with confirmation. `datadesk/users.py` centralises
forms, password hashing, `UserToken` invalidation on security changes, self/last-admin guards
and cascade impact counts. Dashboard links to the module; EN/ES catalogues compiled and no
migrations. 19 tests in `datadesk/tests/test_users.py`, plus i18n/layout/dashboard checks
(107 targeted tests green).

### Mobile loading feedback (2026-12-28)

`LoadingFeedback` (pinned top bar + spinner chip on phones/tablets) is wired into
`StandardPage.show_loading` and all four collection screens; desktop keeps the existing
fade/bar behavior. `BusyButton` shows a spinner inside write buttons and disables them:
collection create/rename/delete, remove series, and add copies/series/stamp/year dialogs;
the series detail also shows the mobile overlay while saving/adding/removing a copy.
Tests: `test_loading_feedback.py`, `test_busy_button.py`, and collection page/shell tests;
frontend suite **1.677** green.

### DataDesk is desktop-only (2026-12-28)

`MobileClient` (`datadesk/devices.py`) detects mobile/tablet User-Agents and the
`Sec-CH-UA-Mobile` hint. `DataDeskGateMiddleware` renders `datadesk/mobile_only.html` with a
translated notice that DataDesk is only available on a computer and that mobile screens are too
small, plus a translated "Back to login" button to `DATADESK_FRONTEND_LOGOUT_URL`; logout remains
reachable and JSON callers get a 403. Catalogues EN/ES compiled; 8 tests in
`datadesk/tests/test_mobile.py` (mobile login, staff mobile, client hint, desktop, Spanish, back
to login, logout, JSON).

### Admin frontend login hands off to DataDesk (2026-12-27)

An admin (`UserCollection.is_admin=True`) signing in to the Flet frontend — or reloading `/` with
an admin session — is sent to DataDesk through a one-time SSO ticket instead of the Flet admin.
`backend/datadesk/sso.py` validates the JWT (`CurrentUser`), issues a 60 s single-use ticket in
the shared cache, and on `/datadesk/sso/<ticket>/` consumes it, maps the public admin to a Django
staff user with the same username (audit actor) and opens the session. `POST /datadesk/sso/ticket`
and the ticket login route bypass the gate and CSRF but enforce their own auth; all other paths
stay staff-only. The frontend (`core/data_desk.py`, `AuthService.data_desk_ticket`,
`settings.DATADESK_BASE_URL`) navigates the same browser tab via `UrlLauncher`, with the login
error notification on failure. An SSO session is marked in the Django session and its
DataDesk sign-out redirects to `DATADESK_FRONTEND_LOGOUT_URL` (default `/logout`, local
`http://localhost:8080/logout`); the frontend handles `/logout` on startup by clearing its
saved session and showing login. Loading `/logout` directly clears the session and calls
`push_route('/login')` (the browser URL moves to the login route instead of keeping `/logout`
with a blank page); the admin SSO redirect builds a login fallback instead of returning with no
view. A regular DataDesk logout still goes to `/datadesk/login/`. An SSO sign-out also deletes
the public `UserToken`, so a saved frontend JWT cannot log the admin straight back in. `LoginCard`
drops the browser autofill hints, and `LoginPage` forces both fields empty shortly after mount
(sentinel then blank patch) while the page loads and once after first field focus, to clear
autofill that arrives on mobile. Explicit `/login` and `/logout` (with/without trailing slash)
startup routes are respected without admin auto-SSO. Tests: `datadesk/tests/test_sso.py` (19) and
`frontend/tests/test_data_desk_entry.py`, `test_auth_pages.py`, `test_main.py`; suites
**backend 2.374 · frontend 1.677** green.

### Mobile scroll performance (2026-12-24)

`CollectionSeriesPage._on_scroll` and `CollectionValuationPage._on_scroll` now call
`ft.context.disable_auto_update()` so Flet stops diffing and patching the page on every scroll
event, and their `ListView`s report scroll every `SCROLL_EVENT_INTERVAL = 150` ms instead of
Flet's 10 ms default. Local probe: six touch flings went from 83 events / 84 server messages /
1.20 s CPU to 29 events / 1 message / 0.03 s CPU. Tests added in
`test_collection_series_page.py` and `test_collection_valuation_page.py`; frontend **1.653 passed**.
Confirmed much smoother in production (CPU 0.20/1.00, memory 128M/256M, `LOG_LEVEL=ERROR`).

### Mobile series detail basic info and full-record sheet (2026-12-23)

On phones/tablets the series detail now shows a compact `IssueInfoCard` with only `País` and
`Tipo de sello` and a `Ficha completa ›` link; the full catalogue record (eight specs plus
description) opens in a `FormSheet` bottom sheet with `Hecho`. `FormSheet` is the shared bottom
sheet extracted from `CollectionFiltersSheet` (custom title, form, Done). Desktop keeps the full
`IssueSpecsGrid` inline. `CollectionIssuePage` swaps the info card in its compact layout and closes
the sheet when resizing to desktop. Chromium checked at 390 (card and open sheet); frontend
**1.651 passed**. Mockups removed at close-out.

### Mobile series list scroll restore (2026-12-23)

The mobile/tablet series list now keeps its vertical scroll when returning from a series detail
(or valuation): `CollectionListState.scroll` travels in the back route, `_on_scroll` records the
ListView offset even when no more batches are loading, and the first restored batch scrolls back
after Flutter has painted it (`RESTORE_SCROLL_DELAY = 0.12`). `_rows_list` sets
`build_controls_on_demand=False` (only five fixed children) so Flet's `scroll_to` is effective.
Verified in Chromium at 390 from `?loaded=40&scroll=500`; frontend **1.643 passed**.

### Phone series band and filter sheet (2026-12-23)

On phones the series summary band keeps its stat sublines always visible (the Details toggle is
gone) and no longer shows the All/Open/Complete pills: all filters — name/year/sort plus the
completion pills — live in `CollectionFiltersSheet`, and the Filters link counts the completion
filter among active hidden filters. `CollectionSummaryBand.show_filters` and `_paint_body` hide
the filter host/rule on phone; resizing moves the shared controls back to the band on
tablet/desktop without duplication. Chromium checked at 390 (band and open sheet); frontend
**1.638 passed**.

### Series list density and pill progress (2026-12-23)

The collection series list now uses a responsive grid of compact `IssueProgressCard`s: **3
columns from 1400 px**, **2 columns from 1024 px**, and the current single card below 1024 px.
The progress bar, percentage and separate progress text are gone: the pill is the only progress
indicator (`5 de 5 · Completa` in green, `3 de 6 · Faltan 3` in amber, with the count bold).
Grid cards use the original 104 px thumbnail, pill between identity and the `Pagado` / `Catálogo (MNH)` footer
with a hairline, and the edit-mode bin as a 44 px action. Added `Breakpoints.SERIES_GRID` (1024),
`Viewport.series_columns`, `CollectionSeriesPage.CARD_COLUMNS` and reflow on those thresholds in
`handle_resize` / `StandardPage.apply_viewport`; added the `collections.progress_short` locale key
in English and Spanish. Chromium checked at 1440, 1024 and 390 (Spanish) without console errors;
frontend **1.639 passed**. Mockups removed at close-out.

### Edit/view mode (ED0–ED7, 2026-12-22 → 2026-12-23)

View mode by default with an edit toggle in the drawer's MODE section and Settings' MODE card.
`EditMode`/`EditModeStorage` persists `stamps_app.edit_mode` (reset on logout, loaded before the
first route); `StandardPage.set_edit_mode` repaints in place, keeps the drawer open, syncs both
switches and notifies. Overview, series list and series detail hide/restore create, rename,
delete, add, remove and copy actions with defensive write/dialog guards; valuation stays
read-only. ED6 (admin `/stamps`) skipped by decision; DataDesk untouched. Drawer matches the mock
(tile, hairlines, active tint, shorter caption) and closes on outside clicks on desktop and
mobile. **Chromium matrix** at 390×844, 768×1024, 1024×768 and 1440×900 in English and Spanish
(40 screen/viewport/language combinations) with zero console errors; ED0 slow-motion animation
checked. Frontend **1.621 passed**. Plan archived: `archive/edit-view-mode-plan.md`; mockup
removed.

### Swipe between series on touch detail (2026-12-22)

On phones/tablets the series detail is wrapped in a `GestureDetector`: swipe left for the next series, right for the previous one (64 px threshold), ignored while editing a copy or while a dialog is open. The gesture handlers stay wired and `_can_swipe` turns them off on desktop; arrows and keyboard remain. Frontend **1.525 passed**; verified touch and mouse swipes in Chromium at 390 px.

### Valuation table fixed headers on every viewport (2026-12-22)

The valuation series and stamps tables now keep their column header outside the vertical `ListView` on desktop too, using the same fixed-width horizontal scroller as phones/tablets; rows scroll while the header stays put. Frontend **1.516 passed**; verified in Chromium at 1440 while scrolling.

### Scrollbars and installable PWA (2026-12-22)

Collection lists (overview, series, valuation, detail) use `ScrollMode.AUTO`; `Viewport.scroll_gutter` is 0 on every viewport, so cards use the full content width and align with the bands above them while the scrollbar only appears during scrolling. The web shell has its own `assets/manifest.json` (`Coleccionables`, standalone, theme `#1e2b3c`), icon set (any/maskable/apple-touch/favicon), PWA metadata in `assets/index.html` and a network-first `assets/service-worker.js`; Flet's self-unregistering stub is replaced by this worker. `APP_NAME` is `Coleccionables`. Frontend **1.514 passed**; Chromium verified the manifest and active service worker. Public deployment needs HTTPS for installability; the app remains online (live websocket).

### Mobile series header and light theme follow-up (2026-12-22)

On phones the series summary band is compact (sublines always visible, smaller ring/padding, valuation bar link inside it) and **all** filters — name/year/sort plus the All/Open/Complete pills — live in `CollectionFiltersSheet`, a bottom sheet whose shared controls move back to the band on resize; the Filters link counts active hidden filters including the completion pill. Tablet/desktop keep the full grid and valuation bar. Later phone band follow-up (2026-12-23) removed the Details toggle and moved the pills into the sheet. `configure_page` pins `ft.ThemeMode.LIGHT` until a full dark palette exists. Frontend **1.638 passed** after the follow-up.

### Mobile and tablet responsive frontend (2026-12-21 → 2026-12-22)

M0–M11 complete; plan archived as `archive/mobile-plan.md`. Responsive below `xl` (viewport shell, auth/404, cards/summary/filters, incremental series and valuation lists, single-scroll detail, dialogs with `DialogSize`, 44 px `TouchTarget`s, fixed valuation headers, 8/12/16 scroll gutters); desktop unchanged and admin `/stamps` desktop-only per D2. M11 real-data Chromium matrix at 360×800, 768×1024, 1024×768, 1440×900 plus both languages in tests/probes; 360 valuation card density adjusted; responsive mockups removed. **Frontend 1.484 passed**.

### Covers and proofs write Sin valor facial (2026-12-19)

`RelatedSeriesOffers.payload` writes `Sin valor facial` for the stamps of a created first-day
cover or proof series, since they genuinely have no face value; regular stamps without one keep
`Falta valor facial`. 5 tests in `datadesk/tests/test_research.py` updated.

### Official proofs in research (2026-12-18)

`FilateliaCatalogue.proofs` reads `filatelia.online` category 114 by year, keeps
`Prueba Oficial de Artista` / `Prueba Oficial de Lujo` (plus generic official proofs),
extracts `PO<number>` (multi-number proofs like `PO12/13`), issue date and title, and
matches by date or by name/motives. The research answer carries `proofs`; DataDesk's
proofs table offers them always unticked (same for first-day covers: never created by
default), and creates only the ticked ones with the covered series' name/date as their
own series, one stamp per proof, type `Prueba de artista`/`Prueba de lujo`. `ai_api` 373 and `datadesk` 877 green.

### Research code matching without Fesofi/Edifil mixing (2026-12-18)

`SeriesMatch.__requested` only tries `edifil_code` when the research answer does not
identify the asked code as a Fesofi code; Fesofi 3222 (21 April 1992) no longer matches
Exfilna 92's Edifil 3222 (9 October), so the panel offers a new series. 2 tests,
`datadesk/tests/test_research.py` green (106 passed).

Dates are the day the step closed. Detail (files, decisions, measurements, what broke) is in
`archive/progress-log.md`.

### Database vacuum command (2026-12-17)

`manage.py stamps_db_vacuum` runs `VACUUM (ANALYZE);` on PostgreSQL (plain `VACUUM;`
on SQLite). `--full` rewrites tables with `VACUUM (FULL, ANALYZE);`: interactive
confirmation, or `--noinput --yes`; refuses inside a transaction or without
autocommit. 8 tests, backend **2.335**.

### Covers as one series and editable creation in research (2026-12-17)

`CoverOffers.payload(codes)` builds one series for all ticked first-day covers of a series (one
stamp per cover, name/date of the covered series, cover stamp type, Spain), skipping covers
already in the catalogue or not offered; the view creates it with one `create_series` call/commit.
The creation panel makes series facts and stamp rows editable inputs (`fact_<key>`,
`stamp_<n>_<field>` for name, description, face value, colour and prices); `Creation.from_post()`
reads the overrides, resolves lookups via `LookupResolver`, validates date and numeric prices
(re-rendering with the typed values on error) and uses the edited name/date for duplicate and
missing checks. 9 tests, backend **2.327**; `.po`/`.mo` updated.

### Lookup duplicates and research stamp type (2026-12-17)

`create_lookup` now reuses an existing lookup row ignoring case (`__iexact`) and saves a new
text lookup with its first letter in uppercase, so research's `negro`/`sello` no longer create
`Negro`/`negro` or `Sello`/`sello` pairs. Research fills a missing `stamp_type` with `Sello`
after `check_support` (the sources have no type slot; a specific supported type is kept).
`manage.py datadesk_merge_lookups [keys] [--apply]` finds rows that differ only by case or
spacing and, with `--apply`, merges each into the most-used row (capitalised on ties, then
oldest) using `merge_lookups` — references moved, system audit entry, source deleted.
12 tests, backend **2.318**.

### DataDesk — DB maintenance app (2026-11-18 → 2026-11-22)

Internal app at `/datadesk/` behind `DATADESK_ENABLED`, server-rendered (Django templates + HTMX +
Alpine + Tabulator), staff login with throttling, English and Spanish.

S1–S38 done: skeleton and mount · vendored assets · auth · i18n · `updated_at` · audit trail ·
lookup registry and read layer · workbench · performance check · workspace read-only · pictures and
colour chips · `mode=new` · write core · the series form · change set, undo and drafts · review
panel and batch commit · creating a series · clone and delete · typed lookup fields · lookups screen
with merge · dashboard queues · activity log and revert · close-out · visual waves S23–S28 (rings,
type scale, stamp delete, new reference row, moving between series, polishing) · S29–S38 (picture
pane, "see affected series", the window fitting again, adding a stamp to a series, formats,
colours in the pane, the order inside a date, one control look, our own calendar). And the search
(2026-12-04): the workbench, the prices finder and the research box find a series by a stamp's name
too, and ignore accents (`IssueSearch`; 12 tests). And **Transfer stamps** (2026-12-04): move or
copy the stamps of one series into another from a workbench page, with the source's stamps listed,
target duplicates ignored, one audited commit and undo; 54 tests. And the stamps of a series go in
catalogue order (2026-12-04): `StampOrder` sorts naturally by **Fesofi**, falling back to
**Edifil**, and understands alphanumeric codes such as `HB1234A`/`HB1234B`; the workspace, the
prices screen and the research tables use it (9 tests). Backend **2,206**.

And **first-day covers in research** (2026-12-14): the Fesofi store lists them as products
named `1080/1079SPD` with a format and nothing else, so `FesofiCatalogue.covers(codes)` asks
one search per Edifil code of the series, keeps the names ending in `SPD`, dedupes by sku and
returns `SPD` + the first code (`SPD1080`) — also the picture's name,
`<year>/SPDxxxx.webp`. The pipeline adds `covers` to the answer after the model, and the
panel gives them a third table after *Stamps and prices*: unticked in an existing series,
ticked in a creation, never created by the batch. Each ticked cover is created with
`create_series` as **a series of its own** that takes the covered series' **name and date**,
with one stamp named after the stamp it refers to (`fesofi_code` `SPDxxxx` — the code and the
picture, not the name — `face_value` `Falta valor facial`, description empty, type
`Sobre primer día de circulación`), in its own audited commit; a cover already in the
catalogue is a stamp carrying `SPDxxxx`. The same change
drops the date group from `facts` (Navidad 1986 keeps 2867 **and** 2868), restricts the
answer to the matched series' codes (`AnswerScope`) and merges the emission groups the
database knows as one series (`SeriesEmissions`). A term reused by several years is the
**first emission's year** ("Centenarios": 84 products, 1978–2013; the whole term cut the
model's answer at the token limit, and the provider now says it ran out of tokens instead of
"Invalid JSON response"). A match by code is guarded by the answer's **year**
(`SeriesMatch`): Fesofi code 3000 belongs both to the 1988 stamp 2975 and to a 2019 stamp,
so "enrique iii 1988" landed on JUVENIA 2019; the match now looks at Edifil and Fesofi codes
in the answer's year, and a series name the model paraphrased (dropped by `check_support`)
falls back to the source title. A new stamp takes its **motive** as its name (`StampName`,
the series' name only as a fallback), in creations and in missing stamps of a series, and
`check_support` ignores quotes and punctuation so the model's «Santo Entierro» matches the
source's "Santo Entierro" instead of dropping the motive. The proposal's **Name** row now
gets the answer's `issue_name` (`AnswerFields` returned only `name`, so it was empty and
"villamediana 1989" showed only issue 781's wrong title "Centenario de la Exposición
Universal de Barcelona" instead of *Día del Sello*; ticking the row renames the series).
The pipeline fills a missing/`n/a` name and a missing or dropped date from the source
`serie_info`, so `Creation.missing` no longer refuses a new series at random. A motive match
widened to a shared title keeps only its own emission when the title lists more products
than `Valores De La Serie` declares (`_same_series`): "Centenario" 1989 holds two one-stamp
series — Cuerpo de Correos (2998, 11 March) and Alfonso XIII (3024, 2 October) — and
"alfonso xiii 1989" now brings only its own; Navidad 1986 (two stamps declared, two days)
keeps both. The search ranks whole words, not substrings, drops terms that match
only a number when the query has letters ("Barcelona 92" no longer lands on "Expo 92
Sevilla"), checks up to 30 terms, and lets two tied titles of one year travel
together ("Juegos Olímpicos Barcelona" 7 March and "Juegos Olímpicos de Barcelona"
3 October as two emissions). Emission codes are the **Fesofi** code `by_code`
looks up (3020, 3052 — not the Edifil 2994, which is a 1988 sku), and a series on
two days within its declared size is one emission (Navidad 1986). **Research comes
first**: `AnswerScope` is gone, so the answer is not trimmed to the database's
codes; the pipeline scopes by emission (motive widening and `by_code`), the
proposal heading leads with the name research brought and shows `In the catalogue
now: <DB name>` when it differs, and the Name row stays unticked to review. A requested
Fesofi code is matched on `fesofi_code` first, in the answer's year, with Edifil only as
the fallback: 3020 is the March 1989 stamp's Fesofi code and the Edifil code of two June
series, so "Research this one" landed on three candidates and did nothing; it now opens
the proposal for 3020's March series (issue 779) and 3052's October one (issue 792).
**Review fixes (2026-12-15)**: a stamp without face value is written with `Falta valor
facial` instead of the rejected empty string (panel note updated); `Proposal.cover_offers`
takes the name, date and stamp motives research brought (DB only as fallback); the header
meta shows research's date; «Research this one» for two emissions or two tied titles is
said before spending a model call (`emissions_only`, the emissions card without a mixed
answer); a stamp name typed in the single or batch box asks the store as typed and uses
the DB series holding the stamp only when the store has nothing (`series_for` fallback);
`SeriesMatch` caches candidates/reason and `CoverOffers` its rows; prompts drop the stale
8192-token limit and ask for shorter descriptions; the provider has a total deadline across
batches and splits a cut-off batch in halves (a single cut answer falls back to batches).
47 tests, backend **2.306**.

### Buttons and air on the two new screens (2026-12-01, step C)

The look-and-feel pass closed with the thing the user saw first: **the prices and research
screens painted their actions green** while every other DataDesk screen — the workspace's own
commit button included — uses the navy one.

- `.dd-btn-primary` is gone: the primary action of a screen is `dd-btn-dark` whatever it does, and
  green is not a button in DataDesk (it says *state*: a complete series, a valid row).
- The block of the research screen puts its button **on a line of its own**: a hairline, 16px and
  the count on the left with the buttons on the right, instead of `Research the list` touching the
  bottom edge of the textarea.
- Three pins in `test_layout` (`TestOneButtonInk`): the class does not exist any more, both
  templates use `dd-btn-dark` and no `dd-btn-primary`, and `.dd-batch-actions` carries the hairline
  and the margin. Checked in Chromium at 1440; **backend 2065** green, catalogues up to date.

### Reference tables v2, the look of it (2026-12-01, step B)

Ten equal boxes — a label and a number, no order, no size — became **two lists**: the eight tables
a series uses and the two that belong to a copy, which is a difference the registry already had
(`series_linked`) and the screen never showed.

- **Each table says what it is**: `Lookup.about`, a translated line in `registry.py`
  ("the colours a stamp can carry", "who printed the series").
- **The rows sort by size**, biggest table first, with the number right-aligned in tabular figures
  and the chevron of the workbench; the whole row is the link.
- **A footer that adds up**: `10 tables · 667 rows in total`, and `Back to the dashboard`.
- The copy block keeps the note that explains why those two are not workbench filters.
- Mockup: `memory-bank/mockups/datadesk-reference-tables-v2.html` (+ `.png`). 3 tests (the two
  groups, every table explains itself, the footer adds up), **backend 2062**, checked in Chromium
  at 1440 and 1024.

### Dashboard v2, the look of it (2026-12-01, step A)

The dashboard said its numbers in the order of a database dump: a line of text for the totals,
six boxes of the same size, the empty queues swept into a sentence at the bottom and the doors as
a row of buttons. Now:

- **Two figures lead**: 2.541 series and 9.557 stamps in the display size (`--dd-text-display`,
  the seventh and last token of the scale), with `New series` and `Open the issues workbench`
  beside them.
- **The six queues are always six cards** in a grid of three (two at 1000px, one at 700). The
  number is the hero and the `in 1.001 series` is the footnote; the ones at zero are dimmed with
  `nothing to do` instead of disappearing. `open_issues`, `clear` and the "Nothing missing here"
  line are gone.
- **Catalogue prices has its own block**, amber, with the two figures (series and stamps to type),
  a line saying what it is and `Type the prices` / `All series`: it is a job, not a queue.
- **`Also one click away`** holds the three remaining doors (research, tables, activity) as cards
  with a line each, instead of buttons competing with the primary action.
- `.dd-dash-totals`, `.dd-dash-done` and `.dd-dash-clear` were deleted with the old markup, and
  the stamp cards stop saying "in 0 series" (they say `nothing to do`).
- Mockup next to the drawing: `memory-bank/mockups/datadesk-dashboard-v2.html` (+ `.png`).
  Backend **2059**; checked in Chromium at 1440 and 1024 with the real data (2.541 series).

### The topbar, one size (2026-12-01)

The bar carried three sizes: the brand at 14, the language and the user at 12, and a bordered
`.dd-btn` for "Sign out" at 13 with a 32px box that made the right side taller than the rest of
a 52px strip. The sign-out is a `.dd-topbar-link` now — a link, the same size and colour as the
language — and the brand says **Data<span>Desk</span>** with the second half in green, as the
mockups drew it. The path and the current screen share **one size, 16** (the bar's identity line): the screen is
told apart by colour and weight, not by growing. The utilities — language, user, sign out — stay at
12. Five pins in `test_layout` (`TestTheTopbar`): the brand at the body size, the path at the large
one, the utilities at the small one, neither the separator nor the current screen declaring a size,
and the sign-out is not a button. Backend **1.993**.

### S39 — catalogue price entry screen (2026-12-01)

`/datadesk/prices/` types the catalogue prices from the book, one series at a
time: the series' own two prices at the top, one row per stamp with a picture,
Edifil first, and two boxes (`New`, `Used`). It opens on the first pending series
and `Ctrl+Enter` saves and loads the next one, so the session is book page →
series → next. `Enter` goes down to the next stamp, `Tab` moves between the two
boxes, and an empty box writes `NULL` and shows `—`.

- The queue is **any of the four prices missing** (the series' two or either of a
  stamp's), counted as series and as stamps, in the workbench's chronological
  order; `?all=1` walks every series to correct one.
- Writing reuses `POST /datadesk/apply`, so the audit trail, the activity screen
  and the revert are the ones that already existed; nothing new writes.
- The dashboard gained a card of its own under *Catalogue prices* (it is not one
  of `QUEUES`: those open the workbench with a filter, this one opens its own
  screen).
- Which catalogue the numbers come from is text: `DATADESK_CATALOGUE_EDITION`
  (`Edifil 2027`), shown as a badge and documented in `.env.example`. A year in a
  column would be a schema change for a value that changes once a year.
- 26 tests (queue, screen, dashboard card and the four writes), 3 pins in
  `test_layout`; backend **1.955 → 1.981**. Checked in Chromium against the mockup
  with real data: the focus lands on the first empty box, `Enter` jumps to the
  next stamp, and `Ctrl+Enter` posts the change set and follows to the next
  pending series.
- **The set closes the series** (2026-12-01, the same day): the two series prices moved from the
  head to under the stamp table and are now **the sum of the stamps by default** — new over new,
  used over used — which is how a catalogue prices a set. Three situations on screen: *computed*
  (muted box, the figure follows the table), *overridden* (typed by hand, with `Use the sum (5,45 €)`
  to come back) and *incomplete* (one stamp still missing, so no total at all: a partial sum reads
  as a complete one). A stored figure is never thrown away by an incomplete sum. The rule lives in
  `PriceTotals` and the browser repeats it while typing. The focus now lands on the first stamp.
  Found while checking: the note was repainted on every keystroke and on the blur the click itself
  causes, so the "use the sum" link was replaced before the click landed — it listens on
  `mousedown` now. 5 tests more, backend **1.989**; checked in Chromium: two stamps at 3,00 + 2,00
  write 5,00 in the series, and typing 9,99 writes 9,99 instead.
- The mockup is still in `memory-bank/mockups/datadesk-prices.html` (with its
  `.png`); by the house rule it goes when the screen is accepted.
- Not covered on purpose: reading a scan or a PDF, more than one edition at a
  time, and anything else about the series (`Open the series` is the door).

### Dashboard v3 — the catalogue measured (2026-12-02)

The dashboard said "needs attention" six times; now it says how complete the catalogue is,
column by column. Chosen from three mockups (console, coverage, board): **coverage**.

- **`datadesk/health.py`** (`CatalogueHealth`, `HealthRow`, `HealthGroup`) turns the six queue
  counters and the two totals into a percentage, a bar and a note per column — the same queries,
  no scan. An empty catalogue reads 100%, not a division by zero. `NumberText` moved to
  `texts.py` and groups with DataDesk's dot in Spanish (Django's no-break space is unreadable
  at 22px).
- **The screen**: series records and stamp records side by side, the prices in the amber block
  with their two rows, the doors as one strip. It sits on the grey of `.dd-main` instead of one
  white sheet, which is what makes it read as a dashboard.
- **The zeros are the good news**: a full column is green and says `nothing to do`; the gaps say
  `1.641 missing in 993 series` and offer `open` into the workbench filter.
- **A percent sign cannot live in a `{% translate %}` message** (Django doubles it before the
  lookup and the translation is missed): the line says "a full bar", not "100%".
- The old card classes (`dd-dash-grid`, `dd-dash-count`, `.dd-card.is-done`, `dd-dash-wide`) went
  with the markup; `Queue.label` became `Queue.column` ("Country", "Colour"…).
- 8 tests in `test_health` plus the dashboard/i18n pins; checked in Chromium at 1440 and 1024 with
  the real data (2.541 series) in English and Spanish.

### The price session starts where you say (2026-12-02)

`Type the prices` and `All series` still open the queue, but a session can now begin at a year or
at one series:

- **Start from a year** in the batch card: the years of the active queue with their counts;
  `?year=1987` opens its first pending series (or the first one after it), `all=1` included.
- **Find a series**: name or Edifil/Fesofi code, over the whole catalogue — a priced series is
  exactly the one somebody corrects. One match opens it; several are listed with year, country
  and first code; none says so.
- **`?all=1` now travels** with the arrows, the save that follows and the redirect. Before, the
  first redirect dropped it, so "All series" opened the pending queue. `PricesView.__url()` adds it.
- It is a start point, not a filter: the counter and the arrows keep counting the whole queue.
  `PriceQueue` gained `years()`, `first_from(year)` and `search()` (one `Exists` over the stamps'
  codes). 12 tests, checked in Chromium with the real catalogue.

### Research in DataDesk (2026-12-01, closed)

`/datadesk/research/` asks the AI API about a series and applies what the sources support, in
process (no HTTP, no master key). Built as R0–R6 of `archive/datadesk-research-plan.md`:

- **R0** the mockup, revised to a checkbox per field and per stamp and the stamp's description.
- **R1** the pipeline out of `SeriesExtractionView` into `ai_api/services/research.py`
  (`SeriesResearch` + `PriceResearch`), the view a thin caller.
- **R2** the screen by name: matched by Fesofi/Edifil code and only then by year and name, a tick
  per row, written through `apply_changes` (audit and revert included), the answer kept in the
  session so the apply does not pay twice.
- **R3** creation when nothing matches: `create_series`, one transaction, a duplicate check inside
  the post, the stamps taking the series' name.
- **R4** a list of names, one request per line from the browser, **only the defaults** written
  (`Proposal.ticks()`), `Stop`, and each series its own commit.
- **R5** identification by **Fesofi code** (`by_code`, the Store API's `sku`) and a request that
  takes one of `name` or `code`, never both.
- **R6** a **range of codes** walked only where no series covered the code — the codes come from our
  own stamps first — with the width rule and a cap of 500.

**R7 dropped by decision of the user (2026-12-01)**: a value written from a research has the audit
trail but not the page it came from; `ai_prices_backfill` is still the only writer of
`SourceObservation`.

### AI API — real sources (2026-11-24 → 2026-11-26, closed)

A0–A10: the model stopped being the source. Fesofi identifies the series and provides the facts;
prices come from `filatelia.online` and an allowed-site search; valuation is a trimmed mean with the
condition read from the listing; a request has a budget and answers `partial`; and
`check_support()` drops any code, date or number the sources do not carry. Colnect, Delcampe and
Iberphil are out by decision. opencode is the only provider. The module documents itself in
`backend/ai_api/README.md`.

### Normal-user collections (2026-11-26 → 2026-12-03)

Phase A (A1–A6): ownership from the JWT, overview list with counters and covers, service, card and
screen, close-out · Phase B (B1–B5): the collection's series, the series detail with "your copy",
the two screens, and the close-out that fixed the layout bugs · Phase C (C0–C5): adding stamps —
a stamp, a series or a whole year in one bulk request.

Then, from using them: B4b/B3b (the screens follow their mockups) · D1–D7 (breadcrumb in the
header, actions at the height of the name, bin per row, dark plate behind a stamp, the remembered
collection name, the ellipsis on a long name, `Esc` back) · the polish plan O1–O4, L1–L5, D1–D5
(v2 mockups: collage, four cards per row, summary band, completion filter, pinned paginator,
compact specs, pills on the date line, bigger stamp card, only the stamps scroll) · and the
follow-ups of 2026-11-30/12-01: a copy dated at the first day of the quarter after its series,
condition and location seeded and bilingual, those two tables in DataDesk, the series search that
also looks at stamps, the sorted condition and location lists, the filter card in caps, the `Sort`
selector that finally works, and the collections ordered by their oldest stamp.

And the **paid price in pesetas** (2026-12-03): `3p`, `3 ptas`, `3 pesetas` in the Paid field
are read as euros at the irrevocable 166.386 and stored with the model's three decimals
(`3p` → `0.018`). Leaving the field rewrites it in euros, and the payload converts even when the
blur did not fire. `Money` lives in `core/money.py`; 10 tests, frontend **1.087**.

And **adding a series with its copies** (2026-12-03): «Añadir la serie» opens a step that asks
condition, location and quantity once and previews the paid price from each stamp's face value
(pesetas converted, sums added up; euros read as they are; what is not money stays empty),
multiplied by the quantity: two copies of a 1 pta stamp are 0.012 €. One bulk write
creates the copies with those values, and the endpoint accepts `condition_type`, `location`,
`quantity` and a `prices` map. The preview lists 100 stamps and the write covers the whole
series, so a long series is still one request. Tests: 10 in the dialog step, the service and the
endpoint; frontend **1.102**.

And the **collection valuation** (2026-12-03): the catalogue price of each copy by condition
(`Nuevo/New` → MNH, `Usado/Used` → used; anything else does not add), quantity included, a series
counting by its minimum for the complete copies and the rest as loose. The band says `Paid ·
Value · Difference` from it, the collapsed bar opens the breakdown, and the card has the two
paginated tables (series and stamps) with their foots. V1–V6 closed; plan in
`archive/collection-valuation-plan.md`; backend 42 valuation tests, frontend **1,154**.

And the **valuation split into two screens** (2026-12-04, V7–V9): the card's two tables became
two routes, `/collections/<id>/valuation/series` and `/valuation/stamps`, with `/valuation`
opening series. Shared band, condition breakdown and tabs; one `CollectionValuationPage` serves
both through `takes_route`/`open_route`, so each tab keeps its page and size. The collection's
filters, sort, completion and page travel in the back route (`CollectionListState`). Series and
stamp names open the series detail, which carries a `Valuation` crumb and `Esc` back. Stamp and
series columns flex 2:3 with ellipsis on long names, and only the table scrolls (with
`PAGE_SCROLL_GUTTER`). V9 removed `CollectionValuationCard` and its 17 tests, deleted the mockups
and archived the plan (`archive/collection-valuation-screens-plan.md`). Frontend **1,154**.

And the **add-series dialog fixed** (2026-12-13): the unfolded stamps are cached by series id, the
list is read as `20 × pages` in one replacing request (no duplicated rows, no stale "not added"
figures after a write), a toggle repaints one row and the year is counted once. The stamps of an
unfolded series are a wrapping `Row` of keyed cards (the nested `GridView` clipped a one-stamp
card and repeated another's), both lists are built eagerly, and each paint swaps them for a new
control (refilling the same `ListView` left a three-stamp preview with five rows). 14 tests,
frontend **1.168**.

And the **year added with its copies' values** (2026-12-13): `GET /collections/<pk>/catalogue/
years/<year>/` reads a year's stamps with `item` in three queries, and the dialog's values step
serves a series or a year — condition, location, quantity, paid price from each face value, the
count and the 500-stamp cap; the bulk writes the prices and dates each copy at the first day of the
quarter after its series. Backend **2.215** · frontend **1.175**.

And the **collage of first, middle and last** (2026-12-14): the overview card's covers take one
stamp from the first series, one from the middle (`n // 2`) and one from the last, skipping the
series that are not stamps (blocks, carnets, premium sheets, philatelic sets, school
correspondence; untyped series count as stamps). 3 tests, backend **2.219**.

And the **years menu** (2026-12-14): `GET /collections/<pk>/years/` says, for each year the
collection touches, how many of its series it holds (one query); a calendar menu in the series
header lists them as `Complete` / `N missing`, with no badge (an incomplete year is an indicator,
not a warning); a year filters the list and the active year clears it, and the menu refreshes after
adds and removals. Backend **2.226** · frontend **1.187**.

And the **page-size selector fixed** (2026-12-14): `TablePagination` was wired to `on_text_change`,
which never fires on a dropdown choice in Flet 0.84, so changing the size did nothing on the series,
the two valuation tabs and the admin's table. It now listens to `on_select` and reads the key from
`event.data`; and since Flet's Material 3 dropdown clipped the value at the old 50px (the page only
widened it after a choice, so the size looked blank until changed), the field starts at its full
width. Frontend **1.192**.

And **deleting a series keeps the place** (2026-12-14): the workbench reloads the page it was on
(`setPage`, not `setData`, which resets remote pagination) and steps back only when that page is
left empty; the series workspace walks to the next series of the list it came from (its nav links,
filters included), or to the previous one when it was the last. Backend **2.228**.

And **research series works on what it finds** (2026-12-14): the panel offers the stamps the answer
has and the series lacks, and applying a ticked one creates it with the answer's data (the batch
never creates); the date is read from `issue_date`, and `country` (Spain by default) and
`stamp_type` are facts. The model call is bounded by the remaining budget (90 s, model 70 s) instead
of 120, a timeout says how long the model had, and the forms say they are working and drop the
previous error. Production gunicorn runs with `--timeout 120`. The model's reasoning counts against
`OPENCODE_MAX_TOKENS`, raised to 16384 (at 8192 a ten-stamp series answered empty), and the support
checker reads `17-jul-75` / `17/07/1975`. A store term that mixes two emissions under one title
("Uniformes militares" 1975: 2236–2240 and 2277–2281) now keeps only the first code's date group, so
the answer cannot match the wrong series by code. Two series of one year with one name are listed
with their date and first code, each with a "Research this one" button, and the batch names them
with their codes. A syntax error in `research.js` made the batch form submit natively, reload the
page and wipe the list, with no feedback; fixed, and `test_layout` now runs `node --check` on every
script. A batch line that names two series of one year and name is skipped before spending, naming
both with their codes. A store title with more than one emission expands: the batch researches
each emission by its first code, and the single page lists them with a code button each.
A research asked by code never falls back to the name (a code no series carries offers creation),
and the creation's duplicate check uses the date, so two emissions of one year are two series.
Backend **2.259**.

And the **valuation screens load without jumping** (2026-12-14): a page change in the series or
stamps breakdown fades the table (`show_loading`) instead of showing the progress bar above the
card, which pushed everything down and back. 3 tests, frontend **1.195**.

### Platform, data and deployment (2026-11-27 → 2026-11-30)

- **D5b — migrations, backups and maintenance**: `migrations/` out of `.gitignore` and into the
  tree, `migrate --noinput` on production start, `makemigrations --check` in CI,
  `stamps_db_reset` (the last-resort rebuild), `stamps_clean_migrations` removed,
  `config_api.db_groups.AppGroups` as the single list of apps for backup/restore/clear, a restore
  that takes a safety dump, clears content types and runs `migrate`, `clear_data` with `--yes`,
  backups with natural keys. Production needs **`migrate --fake` once** before its first deploy
  with migrations (its tables predate `django_migrations`).
- **Price with three decimals**: `CollectionItem.price_paid` is `decimal_places=3`, so 0.018 € can
  be stored and shown exact; totals stay in cents.
- **Market values wiped (2026-12-01)**: the four columns the old LLM filled — `market_value_mnh`
  and `market_value_used` on `Stamp` and on `Issue` — are now `NULL` everywhere (23,447 values
  cleared: 9.300 + 9.283 on stamps, 2.432 + 2.432 on series) because nothing could back them.
  `CollectionItem.price_paid` (what was actually paid) and `SourceObservation` were left alone. It
  was a one-off script, not a command in the project: a dump was taken first
  (`backend/backups/precios-antes-2026-12-01__stamps.json`) and every value exported to
  `backend/backups/prices-before-2026-12-01.csv`, so a column can be put back without restoring the
  whole dump. Consequence: DataDesk's price queue is now the whole catalogue (2.541 series, 9.557
  stamps), which is what the S39 screen exists for.
- **Memory bank trimmed (2026-12-01)**: the mockups were removed, the closed plans and the two
  thousand lines of step log moved to `archive/`, and `activeContext.md` / `progress.md` were
  rewritten to hold only the present and the pending work.

### Earlier (2025-05 → 2026-11-17)

The Flet frontend itself: table with filters and pagination, issue detail card, add/edit/delete of
issues and stamps, the colour picker, the timezone fix, JWT validation on load, the testing suite,
and the DataDesk design (2026-11-17). Detail in `archive/progress-log.md`.
