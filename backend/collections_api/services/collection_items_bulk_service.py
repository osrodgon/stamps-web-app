"""Adding many stamps to a collection in one transaction (plan step C1).

The dialog of phase C adds one stamp, one series or a whole year, and none of
the three can be a loop of `POST items/`: a series of five would be five
requests, and a failure halfway would leave half of the set inside. This service
resolves the scope to the ids of the stamps, checks the cap, and inserts what is
missing with one `bulk_create`.

Three decisions live here:

- **Duplicates are skipped, not refused.** The single-item endpoint answers 409
to protect a copy that is there; this one exists to complete a set, so a stamp
already in the collection is counted as `skipped` and left untouched.
- **The copy is created with the fields nobody has to choose.** Collection and
stamp, `quantity` from the model and the acquisition date from the series (the
first day of the quarter after it, as in every other door — a subscription sends
a quarter's stamps after the quarter of the series). The body may also carry a
condition, a location, a quantity and a paid price per stamp; anything omitted
stays empty, because inventing it would write data nobody typed.
- **A cap, said out loud.** A year can resolve to thousands of stamps. Over
`MAX_STAMPS` the request fails with `TooMany` before writing anything, and the
screen asks the user to narrow it instead of doing half of it.
"""

from __future__ import annotations

from typing import List

from django.db import transaction

from collection_items_api.models import AcquisitionDate, CollectionItem
from collections_api.models import Collection
from stamps_api.models import Stamp


class CollectionItemsBulkService:
    """Adds the stamps a scope names to one collection, once each."""

    #: Most stamps one request may add. A year is the case that reaches it.
    MAX_STAMPS: int = 500

    class BulkAddError(Exception):
        """A scope that cannot be added as asked."""

    class NothingFound(BulkAddError):
        """The scope names no stamp of the catalogue."""

        def __init__(self, scope: str) -> None:
            """Keep the scope for the message the view logs."""
            self.scope = scope
            super().__init__(scope)

    class TooMany(BulkAddError):
        """The scope names more stamps than one request may add."""

        def __init__(self, total: int, limit: int) -> None:
            """Keep both numbers for the message the view answers."""
            self.total = total
            self.limit = limit
            super().__init__(f"{total} > {limit}")

    def add(self, collection: Collection, scope: str, data: dict) -> dict:
        """Add the stamps of one scope and answer what happened.

        Args:
            collection: the collection the copies go into; already the caller's.
            scope: `stamp`, `issue` or `year`.
            data: the validated body, with the key of the scope.

        Returns:
            `{"created": n, "skipped": n, "total": n, "priced": n}`, where `total`
            is what the scope resolved to and `priced` is how many created copies
            got a paid price.

        Raises:
            NothingFound: when the scope names no stamp.
            TooMany: when it names more than `MAX_STAMPS`.
        """
        with transaction.atomic():
            stamp_ids: List[int] = list(
                self.__stamps(scope, data).values_list("id", flat=True)
            )
            total = len(stamp_ids)

            if total == 0:
                raise CollectionItemsBulkService.NothingFound(scope)
            if total > self.MAX_STAMPS:
                raise CollectionItemsBulkService.TooMany(
                    total, self.MAX_STAMPS
                )

            owned = set(
                CollectionItem.objects.filter(
                    collection=collection, stamp_id__in=stamp_ids
                ).values_list("stamp_id", flat=True)
            )
            missing = [stamp_id for stamp_id in stamp_ids if stamp_id not in owned]

            # `bulk_create` does not call `save()`, so the date the model would
            # give each copy is read here, from its own series.
            stamps = {
                stamp.id: stamp
                for stamp in Stamp.objects.filter(id__in=missing).select_related(
                    "issue", "issue__year"
                )
            }
            defaults = self.__defaults(data)
            prices = self.__prices(data)
            rows = []
            for stamp_id in missing:
                row = CollectionItem(
                    collection=collection,
                    stamp_id=stamp_id,
                    acquisition_date=AcquisitionDate.of_series(
                        stamps[stamp_id].issue
                    ),
                )
                for field, value in defaults.items():
                    setattr(row, field, value)
                if stamp_id in prices:
                    row.price_paid = prices[stamp_id]
                rows.append(row)
            CollectionItem.objects.bulk_create(rows, ignore_conflicts=True)

            return {
                "created": len(rows),
                "skipped": total - len(rows),
                "total": total,
                "priced": sum(1 for row in rows if row.price_paid is not None),
            }

    @staticmethod
    def __defaults(data: dict) -> dict:
        """The fields every copy of the scope is created with.

        Only what the body carries: a condition, a location or a quantity that
        was not chosen is not invented, so a copy of the old flow is created
        exactly as it was.
        """
        defaults = {}
        for field in ("condition_type", "location"):
            if data.get(field) is not None:
                defaults[field] = data[field]
        if data.get("quantity") is not None:
            defaults["quantity"] = data["quantity"]
        return defaults

    @staticmethod
    def __prices(data: dict) -> dict[int, object]:
        """The paid price of each stamp, by id, when the body worked one out.

        JSON object keys are strings; the service is the one place that turns
        them back into the stamp ids they name.
        """
        return {
            int(key): value
            for key, value in (data.get("prices") or {}).items()
        }

    @staticmethod
    def __stamps(scope: str, data: dict):
        """The stamps the scope names, as a queryset of ids.

        Args:
            scope: `stamp`, `issue` or `year`; the serializer has checked it.
            data: the validated body.

        Returns:
            A `Stamp` queryset, not yet evaluated.
        """
        if scope == "stamp":
            return Stamp.objects.filter(pk__in=data["ids"])
        if scope == "issue":
            return Stamp.objects.filter(issue_id=data["issue"])
        return Stamp.objects.filter(issue__year__year=data["year"])
