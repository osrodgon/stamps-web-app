"""Database restore management command using Django's loaddata.

A restore **merges**: `loaddata` writes the rows the dump carries and leaves
untouched those it does not. To start from an empty schema, run
`stamps_db_reset` first.

A `system` or `full` dump carries Django's content types. Their pks depend on
the order those rows were created in each database, so loading such a dump into
another database can collide on `(app_label, model)`. When the fixture carries
them, they are cleared first (permissions and the admin log follow, by cascade)
and a `migrate` at the end recreates whatever the dump did not know about.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError

from config_api.db_groups import AppGroups

BACKUP_DIR: Path = settings.BASE_DIR / "backups"


class Command(BaseCommand):
    """Restore a JSON fixture written by `stamps_db_backup`.

    Usage:
        manage.py stamps_db_restore                      # interactive
        manage.py stamps_db_restore my_backup            # asks before writing
        manage.py stamps_db_restore my_backup --noinput  # scripts

    Searches `backups/` for `{name}__{type}.json`. A safety dump of the current
    database is taken first unless `--no-backup` is passed.
    """

    help = "Restore database from a JSON fixture file."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "name",
            nargs="?",
            help="Backup name to restore (prompts if omitted)",
        )
        parser.add_argument(
            "--noinput",
            "--no-input",
            action="store_true",
            dest="noinput",
            help="Do not ask for confirmation.",
        )
        parser.add_argument(
            "--no-backup",
            action="store_true",
            dest="no_backup",
            help="Do not take a safety dump of the current database first.",
        )

    # ------------------------------------------------------------------
    # Reading the folder
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_type_from_path(fp: Path) -> str:
        """Extract backup type from filename stem."""
        parts: list[str] = fp.stem.rsplit("__", 1)
        if len(parts) == 2 and parts[1] in AppGroups.MODES:
            return parts[1]
        return "unknown"

    @staticmethod
    def _parse_name_from_path(fp: Path) -> str:
        """Extract backup name from filename stem."""
        parts: list[str] = fp.stem.rsplit("__", 1)
        if len(parts) == 2 and parts[1] in AppGroups.MODES:
            return parts[0]
        return fp.stem

    def _list_backups(self) -> list[Path]:
        """Print the backups, newest first, and return them."""
        if not BACKUP_DIR.exists():
            self.stdout.write("No backups found.")
            return []

        backups: list[Path] = sorted(
            BACKUP_DIR.glob("*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        if not backups:
            self.stdout.write("No backups found.")
            return []

        self.stdout.write(self.style.WARNING("Available backups:"))
        self.stdout.write(
            f"  {'Name':30s}  {'Type':8s}  {'Size':>10s}  {'Date':16s}"
        )
        self.stdout.write(
            f"  {'-' * 30}  {'-' * 8}  {'-' * 10}  {'-' * 16}"
        )
        for fp in backups:
            size: int = fp.stat().st_size
            mtime: str = datetime.fromtimestamp(fp.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M"
            )
            btype: str = self._parse_type_from_path(fp)
            bname: str = self._parse_name_from_path(fp)
            self.stdout.write(
                f"  {bname:30s}  {btype:8s}  {size:>10,d} B  {mtime:16s}"
            )

        return backups

    def _find_backup(self, name: str) -> Path:
        """Resolve a backup name to one file, or raise CommandError.

        Only the `{name}__{type}.json` shape matches: a loose `*{name}*` can
        pick `backup_2026` when `backup_2026_11_27` was meant, and a restore is
        not the place to guess.
        """
        exact: list[Path] = sorted(BACKUP_DIR.glob(f"{name}__*.json"))
        if not exact:
            self._list_backups()
            raise CommandError(f'No backup found matching "{name}__<type>.json".')

        if len(exact) == 1:
            return exact[0]

        self.stdout.write(self.style.WARNING("Multiple backups match:"))
        for i, fp in enumerate(exact, 1):
            self.stdout.write(f"  {i}. {fp.stem}  ({fp.stat().st_size:,d} B)")
        choice: str = input("Enter number to restore: ").strip()
        try:
            idx: int = int(choice) - 1
            if idx < 0 or idx >= len(exact):
                raise ValueError
            return exact[idx]
        except (ValueError, IndexError):
            raise CommandError("Invalid selection.")

    # ------------------------------------------------------------------
    # The fixture
    # ------------------------------------------------------------------

    @staticmethod
    def _read_fixture(filepath: Path) -> list[dict[str, Any]]:
        """The objects in the dump, or a CommandError that says why not."""
        try:
            with open(filepath, "r", encoding="utf-8") as handle:
                objects = json.load(handle)
        except OSError as error:
            raise CommandError(f"Cannot read {filepath}: {error}")
        except json.JSONDecodeError as error:
            raise CommandError(f"{filepath} is not a JSON fixture: {error}")

        if not isinstance(objects, list):
            raise CommandError(f"{filepath} is not a serialized list of objects.")
        return objects

    @staticmethod
    def carries_content_types(objects: list[dict[str, Any]]) -> bool:
        """Whether the dump ships Django's content types (and their pks)."""
        return any(
            obj.get("model") == "contenttypes.contenttype" for obj in objects
        )

    def _clear_content_types(self) -> int:
        """Delete the content types; permissions and the log follow by cascade."""
        from django.contrib.contenttypes.models import ContentType

        deleted: tuple = ContentType.objects.all().delete()
        return int(deleted[0])

    # ------------------------------------------------------------------
    # Confirmation and safety
    # ------------------------------------------------------------------

    def _database_label(self) -> str:
        """Where the rows are going, for the prompt."""
        from django.db import connection

        settings_dict = connection.settings_dict
        host = settings_dict.get("HOST") or "localhost"
        return f'"{settings_dict.get("NAME")}" on {host} ({connection.vendor})'

    def _confirm(self, filepath: Path, objects: int, noinput: bool) -> bool:
        """Ask before writing; `--noinput` takes the answer as given."""
        if noinput:
            return True

        confirm: str = input(
            f'\nThis will load {objects:,d} object(s) from "{filepath.stem}" '
            f"into {self._database_label()}.\n"
            "Rows the dump does not carry are left as they are "
            "(loaddata merges by primary key).\n"
            "Continue? [y/N]: "
        ).strip()
        return confirm.lower() == "y"

    def _safety_dump(self) -> Path:
        """Dump the database before touching it, so a mistake is reversible."""
        name: str = f"prerestore_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.stdout.write(f"Taking a safety dump ({name}, full) ...")
        try:
            call_command("stamps_db_backup", name, mode="full")
        except Exception as error:
            raise CommandError(
                f"The safety dump failed, so nothing was restored: {error}"
            )
        return BACKUP_DIR / f"{name}__full.json"

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def handle(self, *args: Any, **options: Any) -> None:
        """Resolve the dump, confirm, load it and rebuild what it lacks."""
        name: str | None = options.get("name")
        noinput: bool = bool(options.get("noinput"))

        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

        if name is None:
            backups: list[Path] = self._list_backups()
            if not backups:
                return
            self.stdout.write()
            raw: str = input("Enter backup name to restore: ").strip()
            if not raw:
                self.stdout.write("Restore cancelled.")
                return
            name = raw

        filepath: Path = self._find_backup(name)
        objects: list[dict[str, Any]] = self._read_fixture(filepath)

        if not self._confirm(filepath, len(objects), noinput):
            self.stdout.write("Restore cancelled.")
            return

        if not options.get("no_backup"):
            self._safety_dump()

        if self.carries_content_types(objects):
            removed: int = self._clear_content_types()
            self.stdout.write(
                f"Cleared the content types ({removed} rows, with the "
                "permissions and log entries that hung from them)."
            )

        self.stdout.write(f"Restoring from {filepath} ...")
        try:
            call_command(
                "loaddata", str(filepath), ignorenonexistent=True
            )
        except Exception as error:
            raise CommandError(f"Restore failed: {error}")

        self.stdout.write("Recreating the content types and permissions ...")
        call_command("migrate", interactive=False)

        self.stdout.write(
            self.style.SUCCESS(f"Restore complete: {filepath.name}")
        )
