# Stamps Web App

A modern, full-stack web application for managing and cataloging stamp collections: Django 6 and Django REST Framework on the API, Flet 0.84 (Flutter in the browser) on the screen and PostgreSQL underneath. It lets philatelists organize their collections, track individual stamps and keep the technical detail of every series — printing, paper, perforation, artists and printers.

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.13+ (for local development)

### Development Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd stamps-web-app
   ```

2. **Set up environment variables**
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   # Edit the .env files with your configuration
   ```

3. **Start the development environment**
   ```bash
   # The script starts db, backend and frontend in the right order
   ./stamps.sh dev start

   # Or by hand: the base file carries the database, the dev file the settings
   docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
                  -f frontend/docker-compose.yml -f frontend/docker-compose.dev.yml up
   ```

4. **Access the application**
   - Frontend: http://localhost:8080
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/stamps-backend/api/v1/swagger/

### Dev container

The dev container joins the `stamps-network` Docker network, so anything started with
`stamps.sh` is reachable by service name (`db`, `stamps-backend`, `stamps-frontend`),
never via `localhost`.

It also mounts the **host** Docker socket (the `docker-outside-of-docker` feature), so
`stamps.sh` runs unchanged from inside the container:

```bash
./stamps.sh dev start stamps-backend
./stamps.sh test run
```

Consequences worth knowing:

- Containers started that way are **siblings** on the host, not children of the dev
  container. Published ports land on the host, so `localhost:8000` works from your
  machine's browser but not from inside the dev container.
- A bind mount declared in a compose file resolves against **host** paths. Keep the
  workspace at the same absolute path on host and container (the VS Code default).
- `docker` inside the container is root on the host. Fine on a personal machine, not
  on a shared one.

### Production Deployment

```bash
# Build and start production containers
docker compose -f backend/docker-compose.prod.yml -f frontend/docker-compose.prod.yml up -d
```

The backend container runs `python manage.py migrate --noinput` before `gunicorn`, so a
release that changes the models is applied on start; the migrations are committed in the
repository and are the schema. `makemigrations` is never run in production.

**One time, on a database that was built before the migrations existed** (its tables are
there but `django_migrations` has no record of them), run `python manage.py migrate --fake`
once before the first start with this image. It records every migration as applied without
touching a table; later releases then apply only the new ones. A brand-new database needs
nothing: `migrate` creates it.

**First install on a new database** (or after deciding to throw the data away). Run
these inside the backend container, e.g.
`docker compose -f backend/docker-compose.prod.yml exec stamps-backend python manage.py …`:

```bash
# Enable the extensions the search uses (unaccent, pg_trgm)
stamps_setup_postgres

# Optional last resort: drop everything and build the schema from the migrations
stamps_db_reset

# Only where the migrations are still kept out of git: the four steps
stamps_db_reset --regenerate-migrations

# Reload the data, in any combination
stamps_db_restore <name>            # full, stamps or system
```

### DataDesk (internal DB maintenance)

DataDesk is a staff-only Django app mounted at `/datadesk/`. It is **not** part of the
public API: nothing lives under `/api/v1/`, it has no DRF exposure and it is not in the
OpenAPI schema. It is off unless `DATADESK_ENABLED=True` in `backend/.env`.

Create the account it uses — staff, not necessarily a superuser:

```bash
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py createsuperuser

# or a plain staff user
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py shell -c \
  "from django.contrib.auth.models import User; User.objects.create_user('datadesk', password='<password>', is_staff=True)"
```

Log in at http://localhost:8000/datadesk/. Failed attempts are counted per username and
IP in `backend/.cache/` (shared by the gunicorn workers): the sixth failure inside five
minutes answers 429 with `Retry-After`.

An admin who signs in to the frontend (`UserCollection.is_admin=True`) is sent to
DataDesk through a one-time SSO ticket instead of the Flet admin screen. DataDesk maps
the public admin to a Django staff user with the same username for the session and the
audit trail. Set `DATADESK_BASE_URL` in `frontend/.env` to the browser-facing DataDesk
URL — `/datadesk` works behind a proxy on the same origin; locally use
`http://localhost:8000/datadesk`. Signing out of an SSO DataDesk session redirects to
`DATADESK_FRONTEND_LOGOUT_URL` (backend env, default `/logout`), the frontend's logout
route that clears its saved session and shows its login window; locally set
`http://localhost:8080/logout`.

