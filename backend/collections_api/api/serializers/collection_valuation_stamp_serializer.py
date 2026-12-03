"""The shape of the paginated stamp valuation (plan V3).

One row per owned stamp, with the condition the screen shows, the quantity and the
price of that copy. A copy whose condition is not new/used or whose price is missing
has null unit and value; it is not a zero.
"""

from rest_framework import serializers

from common.api.serializers.pagination_serializer import PaginationSerializer


class CollectionValuationConditionTypeSerializer(serializers.Serializer):
    """The condition of one copy, with both labels the screen may use."""

    id = serializers.IntegerField(help_text="The condition type's id.")
    name = serializers.CharField(help_text="The Spanish label.")
    name_en = serializers.CharField(
        allow_blank=True, help_text="The English label; blank means the Spanish one."
    )


class CollectionValuationStampSerializer(serializers.Serializer):
    """One copy of the collection, as the valuation table reads it."""

    stamp = serializers.IntegerField(help_text="The catalogue stamp's id.")
    name = serializers.CharField(help_text="The stamp's name.")
    issue = serializers.IntegerField(help_text="The series' id.")
    issue_name = serializers.CharField(help_text="The series' name.")
    year = serializers.IntegerField(help_text="The emission year.")
    condition_type = CollectionValuationConditionTypeSerializer(
        allow_null=True,
        required=False,
        help_text="The copy's condition, or null when none was chosen.",
    )
    kind = serializers.CharField(
        allow_null=True,
        required=False,
        help_text="`new`, `used`, or null when the condition is not one of those.",
    )
    quantity = serializers.IntegerField(
        help_text="How many copies of this stamp."
    )
    unit_value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Catalogue price of one copy; null when it cannot be valued.",
    )
    value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Unit value times the quantity; null when it cannot be valued.",
    )


class CollectionValuationStampPageSerializer(serializers.Serializer):
    """One page of the stamp valuation and its pagination block."""

    stamps = CollectionValuationStampSerializer(many=True)
    pagination = PaginationSerializer()
