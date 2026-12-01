# Collection screens — the three mockups, step by step (2026-11-29)

Plan for the three v2 mockups of the collection screens: the overview
(`collections-overview-v2.html`), the series list (`collection-series-v2.html`) and the
series detail (`collection-series-detail-v2.html`). It turns the drawings into ordered
steps with files, tests and acceptance, and it records what cannot be built as drawn.

Nothing here is implemented yet. The **implementation order and the ticks** live in
`collection-screens-checklist.md`: collections (overview) → series list → series detail.

---

## 1. What the user asked for

| Screen | Complaint | Answer in the mockup |
| --- | --- | --- |
| Series list | The stamp looks too small | Plate 64 → **104** px, taller row |
| Series list | The screen looks empty | **Summary band** under the title (ring, series, stamps, paid, catalogue) and a completion filter with counts |
| Series list | The paginator is below the fold | The screen becomes a **column**: the list is the only thing that scrolls, the paginator is pinned at the bottom |
| Series detail | The series block is too big | The eight specs in **one short card** (~350 → ~225 px), description clamped to two lines, notes only when there are any |
| Series detail | The stamps are too small | Plate 128 → **176** px |
| Series detail | The stamp's description is missing | `Stamp.description` painted under the codes, clamped to two lines |
| Series detail | The stamp card's copy block is too tall | «Your copy» as **one row of five**, and a stamp the user does not own as one line |
| Collections | The stamps are small and it does not read as a collage | **One big cover and up to four small ones** on a fixed tile, overlapping a few pixels, instead of six 56 px stamps floating in a 168 px band |
| Collections | Everything takes too much space | **Four cards per row** and a three-line body; the toolbar row becomes one count line |
| Both | The mockups' type is smaller than the app's | Every size is one of the app's tokens: **12 / 14 / 16 / 24 / 32**, never 10.5, 11, 13, 17 or 26 |
| Series detail | The whole screen scrolls | **Only the stamp cards scroll**: the title, the figures, the series card and the `Stamps` head stay fixed |

## 2. Rules that do not change (read before writing any step)

- **Icons are the ones the app already has.** Every icon action goes through
  `components/buttons/action_icon.py` (`ActionIcon`) with the **filled** Material
  icons — `ft.Icons.EDIT`, `ft.Icons.DELETE`, `ft.Icons.CHECK`, `ft.Icons.CLOSE` —
  and **never** the `*_OUTLINED` variants, never an emoji or a text glyph (`✎`, `🗑`).
  The look is the current one: `GREY_700` by default, `ORANGE_700` on hover for edit,
  `RED_700` for delete, transparent splash, tooltip instead of a label. The size comes
  from `ISSUE_ACTION_ICON_SIZE` (24) and may be lowered per call site with the `size`
  argument of `ActionIcon` — **only the size**, not the colour, the hover or the shape.
  One rule for every screen (admin header, series list, series detail, stamp card).
  Step **X0** adds a test that fails if an outlined variant or a glyph comes back.
- **The app's type scale, exactly.** `components/constants.py` gives five sizes — 12
  (`FONT_SIZE_XS`: labels, codes, pills, meta), 14 (`FONT_SIZE_DEFAULT`: body, dates,
  values, buttons), 16 (`FONT_SIZE_SMALL_HEADING`: a series' or a stamp's name), 24
  (`FONT_SIZE_HEADING`: the list's title) and 32 (`FONT_SIZE_XLARGE`: the detail's
  title, which is what `IssueHeaderSection` paints today). The mockups were redrawn at
  those sizes and the comparison is done at those sizes; 10.5, 11, 13, 17, 18 and 26 px
  are gone. `components/colors.py` for colour, as before.
- **The house controls.** `TextField`, `Dropdown`, `PrimaryButton`, `DefaultButton`,
  `LinkButton`, `ActionIcon`. The mockups draw the same shapes.
- **A screen step is compared with its mockup** before it is called done (AGENTS.md):
  real page with stubbed services, screenshot next to the drawing.
- **Tests are part of the step**, and the whole suite stays green (backend 1.869 /
  frontend 887 at the time of writing).
- **Locale keys**: the files were user-managed, but **the user authorized the agent on
  2026-11-29** to add, modify or delete keys for this work. The twelve keys of §7 are
  step **K0** in the checklist and are written in both languages, with parity — without
  renaming keys other screens already use.

## 3. Decisions closed

1. **The list stays a list.** No two-column card grid: the cover is the complaint, and
   a grid gives less stamp per screen. Recorded so it is not reopened.
2. **The summary band is the only new block**, and every number in it comes from the
   overview payload (`GET /collections/`) — no second request. The head's meta line
   keeps what it has (`series · stamps · paid`); the missing/complete counts live in the
   band, so the same number is not written twice.
