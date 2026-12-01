"""The series of one collection, paginated (plan step B1).

The second screen needs the series a collection holds, with three figures per row:
how many stamps the series has, how many the user owns and what that is worth. The
endpoint mirrors `/issues/` — same parameters, same defaults, same pagination
block — but filtered to the series where the user holds something.

The cost is the point: two queries, the `count()` and one annotated page, whatever the
page size. The collection's figures travel as subqueries so the stamps join is not
multiplied by the items of other users.
"""

from __future__ import annotations

from typing import Dict, Optional

from django.db import connection
from django.db.models import (
    CharField,
    Count,
    DecimalField,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    Sum,
)
from django.db.models.functions import Coalesce

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from issues_api.models import Issue
from stamps_api.models import Stamp


class CollectionIssuesService:
    """Builds one page of the series of a collection."""

    #: Series per page when the caller does not say.
    DEFAULT_PAGE_SIZE: int = 15
    #: The columns the screen can order by.
    SORT_FIELDS: tuple = ("date", "name")

    def page(
        self,
        collection: Collection,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
        name: str = "",
        year: str = "",
        sort_by: str = "date",
        order: str = "asc",
        completion: str = "all",
        owned_only: bool = True,
    ) -> Dict[str, object]:
        """Return one page of the series of `collection`.

        Args:
            collection: the collection, already checked to belong to the caller.
            page: 1-based page number.
            page_size: rows per page; 0 means all of them.
            name: filter by series name.
            year: a year or a `start-end` range.
            sort_by: `date` or `name`.
            order: `asc` or `desc`.
            completion: `all` (default), `open` for the series with stamps the
                user still misses and `complete` for the ones they own whole;
                anything else is read as `all`.
            owned_only: `True` for the series the collection holds something of;
                `False` for the whole catalogue, which is what the dialog that
                adds stamps reads (plan step C2). A series with no stamps is
                never a row: it would add nothing.

        Returns:
            `{"issues": [...], "pagination": {...}}`, the shape the serializer and
            `TablePagination` expect.
        """
        sort_by, order = self.__normalise(sort_by, order)
        page = max(1, page)
        page_size = max(0, page_size)

        if completion not in ("all", "open", "complete"):
            completion = "all"
        issues = self.__ordered(
            self.__filtered(
                self.__queryset(collection, owned_only), name, year, completion
            ),
            sort_by,
            order,
        )
        total = issues.count()

        if page_size > 0:
            start = (page - 1) * page_size
            rows = list(issues[start:start + page_size])
        else:
            start = 0
            rows = list(issues)
            page_size = total

        return {
            "issues": rows,
            "pagination": {
                "sort_by": sort_by,
                "order": order,
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_more": page_size > 0 and (start + page_size) < total,
            },
        }

    def neighbours(
        self, collection: Collection, issue_id: int
    ) -> Optional[dict]:
        """Where a series sits in the collection's list, and its two neighbours.

        The order is the list's own (date, then id), so the arrows of the detail
        walk exactly what the screen shows. One query: the ids, without the
        figures, which the detail does not need.

        Args:
            collection: the collection, already checked to belong to the caller.
            issue_id: the series whose neighbours are asked.

        Returns:
            `{"position", "total", "previous", "next"}`, or None when the
            collection does not hold that series.
        """
        ids = list(
            self.__ordered(
                self.__queryset(collection), "date", "asc"
            ).values_list("pk", flat=True)
        )
        if issue_id not in ids:
            return None

        index = ids.index(issue_id)
        return {
            "position": index + 1,
            "total": len(ids),
            "previous": ids[index - 1] if index > 0 else None,
            "next": ids[index + 1] if index + 1 < len(ids) else None,
        }

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    @staticmethod
    def __queryset(collection: Collection, owned_only: bool = True) -> QuerySet:
        """The series, with its figures and its cover.

        `owned_only` is the only thing that changes between the collection's screen
        and the catalogue the dialog browses: the scope. The figures are the same
        for both, so a row means the same in the two screens.
        """
        owned = CollectionItem.objects.filter(
            collection=collection, stamp__issue=OuterRef("pk")
        )
        paid = (
            CollectionItem.objects.filter(
                collection=collection, stamp__issue=OuterRef("pk")
            )
            .values("stamp__issue")
            .annotate(value=Sum("price_paid"))
            .values("value")[:1]
        )
        owned_stamps = (
            CollectionItem.objects.filter(
                collection=collection, stamp__issue=OuterRef("pk")
            )
            .values("stamp__issue")
            .annotate(value=Count("stamp", distinct=True))
            .values("value")[:1]
        )
        cover = (
            Stamp.objects.filter(issue=OuterRef("pk"), fesofi_code__isnull=False)
            .exclude(fesofi_code="")
            .order_by("id")
            .values("fesofi_code")[:1]
        )

        issues = (
            Issue.objects.select_related("year", "country", "stamp_type")
            .annotate(
                total_stamps=Count("stamps", distinct=True),
                catalogue_mnh=Sum("stamps__market_value_mnh"),
                owned_stamps=Coalesce(
                    Subquery(owned_stamps, output_field=IntegerField()), 0
                ),
                paid=Subquery(
                    paid,
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                ),
                cover_code=Subquery(cover, output_field=CharField()),
            )
        )
        if owned_only:
            return issues.filter(Exists(owned))
        return issues.filter(total_stamps__gt=0)

    @staticmethod
    def __filtered(
        issues: QuerySet, name: str, year: str, completion: str = "all"
    ) -> QuerySet:
        """Apply the name, year and completion filters."""
        if name:
            issues = CollectionIssuesService.__name_filtered(issues, name)

        if year:
            issues = CollectionIssuesService.__year_filtered(issues, year)
        if completion == "open":
            issues = issues.filter(owned_stamps__lt=F("total_stamps"))
        elif completion == "complete":
            issues = issues.filter(owned_stamps__gte=F("total_stamps"))

        return issues

    @staticmethod
    def __name_filtered(issues: QuerySet, name: str) -> QuerySet:
        """The series named like the text, **or holding a stamp that is**.

        Searching a stamp's name answers with the series it belongs to: the person
        typing `Isabel` in the series screen is thinking of the stamp, not of the
        series it sits in (2026-12-01). A subquery instead of a join keeps the
        counts of the row from multiplying, and `pk__in` cannot return a series
        twice, so a term that matches both the series and one of its stamps is one
        row.
        """
        suffix = (
            "__unaccent__icontains"
            if connection.vendor == "postgresql"
            else "__icontains"
        )
        stamps = Stamp.objects.filter(**{f"name{suffix}": name}).values("issue_id")
        return issues.filter(Q(**{f"name{suffix}": name}) | Q(pk__in=stamps))

    @staticmethod
    def __year_filtered(issues: QuerySet, year: str) -> QuerySet:
        """`1850`, `1850-1860`, `1850-` and `-1860`, and nothing else.

        An open end is a bound, not a missing number: the two year boxes of the
        screen send `1850-` when only the first one is filled. Anything that is not
        a number is ignored instead of asking for the year zero.
        """
        if "-" not in year:
            exact = CollectionIssuesService.__year(year)
            return issues.filter(year__year=exact) if exact is not None else issues

        start, end = year.split("-", 1)
        start = CollectionIssuesService.__year(start)
        end = CollectionIssuesService.__year(end)

        if start is not None and end is not None:
            return issues.filter(year__year__range=(start, end))
        if start is not None:
            return issues.filter(year__year__gte=start)
        if end is not None:
            return issues.filter(year__year__lte=end)
        return issues

    @staticmethod
    def __year(value: str) -> Optional[int]:
        """One end of the range as a year, or None when it is not a number."""
        try:
            return int(str(value).strip())
        except (TypeError, ValueError):
            return None

    def __ordered(self, issues: QuerySet, sort_by: str, order: str) -> QuerySet:
        """Order by the chosen column, nulls last, with the id as the last key."""
        field = F("name") if sort_by == "name" else F("date")
        if order == "desc":
            return issues.order_by(field.desc(nulls_last=True), "-id")
        return issues.order_by(field.asc(nulls_last=True), "id")

    def __normalise(self, sort_by: str, order: str) -> tuple:
        """Keep the order total even when the caller sends something else."""
        if sort_by not in self.SORT_FIELDS:
            sort_by = "date"
        if order not in ("asc", "desc"):
            order = "asc"
        return sort_by, order
