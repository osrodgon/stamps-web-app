# User settings and profile — the two entries of the drawer that do nothing

Planned 2026-11-28. Option **A**: `Settings` is real and `Profile` is read-only. The plan is
saved here, in the repo, so it survives a devcontainer rebuild.

## 1. Why

`Perfil` and `Ajustes` are in the drawer and both are dead: `AppDrawer` accepts
`on_profile` and `on_settings`, and every page builds the drawer with `on_logout` only.
The only entry that works is `Cerrar sesión`.

Behind them there is a `config_api` that has never been used from the frontend, and a
language that is **local to the browser**: the login's switch writes
`SharedPreferences["stamps_app.language"]`, `init_language()` reads it at startup, and
`set_language()` only changes a module variable. Nothing travels to the API, so the
preference does not follow the user to another device.

## 2. What exists today (read before changing anything)

- `backend/config_api/models.py`: `Config(user FK nullable, property CharField, value
  CharField)`, **no uniqueness** on `(user, property)`.
- `backend/config_api/api/views/config_view.py` + `config_by_id_view.py`: full CRUD with
  `GET /config/` (all rows, optional `?user_id=`), `POST /config/` and `GET/PUT/DELETE
  /config/<pk>/`. The views are **not** in `USER_VIEWS`, so a user token is refused; the
  Flet app calls them with the master key and passes the user in the body, which is what
  makes the `me` endpoints worth having.
- `frontend/core/translations.py`: `current_language`, `set_language()`, `get_language()`;
  `init_language()` reads the preference from `SharedPreferences`.
- `frontend/pages/auth/login_page.py` (lines ~198-205): the only place that writes the
  language, and it only repaints its own card.
- `frontend/components/layout/app_drawer.py`: `on_profile` / `on_settings` ready and unused.
- `frontend/pages/admin/stamps_manager_page.py` and the three collection pages: the four
  places that build `AppDrawer(...)`.
- `frontend/components/table/issue_table_app.py`: `_rows_per_page` lives in memory and is
  read back from the endpoint's `pagination`; the user's choice is lost on reload.

## 3. Decisions

- **D1. Option A**: `Settings` holds the two preferences that change something (language and
  rows per page); `Profile` shows who is logged in and offers the logout that already
  exists. No toggles that do nothing (dark theme, notifications) and no "change password":
  there is no endpoint for it, and it would be a lie on screen.
- **D2. The configuration is scoped by the token.** New `GET /config/me/` and
  `PUT /config/me/<property>/`, built on `CurrentUser`, so the frontend never sends a user
  id. `/config/` stays as the master-key listing for administration; `?user_id=` keeps
  working there. This is not a leak — user tokens are already refused on those views — but
  it stops the client from having to know whose config it is writing.
- **D3. One row per `(user, property)`.** `unique_together` plus a migration (the repo does
  not version migrations; see the release note) and a dedupe that keeps the newest id
  before applying it. Without it an upsert is a guess.
- **D4. `SharedPreferences` is the cache, the API is the truth.** Reads take the preference
  first so the app boots without waiting for the network; the write goes to the API and then
  to the preference. A failed write leaves the stored value alone and says so.
- **D5. Changing the language rebuilds the view.** Translated strings are materialised when
  a control is built, so `set_language()` alone repaints nothing. After saving, the page
  re-pushes the route it is on, which rebuilds the view with the new language.
- **D6. The drawer is built by `StandardPage`**, not copied in four pages: one method that
  wires logout, profile and settings, so a new screen cannot forget them.
- **D7. The preferences have a whitelist of names** (`language`, `page_size`) validated by
  the serializer: free-text properties would become a junk drawer.

## 4. Backend contract

1. `GET /api/v1/config/me/` — the caller's rows, `[{"property": "language", "value": "es"}]`.
   403 without a token. Two queries at most.
2. `PUT /api/v1/config/me/<property>/` — body `{"value": "15"}`. Upsert over
   `(user, property)`: **201** when it created the row, **200** when it replaced it, and the
   row in `data`. 400 for a property outside the whitelist or a value that is not a string
   of 1..255 characters. 403 without a token.
3. `Config` gains `unique_together = ("user", "property")`; the migration dedupes first
   (keep the highest `id` per pair, the most recently written).

Files: `config_api/services/user_config_service.py` (the upsert and the read),
`config_api/api/views/config_me_view.py`, `config_api/api/serializers/config_me_serializer.py`,
`config_api/urls.py`, `_backend/settings.py` (`USER_VIEWS`), and
`config_api/test/test_config_me.py`.

