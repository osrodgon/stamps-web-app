# Collection screens — implementation checklist (2026-11-29)

Ordered steps to implement the three v2 mockups, **screen by screen**:

1. Collections (overview) — `collections-overview-v2.html`
2. Series list — `collection-series-v2.html`
3. Series detail (the stamps) — `collection-series-detail-v2.html`

The detail of every step, with files and acceptance, is in
`memory-bank/collection-screens-polish-plan.md` (O1–O4, L1–L5, D1–D5). This file is only
the order and the ticks: change `[ ]` to `[x]`, add the date and the suite numbers.

A step is done when its tests exist or are updated, the whole suite is green, and the screen
steps have been compared with their mockup (AGENTS.md: real page with stubbed services,
screenshot next to the drawing).

**Git is the user's.** The agent never runs a git command that changes the repository, and
when a commit is requested it hands over the message only. A commit request that names a step
means that step is ticked here first, with its date and suite numbers, and then the message
is written.

---

## Status

| Block | Steps | State |
| --- | --- | --- |
| 0. Base | X0, K0 | done |
| 1. Collections (overview) | O1–O4 | done |
| 2. Series list | L1–L5 | done |
| 3. Series detail | D1–D5 | done (D5 closed 2026-11-30) |

Suites at the start: **backend 1.869 / frontend 887**. No backend change is needed for the
overview or the detail beyond one test that pins `description`.

One branch and one PR per screen; squash before merge. Suggested issues:

- `feature Collections overview v2 with a full card collage and four per row`
- `feature Series list v2 with summary band and completion filter`
- `feature Series detail v2 with compact card and larger stamps`
- `test Guard the filled edit and delete icons` (X0, may go with the first PR)

---

## 0. Base — before any screen

- [x] **X0 — the icons do not move · XS** — done 2026-11-29
  - `frontend/tests/test_action_icons.py`: fails on `EDIT_OUTLINED`, `DELETE_OUTLINED`,
    `CHECK_OUTLINED`, `CLOSE_OUTLINED` and on `✎` / `🗑` in `.py`; pins `ActionIcon` to
    `GREY_700`, its hover colour, a transparent splash and a tooltip.
  - Done when the test is in and no screen changed a single icon.
  - **Done 2026-11-29.** `frontend/tests/test_action_icons.py`, 5 tests: the walk over
    `components/` and `pages/` (outlined variants and glyphs, built from code points) and
    three on the look (default, the caller's hover colour, and a smaller size that leaves
    the colours alone). Frontend suite 887 → **892**. Proved by dropping a throwaway
    `EDIT_OUTLINED` into `components/` and watching it fail.

- [x] **K0 — the locale keys · XS** — done 2026-11-29
  - **Permission granted by the user on 2026-11-29**: the `en.json` / `es.json` files may be
    added to, modified or pruned for this work. The standing "user-managed" rule still
    applies outside it; do not rename keys that other screens use.
  - Add to both languages, with parity (same set, none empty):

    | Key | EN | ES |
    | --- | --- | --- |
    | `collections.complete` | Complete | Completa |
    | `collections.missing_count` | {count} missing | Faltan {count} |
    | `collections.summary_series` | Series | Series |
    | `collections.summary_stamps` | Stamps | Sellos |
    | `collections.summary_split` | {complete} complete · {open} open | {complete} completas · {open} abiertas |
    | `collections.summary_to_find` | {count} still to find | {count} por encontrar |
    | `collections.summary_over_paid` | {value} over paid | {value} sobre lo pagado |
    | `collections.filter_all` | All | Todas |
    | `collections.filter_open` | Open | Abiertas |
    | `collections.filter_complete` | Complete | Completas |
    | `common.more` | more | más |
    | `common.less` | less | menos |

  - Done when the parity test is green and the 12 keys are in both files.
  - **Done 2026-11-29.** The twelve keys are in `en.json` and `es.json` (ten under
    `collections`, two under `common`). New `frontend/tests/test_locales.py` with three
    checks: the same leaf keys, no empty values, the same placeholders. Frontend suite
    892 → **895**.

**Blocks:** K0 blocks L1, L3, L4 and D1. X0 blocks nothing, but goes first so nothing can
slip through afterwards.

---

## 1. Collections (overview) — no backend