3. **The completion filter is a query parameter** (`completion=all|open|complete`),
   because filtering only the current page would lie with 15 of 28 series on screen.
4. **The detail's specs card is the same component with `compact=True`**, not a second
   component: the admin keeps `compact=False` and its edit mode untouched.
5. **The badges keep their look** (label + coloured pill, `_badge()`), only their line
   changes: the detail puts them on the date line.
6. **The clamped paragraph is a component** (`ExpandableText`) used by the specs card
   and the stamp card. Flet cannot put a clickable span inside a `Text`, so `more` sits
   right under the paragraph; the mockups draw it that way, so the comparison does not
   report a difference that is not there.
7. **`catalogue` of a collection = `Sum(market_value_mnh)` of the stamps the user
   owns**, each stamp once whatever its quantity (same rule as the `stamps` counter).
   It is a catalogue value, not a market price.
8. **The detail's stamp description is already in the payload** (`StampResponseSerializer`
   excludes only `updated_at`). No backend change for it; a backend test pins it.
9. **The detail scrolls only its stamps.** The header, the figures, the series card and
   the `Stamps` head are fixed; the cards live in their own `ListView`. The page itself
   never scrolls. The list screen already works this way with the paginator pinned (L2),
   so the two screens share the shape.
10. **The mockups speak the app's type scale.** Every size in the three HTML files is 12,
    14, 16, 24 or 32 px, mapped to the element the app gives it; the h1 of the detail is
    32 because that is what the real `IssueHeaderSection` renders, not the 26 of the
    first drawing.
11. **The overview's collage is a fixed tile with overlapping covers.** The first five
    covers whose file exists (the cap drops 6 → 5) are placed at pixel offsets on a
    264×244 plate centred on a white band: one big stamp (154×148) with a small one
    under it (154×106) and two or three on the right (154 wide, 78–116 tall). The right
    column starts 50 px inside the big one and the small one 22 px, and the big is
    painted last, which is what makes the pile read. The tile is the same
    at any card width (the narrowest card is 276, so it fits), and a collection with one
    cover is the special case: that stamp fills the tile. No hero card.
12. **Four cards per row from `xl` (1200)**, three from `lg` (992), two from `md` (768),
    one below. The card is not made wider to fit the stamps; the tile is fixed and
    centred, with more air on the wider cards.
13. **The series screen has no head and no second card.** The collection's name is the
    breadcrumb's, `Add stamps` is the header's plus, and the band carries the figures with
    the filters under a hairline (variant A). The old head meta and the filter card are gone.

## 4. Contract changes

### 4.1 `GET /collections/` (overview) — four fields more

