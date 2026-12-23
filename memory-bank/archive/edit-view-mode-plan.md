# Edit and view mode — safe browsing by default, editing on demand

Drafted 2026-12-22. Status: **ED0–ED5 done 2026-12-23; ED6 skipped by
decision 2026-12-23; ED7 done and archived 2026-12-23**. The mockup was removed
at close-out (git history keeps it). Coordinate with `user-settings-plan.md`
(drawer entries, Settings/Profile screens, and the `config_api` preference
store).

## 1. Why

The frontend is a collection manager first and an editor second. Today every
editing action is visible all the time: add/remove series, create/rename/delete
collections, add/edit/remove copies and, on the admin screen, catalogue edits.
A collector reading on a phone can open a destructive dialog by accident.

The app should open in **view mode** by default: everything readable, no editing
controls. An explicit toggle in the hamburger menu switches to **edit mode** when
the user wants to change something. The toggle and the menu around it must be
ready for the settings and menu entries that will keep being added (language,
rows per page, profile, password, future preferences).

## 2. What exists today (read before changing anything)

- `frontend/components/layout/app_drawer.py` is a custom `ft.Container` sliding
  with `offset = Offset(-1, 0)` / `Offset(0, 0)` and
  `animate_offset = Animation(DRAWER_ANIMATION_DURATION, "decelerate")`. On
  narrow viewports (< `md`) it gets a scrim and a width capped by
  `min(300, width - 56)`. **On mobile the slide is reported to have no
  animation**; ED0 investigates why before relying on this component.
- Every authenticated page builds its own `AppDrawer`:
  `collections_page.py`, `collection_series_page.py`, `collection_issue_page.py`,
  `collection_valuation_page.py` and `stamps_manager_page.py`. Only logout is
  wired on the collection pages; `on_profile`/`on_settings` are dead there.
- `memory-bank/user-settings-plan.md` (E0–E6) plans real `Settings` and
  `Profile` screens, a `StandardPage` drawer factory (D6), and the
  `config_api` preference service (`language`, `page_size`). It has not been
  implemented yet.
- `frontend/core/urls.py` has no `/settings` or `/profile` route yet.
- `frontend/components/templates/standard_page.py` holds `request_settings` and
  `request_profile` hooks that only log.
- Preferences currently live in browser `SharedPreferences` (language,
  session, remembered collection names). `BaseUI._delete_user()` removes the
  session keys on logout.

### Editing entry points to gate

| Screen | Editing controls today |
| :--- | :--- |
| Collections overview (`CollectionsPage`) | Header add (`New collection`); empty-state `New collection`; card rename/delete icons (`CollectionCard`); dialogs `CollectionForm`, `CollectionDeleteDialog`. |
| Series list (`CollectionSeriesPage`) | Header add stamps icon; empty-state `Add your first stamp`; row bin (`IssueProgressCard` / `RemoveSeriesDialog`); add dialog `AddStampsDialog`. |
| Series detail (`CollectionIssuePage`) | Remove-series bin (`RemoveSeriesDialog`); per-stamp `Add my copy`, edit, remove (`CollectionStampCard`, copy form, remove confirm). |
| Valuation screens (`CollectionValuationPage`) | None: already read-only; links to series stay usable. |
| Admin `/stamps` (`StampsManagerPage` / `IssueTableApp`) | Add issue, add stamp, edit/delete issue and stamp actions. Its fate is still pending (see `progress.md`); gate it unless removed first. |
| Dialogs | `AddStampsDialog`, `CollectionForm`, `CollectionDeleteDialog`, `RemoveSeriesDialog`, `IssueForm`, `StampForm` — only reachable from the actions above; add defensive entry guards. |

## 3. Decisions

- **D1 — Default is view mode.** The preference starts at view (`False`). It is
  persisted locally per device in `SharedPreferences` under
  `stamps_app.edit_mode` so a reload stays in the mode the user chose, and is
  reset to view on logout. Later it can move to `config_api` via the
  `UserSettings` service from the settings plan without touching screens.
- **D2 — View mode is a UI safety guard, not authorization.** The backend keeps
  enforcing ownership and permissions on every write. Handlers also check the
  mode defensively before opening a dialog or issuing a write request, so a
  hidden control cannot be triggered by a stale callback or a race.
- **D3 — View mode hides editing affordances; it does not disable them.**
  Edition buttons/bins/forms disappear from the screen; reading, navigation,
  filters, valuation links, sorting, pagination, swipe and keyboard paging keep
  working. The screen does not leave empty placeholders where actions were.