- [x] **O1 — the collage fills the card · M** — done 2026-11-29
  - `collection_card.py`: band 168 → 223, cells 56 → 110, no padding, 3 px gap, images
    `expand` + `CONTAIN`, two rows of three; the plate stays `DARK_IMG_BG`.
  - Tests: six images at 110, two rows, `COVER_HEIGHT` = rows + gap, the one-cover and
    no-cover cases.
  - Done when the collage reaches both sides of the card and the stamp reads at 110.
  - **Done 2026-11-29.** A fixed 264×244 plate centred on a white 260 band: one big stamp
    and up to four small ones placed with `Stack`; the big one is painted last and
    covers the inner edges of the others. `MAX_COVERS` 6 → 5. A single cover fills the
    tile. Tests: 25 in
    `test_collection_card.py`; frontend suite **901**.

- [x] **O2 — four per row and the compact body · S** — done 2026-11-29
  - `GRID_COLUMNS` → `{"sm": 12, "md": 6, "lg": 4, "xl": 3}`, `GRID_SPACING` 20 → 16.
  - Card body: padding 12/14, spacing 4, three lines (name 16, meta 12, bar + % 12). The
    menu stays on the name line.
  - Tests: the exact `GRID_COLUMNS` dict, the new paddings.
  - Done when eight collections fit in two rows at 1440 and the card is 336.
  - **Done 2026-11-29.** `GRID_COLUMNS` gains `xl: 3` (four per row from 1200), spacing
    20 → 16. The card body uses its own 12/14 padding and 4 px spacing, not the shared
    `CARD_PADDING`; the menu keeps the name line. Suite **902**.

- [x] **O3 — the count line · XS** — done 2026-11-29
  - The toolbar row becomes a single 14 px count above the grid; `New collection` stays in
    the header.
  - Done when the grid starts ~40 px higher and the empty state still hides the line.
  - **Done 2026-11-29.** `_build_toolbar()` is gone; the count is the column's first
    control, hidden while empty and until the first load ends. The text keeps
    `collections.count` (`Collections: 8`) so there is no `1 collections`. Suite **903**.

- [x] **O3b — the card's actions are icons · XS** — done 2026-11-29
  - `CollectionCard` drops the `PopupMenuButton`: rename and delete are two `ActionIcon`s
    (pencil then bin, `ORANGE_700` / `RED_700` hover, tooltips), each only when the page
    gave its handler.
  - Tests rewritten (27 in `test_collection_card.py`); frontend suite **904**; the mockups
    draw the same two icons.

- [x] **O4 — close-out · S** — done 2026-11-29
  - Browser pass at 1493×900, 1200×800 and 768×900; screenshot next to
    `collections-overview-v2.html`; suites; `activeContext.md` + `progress.md`.
  - **Done 2026-11-29.** Real page with the mock login at 1440×900, 1200×800 and 768×900:
    four columns at 1440/1200, two at 768, the 264 tile centred with its white band, the
    count line, the compact body and the pencil/bin hover (`ORANGE_700` / `RED_700` with
    tooltips) all correct. **Limitation**: headless Chromium does not paint Flutter images,
    so the tile is blank in the capture; the collage is checked by the mockup and tests.
    No fixes needed. Frontend suite **904**.

---

## 2. Series list

- [x] **L1 — the row · S** — done 2026-11-29
  - `issue_progress_card.py`: plate 64 → 104, `Complete` / `N missing` pill (`MINT_*` /
    `AMBER_*`), 3 px amber left border on an open series (padding compensated).
  - Uses `collections.complete` / `collections.missing_count`.
  - Done when the row is ~124 tall and the five columns and the bin have not moved.
  - **Done 2026-11-29.** Plate 64 → 104 (image 96), the `Complete` / `N missing` pill under
    the country, the amber 3 px edge on an open series (padding 8 so the cover does not
    move) and the progress block 220 → 240. Tests: 21 in `test_issue_progress_card.py`;
    suite **911**. Real page at 1440: rows and pills correct; the test user's series are
    all complete, so the amber edge was only checked by the tests.

- [x] **L2 — the paginator is pinned · S** — done 2026-11-29
  - `collection_series_page.py`: the screen is a `Column`; the list is the only `ListView`
    (`expand`), the paginator is its sibling; `PAGE_SCROLL_GUTTER` moves to the list.
  - Done when at 1440×900 and 1366×768 the paginator is visible without scrolling.
  - **Done 2026-11-29.** The screen is a `Column`; a `ListView` holds the loading, error,
    empty and rows (the gutter moved there) and the paginator is its sibling, full width.
    Real pass at 1440×900 and 1366×768: the paginator stays visible while the rows scroll.
    The open series of the data also showed the amber edge from L1. Suite **914**.

