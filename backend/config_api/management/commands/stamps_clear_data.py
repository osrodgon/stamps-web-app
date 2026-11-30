"""Empty the catalogue's tables and reset their sequences.

Only the apps of the `stamps` group (`config_api.db_groups.AppGroups`), the same
list `stamps_db_backup` and `stamps_db_restore` work with. Django's own tables —
users, permissions, content types, sessions — are left alone, so the admin keeps
working; `stamps_db_reset` is what throws everything away.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.apps import apps
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError
from django.db import connection

from config_api.db_groups import AppGroups


class Command(BaseCommand):
    """Truncate every catalogue table, in one statement."""

    help = "Deletes all catalogue entries and resets sequences."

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

    def handle(self, *args: Any, **options: Any) -> None:
        """Ask, truncate and say what went."""
        table_names: list[str] = self.table_names()
        if not table_names:
            self.stdout.write("No tables found to clear.")
            return

        self._confirm(len(table_names), bool(options["noinput"]), bool(options["yes"]))

        truncate_query = (
            f"TRUNCATE TABLE {', '.join(table_names)} "
            "RESTART IDENTITY CASCADE;"
        )
        with connection.cursor() as cursor:
            self.stdout.write(
                self.style.WARNING(f"Truncating {len(table_names)} tables...")
            )
            cursor.execute(truncate_query)

        self.stdout.write(
            self.style.SUCCESS(
                "Cleared the catalogue and reset the sequences."
            )
        )

    # ------------------------------------------------------------------
    # What is about to go
    # ------------------------------------------------------------------

    @staticmethod
    def table_names() -> list[str]:
        """The catalogue's tables, from the same registry as the backups."""
        labels: set[str] = set(AppGroups.apps("stamps"))
        return sorted(
            model._meta.db_table
            for model in apps.get_models()
            if model._meta.app_label in labels
        )

    def _confirm(self, tables: int, noinput: bool, accepted: bool) -> None:
        """Refuse a blind wipe, and offer to keep a copy first.

        `--noinput` never stands on its own, and the interactive path asks for a
        backup before it asks whether to continue: the first answer that costs
        nothing is the one worth defaulting to yes.
        """
        if noinput:
            if not accepted:
                raise CommandError(
                    f"--noinput needs --yes: this empties {tables} tables of the "
                    "catalogue."
                )
            return

        self.stdout.write(
            self.style.WARNING(
                f"This will truncate {tables} catalogue tables (series, stamps, "
                "collections, copies, reference tables, audit) and reset their "
                "sequences. Django's own tables are kept."
            )
        )
        answer: str = input("Take a backup first? [Y/n]: ").strip().lower()
        if answer in ("", "y", "yes"):
            name = f"preclear_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            call_command("stamps_db_backup", name, mode="full")

        confirm: str = input("Continue? [y/N]: ").strip()
        if confirm.lower() != "y":
            raise CommandError("Cancelled; nothing was truncated.")
