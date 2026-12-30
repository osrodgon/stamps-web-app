# SQL console and Data explorer in DataDesk — plan

Planned 2026-12-28. Implements **A** (read-only SQL console) and **B** (schema explorer and
visual query builder with joins) from
`mockups/datadesk-sql-alternatives.html`. No write mode, no migrations.

## 1. Why

DataDesk can edit the catalogue one record at a time, but answering catalogue questions
(“series between 1975 and 1977”, “stamps without prices”, “series with no country”) means
either a Django shell or writing a management command. The user also needs to know the real
table and column names. A read-only SQL console gives the staff that door; the visual
explorer gives the same questions without typing SQL and generates the SELECT (with JOINs)
from tables, relations, filters and columns.

The mocked example is already a join:

```sql
SELECT i.id, i.name, i.date, y.year
FROM issues_api_issue i
JOIN years_api_year y ON y.id = i.year_id
WHERE y.year BETWEEN 1975 AND 1977
ORDER BY i.date DESC
LIMIT 50;
```

## 2. What exists today

- DataDesk is server-rendered Django templates + htmx + Alpine + Tabulator, mounted only when
  `DATADESK_ENABLED` is on (`/_backend/urls.py`), with a staff gate (`DataDeskGateMiddleware`
  and `DataDeskAccessMixin`). JSON endpoints are plain Django `View`s using the envelope in
  `datadesk/views/envelope.py` (`success`, `message`, `errors`, `data`, `JsonPostView`,
  `written`) — not DRF, not `/api/v1/`.
- Pages are `TemplateView`s in `datadesk/views/`, static JS lives in
  `datadesk/static/datadesk/` and gets `?v={{ datadesk_asset_version }}`; styles live in
  `datadesk.css` with the DataDesk tokens. New scripts must pass `node --check` (layout tests)
  and must not contain interface prose: an i18n test rejects two-word strings in JS text
  sinks, so labels travel from the server in `data-*` attributes or `json_script`.
- The real tables and columns are the Django models in `issues_api`, `stamps_api`,
  `years_api`, `countries_api`, `artists_api`, `printers_api`, `paper_types_api`,
  `print_types_api`, `stamp_types_api`, `colors_api`, `collections_api`,
  `collection_items_api`, `condition_types_api`, `locations_api`, `users_api`,
  `config_api`, `ai_api`, `datadesk`, plus the M2M through table
  `stamps_api_stamp_colors(id, stamp_id, color_id)`. FK columns are stored as
  `<field>_id` (for example `issues_api_issue.year_id → years_api_year.id`). Staff accounts
  live in `auth_user`; DataDesk never exposes password fields today.
- `datadesk/models.py` has only the audit trail; nothing in this plan changes a model.
- Mockup: `memory-bank/mockups/datadesk-sql-alternatives.html` has A, B and C; C stays out of
  scope. SQL examples and history are visual only in the mockup, not yet implemented.

## 3. Decisions

- **D1. A and B are staff-only, read-only tools.** Both pages and both JSON endpoints use the
  existing staff gate; anonymous browsers go to the DataDesk login, anonymous JSON gets 401 and
  non-staff gets 403. No public API, no JWT user access.
- **D2. Read-only is enforced twice.** `SqlGuard` accepts one statement whose leading keyword
  is `SELECT`, `WITH` or `EXPLAIN`, rejects multiple statements, writes, `SELECT … INTO` and
  inaccessible tables with a readable message. `SqlRunner` runs it inside a transaction that
  is read-only at the database level (`SET TRANSACTION READ ONLY` on PostgreSQL,
  `PRAGMA query_only = ON` on SQLite for tests) with a **10 s statement timeout** and a
  **500-row cap** (fetch 501 and discard the sentinel to flag `truncated`). The DB setting is
  the authority; the parser exists for good errors and defense in depth. `EXPLAIN ANALYZE` is
  allowed only for read statements and still fails on a write under the read-only transaction.