- [x] **L3 — the summary band · M (backend + frontend)** — done 2026-11-30
  - [x] Backend: `catalogue`, `total`, `complete`, `open` in the overview; the pinned query
        count goes 5 → 6; `CollectionOverviewSerializer`.
  - [x] Frontend: `CollectionSummaryBand` (ring, four stats), built on load and rebuilt
        after adding stamps.
  - Uses the five `collections.summary_*` keys.
  - Done when the band paints the four figures with the language's separators and hides with
    no stamps.
  - **Done 2026-11-30.** `catalogue` (sum of `market_value_mnh`, each stamp once),
    `complete`/`open` (one extra grouped query) and the already loaded `total` travel in the
    overview; the pinned query count is 6. New `CollectionSummaryBand` with the ring, the
    four stats and the catalogue-over-paid line; the page rebuilds it on load and, through
    `_after_add`, after adding stamps. Real pass at 1440: 100% ring, 26/0 split, 77 / 77,
    paid `-`, catalogue €38.03. Backend **1874**, frontend **922**.

- [x] **L3b — the band hosts the filters, the add action goes to the header · S** — done 2026-11-30
  - No head above the band: the name is the breadcrumb's. `Add stamps` is the header's plus
    (`IconButton`, tooltip) and the filter row (Series, From, To, Sort) lives under a hairline
    inside the band, as variant A of `collection-series-layout-compare.html`.
  - The canonical `collection-series-v2.html` was redrawn the same way (with the L4 chips
    still in the filter row).
  - Checked at 1440 and 1024: band, filters and rows fit; the plus opens the dialog in code.
    Tests 29 in `test_collection_series_page`; frontend suite **920** (the removed
    `summary_label` tests account for the drop from 922).

- [x] **L3c — no chevron, hover instead · XS** — done 2026-11-30
  - The flimsy `›` before the bin is gone: the row is the link, so it turns grey (`BG_ALT`),
    lifts its shadow and shows a pointer on hover; the bin stays as the only trailing icon.
    The mockup rows lost the chevron column too.
  - Flet sends the hover payload as a **bool**, not `"true"`: the first version compared
    strings and never matched, so nothing moved. It now normalises with
    `str(event.data).lower() == "true"`.
  - Tests: 23 in `test_issue_progress_card.py` (hover only when the row can open, shadow up
    and down, pointer); frontend suite **922**.

- [x] **L4 — `All · Open · Complete` · M (backend + frontend)** — done 2026-11-30
  - [x] Backend: `completion=all|open|complete` on `/collections/<pk>/issues/`, whitelisted,
        `open` + `complete` add up to the total.
  - [x] Frontend: `CompletionChips` in the filter row, counts from the overview row; the
        service sends the key and the page resets to page 1.
  - Uses `collections.filter_*`.
  - Done when the chips and the band never disagree.
  - **Done 2026-11-30.** `completion` filters on the existing annotations (two queries
    still); the chips sit in the band's filter row with their counts from the overview.
    Real pass at 1440/1024: `Open` selected returns the open series with its amber edge
    and the band/chips agree. **Found and fixed**: an empty filtered result said "This
    collection has no series yet" and offered "Add your first stamp"; now it says "No
    series match these filters" and hides the action. Backend **1880** / frontend **934**.

- [x] **L4b — the details the pass found · XS** — done 2026-11-30
  - The chips carry the mockup's dots (amber for Open, green for Complete; All has none).
  - The collection cards use a new soft shadow (`SOFT_SHADOW_BLUR` 4 / 0.10) instead of the
    auth cards' 15 / 0.2; the rows' hover lifts it only to 8 / 0.14.
  - The open row's amber edge is a 3 px strip inside a clipped card, so it follows the
    rounded corners instead of ending square; the 1 px outline is kept and the content does
    not move.
  - The filter row fills the card: the trailing expanding spacer is gone, so the series
    name takes the leftover width and the chips end at the right edge.
  - 23 tests in `test_issue_progress_card.py` and 8 in `test_completion_chips.py`; frontend
    **935**. Checked at 1440.

