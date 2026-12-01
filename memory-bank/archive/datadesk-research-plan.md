# Research in DataDesk — the plan

Bringing the AI API into DataDesk: look a series up, see what the sources say, and take
what holds — update the series that exists or create the one that does not.

**Status:** plan (2026-12-01). **R0 done** — the drawing is
`memory-bank/mockups/datadesk-research.html` (with three `.png`, one per state).
**R1 done** — the pipeline is `ai_api/services/research.py` and the view only calls it.
**R2 done** — `/datadesk/research/` researches by name, matches the series and writes what
is ticked. **R3 done** — when nothing matches, the same panel creates the series and its
stamps. **R4 done** — a list of names runs one request per line and writes only the defaults.
**R5 done** — a Fesofi code identifies the series by itself. **R6 done** — a range of codes
walks only the codes no series has covered.

**Closed 2026-12-01.** R0–R6 are built and in use. **R7 (keeping each price as a
`SourceObservation`) is dropped by decision of the user**: it is not needed. The
consequence, on the record: a value written from a research has the audit trail (who,
when, which commit) but **not the page it came from** — that evidence is in the API's
answer and is not stored. `ai_prices_backfill` is still the only thing that writes
`SourceObservation`, for the catalogue fill. The first version uses what the AI API already does (search by name); the
Fesofi-code lookup and the block by range come after.

## 1. What it is, and what it is not

The screen is a door to `ai_api` from the place where the catalogue is maintained:

1. **Ask** for a series — by name to begin with, later by Fesofi code.
2. **See** the proposal: the facts, each source with its status, the observations with
   the page behind each one, the valuation with its sample and condition, and the gaps.
3. **Take** what holds — into the series, its stamps and their prices — or take nothing.

It is **not** an automatic importer: nothing is written before a person accepts it, and
nothing the sources do not support is offered (the API already nulls those and lists them
in `gaps`).

## 2. Decisions

- **Start with what exists.** The first version searches by name through the current
  endpoint (or better, its service — see R1). Searching by Fesofi code is R5, and the
  block by range is R6, because both need a new door in `ai_api`.
- **In process, not over HTTP.** DataDesk lives in the same Django project, so it calls
  the research **service**, not `POST /api/v1/issues/extraction/` with the master key.
  That is the refactor of R1 and the reason to do it first.
- **A screen of its own**, like the catalogue prices: `/datadesk/research/`. It does not
  touch the workspace's change set; what it writes is a decision taken on that screen
  and committed at once, and the audit trail shows it as a commit like any other.
- **Update before create.** If the proposal belongs to a series already in the database,
  the screen updates it; creating is only offered when nothing matches.
- **Identity by code first.** A series is matched by the Fesofi code of its stamps; only
  when none matches, by (year, name). Two candidates are **shown, not chosen** — the tie
  rule A6 already applies inside the API.
- **Every field is a decision, and the editor makes it.** A value the sources bring is
  offered next to what the series already has, with a checkbox per field: ticked when the
  field is empty, unticked when there is a value. Nothing is overwritten by a rule — the
  rule is that the box says what will happen. An empty or `n/a` value from the sources is
  never offered as something to write.
- **`description` travels marked.** The series' description is written by the model and
  comes marked `llm`: the panel shows that, and it is the editor who decides to write it.
  The **stamp** description is different: it comes from the catalogue sheet, and it is
  offered and written per stamp, with that stamp's checkbox.
- **Blocks are loops in the browser.** One request per series, progress, and a stop
  button; each series is applied as it arrives, so closing the tab does not lose the
  work done. The endpoint's budget (25 s, 8 s per call) cannot cover 200 series in one
  request, and a paid model needs the count shown before starting.

## 3. What is written, field by field

