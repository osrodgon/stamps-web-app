"""What a collection is worth at catalogue prices, by the condition of its copies.

The band of the collection used to show a `catalogue` that was MNH only, ignored the
quantity and did not say how many copies had no price. This service answers the real
question for the summary: each copy is valued with the price of its condition, the
quantity multiplies, and the copies without a price or without a usable condition are
counted instead of being treated as zero.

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
    """The summary of a collection's catalogue value and its paid price."""

    def summary(self, collection: Any) -> dict[str, Any]:
        """Value every copy of ``collection`` and count what cannot be valued.

        Args:
            collection: the collection to read; already the caller's.

        Returns:
            The summary the endpoint answers. `value`, `paid` and `difference` are
            ``None`` when there is nothing to value or pay, which is not the same as
            zero.
        """
        kinds = ConditionKinds.map()
        items = list(
            CollectionItem.objects.filter(collection=collection).select_related(
                "stamp"
            )
        )

        if not items:
            return self.__empty_summary()

        total_value = Decimal("0")
        total_paid = Decimal("0")
        paid_known = False
        physical = 0
        valued = 0
        without_condition = 0
        without_price = 0
        by_condition = {
            ConditionKinds.NEW: {"copies": 0, "value": Decimal("0")},
            ConditionKinds.USED: {"copies": 0, "value": Decimal("0")},
        }
        series: dict[int, dict[str, Any]] = defaultdict(
            lambda: {"quantities": {}, "physical": 0}
        )

        for item in items:
            quantity = self.__quantity(item)
            physical += quantity
            series[item.stamp.issue_id]["physical"] += quantity
            series[item.stamp.issue_id]["quantities"][item.stamp_id] = quantity

            if item.price_paid is not None:
                total_paid += item.price_paid
                paid_known = True

            kind = kinds.get(item.condition_type_id)
            price = self.__price(item, kind)
            if kind is None:
                without_condition += quantity
            elif price is None:
                without_price += quantity
            else:
                total_value += price * quantity
                valued += quantity
                by_condition[kind]["copies"] += quantity
                by_condition[kind]["value"] += price * quantity

        complete, loose = self.__complete_and_loose(series)
        value = self.__decimal(total_value) if valued else None
        paid = self.__decimal(total_paid) if paid_known else None
        difference = (
            self.__decimal(total_value - total_paid)
            if value is not None and paid is not None
            else None
        )
        for row in by_condition.values():
            row["value"] = (
                self.__decimal(row["value"]) if row["copies"] else None
            )

        return {
            "value": value,
            "paid": paid,
            "difference": difference,
            "series": len(series),
            "stamps": len(items),
            "physical_copies": physical,
            "complete_copies": complete,
            "loose_copies": loose,
            "valued": valued,
            "unvalued": physical - valued,
            "without_condition": without_condition,
            "without_price": without_price,
            "by_condition": by_condition,
        }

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

    @staticmethod
    def __complete_and_loose(
        series: dict[int, dict[str, Any]]
    ) -> tuple[int, int]:
        """Complete copies and loose copies of every series, summed.

        A series is complete only when the collection owns **every** stamp of it;
        the number of complete copies is then the smallest quantity among them. A
        series with a missing stamp has zero complete copies and all its physical
        copies are loose.
        """
        totals = dict(
            Issue.objects.filter(pk__in=series)
            .annotate(total_stamps=Count("stamps"))
            .values_list("pk", "total_stamps")
        )
        complete = 0
        loose = 0
        for issue_id, row in series.items():
            stamps = int(totals.get(issue_id, 0))
            quantities = row["quantities"]
            copies = min(quantities.values()) if len(quantities) == stamps else 0
            complete += copies
            loose += row["physical"] - copies * stamps
        return complete, loose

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