- [x] **L5 — close-out · S** — done 2026-11-30
  - Browser pass at 1493×900 and 1024×800; screenshot next to `collection-series-v2.html`;
    suites; memory bank.
  - **Done 2026-11-30.** Real page at 1493×900 and 1024×800: breadcrumb and header plus,
    band with the complete/open split and catalogue-over-paid, full-width filter row with
    the chips, rows with pill/progress/paid/catalogue, paginator pinned and the no-match
    empty state without the add action. `Open` and `Complete` filter the list; a name that
    matches nothing leaves the chips at All and says so. No fixes. Frontend suite **940**;
    the backend untouched (1881). The no-series empty state is covered by tests (the test
    account has no empty collection).

---

## 3. Series detail (the stamps)

- [x] **D1 — the series in one short card · M** — done 2026-11-30
  - `ExpandableText` (new, `common.more` / `common.less`, `more` under the paragraph) and
    `IssueSpecsGrid(compact=True)`: three columns, label 12, value 14, no icons, notes only
    when there are any. `compact=False` is the admin, untouched.
  - Done when the card is under 240 px for `Isabel II` (226 in the mockup; it was ~350).

- [x] **D2 — the badges on the date line · S** — done 2026-11-30
  - `IssueHeaderSection(badges_in_subtitle=True)`: title row = name + trailing; subtitle =
    date + badges + spacer + read-only chip. Default `False` is the admin layout.
  - Done when the admin tests still pass unchanged.
  - **Done 2026-11-30.** `IssueHeaderSection(badges_in_subtitle=True)` puts the three pills
    on the date line with the read-only chip; the title row is the name (now `expand_loose
    False`, so it truncates in the whole row) and the arrows/counter/bin. The admin keeps
    `False`. Checked at 1493. Tests: 5 in `test_issue_header_section.py`; frontend **955**.

- [x] **D3 — the stamp card · M** — done 2026-11-30
  - `collection_stamp_card.py`: plate 128 → 176, description with `ExpandableText(max_lines=2)`,
    «Your copy» `CELLS_PER_ROW` 3 → 5, a stamp the user does not own as one row.
  - Backend test: the detail's stamp still carries `description`.
  - Done when the two-per-row card is ~240 tall with the copy included and save/remove work.
  - **Done 2026-11-30.** Plate 128 → 176 (picture 168), the stamp's description under the
    pills with `ExpandableText(max_lines=2)`, «Your copy» as one row of five (the note, when
    it exists, is a line under it) and the not-owned case as one line. Checked at 1493; the
    description is real and clamps with `more`; the copy labels are uppercased in the
    component (`str.upper()`), as the compact specs card. The not-owned card keeps the
    `YOUR COPY` caption and adds with the admin's bare plus (`ActionIcon`, grey → green),
    not a text button. The copy block has a fixed `COPY_HEIGHT` (100), so a card with and
    without a copy end at the same line; the form drops the fixed height. Backend test pins
    `description` in the detail; the description is justified through `ExpandableText`.
    Editing swaps the pencil and the bin for **check** (save,
    green) and **close** (cancel, red), as the admin's header; the form lost its bottom
    buttons. The note line is one line with an ellipsis (`expand` + `ELLIPSIS` + tooltip) so
    a long note no longer runs past the card. The form's labels are uppercased too, so the
    display and the edit mode speak the same. Tests: 32 in `test_collection_stamp_card.py`;
    frontend **963**, backend **1882**.

- [x] **D4 — only the stamps scroll · S** — done 2026-11-30
  - `collection_issue_page.py`: `_detail_box` is a `Column(expand=True)` with the header, the
    compact specs card and the `Stamps` head fixed; the cards live in their own `ListView`
    with the gutter; the page itself does not scroll.
  - Done when at 1493×900 the head stays put while the cards scroll and the page does not.
  - **Done 2026-11-30.** The page is a non-scrolling `Column` with the loading/error/detail;
    `_detail_box` keeps the header, the compact card and the `Stamps` head fixed and ends in
    `_stamps_list`, a `ListView` with the gutter that holds the empty text and the cards.
    Checked at 1493×900 and 1100×800: the header stays and the cards scroll; the page does
    not. Tests: 26 in `test_collection_issue_page.py`; frontend **960**.