| From the API | Into | Rule |
| :--- | :--- | :--- |
| `issue_name` | `Issue.name` | offered with its box; nothing is written unless ticked |
| `issue_date` | `Issue.date` | only if the series has none |
| `printer`, `print_type` | the FK of the same name | `get_or_create` by name, the S18 pattern |
| `artist` (the sheet's `Grabador`) | `Issue.artist` | offered; **the catalogue has it on some series and not others**, so a gap is about this sheet, not about the source |
| `paper_type` | `Issue.paper_type` | offered when a source mentions it; Fesofi exposes no attribute for it, so it usually comes from the description or not at all |
| `perforation` | `Issue.perforation` | offered |
| `total_printed` | `Issue.total_printed` | offered |
| `description` | `Issue.description` | only if empty, and marked `llm` |
| `notes` | `Issue.note` | only if empty |
| `stamps[].edifil_code`, `fesofi_code` | `Stamp` of the series | matched by code; a stamp with no match is offered as a new row |
| `stamps[].face_value` | `Stamp.face_value` | offered |
| `stamps[].description` | `Stamp.description` | offered per stamp, written with its tick |
| `stamps[].color` | `Stamp.colors` | `get_or_create` on the name, case-insensitive check |
| `stamps[].market_value_mnh`, `market_value_used` | same fields | offered with the valuation's `n` and condition, never as a catalogue price |
| `market_value_mnh`, `market_value_used` (series) | — | null by decision: a set is not the sum of its stamps |
| `sources`, `observations`, `valuation`, `gaps` | — | shown, not written; storing them as `SourceObservation` is R7 |

## 4. Steps

Each step leaves something usable and is closed with its tests and a look in the browser.

### R0 — the mockup of the research panel · S · **done 2026-12-01**

`memory-bank/mockups/datadesk-research.html` (plus `datadesk-research.png` for the
proposal and `-ask` / `-result` for the other two), drawn with DataDesk's own controls and
tokens (S28) and deleted when the screen is accepted, per the house rule. Three states
with a switch: **the question** (name, year, the cost of a request before it is sent),
**the proposal** and **the result**.

What the drawing decided, and R2 follows:

- **The proposal is four blocks under one header**: where it comes from (each source with
  its status), what would be written (field by field: the source's value, the series'
  current value and a checkbox), the stamps with their picture, codes, colour, description
  and prices with `n` and condition, and the gaps. The series' description sits under the
  facts, marked `la escribe el modelo`.
- **The identity is said out loud**: a chip says whether the series was matched by Fesofi
  code, by year and name, or not at all, next to the one saying it exists in the database.
- **Each field has its checkbox**: ticked when the series has nothing there, unticked when
  it already has a value, with the source's figure beside it in grey. One row per field,
  one decision per row.
- **Each stamp has its checkbox too**, and its row carries the catalogue **description** of
  the stamp, which is written with it — the series description is the model's, the stamp's
  is the sheet's.
- **The action is one button with the count**: `Aplicar 7 campos y 2 precios`, and the
  footer says it writes one commit the activity screen can revert.
- **The result admits a partial refusal**: what went in, what stayed, what was refused
  and why, plus the three ways out (open the series, research another, see the commit).

Checked at 1440 and 1024 with no horizontal scroll (the body measures exactly the
window), with the real stamps of Navidad 1986.

### R1 — the pipeline moves into a service · S · **done 2026-12-01**

The research lives in `ai_api/services/research.py`, in two classes: `SeriesResearch`
(`research(name, date)` → the dict the response contract speaks) and `PriceResearch`
(prices, dedupe, the trimmed mean and the per-source report). The view is 190 lines of
payload validation, `@extend_schema` and an error-to-status map; it instantiates nothing.

- **The contract was kept intact**: the same 28 endpoint tests pass with nothing changed
  but the patch target, and the schema is the same.
- **One new error**: `ResearchContractError` carries the serializer's field errors, so
  "the model wrote something unusable" still answers 422 with its fields instead of being
  flattened into the `ValueError` branch.
- Files: `ai_api/services/research.py`, `ai_api/api/views/series_extraction_view.py`,
  `ai_api/test/test_research_service.py` (6 tests, calls it in process), the two test
  modules whose patches moved with the code, `ai_api/README.md`.
- `manage.py check`, `spectacular` and the 322 tests of the module green.

### R2 — the screen: search by name, review, update · M · **done 2026-12-01**

`/datadesk/research/`: a box for the name (and optionally the year), `Research`, and the
proposal underneath. It finds the series **already in the database** — by the Fesofi
codes of the proposal, then by (year, name) — and offers the fields it can fill. `Apply`
writes one commit through `POST /datadesk/apply`: the issue fields and the per-stamp
values. Creating is refused here with a pointer to R3.

- Files: `views/research.py`, `templates/datadesk/research.html`,
  `static/datadesk/research.js`, `urls.py`, `datadesk.css`, the locale catalogs, the
  dashboard link.
- Acceptance: a series that exists is found and updated; each field carries its own tick,
  the ones with a value come unticked and stay as they were; a refused value marks the
  field and leaves the rest applied; the commit appears in the activity screen with its
  fields; the panel says how long the request took and which sources answered.
- Tests: the matching (by code, by name+year, ambiguous → two candidates), the write
  (a real `/apply` with the fields), empty never overwrites, and the layout pins.

**What building it settled** (2026-12-01):

- The research runs on the **form post** (no JSON endpoint, no polling) and the answer is
  kept in the **session** between the proposal and the apply, so the apply never pays for
  the research twice.
- `SeriesMatch` looks for the stamps' **Fesofi or Edifil code** (a real answer for
  `isabel ii 1850` carries both), and only then by **year and name with `icontains`**,
  because the database names a series `Castillos de España 2007` where the source says
  `Castillos`. Two candidates are listed and nobody chooses.