- **D3. Sensitive tables stay out of the tool.** `SqlPolicy.HIDDEN_TABLES` hides
  `auth_user`, `users_api_usercollection`, `users_api_usertoken`, `django_session`,
  `django_admin_log`, `django_content_type`, `auth_permission`, `auth_group` from the schema
  and the builder; `SqlGuard` rejects a statement that mentions a hidden table name outside
  string literals/comments (for example `SELECT * FROM auth_user`). User management remains
  the existing `/datadesk/users/` screen. The mockup sidebar's `auth_user` entry is removed
  when the schema is wired.
- **D4. Schema comes from the real database metadata, not a hand-written list.**
  `SqlSchema.load()` combines Django model metadata (`_meta.db_table`, fields, FKs, M2M
  through tables) with `connection.introspection.table_names()` so through tables and any
  table without a model appear. It exposes `groups` (Catalogue, Collections & users,
  DataDesk & AI), each table's columns (`name`, `type`, `nullable`, `primary_key`, `column`)
  and relations (`from_table`, `from_column`, `to_table`, `to_column`, `kind`,
  `multiple`). No per-table `COUNT(*)`; the schema is instantiated per request or cached
  briefly, and the page's Refresh is a reload.
- **D5. A is a real textarea editor with a server-run query.** It sends raw SQL to
  `POST /datadesk/sql/query`; the server validates with `SqlGuard` and runs through
  `SqlRunner`. Clicking a field in the sidebar inserts its name; clicking a FK offers the
  matching JOIN snippet. Results are rendered from `columns` + row arrays, with server-side
  JSON-safe formatting (decimals as strings, dates/datetimes ISO, UUID str, binary described,
  JSON text). Explain is the same endpoint with `explain: true`; PostgreSQL uses
  `EXPLAIN (FORMAT TEXT)`, SQLite `EXPLAIN QUERY PLAN`.
- **D6. B does not send raw SQL from the browser.** The browser sends a structured spec
  (base table, joins, columns, filters, order, distinct, limit, offset);
  `QueryBuilder.build(spec)` validates every identifier against `SqlSchema`, follows only
  schema relations, quotes identifiers with `connection.ops.quote_name` and binds values as
  parameters. It returns both the parameterised statement for execution and a display SQL
  with safely quoted literals for the preview, Copy and “Open in SQL console”.
- **D7. Joins are relation-driven and capped.** A join picks a relation from the schema, in
  either direction (FK to parent, or reverse one-to-many), up to 4 joins, with `inner` or
  `left` type. Aliases are deterministic (`t0`, `t1`, …). A relation whose join can multiply
  rows (`kind` one-to-many or through table) sets `warnings: ["fanout"]` unless `distinct` is
  on; the builder offers DISTINCT. M2M joins go through the through table (two joins).
- **D8. Builder filters are a fixed operator map.** `equals`, `not_equals`, `contains`
  (`LOWER(CAST(col AS TEXT)) LIKE LOWER(%s)` with escaped wildcards), `starts_with`,
  `ends_with`, `gt`, `gte`, `lt`, `lte`, `between` (two values), `is_null`, `is_not_null`.
  Values are strings from the form; obvious types are coerced for numeric/date/boolean
  columns. Unknown tables, columns, operators and values raise `SqlError` with 400.
- **D9. Limits are clampable, never trusted from the client.** B defaults to limit 100,
  clamps to `1..500`, accepts offset ≥ 0, and orders by an explicit selected column or the
  base table's PK ascending so pages are stable. A always runs with the 500 cap.
- **D10. History and examples are cheap.** A's “Recent queries” lives in browser
  `localStorage` (last 10, no migration, no server write). “Saved queries” are curated
  read-only examples defined in `SqlExamples` (for example “Series by year range”, “Stamps
  without prices”, “Series without country”), translated labels passed by the server.
- **D11. B hands off to A through sessionStorage.** “Open in SQL console” writes the display
  SQL to `sessionStorage["datadesk.sql.pending"]` and navigates to `/datadesk/sql/`; A reads
  and clears it on load. No large SQL in the URL.