- **D4 — One preference, two places to change it.** A compact `Mode` section in
  the drawer (opened from the hamburger menu) carries the quick switch, and the
  Settings screen carries the same `Edit mode` switch in a `Mode` card with a
  short explanation. Both read/write the same state and stay in sync. The drawer stays
  open when toggling so the user can see the state and undo; closing it returns
  to the repainted screen.
- **D5 — Menus are built from sections and entries so they can grow.** The
  drawer and the Settings hub use reusable section/entry descriptors (with
  labels, optional leading icons, optional trailing state/chevron and callbacks).
  Adding a future language switch, rows-per-page choice, profile action or
  password change means adding an entry/card, not editing four pages or copying
  `AppDrawer`.
- **D6 — Repaint in place, do not rebuild the view on a mode change.** Follow
  the `apply_viewport` pattern: `StandardPage` exposes an edit-mode hook and
  each screen updates its own controls in place. New screens implement the same
  hook. This keeps filters, scroll position, open bottom state and the route
  intact (a rebuild would cause the white-frame flash the responsive work
  avoids).
- **D7 — ED0 gates the drawer work.** First investigate the missing mobile
  hamburger animation; if the fix requires replacing the custom container with a
  native Flet drawer or changing the menu component tree, do that before ED1
  builds sections on top of it.
- **D8 — Admin `/stamps` follows the same mode unless its pending removal wins.**
  DataDesk is a maintenance app and stays outside this toggle. The normal-user
  collection screens are the primary scope; the last screen step covers the Flet
  admin if it is still in the tree.
- **D9 — Reuse `user-settings-plan` where it already exists.** If E1–E2 land
  first, `EditMode` delegates storage to `UserSettings`/`config_api`. If this
  plan lands first, ED2 ships the small local adapter behind the same interface
  and the settings plan picks it up later. ED1's drawer factory is the same one
  D6 of the settings plan calls for; do not build a second one.

## 4. Menu and settings architecture

### Drawer

```
AppDrawer
├─ profile header (name + email, unchanged)
├─ MenuSection "MODE"
│  └─ MenuToggle: "Edit mode" / state + short caption
├─ MenuSection "ACCOUNT"
│  ├─ MenuItem: Profile        → /profile (when the settings plan lands)
│  └─ MenuItem: Settings       → /settings
├─ MenuSection "SESSION"
│  └─ MenuItem: Logout         (existing confirmation)
└─ logo footer
```

New components (classes, no loose functions):

- `components/layout/menu_section.py` — `MenuSection` (label in small caps,
  optional `MenuSection` spacing/divider, list of entries).
- `components/layout/menu_item.py` — `MenuItem` (leading icon, label, optional
  trailing icon/state, `on_click`, 44 px touch height on phones/tablets).
- `components/layout/menu_toggle.py` — `MenuToggle` (label, caption, current
  value, `on_change`, `ft.Switch` with 44 px row). Reused by the drawer and the
  Settings card.
- `AppDrawer` accepts an ordered list of sections/entries (or a `drawer_factory`
  supplied by `StandardPage`), keeping the profile header, scrim and logo;
  callbacks still close the drawer for navigation actions.
- `StandardPage.build_drawer(...)` (the factory from the settings plan) wires
  profile, settings, edit-mode toggle and logout once for every page. Pages drop
  their hand-built `AppDrawer(...)` calls.

### Settings hub

`frontend/pages/settings/settings_page.py` (created by the settings plan E4, or
as the minimal shell in ED1 if edit mode lands first) hosts reusable cards:

```
SettingsPage (StandardPage, route /settings)
├─ Section "MODE"
│  └─ SettingsCard: ModeToggle switch + explanation of what changes
├─ Section "PREFERENCES"  (future entries added as cards/rows)
│  ├─ Language (es/en)                 ← TODO, settings plan E4
│  └─ Rows per page                    ← TODO, settings plan E5
└─ Section "ACCOUNT"                  (future entries)
   ├─ Profile / editable profile       ← TODO
   └─ Change password / username      ← TODO
```

Components: `components/settings/settings_section.py`,
`components/settings/settings_card.py`, `components/settings/settings_row.py`.
The future language/profile/password work adds cards from the descriptor lists
without changing the page layout or the drawer.

## 5. State contract

