# Progress Tracker

**Pending work first.** Everything that is done lives at the bottom as a one-line index; the
detail — decisions, numbers, what broke and why — is in `archive/progress-log.md`.

Suites at the last run (2026-12-01): **backend 1.955 · frontend 1.050**. The tree is uncommitted.

---

## Pending

### DataDesk (`backend/datadesk/`)

DataDesk is finished and in use except for the three things below. Plan and its implementation
log: `archive/datadesk-implementation-plan.md`.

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

### AI API inside DataDesk

- [ ] **Research a series from DataDesk and apply what the sources support** (asked 2026-12-01).
      The AI API works and no app calls it: `POST /api/v1/issues/extraction/` returns the facts, the
      observations with the page behind each one, the valuation by condition and the `gaps`, but it
      is master-key only and nothing in the product uses it.

      What it would look like:
      - **A `Research` action in the series workspace** (`mode=edit`) that sends the open series'
        name and date, and opens a review panel: what was found, each source with its status
        (`ok` / `empty` / `error`), the observations with their page, the valuation per condition,
        and the gaps. Nothing is written until the editor chooses what to take.
      - **What it can take**: the series' text and facts (description, printer, perforation, print
        type, print run, date) and a market value per stamp — written **through the S14 change
        set**, so the review panel, the undo and the commit stay the only way in, and a refused cell
        does not leave half a research applied.
      - **The evidence stays**: each price kept becomes a `SourceObservation` of the real `Stamp`
        (today only `ai_prices_backfill` does that), so a value can always be traced to its page.
      - **A batch door**: a queue in the dashboard for series without any value, running the
        existing `ai_prices_backfill` over the filtered set instead of one series at a time.

      Before any of that, one refactor: the pipeline lives **inside `SeriesExtractionView`**, so
      calling it from DataDesk means either an HTTP round trip with the master key or lifting the
      body into a service both can use (the second is the one consistent with the rules: one
      implementation, in a class, called from the two doors).

      Two things to settle first: the **model is paid** (`OPENCODE_MODEL`, the free models of the
      Console answer 403 from outside), so the button needs a confirmation and the response is worth
      caching per series; and `valuation` of a series is `null` by decision — a set is not the sum of
      its stamps — so the screen shows per-stamp values and says so.

### Collections screens

- [ ] **B3b-2 — the three sizes the series screen still owes the design** (deferred 2026-11-27 on
      purpose, revisit with real data): a **numbered paginator** (`TablePagination` is the house
      one, only dressed as a card today), the `h1` at **26 px** instead of 24
      (`FONT_SIZE_HEADING`), and the meta line one step bigger. None of the three blocks using the
      screen.
- [ ] **Catalogue browser with "Select All in Series"** — out of scope so far. What exists today
      is the "Add stamps" dialog (one stamp, one series, one year).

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

Dates are the day the step closed. Detail (files, decisions, measurements, what broke) is in
`archive/progress-log.md`.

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
colours in the pane, the order inside a date, one control look, our own calendar).

### AI API — real sources (2026-11-24 → 2026-11-26, closed)

A0–A10: the model stopped being the source. Fesofi identifies the series and provides the facts;
prices come from `filatelia.online` and an allowed-site search; valuation is a trimmed mean with the
condition read from the listing; a request has a budget and answers `partial`; and
`check_support()` drops any code, date or number the sources do not carry. Colnect, Delcampe and
Iberphil are out by decision. opencode is the only provider. The module documents itself in
`backend/ai_api/README.md`.

### Normal-user collections (2026-11-26 → 2026-12-01)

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
- **Memory bank trimmed (2026-12-01)**: the mockups were removed, the closed plans and the two
  thousand lines of step log moved to `archive/`, and `activeContext.md` / `progress.md` were
  rewritten to hold only the present and the pending work.

### Earlier (2025-05 → 2026-11-17)

The Flet frontend itself: table with filters and pagination, issue detail card, add/edit/delete of
issues and stamps, the colour picker, the timezone fix, JWT validation on load, the testing suite,
and the DataDesk design (2026-11-17). Detail in `archive/progress-log.md`.
