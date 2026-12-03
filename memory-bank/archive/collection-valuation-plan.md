# Collection valuation — implementation plan (V1–V6)

**Planned 2026-12-03. Closed 2026-12-03.** V1–V6 done: the summary and its two paginated lists,
the band, the collapsed bar and the open card with both tables, checked in the running app.
Mockups (deleted when the plan closed) were:
`mockups/collections-valuation.html`
(the collapsed bar), `mockups/collections-valuation-expanded.html` (the open card with the two
tables and paginators).

## Goal

Give a collection a valuation with the **catalogue price of each copy**, compared with what was
paid, without pretending the missing prices are zero. The value is condition-aware and includes the
quantity; the coverage and the copies that cannot be valued are always visible.

## What exists, and why it is not a valuation

- `CollectionSummaryBand` shows `Pagado` and `Catálogo`, from the overview row.
- The overview `catalogue` is `Sum("stamp__market_value_mnh")` over the owned rows: **MNH only**,
  **quantity ignored**, and **condition ignored** — a used copy counts as new and two copies as one.
- The series row's `catalogue_mnh` is the value of **the whole series**, not of the copies held.
- Nothing says how many copies are unpriced. The catalogue prices were wiped on 2026-12-01 and
  DataDesk has ~2.541 series to type, so most values are `NULL` today.

## The rule

### Condition → price

- A copy is valued with `stamp.market_value_mnh` when its condition is **new** (`name`/`name_en`
  casefolded and trimmed: `nuevo` / `new`) and with `stamp.market_value_used` when it is **used**
  (`usado` / `used`).
- Any other condition, or no condition, is **unvalued**: it does not add and it is counted in
  `unvalued` as `without_condition`.
- **No database change.** The mapping is by the two labels the catalogue seeds. A condition renamed
  to something else stops being valued; the follow-up, if more conditions appear, is a `kind` field
  on `ConditionType` (migration), not a hidden name match.

### Amounts

- `quantity = item.quantity or 1`.
- `copy_value = quantity × price_for_condition` when the price exists; otherwise the copy is
  `without_price`.
- `paid` sums `CollectionItem.price_paid` as it is stored: **the row's total** (the 2026-12-03 bulk
  add writes face value × quantity). `difference = value − paid`.
- Values are `Decimal`; totals keep three decimals, the screen formats two (`fmt_currency`), unit
  prices use `fmt_price`.

### A series' copies

- A series has `T` catalogue stamps and the collection holds `O` of them.
- **Complete copies** = `min(quantity)` over its owned stamps when `O == T`; otherwise `0`.
  (Example: 2, 2, 2, 1, 2 copies of a 5-stamp series → 1 complete copy.)
- **Stamps** (physical) = sum of the quantities of its owned stamps.
- **Loose copies** = physical − complete copies × `T`. A series with a missing stamp has 0 complete
  copies and all its copies are loose; they are still valued individually.
- A series' **value** is the sum of **all** its copies (complete + loose); "Copias" in the table is
  the complete count, "Sellos" the physical count, and "Sueltos" the difference.

### Collection totals

- `value` = sum of all copy values (the same as summing the series values).
- `paid` = sum of `price_paid`; `difference = value − paid`.
- `physical_copies` = physical copies (sum of quantities); `stamps` = distinct owned stamps;
  `series` = distinct owned series.
- `complete_copies` = sum of each series' complete copies; `loose_copies` = `physical_copies` −
  (`complete copies × their series' stamps`), summed per series.
- `valued` = copies with a mapped condition and a price; `unvalued` = `physical_copies − valued`, split into
  `without_condition` (condition not new/used or null) and `without_price` (new/used but the price
  is `NULL`). The two are disjoint.
- `value`/`paid`/`difference` are `null` when there is nothing to value/pay; the UI shows `—`, never
  a zero that looks like a fact.

Example used by the mock: 12 series, 84 distinct stamps, 93 physical copies, 5 complete copies,
44 loose, 80 valued + 13 unvalued (3 without condition, 10 without price); value 1,830.00 €, paid
1,245.50 €, difference +584.50 €.

## API

All under the existing `/api/v1/collections/<pk>/…`, scoped to the JWT's user.

### `GET /collections/<pk>/valuation/`

The summary for the band and the bar:

```json
{
  "value": "1830.000", "paid": "1245.500", "difference": "584.500",
  "series": 12, "stamps": 84, "physical_copies": 93,
  "complete_copies": 5, "loose_copies": 44,
  "valued": 80, "unvalued": 13,
  "without_condition": 3, "without_price": 10,
  "by_condition": {
    "new": {"copies": 58, "value": "1350.000"},
    "used": {"copies": 22, "value": "480.000"}
  }
}
```