| Field | Type | Meaning |
| --- | --- | --- |
| `catalogue` | decimal as string, `null` | `Sum(market_value_mnh)` of the stamps the user owns; `null` when none carries a value |
| `total` | int | Stamps in the series the collection holds (the ring's denominator) |
| `complete` | int | Series where `owned >= total` |
| `open` | int | Series where `owned < total` |

`catalogue` rides in the existing `__counts()` aggregate (no extra query). `total` is
the sum of `__stamps_per_issue()` (already loaded). `complete`/`open` need
`owned` per series, **one new query** (`__owned_per_issue`): the page goes from **5 to
6 queries**, which the pinned test must be updated to say.

### 4.2 `GET /collections/<pk>/issues/` — one parameter more

| Param | Values | Effect |
| --- | --- | --- |
| `completion` | `all` (default), `open`, `complete` | `open` → `owned_stamps__lt=F("total_stamps")`; `complete` → `owned_stamps__gte=F("total_stamps")`; anything else → `all` |

Both annotations already exist in `__queryset()`, so this is a filter, not a query.

## 5. Series list — steps

### L1 — The row (`IssueProgressCard`) · S

**Files:** `frontend/components/collection/issue_progress_card.py`,
`frontend/tests/test_issue_progress_card.py`.

- `THUMBNAIL_SIZE` 64 → **104** (image 96 inside, 4 px of plate), `BAR_HEIGHT` stays 6.
- The identity keeps its three lines (date, name at 16, country · type) and gains a
  **completion pill** under them:
  - complete → `MINT_BG` / `MINT_INK`, text `collections.complete`;
  - open → `AMBER_BG` / `AMBER_INK`, text `collections.missing_count` with
    `total - owned`;
  - a series with `total_stamps == 0` shows no pill.
- An **open series carries a 3 px amber left border**; the padding on that side drops by
  3 so the plate does not move between an open and a complete row.
- The progress block goes from 220 to **240** px wide; the five columns and the bin stay
  where they are (the bin outside the clickable area, plan D3).
- **Tests:** plate 104; the pill says `Complete` / `3 missing`; no pill at 0 stamps; the
  amber border exists only on the open row; the four values and the bin are still there.
- **Acceptance:** the row is ~124 px tall and the stamp reads at ~96 px; nothing else in
  the row moved.

### L2 — The screen is a column and the paginator is pinned · S

**Files:** `frontend/pages/collection/collection_series_page.py`,
`frontend/tests/test_collection_series_page.py`.

- `content_area.content` becomes
  `ft.Column([head, summary_band, filters, list_view, pagination], expand=True)`:
  - `list_view` = `ft.ListView(expand=True, spacing=10, padding=right PAGE_SCROLL_GUTTER)`
    holding loading, error, empty and the rows — **the only scrollable thing**;
  - `pagination` is a sibling of the list, full width, no scroll, with the card look it
    already wears (white, `ROW_BORDER`, radius 8) and `margin=0`.
- `PAGE_SCROLL_GUTTER` moves from the outer `ListView` to the inner one.
- **Tests:** the paginator is not a descendant of the `ListView`; the `ListView` has
  `expand=True`; the outer container is a `Column`; changing page does not rebuild the
  head.
- **Acceptance:** at 1440×900 and 1366×768 the paginator is visible without scrolling,
  with the filter card closed and with the "More filters" panel open (there is none on
  this screen, but the empty/error states must not push it out either).

### L3 — The summary band · M (needs §4.1)

**Backend files:** `backend/collections_api/services/collection_overview_service.py`,
`backend/collections_api/api/serializers/collection_overview_serializer.py`,
`backend/collections_api/test/test_collection_overview.py` (or the existing file).
**Frontend files:** `frontend/components/collection/collection_summary_band.py` (new),
`collection_series_page.py`, `frontend/tests/test_collection_summary_band.py` (new).

- Backend: the four fields of §4.1; the pinned query count goes 5 → 6.
- Frontend `CollectionSummaryBand(summary: dict, lang: str)`, an `ft.Container`:
  - **ring**: `ft.ProgressRing(value=owned/total, stroke_width=8, width=66, height=66,
    color=SKY_BLUE, bgcolor=BG_ALT)` inside a `ft.Stack` with the percentage centred
    (`ft.Text` bold); determinate `value` is supported by Flet 0.84 (checked);
  - **four stat blocks** separated by hairlines: Series (`28`, sub `25 complete · 3 open`),
    Stamps (`85 / 118`, sub `33 still to find`), Paid (`1.240,00 €`, sub `for 85 stamps`),
    Catalogue (MNH) (`…`, sub `… over paid`, green when positive);
  - `visible=False` when `total == 0`, so an empty collection does not draw a 0% ring.
- The page builds it in `_load_collection()` and **rebuilds it after adding stamps**
  (`_after_add` must call `_load_collection()` again, not only `load_series()`).
- **Tests:** the band paints the four figures with the language's separators; the ring
  value is `owned/total`; hidden with no stamps; the page passes the row through and
  refreshes after a successful add.

### L4 — `All · Open · Complete` · M (needs §4.2)

**Backend files:** `collection_issues_service.py`, the series view, its tests.
**Frontend files:** `frontend/components/collection/completion_chips.py` (new),
`frontend/services/collection_item_service.py` (`get_series(completion=…)`),
`collection_series_page.py`, tests.

- Backend: the `completion` parameter of §4.2, whitelisted in the view; `open` and
  `complete` are exclusive and add up to the total.
- `CompletionChips`: three pills in the filter card, right of the sort selector, with
  their counts (`All 28`, `Open 3`, `Complete 25`), the selected one in `SKY_BLUE` text
  over `SKY_BLUE` 12% (`ft.Colors.with_opacity`), `on_change(key)`.
- The counts come from the overview row (`series`, `open`, `complete`), so the chips and
  the band can never disagree.
- Choosing one resets to page 1 and reloads; the name and year filters stay applied.
- **Tests:** the service sends `completion=open`; the page keeps the key and resets the
  page; the chips paint their counts and the selected state; an unknown key is ignored.

### L4b — The details the pass found · XS

**Files:** `components/collection/completion_chips.py`, `collection_card.py`,
`issue_progress_card.py`, `collection_summary_band.py`, `collection_stamp_card.py`,
`components/constants.py`, their tests.

- The chips get the mockup's colour dots: amber for Open, green for Complete, none for All.
- A new `SOFT_SHADOW_BLUR` 4 / `SOFT_SHADOW_OPACITY` 0.10 replaces the auth cards' 15 /
  0.2 in the collection cards; the series row keeps its hover one step above (8 / 0.14).
- The open row's edge is no longer a left border (square ends): a 3 px amber strip inside
  a `Stack`, with the card clipping to its radius, so the bar follows the corners. The
  1 px outline stays and the content keeps its position.
- The filter row fills the card: the trailing expanding spacer is removed, so the series
  name field takes the leftover width and the chips end at the right edge.

### L5 — Close-out of the list · S

Browser pass at 1493×900 and 1024×800 with stubbed services, screenshot next to
`collection-series-v2.html`; the new locale keys present in both languages; suites green;
`activeContext.md` and `progress.md` updated.

## 6. Series detail — steps

### D1 — The series in one short card · M

**Files:** `frontend/components/table/issue_detail/issue_specs_grid.py`,
`frontend/components/text/expandable_text.py` (new, with its `__init__.py`),
`frontend/tests/test_issue_specs_grid.py` (new), `test_expandable_text.py` (new).

- `IssueSpecsGrid(issue, compact: bool = False)`.
- `compact=True` (the collection detail):
  - eight specs in a `ResponsiveRow` of **three columns** (`col={"sm": 12, "md": 4}`),
    **no icon**, label at 12 uppercase `GREY_700`, value at 14, `row_spacing=8`;
  - description: `ExpandableText(text, max_lines=2)` with a `more` / `less` link
    (`common.more`, `common.less`) and the full text in the tooltip;
  - **notes only when `issue.get("note")` has text** — no `None.` block.
- `compact=False` (the admin) renders exactly what it renders today, edit mode included.
- `ExpandableText(text, max_lines=2)`: a `ft.Column` with the `ft.Text(max_lines=…,
  overflow=ELLIPSIS, tooltip=text)` and a `LinkButton` that toggles `max_lines` and
  calls `self.update()`.
- **Tests:** compact paints the eight values without `ft.Icon`; description clamped and
  expandable; notes absent when empty and present when not; the default mode keeps its
  icons and its notes block.
- **Acceptance:** the card is under 240 px for the real `Isabel II` series (226 in the
  mockup, no `more` because its description fits); it was ~350.

### D2 — The badges move to the date line · S

**Files:** `frontend/components/table/issue_detail/issue_header_section.py`,
`frontend/pages/collection/collection_issue_page.py`, tests.

- New argument `badges_in_subtitle: bool = False`.
- `True`: the title row is the name plus `trailing` (arrows, counter, bin); the subtitle
  is `date · badges · spacer · subtitle_trailing` (the read-only chip). The badges keep
  `_badge()` — label + coloured pill — and their colours; only the line changes.
- `False`: the admin's layout, byte for byte.
- **Tests:** with the flag the badges are in the subtitle row and the title row has only
  the name and the trailing controls; without it the layout is the one the admin asserts
  today.

### D3 — The stamp card · M

**Files:** `frontend/components/collection/collection_stamp_card.py`,
`frontend/tests/test_collection_stamp_card.py`,
`backend/collections_api/test/test_collection_issue_detail_api.py`.

- `PLATE_SIZE` 128 → **176** (image 168).
- Under the pills, the **description** with `ExpandableText(max_lines=2)`; nothing when
  `stamp["description"]` is empty.
- «Your copy»: `CELLS_PER_ROW` 3 → **5**, one row of five; the caption and the two
  `ActionIcon`s stay as they are.
- A stamp the user does not own: **one row** — `collections.no_copy` and `Add my copy`
  side by side, the block still dimmed at 0.62.
- The edit form is untouched (two rows of three fields); it is a form, not a display.
- Backend test: the detail's stamp carries `description` (pins the field against a
  future `exclude`).