- The stamp rows take the **name of the catalogue row** and put the sources' description
  under it, clamped to two lines — the model repeats the series' description in every
  stamp, and the same paragraph five times was making the table unreadable. When the
  stamp's description is the series' own, it is not repeated at all.
- Tested live against the real API with `isabel ii 1850`: matched by Fesofi code, five
  stamps, seven rows ticked, and the budget gap and the "no price" gap both visible.

### R3 — create when nothing matches · M · **done 2026-12-01**

When no series matches, the panel offers to create it: the series from the proposal and
its stamps, in one transaction with `POST /datadesk/issues/create` (not `/apply`, which
only updates). Colours are created on the way, and the new series opens in the workspace
afterwards, as `mode=new` does today.

- Acceptance: a proposal with no match creates the series and its stamps and nothing
  else; a stamp whose code is empty is not created; a failure leaves nothing written; the
  audit shows one commit.

**What building it settled** (2026-12-01):

- `Creation` is the answer's own proposal: the same tables with nothing to compare, every
  value offered ticked, and `create_series()` — the writer of the new-series workspace — in
  one transaction. No new endpoint.
- A **duplicate check** runs inside the create post: if a series with that name and year
  appeared between the proposal and the write, it is refused with a link to it (a series
  cannot be created twice by a slow tab).
- The stamps take the **series' name**: the answer carries long descriptions and no short
  name, and `mode=new` prefills them the same way. The editor renames them in the workspace.
- Two things the answer often lacks are **not invented**: a stamp with no face value is
  created empty and said on its row (the model left it out although the sheet has it — the
  "stamps with no value" queue will pick it up), and a series with no date is not created
  at all, because a series needs a year.
- Checked with the real API on `castillos 2007` (in the catalogue, not in the database):
  the panel offers `Create the series (7)` and the row says the face value will be empty.

### R4 — blocks by a list of names · M · **done 2026-12-01**

A pasted list of names (one per line) runs the research one by one **from the browser**,
with a progress line, the count of requests before it starts, a stop button, and a
per-series result (updated / skipped / failed). Each series is applied as it arrives.

- Acceptance: ten names are ten requests; stopping keeps what was already applied; a
  failed research does not stop the loop; the summary says what happened to each name.

**What building it settled** (2026-12-01):

- **The defaults are `Proposal.ticks()`**, one method the panel and the batch share: fields the
  series has empty and stamps it already has. The batch is "accept the defaults", never a
  create and never an overwrite.
- The loop is the browser, one `POST /datadesk/research/one` per line, so the pipeline's
  budget covers one series and `Stop` keeps what is already written. Each series is **its own
  commit**.
- Every row says `updated` / `skipped` / `failed` **with the reason**, and the labels come from
  the server: the script paints text it did not write.
- Checked in Chromium with two lines: `zzz-no-existe-2026` → *Not in the catalogue* with the
  pipeline's own message, `isabel ii 1850` → *Updated* with a link to the series, and the
  summary `1 updated · 1 skipped · 0 failed`. That first run failed with a 500 and taught
  something: `JsonPostView` has no `Logger`, so the error branch itself crashed; the view now
  mixes it in, and a model answer with broken JSON lands on the row as `failed`.