### `GET /collections/<pk>/valuation/series/?page=1&pageSize=10`

One row per series with copies, ordered by `value` descending (nulls last), then name and id:

```json
{
  "series": [
    {
      "id": 42, "name": "Exposición de Málaga", "year": 1987, "country": "España",
      "stamps": 5, "owned_stamps": 5,
      "complete_copies": 2, "physical_copies": 10, "loose_copies": 0,
      "value": "360.000", "paid": "91.000", "difference": "269.000",
      "valued": 10, "unvalued": 0
    }
  ],
  "pagination": {"page": 1, "pageSize": 10, "total": 12, "pages": 2, "hasMore": true}
}
```

### `GET /collections/<pk>/valuation/stamps/?page=1&pageSize=25`

One row per owned stamp (a `CollectionItem`), ordered by value descending (nulls last), then name
and id:

```json
{
  "stamps": [
    {
      "stamp": 120, "name": "50 ptas", "issue": 42, "issue_name": "Exposición de Málaga",
      "year": 1987, "condition_type": {"id": 1, "name": "Nuevo", "name_en": "New"},
      "kind": "new", "quantity": 2, "unit_value": "60.000", "value": "120.000"
    }
  ],
  "pagination": {"page": 1, "pageSize": 25, "total": 84, "pages": 4, "hasMore": true}
}
```

- `pagination` reuses `PaginationSerializer`; `hasMore` as the collection lists use.
- Page sizes: 10 for series, 25 for stamps; the component offers 10/25/50.
- A `value`/`unit_value` is `null` when the copy is unvalued; `kind` is `new`, `used` or `null`.

## Backend

### Service

`collections_api/services/collection_valuation_service.py`:

- `ConditionKinds`: read `ConditionType` once, map id → `new`/`used` from `name`/`name_en`.
- `summary(collection)`:
  - one aggregate over items joined stamps: conditional sums for new/used values, paid, physical
    copies, valued/unvalued; condition IDs from the map.
  - complete/loose copies per series: one grouped query over owned items with `Min(quantity)` and
    the series' stamp total; missing stamps → 0; sum the series' loose.
  - distinct stamps/series counts.
- `series_page(collection, page, page_size)`:
  - grouped by issue; annotations: `total_stamps`, `owned_stamps`, `min_quantity`, `physical`,
    conditional value sum, paid sum; complete = min if all owned else 0; loose = physical − complete
    × total stamps; order by value desc nulls last, name, id; page.
- `stamps_page(collection, page, page_size)`:
  - `CollectionItem` rows with `select_related("stamp", "stamp__issue", "stamp__issue__year",
    "condition_type")`; annotate `unit_value = Case(kind)`; value = unit × quantity; order; page.
- All queries constant per page; no per-row query. `sql` cost pinned with `django_assert_num_queries`.
- Values are `Decimal` and rounded only when summing? Keep exact and quantize to 3 for output.

### Serializers, view, urls

- `CollectionValuationSummarySerializer`, `CollectionValuationSeriesSerializer`,
  `CollectionValuationStampSerializer`, page serializers with `PaginationSerializer`.
- One view per endpoint (or one view with three routes); `DataDeskAccessMixin` is not for this API;
  follow the collection views: JWT, the collection must belong to the user (404 otherwise), 403 on
  no/invalid token. **Add the view class to `USER_VIEWS` in `_backend/settings.py`**, or the JWT is
  refused with 403 before the view runs (the other collection views are there).
- Add routes in `collections_api/urls.py`; document them in `collections_api/README.md`.
- The overview row's `catalogue` (MNH, quantity ignored) is **removed** once the band reads the
  valuation summary; the collection cards never used it. Its tests go with it. `paid` moves to the
  valuation summary too. The overview row keeps `id`, `name`, `series`, `stamps`, `total`,
  `complete`, `open`, `covers`.

## Frontend

### Service

`frontend/services/collection_valuation_service.py` (Flet-free, `BaseService`): `summary`,
`series_page`, `stamps_page` — raw responses, JWT header.

### The page

`CollectionSeriesPage` gains:

- `_valuation_service`, `_valuation_summary`, `_valuation_open`.
- A **bar** (`CollectionValuationBar`, one row): `Valoración · 80 de 93 sellos valorados · 13 sin
  valorar` and `Ver desglose`.
- A **card** (`CollectionValuationCard`): the head with `Ocultar`; the breakdown by condition; the
  series table + paginator; the individual stamp table + paginator; the coverage foot.