Set `DATADESK_TLS=1` in the deployment environment when nginx terminates TLS in front of
Django. It only turns on `Secure` cookies and `SECURE_PROXY_SSL_HEADER`; the code path is
the same locally and on the server.

Stamp pictures are read from disk, not from the database: `Stamp.image` is empty and the
files live with the frontend, one `.webp` per FESOFI code under `<year>/<code>.webp`.
`DATADESK_STAMP_IMAGES` points at that tree. In development
`backend/docker-compose.dev.yml` mounts `../frontend/assets/stamps` read-only at
`/srv/stamp-images`. In production the mount is **not** part of this repository: the
deployment has a single compose file with the three containers (db, backend and
frontend) and only it knows where the pictures live, so it mounts the folder read-only
and sets `DATADESK_STAMP_IMAGES` to that path. A path that does not exist — or does not
exist yet — is not an error: the grid falls back to `no_stamp.webp` and the "without
image" queue counts everything. The listing is cached for a minute, so dropping a new
file on the server shows up without a restart or a rebuild.

Restricting the app by IP is done at the proxy, not in Django:

```nginx
location /datadesk/ {
    allow 203.0.113.10;
    deny all;
    proxy_pass http://stamps-backend:8000;
}
```

#### The keyboard

DataDesk is meant to be driven without the mouse, and each screen says under its
grid what it understands:

| Key | Where | What it does |
| --- | --- | --- |
| `/` | workbench, lookup table | focuses the search box |
| `j` / `k` | workbench, lookup table | moves the selection down / up |
| `Enter` | workbench | opens the selected series |
| `N` | workbench | starts a new series |
| `Shift+Enter` | workspace | commits the pending changes / creates the series |
| `Ctrl+Enter` | workspace | commits the change set |
| `Ctrl+D` | new series | duplicates the row under the cursor |
| `Ctrl+Z` / `Ctrl+Shift+Z` | workspace | undo / redo |
| `Esc` | everywhere | closes a dialog, blurs a field, leaves the workspace |

#### Before a large commit

A change set of more than twenty edits offers **Back up first** in the review
panel; it runs the existing command with a timestamped name and never blocks the
commit if the dump fails. From a shell, the same thing:

```bash
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py stamps_db_backup datadesk-2026-11-19 --mode=stamps
```

The file lands in `backend/backups/` as `<name>__stamps.json` and comes back with
`stamps_db_restore`.

#### What a revert cannot undo

The activity screen undoes a whole commit in one transaction, including recreating
a deleted series and its stamps with their original ids and colours. What it
cannot give back is the `CollectionItem` rows that the cascade deleted with them:
the catalogue comes back, who owned those stamps does not. The confirmation says
so before the button is pressed.

#### Turning it off

`DATADESK_ENABLED=False` (the default) unmounts the URL pattern: `/datadesk/`
answers 404 and nothing else in the app changes. The audit trail lives in the
`datadesk_datadeskchange` table and stays where it is; keep it, it is the history
of what the maintenance did.

The interface is translated in English and Spanish. Catalogs live in
`backend/datadesk/locale/`; after editing a `.po`, rebuild the `.mo` files without
needing `gettext` installed. The compiled `.mo` files are versioned on purpose
(`.gitignore` has an exception for them): CI runs no `gettext` and the test suite
checks that they match their sources. To recompile them:

```bash
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py datadesk_make_messages

# in CI: fail when a .po changed and its .mo was not rebuilt
... python manage.py datadesk_make_messages --check
```

The frontend translations (`frontend/assets/locales/*.json`) belong to the public
app and are never touched by DataDesk.

### AI API (series research)

`POST /stamps-backend/api/v1/issues/extraction/` researches one series: it finds it in
the **Fesofi** catalogue, reads its facts from the catalogue API (codes, face value,
print run, colour, perforation), prices its stamps in **filatelia.online** and in an
allowed-site search (opening the TodoColeccion listing when the snippet has no
condition), and has the LLM write the text from those facts. The LLM is a normaliser,
never a source.

Every price travels with the page that supports it (`observations`), and the value of
a stamp is a **trimmed mean** per condition with a minimum of three prices, in euros
only. What no source supports is `null` and appears in `gaps`; `partial: true` means
the request ran out of its budget and asking again is cheap.