- [x] **D2b — no duplicate title, actions on the date line · S** — done 2026-11-30
  - The name leaves the body: `IssueHeaderSection(hide_name=True)` drops the title row and
    the breadcrumb carries it. The header keeps only the add plus.
  - The arrows, the `1 / 26` counter and the bin share the **date line** (variant C of
    `mockups/collection-series-detail-head-compare.html`): after the three pills, a spacer
    pushes the read-only chip and the actions to the right, so no footer bar is added and the
    page keeps the height.
  - The chip's label shrank to `collections.catalogue_readonly_short` (`Catalogue · read
    only` / `Catálogo · sólo lectura`) — at 1024 the long sentence pushed the printed figure
    off the line — and the full sentence travels in the chip's tooltip.
  - Checked in the app at 1493 and 1024; the canonical `collection-series-detail-v2.html` was
    redrawn the same way (and its not-owned card now uses the plus). Frontend **966**.

- [x] **D5 — close-out · S** — done 2026-11-30
  - Browser pass at 1493×900 and 1100×800 with the real data. The screen holds the
    mockup's shape: the crumb carries the name (no `h1`), the date line carries the three
    pills, the read-only chip, the arrows, `1 / 25` and the bin; the compact card is the
    same block, the `Stamps` head has its summary beside it, the cards are two per row and
    the copy is the row of five. At 1100 the print shop wraps, the date line still fits and
    the copy labels have room.
  - Two things the pass found and fixed: the date read **"29 de December of 1975"** — the
    English form was the Spanish sentence with English words (`fmt_date`), now
    `29 December 1975`, as the mockup draws it, and the Spanish months went lowercase
    (`junio`, not `Junio`); and the card's `Face Value` / `Color` were two lines where the
    mockup has one, which made every card taller than the drawing.
  - Frontend **1015** / backend **1915**.

- [x] **D5b — migrations, backups and the maintenance commands · M (backend)** — done 2026-11-30
  - The detail close-out grew a second half on 2026-11-30: production cannot migrate a
    schema change and the `system` restore fails. Diagnosis and decisions are in
    `progress.md` ("D5b — migrations, backups and the maintenance commands").
  - **Decisions taken (2026-11-30)**: the production database was already restored to the
    latest version, so **no adoption step** is written; `datadesk` enters the `stamps`
    group; `users_api` and `config_api` stay inside `stamps`;
    `stamps_clean_migrations` leaves the repository.
  - **`stamps_db_reset` is done (2026-11-30)**: drop every table, then apply the committed
    migrations; `--regenerate-migrations` adds the clean + `makemigrations` pair. 15 tests.
  - **Everything else is in**: the migrations are un-ignored (the files are there to
    `git add`), `stamps_clean_migrations` is gone, the production start runs
    `migrate --noinput` before `gunicorn`, CI runs `makemigrations --check`, the three
    commands share `config_api.db_groups.AppGroups`, backups use natural keys on both
    sides, the restore repairs the content types and runs `migrate`, `clear_data` offers a
    backup and needs `--yes` with `--noinput`, and the three READMEs describe all of it.
    Restore of an old `system` dump reproduced and fixed in a scratch database.
    18 tests; backend **1915**.

---

## Dependencies at a glance

- **K0** → L1, L3, L4, D1.
- **O1/O2/O3** share `collection_card.py` + `collections_page.py`: one branch, three commits.
- **L3** needs its backend half; **L4** needs its own. L1 and L2 are frontend-only and can go
  first inside the branch.
- **D1** introduces `ExpandableText`, which **D3** reuses; **D4** comes after D1 because the
  compact card is what leaves room for the scroll area.
- Nothing here touches DataDesk or `/api/v1/` contracts already in use; the only backend
  additions are fields and one parameter, and the admin screens keep their defaults.

## Log

- 2026-11-29 — checklist created from the three mockups; nothing implemented. Locale
  permission recorded (K0).
- 2026-11-29 — **X0 done**: `test_action_icons.py`, 5 tests, frontend **892**. Next: **K0**
  (the twelve locale keys), then O1.
- 2026-11-29 — **K0 done**: the twelve keys in both languages and `test_locales.py`
  (parity, emptiness, placeholders); frontend **895**. Base block closed; next: **O1**.
- 2026-11-29 — **O1 done**: the card's collage is a fixed 264×244 tile with one big stamp and
  up to four small ones, overlapping 2–4 px; a single cover fills the tile. Frontend **901**.
  Next: **O2** (four per row and the compact body).
