"""Every stamp of one year of the catalogue, for a collection (year add).

The dialog adds a whole year with the same values a series gets. The face value of
each stamp is needed to work out its paid price before the write, and asking the
detail of every series of the year would be a request per series (1976 alone has
27). This service reads the year in two queries: the stamps and the caller's copies.
"""

from __future__ import annotations

from typing import Optional

from django.db.models import F

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from stamps_api.models import Stamp


class CollectionCatalogueYearService:
    """Builds the stamps of one year with the caller's copies where they exist."""

    def for_collection(
        self, collection: Collection, year: int
    ) -> Optional[dict]:
        """Return the year's stamps with `item` or None, or None when it is empty.

        Args:
            collection: the collection, already checked to belong to the caller.
            year: the emission year to read.

        Returns:
            `{"year", "stamps", "summary"}`, or None when the year names no stamp.
            The stamps follow the catalogue's order: the series by date, the stamps
            by id inside each series.
        """
        stamps = list(
            Stamp.objects.filter(issue__year__year=year)
            .select_related("issue", "issue__year")
            .prefetch_related("colors")
            .order_by(F("issue__date").asc(nulls_last=True), "issue_id", "id")
        )
        if not stamps:
            return None

        items = {
            item.stamp_id: item
            for item in CollectionItem.objects.filter(
                collection=collection, stamp__issue__year__year=year
            ).select_related("condition_type", "location")
        }
        for stamp in stamps:
            stamp.item = items.get(stamp.id)
            stamp.issue_year = year

        return {
            "year": year,
            "stamps": stamps,
            "summary": {"owned": len(items), "total": len(stamps)},
        }