It needs `OPENCODE_API_KEY` and `OPENCODE_MODEL` (paid Console models: the free ones
only work from inside opencode), plus `SERPER_API_KEY` for the price search. Every
outbound call goes through one allowlist and cache (`AI_SOURCE_*`), and one request is
capped by `AI_BUDGET_SECONDS`.

The endpoint prices one series. To fill the database:

```bash
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py ai_prices_backfill --limit 10 --dry-run
```

It stores `SourceObservation` rows attached to the real stamp, deduplicated by
`raw_hash`, so running it twice does not duplicate the evidence. Module documentation:
`backend/ai_api/README.md`; the decisions and what each source answered:
`memory-bank/ai-api-plan.md` and `memory-bank/ai-sources-spike.md`.

## 📋 Project Structure

```
stamps-web-app/
├── backend/                   # Django REST API backend
│   ├── _backend/              # Django project configuration
│   ├── stamps_api/            # Master stamp catalog management
│   ├── issues_api/            # Stamp issue management
│   ├── collections_api/       # User collection management
│   ├── collection_items_api/  # Individual stamp items in collections
│   ├── config_api/            # System configuration
│   ├── users_api/             # User management and authentication
│   ├── years_api/             # Year reference data
│   ├── colors_api/            # Color reference data
│   ├── countries_api/         # Country reference data
│   ├── stamp_types_api/       # Stamp type reference data
│   ├── print_types_api/       # Print type reference data
│   ├── locations_api/         # Storage location management
│   ├── condition_types_api/   # Condition type reference data
│   ├── ai_api/                # AI series research (catalogue + prices)
│   ├── artists_api/           # Artists references (engravers)
│   ├── printers_api/          # Printers references (publishers)
│   ├── paper_types_api/       # Paper type reference data
│   ├── health_api/            # System health checks
│   ├── datadesk/              # Staff-only DB maintenance UI (HTMX + Tabulator)
│   ├── common/                # Shared utilities and middleware
│   ├── resources/             # Static resources and data files
│   └── manage.py              # Django management script
├── frontend/                  # Flet frontend application
│   ├── main.py                # Application entry point
│   ├── pages/                 # Page components
│   ├── components/            # Reusable UI components
│   ├── services/              # API service layer
│   ├── assets/                # Static assets (images, styles)
│   ├── core/                  # Core utilities and configuration
│   └── settings.py            # Application settings
├── logs/                      # Application logs
└── README.md                  # This file
```

## 🏗️ Architecture

### Backend (Django 6 + Django REST Framework)

The backend is Django **6.0** with DRF **3.16** on PostgreSQL. Key features:

- **RESTful API design** with comprehensive documentation
- **Authentication and authorization** using JWT tokens and API keys
- **Database management** with PostgreSQL support
- **Reference data management** for stamps, issues, colors, countries, etc.
- **Collection management** for user-specific stamp collections
- **Health monitoring** endpoints for system status

### Frontend (Flet)

The frontend is a **Flet 0.84** application: the screens are Python controls rendered by
Flutter in the browser (`flet-web`), so the whole stack is one language and there is no
separate JavaScript build.

- **Layers**: `pages/` compose `components/`, and both reach the API through `services/`,
  which are Flet-free and hand back the raw `requests.Response`
- **Session**: the JWT and the user profile live in `SharedPreferences`; the UI language
  comes from `frontend/assets/locales/en.json` and `es.json`
- **Screens**: login and sign-up, the admin catalogue (series, stamps and copies), and the
  normal user's collections — the overview, one collection's series and one series' stamps
- **Keyboard**: `[` and `]` walk the series list and the series detail, as DataDesk does
- **Images**: stamp pictures are served from `frontend/assets/stamps/<year>/<code>.webp`

## 📊 Data Model

The application manages several key entities:

### Core Entities

- **Issues** (`issues_api`): a series — name, date, printing details, print run, description
- **Stamps** (`stamps_api`): the stamps of a series — face value, colours, Edifil and Fesofi
  codes, description
- **Collections** (`collections_api`): a user's collections
- **Collection Items** (`collection_items_api`): one user's copy of one stamp — condition,
  location, quantity, price paid, acquisition date, note

