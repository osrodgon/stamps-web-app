"""Rebuild the database from the project's migrations (last-resort tool).

For a first installation, or when a database has to be thrown away and built
again before a restore. It drops every table, optionally regenerates the
project's migrations, and applies them, which leaves an empty schema — the
point where ``stamps_db_restore`` (``full``, ``stamps`` or ``system``) or
``stamps_import_csv`` can run.

Usage:
    manage.py stamps_db_reset                              # asks first
    manage.py stamps_db_reset --noinput --yes              # scripts
    manage.py stamps_db_reset --regenerate-migrations      # the four steps

A deployment does **not** need this: the application starts with
``manage.py migrate``. Regenerating the migrations is for a project that still
keeps them out of the repository; once they are committed, applying them is
the only step that should exist.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    """Drop every table, rebuild the schema and leave it empty."""

    help = "Drop every table, rebuild the migrations and apply them."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--noinput",
            "--no-input",
            action="store_true",
            dest="noinput",
            help="Do not ask anything; requires --yes.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Accept the loss of every row without asking (with --noinput).",
        )
        parser.add_argument(
            "--regenerate-migrations",
            action="store_true",
            dest="regenerate",
            help=(
                "Delete the project's migration files and write them again "
                "before applying them. Only for a project that keeps them out "
                "of the repository."
            ),
        )

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def handle(self, *args: Any, **options: Any) -> None:
        """Confirm, drop, rebuild and report what to do next."""
        name = self.database_name()
        regenerate = bool(options["regenerate"])

        if not regenerate and not self.has_migrations():
            raise CommandError(
                "This project has no migration files, so applying them would "
                "leave an empty database. Pass --regenerate-migrations to "
                "write them from the models."
            )

        self._confirm(name, bool(options["noinput"]), bool(options["yes"]))

        dropped = self._drop_tables()
        self.stdout.write(f"Dropped {dropped} table(s) from {name}.")

        if regenerate:
            deleted = self._clean_migrations()
            self.stdout.write(f"Removed {deleted} migration file(s).")
            self.stdout.write("Writing the migrations from the models ...")
            call_command("makemigrations", verbosity=1)

        self.stdout.write("Applying the migrations ...")
        call_command("migrate", interactive=False)

        self.stdout.write(
            self.style.SUCCESS(
                f"An empty schema is ready on {name}. Reload the data with "
                "stamps_db_restore (full, stamps or system); on a new server, "
                "also run stamps_setup_postgres."
            )
        )

    # ------------------------------------------------------------------
    # Confirmation
    # ------------------------------------------------------------------

    def database_name(self) -> str:
        """The database this command would wipe."""
        return str(connection.settings_dict.get("NAME") or "")

    def database_label(self) -> str:
        """Where the database lives, for the warning and the log."""
        settings_dict = connection.settings_dict
        host = settings_dict.get("HOST") or "localhost"
        vendor = connection.vendor or "unknown"
        return f'"{self.database_name()}" on {host} ({vendor})'

    def _confirm(self, name: str, noinput: bool, accepted: bool) -> None:
        """Refuse unless the caller really meant it.

        `--noinput` never stands on its own: a script that forgets `--yes`
        stops here instead of emptying production. Interactively, the database
        name has to be typed, which a stray Enter cannot match.
        """
        if noinput:
            if not accepted:
                raise CommandError(
                    "--noinput needs --yes: this deletes every row of "
                    f"{self.database_label()}."
                )
            return

        self.stdout.write(
            self.style.WARNING(
                f"This will DROP every table of {self.database_label()} and "
                "rebuild an empty schema. Every row is lost."
            )
        )
        typed = input("Type the database name to continue: ").strip()
        if typed != name:
            raise CommandError("The name does not match; nothing was deleted.")

    # ------------------------------------------------------------------
    # Drop
    # ------------------------------------------------------------------

    def _drop_tables(self) -> int:
        """Drop every table Django knows about, its sequences included.

        `DROP SCHEMA` was rejected: it would take the PostgreSQL extensions
        (`unaccent`, `pg_trgm`) with it, and those are not Django's to
        recreate on a database that only needs its tables back.
        """
        tables = connection.introspection.table_names()
        if not tables:
            return 0

        self._close_other_connections()
        quote = connection.ops.quote_name
        with transaction.atomic(), connection.cursor() as cursor:
            for table in tables:
                cursor.execute(f"DROP TABLE IF EXISTS {quote(table)} CASCADE")
        return len(tables)

    def _close_other_connections(self) -> None:
        """Make the running workers let go of the tables we are dropping.

        A `DROP TABLE` waits for every open lock, and in production four
        gunicorn workers hold one each. Terminating them is safe here: the
        database they were reading is about to be empty, and they reconnect.
        """
        if connection.vendor != "postgresql":
            return
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = current_database() "
                "AND pid <> pg_backend_pid()"
            )

    # ------------------------------------------------------------------
    # Migrations
    # ------------------------------------------------------------------

    def _clean_migrations(self) -> int:
        """Delete the migration files of the project's own apps."""
        deleted = 0
        for app_config in apps.get_app_configs():
            folder = Path(app_config.path) / "migrations"
            if not self._is_project_folder(folder):
                continue
            for path in self.migration_files(folder):
                path.unlink()
                deleted += 1
        return deleted

    @staticmethod
    def _is_project_folder(folder: Path) -> bool:
        """Only the repository's apps: a package keeps its own migrations."""
        try:
            folder.relative_to(Path(settings.BASE_DIR))
        except ValueError:
            return False
        return folder.is_dir()

    @staticmethod
    def migration_files(folder: Path) -> list[Path]:
        """The `.py` files of a `migrations` package, `__init__.py` aside."""
        files = [
            path
            for path in folder.iterdir()
            if path.is_file()
            and path.suffix == ".py"
            and path.name != "__init__.py"
        ]
        return sorted(files)

    @staticmethod
    def has_migrations() -> bool:
        """Whether any of the project's apps carries a migration file."""
        for app_config in apps.get_app_configs():
            folder = Path(app_config.path) / "migrations"
            if not Command._is_project_folder(folder):
                continue
            if Command.migration_files(folder):
                return True
        return False