- **Tests:** plate 176; description painted, absent when empty; five cells in a single
  `Row`; the not-owned case is a `Row` with the button; save/remove still work.
- **Acceptance:** with two cards per row at 1440 the plate is 176 and the card is
  ~240 px tall, copy included.

### D4 — Only the stamps scroll · S

**Files:** `frontend/pages/collection/collection_issue_page.py`,
`frontend/tests/test_collection_issue_page.py`.

- `content_area.content` stops being a `ListView`; it becomes a `Column(expand=True)`
  holding the loading bar, the error box and `_detail_box`.
- `_detail_box` is a `Column(expand=True)` whose fixed children are
  `IssueHeaderSection`, `IssueSpecsGrid(compact=True)` and `_stamps_head()`; its last
  child is an `ft.ListView(expand=True, spacing=16, padding=right
  PAGE_SCROLL_GUTTER)` with `_empty_text` and `_cards_row` inside.
- `PAGE_SCROLL_GUTTER` moves from the outer container to the inner list, so the floating
  scrollbar sits beside the cards and not beside the title.
- **Tests:** the cards' `ListView` is the only scrollable control on the screen; the
  header, the specs card and the `Stamps` head are its siblings, not its children;
  `_cards_row` keeps its `ResponsiveRow` and its two-per-row `col`; the empty state is
  inside the scroll area; the page still updates after a copy is saved.
- **Acceptance:** at 1493×900 and 1100×800 the title, the figures, the series card and
  `Stamps` stay in place while the cards scroll, and the page itself does not scroll;
  at 1024×700 the fixed part still leaves room for a card and a half.

### D2b — The name goes, the actions move to the date line · S

