# Moving and copying stamps between series — plan (T1–T6)

**Closed 2026-12-04. T1 decided; T2–T6 done.** DataDesk can create, edit, clone and delete a
series, and add one stamp to the open series, but there is no way to take a stamp
that belongs to one series and put it in another. This plan adds a **Transfer
stamps** screen: choose a source and a target series, tick the source's stamps,
and move or copy them in one audited commit. The code-resolving preview remains as
the smaller T2 API, but the screen lists the stamps directly.

Mockups (in `mockups/`):

- `mockups/stamp-transfer-initial.html` / `stamp-transfer-initial-1440.png` — the
  screen before anything is chosen, reached from the workbench.
- `mockups/stamp-transfer-preview.html` / `stamp-transfer-preview-1440.png` /
  `stamp-transfer-preview-1024.png` — matches, the amber/red states, the summary
  and the confirmation bar.

The HTML links DataDesk's own stylesheet (`../../backend/datadesk/static/...`) so
the controls are the real ones; open it in place to see the tokens and Inter as
the app paints them.

## Semantics (the decision the screen must state)

| | **Move** | **Copy** |
| :--- | :--- | :--- |
| Stamp rows | The same rows change `issue`; same ids | New rows in the target; the originals stay |
| Prices, colours, codes, face value, description | Travel with the row | Copied to the new row |
| Collection items | Stay pointing at the same stamp, so the collector keeps them | Stay with the originals; the copy is a new stamp nobody holds |
| Source series | Loses the stamps; may be left empty (allowed, it appears in the "no stamps" queue) | Unchanged |
| Already in the target | Ignored: the stamp is not moved | Ignored: no second row is created |
| Undo (activity) | Restores `issue_id` | Deletes the rows it created |
| Picture | The stamp keeps its current picture; in the target it shows only if the target year + Fesofi file exists | Same |

Images are read from `assets/stamps/<year>/<fesofi>.webp`; the year is the
folder, so a picture belongs to a year, not to a series. DataDesk does not write
files and the files must **not** move: a stamp moved to another year uses that
year's picture if it exists, otherwise it has none, and correcting the file is a
manual job. The preview says so.

## Screen

**Route:** `/datadesk/transfer/`, reached from a ghost **Transfer stamps** button
in the workbench toolbar. No button in a series detail: both ends are chosen on
the page, so opening it from one series would only preselect half the decision.
The page is a better fit than a modal: the table needs the width of the page.

**Layout** (see mockups):

1. **Two series cards, `From` and `To`.** Each is a search box (name, Edifil or
   Fesofi, reusing `IssueSearch`) that resolves to one series and shows its year,
   name, country and stamp count. Both can be changed; source = target is refused.
2. **Mode: Move or Copy**, two cards with the consequence written on them, not
   just the word. Default: **Move** (the common correction), with the summary
   sentence making it explicit before applying.
3. **The source's stamps.** As soon as the source series is chosen, every stamp
   of the series is listed — no code box, no Find button. The list uses
   `transfer/stamps` and arrives in catalogue order; the target is optional while
   reading and turns the duplicate/picture checks on when chosen.
4. **Table.** One row per stamp, **unticked** by default; tick what travels:
   checkbox · Fesofi · Edifil · stamp name · face value · colours · collection
   items · **current picture** · state.
   States: found · already in the target (grey, **ignored**: no checkbox).
   The target duplicate is the only reason a row cannot travel; the source
   listing has no ambiguity. The picture column says whether the stamp has a
   picture **now**; a separate warning says which ones will lose it in the target
   year, because images are files and do not move.
5. **Summary and confirmation.** `8 selected · 1 ignored · 3 collection items in 2
   collections · 0 pictures in the target`, the warnings and `Move 8 stamps` /
   `Copy 8 stamps`. After applying: a result bar with the two series and a link to
   the activity entry, where the existing undo works.
6. **Empty source warning.** Moving the last stamps leaves the source with no
   stamps; it is allowed and said, not blocked.

At 1024 the two series cards stack, the mode cards stay side by side and the
table drops the face-value/colours columns before it scrolls horizontally.

## Matching rules

- The page lists the source's stamps directly (`stamps()`), so there is no code
  to resolve there. The code rules below belong to the T2 `preview()` endpoint,
  which stays as the smaller API.
- The T2 resolver fetches the source series' stamps once (one query) and resolves
  the tokens in Python; a series has tens of stamps, not thousands. Tokens are
  separated by line breaks and stripped; a comma stays part of the code
  (`29-enero-2016, 5518` is a real one).
