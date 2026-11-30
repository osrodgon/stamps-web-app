# Config API Documentation

Welcome to the API documentation for the Config resource. This document provides detailed information about the RESTful endpoints for managing the application's configuration settings.

The Config API provides a simple key-value store for application-wide settings, allowing for dynamic configuration without code changes.

## Resource URL

The base URL for all version 1 endpoints for this resource is:

`/stamps_server/api/v1/config/`

## Authentication

All endpoints are protected and require authentication via an API key or a password hash provided in the request headers. Please refer to the main `readme_api.md` for detailed authentication instructions.

---

## Model Description

The `Config` model represents a single configuration setting.

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | Integer | The unique identifier for the configuration entry. |
| `user` | Foreign Key | A reference to the `UserConfig` who owns this configuration entry. |
| `property` | String | The name of the configuration property (the key). This must be unique. |
| `value` | String | The value associated with the property. |

---

## API Endpoints

### `GET /config/`

Retrieves a list of all configuration key-value pairs.

*   **Summary:** List All Configuration Entries
*   **Success Response (200 OK):**
    A JSON array of configuration objects.
    ```json
    [
      {
        "id": 1,
        "user": 2,
        "property": "site_name",
        "value": "Stamps Web App"
      },
      {
        "id": 2,
        "user": 1,
        "property": "maintenance_mode",
        "value": "false"
      }
    ]
    ```
*   **Error Responses:**
    *   **403 Forbidden:** If the API key is invalid or missing.

### `POST /config/`

Creates a new configuration key-value pair.

*   **Summary:** Create a Configuration Entry
*   **Request Body:**
    A JSON object representing the new configuration entry.
    ```json
    {
      "user": 1,
      "property": "theme",
      "value": "dark"
    }
    ```
*   **Success Response (201 Created):**
    The full, newly created configuration object.
    ```json
    {
      "id": 3,
      "user": 1,
      "property": "theme",
      "value": "dark"
    }
    ```
*   **Error Responses:**
    *   **400 Bad Request:** If the request body is invalid (e.g., missing fields, or the `property` already exists).
    *   **403 Forbidden:** If the API key is invalid or missing.

### `GET /config/{id}/`

Retrieves a single, specific configuration entry by its unique ID.

*   **Summary:** Retrieve a Configuration Entry by ID
*   **URL Parameter:** `id` (integer, required) - The unique ID of the configuration entry.
*   **Success Response (200 OK):**
    The requested configuration object.
    ```json
    {
        "id": 1,
        "property": "site_name",
        "value": "Stamps Web App"
    }
    ```
*   **Error Responses:**
    *   **403 Forbidden:** If the API key is invalid or missing.
    *   **404 Not Found:** If no configuration entry with the given ID exists.

### `PUT /config/{id}/`

Updates an existing configuration entry. This method supports partial updates.

*   **Summary:** Update a Configuration Entry
*   **URL Parameter:** `id` (integer, required) - The unique ID of the configuration entry to update.
*   **Request Body:**
    A JSON object containing the fields to be updated. You can update the `property`, the `value`, or both.
    ```json
    {
      "user": 1,
      "value": "light"
    }
    ```
*   **Success Response (200 OK):**
    The full, updated configuration object.
    ```json
    {
        "id": 3,
        "user": 1,
        "property": "theme",
        "value": "light"
    }
    ```
*   **Error Responses:**
    *   **400 Bad Request:** If the request body contains invalid data (e.g., a duplicate `property` name).
    *   **403 Forbidden:** If the API key is invalid or missing.
    *   **404 Not Found:** If no configuration entry with the given ID exists.

### `DELETE /config/{id}/`

Permanently deletes a configuration entry.

*   **Summary:** Delete a Configuration Entry
*   **URL Parameter:** `id` (integer, required) - The ID of the configuration entry to delete.
*   **Success Response (200 OK):**
    A confirmation message indicating successful deletion.
    ```json
    {
        "message": "Config with id 1 has been deleted successfully."
    }
    ```
*   **Error Responses:**
    *   **403 Forbidden:** If the API key is invalid or missing.
    *   **404 Not Found:** If no configuration entry with the given ID exists.

---

## Management Commands

The `config_api` app provides several project-specific management commands to help with database maintenance, data import, and environment setup. All commands are prefixed with `stamps_` to distinguish them from standard Django commands.

### `python manage.py stamps_setup_postgres`
Enables necessary PostgreSQL extensions (`unaccent` and `pg_trgm`).

### `python manage.py stamps_db_backup [name] [--mode=stamps|system|full]`
Writes `backups/<name>__<mode>.json` with `dumpdata`. `system` is Django's own tables
(admin, auth, content types, sessions, API keys), `stamps` the project's data — audit trail
included — and `full` both; `stamps` is the default. The dump uses natural keys on both
sides (`--natural-foreign --natural-primary`), which is what makes a `system` dump loadable
in another database. Without a name it lists what is already there, asks for the
type and proposes a timestamped name. The file is written **inside the container**
(`BACKUP_DIR = BASE_DIR/backups`), so copy it out before a redeploy.

### `python manage.py stamps_db_restore [name]`
Loads a JSON fixture from `backups/`. With no name it lists them (newest first) and asks;
with a name it still asks for confirmation, because it writes over the running catalogue.
`loaddata` merges by primary key: it updates the rows the dump carries and leaves alone
those it does not, so a restore is not a wipe — `stamps_db_reset` is.

Before touching anything it takes a **safety dump** (`prerestore_<timestamp>__full`), and a
failure there stops the restore; `--no-backup` skips it. `--noinput` skips the question.

A `system` or `full` dump carries `contenttypes` **with their pks**, which depend on the
order each database created them, so loading one into another database used to fail on the
unique `(app_label, model)` (the `datadesk`/`ai_api` case). When the fixture carries them
the command clears the content types first — permissions and the admin log follow by
cascade — loads with `--ignorenonexistent` (old dumps may name fields that no longer
exist) and runs `migrate` at the end, which recreates whatever the dump did not know.

### `python manage.py stamps_db_reset`
Last resort: drops **every** table, rebuilds the schema and leaves it empty, ready for
`stamps_db_restore` (`full`, `stamps` or `system`) or `stamps_import_csv`. It asks the
database name to be typed; with `--noinput` it refuses unless `--yes` is passed.

By default it applies the migrations that live in the repository. `--regenerate-migrations`
deletes the project's migration files, writes them again with `makemigrations` and applies
them — the four steps for a project that still keeps migrations out of git. It is not part
of a deployment: the application starts with `manage.py migrate`.

### `python manage.py stamps_clear_data`
Truncates the catalogue's tables — the `stamps` group of `config_api.db_groups`, the same
list the backup and the restore use — and resets their sequences. Django's own tables
(users, permissions, sessions, keys) are kept.

It names the `datadesk` audit trail too, which is now part of a `stamps` backup as well.
Interactively it offers a backup first and then asks; with `--noinput` it refuses unless
`--yes` is passed.

### `python manage.py stamps_import_csv`
Main data ingestion command. It reads the catalog from `backend/resources/stamps.csv` and populates the database with Years, Issues, Stamps, Colors, etc.

### `python manage.py stamps_create_admin_user`
An interactive prompt to create a project-specific administrator in the `UserCollection` model.

### `python manage.py stamps_delete_superuser {username}`
Deletes a Django superuser from the system based on the provided username.

### `python manage.py stamps_runclearserver`
A convenience wrapper that clears the `UserToken` table (invalidating all active sessions) before starting the standard Django development server.