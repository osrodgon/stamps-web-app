"""Unit tests for components/collection/collection_summary_band.py (plan step L3).

The band is built without a page, so the tests read the figures it composed: the ring,
the four stats and the two sub-lines that depend on the data.
"""

import flet as ft

from components.collection.collection_summary_band import CollectionSummaryBand
from components.constants import FONT_FAMILY_SMALL_CAPS
from components.table.column_def import fmt_currency
from core.translations import _


class Bands:
    """The data and the component these tests need."""

    @staticmethod
    def data(**overrides) -> dict:
        """One overview row with figures that differ from each other."""
        row = {
            "id": 7,
            "name": "Reinado de Juan Carlos I",
            "series": 28,
            "stamps": 85,
            "total": 118,
            "complete": 25,
            "open": 3,
            "paid": "1240.00",
            "catalogue": "1284700.00",
        }
        row.update(overrides)
        return row

    @staticmethod
    def build(data=None, lang: str = "en") -> CollectionSummaryBand:
        return CollectionSummaryBand(data if data is not None else Bands.data(), lang)


class TestFigures:
    """The ring and the four stats read the row."""

    def test_the_ring_is_the_owned_share(self) -> None:
        band = Bands.build()

        assert band._ring.value == 85 / 118
        assert band._percentage.value == "72%"

    def test_the_series_split(self) -> None:
        band = Bands.build()

        assert band._series_value.value == "28"
        assert band._split.value == _(
            "collections.summary_split", complete="25", open="3"
        )

    def test_the_stamps_owned_against_the_total(self) -> None:
        band = Bands.build()

        assert band._stamps_value.value == "85 / 118"
        assert band._to_find.value == _(
            "collections.summary_to_find", count="33"
        )

    def test_the_money(self) -> None:
        band = Bands.build()

        assert band._paid_value.value == fmt_currency("1240.00", "en")
        assert band._catalogue_value.value == fmt_currency("1284700.00", "en")
        assert band._over_paid.value == _(
            "collections.summary_over_paid",
            value=fmt_currency("1283460.00", "en"),
        )


class TestLabels:
    """The four figures of the card: caps, and on one line."""

    @staticmethod
    def stats(band: CollectionSummaryBand) -> list:
        """The stat columns of the figures row (the ring and the rules aside)."""
        return [
            control
            for control in band.content.controls[0].controls
            if isinstance(control, ft.Column)
        ]

    def test_the_labels_come_from_the_catalogue_in_small_caps(self) -> None:
        """The text arrives as it is written; the face shapes the capitals."""
        columns = [column.controls[0] for column in self.stats(Bands.build())]

        assert [label.value for label in columns] == [
            _("collections.summary_series"),
            _("collections.summary_stamps"),
            _("collections.paid"),
            _("collections.catalogue"),
        ]
        assert all(
            label.font_family == FONT_FAMILY_SMALL_CAPS for label in columns
        )

    def test_every_figure_keeps_its_third_line(self) -> None:
        """`Paid` has no line under it, and without it its label rose out of line."""
        assert [len(column.controls) for column in self.stats(Bands.build())] == [
            3,
            3,
            3,
            3,
        ]


class TestStates:
    """What the band hides and what it leaves blank."""

    def test_a_collection_without_stamps_is_hidden(self) -> None:
        band = Bands.build(Bands.data(stamps=0, total=0, series=0, complete=0, open=0))

        assert band.visible is False

    def test_no_catalogue_leaves_the_over_paid_blank(self) -> None:
        band = Bands.build(Bands.data(catalogue=None))

        assert band._catalogue_value.value == "-"
        assert band._over_paid.value == ""

    def test_no_paid_leaves_the_over_paid_blank(self) -> None:
        band = Bands.build(Bands.data(paid=None))

        assert band._paid_value.value == "-"
        assert band._over_paid.value == ""


class TestFilters:
    """The band can host the filter row under the figures, in the same card."""

    def test_the_filters_are_inside_the_band(self) -> None:
        filters = ft.Row(controls=[ft.Text("filter")])

        band = CollectionSummaryBand(Bands.data(), "en", filters=filters)

        assert isinstance(band.content, ft.Column)
        assert band.content.controls[-1] is filters