**Files:** `components/table/issue_detail/issue_header_section.py`,
`pages/collection/collection_issue_page.py`, their tests, `assets/locales/*.json` (one key)
and the canonical `mockups/collection-series-detail-v2.html`.

- `IssueHeaderSection(hide_name=True)` returns only the date line; the breadcrumb already
  carries the series' name.
- The arrows, the position counter and the bin live **on the date line** (variant C of
  `mockups/collection-series-detail-head-compare.html`): the row is the date, the three
  pills, an expanding spacer, the read-only chip, `‹`, the counter, `›` and the bin. No
  footer, no extra bar, and the header's right area keeps only the add plus.
- At 1024 the full chip sentence pushed the printed figure off the line, so the chip got a
  short label (`collections.catalogue_readonly_short`) with the long sentence in its tooltip.
- The mockup is redrawn the same way; its not-owned card uses the admin's plus.
- **Tests:** the title row is gone with the flag; the date line holds the chip, the arrows,
  the counter and the bin; there is no `_footer` any more; the chip's label and tooltip.

### D5 — Close-out of the detail · S

Browser pass of the real page with stubs at 1493×900 and 1100×800, screenshot next to
`collection-series-detail-v2.html`; keys; suites; memory bank.

### X0 — The icons do not move · XS

**Files:** `frontend/tests/test_action_icons.py` (new).

- A test that walks `frontend/components/` and `frontend/pages/` and fails on
  `EDIT_OUTLINED`, `DELETE_OUTLINED`, `CHECK_OUTLINED`, `CLOSE_OUTLINED`, and on the
  glyphs `✎` / `🗑` in `.py` files.
- A second test that `ActionIcon` keeps `GREY_700` by default, the hover colour it is
  given, a transparent splash and a tooltip.
- **Why:** a mockup is drawn with the app's own controls, and the three v2 mockups now draw
  the filled Material icons with `GREY_700` and the same hover. This test is what stops an
  outlined variant, or a glyph, from reaching the code later.

## 6b. Collections overview — steps

### O1 — The fixed tile with overlapping covers · M

**Files:** `frontend/components/collection/collection_card.py`,
`frontend/tests/test_collection_card.py`.

- `MAX_COVERS` 6 → **5**: the collage paints the first five covers whose file exists.
- The cover band is **white** and 260 tall; inside it a **264×244 plate** (dark,
  radius 8, soft shadow) is centred. `COVER_PADDING` 0. The plate is the collage, not the
  whole card.
- Covers are placed with `ft.Stack` and containers at pixel offsets: the big stamp is
  154×148 on the left; with four or five covers a small one (154×106) sits under it, and
  the right column (154 wide, two slots of 116 or three of 78) starts 50 px inside the
  big one. The big is painted **last**, so it covers the inner edges of the right column
  and of the small stamp; that is what reads as a pile.
- Fewer covers: two are the big stamp plus one full-height on the right; three add a second
  right slot; one is the special case and fills the tile (252×232); zero keeps the
  placeholder.
- **Tests:** the slot geometry for 1–5, the paint order and the overlaps, the tile's size and
  plate, the zero padding and the cap at five.
- **Acceptance:** at 1440 the tile shows one big and up to four small covers, the smallest
  slot is 100×78 (not 56), and nothing is cropped.

### O2 — Four cards per row and a three-line body · S

**Files:** `frontend/pages/collection/collections_page.py`,
`frontend/components/collection/collection_card.py`, their tests.

- `GRID_COLUMNS` `{"sm": 12, "md": 6, "lg": 4}` → **`{"sm": 12, "md": 6, "lg": 4, "xl": 3}`**
  (four per row from 1200, three from 992), `GRID_SPACING` 20 → **16**.
- Card body: `CARD_PADDING` 20 → **12 horizontal / 14 vertical** (a local padding, not the
  shared constant), column spacing 6 → **4**, `meta` at 12 and the bar with its percentage on
  its own line at 12. The menu keeps its place on the name line.
- **Tests:** `CollectionsPage.GRID_COLUMNS` is the new dict; the four-per-row width is not
  asserted (Flet does not lay out in tests), but the card's paddings and the body's controls
  are.
- **Acceptance:** at 1440 eight collections fit in two rows and the page shows them all
  without scrolling; the card is 336 px wide.

### O3 — The toolbar row becomes a count line · XS

**Files:** `frontend/pages/collection/collections_page.py`, its tests.

- The toolbar container (count + expander) is replaced by a single `ft.Text` at 14 above the
  grid; `New collection` stays in the header's right area (D1).
- **Tests:** the count line is above the grid and not a toolbar row; `count_label()` is
  unchanged; the empty state still hides the line.
- **Acceptance:** the grid starts ~40 px higher than today with no other change.

### O3b — The card's actions are the pencil and the bin · XS

