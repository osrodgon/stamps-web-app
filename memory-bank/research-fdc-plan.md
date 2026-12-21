# First-day covers in Research — plan

Planned 2026-12-14. DataDesk's research finds a series and writes its facts and stamps;
first-day covers (sobres de primer día de circulación) exist in the Fesofi store but never
reach the panel. This plan brings them in and fixes the date grouping the covers work
exposed.

## 1. What exists today

### The store

- The Fesofi store has first-day covers as products of their own: `search=SPD` returns
  them (more than 100; `per_page=100` caps one page). Their **name** writes the Edifil
  codes of the stamps they cover plus `SPD`: `1080/1079SPD`, `1076/1075SPD`,
  `1115/1114/1113/1112/1111SPD`, `1120SPD`.
- Their **sku** is an internal number (`1950005`), **not** the name: `sku=1080SPD` or
  `sku=1950005` is not what `by_code` looks up (it asks `sku=`), so the code box does not
  find them. A store search by one of the Edifil codes (`search=1080`, `search=1079SPD`)
  does find the product.
- The product has **no series attributes**: no `Título Serie`, no `Año de Emisión`, no
  `Número EDIFIL`, no `Número Fesofi`, no facial, no date. Only `Formato` (`170 x 100 mm`)
  and the name. So `identify` (title + year) never returns them and `facts` never sees
  them.

### The catalogue (our database)

- A first-day cover is a `Stamp` row of its series, like any other stamp. In the dump of
  2026-12-01 there are 139 rows whose name contains `Sobre Primer Día` (names vary:
  `Sobre Primer Día de Emisión`, `… - Las Edades del Hombre`, `… (FDC) - …`,
  `… (Sobre Primer Día)`) and 2 with an Edifil code starting `SPD` (`SPD 2008/10`,
  `SPD 5190`). Their Fesofi codes are numeric (`1975012`, `1975021`…), most have no Edifil
  code and no facial.
- There is no `Sobre` stamp type; the series' type is `Sello`, `Hoja Bloque`, etc.

### The research pipeline

- `SeriesResearch.research` calls `FesofiCatalogue.identify`/`by_code` for the series'
  products, asks the model for the contract, and `check_support` drops codes/dates the
  facts do not back.
- `SeriesResearch.emissions` (2026-12-14) groups a term by emission date; `facts` keeps
  only the first code's date group to separate two series that share a title
  («Uniformes militares» 1975: 2236–2240 and 2277–2281).
- **The date group is too coarse**: a normal series can have stamps on different days
  (Navidad 1986: 2867 on 19 November, 2868 on 16 November); `facts` keeps only one. This
  must be replaced by the series' identity, not the date (section 3, D4).
- DataDesk's `Proposal`/`Creation` show facts and stamps; a stamp the series lacks has a
  box (`new_stamp`) and is created on apply (2026-12-14).

## 2. Mockups

- `mockups/datadesk-research-covers.html` — the proposal for an existing series and the
  creation of a new one, each with the **First-day covers** block (a third table after
  *Stamps and prices*). No PNG: headless Chromium is not available here; the HTML loads
  the same tokens and classes as the research mockup.

## 3. Decisions

- **D1. A cover is a series of its own.** The cover becomes an `Issue` **outside** the
  parent series, with one `Stamp` in it (the cover itself): the parent's set stays clean and
  the cover has its own row and its own picture. The series takes the **covered series'
  name and date** (the user's rule, 2026-12-14); the parent is told by the codes it covers,
  not by a relation (the model has no place for one). Its one stamp takes the **name of the
  stamp it refers to** (the source's motive, or the catalogue stamp's name), because
  `SPDxxxx` is a code and not a name. The image follows the same path as any stamp —
  `<year>/<code>.webp` — and the stamp's `fesofi_code` is `SPDxxxx` (the same shape
  luxury/artist proofs will need); description empty.
- **D2. The source lookup is by the series' Edifil codes.** New
  `FesofiCatalogue.covers(codes)`: for each Edifil code of the series, one store search
  (`search=<code>`), keep the products whose **name ends in `SPD`** and carries that code;
  dedupe by sku; the search is cached like any other source GET. A series with no Edifil
  codes has no covers to look up. `Formato` is read from the product.