### R5 — search by Fesofi code (needs `ai_api`) · S · **done 2026-12-01**

`FesofiCatalogue.by_code(code)` through the Store API `?sku=` (proven in A0: it returns
`Número EDIFIL`, series title, year, face value, print run, colour and perforation), and a
`code` field in the research request. The ones that answer nothing are reported as such.

**What building it settled** (2026-12-01):

- `by_code()` finds the product by `sku`, reads its series title and year, and then fetches the
  **whole series** with the same widening the name search uses — so it returns the same `Match`
  and nothing downstream knows the difference.
- A number is never handed to the term search: that would match the first title containing those
  digits. A code with no product is `SourceNotFound` with the code in the message.
- The request takes **exactly one of `name` or `code`**: both is a 400 (picking one silently is how
  the wrong series is written) and so is neither. `name` stopped being required, and the 400 for a
  missing one keeps its `required` code and message so a client keying on it does not break.
- DataDesk: a `Fesofi code` box beside the name, and a batch line of **digits is sent as a code**.
- Live against the real API: `4604` → *Castillos* (2 products), `2867` → *Deportes* (3),
  `99999999` → no product, with the gap. The shop's code assignment is its own: `2867` is Navidad
  1986 in our database and *Deportes* in Fesofi's catalogue, which is exactly why the code is asked
  with its source and not trusted as an identity of ours.

### R6 — block by Fesofi range · M · **done 2026-12-01**

`from` / `to` codes: the browser walks the range and, for each code **not yet covered by a
series already resolved**, asks. Every resolved series marks its own codes as covered, so
the calls are the number of distinct series in the range — one for 1–6 if they are all the
same series, two if 6 opens another. Codes with no entry are counted and reported, not
hidden.

**What building it settled** (2026-12-01):

- The range is built **on the server** (`CodeRange`) and handed to the page as JSON, so the
  padding, the width rule and the cap live in one place and are tested without a screen: `0001`
  to `0006` walks `0001`…`0006`, a range that mixes widths is refused rather than renumbered, and
  more than **500 codes** is refused with the number — a typo from `1` to `99999999` would spend
  an hour of model calls.
- The codes that mark the rest covered come from **our own stamps first** and from the answer
  after: we hold the authoritative list of the series' codes, and the model copies codes and can
  leave one out. A series that is **not in the database** still reports its codes, so the walk
  skips them instead of asking again.
- Live in Chromium with `0001-0006`: **two requests for six codes**, both landing on *Isabel II*.
  The second one is real and not a bug: `0006` is a code of that series in Fesofi's catalogue
  that we do not hold, so nothing covered it — and the walk asks for it because it cannot know.
  That is the limit of the promise "one call per series": it holds for the codes we can see.

### R7 — keep the evidence · dropped 2026-12-01

Each value taken is stored as a `SourceObservation` of the real `Stamp` (source, page,
condition, kind), which is what gives a price a page behind it. Today only
`ai_prices_backfill` writes those rows.

**Dropped by decision of the user (2026-12-01)**: not necessary. What it would have bought
is the page behind each value written from a research; what it costs is a row per price on
every apply and a UI that shows provenance nobody asked for.

## 5. Out of scope

- Rewriting the AI API's sources. This plan consumes the pipeline; changing what it
  finds is `archive/ai-api-plan.md`'s territory.
- Editing the proposal by hand before applying, field by field, beyond ticking which
  fields to take.
- Automatic runs (a nightly fill) and queues; the work is one screen and one person.
- Series-level valuation: `null` by decision.
- Inventing the artist or the paper when the sheet does not carry them: the catalogue has both
  fields, so their absence is a gap of that stamp, and that is how the panel words it.

## 6. Open questions, to settle before R2

1. **Where the door is**: a screen of its own (proposed) or a button inside the series
   workspace. The screen keeps it away from the change set; the button would be one click
   from what is being edited but has to reconcile with unsaved changes.
2. **Whether a research result can be applied to a series with unsaved edits** in another
   tab: the `/apply` call sends `expected_updated_at`, so it would be refused rather than
   overwrite — say so in the panel.
3. **The model is paid**: cache by (name, year) with a TTL, or ask every time? Proposed:
   no cache at first — a person runs one research on purpose — and measure.
