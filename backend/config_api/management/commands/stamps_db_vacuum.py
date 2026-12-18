"""Compact and analyze the database.

PostgreSQL's plain ``VACUUM (ANALYZE)`` reclaims dead rows for reuse without
blocking writes. ``--full`` runs ``VACUUM (FULL, ANALYZE)``, which rewrites the
tables and returns the space to the operating system, but locks them and needs
free disk space. SQLite has a single ``VACUUM``. The statement cannot run inside
a transaction, so the command refuses when the connection is in one.
"""

from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    """Runs VACUUM (ANALYZE), or VACUUM FULL with --full."""

    help = (
        "Compacts and analyzes the database (VACUUM ANALYZE; --full rewrites "
        "tables)."
    )

    def add_arguments(self, parser) -> None:
        """Adds the --full, --noinput and --yes flags."""
        parser.add_argument(
            "--full",
            action="store_true",
            help=(
                "Rewrite every table with VACUUM FULL; locks them while it runs "
                "and needs free disk space."
            ),
        )
        parser.add_argument(
            "--noinput",
            "--no-input",
            action="store_true",
            dest="noinput",
            help="Do not ask anything; requires --yes when --full is used.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Accept the lock of VACUUM FULL without asking (with --noinput).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Confirms a full rewrite, runs VACUUM and says when it finished."""
        full = bool(options["full"])
        self._confirm(full, bool(options["noinput"]), bool(options["yes"]))
        if connection.in_atomic_block or not connection.get_autocommit():
            raise CommandError(
                "VACUUM cannot run inside a transaction; run the command "
                "outside one (autocommit on)."
            )

        label, query = self.statement(full)
        self.stdout.write(self.style.WARNING(f"Running {label}..."))
        with connection.cursor() as cursor:
            cursor.execute(query)
        self.stdout.write(self.style.SUCCESS("Database compacted and analyzed."))

    @staticmethod
    def statement(full: bool) -> tuple[str, str]:
        """Returns the human label and SQL for the connected engine."""
        vendor = connection.vendor
        if vendor == "postgresql":
            if full:
                return "VACUUM (FULL, ANALYZE)", "VACUUM (FULL, ANALYZE);"
            return "VACUUM (ANALYZE)", "VACUUM (ANALYZE);"
        if vendor == "sqlite":
            return "VACUUM", "VACUUM;"
        raise CommandError(f"VACUUM is not supported for {vendor}.")

    def _confirm(self, full: bool, noinput: bool, accepted: bool) -> None:
        """Refuses a blind full rewrite, and asks before one."""
        if not full:
            return
        if noinput:
            if not accepted:
                raise CommandError(
                    "--noinput needs --yes: VACUUM FULL locks the tables."
                )
            return
        self.stdout.write(
            self.style.WARNING(
                "VACUUM FULL rewrites every table, locks them while it runs "
                "and needs free disk space. Other sessions will wait."
            )
        )
        answer: str = input("Continue? [y/N]: ").strip().lower()
        if answer != "y":
            raise CommandError("Cancelled; nothing was compacted.")
