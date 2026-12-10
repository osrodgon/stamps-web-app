# Moving and copying stamps between series — plan (T1–T6)

**T1 decided, T2 and T3 done, 2026-12-04.** DataDesk can create, edit, clone and delete a
series, and add one stamp to the open series, but there is no way to take a stamp
that belongs to one series and put it in another. This plan adds a **Transfer
stamps** screen: choose a source and a target series, paste Fesofi/Edifil codes,
preview what was found, and move or copy the ticked ones in one audited commit.

Mockups (in `mockups/`):

- `mockups/stamp-transfer-initial.html` / `stamp-transfer-initial-1440.png` — the
  screen before anything is chosen, with the target pre-filled from a series.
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
| Picture | Resolved by the target's year + Fesofi code: it shows only if that file exists | Same |

Images are read from `assets/stamps/<year>/<fesofi>.webp`; the year is the
folder, so a picture belongs to a year, not to a series. DataDesk does not write
files and the files must **not** move: a stamp moved to another year uses that
year's picture if it exists, otherwise it has none, and correcting the file is a
manual job. The preview says so.

## Screen

**Route:** `/datadesk/transfer/`; the workspace gains a ghost **Transfer stamps**
button next to Clone/Delete, which opens the page pre-filled with that series as
the target (`?to=<pk>`). The page is a better fit than a modal: the preview table
needs the width of the page, and the operation is a small task of its own.

**Layout** (see mockups):

1. **Two series cards, `From` and `To`.** Each is a search box (name, Edifil or
   Fesofi, reusing `IssueSearch`) that resolves to one series and shows its year,
   name, country and stamp count. Both can be changed; source = target is refused.
2. **Mode: Move or Copy**, two cards with the consequence written on them, not
   just the word. Default: **Move** (the common correction), with the summary
   sentence making it explicit before applying.
3. **Codes.** A textarea: **one Fesofi or Edifil code per line**. A comma is part
   of some codes (`29-enero-2016, 5518`), so it is never a separator. Optional
   `F:`/`E:` prefix forces the catalogue when a number exists in both. `Find
   stamps` (and `Ctrl+Enter`) builds the preview.
4. **Preview table.** One row per stamp found, ticked by default:
   checkbox · Fesofi · Edifil · stamp name · face value · colours · collection
   items · picture in the target · state.
   States: found · already in the target (grey, **ignored**: no checkbox) ·
   ambiguous (two source stamps share the code; the row expands to choose) · not
   found (red, disabled) · no picture in the target year (amber, still ticked).
5. **Summary and confirmation.** `5 of 6 codes found · 3 selected · 1 ignored ·
   3 collection items in 2 collections · 0 pictures in the target`, then the
   warnings and `Move 3 stamps` / `Copy 3 stamps`. After applying: a result bar with the two
   series and a link to the activity entry, where the existing undo works.
6. **Empty source warning.** Moving the last stamps leaves the source with no
   stamps; it is allowed and said, not blocked.

At 1024 the two series cards stack, the mode cards stay side by side and the
table drops the face-value/colours columns before it scrolls horizontally.

## Matching rules

- Fetch the source series' stamps once (one query) and resolve the tokens in
  Python; a series has tens of stamps, not thousands. Tokens are separated by
  line breaks and stripped; a comma stays part of the code (`29-enero-2016,
  5518` is a real one). The code box is the only way to choose in T2.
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
  Spanish strings; the workspace button and its `?to=` prefill.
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
- **T4 — screen.** Template, CSS, JS (selectors, preview, ticks, apply), workspace
  button; translations; template tests.
- **T5 — real data and polish.** Check both modes and the warning states in
  Chromium, 1440/1024, English/Spanish; fix the shape.
- **T6 — close-out.** Suites, `check`, `spectacular`, no migration; memory bank.

## Decisions taken (2026-12-04)

1. **Entry:** a standalone page, reached from a **Transfer stamps** button in the
   workspace (pre-filled target), not a modal.
2. **Default mode:** Move.
3. **Copy:** a new stamp with no collection items; the originals keep theirs.
4. **Already in the target:** ignore it — shown grey, no checkbox, never written.
5. **Codes:** one per line; a comma is part of the code, never a separator.
6. **Ambiguous code:** expand the matches and choose; nothing is guessed.
7. **Images:** files never move — they are classified per year; a stamp that
   changes year uses that year's picture if it exists, otherwise none. Manual fix
   if needed.
8. **Atomicity:** all-or-nothing for the rows actually written.
9. **Activity:** the generic commit summary; no schema change and no custom label.
10. **Copy codes:** the copy keeps both Fesofi and Edifil identical to the source.
11. **Input:** codes only in T2; no list of the source's stamps to tick.

## Still open (implementation details)

- The exact page title/button wording in English and Spanish (T4).
- Whether preview lives in the same page state or its own URL (T4).
- Any extra keyboard shortcut beyond `Ctrl+Enter` to find and apply (T4).
