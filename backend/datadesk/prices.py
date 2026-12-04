"""Which series still owe catalogue prices, where the screen stands and where it
can start.

The catalogue is a book: the prices in it have to be typed. The entry screen
therefore reads a series at a time, in the order the workbench lists them, and
walks itself to the next one that still has a gap. This module answers the
questions the screen asks — who is pending, how many are left, which years they
span, where the open series sits, and which series match a name or a code — so the
query lives in one place and the view only builds URLs (a service never reverses:
S30c paid for that lesson).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List, Optional

from django.db.models import Count, Exists, OuterRef, Q, QuerySet

from datadesk.search import IssueSearch
from datadesk.service import Issue, issue_queryset
from stamps_api.models import Stamp

SEARCH_LIMIT = 20
"""Series a search answers: a shortlist to pick from, not the catalogue."""


@dataclass(frozen=True)
class QueueYear:
    """A year in the queue and how many series it still has.

    Attributes:
        year: The calendar year.
        series: Series of that year in the active queue.
    """

    year: int
    series: int


class PriceQueue:
    """The series still owed catalogue prices, oldest period first.

    Args:
        everything: when True the queue is every series instead of the pending
            ones, which is how a price that is already written gets corrected.
    """

    def __init__(self, everything: bool = False) -> None:
        self.everything = everything

    @staticmethod
    def incomplete() -> Q:
        """A series with a price still missing — its own, or one of its stamps'.

        The series carries two prices of its own (what the whole set is worth)
        and every stamp carries another two, so "pending" is any of them empty.
        An ``Exists`` and not a join: a series is pending once whatever the number
        of stamps it has.
        """
        stamp_gap = Q(
            Exists(
                Stamp.objects.filter(issue=OuterRef("pk")).filter(
                    Q(market_value_mnh__isnull=True)
                    | Q(market_value_used__isnull=True)
                )
            )
        )
        return (
            Q(market_value_mnh__isnull=True)
            | Q(market_value_used__isnull=True)
            | stamp_gap
        )

    def queryset(self) -> QuerySet[Issue]:
        """The queue, in the workbench's chronological order."""
        issues = issue_queryset()
        if self.everything:
            return issues
        return issues.filter(self.incomplete())

    def series_count(self) -> int:
        """How many series are in the queue."""
        return self.queryset().count()

    def stamp_count(self) -> int:
        """How many stamps of those series are missing a price."""
        return (
            Stamp.objects.filter(issue__in=self.queryset().values("pk"))
            .filter(
                Q(market_value_mnh__isnull=True) | Q(market_value_used__isnull=True)
            )
            .count()
        )

    def first(self) -> Optional[Issue]:
        """The first series of the queue, or None when it is empty."""
        return self.queryset().first()

    def first_from(self, year: int) -> Optional[Issue]:
        """The first series of that year in the queue, or the first one after it.

        A year the collector remembers is a starting point, not a filter: the
        queue keeps its order and the arrows keep walking it. The fallback to a
        later year is what a year with nothing pending gets instead of a dead end
        (the selector only lists years that have work, so it is the hand-typed
        year that lands here).
        """
        return self.queryset().filter(year__year__gte=year).first()

    def years(self) -> List[QueueYear]:
        """The years of the active queue, oldest first, with their series count.

        The count is the queue's, not the catalogue's: in the pending mode it is
        what that year still owes, and in "every series" mode it is what the year
        holds.
        """
        rows = (
            Issue.objects.filter(pk__in=self.queryset().values("pk"))
            .order_by()
            .values("year__year")
            .annotate(series=Count("pk"))
            .order_by("year__year")
        )
        return [
            QueueYear(year=row["year__year"], series=row["series"]) for row in rows
        ]

    def search(self, query: str, limit: int = SEARCH_LIMIT) -> List[Issue]:
        """Series whose name, stamp name or stamps' code contains what was typed.

        The search runs over the whole catalogue, not over the queue: a series
        already priced is exactly the one somebody wants to correct. The codes
        are the stamps' Edifil and Fesofi, which is how a series is found when its
        name is not remembered; a stamp's name is the other way in (2026-12-04).
        """
        text = query.strip()
        if not text:
            return []
        by_code = Q(
            Exists(
                Stamp.objects.filter(issue=OuterRef("pk")).filter(
                    Q(edifil_code__icontains=text) | Q(fesofi_code__icontains=text)
                )
            )
        )
        queryset = issue_queryset().filter(
            IssueSearch.condition(text) | by_code
        )
        return list(queryset[:limit])

    def position(self, issue: Issue) -> dict[str, Optional[int]]:
        """Where the series sits in the queue, and its two neighbours' ids.

        One query over the queue's ids: the screen says ``3 / 1.204`` and offers
        the arrows, and the arrows must walk the list the counter counted — the
        same reason ``neighbours_of_issue()`` exists for the workspace.

        A series outside the queue (a finished one opened on purpose) answers
        position 0 and no neighbours, so the screen says so instead of inventing
        a place for it.
        """
        ids = list(self.queryset().values_list("pk", flat=True))
        try:
            index = ids.index(issue.pk)
        except ValueError:
            return {"position": 0, "total": len(ids), "previous": None, "next": None}

        return {
            "position": index + 1,
            "total": len(ids),
            "previous": ids[index - 1] if index > 0 else None,
            "next": ids[index + 1] if index + 1 < len(ids) else None,
        }