- **D12. Both pages are reachable from the dashboard.** Two doors are added to
  `dd-dash-doors`: **SQL console** and **Data explorer**, with EN/ES catalogue keys. No
  changes to existing DataDesk screens or endpoints.
- **D13. No new dependency and no migration.** `sqlparse` is already present through Django;
  no model changes; no writes, so the audit trail/activity screen are untouched.

## 4. Backend design

### Files

| File | Contents |
|---|---|
| `datadesk/sql_policy.py` | `SqlPolicy`: hidden tables, row/timeout/limit caps, join cap, operator map, allowed groups, `allows_table()`, `hidden_reference()`. |
| `datadesk/sql_schema.py` | `SqlSchema`, `SchemaTable`, `SchemaColumn`, `SchemaRelation`: load/introspect, validate table/column/relation, `as_dict()`, group ordering. |
| `datadesk/sql_guard.py` | `SqlError(WriteError)`, `SqlStatement`, `SqlGuard`: single-statement check, keyword allowlist, `SELECT INTO`/secret-table checks, explain wrapping. |
| `datadesk/sql_runner.py` | `SqlRunner`, `SqlResult`, `SqlValues`: read-only transaction, timeout, row cap/truncation, value formatting, duration, DB error translation. |
| `datadesk/sql_builder.py` | `QueryBuilder`, `QuerySpec`/`QueryJoin`/`QueryFilter`/`QueryOrder`: validation, SQL + params + display SQL, warnings, identifier quoting. |
| `datadesk/sql_examples.py` | `SqlExamples`: curated queries with translated labels. |
| `datadesk/views/sql.py` | `SqlConsoleView` (page), `SqlQueryJsonView` (POST query/explain). |
| `datadesk/views/explorer.py` | `ExplorerView` (page), `ExplorerQueryJsonView` (POST structured query). |
| `datadesk/urls.py` | `sql/`, `sql/query`, `explorer/`, `explorer/query` named routes. |
| `datadesk/templates/datadesk/sql_console.html` | A page and layout containers. |
| `datadesk/templates/datadesk/explorer.html` | B page and layout containers. |
| `datadesk/templates/datadesk/partials/sql_schema.html` | Shared render of the schema sidebar (groups, tables, fields, FK markers). |
| `datadesk/static/datadesk/sql_common.js` | Shared result table render, CSV export, copy, value display, words helper. |
| `datadesk/static/datadesk/sql_console.js` | A interactions: schema filter/insert, editor, run/explain/clear, results, history, examples, pending handoff. |
| `datadesk/static/datadesk/explorer.js` | B interactions: base table, joins, filters, columns, distinct, order/limit/offset, SQL preview, results, open-in-console. |
| `datadesk/static/datadesk/datadesk.css` | New `.dd-sql-*` / `.dd-explorer-*` rules using existing tokens; no new palette. |

### Contracts

`POST /datadesk/sql/query` — body `{"sql": "...", "explain": false}`. Success:

```json
{
  "success": true,
  "message": "Query ran.",
  "errors": {},
  "data": {
    "columns": ["id", "name", "date", "year"],
    "rows": [["529", "Uniformes militares", "1975-07-17", "1975"]],
    "row_count": 1,
    "truncated": false,
    "duration_ms": 12,
    "statement": "SELECT",
    "explain": false
  }
}
```

Refused request: `success: false`, readable `message`, `errors` (for example
`{"sql": ["Only SELECT, WITH and EXPLAIN are allowed."]}`) and 400; DB errors from the runner
are also 400 with the database message (no traceback). `GET` is 405.

`POST /datadesk/explorer/query` — body:

```json
{
  "base_table": "issues_api_issue",
  "joins": [{"table": "years_api_year", "from_table": "issues_api_issue",
             "from_column": "year_id", "to_column": "id", "type": "inner"}],
  "columns": [{"table": "issues_api_issue", "column": "id"}],
  "filters": [{"table": "years_api_year", "column": "year",
               "operator": "between", "from": "1975", "to": "1977"}],
  "order_by": [{"table": "issues_api_issue", "column": "date", "direction": "desc"}],
  "distinct": false,
  "limit": 100,
  "offset": 0
}
```

