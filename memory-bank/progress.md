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

**Planned in `datadesk-research-plan.md`** (2026-12-01): **R0 done** (the mockup,
`memory-bank/mockups/datadesk-research.html`; revised the same day: a checkbox per field and
per stamp, and the stamp description in the row) · R1 the pipeline to a service · R2 the screen
by name, updating · R3 create · R4 blocks by name · R5 lookup by Fesofi code · R6 blocks by
range · R7 keep the evidence. **R1 done** (the pipeline is `ai_api/services/research.py`, two
classes, and the view only calls it; 6 new tests). **R2 done** (`/datadesk/research/`: by
name, matched by code, ticks per field and per stamp, written through `/apply`; 23 new
tests). **R3 done** (when nothing matches, the panel creates the series and its stamps with
`create_series`, with a duplicate check; 7 new tests). **R4 done** (a list of names, one request
per line, writing only the defaults; 7 new tests). **R5 done** (a Fesofi code identifies the series
by itself; one of name or code, never both; 8 new tests). **R6 done** (a range of codes, walking
only what no series covered, with its cap; 11 new tests). Next: R7 (keep the evidence).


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
