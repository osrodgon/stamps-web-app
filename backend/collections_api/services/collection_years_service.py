"""The years a collection touches, with how much of each it holds (2026-12-14).

The series screen answers "is this year complete?" without asking the catalogue
once per year. A year is complete **for the collection** when it holds at least
one copy of every series of that year — not every stamp of each series: a year
that is missing series is an indicator, not a verdict on the collection.

One grouped query, whatever the number of years. Only the years the collection
touches are listed: a year with nothing in it is not "incomplete", it is simply
not being collected.
"""

from __future__ import annotations

from typing import List

from django.db.models import Count, Q

from collections_api.models import Collection
from issues_api.models import Issue


class CollectionYearsService:
    """Builds one row per year of a collection: its series and how many it holds."""

    def for_collection(self, collection: Collection) -> List[dict]:
        """Return the years the collection touches, oldest first.

        Args:
            collection: the collection, already checked to belong to the caller.

        Returns:
            One dict per year with `year`, `series` (the series the catalogue has
            that year, empty series excluded) and `owned` (how many of them the
            collection holds at least one copy of).
        """
        rows = (
            Issue.objects.filter(stamps__isnull=False, year__isnull=False)
            .values("year__year")
            .annotate(
                series=Count("id", distinct=True),
                owned=Count(
                    "id",
                    distinct=True,
                    filter=Q(stamps__collected_by__collection=collection),
                ),
            )
            .order_by("year__year")
        )
        return [
            {
                "year": row["year__year"],
                "series": row["series"],
                "owned": row["owned"],
            }
            for row in rows
            if row["owned"] > 0
        ]
