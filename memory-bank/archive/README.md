# Memory Bank — Archive

Closed work, kept as a record. **Nothing here is needed to start a session**: `index.md` and
`progress.md` at the top of `memory-bank/` are the live documents, and they say what is pending.

| File | What it is | Why it is here |
| :--- | :--- | :--- |
| `progress-log.md` | The step-by-step log of everything built, with the numbers and the decisions taken while building it (2025-05 → 2026-12-01). | `progress.md` was 1.833 lines of finished work. The detail is worth keeping; the daily reading list is not. |
| `session-log.md` | The old `activeContext.md`: day-by-day session notes and a long list of notes/decisions. | Same reason. The standing decisions that still govern the code were lifted into `activeContext.md`. |
| `datadesk-app-plan.md` | Design of DataDesk, the internal database workbench. | Implemented (S1–S38). Design closed 2026-11-18. |
| `datadesk-implementation-plan.md` | The S1–S38 build plan, with §7 as its implementation log. | Implemented except S31, S32 and S34b, which live in `progress.md`. |
| `datadesk-perf.md` | Measurements of the workbench read layer (S9, 2026-11-18). | The numbers behind "no index was added". |
| `ai-api-plan.md` | A0–A10: replacing the model as a source with real ones. | Closed 2026-11-26. The module documents itself in `backend/ai_api/README.md`. |
| `ai-sources-spike.md` | What each supplier answered in the A0 probe (2026-11-25). | The evidence the plan was decided on. |
| `datadesk-research-plan.md` | R0–R6: the AI API inside DataDesk — research by name, by code and by range, update and create. | Closed 2026-12-01; R7 (keeping each price as an observation) dropped by decision. |
| `user-collections-plan.md` | Phases A, B and C of the normal-user collections screens. | Closed; phase C ended 2026-11-27. |
| `collection-screens-polish-plan.md` | Plan O1–O4 / L1–L5 / D1–D5 behind the v2 mockups. | Closed 2026-11-30. |
| `collection-valuation-plan.md` | V1–V6: the condition-aware value of a collection, the collapsed bar and the two paginated lists. | Closed 2026-12-03; the mockups went with it. |
| `collection-valuation-screens-plan.md` | V7–V9: splitting the valuation into a series screen and a stamp screen. | Closed 2026-12-04; the mockups went with it. |
| `stamp-transfer-plan.md` | T1–T6: moving or copying stamps between series in DataDesk, by listing the source's stamps. | Closed 2026-12-04; the mockups went with it. |
| `collection-screens-checklist.md` | The tick list used to walk that plan, screen by screen. | Closed; useful to see what was checked and when. |
| `mobile-plan.md` | M0–M11: responsive mobile/tablet support across the collection frontend, auth, 404, dialogs and touch polish. | Closed 2026-12-22; its responsive mockups were removed with it. |
| `edit-view-mode-plan.md` | ED0–ED7: view mode by default, the EditMode toggle, screen gating and drawer polish. | Closed 2026-12-23; ED6 (admin `/stamps`) skipped by decision; mockup removed. |
| `release-2026.11.27.md` / `-notes.md` | Checklist and body of the 2026-11-27 release. | The release is out; the notes are the summary of what it carried. |

## Two things that are gone for good

- **`memory-bank/mockups/`** — removed on 2026-12-01, by decision of the user: the mockups were
  scaffolding for building a screen and every screen they described is built. They are still in the
  git history (`git log -- memory-bank/mockups/`) up to that date. The responsive set added for the
  mobile plan was removed on 2026-12-22 when that plan closed, and obsolete DataDesk mockups were
  removed on 2026-12-22. From now on a mockup lives only while its screen is being built, and it is
  deleted when the step closes (the edit/view mode mockup went on 2026-12-23).
- **`ai-sources-spike.json`** — the raw HTTP evidence of the A0 probe (42 KB). The findings that
  mattered are written in `ai-sources-spike.md`; the raw bodies were never versioned.