Tests: read only mine (another user's rows do not travel), upsert creates then replaces,
201/200, whitelist and value validation, 403 without a token, one query for the read and the
pair for the write, and a duplicate row is collapsed by the migration (a data test).

## 5. Frontend design

- `frontend/services/user_settings_service.py` — `BaseService`, Flet-free, token in the
  constructor: `get_all()` and `set(property, value)`, raw `Response` and `None` on a network
  error, like every other service.
- `frontend/core/user_settings.py` — the cache: `async load(prefs)`, `get(property, default)`,
  `async save(property, value, service, prefs)`. Reads `SharedPreferences` first and asks the
  API only when the key is missing (first login on a device).
- `frontend/pages/settings/settings_page.py` — `StandardPage`, header with the path
  (`Collections › Settings`? no: `Settings` alone, as a root), language selector (es/en) and
  rows per page (15/30/50), saving immediately and rebuilding the view when the language
  changes.
- `frontend/pages/profile/profile_page.py` — `StandardPage`, read-only: name, username,
  email and role, from `SharedPreferences`, and the logout action.
- `frontend/core/urls.py` — `URLs.Frontend.profile = "/profile"` and `.settings =
  "/settings"`; `main.py` `ROUTE_HANDLERS`.
- `frontend/components/templates/standard_page.py` — a `drawer()` factory that wires the
  three handlers; the four pages use it and drop their own `AppDrawer(...)` lines.
- `issue_table_app.py` and `collection_series_page.py` read `page_size` from the cache at
  build and save it when the user changes it (fire and forget, with a log on failure).
- Locale keys (handed over, neutral labels): `settings.title`, `settings.language`,
  `settings.rows_per_page`, `settings.saved`, `settings.save_failed`, `profile.title`,
  `profile.username`, `profile.email`, `profile.role`, `profile.admin`, `profile.user`.

## 6. Steps

| # | Step | Depends on | Size | What it leaves working |
|---|---|---|---|---|
| E0 | Mockup of the two screens (`memory-bank/mockups/settings-profile.html`) | — | S | The design, drawn with the app's own controls, before any code |
| E1 | `config/me` endpoints, uniqueness and dedupe | — | M | A user's settings can be read and written by the user's own token |
| E2 | `UserSettingsService` + the preference cache | E1 | S | Language and page size survive a reload and a device change |
| E3 | `Profile` screen, drawer factory in `StandardPage` | E2 | S | The first dead entry of the menu works |
| E4 | `Settings` screen, language rebuild | E2 | M | The second dead entry works and changing the language repaints the app |
| E5 | Rows-per-page wired to the admin table and the series list | E2, E4 | S | The paginator remembers the choice |
| E6 | Close-out: keys, browser pass, docs, suites | E3–E5 | S | The menu has nothing dead left |

**E0 — mockup.** `memory-bank/mockups/settings-profile.html`, two states in one file (the
settings card and the profile card), with the house `TextField`/`Dropdown` and the tokens of
`colors.py`, plus the drawer open on the left so the entry is seen in context. Browser
checked at 1493x800, as every screen since B3b.

**E1 — the endpoints.** `ConfigMeView` (GET) and `ConfigMePropertyView` (PUT) under
`config/me/`, `UserConfigService` with `all(user)` and `set(user, property, value)`, the
whitelist in the serializer, and the migration adding `unique_together` with its dedupe.

**E2 — the service and the cache.** The service as described; `UserSettings` with
`load(prefs)`, `get`, `save`. `init_language()` keeps its behaviour but the value it reads is
the one the cache loaded, and after a successful login the cache refreshes from the API once
(the login already has the token).

**E3 — Profile.** A read-only card: the full name and the email in the header, then username
and role, and the same logout the drawer offers. No form.

**E4 — Settings.** Two controls in a card; saving writes the API then the preference; when the
language changed, `set_language()` and re-push the current route so the view is rebuilt. The
screen says `Saved` or the failure, and never pretends a write happened.

**E5 — Page size.** The value is read where the table is built; `_on_page_size_change` saves
it. Same for the collections paginator (15/30/50), so the two screens agree.

**E6 — Close-out.** Keys in both languages with the same set and none empty, a browser pass
over the two screens and a language change, `manage.py check` and `spectacular` clean, both
suites green, and the README (if the module has one) describing where the settings live.

## 7. Acceptance of the plan as a whole

- [ ] A user changes the language in `Settings` and the whole app comes back in that
      language, also after a reload and on another device (the API keeps it).
- [ ] The rows-per-page choice survives a reload and is the same when coming back to the
      screen.
- [ ] `Profile` shows the logged-in user and can sign out.
- [ ] No user token can read or write another user's configuration.
- [ ] A duplicate `(user, property)` row cannot be created again.
- [ ] The drawer has no dead entry, and every page builds it the same way.

## 8. Out of scope

- Changing the password or the email (needs endpoints in `users_api`; its own step).
- A theme switch (the app has one theme), notifications, or any preference that does not
  change a behaviour.
- DataDesk's language, which is Django i18n and unrelated to this drawer.
- Moving the settings to `DataDesk` or to a profile page of the admin app.

## 9. Risks

- **The language rebuild is the only delicate part**: re-pushing the route must not lose the
  session or loop. It is the first thing E4 tests in the browser.
- **Duplicates in `config`**: the migration dedupes before adding the constraint; on a
  deployment where migrations are generated by hand (see `release-2026.11.27.md`) this has to
  be part of the same run.
- **The master key in the browser**: the Flet app carries it, so `/config/` stays reachable
  from the client. The `me` endpoints are the ones the screens use; the listing is for
  administration and should not be called from a page.
- **Locale keys are user-managed**: the new ones are handed over as a block, never edited by
  the agent.
