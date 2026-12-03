"""The shape of the paginated series valuation (plan V2).

One row per series the collection holds something of: the complete copies (the
series' minimum), the physical copies, the loose ones beyond the complete sets, and
the value of them all compared with what was paid.
"""

from rest_framework import serializers

from common.api.serializers.pagination_serializer import PaginationSerializer


class CollectionValuationSeriesSerializer(serializers.Serializer):
    """One series of the collection, as the valuation table reads it."""

    id = serializers.IntegerField(help_text="The series' id.")
    name = serializers.CharField(help_text="The series' name.")
    year = serializers.IntegerField(
        help_text="The emission year."
    )
    country = serializers.CharField(
        allow_null=True, required=False, help_text="The country, or null."
    )
    stamps = serializers.IntegerField(
        help_text="How many stamps the series has in the catalogue."
    )
    owned_stamps = serializers.IntegerField(
        help_text="How many of them the collection owns; copies do not count twice."
    )
    complete_copies = serializers.IntegerField(
        help_text="Complete copies: the minimum quantity when every stamp is owned, "
        "otherwise zero."
    )
    physical_copies = serializers.IntegerField(
        help_text="All the copies of the series, quantities included."
    )
    loose_copies = serializers.IntegerField(
        help_text="Copies beyond the complete sets; a series with a missing stamp "
        "contributes all its copies."
    )
    value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Value of all its valued copies; null when none is valued.",
    )
    paid = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="What its copies cost, or null when none has a paid price.",
    )
    difference = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        allow_null=True,
        help_text="Value minus paid; null when either figure is unknown.",
    )
    valued = serializers.IntegerField(
        help_text="Physical copies of the series that could be valued."
    )
    unvalued = serializers.IntegerField(
        help_text="Physical copies of the series that could not be valued."
    )


class CollectionValuationSeriesPageSerializer(serializers.Serializer):
    """One page of the series valuation and its pagination block."""

    series = CollectionValuationSeriesSerializer(many=True)
    pagination = PaginationSerializer()