- **D3. The cover as the panel shows it.** A row: `Write` checkbox, the **new series'
  name** (the covered series') with the **cover's stamp name** and `SPDxxxx` below, the
  codes it covers (`1080/1079`), format (`170 × 100 mm`), and whether the catalogue already
  has it. What gets created (when ticked):
  - a new `Issue`: name = the covered series' name, year = the parent's, **date = the
    covered series' date**, country Spain, type
    **`Sobre primer día de circulación`** (the lookup row the user said exists; the proofs
    will use their own), note empty;
  - one `Stamp` in it: name = the name of the first stamp it covers (DB `name` for an
    existing series, the answer's `motive` for a creation; the series' name as a fallback),
    `fesofi_code` `SPDxxxx`, `edifil_code` empty, `face_value` **`Sin valor facial`** (since
    2026-12-19, for covers and proofs alike: they have no face value; the field cannot be
    blank), no colours, no prices, description empty;
  - one `create_series` commit per cover (audited; the result names each series);
  - in an existing series the row is offered **unticked**; in a creation it is ticked like
    every other offered value. The batch never creates.
  - `SPDxxxx` is `SPD` + the **first Edifil code** of the product name
    (`1080/1079SPD` → `SPD1080`), the code the user will use for the pictures.
  - A cover already in the catalogue is a **stamp carrying its `SPDxxxx` code**, not an
    `Issue` of that name: the series' name is the covered series', so the name cannot tell.
  - Every stamp a research creates — in a creation or as a missing stamp of a series —
    takes its **motive** (`motive` in the answer, `Motivo Sello` in the store) as its name
    (`StampName`; the series' name only when the answer carries no motive), and
    `check_support` ignores quotes and punctuation, because the model writes «Santo
    Entierro» where the source writes "Santo Entierro" (2026-12-15).
- **D4. Drop the date group; use the series' codes.** `facts` returns every product of
  the term's **first emission year** again. A term is reused by several years
  ("Centenarios" holds 84 products from 1978 to 2013), and each year is a series: sending
  all of them asks the model for 84 stamps and its answer is cut at the token limit
  (measured 2026-12-14: batch 2/6 hit 16.384 tokens, 14.213 of them reasoning). Within that
  year every product travels, because a series can go out on more than one day (Navidad
  1986). **Research comes first (2026-12-15)**: the database can be wrong — issue 779
  (*Centenario de la Muerte de Mariano Fortuny*) holds the Olympic 2994–2997 and issue 792
  (*EXFILNA 89 - Sevilla*) the October 3025–3027 — so the answer is **not** trimmed to the
  codes a matched DB series carries (`AnswerScope` was removed). The pipeline scopes the
  series itself:
  - `by_code` widens the product to its title and, when the title holds more products than
    `Valores De La Serie` declares, keeps only its emission date (Uniformes 2236 -> five
    Jan stamps); Navidad 1986, two stamps declared over two days, keeps both;
  - `identify` ranks whole words (`_coverage`), not substrings, drops terms that match only
    a number when the query has letters ("Barcelona 92" no longer lands on "Expo 92
    Sevilla"), checks up to 30 terms (the two Olympic series were past ten short names),
    and lets two tied titles of one year travel together as two emissions ("Juegos
    Olímpicos Barcelona" 7 March and "Juegos Olímpicos de Barcelona" 3 October);
  - emission codes are the **Fesofi** code `by_code` looks up (3020, 3052), not Edifil
    (2994 is a 1988 sku); the emission menu (`SeriesEmissions.collapse`) merges the date
    groups the database knows as one series, and a title whose products fit its declared
    size is one emission (Navidad 1986);
  - the proposal heading leads with the name research found and shows `In the catalogue
    now: <DB name>` when it differs; the Name row stays unticked for review (decision of
    the user), as every field that already has a value;
  - a requested **Fesofi** code (the emission button sends one) is matched on
    `fesofi_code` first, in the answer's year: 3020 is the March 1989 stamp's Fesofi code
    and the Edifil code of two June series, which made "Research this one" land on three
    candidates and show nothing; Edifil is only the fallback when no Fesofi carries the
    code (2026-12-15);
  - a code match is guarded by the **answer's year** (`SeriesMatch` looks at Edifil and
    Fesofi codes in that year): Fesofi code 3000 belongs both to the 1988 stamp 2975 and
    to a 2019 stamp, so "enrique iii 1988" landed on JUVENIA 2019 before (2026-12-15).
  - when the model paraphrases the series title ("VI Cª" → "VI Centenario…"), answers
    `"n/a"` or leaves the date null and `check_support` drops it, the pipeline falls back
    to the source's `serie_info.issue_name` and `serie_info.issue_date` (`IssueDates.iso`),
    so `Creation.missing` does not refuse a new series at random (2026-12-15).
  - the proposal's Name row reads the answer's `issue_name` (`AnswerFields` mapped only
    `name`, so the row was empty): a series the catalogue misnamed — issue 781, whose
    stamps 2999/3025 are *Día del Sello* — now offers "Día del Sello" and ticking it
    renames the series (2026-12-15).
  - when a motive match is widened to its title (`_whole_series`) and that title lists more
    products than `Valores De La Serie` declares, only the matched stamp's emission date is
    kept: "Centenario" 1989 carries two one-stamp series (Cuerpo de Correos 2998, 11 March;
    Alfonso XIII 3024, 2 October) and "alfonso xiii 1989" used to bring both. A genuine
    series over two dates (Navidad 1986, two stamps declared) keeps both (2026-12-15).
  Tests: Navidad 1986 keeps 2867 **and** 2868; Uniformes 1975 by code 2236 keeps the five
  Jan stamps; 2277 keeps the five July stamps; a repeated Fesofi code in another year does
  not match; a paraphrased title keeps the source name.
- **D5. The answer gains `covers`.** `SeriesExtractionResponseSerializer` gets a
  `covers` list (added by the pipeline after the model, like `observations`; the model is
  not asked about covers). Each row: `code` (`SPDxxxx`), `codes` (the Edifil codes it
  covers), `format`, `sku`, and whether a stamp of the catalogue already carries
  `SPDxxxx`. The API gains
  the field additively; DataDesk reads it in `Proposal`/`Creation`.
- **D6. The covers block is a third table** in `research_tables.html`, after *Stamps and
  prices*: `Write · New series · Covers stamps · Format · In the catalogue now`. It appears
  only when `covers` is non-empty. The `New series` cell shows the covered series' name with
  the cover's stamp name and `SPDxxxx` below it; a hint says the series takes the covered
  series' name and date, its stamp the name of the stamp it refers to, and `SPDxxxx` stays
  the code and the picture (`<year>/SPDxxxx.webp`), with no face value or colour from the
  source. In a creation the rows are ticked; in an existing series a cover the catalogue
  does not have is offered unticked, and one that already exists says
  `already in the catalogue`.

## 4. Steps — done 2026-12-14

- **D1 — source** (`ai_api/sources/fesofi.py`): `covers(codes)`, parsing the product name
  (`1080/1079SPD` → the covered `["1080", "1079"]`, the `SPD1080` code, the format),
  dedupe, cache; 5 tests with a fake store. Checked against the real store: `covers(["1079",
  "1080"])` → `SPD1080 · 1080/1079 · 170 x 100 mm`.
- **D2 — pipeline** (`ai_api/services/research.py`, response serializer): after the
  series' facts, ask `covers` for the series' Edifil codes and add `covers` to the answer;
  the contract field; tests (the codes asked, a stamp's `issue_date`, a series with none).
- **D3 — DataDesk** (`datadesk/research.py`, `views/research.py`, template/partial):
  `Proposal`/`Creation` read `answer["covers"]`, the table with `cover` checkboxes, the
  covered series' name, the cover's stamp name and whether a stamp already carries
  `SPDxxxx`; `ticks()` never includes covers. The apply and the creation create each ticked
  cover with `create_series` (its own `Issue` + one `Stamp`, its own commit), after the main
  write; the result page names the series created and links them. 9 tests (offered unticked
  in a series, ticked in a creation, the payload names and date, an existing cover not
  offered twice, a cover applied and created on screen).
- **D4 — the date fix** (`datadesk/research.py`, `SeriesMatch`, views): the date group is
  gone from `facts`, the answer is restricted to the matched series' codes
  (`AnswerScope.restrict`/`by_code`), `SeriesMatch(..., code=)`, and
  `SeriesEmissions.collapse` merges the date groups of one series (panel and batch).
  7 tests Navidad/Uniformes/emissions. Checked against the real store: navidad 1986 keeps
  2867 **and** 2868.
- **D5 — check**: the panel renders the covers table with its boxes (screen test renders
  the template). No headless browser in this devcontainer, so no screenshot; the user adds
  the pictures, `<year>/SPDxxxx.webp`. Backend **2.306** green, `check` and
  `makemigrations --check` clean.
- Spanish catalogue: the seven new strings are in `datadesk/locale/es/.../django.po`
  and the `.mo` is compiled.

## 5. Decisions taken by the user (2026-12-14)

1. `SPDxxxx` = `SPD` + the **first Edifil code** of the store name
   (`1080/1079SPD` → `SPD1080`); it is the picture's file name.
2. The cover series' type is the existing lookup row **`Sobre primer día de circulación`**
   (`Prueba de Lujo` and `Prueba de artista` will serve the proofs).
3. The 141 covers already stored as stamps inside their parent series **stay as they
   are**; no migration moves them.
4. Description of the created cover: empty.
5. One `create_series` commit per cover, after the main write.
6. The cover series takes the **covered series' name and date**; its stamp takes the
   **name of the stamp it refers to**; `SPDxxxx` stays the code and the picture only
   (2026-12-14).
7. **Research takes priority over the database** (2026-12-15): the answer is not trimmed
   to the DB's codes and the panel leads with the name research found; a field whose
   value differs from the DB stays **unticked** so the editor reviews it before applying.
8. **Review pass** (2026-12-15): a stamp with no face value is written as `Falta valor
   facial` (the writer refuses the empty string); covers take the name, date and stamp
   motives research brought; the header meta shows research's date; a title with more than
   one emission is offered as its emissions card before any model call (`emissions_only`);
   a typed stamp name asks the store as typed and the DB series is only the fallback
   (`series_for`); prompts stop claiming an 8192-token limit and ask for short
   descriptions; the model provider has a total deadline and splits a truncated batch in
   halves.
