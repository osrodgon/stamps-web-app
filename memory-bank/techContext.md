# Stamps Web App - Technical Context

## Architecture Overview

### Frontend Architecture (Flet)
- **Framework**: Flet 0.84.0 — Python controls rendered by Flutter in the browser; every screen is
  a `ft.View` built on `StandardPage` (header, drawer, content area, keyboard)
- **Architecture Pattern**: Pages compose components; nothing talks to the API directly, a page
  asks a service. Services are **Flet-free** (`BaseService`) and take the JWT in the constructor
- **State Management**: `ft.SharedPreferences` for what the browser keeps (token, user, language,
  remembered collection names); everything else lives in the page instance
- **Internationalization**: JSON catalogues in `assets/locales/`, read through `_()`; `en` and `es`
- **Testing**: pytest with the controls built against a **mocked `ft.Page`** — a `ft.View` cannot
  be built without one (`frontend/tests`, see `frontend-testing-patterns.md`)

### Backend Architecture (Django/DRF)
- **Framework**: Django 6.0 with Django REST Framework 3.16.1
- **Database**: PostgreSQL with Django ORM for data persistence
- **Authentication**: JWT tokens + API Key authentication for secure access
- **Documentation**: drf-spectacular for OpenAPI specification generation
- **Testing**: pytest with Django test framework for comprehensive testing

## Key Technical Decisions

### Component Architecture
- **Base Classes**: 
  - `BaseUI`: Base class for all UI components
  - `BasePage`: Base class for all pages
  - `BaseService`: Base class for all services
- **Composition over Inheritance**: Prefer composition for better flexibility and maintainability
- **Dependency Injection**: Services are injected into components for better testability

### Flet Specific Nuances
The ones that cost the most time, so they are not rediscovered:

- **A control's event names are the API.** A dropdown fires **`on_select`** (it carries the key in
  `event.data`); a text field fires `on_change`. Assigning an event the control does not have is
  silent: it sets an attribute nobody reads and the handler never runs.
- **Flet constraints are Flutter's**: a child cannot exceed its container (use `ft.Scale` to paint
  outside), `CrossAxisAlignment.BASELINE` needs a `textBaseline` Flet does not send and collapses
  the page, and `Row(wrap=True)` with an `expand` child paints Flutter's grey error box. A `Row`
  used as a child inside a wrapping row also needs `tight=True` (main-axis min), or it takes the
  full available width and every item wraps onto its own line (fixed for the detail badges in M6).
- **Rebuilding a view costs a white frame**; a page that changes series or filters should repaint
  in place (`StandardPage.show_loading`, `takes_route` / `open_route`).
- **Images are RGBA with the stamp cut out**, so they need a plate behind them (`DARK_IMG_BG` in the
  collection screens, `--dd-plate` in DataDesk): on white the perforation disappears.
- **A loose piece of UI is a component**, not a helper: `components/` is the library, and a
  component reused in three screens is still one component.
- **A fresh `TablePagination` echoes its page size when it mounts.** If the screen that hosts it
  treats that event as a choice and rebuilds itself, it builds another paginator — a fetch loop
  with the controls flashing. The paginator now ignores a value equal to its size (and a blank
  one); a screen that rebuilds its card should also paint it once the lists have answered. It
  listens to `on_select` and reads the key from `event.data`: `on_text_change` is the text input,
  not the choice, and wiring the size selector to it left it dead (fixed 2026-12-14).
- **An explicit `key` on a rebuilt control freezes it.** When a list replaces a control with a new
  object carrying the same `key`, Flet's keyed reconciliation marks the new control (and its
  subtree) `_frozen`, so mutating it in an event handler raises `Frozen control cannot be updated`
  (seen when `IssueProgressCard` hovered after a filter reset, fixed 2026-12-21). Keep
  self-mutating rows unkeyed and reuse the existing control objects when appending; a test pins
  no key on series rows.

### Django Best Practices
- **REST API Design**: Following REST conventions with proper HTTP methods and status codes
- **Serializer Patterns**: Using DRF serializers for data validation and serialization
- **Permission System**: Custom permissions for role-based access control
- **Database Design**: Proper model relationships and indexing strategies
- **Security**: CSRF protection, input validation, and secure session management

## File Organization Patterns

### Frontend Structure
```
frontend/
├── pages/           # Page-specific components and logic
├── components/      # Reusable UI components organized by category
├── services/        # API communication and business logic
├── base/           # Base classes and common utilities
├── core/           # Core functionality (translations, URLs, logging)
└── assets/         # Static assets including translations
```

### Backend Structure
```
backend/
├── {module}_api/   # Feature-specific Django apps
│   ├── models.py   # Database models
│   ├── api/        # API views, serializers, URLs
│   └── test/       # Unit and integration tests
├── common/         # Shared utilities and base classes
└── _backend/       # Django project configuration
```

## Development Environment