- The summary is fetched with the collection (in parallel with the overview row) to paint the band
  and the bar; the two lists are lazy on first open and keep their page while open.
- **Open**: hide `_rows_list`, `_pagination`, and the band's filters; hide the bar; show the
  valuation list (its own scroll) with the card. **Close**: the reverse. The band's summary stays
  visible in both states.
- The band (`CollectionSummaryBand`) reads `value`, `paid`, `difference` and the coverage from the
  valuation summary; `Catálogo` disappears. `difference` is green or red (the old `over paid` only
  showed gains).
- Tables are built from house rows/`LabelText`/`Container` (not a new grid library), with the
  columns of the mock; at 1024 the columns keep their figures right-aligned and the name truncates.
- Paginators: reuse `TablePagination` (page size 10/25/50, labels "Series por página" / "Sellos por
  página"). The numbered pager is B3b-2's, not this step.
- Empty/unpriced states: a collection with no copies shows the bar? No; the card is hidden and the
  band already says so. A list with no rows says so; an unvalued copy shows `—` and counts in the
  coverage.

### i18n

New keys under `collections` in `frontend/assets/locales/{en,es}.json`: `valuation`,
`valuation_open`, `valuation_close`, `valuation_coverage`, `valuation_value`, `valuation_difference`,
`valuation_new`, `valuation_used`, `valuation_unvalued`, `valuation_without_condition`,
`valuation_without_price`, `valuation_copies`, `valuation_stamps`, `valuation_loose`,
`valuation_complete`, `valuation_page_series`, `valuation_page_stamps`, `valuation_empty_series`,
`valuation_empty_stamps`, `valuation_series_hint`, `valuation_stamps_hint`,
`valuation_footnote`. Reuse `collections.paid`, `collections.condition`, `collections.cancel`,
`pagination.*` where they fit. The user reviews the translations.

## Steps

### V1 — Condition map and summary

- **Done 2026-12-03**: `CollectionValuationService` and `ConditionKinds` (name/name_en mapping),
  `GET /collections/<pk>/valuation/`, the summary serializers and the route; 17 tests (mapping,
  quantity, MNH/used, unpriced/unstated, complete/loose, nulls, empty, endpoint 403/404, three
  queries). The overview `catalogue` was removed in V4: the band reads the valuation.
- The band can paint value/paid/difference/coverage; no lists yet.

### V2 — Paginated series valuation

- **Done 2026-12-03**: `GET /collections/<pk>/valuation/series/`, `CollectionValuationSeriesView`
  and its page serializer; 12 tests (complete/loose, missing stamp, value/paid/difference, order
  with nulls last, page slicing, page size 0, empty page, 403/404, three queries). The service now
  groups the copies once and both the summary and the page read the same rows.

### V3 — Paginated stamp valuation

- **Done 2026-12-03**: `GET /collections/<pk>/valuation/stamps/`,
  `CollectionValuationStampsView` and its page serializer; 13 tests (condition object and kind,
  quantity, unit and total value, unpriced and unmapped copies, order with nulls last, page
  slicing, page size 0, empty page, row sum equals the summary, 403/404, two queries).

### V4 — Frontend bar, band and show/hide

- **Done 2026-12-03**: `services/collection_valuation_service.py` (summary, JWT, `None` on a network
  error) loaded with the page in parallel with the overview row; `CollectionSummaryBand` now shows
  **Paid · Value · Difference**, the value's line is the coverage (`80 of 93 stamps valued`) and the
  difference is green/red and signed; `CollectionValuationBar` is the collapsed line (title, coverage,
  the amber unvalued count and `See the breakdown`); `CollectionValuationCard` starts with its head,
  the condition breakdown and `Hide` (V5 adds the tables); opening hides the series list, the filters
  and the paginator, `Esc` closes the valuation before it goes back, and closing restores all three.
  The overview row no longer carries `catalogue` or `paid`. 21 tests more (service 3, bar 4, card 4,
  band 4, page 6 — page 61→67), frontend **1,123**; 6 overview backend tests removed, backend
  **2,131**.
- **The `−` of `value − paid` reached the catalogue**, and the small-caps face was rebuilt with
  `U+2212` (`tools/make_small_caps.py`, both weights, still 215 glyphs); without it the coverage test
  of the fonts refused the new string.
- **Done when**: the collapsed mock matches the app at 1440 and 1024 with real data — the visual
  pass is V6's, together with the open card, since both screens are checked in one session.

### V5 — Frontend open card

- **Done 2026-12-03**: `CollectionValuationService` gained `series_page` and `stamps_page` (query
  string, JWT); the card is filled under the condition breakdown with the split line (`12 series · 5
  complete copies · 93 stamps · 44 loose`, *ordered by value*), the **series table** (copies, stamps,
  loose, value, paid, signed difference in green/red) and its paginator, a foot with the coverage,
  the **stamp table** (stamp, series, condition in the active language, quantity, value) and its
  paginator, and the closing foot with the two notes and the three collection totals. `ValuationTable`
  (`components/collection/valuation_table.py`) holds the header/cell layout both tables share.
  `TablePagination` offers 10/25/50 per page. Both lists load lazily on first open, in parallel, and
  keep their page while the card is open; a page or size change asks only for that list. Empty,
  loading and failed states each say so; an unvalued copy is an amber `—`. 31 tests more (service 4,
  card 13, table 4, page 7, paginator 3 — page 67→74), frontend **1,154**; no backend change.
- **The card must not reload itself** (found while checking it): a fresh `TablePagination` echoes the
  page size it was built with when it mounts, and the card read that echo as a choice and rebuilt
  itself — a fetch loop with the paginators flashing. The paginator now ignores a dropdown event
  whose value is already its size (and a blank one), and the card is painted once the two lists have
  answered, with a loading line while they travel; page and size changes rebuild it once.
- **Checked in Chromium** at 1440 and 1024 with the real collection 9 (2 series, 6 distinct stamps,
  10 physical copies, 8 valued, 2 without condition): both tables, the split line, the two feet and
  the totals agree with the band, and no request repeats after the first pair. The collapsed bar and
  the close-out are V6's.

### V6 — Close-out

- **Done 2026-12-03**: the two states checked in Chromium at 1440 and 1024 with collection 9 — the
  collapsed line, the open card (split line, both tables, both paginators, the feet and the totals),
  `Hide` and `Esc` both putting the series list, filters and paginator back (the restored frame is
  byte-identical to the collapsed one). The band and the card agree: €1.60 value, €0.25 paid,
  +€1.35. The mockups and `mock-valuation.css` were removed, the plan moved to `archive/`, and
  `progress.md` / `activeContext.md` / `index.md` were updated. Suites: backend **2,131**,
  frontend **1,154**; `check`, `spectacular` and `makemigrations --check` clean.

## Tests to add

- Backend: condition mapping by `name`/`name_en`; new/used/other/null; quantity × price; `price_paid`
  as total; null value/paid; complete copies (`2,2,2,1,2 → 1`, loose 4); missing stamp → 0;
  series ordering and pagination; stamp ordering/pagination; ownership; query counts.
- Frontend: service URLs/payloads; band figures; bar coverage; open hides list/filters/paginator and
  close restores; card tables and paginators; unpriced/condition cells; empty states; Spanish keys;
  page state across open/close.
- The real app: 1440 and 1024; a collection with quantities, a complete series, an incomplete one
  and unpriced copies; check the collapsed/expanded layout and the hide/restore.

## Risks and open points

- **Legacy `price_paid`**: the bulk add writes the row total (face × quantity); older rows with
  quantity > 1 may hold a unit price. The valuation treats `price_paid` as the total, as the
  overview already does. A data audit is a separate decision; no migration here.
- **Conditions are free text**: the mapping is by the two seeded labels. A renamed condition stops
  being valued; adding a `kind` field to `ConditionType` is the correct fix when more conditions
  appear (migration).
- **Catalogue coverage**: most prices are `NULL` today; the coverage is the point, not a temporary
  bug. The value is only of the valued copies.
- **Row meaning**: "Copias" = complete copies, "Sellos" = physical copies, "Sueltos" = copies beyond
  the complete sets. The labels stay explicit in the card.
- **Flet layout**: hiding the only scrolling list and showing the card needs its own scroll; the
  two tables at 1024 are tight but the mock fits. No wrapping Row with an `expand` child (B5 trap).
- **Paid with no value**: if no copy has a value, the value and difference are `—`, not 0. If no
  paid price exists, the difference is `—`; the card can say "no payments recorded".

## Out of scope

- Live market prices and the AI API valuation (the AI returns `null` for a series by decision).
- Editing a copy from the valuation (the series screen is the editor).
- DataDesk price entry (S39 is the tool; this screen can only show the coverage).
- A dedicated valuation route/screen; the card lives on the collection screen.
- The numbered paginator (B3b-2); this plan uses the house `TablePagination`.
- A `ConditionType.kind` migration; the name mapping is enough for the two seeded conditions.
