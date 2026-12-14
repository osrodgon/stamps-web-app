"""The years a collection touches, for the indicator of the series screen.

A row says how many series the year's catalogue has and how many of them the
collection holds at least one copy of. The screen reads the difference: `series`
minus `owned` is the number of series missing from that year.
"""

from rest_framework import serializers


class CollectionYearSerializer(serializers.Serializer):
    """One year of a collection."""

    year = serializers.IntegerField(help_text="The emission year.")
    series = serializers.IntegerField(
        help_text="How many series with stamps the catalogue has that year."
    )
    owned = serializers.IntegerField(
        help_text="How many of those series the collection holds at least one "
        "copy of."
    )


class CollectionYearsSerializer(serializers.Serializer):
    """The years of a collection, oldest first."""

    years = CollectionYearSerializer(many=True)