Response wraps the same `data` as A plus `"sql"` (display SQL) and `"warnings"` (for example
`["fanout"]`), `"limit"`, `"offset"`, `"distinct"`. Both pages render the schema sidebar from
`SqlSchema.load()` and embed the schema JSON with `json_script` for JS; translated words are
also embedded with `json_script` so the scripts contain no interface text.

### Tests (backend)

- `test_sql_schema.py`: real table names and columns; FK/relation metadata
  (`issues_api_issue.year_id → years_api_year.id`); through table
  `stamps_api_stamp_colors`; hidden tables excluded; groups/order; unknown table/column raises.
- `test_sql_guard.py`: allows `SELECT`, `WITH … SELECT`, `EXPLAIN`; rejects empty, two
  statements, `INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE/COPY/SET/GRANT`, `SELECT INTO`,
  hidden table references and comments-only input; string literal containing a hidden name
  passes.
- `test_sql_runner.py`: SELECT columns/rows; value formatting for None/date/Decimal/UUID/JSON;
  row cap returns 500 and `truncated: true`; DB errors become `SqlError`; explain returns a
  plan; read-only transaction prevents a write (SQLite `PRAGMA query_only`), and the
  PostgreSQL setup is asserted for vendor `postgresql` (SET TRANSACTION READ ONLY +
  statement_timeout). SQLite timeout is not relied on; the production check verifies it.
- `test_sql_console.py`: page renders schema names, editor, script and endpoint URLs; staff
  gate (anonymous 302, JSON 401, non-staff 403); query endpoint returns envelope/data; invalid
  SQL 400; explain flag; GET 405; Spanish page; examples and asset version present.
- `test_sql_builder.py`: join by FK in both directions; year-range example generates the
  expected SQL/params and display SQL; `between`/comparison/contains/null operators; columns
  default and explicit; distinct; order/offset/limit clamp; fan-out warning; unknown
  table/column/relation, duplicate join, >4 joins and bad operator are 400.
- `test_explorer.py`: page renders schema, script and endpoint; structured request returns
  generated SQL + rows against real test data (years 1975–1977); fan-out warning; staff gate;
  Spanish page; “open in console” URL/sessionStorage contract documented in the template
  script test.
- Existing `test_layout.py` runs `node --check` on the new scripts; `test_i18n.py` proves the
  scripts hold no prose and both catalogues are complete/compiled; dashboard door test.

## 5. Frontend design

- **A `/datadesk/sql/`**: topbar crumb `SQL console`; `.dd-sql-page` grid with a 340 px
  schema sidebar and the main column. Sidebar: filter input, expandable tables with field
  name/type/FK arrow; clicking a field inserts it into the editor, clicking a FK inserts its
  JOIN snippet. Main: read-only badge + `500 rows max · 10 s timeout`, editor (textarea +
  synced line numbers, monospace), Run query (Ctrl/Cmd+Enter), Explain, Clear, saved-query
  buttons; results card with columns/rows, meta, Copy and Export CSV; history strip from
  localStorage. Loading disables Run/Explain and says “Running…” via server-provided words;
  errors show in an alert above results. No JS prose.
- **B `/datadesk/explorer/`**: same topbar/schema sidebar, main `Table explorer`: base title
  + row count badge (count is not queried; displays Read-only), tabs visually Browse/Structure/
  Relations, join bar with joined-table chips and “+ Add related table”, filter rows with
  table.column select, operator, values (`From`/`To` for between), remove; columns chips with
  add/remove; fan-out warning and Distinct checkbox; order/limit/offset controls; generated
  SQL preview with Copy; results with CSV; structure card listing base table columns and
  clickable relations with `joined`/`1 → many` badges. “Open in SQL console” stores pending
  SQL and navigates to A.
- **Handoff**: A reads `sessionStorage["datadesk.sql.pending"]` on mount, puts it in the
  editor, removes the key and focuses Run; no query executes automatically.