### Docker Configuration
- **Development**: Separate Docker Compose files for dev, prod, and test environments
- **Multi-stage Builds**: Optimized Dockerfiles for different deployment scenarios
- **Database**: PostgreSQL for production, SQLite for testing
- **Dev container = docker-outside-of-docker**: the devcontainer uses the **host**
  daemon (feature `docker-outside-of-docker`, which mounts `/var/run/docker.sock`
  as `/var/run/docker-host.sock`), so `stamps.sh` runs unchanged from inside it.
  Chosen over docker-in-docker: it shares the host image cache and the existing
  `stamps-network`, which is what `runArgs`/`initializeCommand` already rely on.
  Consequences: containers are **siblings** on the host (reach them by service
  name on `stamps-network`, never `localhost`; published ports land on the host),
  and bind mounts in compose files resolve against **host** paths. The workspace
  is mounted at a different path there (`/home/<user>/Development/stamps-web-app`
  vs `/workspaces/stamps-web-app`), so a relative bind source such as
  `../frontend/assets/stamps` does **not** exist on the host and Docker silently
  creates an **empty directory**: the stamp pictures then never appear and the
  only symptom is every thumbnail showing `no_stamp.webp`. `stamps.sh` derives
  the host path with
  `docker inspect --format '{{range .Mounts}}{{.Destination}}...'` on its own
  container and exports `STAMP_IMAGES_DIR`, which is what
  `backend/docker-compose.dev.yml` interpolates; an explicit `STAMP_IMAGES_DIR`
  overrides it. `images._scan()` warns when the folder exists but is empty.
  `devcontainer-lock.json` pins the feature digest — regenerate it on feature bumps.
  `stamps.sh`'s socket guard follows `DOCKER_HOST` (falling back to
  `/var/run/docker.sock`) and only re-execs through `sg docker` when the socket
  exists but is not writable. A nested engine is **not** installed: it cannot use
  overlayfs (the container root is already overlay), so it needs `vfs` and fails to
  pull images. If `docker` misbehaves after a rebuild, check `docker context ls` /
  `echo $DOCKER_HOST` before touching anything else.

### Testing Strategy
- **Backend**: pytest with Django test framework, fixtures for test data
- **Frontend**: pytest on the controls, with `ft.Page` mocked; no headless Flutter in CI
- **Integration**: End-to-end tests for critical user workflows
- **Coverage**: Maintaining test coverage reports for quality assurance

## Security Considerations

### Authentication Flow
- JWT tokens for user authentication
- API Key authentication for service-to-service communication
- Token, user and preferences in `ft.SharedPreferences`; the JWT is validated on load
- Proper CSRF protection implementation

### Data Security
- Environment variables for sensitive configuration
- Database permissions and access control
- Input validation and sanitization on backend
- Secure API endpoints with proper permissions

## Performance Optimization

### Frontend Optimizations
- Lazy loading of components to reduce initial bundle size
- Efficient data fetching patterns with proper caching
- Image optimization for stamp collection photos
- State management to minimize unnecessary re-renders

### Backend Optimizations
- Database indexing for frequently queried fields
- Caching strategies for static data (countries, years, etc.)
- Pagination for large collections and stamp lists
- Query optimization and bulk operations where appropriate

## Internationalization Strategy

### Translation System
- JSON files in `assets/locales/` directory
- Support for English (en) and Spanish (es)
- Using `_()` function for translation calls
- Context-aware translation keys for better maintainability

### Implementation Details
- Translation keys follow descriptive naming patterns
- Grouping related translations for better organization
- Handling pluralization and gender appropriately
- Consistent translation key structure across the application

## API Design Patterns

### REST API Standards
- Consistent URL patterns: `/api/v1/{resource}/`
- Standard HTTP status codes for different scenarios
- Comprehensive API documentation with drf-spectacular
- Proper versioning strategy for future API changes

### Error Handling
- Standardized error response format
- Meaningful error messages for debugging
- Proper logging for error tracking and monitoring
- Graceful degradation for non-critical failures

## Development Workflow

### Git Workflow
- Feature branches for new development
- Pull request workflow with code review
- Conventional commit standards for better history
- Squash commits before merging to main branch

### Code Quality
- PEP 8 compliance with Black formatter (88 character limit)
- Type hints for better code documentation
- Comprehensive test coverage requirements
- Security vulnerability scanning and monitoring

---

## Logging

`Logger` arrives through the base class, never by hand:

- `BaseUI(Logger)` → `StandardPage(ft.View, BaseUI)` → every page and every screen component;
- `BaseService(Logger)` → every service in `services/`;
- a plain `ft.Container` component that wants to log extends `BaseUI` instead of `ft.Container`.

`core/log_setup` configures the root logger; `core/severity` maps an API severity onto a Flet
colour. Third-party noise is turned down there (`httpx`/`httpcore` to WARNING), not in the callers.
