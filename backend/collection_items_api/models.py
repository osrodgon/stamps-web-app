# collection_items_api/models.py

import datetime
from typing import Any

from django.db import models


class AcquisitionDate:
    """The date a copy is given when nobody says otherwise.

    It follows the **series**, not the clock: a subscription sends the stamps
    of a quarter after the quarter the series was issued in, so a copy starts
    on the first day of the quarter after its series' date. Using today would
    date a 1976 series in 2027.
    """

    #: What a stamp whose series carries only a year is dated from.
    UNDATED = (1, 1)

    @classmethod
    def first_day_of_next_quarter(
        cls, reference: datetime.date | None = None
    ) -> datetime.date | None:
        """The first day of the quarter after ``reference``.

        Args:
            reference: the series' emission date. ``None`` when the series has
                neither a date nor a year, which leaves the copy undated.
        """
        if reference is None:
            return None
        first_month = (reference.month - 1) // 3 * 3 + 4
        year = reference.year + (first_month - 1) // 12
        month = (first_month - 1) % 12 + 1
        return datetime.date(year, month, 1)

    @classmethod
    def of_series(cls, issue: Any) -> datetime.date | None:
        """The date a copy of a stamp of ``issue`` starts with.

        A series with a date is read from it; one that only has a year is read
        from the first day of that year, so its first quarter is the reference
        and the copy lands in April.
        """
        if issue is None:
            return None
        issue_date = cls.__as_date(issue.date)
        if issue_date is not None:
            return cls.first_day_of_next_quarter(issue_date)
        year = getattr(issue.year, "year", None)
        if year is None:
            return None
        return cls.first_day_of_next_quarter(
            datetime.date(int(year), cls.UNDATED[0], cls.UNDATED[1])
        )

    @staticmethod
    def __as_date(value: Any) -> datetime.date | None:
        """A date from a date, or from the ISO string an unsaved row carries.

        Django leaves the value as it was assigned until the row is read back,
        and DataDesk and the tests build issues from plain strings: a copy of
        one of those must not blow up on its way to the database.
        """
        if isinstance(value, datetime.datetime):
            return value.date()
        if isinstance(value, datetime.date):
            return value
        if isinstance(value, str):
            try:
                return datetime.date.fromisoformat(value[:10])
            except ValueError:
                return None
        return None


class CollectionItem(models.Model):
    """Represents an individual stamp instance within a user's collection.

    This model acts as a junction table between the `Collection` and `Stamp`
    models, signifying that a user owns a particular stamp. It also stores
    metadata specific to the owned item, such as its condition, storage
    location, acquisition date, and purchase price.

    Attributes:
        collection (ForeignKey): A reference to the `Collection` this item belongs to.
        stamp (ForeignKey): A reference to the specific `Stamp` being collected.
        location (ForeignKey): The physical or logical location where the stamp is stored.
        condition_type (ForeignKey): The condition of the stamp (e.g., Mint, Used).
        price_paid (DecimalField): The amount paid for the stamp.
        acquisition_date (DateField): The date the stamp was acquired.
        note (TextField): Any personal notes about this specific collection item.
        quantity (IntegerField): The number of identical stamps owned.
    """
    collection = models.ForeignKey(
        'collections_api.Collection', 
        on_delete=models.CASCADE,
        related_name='collection_items'
    )
    
    stamp = models.ForeignKey(
        'stamps_api.Stamp', 
        on_delete=models.CASCADE,
        related_name='collected_by'
    )
    
    location = models.ForeignKey(
        'locations_api.Location',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='collection_items_location'
    )
    
    condition_type = models.ForeignKey(
        'condition_types_api.ConditionType',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='collection_items_condition_type'
    )
    
    price_paid = models.DecimalField(max_digits=11,
        decimal_places=3,
        null=True,
        blank=True
    )
    
    #: A copy starts on the first day of the quarter after its series' date
    #: (see `AcquisitionDate`); the column stays nullable, so it can be cleared.
    acquisition_date = models.DateField(
        null=True,
        blank=True,
    )
    
    note = models.TextField(
        null=True,
        blank=True
    )
    
    #: A copy is at least one stamp: the row starts at 1 and the user changes it
    #: if they hold more. Existing rows keep what they had (the column is still
    #: nullable, because the table predates this default).
    quantity = models.IntegerField(
        null=True,
        blank=True,
        default=1
    )
    
    class Meta:
        unique_together = ('collection', 'stamp')
        verbose_name = "Collection Item"
        verbose_name_plural = "Collection Items"
        
    def __str__(self):
        return f"{self.collection.user} - {self.stamp.name}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Date a new copy from its series when nobody gave it a date.

        One place for every door that creates a copy — the detail, the bulk add
        of the dialog, the admin and DataDesk — and never on an update, where a
        cleared date has to stay cleared.
        """
        if self._state.adding and self.acquisition_date is None and self.stamp_id:
            self.acquisition_date = AcquisitionDate.of_series(
                getattr(self.stamp, "issue", None)
            )
        super().save(*args, **kwargs)