The catalogue never shows a made-up price: what the AI API finds is stored as
`ai_api.SourceObservation` — the price, the page that carries it and the condition — and a
stamp's estimate is derived from those observations, not written into the catalogue.

### Users and maintenance

- **Users** (`users_api`): the application's users (`UserCollection`) and their API tokens
- **Config** (`config_api`): per-user settings, a `property` / `value` pair
- **Audit** (`datadesk`): one `DataDeskChange` row per object a change set touched, with
  what it had before and after

### Reference Data

- **Years**: Year reference for issues
- **Countries**: Country reference for issues
- **Colors**: Color reference for stamps
- **Stamp Types**: Type classification for stamps
- **Print Types**: Printing method reference
- **Artists**: Artists (engravers) reference
- **Printers**: Printers (publishers) reference
- **Paper Types**: Paper type reference for stamps
- **Locations**: Storage location reference
- **Condition Types**: Condition reference for collection items

## 🔧 Configuration

### Environment Variables

#### Backend
```bash
# Database
POSTGRES_DB=stamps_db
POSTGRES_USER=stamps_user
POSTGRES_PASSWORD=your_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Django
SECRET_KEY=your_secret_key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://localhost:8000

# API
X_API_MASTER_KEY=your_master_api_key

# opencode, the only LLM provider (Console inference API)
OPENCODE_API_KEY=your_opencode_api_key
OPENCODE_MODEL=your_opencode_model
# OPENCODE_BASE_URL=https://opencode.ai/inference/openai/v1
# OPENCODE_TIMEOUT=120
# OPENCODE_MAX_TOKENS=8192
LLM_BATCH_SIZE=6

# Price search (Serper) and the outbound allowlist of the AI API
SERPER_API_KEY=your_serper_api_key
SERPER_URL=your_serper_url
# AI_SOURCE_ALLOWED_HOSTS=catalogodesellos.fesofi.es,todocoleccion.net,www.todocoleccion.net
# AI_SOURCE_TIMEOUT=20
# AI_SOURCE_CACHE_TTL=3600
# AI_PRICE_STAMPS=5
# AI_BUDGET_SECONDS=25
# AI_BUDGET_PER_CALL=8

# DataDesk (staff-only DB maintenance UI)
DATADESK_ENABLED=False
DATADESK_TLS=0
# DATADESK_STAMP_IMAGES=/srv/stamp-images
# DATADESK_FRONTEND_LOGOUT_URL=http://localhost:8080/logout
```

#### Frontend
```bash
# Application
LOG_LEVEL=DEBUG
DEFAULT_LANGUAGE=es
DEFAULT_TIMEZONE=UTC

# Backend connection
BACKEND_HOST=localhost
BACKEND_PORT=8000
API_MASTER_KEY=your_master_api_key   # must match the backend's X_API_MASTER_KEY
# Browser-facing DataDesk URL (same-origin path or full URL)
DATADESK_BASE_URL=http://localhost:8000/datadesk

# Development only: enter with these credentials instead of the login form
MOCK_LOGIN_ENABLED=false
MOCK_LOGIN_USER=
MOCK_LOGIN_PASSWORD=
```

## 🧪 Testing

### Backend Tests
```bash
# Run backend tests
cd backend
python -m pytest

# Run with coverage
python -m pytest --cov=.
```

### Frontend Tests
```bash
# Run frontend tests
cd frontend
python -m pytest

# Run with coverage
python -m pytest --cov=.
```

## Testing everything
```bash
# From the repository root: backend and frontend (pytest.ini sets both paths)
python -m pytest

# With coverage
python -m pytest --cov=.

# The migrations must match the models; CI runs this before the suite
cd backend && python manage.py makemigrations --check --dry-run
```

The backend suite runs on SQLite (`RUNNING_TESTS=True`), so it needs no database; the
frontend suite is `pytest-asyncio` with Flet and the API mocked. `./stamps.sh test run`
runs both inside the test containers, which is what CI mirrors.

## 📚 API Documentation

The API is documented using Swagger/OpenAPI. Access the documentation at (the application must be deployed in your local environment):

- **Development**: http://localhost:8000/stamps-backend/api/v1/swagger/

### Key Endpoints

