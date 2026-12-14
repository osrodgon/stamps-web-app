"""The stamps of one year of the catalogue, for a collection (year add).

The shape is the series detail's, without a series: the year, every stamp of it with
the caller's `item` or `null`, and how many of them the collection holds. The stamp
serializer is reused so the dialog reads the same fields as in a series.
"""

from rest_framework import serializers

from collections_api.api.serializers.collection_issue_detail_serializer import (
    CollectionStampSerializer,
)


class CollectionYearFiguresSerializer(serializers.Serializer):
    """How much of the year the collection holds."""

    owned = serializers.IntegerField(
        help_text="How many stamps of the year the user owns."
    )
    total = serializers.IntegerField(
        help_text="How many stamps the year has."
    )


class CollectionCatalogueYearSerializer(serializers.Serializer):
    """The year, its stamps with the caller's copies, and the two figures."""

    year = serializers.IntegerField(help_text="The emission year.")
    stamps = CollectionStampSerializer(many=True)
    summary = CollectionYearFiguresSerializer()