**Files:** `frontend/components/collection/collection_card.py`,
`frontend/tests/test_collection_card.py`.

- The card's `PopupMenuButton` goes: rename and delete become two `ActionIcon`s, the
  pencil then the bin, `GREY_700` with `ORANGE_700` / `RED_700` hover and their tooltips,
  exactly as the admin header and the stamp card draw them. Each icon appears only when
  the page passes its handler, and both keep the name line.
- The mockups draw the same two icons in every card.
- **Tests:** no handlers → no icons; both → `EDIT` then `DELETE` with their hover colours
  and tooltips; one handler → one icon; each calls its handler with the row.

### O4 — Close-out of the overview · S

Browser pass of the real page with stubs at 1493×900, 1200×800 and 768×900, screenshot next
to `collections-overview-v2.html`; suites; memory bank.

## 7. New locale keys (K0 — authorized by the user on 2026-11-29)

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

`collections.paid`, `collections.catalogue`, `collections.progress`,
`collections.add_my_copy`, `collections.no_copy`, `stamps.mint`, `stamps.used` and
`stamps.total_printed` already exist and are reused.

## 8. Risks

- **Per-side border in Flet**: `ft.Border(left=…)` with the other three sides is fine,
  but the amber bar must not shift the plate — compensate the left padding (−3 px).
- **`owned_stamps__gte=F("total_stamps")`** filters on two subquery annotations. It works
  on PostgreSQL; the suite runs on the project's database, and the test asserts both
  counts so a silent no-op would fail.
- **`ExpandableText` inside a `ListView`**: toggling `max_lines` reflows the row; the
  component must call `self.update()` and not rely on the page.
- **`ProgressRing`**: determinate `value` exists in Flet 0.84 (signature checked). If it
  renders as an indeterminate spinner, the fallback is the horizontal bar of the row.
- **The band is rebuilt on every page load** (`_load_collection`): with the name cached
  for the series screen it is one request per visit, not per page of series.
- **The detail's fixed part at a short window**: the bar (72) plus the head (~110), the
  specs card (~200) and the `Stamps` head (~40) take ~420 px, so below a ~700 px window
  the cards area is short. Accepted for now; if it hurts, the specs card joins the scroll
  area below a height breakpoint (not built, not decided).
- **The overview's tile at four per row**: the tile is 264 px wide and the narrowest card
  at 1200 is 276, so it fits with 6 px to spare; on wider cards the white band simply has
  more air. The single-cover case fills the tile, so it cannot look like a thumbnail.
- **Mockup drift**: the mockups now draw the real filled icons, the badge's label + pill
  and the app's type scale; any other difference is listed in §3.6 and in the step it
  belongs to.

## 9. Out of scope

- Two-column card grid for the series list (decided against, §3.1).
- A featured/hero collection card or a paid figure on the overview card: the overview
  stays a homogeneous grid of covers, name, series, stamps and progress.
- The numbered paginator (`B3b-2`), the `h1` at 26 px and the meta line's size.
- Per-series thumbnails inside the list row, or the series' catalogue codes: the payload
  does not carry them.
- Notes in the compact specs card when they are empty.
- Any change to the admin screens beyond the `compact` / `badges_in_subtitle` flags.

## 10. Log

- 2026-11-30 — **D4 done**. The page is a non-scrolling `Column`; the header, the compact
  card and the `Stamps` head are fixed and `_stamps_list` — a `ListView` with the gutter —
  holds the empty text and the cards. Checked at 1493×900 and 1100×800: the header stays
  while the cards scroll; the page itself does not. Tests 26 in the page; frontend 958 → 960.
- 2026-11-30 — **D3 done**. The stamp card's plate goes 128 → 176, the description (from the
  payload) sits under the pills with `ExpandableText`, «Your copy» is one row of five (the
  note, when present, is a line below) and a stamp the user does not own is a single line
  with its button. The copy labels are uppercased in the component, and the not-owned block
  keeps the `YOUR COPY` caption with the admin's bare plus (`ActionIcon`, grey → green)
  instead of a text button. Editing swaps the pencil and the bin for check/close (save green,
  cancel red) as the admin's header, and the form loses its bottom buttons. The copy block
  keeps a fixed `COPY_HEIGHT` so both cards of a row end together (the form drops it while
  editing). The note line is clamped with an ellipsis and the form's labels are uppercased
  like the display's. Backend test pins `description` on the detail. Tests 32 in the card;
  frontend 955 → 957, backend 1881 → 1882; checked at 1493.
- 2026-11-30 — **D2b done, variant C**. The `h1` is gone (`hide_name`), the breadcrumb carries
  the name, and the arrows/counter/bin share the date line with the read-only chip; the header
  keeps the add plus. At 1024 the long chip pushed the printed figure off the line, so the chip
  says `Catalogue · read only` with the full sentence in the tooltip. The canonical detail
  mockup was redrawn. Frontend 963 → 966.
