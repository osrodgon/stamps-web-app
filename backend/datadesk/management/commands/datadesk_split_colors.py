"""Split compound colour rows written by research.

Research used to store a source colour string such as "Azul cobalto y oro" as
one ``Color`` row instead of linking the stamp to "Azul cobalto" and "Oro".
This command lists those rows and, with ``--apply``, moves their stamps to the
individual colours, audited, and deletes the compound row. Multi-colour terms
such as ``Multicolor`` and ``Policromía`` are left untouched. Without
``--apply`` it only lists what it would do.
"""

from django.core.management.base import BaseCommand

from datadesk.lookups import ColorSplits


class Command(BaseCommand):
    """Lists and splits colour rows that join several colours in one name."""

    help = "Find colour rows that join several colours and split them."

    def add_arguments(self, parser) -> None:
        """Adds the optional ``--apply`` flag."""
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Split the rows instead of only listing them.",
        )

    def handle(self, *args, **options) -> None:
        """Reports the compound rows and splits them when ``--apply`` is given."""
        splits = ColorSplits.find()
        if not splits:
            self.stdout.write(
                self.style.SUCCESS("No compound colour rows found.")
            )
            return

        for row in splits:
            self.stdout.write(
                f"color: '{row.name}' (#{row.color_id}, {row.usage} stamps) "
                f"-> {', '.join(row.parts)}"
            )

        if not options["apply"]:
            self.stdout.write(
                self.style.WARNING(
                    f"{len(splits)} compound colour row(s) found; "
                    "run with --apply to split."
                )
            )
            return

        applied = ColorSplits.apply(splits)
        self.stdout.write(
            self.style.SUCCESS(f"Split {applied} colour row(s).")
        )