- A token matches a stamp when it equals its Fesofi **or** its Edifil code,
  case-insensitively. Precedence when both catalogues could answer: Fesofi first,
  then Edifil; an explicit `F:`/`E:` skips the guess.
- Pure-digit tokens compare by number (`583` finds `0583`); alphanumeric codes
  compare case-insensitively and exactly (`HB1234A` is not `HB1234B`).
- Duplicate tokens collapse. A token that matches several source stamps is
  **ambiguous**: the preview lists them and the user ticks the right ones; nothing
  is guessed.
- A stamp already in the target (same Fesofi **or** Edifil) is **ignored**: it is
  shown grey with no checkbox and is never moved or copied. If the code is
  ambiguous, the chosen candidate is checked against the target after the choice.
  The server repeats this check on apply; a row that became a duplicate in the
  meantime is reported as ignored, not written.

## Backend

No migration: `Stamp.issue` is already a foreign key and the audit trail already
records `update` and `create`.

**Read layer — `backend/datadesk/transfer.py` (new)**
- `StampTransfer` / `TransferPreview` / `TransferRow` dataclasses.
- `preview(source, target, text, mode)` → matched rows, per-row state, totals
  (stamps, collection items, collections, pictures in target), warnings, and the
  `updated_at` of each stamp.
- `stamps(source, target=None, mode)` → every stamp of the source in catalogue
  order, with `picture` (current year) and, when a target is chosen,
  `target_picture` and the ignored state; this is what the page calls.
- Reuses `IssueSearch` for the series selectors and `stamp_dependencies`-style
  aggregate for the collection counts, in constant queries.

**Write layer — `backend/datadesk/write.py`**
- `transfer_stamps(source_pk, target_pk, stamp_ids, mode, user)`:
  one transaction, `select_for_update` on the stamps; validates that every id
  belongs to the source; refuses an empty selection, source = target, or a row
  changed since the preview (`expected_updated_at`).
- **Move:** update `issue_id`, audit one `update` per stamp, same `commit_id`.
- **Copy:** create the new rows with `_copy_stamp()` (it already copies colours
  and writes its audit row), one `create` per stamp.
- All-or-nothing: one bad row aborts the request (unlike the grid batch, a
  half-transferred set is a state nobody asked for). Cap at 200 stamps.
- Result: `{mode, moved|copied, source, target, items, commit_id}`.

**Endpoints — `views/write_api.py` + `urls.py`**
- `GET /datadesk/series/search?q=` → up to 10 series `{id, name, year, country,
  stamps}` for the two selectors.
- `POST /datadesk/transfer/preview` → `{source, target, text, mode}`; JSON
  envelope, CSRF, staff gate.
- `GET /datadesk/transfer/stamps?source=&target=&mode=` → the source's stamps for
  the page; target is optional.
- `POST /datadesk/transfer` → `{source, target, mode, stamps: [{id,
  updated_at}]}`; recomputes every check inside the transaction.
- `GET /datadesk/transfer/` → the page, with optional `?to=`.

**Activity/undo:** the existing revert already restores an `update` and deletes a
`create`; no new revert path. The activity list shows the touched stamps; a
custom "Moved 5 stamps from X to Y" summary would need a place to store the
sentence (a schema change), so this plan accepts the generic commit summary and
links the result to it.

## Tests

- Resolver: Fesofi/Edifil, `0583`/`583`, case, `HB1234A`/`B`, prefixes, a comma inside a code,
  duplicates, unknown, ambiguous; source only.
- Preview: totals, collection items, picture in target, duplicate in target, last
  stamp warning, same series refused.
- Apply: move keeps ids and collection items; copy creates rows and colours and
  leaves the originals' items; a target duplicate is ignored; audit one commit;
  undo both modes; all-or-nothing; a stamp from another series refused; max size;
  401/403.
- Page: template pins for the two selectors, mode cards, table states, summary,
  Spanish strings; the workbench button; the source listing endpoint.
- Real data: one transfer on a copy of the development database, at 1440 and
  1024, English and Spanish.

## Steps

- **T1 — done 2026-12-04.** The plan and the two mockups reviewed; the decisions
  below taken.
