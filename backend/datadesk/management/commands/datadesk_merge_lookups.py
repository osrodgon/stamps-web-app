"""Merge reference rows whose names differ only by case or spacing.

Rows written before ``create_lookup`` ignored case can repeat each other
(``Negro``/``negro``, ``Sello``/``sello``). This command lists them and, with
``--apply``, merges each duplicate into the survivor with the rest of the
DataDesk writer: references move, the merge is audited and the source row is
deleted. Without ``--apply`` it only lists what it would do.
"""
from django.core.management.base import BaseCommand, CommandError

from datadesk.lookups import LookupDuplicates, merge_lookups


class Command(BaseCommand):
    """Lists and merges case-duplicate rows of the reference tables."""

    help = "Find reference rows whose names differ only by case and merge them."

    def add_arguments(self, parser) -> None:
        """Adds the optional lookup keys and the ``--apply`` flag."""
        parser.add_argument(
            "keys",
            nargs="*",
            help="Lookup keys to inspect (default: every text lookup).",
        )
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Merge the duplicates instead of only listing them.",
        )

    def handle(self, *args, **options) -> None:
        """Reports the duplicates and merges them when ``--apply`` is given."""
        try:
            duplicates = LookupDuplicates.find(options["keys"] or None)
        except KeyError as error:
            raise CommandError(f"Unknown lookup: {error.args[0]}") from error

        if not duplicates:
            self.stdout.write(
                self.style.SUCCESS("No duplicate lookup rows found.")
            )
            return

        for row in duplicates:
            self.stdout.write(
                f"{row.key}: '{row.duplicate_name}' (#{row.duplicate_id}, "
                f"{row.duplicate_usage} refs) -> '{row.survivor_name}' "
                f"(#{row.survivor_id}, {row.survivor_usage} refs)"
            )

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    f"{len(duplicates)} duplicate(s) found; run with --apply to merge."
                )
            )
            return

        for row in duplicates:
            merge_lookups(
                row.key, row.duplicate_id, row.survivor_id, "a", user=None
            )

        self.stdout.write(
            self.style.SUCCESS(f"Merged {len(duplicates)} duplicate row(s).")
        )
