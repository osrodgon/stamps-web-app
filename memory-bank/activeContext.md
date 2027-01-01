# Active Context

## The app

Philately catalogue and collection manager. **Backend** Django 6 + DRF (`/api/v1/`), Postgres.
**Frontend** Flet 0.84 (`frontend/`), which is the user-facing app: catalogue for the admin and the
three collection screens for a normal user. **DataDesk** (`backend/datadesk/`) is a second,
server-rendered UI over the same database, at `/datadesk/` behind `DATADESK_ENABLED`, for
maintaining the catalogue by hand.

## Where we are (2027-01-01)

- **Batch research previews changes before applying (2027-01-01)**: the “A list of series” card no longer writes while walking. `/datadesk/research/one` with `preview: true` returns `preview.facts` (all series fields the research brings, with `current`, `incoming` and `ticked` — empty fields ticked, existing ones unticked) and `preview.stamps` (label, current, incoming), plus a one-hour cached `token`, without resolving lookups or writing. The browser shows each field, stamp and the optional first-day covers and proofs with checkboxes (covers/proofs unticked by default) and an `Apply selected` button; the token apply writes only the selected `facts`/`stamps` through `apply_changes` and creates the ticked covers/proofs through `OfferCommit` (shared with the single-research screen), so an existing series field can be overwritten by ticking it. The actions row now lives outside the forms so `Stop` and `Apply selected` stay visible in *By Fesofi range* mode (the names form used to hide them). While each request runs, the progress line shows a spinner with `Researching…` / `Working…` and the current row carries the same status; the single-research form buttons also wear the same spinner while `data-busy` runs. Works for both modes; `research.js`, CSS, EN/ES catalogues and tests updated. Backend **2.433** green; `manage.py check` clean.
- **Research reads proof details from filatelia (2026-12-31)**: `ProofDetails` (`ai_api/sources/filatelia.py`) parses each proof product's HTML description: the narrative (without the identification line or the `Datos técnicos` list) and the technical list (`Procedimiento de impresión` with ` y ` → ` + `, `Impresas en la F.N.M.T.` normalised to `Fábrica Nacional de Moneda y Timbre`, `Dentado`, `Formato`, `Tirada`). `ProofOffers` copies the fields into the created proof series: description (existing covered series description, then research description, then filatelia narrative), `print_type`, `printer`, `total_printed`, `perforation`, and `note` as `Formato: …`; each proof stamp carries its narrative description. Tests in `ai_api/test/test_filatelia.py` and `datadesk/tests/test_research.py`; backend suite **2.428** green.
- **Research splits compound colours and cleanup command (2026-12-30)**: `ColorNames` (`colors_api/services.py`) is the shared rule for parsing a colour string: splits on comma, semicolon and Spanish `y`/`e`, folds duplicates ignoring case/accents, capitalises the first letter, and keeps multi-colour terms (`Multicolor*`, `Policrom*`, `Cuatricomía`) whole. DataDesk research (`Creation.payload`, `Proposal.changes`, `Proposal.__new_stamp`) now writes the full list of colour ids and the panel shows the split names (`Azul cobalto, Oro`); `issue_collection_service._parse_colors()` and `stamps_import_csv.clean_and_get_colors()` reuse it. `datadesk_split_colors` lists compound `Color` rows and, with `--apply`, reassigns their stamps to the individual colours (creating missing lookups), audits every change and deletes the compound row; dry-run against the production dump finds 20 compound rows used by 23 stamps, all split parts already exist. Tests: `colors_api/test/test_services.py`, `datadesk/tests/test_split_colors_command.py`, research colour tests. Backend **2.425** · frontend **1.685** green; `manage.py check` clean.
- **Drawer edit-mode caption removed and series page default 9 (2026-12-28)**: the hamburger MODE tile no longer shows the explanatory caption (natural-height row with equal 10 px vertical padding, so the switch keeps its bottom margin) while Settings keeps its explanation; the series list now defaults to 9 per page with options `9, 15, 30, 50` (`CollectionListState.size` default 9, `CollectionSeriesPage.PAGE_SIZE=9`). Frontend suite **1.685** green.
- **DataDesk proxied through the frontend origin (2026-12-28)**: `core/datadesk_proxy.py` wraps the exported Flet ASGI app in `FrontendApp` + `DataDeskProxy`; `/datadesk/` and `/static/datadesk/` are forwarded to `stamps-backend:8000` over Docker with cookies, CSRF headers, redirects and multiple `Set-Cookie` preserved. The browser only needs the frontend origin (`DATADESK_BASE_URL=/datadesk`), while `/ws` and Flet assets fall back to Flet. The PWA service worker skips DataDesk paths and bumps its cache to v2. Tests in `test_datadesk_proxy.py` and `test_pwa_assets.py`; frontend suite **1.684** green.
- **DataDesk collection users module (2026-12-28)**: `/datadesk/users/` lists, creates, edits, resets passwords, activates/deactivates and deletes `UserCollection` accounts. `datadesk/users.py` centralises validation, password hashing, JWT invalidation (`UserToken`), self/last-admin guards and delete impact; the views/templates use DataDesk's staff gate, dashboard Users door and EN/ES catalogue entries. Delete confirmation warns about cascading collections/copies. 19 tests in `datadesk/tests/test_users.py` plus i18n/layout/dashboard checks (107 targeted tests green); no migrations.
- **Mobile loading feedback (2026-12-28)**: `LoadingFeedback` (`components/feedback/loading_feedback.py`) is mounted in each collection screen's main stack (created by `StandardPage`); on phones/tablets `StandardPage.show_loading` and the pages show a pinned top bar plus a centred spinner chip (`ui.loading`) while a request runs, and the desktop fade/bar is unchanged. `BusyButton` (`components/buttons/busy_button.py`) puts a spinner inside action buttons and disables them while writes run: collection create/rename/delete, remove series, add copies/series/stamp/year in the add dialog; the detail also shows the mobile overlay during copy save/add/remove. Tests in `test_loading_feedback.py`, `test_busy_button.py` and collection page tests; frontend suite **1.677** green.
- **DataDesk is desktop-only (2026-12-28)**: `MobileClient` (`datadesk/devices.py`) detects phone/tablet User-Agents and `Sec-CH-UA-Mobile: ?1`; `DataDeskGateMiddleware` answers any `/datadesk/` path except logout with the translated `datadesk/mobile_only.html` notice ("DataDesk is only available on a computer. Mobile screens are too small to use it.", also in Spanish) and a translated "Back to login" button pointing to `DATADESK_FRONTEND_LOGOUT_URL`, or JSON 403 for JSON callers. 8 tests in `datadesk/tests/test_mobile.py`; catalogs recompiled.
- **Admin frontend login hands off to DataDesk (2026-12-27)**: an admin (`UserCollection.is_admin=True`) who signs in to the Flet frontend (or reloads `/` with an admin session) no longer opens the Flet admin: the frontend exchanges the JWT for a one-time ticket (`POST /datadesk/sso/ticket`, single-use 60 s in the shared cache) and navigates the same browser tab to `DATADESK_BASE_URL/sso/<ticket>/`. DataDesk validates the admin JWT, maps the user to a Django staff user with the same username for the session and audit actor, and redirects to `/datadesk/`. Failed handoff shows the login notification instead of navigating. `DATADESK_BASE_URL` is browser-facing (default `/datadesk`; local dev `http://localhost:8000/datadesk`). Both SSO routes bypass the staff gate/CSRF but enforce their own auth. An SSO session is marked (`datadesk_sso` in the Django session): signing out of DataDesk sends the browser to `DATADESK_FRONTEND_LOGOUT_URL` (default `/logout`, local `http://localhost:8080/logout`), where the frontend clears its saved session and shows its login; a regular DataDesk login still returns to `/datadesk/login/`. Loading `/logout` directly clears the session and calls `push_route('/login')` so the browser URL matches the login view; the admin SSO redirect no longer returns without a view. Signing out an SSO session also deletes its public `UserToken`, so a stale frontend JWT cannot auto-login back into DataDesk. Requiring explicit `/login` (and `/logout` with or without trailing slash) at startup no longer auto-SSOs an admin with a saved session. The login fields no longer set `AutofillHint.USERNAME`/`PASSWORD`; `LoginPage` force-clears both fields for up to 3 seconds until a field gets focus, and clears once more 0.1 s after the first focus, to beat browser autofill on mobile. Tests in `datadesk/tests/test_sso.py`, `frontend/tests/test_data_desk_entry.py` and auth/main tests; suites **backend 2.374 · frontend 1.668** green.
- **Mobile scroll performance** (2026-12-24): `CollectionSeriesPage._on_scroll` and `CollectionValuationPage._on_scroll` call `ft.context.disable_auto_update()` so Flet no longer serialises a page patch for every wheel/touch scroll event, and both `ListView`s use the shared `SCROLL_EVENT_INTERVAL` (150 ms instead of Flet's 10 ms default). In the local probe, six touch flings dropped from 83 events / 84 server messages / 1.20 s CPU to 29 events / 1 message / 0.03 s CPU. Confirmed much smoother in production with CPU reservation 0.20 / limit 1.00, memory 128M / 256M and `LOG_LEVEL=ERROR`. Frontend suite **1.653** green. Follow-up pending: parallelize screen API loads, decode thumbnails with `cache_width`/`cache_height`, static-asset caching and lower session timeout.
- **Mobile/tablet responsive frontend — closed (M0–M11, 2026-12-22)**: the full plan and per-step log live in `archive/mobile-plan.md`. Below `xl` (1200 px) the collection frontend uses the viewport shell, compact auth/404, responsive summary/filters/cards, compact series row with incremental loading and restored back state, single-scroll series detail with reflowing copy form, horizontally scrolling valuation tables with fixed headers and incremental loading, responsive Add stamps dialog/short dialogs with `DialogSize`, and 44 px touch targets (`TouchTarget`, gutter 8/12/16). Desktop remains unchanged; the Flet admin `/stamps` stays desktop-only per D2. M11 verified the real app in Chromium at 360×800, 768×1024, 1024×768 and 1440×900 (plus 390×844 in prior passes) with real data, both languages across tests/probes, incremental load/filter/back restore, valuation tabs, dialogs, drawer/logout, and fixed the 360 phone valuation card density. Frontend suite **1.484** green; the mobile mockups were removed.
- **Mobile series header and light theme follow-up** (2026-12-22; phone band updated 2026-12-23): on phones (<576 px) the series summary band is compact — the stat sublines stay visible (the Details toggle is gone), the ring and paddings shrink, the valuation bar is hidden (its link moves into the band) and the Filters link opens `CollectionFiltersSheet`, which now holds all filters: name/year/sort plus the All/Open/Complete pills. The completion pills are no longer shown in the band on phones; the active hidden-filter count on the Filters link includes the completion pill. The same controls move between band and sheet on resize; tablet/desktop keep the full grid and valuation bar unchanged. `configure_page` pins `page.theme_mode = ft.ThemeMode.LIGHT` so a phone in dark mode no longer mixes dark Material text/buttons with the app's light cards. Checked in Chromium at 390; frontend suite **1.638** green. A full dark palette remains pending.
- **Mobile series detail basic info and full-record sheet** (2026-12-23): on phones/tablets the detail uses `IssueInfoCard` — only `País` and `Tipo de sello` plus the `Ficha completa ›` link — and the full catalogue record (8 specs + description) opens in a `FormSheet` bottom sheet (shared with `CollectionFiltersSheet`) with `Hecho`. Desktop keeps the full `IssueSpecsGrid` inline. Checked in Chromium at 390 (card and open sheet); frontend suite **1.651** green.
- **Mobile series list scroll restore** (2026-12-23): `CollectionListState` carries the incremental list's `scroll` offset (alongside `loaded`) in the back route to the series detail and valuation; `CollectionSeriesPage` tracks it in `_on_scroll` and restores it after the first batch paints (`RESTORE_SCROLL_DELAY=0.12`, `_rows_list.build_controls_on_demand=False` so `scroll_to` works). Checked in Chromium at 390 from a `?loaded=40&scroll=500` route; frontend suite **1.643** green.
- **Scrollbars and installable PWA** (2026-12-22): the collection screens (overview, series, valuation and detail) now use `ScrollMode.AUTO`, so the bar appears only while scrolling; no permanent scrollbar gutter is reserved on any viewport (`Viewport.scroll_gutter` is 0), so cards align with the bands above them and use the full content width. The web shell is installable as a PWA: `assets/manifest.json` (Coleccionables, standalone, theme `#1e2b3c`), generated PNG icons (any + maskable + apple-touch + favicon), `index.html` metadata and `service-worker.js` (network-first shell cache; Flet's stub unregisters itself). `APP_NAME` is now `Coleccionables`. Frontend suite **1.514** green; verified in Chromium that the service worker activates and the manifest is linked. Production still needs HTTPS on the public frontend origin for installability; the installed app still needs the server/websocket (not offline).
- **Backlog file** (2026-12-22): `TODO.md` at the repo root is the user-facing to-do list for pending tasks and ideas across backend and frontend; entries are kept in English regardless of the language they are requested in. It is seeded from the current pending items in `progress.md`; detailed work tracking remains in the memory-bank.
- **Swipe between series on touch detail** (2026-12-22): the mobile/tablet series detail wraps its content in a `GestureDetector`; swiping left opens the next series and swiping right the previous one (64 px threshold), ignored while a copy is being edited or a dialog is open. The three gesture handlers stay wired (Flet rejects an empty `GestureDetector`) and `_can_swipe` turns them off on desktop; buttons and `[`/`]` stay. Frontend suite **1.525** green; verified touch and mouse swipes in Chromium at 390 px.
- **Edit/view mode — closed (ED0–ED7, 2026-12-23)**: view mode is the default; the drawer `MODE` section and Settings `MODE` card share the switch (`EditMode`, `stamps_app.edit_mode`, reset on logout). Overview, series list and series detail hide/restore editing controls in place (`apply_edit_mode`/`on_edit_mode_changed`) with defensive write/dialog guards; valuation stays read-only. ED6 was skipped by decision (admin `/stamps` and DataDesk untouched). Plan in `archive/edit-view-mode-plan.md`; mockup removed. Frontend suite **1.621**; Chromium matrix at 390/768/1024/1440 in English and Spanish passed.
- **Series list density and pill progress — closed** (2026-12-23): the collection series list uses a `ResponsiveRow` grid of compact cards — 3 columns from 1400 px, 2 columns from 1024 px, and the current single card below 1024 px. `IssueProgressCard` drops the progress bar/text/percentage and shows the pill as the only progress (`5 de 5 · Completa` / `3 de 6 · Faltan 3`), uses the original 104 px thumbnail and spread `Pagado` / `Catálogo (MNH)` figures on grid cards, and keeps the edit-mode bin as a 44 px action. `Viewport.series_columns`/`Breakpoints.SERIES_GRID` drive the layout and `handle_resize`/`StandardPage.apply_viewport` reflow when those thresholds change. Checked in Chromium at 1440, 1024 and 390 (Spanish) without console errors; frontend suite **1.639 passed**. The mockup scaffolding was removed.
- **Collection collage mockups awaiting choice** (2026-12-18): `memory-bank/mockups/collections-collage-alternatives.html` (+ 1440/1024 PNG) compares today's 3-stamp strip with A three stacked 3×3 strips (9), B 2×4 mosaic (8), C long 5-stamp strip, and D hero + 2×3 mosaic (7). No implementation yet.
- **Covers and proofs write `Sin valor facial`** (2026-12-19): when research creates a first-day cover or proof series (`RelatedSeriesOffers.payload`), its stamps carry `Sin valor facial` instead of `Falta valor facial`, because they genuinely have no face value; regular stamps missing one keep `Falta valor facial`.
- **Research includes official proofs** (2026-12-18): `FilateliaCatalogue.proofs` reads the shop's `pruebas-oficiales` category (114) by year, maps artist/luxury proofs to `PO<number>` (e.g. `PO21`), and matches them to the researched series by issue date or title/motives. The answer gains `proofs`; DataDesk shows a Proofs table (always unticked, like covers) and creates only the ticked ones as a series of their own named/dated like the covered series, one stamp per proof, with type `Prueba de artista` / `Prueba de lujo` and `fesofi_code` `POxx`. 5 source tests + pipeline/DataDesk tests; `ai_api` 373 and `datadesk` 877 passed.
- **Research by code never mixes Fesofi with Edifil** (2026-12-18): `SeriesMatch.__requested` falls back to `edifil_code` only when the answer does not carry the asked code as a `fesofi_code`. The 21 April 1992 emission (Fesofi 3222, Edifil 3191) no longer lands on Exfilna 92 (Edifil 3222, 9 October); it is offered as a new series. 2 tests, `datadesk/tests/test_research.py` 106 passed.
- Suites: backend last full run **2.425**; frontend **1.685** green. `manage.py check` clean.
- **Frontend tests from the repo root** (2026-12-17): `settings.py` loads `frontend/.env` by
  its own path instead of the cwd, so `pytest frontend --cov` behaves like `cd frontend && pytest`.
- **Database vacuum command** (2026-12-17): `manage.py stamps_db_vacuum` runs
  `VACUUM (ANALYZE);` (SQLite: `VACUUM;`); `--full` asks before
  `VACUUM (FULL, ANALYZE);` (locks tables, needs free space; `--noinput` requires
  `--yes`). Refuses inside a transaction or non-autocommit connection.
  8 tests, backend **2.335**.
- **Covers as one series and editable creation** (2026-12-17): the ticked first-day covers of
  a research become **one series** (`CoverOffers.payload(codes)`), with one stamp per cover and
  one `create_series` commit; existing/unknown covers are skipped. In a creation the panel's
  facts and stamp rows are editable inputs (`fact_<key>`, `stamp_<n>_<field>`), parsed by
  `Creation.from_post()` — lookup names resolve through `LookupResolver`, date/price errors are
  shown keeping what was typed, and duplicate/missing checks use the edited name and date.
- **Lookups from research no longer duplicate by case** (2026-12-17): `create_lookup`
  finds an existing row with `__iexact` before creating (the source's `negro` reuses `Negro`),
  and a new text lookup is saved with its first letter in uppercase. Research fills a missing
  `stamp_type` with `Sello` after `check_support` (Fesofi has no type attribute, so the literal
  check always dropped it); a specific type the sources support is kept. Production cleanup:
  `manage.py datadesk_merge_lookups` lists case-duplicates (dry-run); `--apply` merges them with
  `merge_lookups` (most-used survivor, capitalised on ties, audited with system actor).
- Page sizes changed by the user (2026-12-13): the series screen defaults to **5** per page with
  `5 · 10 · 15 · 30 · 50` in the selector (`CollectionListState.size` follows), and the two
  valuation tabs default to **15** with `10 · 15 · 25 · 50`. The three tests that pinned the old
  sizes were adapted; the suite stays green.
- The **add-series dialog** was reworked after using it (2026-12-13): the unfolded stamps live by
  series id (`_details`, `_open_ids`) instead of inside the row dict, so a reload no longer loses
  them or paints the series twice; the list is read as `20 × pages` in **one request that replaces
  it** (no append, so no duplicated rows nor stale "not added" figures after a write); a toggle
  repaints only its row; the year's stamp count is cached per year; one stamp or a whole series
  marks its copies in the cache, and a year drops it. The unfolded stamps are a **wrapping `Row`
  of keyed, fixed-width cards** — no `GridView` inside the scrolling list, whose fixed height
  clipped a one-stamp card away and repeated another's — and both lists are built eagerly
  (`build_controls_on_demand=False`) and swapped for a **new control on every paint**: refilling
  the same `ListView` left a three-stamp preview showing five rows. 14 tests, frontend **1.168**.
- **A whole year is added with its copies' values** (2026-12-13): `GET /collections/<pk>/catalogue/
  years/<year>/` reads the year's stamps with `item` in **three queries**, and the add dialog's
  values step serves a series or a year — condition, location, quantity, paid price from each
  face value, the year's count (`held_of`) and the **500-stamp cap** checked before writing. The
  bulk already accepted the four fields for any scope, and the acquisition date follows each
  series' quarter. Backend **2.215** · frontend **1.175**.
- **The collage is first, middle and last** (2026-12-14): the overview's covers take one stamp from
  the first series, one from the middle (`n // 2`) and one from the last, and skip the series that
  are not stamps (`NON_STAMP_TYPES`: blocks and their variants, carnets, premium sheets, philatelic
  sets, school correspondence; untyped series count as stamps). 3 tests, backend **2.219**.
- **The years say whether they are complete** (2026-12-14): `GET /collections/<pk>/years/` returns
  the years the collection touches with the series of each the collection holds (one query), and
  the series screen puts a **calendar menu in the header** — no new card, no taller band, no badge
  (an incomplete year is not an alarm): the menu lists each year as `Complete` in green or
  `N missing` in amber, checks the active one, and choosing it filters the list (choosing it again
  clears). It refreshes after adding or removing series. Backend **2.226** · frontend **1.187**.
- **Deleting a series keeps the place** (2026-12-14): the workbench reloads the page and filters it
  was on (`setPage`, not `setData`, which resets remote pagination) and steps back only when the
  page is left empty; the series workspace walks to the next series of the list it came from (the
  nav links, filters included), or to the previous one when it was the last. Backend **2.228**.
- **A research may create the stamps a series lacks, never on its own** (2026-12-14): the panel
  offers a box per stamp of the answer the series does not have, unticked; applying it creates the
  row with the answer's data and audit entry, while the batch keeps writing only `ticks()` (empty
  fields and existing stamps). A research fills `date` from `issue_date`, and a series with no
  country gets **Spain** (`DEFAULT_COUNTRY`); `stamp_type` is a fact too. The model call is bounded
  by the remaining budget (90 s, with `AI_MODEL_TIMEOUT` 70 s), not by its own 120 s, and a timeout
  names the time it had; gunicorn in production runs with `--timeout 120`.
- **Research series works on what it finds** (2026-12-14): the panel offers the stamps the answer has
  and the series lacks, and applying a ticked one **creates it** with the answer's data (the batch
  still never creates); the date is read from `issue_date` (it was looked up as `date` and never
  offered), `country` (Spain by default) and `stamp_type` are facts like the rest. The model call —
  the one that carries the answer — is bounded by what is left of the **90 s** budget
  (`AI_MODEL_TIMEOUT`, 70 s) instead of `OPENCODE_TIMEOUT`'s 120, and a timeout says how long the
  model had instead of a generic error; a form says it is working (and hides the previous error)
  while the pipeline runs. Production gunicorn runs with `--timeout 120`. The model reasons before
  it writes and the reasoning counts against `OPENCODE_MAX_TOKENS` (now 16384): at 8192 a ten-stamp
  series came back empty, all tokens spent thinking. `check_support` reads the shop's dates
  (`17-jul-75`, `17/07/1975`), which it dropped before, and a store term that carries a later
  emission under the same title ("Uniformes militares" 1975: 2236–2240 and 2277–2281) keeps only
  the **first code's date group**, so the codes of the other series do not travel with it. Two
  series of one year with one name are shown with **date and first code**, each with a
  **Research this one** button that sends that code; the batch names them with their codes. A code
  picks its own emission date too. A syntax error in a DataDesk script silences the page (the batch
  form submitted natively and wiped the list), so `test_layout` now runs `node --check` on every
  script. A batch line that names two series of one year and name is **skipped before spending**,
  naming both with their codes (one line is one series). A store title that holds more than one
  emission **expands**: the batch asks the catalogue (no model) and researches each emission by its
  first code, and the single page says the emissions with a code button each (`SeriesResearch.
  emissions`, `FesofiCatalogue.emissions`). A research **asked by code does not fall back to the
  name** (`SeriesMatch(allow_name=False)`): a code no series carries is a series to create, not the
  one the title happens to hit; and a creation's duplicate check uses the **date**, so two emissions
  of one year are two series. Backend **2.259**.
- **The valuation screens load without jumping** (2026-12-14): a page change in the series or
  stamps breakdown no longer shows the progress bar (it was `visible = True` above the card and
  pushed everything down and back); it follows `show_loading` — bar only on a blank screen, the
  table fades (`LOADING_DIM`) when it already has rows. 3 tests, frontend **1.195**.
- **New in the tree**: the **collection valuation** (the band on the condition-aware value, the
  collapsed bar and the two screens for the series and the stamps), **adding a series with its copies**
  (condition, location, quantity and the face-value price chosen once in the add dialog, times the
  quantity), the **paid price in pesetas** (`3p` → `0.018 €`, `Money` in `core/money.py`), the
  **dashboard v3** (the catalogue measured: percentages and bars per column,
  `datadesk/health.py`, no new queries) and the **prices session start** (a year or one series,
  `?year=` / `?q=`; `?all=1` now travels with the arrows). Also
  `/datadesk/prices/` (S39, the catalogue-price entry screen, with the `DATADESK_CATALOGUE_EDITION`
  badge) and `/datadesk/research/` (R2–R6: research a series by name, by Fesofi code or by a range,
  review it and apply or create it). Closed today: the **stamps transfer** between series, the
  **valuation's two screens** (V7–V9) and the search by stamp name without accents.
- **First-day covers in research** (2026-12-14): the store's covers (`1080/1079SPD`, a format and
  nothing else) are found by the series' Edifil codes (`FesofiCatalogue.covers`), offered in a
  third table of the panel — unticked in a series, ticked in a creation — and the ticked ones of
  a series are created with one `create_series` as **one series of their own** that takes the
  covered series' name and date, with one stamp per cover named after the stamp it refers to and
  the picture at `<year>/SPDxxxx.webp` (the user adds the images). `facts` no longer cuts the term by date
  (Navidad 1986 keeps 2867 and 2868), the answer is restricted to the matched series' codes
  (`AnswerScope`) and the emission menu merges the date groups of one series
  (`SeriesEmissions`). A term reused by several years is the **first emission's year**
  ("Centenarios" has 84 products from 1978 to 2013; sending all of them cut the model's
  answer at the token limit — it now researches 1978), and a cut answer says it ran out of
  tokens instead of "Invalid JSON response". A match by code is guarded by the answer's
  **year** (`SeriesMatch`): Fesofi code 3000 belongs both to the 1988 stamp 2975 and to a
  2019 stamp, so "enrique iii 1988" landed on JUVENIA 2019; now it offers the creation with
  the source title when the model paraphrased the name (`check_support` dropped it). The
  name of a new stamp is its **motive** (`StampName`, the series' name only as fallback), in
  creations and missing stamps, and `check_support` ignores quotes and punctuation so the
  model's «Santo Entierro» matches the source's. The panel's **Name** row now gets the
  answer's `issue_name` (`AnswerFields` returned only `name`, so the row was empty and a
  misnamed series — issue 781, whose stamps 2999/3025 are *Día del Sello* — showed only the
  catalogue's old title); ticking it renames the series. The pipeline fills a missing or
  `n/a` name and a missing/dropped date from the source `serie_info`, so a creation is not
  refused at random. A motive match widened to a shared title keeps only its own emission
  when the title holds more products than `Valores De La Serie` declares (`_same_series`):
  "Centenario" 1989 carries two one-stamp series — Cuerpo de Correos (2998, 11 March) and
  Alfonso XIII (3024, 2 October) — and "alfonso xiii 1989" now brings only its own; Navidad
  1986 (two stamps declared, two days) keeps both. **Research comes first**: `AnswerScope`
  is gone (the answer is not trimmed to the database's codes; the pipeline scopes by
  emission), the proposal heading leads with the name research found with `In the catalogue
  now: <DB name>` beside it when they differ (Name row still unticked), and the search ranks
  whole words, drops number-only terms when the query has letters, checks 30 terms and lets
  two tied titles of one year travel as two emissions; emission codes are the Fesofi sku
  (3020/3052, not Edifil 2994) and a series on two days within `Valores De La Serie` is one
  emission. "Research this one" matches the requested Fesofi code first (3020 is the March
  stamp's Fesofi and two June series' Edifil; Edifil is only the fallback), so the code
  button opens the proposal instead of a three-candidate list. Review pass (2026-12-15): a
  stamp without face value writes `Falta valor facial`; covers take name/date/motive from
  research; the header meta shows research's date; multi-emission titles are offered before
  any model call (`emissions_only`); a typed stamp name asks the store first (`series_for`
  only as fallback, single and batch); prompts drop the stale 8192 limit; the provider has
  a total deadline and splits a cut-off batch in halves. Plan: `research-fdc-plan.md`;
  47 tests, backend **2.306**.
- The working tree is **uncommitted** and carries a lot: the collection screens close-out, the
  bilingual condition/location tables, `Esc` and the acquisition date, D5b (migrations, backups,
  maintenance commands) and the fixes of the last two days.
- Before committing: `git add` the **19 `backend/*/migrations/` folders** (they are untracked).
  In production, run `manage.py migrate --fake` **once** before the first deploy with migrations.
- Two plans are open: `user-settings-plan.md` (E0–E6, the settings and profile entries) and
  `research-fdc-plan.md` (D1–D5, first-day covers in research; built and green, waiting for the
  user's pictures and its screen review). The valuation's two screens closed today (V7–V9) and
  its plan is in `archive/`. Everything else that is pending is listed in `progress.md`.

## Next

Pick from `progress.md`. In the order that costs least for what it gives:

1. **Settings and profile** (E0–E6) — the two drawer entries that do nothing today.
2. **B3b-2** — the numbered paginator and the sizes the series screen still owes its drawing.
3. **DataDesk S34b** — the workbench footer's total, its pager in Spanish, and *series* instead of
   *issues*.
4. **Decide the fate of the Flet admin** (`/stamps`) — the recommendation is to remove it once
   DataDesk runs in the deployment.

## Standing decisions (they govern the code)

- **View mode is the default; editing is opt-in** (`EditMode` in `core/edit_mode.py`, key
  `stamps_app.edit_mode`, reset on logout). The drawer's `MODE` tile and Settings `MODE` card
  share `MenuToggle`; screens repaint in place through `StandardPage.apply_edit_mode` /
  `on_edit_mode_changed`, and write handlers stay guarded outside edit mode. The admin `/stamps`
  was left untouched by decision (ED6 skipped) and DataDesk is outside the toggle.
- **Drawer menu and closing**: `StandardPage.build_drawer` builds MODE, ACCOUNT and SESSION from
  `MenuSection`/`MenuItem`/`MenuToggle` (extend via `add_section`). The mounted scrim closes the
  drawer on an outside click on every viewport (transparent click-catcher on desktop, dimmed on
  narrow screens); the MODE tile follows the mock (white with hairlines, active `#f4f9fe` tint and
  `#24558a` label, indented caption).

- **Mobile/tablet layout below `xl`**: `Viewport`/`Breakpoints` drive the responsive shell; touch actions are at least 44 px (`TouchTarget`), scroll gutters 8/12/16 by viewport, and dialogs size through `DialogSize`. Desktop (≥1200 px) stays unchanged; the admin `/stamps` stays desktop-only (D2). On phones the series summary is compact (`CollectionSummaryBand`) with stat sublines always visible and all filters — fields, sort and completion pills — in `CollectionFiltersSheet`; the valuation bar is replaced by a band link.
- **The app is pinned to light** (`ThemeMode.LIGHT` in `configure_page`): collection surfaces and inks are explicit light colours; a full dark palette (semantic tokens across screens, dialogs and inputs) is its own task before enabling `ThemeMode.SYSTEM`.

- **Icons**: edit and delete are the filled `ft.Icons.EDIT` / `ft.Icons.DELETE` through
  `ActionIcon` — never `*_OUTLINED`, never a glyph. `GREY_700`, hover `ORANGE_700` / `RED_700`.
- **Labels** of fields and figures wear **small capitals, and the font does it**: `LabelText`
  (`components/text/label_text.py`) or the house field's `label_style`, on the `Roboto-SmallCaps`
  faces that `tools/make_small_caps.py` builds from the Roboto of the tree (`smcp` only: the
  capital keeps its size). The text is written as the catalogue writes it — **no `.upper()`** in
  the code and never in the locale files. Buttons keep the capitals, and values that are choices —
  dropdown options, the `All · Open · Complete` pills — stay in mixed case.
- **Flet 0.84 has no `on_change` on a dropdown**: the event is `on_select` and it carries the key in
  `event.data`. The house `Dropdown` (`components/form/dropdown.py`) takes `on_change` and wires it
  to `on_select`; do not assign `on_change` on a `ft.Dropdown`, it is silent and dead.
- **The dashboard measures, it does not list**: `datadesk/health.py` turns the six queue counters
  and the two catalogue totals into a percentage and a bar per column (series records, stamp
  records, prices). A full column is green and says `nothing to do`; a gap carries the count and
  the series behind it. No new queries, and no per-queue cards.
- **A price session's start is not a filter**: `?year=` and `?q=` choose where the session opens
  and `?all=1` travels with the arrows and the save; the counter keeps counting the whole queue.
- **A DataDesk search looks at stamp names and ignores accents** (2026-12-04): `IssueSearch`
  (`datadesk/search.py`) chooses `unaccent` on PostgreSQL and builds the stamp-name subquery; the
  workbench `q`, the prices finder and the research box use it. Research only resolves a stamp name
  to its series when exactly one series holds it, and leaves a name that already names a series
  alone.
- **The stamps of a series wear catalogue order** (2026-12-04): `StampOrder`
  (`datadesk/ordering.py`) sorts by **Fesofi** first and **Edifil** as the fallback, naturally and
  alphanumerically (`2` before `10`, `HB9A` before `HB10A`, `HB1234A` before `HB1234B`), with the
  other code and the pk settling ties and the code-less last. The workspace grid, the prices rows
  and the research tables use it; the order is the series', not the primary key's.
- **A series' catalogue price is the sum of its stamps** (the price screen, 2026-12-01): the screen
  offers it and the editor can override it. The AI API's `valuation` of a series stays `null` —
  a set is not the sum of its listings, but the book does add up.
- **A new copy is dated at the first day of the quarter after its series' date**
  (`CollectionItem.save()`, `AcquisitionDate`). It follows the series, not the clock.
- **The paid price is euros, but pesetas are read**: `3p`, `3 ptas` and `3 pesetas` in a copy's
  Paid field are converted at 166.386 and stored with the three decimals the model has
  (`Money`, `core/money.py`); leaving the field rewrites the amount in euros.
- **A series can be added with its copies complete**: the add dialog's step sends the condition,
  location and quantity once and a paid price per stamp taken from the face value (sums added up)
  times the quantity (euros as they are, pesetas converted, anything else empty). The preview
  stops at 100 rows; the bulk write covers the whole series in one request.
- **Condition and location are bilingual**: `name` is the Spanish label, `name_en` optional; the
  screens read them with `core/names.py` (`LocalizedName`), which falls back to `name`, and sort
  them with `LocalizedName.key()` (lowercase, no accents).
- **The collection card shows three covers**: one stamp from the **first** series, one from the
  **middle** (`n // 2`) and one from the **last** (2026-12-14); with two series, one of each and the
  first repeated; with one series, up to three of its stamps. Only stamps: series typed as a block,
  booklet or philatelic set are skipped (`NON_STAMP_TYPES`; an untyped series counts as a stamp
  series). Pieces are sized by area from the file's real aspect, turned by position and scaled from
  their outer edge so they overlap inwards.
- **A year is complete for the collection when every series of that year holds at least one copy**
  (not every stamp of each series): the series screen's header menu lists the years the collection
  touches with `Complete` or `N missing` (`GET /collections/<pk>/years/`, one query), with no badge
  — an incomplete year is an indicator, not a warning; choosing a year filters the list, and an
  untouched year is not listed.
- **The collections overview is ordered by the collection's oldest stamp**, then the series' date,
  then name and id. An empty collection goes last.
- **The series search looks at stamp names too** and answers with the series they belong to, via a
  subquery (`pk__in`), so the row figures are not multiplied.
- **DataDesk's topbar**: the brand at the body size (`Data` white, `Desk` green), the path and the
  current screen at **16** — one size for the identity line, the screen told apart by colour and
  weight — and the utilities (language, user, sign out) at 12. No bordered buttons in the bar.
- **Mockups are scaffolding**: a mockup lives in `memory-bank/mockups/` only while its screen is
  being built and is deleted when the step closes; the design record is the screen. All of them
  were removed on 2026-12-01 (they remain in the git history).
- **A valuation name is a door** (V8): clicking a series or a stamp name opens that series' detail; the detail carries a `Valuation` crumb and `Esc` returns to the valuation screen it came from.
- **Only the valuation table scrolls**: the band, tabs, breakdown, paginator and foot stay fixed; a `ListView` around the table takes the scroll. The column header sits outside the vertical list inside the shared horizontal scroller on every viewport, so it stays fixed while rows scroll. The page itself does not scroll.
- **The band's money is the valuation's** (V4): `Paid`, `Value` and `Difference` come from
  `GET /collections/<pk>/valuation/`, not from the overview row, because only that knows the
  condition and the quantity of each copy. The value's line is the coverage, the difference is
  signed and green/red, and an unknown figure is `—`. The collapsed bar opens the valuation, which
  **takes the screen**: the series list, its filters and its paginator hide while it is open.
- **The card's two lists are lazy and independent** (V5): the series and the copies are asked on
  the first open, in parallel, and their paginators keep `page` and `page_size` while the card is
  open; a page change reads only that list. `ValuationTable` is the one table of the card, and an
  unvalued copy is an amber `—`, never a zero. `TablePagination` ignores a dropdown event whose
  value is already its size: mounting a fresh paginator echoes it, and read as a choice it rebuilt
  the card that hosts it, forever. The paginator listens to **`on_select`** and reads the key from
  `event.data` (Flet 0.84); it was wired to `on_text_change`, which never fires on a choice, so the
  page-size selector was dead on every screen that uses it. The field also needs its **width from
  the start**: Flet's Material 3 dropdown clipped the value at 50px and the page only widened it
  after a choice, so the size looked blank until it was changed (and vanished again when a fresh
  paginator was built).
- **`Esc` goes back** (valuation → detail → list → collections) and `[` / `]` walk pages and
  series, accepted with modifiers because a Spanish keyboard types them with AltGr. A dialog on top
  takes `Esc` first (`core/dialogs.py`).

## How work is done here

- **Read this file and `progress.md`, then the plan of the area** you are about to touch. Plans of
  closed work are in `archive/`, with `archive/README.md` saying what each one is.
- **Plan first, announce the step, then touch files**: what changes, in which files, what it leaves
  working. Tests are part of the step.
- **A screen step is compared with its mockup while it is being built** — the app running with real
  data, at 1440 and 1024, screenshots next to the drawing.
- **Verify in the running app**, not only in tests. In this devcontainer the headless Chromium
  **does not paint Flutter images** (no stamp pictures, no covers), so layouts are checked with
  grey boxes and text; anything visual that depends on an image is checked by the user.
- **Git is the user's**: no `add`, `commit`, `branch`, `push`. Read-only commands are fine, and a
  requested commit is answered with the message only.

## Environment notes

- Containers: `stamps-frontend` (172.18.0.5), `stamps-backend`, `stamps-db`; `./stamps.sh dev start`.
  A changed Python file has to be copied in (`docker cp … stamps-frontend:/usr/src/app/…`) and the
  container restarted — the devcontainer mounts the repo, the container does not.
- Pragmatic details worth not rediscovering: `ft.Container` cannot let a child exceed it (use
  `scale`), `CrossAxisAlignment.BASELINE` collapses a page in Flet, `Row(wrap=True)` with an
  `expand` child paints Flutter's grey error box, and `ft.View` cannot be built in unit tests.
