# Research in DataDesk — the plan

Bringing the AI API into DataDesk: look a series up, see what the sources say, and take
what holds — update the series that exists or create the one that does not.

**Status:** plan, not started (2026-12-01). First version uses what the AI API already
does (search by name); the Fesofi-code lookup and the block by range come after.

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
- **Empty never overwrites.** A field the API returns empty or `n/a` is not written over
  an existing value. What is written is offered field by field, and the screen says which
  ones already had a value.
- **`description` travels marked.** The API writes it and marks it `llm`: the panel shows
  that, and by default it is not written over a description the series already has.
- **Blocks are loops in the browser.** One request per series, progress, and a stop
  button; each series is applied as it arrives, so closing the tab does not lose the
  work done. The endpoint's budget (25 s, 8 s per call) cannot cover 200 series in one
  request, and a paid model needs the count shown before starting.

## 3. What is written, field by field

| From the API | Into | Rule |
| :--- | :--- | :--- |
| `issue_name` | `Issue.name` | offered; empty never overwrites |
| `issue_date` | `Issue.date` | only if the series has none |
| `printer`, `print_type`, `paper_type`, `artist` | the FK of the same name | `get_or_create` by name, the S18 pattern |
| `perforation` | `Issue.perforation` | offered |
| `total_printed` | `Issue.total_printed` | offered |
| `description` | `Issue.description` | only if empty, and marked `llm` |
| `notes` | `Issue.note` | only if empty |
| `stamps[].edifil_code`, `fesofi_code` | `Stamp` of the series | matched by code; a stamp with no match is offered as a new row |
| `stamps[].face_value`, `description` | same fields | offered |
| `stamps[].color` | `Stamp.colors` | `get_or_create` on the name, case-insensitive check |
| `stamps[].market_value_mnh`, `market_value_used` | same fields | offered with the valuation's `n` and condition, never as a catalogue price |
| `market_value_mnh`, `market_value_used` (series) | — | null by decision: a set is not the sum of its stamps |
| `sources`, `observations`, `valuation`, `gaps` | — | shown, not written; storing them as `SourceObservation` is R7 |

## 4. Steps

Each step leaves something usable and is closed with its tests and a look in the browser.

### R0 — the mockup of the research panel · S

`memory-bank/mockups/datadesk-research.html`, drawn with DataDesk's own controls and
tokens (S28) and deleted when the screen is accepted, per the house rule. It has to show
the three states: **the question** (name box and how many series it found), **the
proposal** (facts, sources, observations, gaps, and what will be written), and **the
result** (applied, created or refused). Judged at 1440 and 1024.

### R1 — the pipeline moves into a service · S

Today the whole research lives inside `SeriesExtractionView`. It moves to
`ai_api/services/research.py` (`SeriesResearch`, one method: `research(name, date)` that
returns the same dict the serializer accepts), and the view becomes a thin caller. It is
the refactor announced in `progress.md` and it is what lets DataDesk call it in process.

- Files: `ai_api/services/research.py` (new), `ai_api/api/views/series_extraction_view.py`
  (thinner), its tests moved and still green.
- Acceptance: the endpoint answers exactly what it answers today (same shape, same
  status codes, same errors); the service can be called from a management shell with no
  HTTP and no key.

### R2 — the screen: search by name, review, update · M

`/datadesk/research/`: a box for the name (and optionally the year), `Research`, and the
proposal underneath. It finds the series **already in the database** — by the Fesofi
codes of the proposal, then by (year, name) — and offers the fields it can fill. `Apply`
writes one commit through `POST /datadesk/apply`: the issue fields and the per-stamp
values. Creating is refused here with a pointer to R3.

- Files: `views/research.py`, `templates/datadesk/research.html`,
  `static/datadesk/research.js`, `urls.py`, `datadesk.css`, the locale catalogs, the
  dashboard link.
- Acceptance: a series that exists is found and updated; the fields the series already
  had are marked and not overwritten; a refused value marks the field and leaves the rest
  applied; the commit appears in the activity screen with its fields; the queue and the
  panel say how long the request took and which sources answered.
- Tests: the matching (by code, by name+year, ambiguous → two candidates), the write
  (a real `/apply` with the fields), empty never overwrites, and the layout pins.

### R3 — create when nothing matches · M

When no series matches, the panel offers to create it: the series from the proposal and
its stamps, in one transaction with `POST /datadesk/issues/create` (not `/apply`, which
only updates). Colours are created on the way, and the new series opens in the workspace
afterwards, as `mode=new` does today.

- Acceptance: a proposal with no match creates the series and its stamps and nothing
  else; a stamp whose code is empty is not created; a failure leaves nothing written; the
  audit shows one commit.

### R4 — blocks by a list of names · M

A pasted list of names (one per line) runs the research one by one **from the browser**,
with a progress line, the count of requests before it starts, a stop button, and a
per-series result (updated / skipped / failed). Each series is applied as it arrives.

- Acceptance: ten names are ten requests; stopping keeps what was already applied; a
  failed research does not stop the loop; the summary says what happened to each name.

### R5 — search by Fesofi code (needs `ai_api`) · S

`FesofiCatalogue.by_code(code)` through the Store API `?sku=` (proven in A0: it returns
`Número EDIFIL`, series title, year, face value, print run, colour and perforation), and a
`code` field in the research request. The ones that answer nothing are reported as such.

### R6 — block by Fesofi range · M

`from` / `to` codes: the browser walks the range and, for each code **not yet covered by a
series already resolved**, asks. Every resolved series marks its own codes as covered, so
the calls are the number of distinct series in the range — one for 1–6 if they are all the
same series, two if 6 opens another. Codes with no entry are counted and reported, not
hidden.

### R7 — keep the evidence · S (optional, decided after R2)

Each value taken is stored as a `SourceObservation` of the real `Stamp` (source, page,
condition, kind), which is what gives a price a page behind it. Today only
`ai_prices_backfill` writes those rows.

## 5. Out of scope

- Rewriting the AI API's sources. This plan consumes the pipeline; changing what it
  finds is `archive/ai-api-plan.md`'s territory.
- Editing the proposal by hand before applying, field by field, beyond ticking which
  fields to take.
- Automatic runs (a nightly fill) and queues; the work is one screen and one person.
- Series-level valuation: `null` by decision.

## 6. Open questions, to settle before R2

1. **Where the door is**: a screen of its own (proposed) or a button inside the series
   workspace. The screen keeps it away from the change set; the button would be one click
   from what is being edited but has to reconcile with unsaved changes.
2. **Whether a research result can be applied to a series with unsaved edits** in another
   tab: the `/apply` call sends `expected_updated_at`, so it would be refused rather than
   overwrite — say so in the panel.
3. **The model is paid**: cache by (name, year) with a TTL, or ask every time? Proposed:
   no cache at first — a person runs one research on purpose — and measure.
