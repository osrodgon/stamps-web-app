# Agent Instructions

## ⚠️ CRITICAL: Session Start Protocol — READ BEFORE ANY OTHER ACTION
At the **very start of every session** (before any tool calls or responses), you **MUST**:
1. Read `/workspaces/stamps-web-app/memory-bank/index.md`
2. Follow the instructions in index.md for which memory-bank files to read
3. Update `activeContext.md` with your current task status when prompted

**Failure to do this will result in missing critical context and producing incorrect work.**

## Workspace
- Working directory: `/workspaces/stamps-web-app`
- Memory-bank location: `/workspaces/stamps-web-app/memory-bank/`

## Working style (agreed 2026-11-22)

- **Plan first, and announce the work before touching a file.** The user decides
  when programming starts; while a plan is being discussed, change nothing but
  the plan. Before every step, say **what** is going to be done and **how**
  (files, approach, what the step leaves working) and wait for the go-ahead when
  the user is in review mode.
- **New code follows the style that is already there**, file by file: the
  frontend's own patterns (see "Frontend conventions" in
  `memory-bank/archive/user-collections-plan.md` §5, and the components already in
  `frontend/components/`) before any personal preference.
  When a new need has no precedent, copy the closest existing component or
  service instead of inventing a second way of doing it.
- **Tests are part of the step, not a follow-up.** A step is done when the unit
  tests it needs exist or are updated (services with mocked responses, components
  where Flet allows it) and the whole suite stays green.
- **A screen step is compared with what it is meant to look like before it is called
  done.** Run the real page in the headless Chromium with the services stubbed (and with
  real data), take a screenshot and judge it. The shape of the screen (header, filter
  card, rows, paginator) is what the step is judged on, not only its data: tests cannot
  see a screen that renders nothing like it was drawn.
- **A mockup is scaffolding, and it is drawn with the app's own controls and tokens.**
  When a screen is being designed, the mockup lives in `memory-bank/mockups/` and is
  deleted when the step closes — it is not part of the memory bank's reading list, and
  the design record is the screen itself (all of them were removed on 2026-12-01; git
  history has them). `colors.py` and `components/constants.py` are the palette and the
  radii, and the shapes must be the ones Flet will render: the house `TextField` (label
  above, underline, no box), the house dropdown,
  `PrimaryButton`/`DefaultButton`/`LinkButton`. A mockup that invents boxed inputs or a
  second button style cannot be built without a rewrite.

## Language and GitHub

- **GitHub issue titles are also branch names.** Issue creation lowercases the
  title and replaces spaces with dashes, so write the title naturally in English
  (spaces are fine, no need to pre-kebab-case it) but keep it short and free of
  punctuation a branch name cannot hold (`:` `,` `!` `/` quotes). Do not add the
  issue number or the type yourself — the tooling that creates the branch adds
  both (`212-feature-stamps-manager-add-issues`).
- **Use normal capitalisation in issue titles** — capital first word, and proper
  nouns as they are written (`DataDesk authentication staff gate and login
  throttling`, not `datadesk authentication staff gate and login throttling`).
  GitHub lowercases it for the branch; the issue list keeps the readable form.
- **Always state the type along with the suggested title** — `feature` (new
  capability the user can see), `chore` (scaffolding, tooling, refactors,
  styling, dependency bumps), `fix` (bug), `doc` (documentation only), `test`
  (tests only). It is not part of the title, but it is part of the answer:
  say which one and why in one line.
- **Every GitHub operation is in English** — issue titles and descriptions,
  commit messages, PR titles and descriptions, review comments.
- **GitHub operations are not authorized.** Never create, edit, close or comment
  on issues, PRs or releases, and never push. Suggesting issue titles,
  descriptions and commit messages is allowed and expected.
- **Git is the user's.** Never run a git command that changes the repository —
  no `add`, `commit`, `branch`, `merge`, `rebase`, `reset`, `stash`, `checkout`,
  `tag` or `push`. Read-only commands (`status`, `diff`, `log`, `show`) are fine.
  When a commit is requested, reply with the **message only**; the user commits.
  When the request names a step (`commit for L1`, `commit for X0`…), first mark
  it done in `memory-bank/progress.md` (tick the item, or take it off the pending list)
  and then hand over the message.
- **Code is exclusively in English** — identifiers, comments, docstrings, log
  messages, test names, template/UI strings keys (translations themselves may be
  in any language).