- **Authentication**: `/stamps-backend/api/v1/login/` - User login
- **Issues**: `/stamps-backend/api/v1/issues/` - Manage stamp issues
- **Stamps**: `/stamps-backend/api/v1/stamps/` - Manage individual stamps
- **Collections**: `/stamps-backend/api/v1/collections/` - Manage user collections
- **Collection Items**: `/stamps-backend/api/v1/collection_items/` - Manage collection items

## 🚀 Deployment

### Docker Compose

The project includes Docker Compose configurations for different environments:

- **Base**: `docker-compose.yml` — the database and the shared network, included by the
  others
- **Development**: `docker-compose.dev.yml` — hot reload, stamp pictures mounted read-only
- **Production**: `docker-compose.prod.yml` — gunicorn, `migrate` on start
- **Testing**: `docker-compose.test.yml` — runs the suites and exits

There is one of each inside `backend/` and `frontend/`; `stamps.sh` combines them.

### Production Considerations

1. **Security**: strong secrets, `DEBUG=False` and a real `X_API_MASTER_KEY`
2. **Database**: a PostgreSQL instance; `migrate` runs on start (see above)
3. **Static files**: whitenoise serves Django's collected static from the image, so
   `collectstatic` only has to run at build time (the production Dockerfile does it)
4. **SSL/TLS**: terminate TLS at the proxy and set `DATADESK_TLS=1` for DataDesk
5. **Monitoring**: `health_api` answers on `/stamps-backend/api/v1/health/`

## 🧰 Management commands

Every project command lives in an app's `management/commands/` folder and runs with
`python manage.py <command>`. Inside a container:

```bash
docker compose -f backend/docker-compose.yml -f backend/docker-compose.dev.yml \
  exec stamps-backend python manage.py <command>
```

| Command | App | What it does |
| :--- | :--- | :--- |
| `stamps_setup_postgres` | `config_api` | Enables the `unaccent` and `pg_trgm` extensions. Run it once per database. |
| `stamps_db_reset` | `config_api` | **Destructive.** Drops every table, applies the migrations and leaves an empty schema, ready for a restore. `--regenerate-migrations` deletes and rewrites the project's migrations first. Asks the database name; `--noinput` needs `--yes`. |
| `stamps_db_backup [name] [--mode=…]` | `config_api` | Writes `backups/<name>__<mode>.json` with `dumpdata`. `stamps` by default, `system` for Django's own tables, `full` for both. |
| `stamps_db_restore [name]` | `config_api` | Loads a backup from `backups/` with `loaddata`: merges by primary key, does not wipe. Takes a safety dump first, repairs the content types and runs `migrate` after. |
| `stamps_clear_data` | `config_api` | **Destructive.** Truncates the catalogue's tables (the `stamps` group, audit included) and resets their sequences. Offers a backup, then asks; `--noinput` needs `--yes`. |
| `stamps_import_csv --csv-file <path>` | `config_api` | Imports the catalogue from a CSV (years, series, stamps, colours). |
| `stamps_create_admin_user` | `config_api` | Interactive; creates the application's administrator in `UserCollection`. |
| `stamps_delete_superuser <username>` | `config_api` | Deletes a Django superuser by name. |
| `stamps_runclearserver` | `config_api` | Clears the `UserToken` table (invalidating every session) and starts `runserver`. Development only. |
| `ai_prices_backfill` | `ai_api` | Prices the catalogue with the configured sources and stores the evidence. |
| `ai_sources_probe` | `ai_api` | Reaches the external sources and records what they answer; the diagnostic behind `memory-bank/ai-sources-spike.md`. |
| `datadesk_make_messages` | `datadesk` | Compiles the DataDesk `.po` catalogues into `.mo`; `--check` verifies they are current. |

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built with [Django](https://www.djangoproject.com/) and [Django REST Framework](https://www.django-rest-framework.org/)
- Frontend powered by [Flet](https://flet.dev/) (Flutter in the browser)
- Database management with [PostgreSQL](https://www.postgresql.org/)

## 🔗 Links

- [Backend documentation](backend/README.md)
- [AI API module](backend/ai_api/README.md)
- [Management commands of `config_api`](backend/config_api/README.md)
- [DataDesk design and plan](memory-bank/datadesk-app-plan.md)

---

**Note**: This is a philatelic collection management application designed for stamp collectors and enthusiasts.