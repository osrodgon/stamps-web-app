# Mobile and tablet support — responsive Flet frontend

Proposed 2026-12-20. Status: **closed 2026-12-22 — all steps M0–M11 done.**

## 1. Scope

- Make the **Flet web frontend** usable in phone browsers (360–430 px wide), tablets
  (768–1024 px) and desktop (1200+ px). Desktop stays first-class and visually unchanged.
- Out of scope: native Android/iOS packaging (`ft.run` keeps `AppView.WEB_BROWSER`),
  backend/API changes, and DataDesk (server-rendered Django, separate UI).

## 2. What Flet 0.84 gives us (verified)

- `page.width`, `page.height`; `page.on_resize` receives a `PageResizeEvent` with
  `width` and `height`; `page.on_media_change` exposes `PageMediaData` (`padding`,
  `view_insets`, `orientation`) — useful for safe areas and soft keyboard.
- `ft.ResponsiveRow` with `col={"xs": ..., "sm": ..., ...}`. Default breakpoints:
  `xs 0`, `sm 576`, `md 768`, `lg 992`, `xl 1200`, `xxl 1400`. They measure the
  **row's own width**, not the page width, which is good for reusable components.
- Constraints already known in this repo: `Row(wrap=True)` with an `expand` child paints
  Flutter's grey error box; `ft.Container` has no `max_width`; rebuilding an `ft.View`
  causes a white frame and loses state; Flet controls are server-side Python, so
  breakpoint-driven changes need `on_resize` and must preserve typed values/focus.
- Frontend tests build controls with mocked pages and no real layout. `page.width` on a
  `MagicMock` is not a number, so any viewport helper must fall back to desktop.

## 3. Current state — what breaks and how hard it is

Inventory from the tree on 2026-12-20 (~12.6k lines in pages/components, 225 explicit
width/height/expand sites, only 3 `ResponsiveRow` uses).

| Area | Today | Problem on small widths | Difficulty |
|---|---|---|---|
| Layout state | No breakpoint/viewport abstraction; fixed `HEADER_HEIGHT=80`, `PAGE_PADDING=24`, `DRAWER_WIDTH=300`, `DIALOG_WIDTH=1000` | Every screen assumes ≥1024 px | Foundation needed first |
| `AppHeader` / `HeaderCrumbs` | 80 px, three-zone `Row`; crumbs 20 px, several segments | Crumbs push actions off-screen at 360 px | Medium |
| `AppDrawer` | Fixed 300 px slide-over in a `Stack`, no scrim | On a 360 px screen covers 83%, no outside-tap close | Low |
| Login / signing | `LoginCard` relies on `intrinsic_width=True`; `no_wrap` text; `SignupCard` fixed 200 px button and two fields in one `Row`; `Brand` 48 px fixed at bottom | Horizontal overflow, overlapping brand on 360×640 | Low–medium |
| Collections overview | Already `ResponsiveRow` (`sm 12 · md 6 · lg 4 · xl 3`) | Mostly padding and cover band height (260 fixed) | Low |
| `CollectionSummaryBand` | One `Row`: ring + 5 stats + 5 vertical hairlines | ~900+ px minimum; overflows phones and small tablets | Medium |
| Series filters (`collection_series_page._build_filters`) | One non-wrapping `Row`: expandable name + 2×140 year fields + 170 sort + chips | Overflows below ~640 px | Medium |
| `IssueProgressCard` | One `Row`: 104 px thumb + identity + fixed 240 px progress + two figures + bin | Minimum ~600 px; overflow on phones | Medium |
| `TablePagination` | One `Row`: label + dropdown + range + 4 icon buttons | Tight/overflow on phones; replaced below 1200 px by incremental vertical loading (D10) | Medium |
| Series detail header (`IssueHeaderSection`) | Date + 3 badges + read-only chip + arrows/counter/bin all in one `Row` | Overflows below ~900 px | Medium |
| `CollectionStampCard` | Fixed 176 px plate beside data; copy display 5 cells in one `Row`; copy form 3+3 expandable fields in two `Row`s; fixed `COPY_HEIGHT=100` | Card internals overflow; wrapped copy values would be clipped by fixed height | Medium–high |
| `IssueSpecsGrid` (compact) | `ResponsiveRow` with `sm 12 · md 4` | Already stacks; verify padding/sizes | Low |
| Valuation page | Band; 3-column breakdown `Row`; split line `Row` with 4 figures; `ValuationTable` with 6 fixed columns (~500 px + padding ≈ 650 px min); foot `Row` | Tables have no horizontal scroll; rows clip at 360 px | Medium–high |
| `AddStampsDialog` | Fixed `WIDTH=900`; fixed 360/250 px list heights; 36+flex+3×110 header row; values step fields in one `Row`; 1419 lines | Unusable on phones | High (hardest) |
| Other dialogs | `CollectionForm`/`RemoveSeriesDialog` width 420 (ok with margins); `StampDetailDialog`, `IssueForm`, `StampForm` width 1000 with side-by-side image/fields | 1000 px dialogs overflow; side columns need stacking | Medium |
| Admin `/stamps` | Fixed header with 200 px filter + 250 px slider; 11-column table with fixed widths (~1100+ px) | Desktop-only; already a candidate for removal once DataDesk is enabled | High / out of scope |
| Touch/interaction | `ActionIcon` 24 px; hover-only emphasis; tooltips; `Esc`/`[`/`]` shortcuts | Small touch targets; no visible hover; shortcuts are fine because collection screens already have visible arrows/bins/back | Cross-cutting |