- **T2 — done 2026-12-04.** `datadesk/transfer.py`: `SeriesSearch` (accent-aware,
  by name or stamp), `StampTransfer.preview()`, `TransferSeries`,
  `TransferCandidate`, `TransferRow`, `TransferPreview`. It splits one code per
  line, resolves Fesofi first / Edifil fallback, accepts `F:`/`E:`, leading zeros
  and `HB…A/B`, expands an ambiguous code into candidates, marks a target
  duplicate as **ignored**, counts collection items/collections and target-year
  pictures, and returns `remaining` / `source_empty`. Endpoints
  `GET /datadesk/series/search?q=` and `POST /datadesk/transfer/preview`
  (staff gate, JSON envelope); 26 tests. Checked against the real catalogue:
  `Escudo de Espana` finds 10 series and a preview from 86 to 849 resolves
  0583/0584/0587 and misses 9999; backend **2,178**.
- **T3 — done 2026-12-04.** `transfer_stamps()` in `write.py` and
  `POST /datadesk/transfer`; move updates `issue_id`, copy uses `_copy_stamp()`,
  both in one transaction and one `commit_id`. Target duplicates are ignored and
  reported; a stale `updated_at` aborts the whole request (409); a foreign id,
  empty selection, same series or unknown mode is refused. `TransferredStamps`
  returns written/ignored/items and both series; undo is the existing revert.
  **15 new tests** (move, copy, colours, items, duplicates, stale, foreign,
  audit, undo, endpoint); backend **2,193**. No migration.
- **T4 — done 2026-12-04 (revised the same day).** `/datadesk/transfer/`
  (`TransferPageView`), the **Transfer stamps** button in the workbench, the
  template, layout CSS and `transfer.js` (debounced series search, mode cards,
  the source's stamps listed by `transfer/stamps`, found/ignored rows,
  target-picture warning, apply and result links). The page carries its URLs and
  texts as JSON; `en`/`es` catalogs and `.mo`. **8 page tests**; checked in
  Chromium: empty page, a real 86→849 list, Copy mode, and one temporary move
  applied and reverted (the temporary series and audit rows were removed).
  Backend **2,206**; no migration.
  The code-box preview (`transfer/preview`) remains as the API for T2, but the
  page no longer uses it.
- **T5 — done 2026-12-04.** Real-data pass at 1440 and 1024 in English and
  Spanish: source-only then target, Mode Move/Copy, source left empty, current vs
  target picture, and a temporary move applied and reverted (cleaned). Fixes:
  - the **picture column is the current picture**; `target_picture` is separate,
    and the warning only says the stamp will lose it in the target year;
  - rows start **unticked**, so the transfer is a choice; warnings and the summary
    follow the ticks;
  - at 1024 the action sits at the right, and Spanish says **Origen/Destino**;
  - `From`/`To`, the empty state, no-picture and source-left warnings checked.
  Tests: 46 transfer + 8 page; backend **2,206**; no migration.
- **T6 — done 2026-12-04.** The mockups and their CSS removed, the plan moved
  to `archive/`, its row added to `archive/README.md`, the live index updated, the
  implementation summary appended to `archive/progress-log.md`, and
  `progress.md` / `activeContext.md` closed. Suites: backend **2,206**, frontend
  **1,154**; `check`, `spectacular`, `datadesk_make_messages --check` and
  `makemigrations --check` clean; no migration.

## Decisions taken (2026-12-04)

1. **Entry:** a standalone page, reached from a **Transfer stamps** button in the
   workbench, not a modal and not from a series detail.
2. **Default mode:** Move.
3. **Copy:** a new stamp with no collection items; the originals keep theirs.
4. **Already in the target:** ignore it — shown grey, no checkbox, never written.
5. **Input:** the page lists the source's stamps; the code box is only the T2 API
   preview and is not on the screen.
6. **Ambiguous code:** only the T2 code API can see one; the page lists stamps,
   so every row is one stamp.
7. **Images:** files never move — they are classified per year; a stamp that
   changes year uses that year's picture if it exists, otherwise none. Manual fix
   if needed.
8. **Atomicity:** all-or-nothing for the rows actually written.
9. **Activity:** the generic commit summary; no schema change and no custom label.
10. **Copy codes:** the copy keeps both Fesofi and Edifil identical to the source.
11. **T4 revision (2026-12-04):** list all the source's stamps after choosing it;
    no code box, no Find/Clear; the target is optional while reading and required
    to apply.

## Still open (T5 polish)

- The exact wording of the empty and no-picture states in English and Spanish.
- Whether selecting the target should preserve the current ticks or start again.
- How much of the source list to show when the series is very long.