- **I18n/style**: all new labels/translations live in templates/Python messages and both
  `en`/`es` `.po` catalogues; after editing `.po`, run
  `python manage.py datadesk_make_messages` to rebuild `.mo`. New CSS classes reuse
  `--dd-*` tokens and existing button/input/label classes; no display-size/new palette.
- **Accessibility**: buttons are real `<button>`s, inputs have labels, results table has
  `<thead>`/`scope`, keyboard shortcut documented, focus ring inherited from DataDesk.

## 6. Steps

| # | Step | Depends on | Size | What it leaves working |
|---|---|---|---|---|
| S0 | Mockup review and policy alignment (schema list without hidden user/session tables) | — | S | The drawing matches D3 before code; mockup stays in `mockups/` until close-out |
| S1 | `SqlPolicy` + `SqlSchema` schema metadata and tests | S0 | M | Server can list real allowed tables, columns and relations |
| S2 | `SqlGuard` + `SqlRunner` read-only execution, limits, formatting, tests | S1 | M | Safe SELECT execution with 500-row cap and timeout/read-only transaction |
| S3 | SQL console A: views, URLs, template, partial, JS, CSS, examples, tests | S2 | M | `/datadesk/sql/` runs relevant joins, Explain, results, Copy/CSV, history |
| S4 | `QueryBuilder` + `SqlSpec` validation, join/operator/fan-out tests | S1 | M | Structured join query produces safe SQL and params |
| S5 | Data explorer B: views, URLs, template, JS, CSS, handoff, tests | S4, S3 | M | `/datadesk/explorer/` builds and runs joins, opens generated SQL in A |
| S6 | Dashboard doors, EN/ES catalogues, layout/i18n tests, browser pass, close-out | S3, S5 | S | Both tools reachable and translated; suites green; mockup removed and plan archived |

### S0 — Mockup/policy alignment
Keep `memory-bank/mockups/datadesk-sql-alternatives.html` as the design reference. Update its
schema sidebar to match D3 (remove `auth_user`; keep the real catalogue/collections/DataDesk
tables); no production code yet.

### S1 — Schema and policy
Add `sql_policy.py`, `sql_schema.py`. Build groups and table entries from models + real
`table_names`, add through tables and relations both ways, filter hidden tables, validate
identifier access, serialize `as_dict()` for templates/JS. Update/verify exact column names
against the current models. Tests in `test_sql_schema.py`.

### S2 — Guard and runner
Add `sql_guard.py`, `sql_runner.py`. Implement single-statement parsing with sqlparse,
allowlist, hidden-name check, explain wrapping, read-only transaction setup for PostgreSQL and
SQLite, row cap sentinel, JSON-safe value formatter, duration and friendly errors. Tests in
`test_sql_guard.py` and `test_sql_runner.py`.

### S3 — SQL console A
Add `views/sql.py`, `partials/sql_schema.html`, `sql_console.html`, `sql_common.js`,
`sql_console.js`, CSS section, URLs, `SqlExamples`. Render schema server-side and embed JSON;
wire editor, schema clicks, Run/Explain/Clear, results table, CSV/copy, localStorage history,
examples, pending SQL from sessionStorage. Add `test_sql_console.py`; run node syntax check.

### S4 — Query builder
Add `sql_builder.py`. Parse the structured spec into dataclasses; validate base/joins/filters/
columns/order against schema and policy; build quoted SQL with aliases and bound params;
produce display SQL with quoted literals; compute warnings (fan-out) and clamp limit/offset.
Tests in `test_sql_builder.py` including the year-range JOIN example and the M2M-through case.

### S5 — Data explorer B
Add `views/explorer.py`, `explorer.html`, `explorer.js`. Render schema sidebar and embed
schema/words; build builder state in JS with related-table picker, join chips, filter rows
(with between), column chips, distinct checkbox, order/limit/offset, SQL preview, results and
CSV; wire “Open in SQL console” handoff. Add `test_explorer.py` and JS syntax check.

