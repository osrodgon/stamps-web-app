"""The shape of the collection valuation summary (plan V1).

The figures come from `CollectionValuationService`. A `null` value means "there is
nothing to value or pay", which the screen writes with a dash: zero is a different
fact and must not be invented.
"""

from rest_framework import serializers


class CollectionValuationConditionSerializer(serializers.Serializer):
    """The copies of one condition that could be valued and what they are worth."""

    copies = serializers.IntegerField(
        help_text="Physical copies with this condition and a catalogue price."
    )
    value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Catalogue value of those copies; null when there are none.",
    )


class CollectionValuationByConditionSerializer(serializers.Serializer):
    """The two conditions the catalogue values, by their price."""

    new = CollectionValuationConditionSerializer()
    used = CollectionValuationConditionSerializer()


class CollectionValuationSummarySerializer(serializers.Serializer):
    """The summary the collection band and the collapsed valuation bar read."""

    value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Catalogue value of the valued copies; null when none is valued.",
    )
    paid = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="What the copies cost, or null when no copy has a paid price.",
    )
    difference = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Value minus paid; null when either figure is unknown.",
    )
    series = serializers.IntegerField(
        help_text="Distinct series the collection holds something of."
    )
    stamps = serializers.IntegerField(
        help_text="Distinct stamps owned; a quantity does not count twice."
    )
    physical_copies = serializers.IntegerField(
        help_text="All the copies, quantities included."
    )
    complete_copies = serializers.IntegerField(
        help_text="Complete copies of each series, summed: the minimum quantity when "
        "every stamp of the series is owned."
    )
    loose_copies = serializers.IntegerField(
        help_text="Physical copies beyond the complete ones; a series with a missing "
        "stamp contributes all of its copies."
    )
    valued = serializers.IntegerField(
        help_text="Physical copies with a mapped condition and a catalogue price."
    )
    unvalued = serializers.IntegerField(
        help_text="Physical copies that could not be valued."
    )
    without_condition = serializers.IntegerField(
        help_text="Copies whose condition is not new or used, or is missing."
    )
    without_price = serializers.IntegerField(
        help_text="Copies with a new or used condition but no catalogue price for it."
    )
    by_condition = CollectionValuationByConditionSerializer()