- 2026-11-30 — the head comparator gained a third variant, **C**: the arrows, the counter and
  the bin at the end of the date line, after the chip. It fits at 1440; at 1024 the chip and
  the actions compete and the chip would have to shrink or move. B stays chosen.
- 2026-11-30 — detail head without the duplicate name: `mockups/collection-series-detail-head-compare.html`
  draws A (actions in the header next to the add button) and B (arrows, counter and bin in a
  footer pinned like the list's paginator). Waiting for the choice; it would be **D2b**.
- 2026-11-30 — **D2 done**. `IssueHeaderSection(badges_in_subtitle=True)` moves Mint / Used /
  Printed to the date line, with the read-only chip; the title row is the name and the
  arrows/counter/bin, and the name fills it (`expand_loose` off) so D7's ellipsis still
  works. The admin keeps the default. Tests 5; frontend suite 950 → 955; checked at 1493.
- 2026-11-30 — **D1 done** (and the two things the first look found). `ExpandableText`
  justifies the paragraph by default, so the series and stamp descriptions line up with the
  admin's. The compact labels are
  uppercased in the component (`str.upper()`), not in the locale files; and `more` expands
  with `max_lines=1000`, because Flet treats a property set to `None` as unchanged and the
  clamp stayed at two lines. The expanded card shows the whole description and turns the
  link into `less`. Checked at 1493. `ExpandableText` (clamped text, `more`/`less` under it, link
  only for long text) and `IssueSpecsGrid(compact=True)`: eight specs in three columns,
  12/14 type, no icons, notes only when present, card margin 0 and 12/6 padding. The
  collection detail passes `compact=True`; the admin keeps its icons and edit mode. The card
  is ~234 px at 1493 (was ~350). Tests 4 + 6; frontend suite 940 → 950.
- 2026-11-30 — **moving between series keeps the frame, as the list does when it filters**.
  The detail was rebuilt on every arrow or bracket (`push_route` → `route_change` cleared
  the views and built a new page), so the body went blank with the thin bar while it made
  three requests, and the header came back a moment later. Now `route_change` asks the
  current screen first: `CollectionIssuePage.takes_route(route)` says yes only for another
  series **of the same collection**, and then `open_route(route)` fetches that series in
  place — the body dims to 0.5, the new series arrives, it comes back up — exactly what
  `_set_loading()` does in the list. The route still moves with `push_route`, so the URL,
  the back button and a reload agree with the screen (`self.route` and `self._issue_id`
  are the ones updated); the two reference lists are not asked again; the drawer, the
  breadcrumb and the keyboard handler stay where they are. The loading rule moved to
  `StandardPage.show_loading(bar, content, loading, has_content)` so the list and the
  detail cannot drift, and `RouteResolver.detail_ids()` is the single parse of the
  pattern (the screens now import the resolver, so its page imports are local).
  Measured in Chromium: `]` costs **one** request instead of three, no white frame in a
  14-shot burst, and with the body slowed to 1.2 s the dim is the visible state. What the
  frame does not keep is the inner card (header, specs, cards are rebuilt), by design.
  14 tests (6 routing/hook in `test_main.py`, 8 in `test_collection_issue_page.py` and
  the ids); frontend **1001 → 1015**.
- 2026-11-30 — **`[` and `]` walk the collection, as in DataDesk**. In the series list they
  page (`]` forward, `[` back, stopping at the ends); in the **detail** they open the next
  and previous series, the same thing the arrows do. The page takes
  `page.on_keyboard_event` in its constructor (and `route_change` clears it, so the next
  screen does not inherit the keys). The keys are taken **with modifiers too**, because a
  Spanish keyboard types them with AltGr, which arrives as Ctrl+Alt.
- What keeps its keys is the cursor: the three filter fields of the list mark focus
  (`on_focus`/`on_blur`), a copy being edited does not walk away (the card exposes
  `editing`), and a dialog on screen takes them too — `core/dialogs.py` (`Dialogs.is_open`)
  reads Flet's own stack and the page's overlay, because the house dialogs live in the
  overlay and the notifications go through `show_dialog`. No hint line yet. 22 tests;
  frontend **1001**.
- 2026-11-30 — **the series list stopped jumping when a filter runs**. The thin
  `ProgressBar` was the first child of the scrolling list, so showing it for every
  request pushed all the cards down by its height plus the list's 10px spacing and back:
  two jumps per keystroke, one when it appeared and one when it went. `_set_loading()`
  now keeps it for a blank screen only (the cold load) and fades the list
  (`LOADING_DIM` 0.5, `animate_opacity` 180) when there is content, so nothing moves.
  6 tests in `test_collection_series_page.py`; frontend **972**.
- 2026-11-30 — **L5 done**, the series list is closed. Real page at 1493×900 and 1024×800:
  the band with its figures, the full-width filter row and the chips, the rows with their
  pill/progress/paid/catalogue, the paginator pinned and the no-match empty state without
  the add action. `Open` and `Complete` filter; no fixes. Frontend suite 940, backend 1881.
- 2026-11-30 — **L1–L4b done**, the series list is closed except the close-out. The row
  (104 plate, completion pill, amber strip, 240 progress), the pinned paginator, the
  summary band (catalogue/complete/open in the overview, six queries), the filters inside
  the band with Add in the header, no chevron plus a hover, and the completion chips
  (`completion` on the endpoint) are in. Found on the way: the empty state separates "no
  series" from "no match"; the card shadows are soft and the amber edge follows the
  rounded corners. Backend 1880 / frontend 935.
- 2026-11-29 — plan written from the two mockups; no code touched. Mockups updated to
  draw the app's filled `edit`/`delete` icons and the badges' real look.
- 2026-11-29 — collage variants: `mockups/collection-card-collage-compare.html` draws A (fixed
  tile with overlaps), B (the full bleed) and C (full bleed with overlaps, needs the card's
  width at runtime). **A chosen**; O1 was redone that way the same day.
- 2026-11-29 — **O4 done**, the overview is closed. Real page with the mock login at
  1440×900, 1200×800 and 768×900: four columns at 1440/1200, two at 768, the tile centred
  with its white band, the count line, the compact body and both hover colours with their
  tooltips. No fixes. Headless Chromium does not paint Flutter images, so the collage is
  blank in the captures; it stays checked by the mockup and the slot tests.
- 2026-11-29 — **O3b done**. The card's dots menu is replaced by the pencil and the bin
  (`ActionIcon`, filled icons, `ORANGE_700` / `RED_700` hover), as in the rest of the app;
  the mockups were redrawn with the same two icons. `test_collection_card` at 27 tests;
  frontend suite 903 → 904.
- 2026-11-29 — **O3 done**. The toolbar row is gone: the count is the content column's
  first control, 14 px, hidden while there are no collections. The text keeps
  `collections.count` so the locale does not need plurals. Frontend suite 902 → 903.
- 2026-11-29 — **O2 done**. `GRID_COLUMNS` gains `xl: 3` (four per row from 1200), the
  grid spacing goes 20 → 16 and the card body uses a local 12/14 padding with 4 px
  spacing instead of the shared `CARD_PADDING`; the menu stays on the name line. Frontend
  suite 901 → 902.
- 2026-11-29 — **O1 done**, then redone as the chosen variant A. The cover is a fixed
  264×244 tile with one big stamp and up to four small ones; the big one is painted last
  and covers the inner edges of the others (50 px on the right, 22 px over the small
  one), which is what makes the pile read. `MAX_COVERS` 5, band 260, white around the
  tile, and a single cover fills it. `test_collection_card` at 25 tests; frontend suite
  895 → 901.
- 2026-11-29 — **K0 done**. The twelve keys of §7 are in `en.json` / `es.json` and
  `frontend/tests/test_locales.py` guards the parity: same leaf keys, no empty values and
  the same placeholders. Frontend suite 892 → 895; the base block is closed.
- 2026-11-29 — **X0 done**. `frontend/tests/test_action_icons.py` (5 tests): the walk that
  forbids the outlined variants and the glyphs, and three pins on `ActionIcon`'s look. The
  guard was proved by injecting a throwaway `EDIT_OUTLINED`; frontend suite 887 → 892.
- 2026-11-29 — implementation checklist. `collection-screens-checklist.md` fixes the
  order (overview → series list → detail) and the ticks; X0 and the twelve locale keys
  (K0) come before any screen. The user authorized editing `en.json` / `es.json` for this
  work; §2 and §7 say so.
- 2026-11-29 — the overview mockup. `collections-overview-v2.html` (+ `.png`) answers two
  complaints: the covers were 56 px floating in a 168 px band and did not read as a
  collage, and the screen wasted space. The collage is now one big stamp and three small
  ones filling the card, the grid goes to four per row at 1440 (eight
  collections in two rows at 900) and the body is three lines. New steps **O1–O4**; the
  count line replaces the toolbar row. Sample data in the drawing; nothing needs the
  backend.
- 2026-11-29 — the type scale and the detail's scroll. The two mockups were redrawn at
  the app's five sizes (12 / 14 / 16 / 24 / 32) — the detail's title goes to 32 because
  that is what `IssueHeaderSection` paints — and `more` now sits under the paragraph as
  the component will. The detail's screen stops scrolling: the head, the figures, the
  specs card and the `Stamps` head are fixed and only the cards scroll (new step **D4**,
  close-out moved to **D5**). `collection-series-detail-v2.png` and
  `collection-series-v2.png` regenerated; the detail now shows the second row cut at the
  bottom, which is the scroll.