### S6 — Integration and close-out
Add dashboard doors for both pages; add EN/ES entries for every template/Python string and
compile `.po` → `.mo`; add/adjust layout/i18n/dashboard tests; run `manage.py check`,
`pytest backend/datadesk`, full backend suite, node checks; check the screens in Chromium with
real data at 1440 and 1024 (examples: year range join, Explain, copy/CSV, explorer join +
fan-out warning + handoff) in English and Spanish; verify no console errors. Delete the mockup
when the step closes, archive this plan, update `activeContext.md`, `progress.md` and
`index.md`.

## 7. Acceptance of the plan as a whole

- [ ] `/datadesk/sql/` loads for staff only; schema shows real allowed tables/columns/FK
      relations; running the 1975–1977 join SELECT returns rows, Explain shows a plan, Copy and
      CSV work, history survives a reload, and the schema filter narrows fields.
- [ ] A query containing `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `COPY`,
      multiple statements, `SELECT INTO` or a hidden table is refused with a readable 400;
      `WITH … SELECT` and `EXPLAIN` work; over 500 rows returns 500 and `truncated: true`.
- [ ] In a slow-query check on PostgreSQL the statement stops at the configured timeout and
      the page returns an error without hanging; a read-only transaction cannot write.
- [ ] `/datadesk/explorer/` builds `issues_api_issue JOIN years_api_year` from the form,
      filters `years_api_year.year BETWEEN 1975 AND 1977`, chooses columns, shows the generated
      SQL and rows, warns on a one-to-many join and offers DISTINCT, and opens the SQL in A.
- [ ] Builder requests with unknown tables/columns/relations, >4 joins, bad operators or
      out-of-range limits are refused server-side with 400.
- [ ] Both pages are translated fully (EN/ES), have no hardcoded JS prose, pass `node --check`,
      and are linked from the dashboard; `datadesk_make_messages --check`, `manage.py check`
      and the backend suite are green; no migration is added.
- [ ] Screens checked in Chromium at 1440 and 1024 with real data in both languages; no
      console errors.

## 8. Out of scope

- **Write mode C** (INSERT/UPDATE/DELETE, transaction commit/rollback, typed confirmation,
  audit entries, backups) — separate plan/permission if ever needed.
- User-defined saved queries/sharing; history is browser-local and examples are curated.
- Charts, visual relation graphs, scheduled exports, query cancellation/streaming.
- Changes to `/api/v1/` or the Flet frontend; public/non-staff access; API keys.
- Exposing `auth_user`, user collection accounts/tokens, sessions or password hashes.
- DataDesk backups/restore/vacuum (S31/S32) and the Flet admin fate.
- Mobile DataDesk (already desktop-only) and dark theme.

## 9. Risks

- **Read-only guarantee**: never rely on sqlparse alone. The PostgreSQL read-only transaction
  and statement timeout must be configured first in the atomic block; test the failure path
  with a write hidden in a CTE/EXPLAIN. SQLite tests use `PRAGMA query_only` and reset it in
  `finally` so other tests are not affected.
- **Long queries**: 10 s timeout limits damage but still occupies a worker; keep row cap and
  no `COUNT(*)`; consider a lower timeout if production feels it.
- **Schema drift**: tables come from real metadata; hidden policy must not leak password
  tables through a manually typed query; guard checks hidden names and production can later
  add a dedicated read-only DB role for defense in depth.
- **Fan-out joins**: joining child tables multiplies rows; warning + DISTINCT mitigates;
  capped rows still keep response small.
- **EXPLAIN differences**: SQLite `EXPLAIN QUERY PLAN` returns different columns than
  PostgreSQL; the results renderer treats them generically; no tests depend on plan text.
- **JS without a test runner**: keep DOM APIs (`textContent`, no `innerHTML` with data), pass
  `node --check`, and verify interactively in Chromium; server-provided words solve the i18n
  prose test.
- **Locale completeness**: new strings must be added to both `.po` files and compiled with
  `datadesk_make_messages`; `test_i18n` catches omissions.
- **Line endings/encoding** in SQL editor and CSV: use `textContent`, `Blob` with UTF-8 BOM
  optional, and server JSON-safe values.
