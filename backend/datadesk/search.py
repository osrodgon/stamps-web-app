"""Finding a series by its name or by the name of one of its stamps (2026-12-04).

The three search boxes of DataDesk type a name: the workbench filter, the prices
finder and the research ask. Until now only the series' own name was compared, and
with `ILIKE`, which ignores case but not accents. The frontend already answers a
stamp's name with its series (`CollectionIssuesService.__name_filtered`), so this
class is the same rule for DataDesk.

PostgreSQL is asked with its `unaccent` extension, which makes `Espana` find
`España`; SQLite has no such extension, so the tests use the plain lookup and the
production path is the vendor branch. A stamp name is a subquery (`pk__in`), not a
join: the workbench counts the stamps of a series, and a join would multiply them.
"""

from __future__ import annotations

from typing import Optional

from django.db import connection
from django.db.models import Q, QuerySet

from issues_api.models import Issue
from stamps_api.models import Stamp


class IssueSearch:
    """The condition and the lookups that match a series by name or by a stamp."""

    @staticmethod
    def suffix() -> str:
        """The `icontains` suffix that ignores accents where the database can."""
        if connection.vendor == "postgresql":
            return "__unaccent__icontains"
        return "__icontains"

    @classmethod
    def stamp_ids(cls, text: str) -> QuerySet:
        """The series ids of the stamps whose name contains the text."""
        return Stamp.objects.filter(**{f"name{cls.suffix()}": text}).values(
            "issue_id"
        )

    @classmethod
    def condition(cls, text: str) -> Q:
        """A series named like the text **or** holding a stamp that is."""
        return Q(**{f"name{cls.suffix()}": text}) | Q(pk__in=cls.stamp_ids(text))

    @classmethod
    def series_named(cls, text: str) -> QuerySet[Issue]:
        """Series whose own name contains the text."""
        return Issue.objects.filter(**{f"name{cls.suffix()}": text})

    @classmethod
    def series_with_stamp(cls, text: str) -> QuerySet[Issue]:
        """Series holding a stamp whose name contains the text, once each."""
        return Issue.objects.filter(pk__in=cls.stamp_ids(text)).distinct()

    @classmethod
    def series_for(cls, text: str) -> Optional[Issue]:
        """The series a stamp name points at, when that is unambiguous.

        Used by research, which needs one series rather than a list: a typed name
        that already names a series is left alone, and a stamp name is resolved only
        when exactly one series holds it. Two candidates are not a match — guessing
        would research the wrong series.
        """
        clean = (text or "").strip()
        if not clean or cls.series_named(clean).exists():
            return None
        matches = list(cls.series_with_stamp(clean).order_by("pk")[:2])
        return matches[0] if len(matches) == 1 else None