`frontend/core/edit_mode.py`:

- `EditModeStorage`/`EditMode` class with:
  - `is_editing: bool` (in-memory truth for the running session),
  - `async load(prefs)` — reads `stamps_app.edit_mode`, default `False`,
  - `async set(enabled, prefs)` — writes the preference and updates the value,
  - `listeners` or a single `on_change` callback registered by the active page
    (or each page reads `is_editing` at build and subscribes through
    `StandardPage`).
- Load **before the first route is built** in `main.main` (alongside language),
  so the first paint already has no edit buttons in view mode; no flash of edit
  controls.
- `BaseUI._delete_user()` resets the preference to view on logout.
- `StandardPage` gets `apply_edit_mode(editing)` and an overridable
  `on_edit_mode_changed(editing)`; toggling calls the active view's hook and
  `page.update()`. Pages not yet migrated inherit a no-op until their step.
- When `user-settings-plan` E2 is available, `EditMode` delegates `load`/`set` to
  `UserSettings` and adds `edit_mode` to the serializer whitelist; the screen
  contract stays the same.

## 6. Mockups

`memory-bank/mockups/edit-view-mode.html` (+ `.png` at 1440) shows:

1. **Mobile drawer open in view mode** (390 px frame): profile header, `MODE`
   section with the `Edit mode` switch off and its caption, `ACCOUNT` section
   (Profile, Settings), `SESSION` (Logout), logo footer; scrim over a dimmed
   series screen. A second state shows the switch on.
2. **Settings screen** (desktop card layout + phone reflow): `MODE` card with
   the `Edit mode` switch and explanation, plus the section pattern reserved
   for future Preferences/Account cards.