class PriceTotals:
    """What the stamps of a series add up to, and what that means for its prices.

    A catalogue prices the stamps, not the set: the series figure is the sum of its
    parts, so the screen offers it instead of asking for it (2026-12-01). But a set
    is not always sold as the sum of its stamps, so the total is a *default* with
    three states:

    * ``computed`` — the figure follows the stamps: the series' value is their sum;
    * ``overridden`` — the editor typed a different one, and it is theirs.

    The sum itself can be **incomplete**: while one stamp is missing that price no
    total is offered at all, because a partial sum reads as a complete one, which
    is worse than a blank box. A stored value is never thrown away by that: a
    series whose stamps are incomplete keeps what it had and says so.

    The rule lives here and the browser repeats it while typing (it has to, the sum
    is live); the two agree because there is only one rule to agree on.
    """

    COMPUTED = "computed"
    OVERRIDDEN = "overridden"

    #: The two columns, in the order the screen shows them.
    COLUMNS: tuple[tuple[str, str], ...] = (
        ("mnh", "market_value_mnh"),
        ("used", "market_value_used"),
    )

    def __init__(self, stamps: List[Any], issue: Any) -> None:
        self.stamps = stamps
        self.issue = issue

    def of(self, attribute: str) -> dict[str, Any]:
        """One column: the sum, the state and how many stamps are missing."""
        values = [getattr(stamp, attribute) for stamp in self.stamps]
        missing = sum(1 for value in values if value is None)
        stored = getattr(self.issue, attribute)
        total = None if missing else sum(values, Decimal("0"))

        if stored is None or (total is not None and stored == total):
            state = self.COMPUTED
        else:
            state = self.OVERRIDDEN

        return {
            "state": state,
            "sum": None if total is None else str(total),
            "stored": None if stored is None else str(stored),
            "missing": missing,
            "value": self.__value(state, total, stored),
        }

    @staticmethod
    def __value(state: str, total: Optional[Decimal], stored: Any) -> Optional[str]:
        """What the box shows when the page opens: the sum, or what is stored."""
        if state == PriceTotals.COMPUTED:
            return None if total is None else str(total)
        return str(stored)

    def as_dict(self) -> Dict[str, dict[str, Any]]:
        """Both columns, ready for the template."""
        return {key: self.of(attribute) for key, attribute in self.COLUMNS}