## 4. Complexity

**Medium overall; feasible without a rewrite.** Services, API and models are untouched;
all work is in the presentation layer and its tests. The main cost is not a framework
limitation (Flet has the tools) but the number of hand-drawn desktop layouts: header,
summary band, filters, series row, stamp card, valuation tables and dialogs. The
`AddStampsDialog` and the valuation tables are the two riskiest pieces; the admin screen
is high-effort and low-value if it is going to be removed.

Orientation estimate for one developer, including tests and screenshot reviews:
**7–12 working days**, split into the steps below. Desktop (≥1200 px) should remain
pixel-identical except for deliberate fixes.

## 4b. Mockups (2026-12-21)

Review mockups live in `memory-bank/mockups/` (open `responsive-index.html` first):

- `responsive-auth.html` — login (portrait, tablet, keyboard open), signup and the 404 page.
- `responsive-collections-series.html` — header + drawer, collections overview, series list
  with summary band, filters, valuation bar, compact series rows and incremental vertical
  loading (no paginator; sample of the «Cargar más» / spinner footer).
- `responsive-detail-valuation.html` — series detail with a single vertical scroll, copy
  edit form, valuation tabs with incremental loading (series with horizontal-scroll
  table and «Cargar más» footer sample, stamps).
- `responsive-dialogs.html` — Add stamps (browse + values step), new collection and
  remove-series confirmations.
- `responsive-mockups.css` / `responsive-mockups.js` — shared tokens and icons; PNG
  companions of every HTML at 1440 px wide.

They use 390 × 844 (phone) and 768 × 1024 (tablet) frames and the real Roboto /
RobotoSmallCaps faces, stamp assets, colours and control shapes. Desktop (≥1200) is
assumed unchanged. The admin `/stamps` is intentionally left out.

## 5. Decisions (confirmed 2026-12-21: D1 yes; D2 no action for now; D3–D10 yes)

- **D1** — Target is responsive **web** (mobile/tablet browsers), not native app packaging.
- **D2** — Flet admin `/stamps`: recommend **not** making it responsive. Either leave it
  desktop-only with a notice on narrow screens, or remove it per the pending decision in
  `progress.md` once DataDesk runs. Making its 11-column table responsive is wasted work.
- **D3** — Valuation tables on phones: **horizontal scroll inside the table card**
  (least risk, keeps the existing table design and standing rule that only the table
  scrolls) vs mobile card rows (nicer, more work). Recommend horizontal scroll first.
- **D4** — Mobile header: compact 56 px header with current crumb plus a back arrow (menu
  and action icons stay); desktop keeps the full breadcrumb. Recommend yes.
- **D5** — Drawer on phones: overlay with scrim, width `min(300, width − 56)`, closes on
  scrim tap and after navigation. Recommend yes.
- **D6** — Touch targets: on mobile raise icon actions and nav buttons to ≥44 px hit
  areas (visually 24 px icons can stay inside a larger container); buttons 44–48 px high.
- **D7** — Breakpoints: use Flet defaults (`sm 576`, `md 768`, `lg 992`, `xl 1200`);
  no custom device detection. Layout is width-driven so tablets/desktop narrow windows
  behave predictably.
- **D8** — Tests: new viewport helper defaults to desktop when the page/width is absent,
  so legacy component tests keep working; responsive tests pass explicit widths.
- **D9** — Desktop unchanged at ≥1200 px except where a genuine bug is fixed.
- **D10** — **Pagination becomes incremental vertical scroll on phones and tablets**
  (below `xl`, 1200 px) for the series list and both valuation tabs; desktop keeps the
  paginator. The backend keeps paginating (no API changes): the UI asks for the next
  batch of 20–25 items when the list is near its end, with a visible «Cargar más» row
  (count + spinner) as fallback. The series detail already scrolls vertically and has
  no paginator; on phones/tablets the **whole detail page** (detail header, specs,
  «Sellos» and cards) is one vertical scroll under the fixed app header.

## 6. Action plan

### M0 — Responsive foundation (no visible change) — done 2026-12-21

- `frontend/core/viewport.py`: `Breakpoints` (`XS–XXL`, `DESKTOP = XL`) and `Viewport`
  (`from_width`, `from_page`, `_number`, `is_phone`, `is_tablet`, `is_desktop`,
  `layout_class`, `available_width`). Phone < 576, tablet 576–1199, desktop ≥ 1200;
  `None`, `MagicMock`, non-numeric, non-finite and non-positive sizes fall back to
  desktop (1280 × 800) so mocked pages keep the old layout.
- `frontend/components/constants.py`: `HEADER_HEIGHT_PHONE=56`,
  `HEADER_HEIGHT_TABLET=64` (`HEADER_HEIGHT=80` unchanged), `PAGE_PADDING_PHONE=12`,
  `PAGE_PADDING_TABLET=16` (`PAGE_PADDING=24` unchanged), `TOUCH_TARGET=44`,
  `DIALOG_MARGIN=8`.
- `frontend/main.py`: `configure_page` installs `page.on_resize = handle_resize`;
  `handle_resize` reads `PageResizeEvent.width/height`, finds the top view and forwards
  the normalized size to `view.apply_viewport` only when its `layout_class` differs from
  the view's current `viewport.layout_class`. No view rebuild; `route_change` keeps the
  handler; `takes_route`/`open_route`/keyboard untouched.