3. **What the toggle changes**: sample series row and stamp card in view mode
   (no bin, no add/edit/remove) vs edit mode (today's actions), showing that
   reading, filters, valuation link, swipe and navigation remain in both.

The mockup follows the house controls: `LabelText` small caps for labels, the
dark header `#1e2b3c`, sky `#5898d4`, white cards with `ROW_BORDER`, radii from
`CARD_BORDER_RADIUS`, no invented boxed inputs or second button style. It is
deleted (with its PNG) when ED7 closes, by the house mockup rule.

## 7. Steps

| # | Step | Depends on | Size | What it leaves working |
|---|---|---|---|---|
| ED0 | Investigate mobile hamburger animation — **done 2026-12-22** | — | S/M | Cause found and fixed: scrim stays mounted (`opacity` + `ignore_interactions`); mobile slide animates |
| ED1 | Extensible menu shell + Settings hub skeleton — **done 2026-12-22** | ED0 (D7) | M | Drawer uses MenuSection/MenuItem/MenuToggle via `StandardPage.build_drawer`; Settings/Profile routes and section/card primitives exist; future entries fit |
| ED2 | Edit-mode state, storage and startup load — **done 2026-12-22** | — | S | `EditMode` default view, persists across reload, resets on logout, available before first paint; `StandardPage.apply_edit_mode` hook |
| ED3 | Mode toggle in drawer and Settings — **done 2026-12-22** | ED1, ED2 | S/M | Drawer toggle and Settings card switch view/edit; active page repaints in place; touch targets and i18n keys |
| ED4 | Gate collections overview and series list — **done 2026-12-23** | ED3 | M | View mode hides create/rename/delete, add stamps and remove-series actions; list stays readable; handlers guarded |
| ED5 | Gate series detail, copy cards and valuation — **done 2026-12-23** | ED3 | M | View mode hides remove-series, add/edit/remove copy; reading, filters, valuation, arrows, swipe and keyboard remain |
| ED6 | Gate admin `/stamps` and write guards — **skipped 2026-12-23** | ED3 | S/M | By decision: no admin frontend work; `/stamps` and DataDesk stay unchanged |
| ED7 | Close-out: browser pass, tests, docs, cleanup — **done 2026-12-23** | ED0–ED6 | S | Both modes verified on phone/tablet/desktop and both languages; plan archived; mockups removed |

### ED0 — Investigate the missing mobile drawer animation

Goal: reproduce and explain why opening/closing the hamburger menu has no slide
animation on mobile, and determine the cheapest reliable fix.

- Run the app/probes at 390×844 and 1440×900; capture a short frame sequence or
  screenshots around the menu tap; confirm whether desktop animates and mobile
  does not, and whether the scrim appears instantly.
- Inspect the current `AppDrawer` setup: `offset` (`-1,0` ↔ `0,0`),
  `animate_offset = Animation(300, "decelerate")` vs `animate_position`/
  `animate_size`, the wrapper `ft.Container(content=Container(width=0, clip=...))`,
  `Stack` sibling order, `_refresh()` updating both controls, and viewport
  `apply_viewport()` changing width at resize. Check whether Flet serializes the
  animation when the control is inside the responsive stack/after a route
  change/reuse.
- Compare with a throwaway probe using a native `ft.Drawer`/`NavigationDrawer`
  (if available in Flet 0.84) or a single container whose `offset` is updated
  once after mount; test both opening and closing, scrim timing, touch hit area
  and reduced-motion/browser settings. Check whether the mobile issue is caused
  by the custom `AppDrawer` or by the Flet Web renderer/platform in this setup.
- Deliverable in this plan: findings (cause, evidence, chosen approach, cost) and
  a decision: fix in ED1, or accept no animation with a documented reason and
  keep scrim feedback. Any fix is pinned by a test/probe; do not build ED1's
  sections until the drawer component shape is settled.

#### ED0 findings — 2026-12-22

- **Cause:** on phones/tablets, `_sync_scrim()` toggled `scrim.visible`
  (`False` → `True`) in the same update as the drawer's `offset`. Flet omits
  invisible controls from the rendered child list, so changing `visible` changed
  the `Stack` child order/count and recreated the drawer's element; the slide
  animation state was lost and the drawer jumped straight to `offset=(0, 0)`.
  Desktop keeps the scrim hidden (`_narrow` is false), which is why the same
  drawer animated there.
- **Evidence:** a 2000 ms timed probe showed the drawer jumping open in the
  first frame on mobile; a sibling `Container` with `offset` in the same `Stack`
  animated only when `scrim.visible` was not toggled. Keeping the scrim mounted
  and changing its `opacity`/`ignore_interactions` let the drawer slide over
  multiple frames (slow-motion probe), and the scrim fades with it.
- **Fix (in this ED0):** `AppDrawer.scrim` is always `visible=True` at creation
  with `opacity=0.0`, `ignore_interactions=True` and `animate_opacity` matching
  the drawer duration. `_sync_scrim()` now sets `opacity` (0/1) and
  `ignore_interactions` (True/False) only; it never touches `visible`.
- **Tests:** `tests/test_app_drawer.py` and `tests/test_shell_responsive.py`
  assert the mounted-scrim contract (`visible=True`, opacity and
  ignore_interactions); one test pins that opening/closing does not unmount the
  scrim. Frontend suite green after ED0.

### ED1 — Extensible menu shell and Settings hub skeleton

- Add `MenuSection`, `MenuItem`, `MenuToggle` and refactor `AppDrawer` to render
  sections/entries while keeping profile header, scrim, logo and existing
  logout/navigation callback behavior; integrate the ED0 animation decision.
- Add `StandardPage.build_drawer(...)` and migrate all pages that build an
  `AppDrawer` to it; wire `Profile` and `Settings` callbacks to routes (or
  placeholders until the settings plan lands) so no future page has to repeat
  wiring.
- Add minimal `/settings` `SettingsPage` (`StandardPage`) with section/card
  primitives (`SettingsSection`, `SettingsCard`, `SettingsRow`) and the
  `MODE` card slot; coordinate with `user-settings-plan` E3/E4 so language,
  rows-per-page and profile cards simply join it.
- Locale keys added in both `en.json` and `es.json`; tests for section
  descriptors, callbacks, drawer close behavior and touch sizes.

#### ED1 close-out — 2026-12-22

- Added `MenuSection`, `MenuItem` (44 px ListTile wrapper, closing hook) and
  `MenuToggle` (reusable switch row) in `components/layout/`.
- `AppDrawer` is section-driven (`sections=` or default Account/Session);
  `add_section()` is the extension point; the mounted-scrim animation fix from
  ED0 is preserved.
- `StandardPage.default_menu_sections()` / `build_drawer()` wire Profile,
  Settings and Logout once; all collection pages and the admin page migrated.
- Added `/settings` (`SettingsPage` with `SettingsSection`, `SettingsCard`,
  `SettingsRow` primitives and a MODE card slot) and `/profile` (`ProfilePage`
  skeleton) under a shared `AccountPage` shell, registered in `ROUTE_HANDLERS`.
- Locale keys (`menu.account`, `menu.session`, `settings.section_mode`,
  `settings.mode_placeholder`, `profile.placeholder`) added in English and
  Spanish. Tests: menu components, drawer sections, account pages, routes.
- Verified drawer sections and Settings page in Chromium at 390 and 1440 with no
  console errors. Frontend suite green.

### ED2 — Edit-mode state, storage and startup load

- `core/edit_mode.py` with default `False`, `SharedPreferences` key
  `stamps_app.edit_mode`, `load`/`set`, and reset in `BaseUI._delete_user()`.
- Load in `main.main` before the initial route so view mode is true on first
  paint; pages read synchronously. Unit tests for default, persistence, logout
  reset and storage interface (future API adapter point).
- `StandardPage.apply_edit_mode`/`on_edit_mode_changed` hook with base tests;
  no screen gating yet.

#### ED2 close-out — 2026-12-22

- Added `core/edit_mode.py`: `EditModeStorage` wraps `SharedPreferences`
  (`EDIT_MODE = "stamps_app.edit_mode"` in `settings.py`), `EditMode` holds the
  process-wide `is_editing` flag (default `False`), `load`/`set`/`reset`,
  listener subscribe/unsubscribe and a replaceable storage adapter
  (`set_storage`) for the future API settings store.
- `main.main` loads `EditMode` with the shared `SharedPreferences` before the
  initial route/view is built; `BaseUI._delete_user()` removes the key and
  resets the running session to view mode.
- `StandardPage.apply_edit_mode(editing)` calls the overridable
  `on_edit_mode_changed(editing)` hook (no-op base) and updates the page in
  place.
- Tests: `test_edit_mode.py` (default, persistence, reset, listener and storage
  adapter), logout reset in `test_base_ui.py`, startup ordering in
  `test_main.py`, base hook in `test_standard_page.py`. Frontend suite
  **1.577 passed**. No screen gating yet; ED3 adds the switches.

### ED3 — Mode toggle in drawer and Settings

- Add the `MODE` section/toggle to the drawer (label "Edit mode"/"Modo
  edición", caption "View only…"/"Editing…", default off) and the `MODE` card in
  Settings with the same `MenuToggle` switch; both use the same
  `MenuToggle`/`EditMode` state and stay in sync.
- Toggling updates `EditMode`, calls the active view's `apply_edit_mode`, keeps
  the drawer open, and emits a short status/notification (e.g. "Edit mode on")
  so the change is clear; default is still view.
- New keys for labels, captions, status and Settings explanation in both
  languages; tests for default state, toggling from both places, drawer staying
  open, persistence and page callback.

#### ED3 close-out — 2026-12-22

- `StandardPage.default_menu_sections()` now starts with a `MODE` section
  (`menu.mode`) holding the drawer `MenuToggle`; `SettingsPage` replaces the
  placeholder with a `MODE` card containing the same `MenuToggle`, the
  explanation and the reset hint. Both switches read `EditMode.is_editing` on
  build and sync through `register_mode_toggle`/`_sync_mode_toggles`.
- `MenuToggle.set_caption` updates the caption text/visibility and keeps the
  44 px height when there is no caption. The drawer caption switches between
  view-only and editing copy.
- Toggling schedules `StandardPage.set_edit_mode`: it persists via `EditMode.set`,
  updates the active view in place (`apply_edit_mode`), keeps the drawer open,
  syncs both switches and shows an `Edit mode on`/`Edit mode off` notification.
  A failed save restores the switches and shows the error notification.
- New English/Spanish keys for the mode section, label, captions, Settings
  explanation/hint and status notifications; placeholder key removed.
- Tests: `test_edit_mode_ui.py` (defaults, both switches, persistence, drawer
  staying open, sync, notification, failed save), updated drawer/settings/menu
  tests. Frontend suite **1.588 passed**. Checked in Chromium at 390 px: Settings
  switch toggles, reload keeps edit mode, drawer switch toggles without closing
  the drawer; no console errors.

### ED4 — Gate collections overview and series list

- `CollectionsPage.apply_edit_mode`: hide header add, empty-state action, and
  `CollectionCard` rename/delete icons; card click still opens the collection;
  guards in `_handle_new`, `_handle_rename`, `_handle_delete`.
- `CollectionSeriesPage.apply_edit_mode`: hide header add stamps, empty-state
  add action, row bins (`IssueProgressCard` / remove callback) and guard
  `_open_add_dialog` / `_ask_remove`; filters, sort, completion chips, years
  menu, valuation link, incremental loading, pagination and swipe/back state
  unchanged.
- Tests: default view hides every editor; edit mode shows today's controls;
  toggling repaints in place without losing filters/rows; destructive callbacks
  do nothing in view mode.

#### ED4 close-out — 2026-12-23

- `CollectionsPage`: view mode hides the header add button, the empty-state
  "New collection" action and each card's rename/delete icons; card click still
  opens the collection. `apply_edit_mode(True)` restores them on the same card
  objects. `_handle_new`, `_handle_rename` and `_handle_delete` no-op outside
  edit mode. `CollectionCard.apply_edit_mode(editing)` toggles its action icons
  without rebuilding.
- `CollectionSeriesPage`: view mode hides the header add-stamps button, the
  empty-state "Add your first stamp" action (respecting active filters) and row
  bins; filters, sort, completion chips, years menu, valuation link, pagination,
  incremental loading and row clicks stay usable. `apply_edit_mode(True)`
  restores controls in place without losing rows/filters. `_open_add_dialog`
  and `_ask_remove` are guarded. `IssueProgressCard.apply_edit_mode(editing)`
  toggles its bin without rebuilding.
- Tests: `TestEditMode` in `test_collections_page.py` and
  `test_collection_series_page.py` (defaults, toggling in place, preserved
  filters/rows, card/row opening, guards and dialogs), component mode tests in
  `test_collection_card.py` and `test_issue_progress_card.py`. Frontend suite
  **1.606 passed**. Chromium checked overview and series list at 1440 and 390 in
  view and edit mode: controls hide and return without console errors.

### ED5 — Gate series detail, copy cards and valuation

- `CollectionIssuePage.apply_edit_mode`: hide remove-series bin; hide copy
  add/edit/remove actions and close any open copy form if view mode is entered;
  guards in `_save_item`, `_add_item`, `_remove_item`, `_ask_remove_series`.
- `CollectionStampCard.apply_edit_mode`: show catalogue/read-only display with
  no action icons or "Add my copy"; in edit mode restore today's controls.
  Valuation screens stay unchanged (read-only).
- Tests: view mode hides all editors and leaves copy text/prices, swipe
  navigation, arrows, keyboard, dialogs-safe behavior; toggling restores edit
  controls in place.

#### ED5 close-out — 2026-12-23

- `CollectionIssuePage`: view mode hides the remove-series bin and guards
  `_ask_remove_series`, `_save_item`, `_add_item` and `_remove_item`.
  `apply_edit_mode(True)` restores the bin and card editors in place without
  losing rows, swipe, arrows or keyboard; `_apply_edit_mode_controls` applies
  the mode to newly rendered cards too.
- `CollectionStampCard.apply_edit_mode(editing)` shows/hides the copy's add,
  edit and remove actions and closes an open copy form when entering view mode.
  In view mode owned copies keep their values and unowned stamps keep the
  "no copy" text; handlers (`_start_edit`, `_save`, `_add`, `_confirm_remove`,
  `__remove`) also no-op defensively. Valuation screens stay unchanged
  (read-only).
- Completed together with ED4 as the overview + series list + stamp detail
  block. Tests: `TestEditMode` in `test_collection_issue_page.py` and
  `test_collection_stamp_card.py` (hidden actions, values preserved, in-place
  restore, closing open form, handler/write guards). Frontend suite **1.615
  passed**. Chromium checked detail at 1440 and 390 in view and edit mode:
  controls hide and return without console errors.

### ED6 — Gate admin `/stamps` and write guards (skipped 2026-12-23)

**Skipped by user decision (2026-12-23):** no work is done for the admin
frontend. The Flet `/stamps` screen keeps its current behaviour; DataDesk stays
outside the edit/view toggle. Collection and stamp screens already carry their
own write guards (ED4–ED5).

Original plan bullets, kept for the record:

- `StampsManagerPage` / `IssueTableApp.apply_edit_mode`: hide add-issue and
  per-row add/edit/delete actions in view mode; collection screens already
  guard their writes. If the pending decision removes `/stamps` first, record
  that in the plan log and skip the screen work.
- Add shared guard tests for every write entry point (handlers no-op in view
  mode) and verify dialogs cannot open from keyboard/programmatic paths.
- Check DataDesk is untouched.

### ED7 — Close-out

- Full browser matrix with stubs/real data: 390×844 and 1440×900 (plus 768/1024
  if edited), both languages, view/edit toggle in drawer and Settings, filters
  and scroll preserved, swipe/arrows/keyboard, admin (if kept). Verify the ED0
  animation behavior.
- Run the full frontend suite; check no dead menu entries; update
  `activeContext.md`, `progress.md`, `TODO.md` (tick the edit/view item),
  archive this plan as `archive/edit-view-mode-plan.md`, update `index.md` and
  `archive/README.md`, and delete `mockups/edit-view-mode.*`.

#### ED7 close-out — 2026-12-23

- **Browser matrix:** collections overview, series list, series detail,
  valuation and Settings loaded at **390×844, 768×1024, 1024×768 and 1440×900**
  in **English and Spanish** (40 screen/viewport/language combinations) with
  mocked data and **zero console/page errors**. Toggling edit mode from Settings
  persisted (`flutter.stamps_app.edit_mode` true after reload) in both languages
  at 390 and 1440; the drawer switch toggled in both languages, kept the drawer
  open and the outside click closed it on desktop (transparent scrim) and phone
  (dimmed scrim). Detail keyboard `[`/`]` and touch swipe produced no errors;
  valuation stayed read-only. The ED0 slow-motion probe captured a mid-slide
  frame showing the drawer partially open and the scrim fading in, confirming
  the mounted-scrim animation still works.
- **Suite:** frontend **1.621 passed** (backend untouched at 2.335).
- **No dead menu entries:** Profile and Settings route tests remain green and
  both open their shells; logout confirmation unchanged.
- **Cleanup:** plan moved to `archive/edit-view-mode-plan.md`; `index.md`,
  `archive/README.md`, `progress.md`, `activeContext.md`, `TODO.md` and
  `archive/progress-log.md` updated; `mockups/edit-view-mode.html` and
  `mockups/edit-view-mode.png` deleted. ED6 skipped by decision (admin `/stamps`
  and DataDesk untouched).

## 8. Acceptance — the plan as a whole

- [x] Fresh install/logout starts in **view mode**: no add, edit, delete, bin or
      form control on any collection screen, while reading and navigation work.
- [x] Turning **Edit mode** on from the drawer (or Settings) reveals today's
      editing controls and all existing dialogs/actions work; turning it off
      hides them again without a route rebuild or lost filters/scroll.
- [x] The toggle is in the drawer's `MODE` section and in Settings' `MODE` card,
      both reflect the same state, both are 44 px touch targets on mobile, and a
      reload keeps the chosen mode while logout resets it to view.
- [x] Write handlers are defensive in view mode; no dialog opens and no API
      write is attempted.
- [x] Menu sections/entries are data-driven; a new entry or settings card can be
      added without editing each page; future `Profile`/`Settings` entries from
      `user-settings-plan.md` fit the same shell.
- [x] ED0 has a recorded outcome for the mobile drawer animation (fixed or
      documented fallback).
- [x] Frontend suite green; both languages; mockups deleted at close-out.

## 9. Out of scope

- Server-side permission changes or treating view mode as a security boundary.
- Implementing the rest of `user-settings-plan.md` (language, rows per page,
  profile screen) or the separate TODO items for editable profile/password,
  except for the shared menu/settings shell reuse described above.
- DataDesk editing: it remains the independent catalogue maintenance UI.
- Redesigning the screens' visual language beyond hiding/showing edit controls.
- Dark theme.

## 10. Risks and mitigations

- **Drawer animation is a Flet Web/Stack quirk:** ED0 is time-boxed and may
  change the drawer primitive; do not build menu sections on a component that
  may be replaced.
- **State loaded too late:** load `EditMode` before routes and factory the
  drawer; otherwise edit buttons flash before async prefs arrive. Test the first
  paint with prefs absent (default view).
- **Scattered editing hooks:** each screen gets an explicit `apply_edit_mode`
  and defensive handler guard; the screen policy table above is the checklist.
- **Future menu growth:** use section/entry descriptors and shared components;
  never add one-off buttons inside a page's `AppDrawer` construction.
- **Admin screen fate:** ED6 stays conditional on the pending `/stamps`
  decision; collection screens are not blocked by it.
- **Existing `user-settings-plan` overlap:** reuse `StandardPage.build_drawer`
  and the Settings section/card primitives; if E1–E2/E4 land first, ED1/ED2
  extend them instead of duplicating.
