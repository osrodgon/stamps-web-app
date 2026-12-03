"""What a collection is worth at catalogue prices, by the condition of its copies.

The band of the collection used to show a `catalogue` that was MNH only, ignored the
quantity and did not say how many copies had no price. This service answers the real
question: each copy is valued with the price of its condition, the quantity
multiplies, and the copies without a price or without a usable condition are counted
instead of being treated as zero.

The mapping of a condition to a price is by the catalogue's own labels — `Nuevo`/`New`
for MNH and `Usado`/`Used` for the used price — because the reference table has no
`kind` column yet. A condition with another name is not valued.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any, Optional

from django.db.models import Count

from collection_items_api.models import CollectionItem
from condition_types_api.models import ConditionType
from issues_api.models import Issue


class ConditionKinds:
    """The two labels that decide which catalogue price a copy uses."""

    NEW = "new"
    USED = "used"

    #: The labels, already casefolded, that map to each price.
    LABELS: dict[str, frozenset[str]] = {
        NEW: frozenset({"nuevo", "new"}),
        USED: frozenset({"usado", "used"}),
    }

    @classmethod
    def map(cls) -> dict[int, str]:
        """Return `{condition_type_id: "new"|"used"}` for the mapped conditions.

        Both labels of a condition are read, so a row that the catalogue seeds as
        `Nuevo`/`New` maps whichever language the screen is in. A condition with a
        name that is neither (`Mint`, `Nuevo con fijas`…) is absent from the map and
        the copies that carry it are counted as unvalued.
        """
        mapping: dict[int, str] = {}
        for pk, name, name_en in ConditionType.objects.values_list(
            "pk", "name", "name_en"
        ):
            labels = {
                value.strip().casefold()
                for value in (name, name_en)
                if value and value.strip()
            }
            for kind, known in cls.LABELS.items():
                if labels & known:
                    mapping[pk] = kind
                    break
        return mapping


class CollectionValuationService:
    """The summary of a collection's catalogue value and its series, page by page."""

    #: Series per page when the endpoint does not say otherwise.
    DEFAULT_PAGE_SIZE = 10

    def summary(self, collection: Any) -> dict[str, Any]:
        """Value every copy of ``collection`` and count what cannot be valued.

        Args:
            collection: the collection to read; already the caller's.

        Returns:
            The summary the endpoint answers. `value`, `paid` and `difference` are
            ``None`` when there is nothing to value or pay, which is not the same as
            zero.
        """
        items = self.__items(collection)
        if not items:
            return self.__empty_summary()

        grouped = self.__group(items, ConditionKinds.map())
        rows = self.__series_rows(
            grouped["series"], self.__series_totals(grouped["series"])
        )
        value = self.__decimal(grouped["value"]) if grouped["valued"] else None
        paid = self.__decimal(grouped["paid"]) if grouped["paid_known"] else None
        difference = (
            self.__decimal(grouped["value"] - grouped["paid"])
            if value is not None and paid is not None
            else None
        )
        complete = sum(row["complete_copies"] for row in rows)
        loose = sum(row["loose_copies"] for row in rows)

        return {
            "value": value,
            "paid": paid,
            "difference": difference,
            "series": len(grouped["series"]),
            "stamps": len(items),
            "physical_copies": grouped["physical"],
            "complete_copies": complete,
            "loose_copies": loose,
            "valued": grouped["valued"],
            "unvalued": grouped["physical"] - grouped["valued"],
            "without_condition": grouped["without_condition"],
            "without_price": grouped["without_price"],
            "by_condition": self.__condition_rows(grouped["by_condition"]),
        }

    def series_page(
        self, collection: Any, page: int = 1, page_size: int = DEFAULT_PAGE_SIZE
    ) -> dict[str, Any]:
        """One page of the series with their copies, values and paid price.

        Args:
            collection: the collection to read; already the caller's.
            page: 1-based page number.
            page_size: series per page; 0 means all.

        Returns:
            `{"series": [...], "pagination": {...}}`, the rows ordered by value
            descending (nulls last) and then by name and id.
        """
        page = max(1, page)
        page_size = max(0, page_size)
        items = self.__items(collection)
        if not items:
            return {
                "series": [],
                "pagination": {
                    "sort_by": "value",
                    "order": "desc",
                    "page": page,
                    "page_size": page_size,
                    "total": 0,
                    "has_more": False,
                },
            }

        grouped = self.__group(items, ConditionKinds.map())
        rows = self.__series_rows(
            grouped["series"], self.__series_totals(grouped["series"])
        )
        total = len(rows)
        start = (page - 1) * page_size if page_size else 0
        page_rows = rows[start : start + page_size] if page_size else rows

        return {
            "series": page_rows,
            "pagination": {
                "sort_by": "value",
                "order": "desc",
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_more": bool(page_size and start + page_size < total),
            },
        }

    def stamps_page(
        self, collection: Any, page: int = 1, page_size: int = 25
    ) -> dict[str, Any]:
        """One page of the copies, valued one by one.

        Args:
            collection: the collection to read; already the caller's.
            page: 1-based page number.
            page_size: stamps per page; 0 means all.

        Returns:
            `{"stamps": [...], "pagination": {...}}`, ordered by value descending
            (nulls last) and then by stamp name and id. A copy without a new/used
            condition or without its price has null unit and value.
        """
        page = max(1, page)
        page_size = max(0, page_size)
        items = self.__items(collection)
        if not items:
            return {
                "stamps": [],
                "pagination": {
                    "sort_by": "value",
                    "order": "desc",
                    "page": page,
                    "page_size": page_size,
                    "total": 0,
                    "has_more": False,
                },
            }

        kinds = ConditionKinds.map()
        rows = []
        for item in items:
            kind = kinds.get(item.condition_type_id)
            price = self.__price(item, kind)
            quantity = self.__quantity(item)
            rows.append(
                {
                    "stamp": item.stamp_id,
                    "name": item.stamp.name,
                    "issue": item.stamp.issue_id,
                    "issue_name": item.stamp.issue.name,
                    "year": item.stamp.issue.year.year,
                    "condition_type": self.__condition(item),
                    "kind": kind,
                    "quantity": quantity,
                    "unit_value": (
                        self.__decimal(price) if price is not None else None
                    ),
                    "value": (
                        self.__decimal(price * quantity)
                        if price is not None
                        else None
                    ),
                }
            )

        rows.sort(
            key=lambda row: (
                row["value"] is None,
                -(row["value"] or Decimal("0")),
                row["name"].casefold(),
                row["stamp"],
            )
        )
        total = len(rows)
        start = (page - 1) * page_size if page_size else 0
        page_rows = rows[start : start + page_size] if page_size else rows

        return {
            "stamps": page_rows,
            "pagination": {
                "sort_by": "value",
                "order": "desc",
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_more": bool(page_size and start + page_size < total),
            },
        }

    @staticmethod
    def __condition(item: CollectionItem) -> Optional[dict[str, Any]]:
        """The condition of the copy, as the screen names it, or null."""
        condition = item.condition_type
        if condition is None:
            return None
        return {
            "id": condition.pk,
            "name": condition.name,
            "name_en": condition.name_en,
        }

    # ------------------------------------------------------------------
    # Reading and grouping
    # ------------------------------------------------------------------

    @staticmethod
    def __items(collection: Any) -> list[CollectionItem]:
        """The copies of the collection with everything the value needs."""
        return list(
            CollectionItem.objects.filter(collection=collection).select_related(
                "stamp",
                "stamp__issue",
                "stamp__issue__year",
                "stamp__issue__country",
                "condition_type",
            )
        )

    def __group(
        self, items: list[CollectionItem], kinds: dict[int, str]
    ) -> dict[str, Any]:
        """Walk the copies once and group them by series, with the totals."""
        series: dict[int, dict[str, Any]] = defaultdict(
            lambda: {
                "quantities": {},
                "physical": 0,
                "value": Decimal("0"),
                "valued": 0,
                "paid": Decimal("0"),
                "paid_known": False,
            }
        )
        by_condition = {
            ConditionKinds.NEW: {"copies": 0, "value": Decimal("0")},
            ConditionKinds.USED: {"copies": 0, "value": Decimal("0")},
        }
        total_value = Decimal("0")
        total_paid = Decimal("0")
        paid_known = False
        physical = 0
        valued = 0
        without_condition = 0
        without_price = 0

        for item in items:
            quantity = self.__quantity(item)
            physical += quantity
            issue = item.stamp.issue
            row = series[issue.pk]
            row["name"] = issue.name
            row["year"] = issue.year.year
            row["country"] = issue.country.name if issue.country else None
            row["quantities"][item.stamp_id] = quantity
            row["physical"] += quantity

            if item.price_paid is not None:
                total_paid += item.price_paid
                row["paid"] += item.price_paid
                row["paid_known"] = True
                paid_known = True

            kind = kinds.get(item.condition_type_id)
            price = self.__price(item, kind)
            if kind is None:
                without_condition += quantity
            elif price is None:
                without_price += quantity
            else:
                amount = price * quantity
                total_value += amount
                row["value"] += amount
                row["valued"] += quantity
                valued += quantity
                by_condition[kind]["copies"] += quantity
                by_condition[kind]["value"] += amount

        return {
            "series": dict(series),
            "by_condition": by_condition,
            "value": total_value,
            "paid": total_paid,
            "paid_known": paid_known,
            "physical": physical,
            "valued": valued,
            "without_condition": without_condition,
            "without_price": without_price,
        }

    @staticmethod
    def __series_totals(series: dict[int, dict[str, Any]]) -> dict[int, int]:
        """How many stamps the catalogue gives each series, in one query."""
        return dict(
            Issue.objects.filter(pk__in=series)
            .annotate(total_stamps=Count("stamps"))
            .values_list("pk", "total_stamps")
        )

    def __series_rows(
        self,
        series: dict[int, dict[str, Any]],
        totals: dict[int, int],
    ) -> list[dict[str, Any]]:
        """Turn the grouped series into the rows of the page, ordered by value."""
        rows = []
        for issue_id, row in series.items():
            stamps = int(totals.get(issue_id, 0))
            quantities = row["quantities"]
            complete = (
                min(quantities.values()) if len(quantities) == stamps else 0
            )
            loose = row["physical"] - complete * stamps
            value = self.__decimal(row["value"]) if row["valued"] else None
            paid = self.__decimal(row["paid"]) if row["paid_known"] else None
            difference = (
                self.__decimal(row["value"] - row["paid"])
                if value is not None and paid is not None
                else None
            )
            rows.append(
                {
                    "id": issue_id,
                    "name": row["name"],
                    "year": row["year"],
                    "country": row["country"],
                    "stamps": stamps,
                    "owned_stamps": len(quantities),
                    "complete_copies": complete,
                    "physical_copies": row["physical"],
                    "loose_copies": loose,
                    "value": value,
                    "paid": paid,
                    "difference": difference,
                    "valued": row["valued"],
                    "unvalued": row["physical"] - row["valued"],
                }
            )

        rows.sort(
            key=lambda row: (
                row["value"] is None,
                -(row["value"] or Decimal("0")),
                row["name"].casefold(),
                row["id"],
            )
        )
        return rows

    @staticmethod
    def __quantity(item: CollectionItem) -> int:
        """The copies one item represents; a missing quantity is the model's one."""
        return int(item.quantity) if item.quantity is not None else 1

    @staticmethod
    def __price(item: CollectionItem, kind: Optional[str]) -> Optional[Decimal]:
        """The catalogue price of the copy's condition, or None when there is none."""
        if kind == ConditionKinds.NEW:
            return item.stamp.market_value_mnh
        if kind == ConditionKinds.USED:
            return item.stamp.market_value_used
        return None

    def __condition_rows(
        self, by_condition: dict[str, dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        """The condition breakdown with its values quantized, null when empty."""
        for row in by_condition.values():
            row["value"] = (
                self.__decimal(row["value"]) if row["copies"] else None
            )
        return by_condition

    @staticmethod
    def __decimal(value: Decimal) -> Decimal:
        """Write a total with the three decimals the copy prices use."""
        return value.quantize(Decimal("0.001"))

    def __empty_summary(self) -> dict[str, Any]:
        """A collection with no copies: zeroes, and no value or paid figure."""
        return {
            "value": None,
            "paid": None,
            "difference": None,
            "series": 0,
            "stamps": 0,
            "physical_copies": 0,
            "complete_copies": 0,
            "loose_copies": 0,
            "valued": 0,
            "unvalued": 0,
            "without_condition": 0,
            "without_price": 0,
            "by_condition": {
                ConditionKinds.NEW: {"copies": 0, "value": None},
                ConditionKinds.USED: {"copies": 0, "value": None},
            },
        }