- `frontend/components/templates/standard_page.py`: `StandardPage` owns
  `viewport` and `content_padding`; default header height follows the viewport
  (56/64/80) while an explicit `header_height` remains a fixed override. New
  `register_content_area` sets and updates the page padding; `apply_viewport` updates
  header (and its content's height), registered content padding, calls the
  `on_viewport_changed(viewport)` hook and `main_page.update()`; same-class resizes only
  update the stored viewport. `set_app_header` syncs the AppHeader height to the shell.
- The four collection pages pass no explicit header height, register `content_area`
  (padding moved from `PAGE_PADDING` to the shell), and inherit the responsive shell;
  the admin page stays untouched (D2).
- Tests: `test_viewport.py`, `test_standard_page.py` (responsive class, registration,
  resize hook, same-class ignore, fixed override, AppHeader sync), `test_main.py`
  (`configure_page` wires the handler, forwarding only on class change, no view rebuild,
  handler kept across routes, fallback desktop). **Frontend 1.240 passed** on
  2026-12-21; desktop header 80 / padding 24 unchanged.

### M1 — Shell: header, breadcrumb, drawer, page padding — done 2026-12-21

- `HeaderCrumbs`: full path on `md` and wider unchanged; below `md` compact row with the
  current step at 16 px (single line, ellipsis) and an `ARROW_BACK` button running the
  nearest earlier crumb handler (or an explicit `on_back`). Async handlers are scheduled;
  `set_text` keeps the compact label in sync. `apply_viewport` toggles the modes.
- `AppHeader`: compact side padding (8) below `md`, standard 10 otherwise; height still
  comes from `StandardPage` (56 phone / 64 tablet / 80 desktop), and `StandardPage`
  keeps the outer header bar in `_header_container` because pages replace `self.header`
  with the inner `AppHeader`.
- `AppDrawer`: width `min(300, width − 56)` below `md`, 300 otherwise; `scrim` control
  shown only when open on a narrow viewport; `open`/`close`/`toggle`/`is_open`; scrim
  click closes; menu item callbacks close the drawer first (event/no-arg handlers both
  supported); logout closes it before routing. Wider screens keep the old slide-over
  without scrim.
- The four collection pages create the drawer with the viewport, insert
  `drawer.scrim` in the main `Stack` before the drawer, set the initial crumbs/header
  shell sizes, and override `on_viewport_changed` to reflow header, crumbs and drawer
  on class changes. `menu_clicked` delegates to `drawer.toggle()`. Admin stays untouched
  (D2).
- Tests: `test_header_crumbs.py` (compact row, back handler, explicit override,
  `set_text` sync, mode switch), `test_app_header.py` (padding), new
  `test_app_drawer.py` (widths, scrim, toggle/click, item callbacks), new
  `test_shell_responsive.py` (360/1440 shell for the four pages, resize desktop→phone→
  desktop→tablet, 320 drawer width, menu/scrim/logout). **Frontend 1.287 passed**.
  Desktop 80 px header / 24 padding unchanged.

### M2 — Auth screens (login is the first pain point on mobile) — done 2026-12-21

Diagnosis of the current login screen (2026-12-21):

- **No scroll / fixed Stack** (`pages/auth/login_page.py`): the card is centred in a
  full-screen `ft.Stack` and `Brand` is absolutely anchored at `bottom=35` on the same
  stack. When the soft keyboard shrinks the viewport, or on a short phone/landscape, the
  card cannot scroll, the bottom fields/buttons are clipped, and `Brand` paints over the
  card (it is the last Stack child).
- **Brand overflows on phones** (`components/layout/brand.py`): "Collectibles" at 48 px
  with 4.5 letter spacing is ~400+ px wide, wider than a 360 px viewport; its subtitle row
  adds two 48 px lines + 25 px margins. It also sits at a fixed bottom offset instead of
  in the flow.
- **Card sizing is fragile** (`components/auth/login_card.py`): the card's `Column` uses
  `intrinsic_width=True`, and every field/button is wrapped in a one-child `Row` while the
  field/button itself has `expand=True` (default `FieldStyle.DEFAULT` / `PrimaryButton`).
  That combination does not give a reliable bounded width on small screens; the card can
  overflow the viewport, touch the edges, or collapse fields. There is no horizontal
  padding/margin around the card, no width cap, and `sign_in_desc` uses `no_wrap=True`.
  The sign-up prompt and link sit in one non-wrapping `Row`.
- **Signup is worse** (`components/auth/signup_card.py`): six fields, the same
  `intrinsic_width` + one-child `Row` pattern, first/last name side by side, a fixed
  200 px sign-up button next to an expanding cancel button, and no scroll on a page that
  is taller than a phone.
- **Mobile details**: no text-input hints for mobile keyboards (`autocapitalization=NONE`,
  `autocorrect=False` on username); button height 40 px (<44–48); no busy/disabled state
  while login is in flight (double taps look like nothing happens). `inputs` already
  submit with the keyboard via `on_submit`, keep that.
- There are **no tests** for `LoginCard`, `SignupCard`, `LoginPage` or `SignupPage`
  (deferred for the Flet `_values` descriptor issue; see `progress.md`). Test pure layout
  decisions (width/breakpoint helpers) and use screenshots for the page itself.

Fix plan:

1. Replace the fixed foreground `Stack` with a **scrollable foreground** (background can
   stay in the `Stack`): a foreground `Column` with `scroll=ft.ScrollMode.AUTO`, bounded
   height, `padding` (16–24 px, safe-area aware), top row with the language button, the
   card centered horizontally, and `Brand` **in the flow** below the card on phones (or
   scaled down: smaller title, hide/shorten decorative lines). Nothing may be absolutely
   positioned over the card.
2. `LoginCard`: compute a bounded width from the viewport (`min(380–420, page.width −
   32)`; `ft.Container` has no `max_width`), drop `intrinsic_width=True`, put fields and
   the primary button **directly in the `Column`** (or in `ResponsiveRow` cells) with
   `expand=True` so they fill the card; remove the one-child `Row` wrappers and
   `no_wrap=True`; let the sign-up text+link wrap/stack via `Wrap`/`Row(wrap)` without
   expanding children; padding 16–20 px; button height 44–48 px.
3. `SignupCard`: same card treatment; stack first/last name below `sm`, stack or
   full-width the sign-up/cancel buttons, keep the card scrollable on short screens.
4. `LoginPage`/`SignupPage`: add an explicit busy/disabled state while the request is in
   flight; keep `on_submit`; optionally add username keyboard hints.
5. Tests/screenshots: pure `Viewport`/card-width tests at 360/390/768/1440; screenshots at
   360×640, 390×844, 640×360 (landscape) and with the keyboard open; verify no
   horizontal overflow, no brand/card overlap, and that fields/button are reachable and
   tappable.
- Done when: login and signup are fully usable on a phone (portrait and landscape) with
  the keyboard open, without horizontal scroll or overlapping brand.
- Implemented: `components/auth/auth_layout.py` (`AuthLayout`: background in a Stack, a
  centred bounded scroll column with the card, brand in flow on phones/tablets, desktop
  keeps the pinned brand); `LoginCard`/`SignupCard` bounded width (420 desktop / 380
  compact, minus 16 px margins), direct column fields with `expand=False` and stretch,
  no intrinsic width / `no_wrap`, wrapped sign-up prompt, input hints, touch-height
  buttons, stacked names/buttons below `sm`, `apply_viewport`, `set_busy`; `Brand` gains
  `in_flow` and `apply_viewport` (28/34/48 px title, short lines, scaled subtitle);
  `LoginPage`/`SignupPage` use `AuthLayout`, expose `apply_viewport` and reset busy
  around their requests; language button is 44 px high. Frontend **1.334** green; login
  and signup checked in Chromium at 390×844, 768×1024, 1440×900 and 390×520 (no
  errors, fields/buttons/brand fit and scroll).

### M2b — 404 page (`pages/common/not_found_page.py`) — done 2026-12-21

The 404 page has no header and now follows the viewport class:

- The content sits in a `Container(expand=True, alignment=CENTER)` around a
  `Column(scroll=AUTO, tight=True)`: centred when it fits and scrollable in landscape
  or short viewports. The View padding is 0; the body carries the padding.
- Sizes: code 112 px phone / 150 px tablet-desktop; body padding 16 phone / 24 tablet /
  20 desktop; Markdown margin 16×12 phone, 24×20 tablet, 30 desktop; home button 44 px
  on phone/tablet and 40 px on desktop; texts wrap and stay centered.
- `apply_viewport(width, height)` reflows in place only on a layout-class change and is
  called by the global resize handler. The button still pushes `/`, which redirects
  according to the session.
- Tests: `test_not_found_page.py` updated (View padding 0, scrollable body, 14 tests:
  phone/tablet/desktop sizes, resize, same-class skip, `handle_resize`). Frontend
  **1.342** green; verified in Chromium at 390×844, 768×1024, 1440×900 and 844×390
  (scroll reaches the button). Safe areas can be added when `on_media_change` is wired
  in M10.

### M3 — Collections overview — done 2026-12-21

- `CollectionCard.apply_viewport(viewport)` (and an optional `viewport` constructor
  argument) updates the cover band (190 phone / 220 tablet / 260 desktop), cell heights
  (150/180/216), zoom factor (1.2/1.3/1.4, preserving the aspect ratio formula), the
  placeholder thumbnail (100/108/124) and the action hit targets (44 px on phone/tablet,
  24 px on desktop) in place; the fixed rotation/stagger placements are untouched.
- `CollectionsPage` builds cards with the current viewport and reflows existing cards in
  `on_viewport_changed`; the responsive grid (`sm 12 · md 6 · lg 4 · xl 3`, i.e. 1/2/3/4
  columns) and desktop card layout stay unchanged.
- Tests: `test_collection_card.py` (phone/tablet/desktop band, cells, zoom, placeholder,
  action targets, construction with viewport) and `test_collections_page.py` (360/768/
  1440 cards, in-place resize, empty grid). **Frontend 1.354 passed**; collections
  overview checked in Chromium at 390×844, 768×1024 and 1440×900 (images not painted in
  this devcontainer, layout/columns verified).

### M4 — Shared summary band and series filters — done 2026-12-21

- `CollectionSummaryBand`: the figures are a six-cell `ResponsiveRow` (4 columns on
  phone/tablet → ring+Series+Stamps then Paid+Value+Difference; 2 columns on desktop →
  one row). Hairlines are visible only on desktop and padding is 12 phone / 20×14
  tablet / 20×12 desktop. Stat columns expand inside their cells so long subtitles wrap
  instead of overlapping neighbours. Optional `viewport` constructor arg and
  `apply_viewport`; both series and valuation pages pass the viewport and reflow the
  band on resize.
- Filters in `CollectionSeriesPage`: `_build_filters` returns a `ResponsiveRow`;
  columns: name `12/12/4/4/3`, years `6/6/2/2/2` each, sort `12/12/4/4/2`, chips
  `12/12/12/12/3` for xs/sm/md/lg/xl. Removed fixed widths from the year boxes and the
  sort dropdown; fields keep `expand=False` and the house shapes. Chips stay on one row
  inside their cell.
- `CollectionValuationBar`: optional `viewport` and `apply_viewport`; compact layout
  puts the label + link on the top line and coverage + unvalued pill below; desktop
  keeps its one-line row. Series page passes the viewport and reflows it.
- Tests: `test_collection_summary_band.py` (ResponsiveRow cells, hairlines/padding per
  viewport), `test_collection_series_page.py` (responsive filter columns, no fixed
  widths), `test_collection_valuation_bar.py` (compact stacking/toggle),
  `test_completion_chips.py`. **Frontend 1.364 passed**; checked in Chromium at 390×844,
  768×1024 and 1440×900 (band rows, filter rows and chips fit without overlap).

### M5 — Series row card and incremental loading — done 2026-12-21

- `IssueProgressCard`: mobile layout (thumbnail ~72–84 px + identity on the first line,
  progress full-width below without fixed 240 px, paid/catalogue figures underneath);
  desktop keeps today's single row. Preserve click-to-open, bin separation, amber edge.
- **Replace the paginator on phones/tablets (below `xl`, 1200 px)** with one vertical
  growing list. Keep server-side pagination in the service/API but request **20–25 series
  per batch**; no page-size selector on touch. Desktop keeps `TablePagination` and its
  selector unchanged.
  - `ListView.on_scroll` (Flet 0.84 `ScrollEvent.pixels`, `max_scroll_extent`,
    `viewport_dimension`): when within ~300 px of the end, request the next batch if there
    is one and nothing is already loading. Guard duplicate requests with a flag/generation
    token.
  - Append rows to the existing list instead of replacing it; key rows/cards so Flet
    updates incrementally and the rendered list stays reasonable. On a failed next batch
    keep the loaded rows and show a retry row; never blank the list.
  - Footer row at the end of the loaded rows: `N de M series` + `Cargar más` button as an
    accessible/manual fallback, and a spinner + `Cargando más…` while a batch is in flight.
  - Any filter/sort/year/completion change resets the accumulated list and requests batch
    1; ignore late answers from the previous generation.
  - Preserve filters and the loaded state when going to a series detail and back: carry
    the state in `CollectionListState` (loaded batches/count in the route or a remembered
    state object keyed by collection+query; restore the rows and, if possible, scroll
    position). Today the list route does not carry its page/filters into the detail from
    `CollectionSeriesPage._open_issue`, so fix that as part of this step.
- Built: `IssueProgressCard.apply_viewport` switches to the compact column below `xl`
  (thumbnail 68 phone / 84 tablet, progress `width=None`, left-aligned figures, 44 px bin),
  keeping the desktop row, click-to-open, amber edge and bin separation. In
  `CollectionSeriesPage`, below `xl` the paginator is hidden and `_rows_list` grows in
  batches of 20; `on_scroll` within 320 px schedules the next batch, guarded by
  `_loading_more`, `_has_more`, a reset clears `_has_more` before the request and a
  generation counter ignores stale answers. Failed next batches keep rows and the
  «Cargar más» fallback; the footer shows `N de M series` and the spinner while loading.
  Cards are **not keyed**: Flet 0.84 freezes a rebuilt control that matches an old key,
  so a row rebuilt by a filter reset could not mutate on hover (`Frozen control cannot
  be updated`); appending reuses the existing card objects, so the list still patches
  incrementally. Filters/sort/year/completion already call reset through
  `load_series`. `CollectionListState` gained `loaded`; `_push_issue` encodes filters,
  page, desktop size and loaded count into `back`, and `CollectionIssuePage` accepts a
  series-list `back` route (no Valuation crumb) and returns to it on Esc/back and the
  collection crumb. Desktop `TablePagination`, page-size selector and bracket paging stay
  unchanged. Locale keys `collections.loading_more` and `collections.series_loaded` added.
- Tests: 199 focused (10 new card/layout tests, 25 new incremental/state/navigation
  tests); **Frontend 1.401 passed**; checked in Chromium at 360×800, 390×844, 768×1024 and
  1440×1000 with stubbed 45-series data — compact rows, no paginator on touch, paginator
  on desktop, and scrolling at 390 loaded all 45 rows (3 batches). Hover checked after a
  filter reset in the running app (`frozen=False`, no handler error).
- Done when: series list rows and incremental loading work at 360/768 px without
  paginator, and desktop pagination tests still pass.

### M6 — Series detail screen — done 2026-12-21

- `IssueHeaderSection`: subtitle reflows (date and badges on one or two lines; actions
  row separated on phone); `CollectionIssuePage._actions` drops the expanding spacer on
  narrow and aligns the badge/arrows/bin as a wrapping group.
- `CollectionStampCard`: plate 176 desktop → ~112–120 phone (or stacked above data);
  top `Row` → `ResponsiveRow`/column on phone; copy display 5 cells `Row` →
  `ResponsiveRow` (e.g. xs 6/12) and remove the fixed `COPY_HEIGHT=100` clipping on
  mobile; copy form 3+3 fields → `ResponsiveRow` (xs 12, sm 6, md 4), preserving all
  field references/values when width changes (do not recreate stateful fields on resize).
- **Single vertical scroll on phones/tablets**: `CollectionIssuePage` currently keeps
  `IssueHeaderSection`, `IssueSpecsGrid` and the `Sellos` head fixed and only scrolls
  `_stamps_list`; below `xl` put the detail header, specs, head and the stamp cards in one
  vertical scroll container (or make `_detail_box` itself the scrollable column) so the
  whole page scrolls under the fixed app header. Keep the edit form’s scroll/focus working
  and scroll the outer list to top when moving between series.
- No pagination exists on this screen today: `get_issue` returns the whole series and all
  its stamps. If the API later paginates stamps of a very large series, apply the same
  incremental loading pattern as M5.
- `IssueSpecsGrid` compact: verify its `ResponsiveRow` spacing at phone widths.
- Tests: `test_collection_stamp_card.py`, `test_issue_header_section.py`,
  `test_collection_issue_page.py`; screenshots; check edit/save flow at 360.
- Built: `IssueHeaderSection` gained `viewport` / `apply_viewport` and
  `subtitle_actions`; the collection detail header is three rows on phone (date + chip,
  wrapping badges, right-aligned actions) and two on tablet (date + chip + actions, then
  badges), while desktop keeps the single date line. Badge rows are `tight` on touch so
  each pill sizes to its content inside the wrapping row. `CollectionIssuePage` passes
  the read-only chip and action controls separately, sizes arrow/bin targets to 44 px
  on touch, and below `xl` makes `_detail_box` the single scrollable column holding
  header, specs, «Sellos» head, empty state and the cards (`_stamps_list` stays for
  desktop only); resizing reflows in place and `_scroll_stamps_to_top` scrolls
  `_detail_box` on touch and `_stamps_list` on desktop. Compact `IssueSpecsGrid` uses
  two columns on phone (`xs 6`, `md 4`) with 12/8 spacing. `CollectionStampCard` gained
  `viewport` / `apply_viewport`: plate 108 phone / 128 tablet / 176 desktop; copy
  display is a two-column `ResponsiveRow` on phone (first four cells `xs 6`, location
  `xs 12`) and the five-cell row on tablet/desktop; auto height on touch; the form is a
  six-field `ResponsiveRow` (condition/date/location/note full phone width, quantity +
  paid half; 3 columns from `md`) whose fields and values survive resizes and whose
  dropdowns fill their columns; copy action icons get 44 px targets on touch.
- Tests: 128 focused, **Frontend 1.419 passed**; checked in Chromium at 360×800,
  390×844, 768×1024 and 1440×1000, including the single scroll, 360 edit form and a
  save round-trip at 360.
- Done when: no horizontal overflow on the series detail, the page scrolls as one vertical
  column on phone/tablet, and copy editing works.

### M7 — Valuation screens — done 2026-12-22

- `CollectionValuationPage`: breakdown and split-line `Row`s → `ResponsiveRow`/stacked
  layout on phone; foot `Row` → `Column` on phone; head hint wraps; tabs remain.
- Tables: wrap `ValuationTable` in a horizontal scroll container (fixed minimum inner
  width from column definitions) below `md`/`lg`; keep vertical scroll inside the card
  and the standing rule that the page itself does not scroll. Consider optional mobile
  card rows later only if D3 chooses it.
- **Replace the paginator inside the card with incremental loading below `xl`** for both
  tabs: request batches of 20–25, append rows to the table/view when the user approaches
  the end of the vertical scroll (with the same guard flags, generation reset/stale-answer
  ignore and error handling as M5), and show the same footer row (`N de M` + `Cargar más`
  / spinner) at the end of the rows. Totals, breakdown, tabs and foot stay fixed; the
  horizontal scroll of the table stays. Keep loaded rows per tab while switching between
  Series and Sellos; desktop keeps the pager unchanged.
- Reuse the band from M4 and the same load-more component as M5.
- Tests: `test_collection_valuation_page.py`, `test_valuation_table.py` for narrow
  horizontal scroll, incremental append/reset/error/fallback and unchanged wide layout;
  screenshots.
- Built: extracted the shared `LoadMoreFooter` (`components/collection/load_more_footer.py`)
  from the M5 series list and reused it on both valuation tabs, with the new locale key
  `collections.stamps_loaded`. On phones the head stacks the label/pill and hint, the
  breakdown is a `ResponsiveRow` (New/Used two columns, Unvalued full width; three columns
  from `md`), the split line wraps figures and hint, the foot is a `Column`, and the card
  padding drops to 12; tablet keeps the foot/split rows and three column breakdown.
  `ValuationTable` gained `min_width` per column, `minimum_width()` and `append_rows`;
  below `xl` the table sits inside a horizontally scrolling `ListView` whose inner width is
  `max(minimum_width, available)` (series 670, stamps 565) so tablet/desktop still fit
  without scrolling while phones scroll sideways, and vertical scrolling stays in
  `_table_view` inside the card. The table header is rendered outside `_table_view` above
  it inside the same horizontal scroller (`with_header=False` table), so it stays fixed
  while rows scroll vertically and moves with them horizontally. Both tabs replace
  `TablePagination` below `xl` with 20-row batches, 320 px scroll threshold, generation
  guards, stale-answer ignore, reset on mode/viewport changes, failed next batch keeping
  rows and the shared footer at the end of the table; rows append to the live table and
  each tab keeps its loaded rows when switching tabs. Desktop keeps the pager, page-size
  selector and single-line layout with the header still inside the table.
- Tests: 47 focused (+28 suite), **Frontend 1.447 passed**; checked in Chromium at
  390×844, 768×1024 and 1440×1000 for both Series and Sellos: stacked phone card, fixed
  header while rows scroll, horizontal table scroll, tablet full table and desktop pager,
  with phone scrolling auto-loading all 45 series in three batches and the footer showing
  the stamps counter on the stamps tab.
- Done when: both valuation tabs are readable, operably and incrementally loading at
  360 px and desktop pagination is unchanged.

### M8 — Add stamps dialog (largest single job) — done 2026-12-22

- Add a small shared dialog-sizing helper (class, e.g. `DialogSize` in
  `components/form/dialogs/`) computing width `min(DIALOG_WIDTH, viewport − 2×margin)`,
  height cap and inset padding; use it in all dialogs.
- `AddStampsDialog`: responsive width; results list height capped by available height with
  internal scroll; filters → `ResponsiveRow`; series row keeps name ellipsis and reflows
  year/count; values step condition/location/quantity stack; values header columns adapt
  on phone (shorten or hide face/paid columns, or make the preview row self-contained);
  preview cards keep wrapping (no `GridView`); footer/action rows wrap or stack; verify
  all writes still work at 360 px.
- Tests: `test_add_stamps_dialog.py` additions for narrow width and layout; screenshots
  360/768; functional add-series/add-year check.
- Built: `DialogSize` (`components/form/dialogs/dialog_size.py`) computes `width(preferred)`
  capped to `viewport − 2×margin`, `height(preferred, reserved)` for scrolling lists, and
  `inset_padding()`; used by `AddStampsDialog` and the fixed-width dialogs
  (`CollectionForm`, `CollectionDeleteDialog`, `RemoveSeriesDialog`, `IssueForm`,
  `StampForm`). `AddStampsDialog` caps its width (374 phone / 752 tablet / 900 desktop)
  and results height with reserved space, keeps filters in a `ResponsiveRow` (name full
  phone width, years half each; one row from `sm`), stacks a series row on phones (cover +
  identity + chevron above held count + add button) and keeps it horizontal on tablet;
  phone footer stacks hints/counts and full-width Cancel + Add-year buttons (Cancel above
  Add copies in the values step). Values fields use a `ResponsiveRow` (all full width on
  phone, 5/5/2 columns from `md`), dropdowns fill their cells, the phone preview header
  hides the face-value column and shows `Face value …` under each name with paid aligned
  right at 80 px; preview list height is capped. All add-series/add-year/add-stamp writes
  and paths remain unchanged.
- Tests: 31 focused/related (+17 suite), **Frontend 1.464 passed**; checked in Chromium at
  360×800, 390×844, 768×1024 and 1440×1000 for the browse step (with/without year filter)
  and values step; the dialog fits fully on screen with internal list scroll, and the
  functional add-series/add-year writes are pinned at 360 in tests.
- Done when: the dialog opens fully on-screen and both steps work on a phone.

### M9 — Remaining dialogs and forms — done 2026-12-22

- `CollectionForm`, `CollectionDeleteDialog`, `RemoveSeriesDialog`: width = available
  width capped at 420; margins on phone.
- Admin-only `StampDetailDialog`, `StampForm`, `IssueForm` (if admin is kept): responsive
  width; stack image/picture column above fields below `md`; scrollable content; button
  row wraps. If D2 removes/excludes admin, skip these and document it.
- Tests and screenshots per dialog.
- Done when: no dialog exceeds the viewport at 360 px.
- Built/verified: the three collection dialogs already use `DialogSize` (M8) with width
  capped at 420, 8 px inset padding, and content/field widths matching the phone width
  (344 at 360, 374 at 390, 420 from tablet); their wrapped copy and right-aligned
  Cancel/Confirm action rows fit without overflow. Checked in Chromium at 360×800 and
  390×844 for New collection, Delete collection and Remove from the collection.
- Admin-only `StampDetailDialog`, `StampForm` and `IssueForm` were **not** stacked or
  reworked: decision D2 leaves the Flet admin (`/stamps`) untouched for now and out of
  the responsive pass; the width cap added in M8 remains as a safety net.
- Tests: phone sizing plus tablet 420 cap pinned for the collection dialogs; **Frontend
  1.465 passed**.
- Done when: no dialog exceeds the viewport at 360 px.

### M10 — Touch and mobile behavior polish — done 2026-12-22

- Increase touch targets on mobile: `ActionIcon` (currently 24 px) and `IconButton`
  (40 px) to ≥44 px hit area; ensure all actions are visible without hover (cards/rows
  are clickable; tooltips are supplementary).
- Keep keyboard shortcuts as desktop extras; ensure every action has a visible equivalent
  (already true on collection screens; check dialogs have visible cancel/close).
- Check Flet web viewport meta/PWA behavior, soft-keyboard overlap and safe areas with
  `on_media_change` if needed; reduce scrollbar gutter/padding on phones; check language
  switch, date picker, numeric keyboards (`keyboard_type` already present on several
  fields).
- Admin D2 outcome: leave desktop-only notice or remove.
- Tests for touch-size helpers; real-device/manual pass (avoid relying on devcontainer
  screenshots for Flutter images, which do not paint there).
- Built: added `TouchTarget` (`components/buttons/touch_target.py`) for icon/button
  sizing (desktop size vs 44 px touch). `ActionIcon` and header `IconButton` gained
  `apply_viewport`; collection headers (menu, add, calendar, compact back button) apply
  44 px boxes on phone/tablet and restore 40/24 desktop boxes. `LoadMoreFooter`,
  `AddStampsDialog` buttons/chevrons, short dialog action buttons, copy-delete
  confirmation, empty/retry buttons and the valuation tabs/CompletionChips got touch
  heights/padding. Action icons in cards/rows/hover and copy actions already had 44 px
  boxes; all actions remain visible without hover (icons, chevrons, labeled buttons,
  visible Cancel/Confirm in dialogs).
- Scrollbar gutter now comes from `Viewport.scroll_gutter` (8 phone / 12 tablet / 16
  desktop) on series, valuation and detail lists; phone/tablet content padding stays
  12/16. Flet web's viewport meta was checked in Chromium (`width=device-width,
  initial-scale=1.0, maximum-scale=1.0, user-scalable=no`); auth pages and dialogs are
  scrollable/bounded for short heights, numeric/email keyboards and DatePicker remain
  in place, and the Flet admin `/stamps` stays desktop-only out of this pass per D2.
- Tests: new `test_touch_target.py` for helper, icon components, headers, footer, dialog
  actions and gutters, plus chip/tab/confirmation checks; **Frontend 1.484 passed**.
  Checked in Chromium at 360×800 (series header/chips and Add stamps dialog); real
  touch feel still belongs to the M11 manual pass.
- Done when: no control requires hover or a physical keyboard.

### M11 — Close-out verification — done 2026-12-22

- Run full `pytest frontend`; backend unaffected.
- Manual matrix in Chromium/responsive mode with real data and both languages:
  360×800, 390×844, 768×1024, 1024×768, 1440×900; portrait/landscape; add series/year,
  copy edit/save, valuation tabs, dialogs, drawer/logout. Check for overflow and console
  errors. Exercise incremental load end-to-end on a large collection (scroll near end
  triggers the next batch, «Cargar más» fallback works, filters reset the list, back from
  a detail restores the loaded list, desktop still shows the paginator).
- Update `memory-bank/progress.md` and `activeContext.md`; archive the plan when closed;
  remove any mockup scaffolding.
- Verified: `pytest frontend` **1.484 passed** (backend untouched). Ran the real Flet app
  (mock login against the live backend, collection *Reinado de Juan Carlos I*: 134 series,
  336 stamps) in Chromium at 360×800, 768×1024, 1024×768 and 1440×900 with zero console
  or page errors; the earlier M0–M10 passes covered 390×844, 360, 768 and 1440 in both
  languages with stubbed services.
- Real incremental end-to-end on the collection's series screen at 360: scrolling near
  the end triggered pages 2–7 at `pageSize=20`; typing `juan` in the filter reset to
  `page=1&pageSize=20&name=juan`; opening a series detail and pressing `Esc` returned to
  `#/collections/3?...&loaded=60` and requested `page=1&pageSize=60`, restoring filters and
  loaded rows; desktop keeps the pager. Real valuation Series/Stamps tabs, the Add stamps
  dialog against the live catalogue, the drawer with scrim and the logout confirmation
  were checked at 360 on the real data; copy edit/save and add series/year writes were
  checked at 360 with stub services and remain pinned by unit tests (the live pass was
  read-only so it did not alter the user's collection).
- Close-out finding: at 360×800 the real valuation card left almost no height for rows.
  The phone breakdown now uses three equal columns (`xs 4`) and the card spacing is 6 on
  phones, so the table shows rows while keeping the fixed header/horizontal scroll and
  readable breakdown; tests updated.
- Closed: `progress.md`, `activeContext.md` and `progress` updated; responsive mockups
  (`responsive-*` HTML/PNG/CSS/JS) removed; `datadesk-research-covers.html` and the
  pending collage alternatives kept. Plan archived as `archive/mobile-plan.md`.

## 7. Main risks

- `AddStampsDialog` state and fixed heights; resizing must not drop typed filters/values.
- Rebuilding views/controls on resize causes white frames, lost focus and extra server
  round-trips — use declarative `ResponsiveRow` where possible and only swap structural
  variants when the breakpoint class changes.
- Flet `ResponsiveRow` + expanding fields/rows inside needs verification in the running
  app (the repo already hit `Row(wrap=True)` with `expand` failures).
- Valuation tables: fixed column widths total > phone width; horizontal scroll vs cards
  must be chosen (D3).
- Incremental loading: Flet rebuilds synchronously on `page.update`; appending hundreds of
  keyed cards must stay incremental (avoid resending the whole list on each batch), and
  guard against repeated `on_scroll` events and stale answers after filter changes. State
  restore on back from a series detail needs an explicit place in `CollectionListState`
  (or a cache) because the view is rebuilt on route change.
- Visual verification in this devcontainer cannot judge stamp images; real device check
  is required for touch feel and keyboard behavior.
- Admin screen work is wasted if `/stamps` is removed; resolve D2 first.
