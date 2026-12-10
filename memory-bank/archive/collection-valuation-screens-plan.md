# Collection valuation, split into two screens — plan (V7–V9)

**Closed 2026-12-04. V7–V9 done.** The valuation already exists: the band, the
collapsed bar, the condition breakdown and the two paginated tables (V1–V6). Today
the two tables live in one open card that replaces the collection's series list.
This plan splits that card into **two screens**: one for the series and one for the
stamps, keeping the collection band and the valuation context shared.

Mockups: `mockups/collection-valuation-series.html` and
`mockups/collection-valuation-stamps.html`, each with 1440 and 1024 PNGs.

## What changes for the collector

The collection page keeps its band, filters, collapsed valuation bar and series
list. The bar stops opening an in-place card and opens the **series valuation**
screen. From there the `Stamps` tab opens the **stamps valuation** screen; both
have a `Back to the collection` link and a `Series / Stamps` tab pair.

Proposed routes:

- `/collections/<id>/valuation/series` — the series table.
- `/collections/<id>/valuation/stamps` — the individual copies.
- `/collections/<id>/valuation` — canonical alias that opens the series screen.

The two screens share the collection band and the **valuation header**: condition
breakdown (`New`, `Used`, `Unvalued`), the split line (`series · complete copies ·
stamps · loose`) and the tabs with their counts. Each screen then adds its own
table, its own paginator and the foot that belongs to it:

- **Series**: the series table, the minimum-copies rule, the coverage foot.
- **Stamps**: the copy-by-copy table, the condition/catalogue foot and the three
  collection totals.

No backend change: `GET /collections/<pk>/valuation/`,
`/valuation/series/` and `/valuation/stamps/` already answer exactly what each
screen needs.

## Behaviour and navigation

- The collection page no longer owns the open card: `_valuation_open`,
  `_valuation_list`, `_render_valuation_card`, the list caches and the hide/show
  of filters and paginator come out. The bar's `See the breakdown` pushes the
  series valuation route.
- The collection page still loads the valuation **summary** for the band and the
  bar, but no longer loads either list.
- Tabs are real links; switching screens changes the route. The active tab is
  underlined and carries the series/stamp count.
- `Esc`: on Stamps → Series; on Series → the collection. The back link does the
  same.
- Paginators keep the existing `TablePagination` (10/25/50), one per screen. Each
  screen **keeps its page and size** when the collector switches tabs: one
  valuation page instance serves both routes and swaps the body through
  `takes_route`/`open_route`, so the two paginator states live together. A direct
  reload starts at the first page of the route it opens.
- Returning to the collection **keeps its filters, sort, completion and page**.
  The collection page's state is serialized into the back route (name, year range,
  sort, completion, page, page size), and the collection page reads those
  parameters when it is rebuilt. A plain `/collections/<id>` still opens at its
  defaults.
- Empty/loading/error states are per screen. The band and valuation header stay
  even when a table is empty or fails.
- Direct links and reloads work: the route resolver builds the screen from the
  collection id and the tab.

## Frontend pieces

- `URLs.Frontend`: two route builders for the valuation screens; `RouteResolver`
  gains the two patterns (the series route must not be swallowed by
  `SERIES`/`DETAIL`).
- **One page class with a mode**, or two thin subclasses:
  `CollectionValuationPage(StandardPage)` with `mode="series"|"stamps"` and the
  shared shell; `CollectionValuationSeriesPage` and `CollectionValuationStampsPage`
  only choose the endpoint and table. Prefer the base + two subclasses so the
  page constructors stay obvious and tests can build each.
- **Shared components** extracted from today's card:
  - `ValuationHeader` (condition breakdown + split line + coverage);
  - `ValuationTabs` (Series / Stamps, counts, active underline);
  - `ValuationSeriesTable` and `ValuationStampsTable` built on `ValuationTable`;
  - use `CollectionSummaryBand` unchanged, without filters.
- `CollectionValuationCard` is retired once the two screens exist; its head,
  breakdown and split line move to `ValuationHeader`, its tables to the two screen
  tables. `CollectionValuationBar` stays as the entry.
- Loading: each page fetches the overview row, the summary and its own list. The
  band needs the overview row; the page can reuse `CollectionService`/the same
  lookup the series page does, or a small shared loader.
- The collection page keeps its filters/paginator; when the collector returns,
  they are read back from the route parameters described above, not reset.
- A small `CollectionListState` (name, year, sort, completion, page, size) is the
  one place that builds/reads that query string; both the valuation back link and
  the collection page use it.

## Tests

- Route resolver: both valuation routes, ids, unknown ids, the canonical alias.
- Each page: band, tabs and active state; correct endpoint called once; table
  rows; paginator page and size; empty/loading/error; Spanish.
- Collection page: the bar pushes the series route; no card, no list caches, no
  hide/show left.
- Navigation: tabs, back link, `Esc` order, direct reload.
- Real app: both screens at 1440 and 1024, English and Spanish, with the real
  collection (2 series, 6 distinct stamps, 10 physical copies, 8 valued) and with
  the unpriced state.
- No migration; backend suite unchanged.

## Steps

- **V7 — done 2026-12-04.** Routes and resolver patterns, `CollectionListState`
  (filters, sort, completion, page and size in the route), the shared band and
  breakdown, the one-page shell, the series screen, the collection bar pushing the
  route and the collection reading its state back. Tests.
- **V8 — done 2026-12-04.** The stamps screen, tabs that keep each screen's page
  and size through `takes_route`/`open_route`, back link and `Esc` order; the
  shared header is on both. A series or stamp name opens the series detail with a
  `Valuation` crumb and `Esc` back to the screen it came from. Checked in Chromium
  at 1440 and 1024; all columns stay with compact widths and ellipsis on long
  names. Frontend **1,171**; backend **2,206**.
- **V9 — done 2026-12-04.** `CollectionValuationCard` and its 17 tests removed;
  the mockups (`collection-valuation-{series,stamps}.html/png` and
  `collection-valuation-split.css`) deleted; this plan archived; `index.md`,
  `progress.md`, `activeContext.md` and the archive log updated. Final suites:
  frontend **1,154**, backend **2,206**; `check`, `spectacular`, translations and
  migrations clean.

## Decisions taken (2026-12-04)

1. **Shared header:** the band, condition breakdown and split line appear on both
   screens.
2. **Returning to the collection:** filters, sort, completion and page are kept;
   they travel in the back route and the collection page reads them.
3. **Tab state:** Series and Stamps each keep their own page and size while
   switching.
4. **At 1024:** no column is hidden; the table maximises its width, numeric
   columns keep compact fixed widths, and the series/stamp names truncate with an
   ellipsis. No horizontal scroll.
5. **Paginators:** keep the house `TablePagination` as is (B3b-2 owns the numbered
   pager). Each tab remembers its own page and size.
6. **Canonical route:** `/valuation` opens the series screen; the tabs link to `/valuation/series` and `/valuation/stamps`.
