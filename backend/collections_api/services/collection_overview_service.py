"""The numbers and the covers behind the collections overview (plan steps A2, B3b).

A card needs four figures and a few pictures: how many series the collection
holds, how many stamps the user owns, how many stamps those series have in total
(the progress bar's denominator), and up to three stamps for its band — one from the first series, one from the middle and one from the last (2026-12-14).

The point of this class is the **cost**: the whole page is six queries, whatever
the number of cards. Doing it per card in the frontend would be an N+1 that grows
with the collection, and the covers would need a second round trip.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Set

from django.db.models import Count, F, Min, Q, QuerySet

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from stamps_api.models import Stamp
from users_api.models import UserCollection


class CollectionOverviewService:
    """Builds one row per collection, with its counters and its cover candidates."""

    #: Covers the response carries: one per series, three at most.
    MAX_COVERS = 3
    #: Series whose type is not a stamp: the band shows stamps, not blocks,
    #: booklets or philatelic sets. A series with no type is a stamp series.
    NON_STAMP_TYPES = (
        "Hoja Bloque",
        "Hoja Bloque (Correo ordinario)",
        "Hoja Bloque (Díptico)",
        "Sello y Hoja Bloque",
        "Serie de sellos y Hoja Bloque",
        "Sello conmemorativo y Hoja Bloque",
        "Sello en Hoja Bloque",
        "Carné",
        "Pliego Premium",
        "Conjunto filatélico",
        "Correspondencia Epistolar Escolar",
    )

    def for_user(self, user: UserCollection) -> List[dict]:
        """Return the overview rows of one user, the oldest period first.

        Args:
            user: the user the JWT belongs to.

        Returns:
            One dict per collection with `id`, `name`, `series`, `stamps`, `total`,
            `complete`, `open` and `covers`; an empty list when the user has none.
            Money lives in the valuation summary, not here.
        """
        collections = list(self.__ordered(user))
        if not collections:
            return []

        ids = [collection.pk for collection in collections]
        counts = self.__counts(ids)
        issues = self.__issues(ids)
        stamps_per_issue = self.__stamps_per_issue(issues)
        owned_per_issue = self.__owned_per_issue(ids)
        covers = self.__covers(ids)

        return [
            self.__row(
                collection,
                counts,
                issues,
                stamps_per_issue,
                owned_per_issue,
                covers,
            )
            for collection in collections
        ]

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    @staticmethod
    def __ordered(user: UserCollection) -> QuerySet:
        """The user's collections, the one with the oldest stamp first.

        A collection covers a period and, for one country, periods do not overlap
        (decided 2026-12-01), so the natural order is the old one first: the year of
        the collection's oldest stamp — a stamp has no year of its own, it comes from
        its series. A collection with nothing in it has no period and goes last, and
        the date, the name and the id close the order so two cards never swap places
        between loads.
        """
        return (
            Collection.objects.filter(user=user)
            .annotate(
                first_year=Min("collection_items__stamp__issue__year__year"),
                first_date=Min("collection_items__stamp__issue__date"),
            )
            .order_by(
                F("first_year").asc(nulls_last=True),
                F("first_date").asc(nulls_last=True),
                "name",
                "pk",
            )
        )

    @staticmethod
    def __counts(ids: List[int]) -> Dict[int, dict]:
        """Series and distinct stamps of each collection, in one query.

        The value and the paid price are not here: they depend on the condition and
        the quantity and are read from the valuation summary, so the overview cards
        do not pay for a figure they never show.
        """
        rows = (
            CollectionItem.objects.filter(collection_id__in=ids)
            .values("collection_id")
            .annotate(
                series=Count("stamp__issue", distinct=True),
                stamps=Count("stamp", distinct=True),
            )
        )
        return {row["collection_id"]: row for row in rows}

    @staticmethod
    def __issues(ids: List[int]) -> Dict[int, Set[int]]:
        """The distinct issue ids each collection touches, in one query."""
        grouped: Dict[int, Set[int]] = defaultdict(set)
        rows = (
            CollectionItem.objects.filter(collection_id__in=ids)
            .values_list("collection_id", "stamp__issue_id")
            .distinct()
        )
        for collection_id, issue_id in rows:
            grouped[collection_id].add(issue_id)
        return grouped

    @staticmethod
    def __stamps_per_issue(issues: Dict[int, Set[int]]) -> Dict[int, int]:
        """How many stamps each of those issues has, in one grouped query."""
        issue_ids = set().union(*issues.values()) if issues else set()
        if not issue_ids:
            return {}

        rows = (
            Stamp.objects.filter(issue_id__in=issue_ids)
            .values("issue_id")
            .annotate(total=Count("id"))
        )
        return {row["issue_id"]: row["total"] for row in rows}

    @staticmethod
    def __owned_per_issue(ids: List[int]) -> Dict[int, Dict[int, int]]:
        """How many stamps the collection owns of each series, in one grouped query."""
        grouped: Dict[int, Dict[int, int]] = defaultdict(dict)
        rows = (
            CollectionItem.objects.filter(collection_id__in=ids)
            .values("collection_id", "stamp__issue_id")
            .annotate(owned=Count("stamp", distinct=True))
        )
        for row in rows:
            grouped[row["collection_id"]][row["stamp__issue_id"]] = row["owned"]
        return grouped

    def __covers(self, ids: List[int]) -> Dict[int, List[dict]]:
        """One stamp from the collection's first, middle and last series.

        The rules, updated 2026-12-14:

        * **three series or more**: one stamp from the first, one from the middle
          (`n // 2`) and one from the last;
        * **two**: one from each and the first one again, so the band still has
          three;
        * **one**: up to three stamps of that series, one per stamp (a series of
          one stamp shows one).

        Only stamps are shown: the series whose type is a block, a booklet or a
        philatelic set are skipped (`NON_STAMP_TYPES`), and a series with no type
        counts as a stamp series. "First" is the order of the series list (date,
        nulls last, then id), so a card does not shuffle between loads; and only
        stamps with a `fesofi_code` can be a picture, because the frontend
        resolves `assets/stamps/<year>/<code>.webp`.
        """
        rows = (
            CollectionItem.objects.filter(
                collection_id__in=ids,
                stamp__fesofi_code__isnull=False,
            )
            .exclude(stamp__fesofi_code="")
            .filter(
                Q(stamp__issue__stamp_type__isnull=True)
                | ~Q(stamp__issue__stamp_type__name__in=self.NON_STAMP_TYPES)
            )
            .order_by(
                "collection_id",
                F("stamp__issue__date").asc(nulls_last=True),
                "stamp__issue_id",
                "stamp_id",
            )
            .values_list(
                "collection_id", "stamp__issue_id", "stamp__issue__year__year",
                "stamp__fesofi_code",
            )
        )

        issues: Dict[int, List[int]] = defaultdict(list)
        one_per_issue: Dict[int, Dict[int, dict]] = defaultdict(dict)
        stamps_of_the_first: Dict[int, List[dict]] = defaultdict(list)

        for collection_id, issue_id, year, code in rows:
            cover = {"year": year, "code": code}
            ordered = issues[collection_id]
            if issue_id not in one_per_issue[collection_id]:
                one_per_issue[collection_id][issue_id] = cover
                ordered.append(issue_id)
            if ordered and issue_id == ordered[0]:
                if len(stamps_of_the_first[collection_id]) < self.MAX_COVERS:
                    stamps_of_the_first[collection_id].append(cover)

        covers: Dict[int, List[dict]] = {}
        for collection_id, ordered in issues.items():
            per_issue = one_per_issue[collection_id]
            if len(ordered) >= 3:
                picks = [ordered[0], ordered[len(ordered) // 2], ordered[-1]]
                covers[collection_id] = [per_issue[pk] for pk in picks]
            elif len(ordered) == 2:
                covers[collection_id] = [
                    per_issue[ordered[0]],
                    per_issue[ordered[1]],
                    per_issue[ordered[0]],
                ]
            else:
                covers[collection_id] = stamps_of_the_first[collection_id][:3]
        return covers

    # ------------------------------------------------------------------
    # Shaping
    # ------------------------------------------------------------------

    @staticmethod
    def __row(
        collection: Collection,
        counts: Dict[int, dict],
        issues: Dict[int, Set[int]],
        stamps_per_issue: Dict[int, int],
        owned_per_issue: Dict[int, Dict[int, int]],
        covers: Dict[int, List[dict]],
    ) -> dict:
        """One collection with its figures and its covers."""
        counted = counts.get(collection.pk, {})
        issue_ids = issues.get(collection.pk, ())
        owned = owned_per_issue.get(collection.pk, {})
        total = sum(stamps_per_issue.get(issue_id, 0) for issue_id in issue_ids)
        complete = sum(
            1
            for issue_id in issue_ids
            if owned.get(issue_id, 0) >= stamps_per_issue.get(issue_id, 0)
        )
        return {
            "id": collection.pk,
            "name": collection.name,
            "series": counted.get("series", 0),
            "stamps": counted.get("stamps", 0),
            "total": total,
            "complete": complete,
            "open": len(issue_ids) - complete,
            "covers": covers.get(collection.pk, []),
        }
