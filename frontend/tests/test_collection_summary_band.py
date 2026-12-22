"""Unit tests for the collection summary band (plan steps L3 and V4).

The band is built without a page, so the tests read the figures it composed: the
ring, the five stats, the money from the valuation summary and the coverage line.
"""

import flet as ft

from components.collection.collection_summary_band import CollectionSummaryBand
from components.colors import MINT_INK, RED
from components.constants import FONT_FAMILY_SMALL_CAPS
from components.table.column_def import fmt_currency
from core.translations import _
from core.viewport import Viewport


class Bands:
    """The data and the component these tests need."""

    @staticmethod
    def data(**overrides) -> dict:
        """One overview row; money lives in the valuation, not here."""
        row = {
            "id": 7,
            "name": "Reinado de Juan Carlos I",
            "series": 28,
            "stamps": 85,
            "total": 118,
            "complete": 25,
            "open": 3,
        }
        row.update(overrides)
        return row

    @staticmethod
    def valuation(**overrides) -> dict:
        """The V1 summary with figures that differ from each other."""
        summary = {
            "value": "1830.00",
            "paid": "1245.50",
            "difference": "584.50",
            "valued": 72,
            "physical_copies": 84,
            "unvalued": 12,
            "without_condition": 3,
            "without_price": 9,
        }
        summary.update(overrides)
        return summary

    @staticmethod
    def build(
        data=None,
        valuation=None,
        lang: str = "en",
        filters=None,
        actions=None,
        viewport=None,
    ) -> CollectionSummaryBand:
        return CollectionSummaryBand(
            data if data is not None else Bands.data(),
            lang,
            valuation=valuation if valuation is not None else Bands.valuation(),
            filters=filters,
            actions=actions,
            viewport=viewport,
        )


class TestFigures:
    """The ring and the five stats read their sources."""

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

    def test_the_money_comes_from_the_valuation(self) -> None:
        band = Bands.build()

        assert band._paid_value.value == fmt_currency("1245.50", "en")
        assert band._value_value.value == fmt_currency("1830.00", "en")
        assert band._difference_value.value == (
            f"+{fmt_currency('584.50', 'en')}"
        )
        assert band._difference_value.color == MINT_INK

    def test_the_coverage_sits_under_the_value(self) -> None:
        band = Bands.build()

        assert band._value_sub.value == _(
            "collections.valuation_coverage", valued="72", total="84"
        )

    def test_a_loss_is_red(self) -> None:
        band = Bands.build(valuation=Bands.valuation(difference="-40.00"))

        assert band._difference_value.value == f"−{fmt_currency('40.00', 'en')}"
        assert band._difference_value.color == RED

    def test_an_unknown_money_figure_is_an_em_dash(self) -> None:
        band = Bands.build(
            valuation=Bands.valuation(
                value=None, paid=None, difference=None
            )
        )

        assert band._paid_value.value == "—"
        assert band._value_value.value == "—"
        assert band._difference_value.value == "—"

    def test_no_valuation_says_why_the_value_is_a_dash(self) -> None:
        band = CollectionSummaryBand(Bands.data(), "en", valuation=None)

        assert band._value_value.value == "—"
        assert band._value_sub.value == _("collections.valuation_error")


class TestLabels:
    """The five figures of the card: caps, and on one line."""

    @staticmethod
    def stats(band: CollectionSummaryBand) -> list:
        """The stat columns of the figures row (the ring and the rules aside)."""
        return band._stat_columns

    def test_the_labels_come_from_the_catalogue_in_small_caps(self) -> None:
        """The text arrives as it is written; the face shapes the capitals."""
        columns = [column.controls[0] for column in self.stats(Bands.build())]

        assert [label.value for label in columns] == [
            _("collections.summary_series"),
            _("collections.summary_stamps"),
            _("collections.paid"),
            _("collections.valuation_value"),
            _("collections.valuation_difference"),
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
            3,
        ]


class TestStates:
    """What the band hides and what it leaves blank."""

    def test_a_collection_without_stamps_is_hidden(self) -> None:
        band = Bands.build(
            Bands.data(stamps=0, total=0, series=0, complete=0, open=0)
        )

        assert band.visible is False

    def test_no_paid_leaves_the_paid_a_dash(self) -> None:
        band = Bands.build(valuation=Bands.valuation(paid=None, difference=None))

        assert band._paid_value.value == "—"
        assert band._difference_value.value == "—"
        assert band._difference_sub.value == " "


class TestFilters:
    """The band hosts the filter row and can hide it for the valuation."""

    def test_the_filters_are_inside_the_band(self) -> None:
        filters = ft.Row(controls=[ft.Text("filter")])

        band = Bands.build(filters=filters)

        assert isinstance(band.content, ft.Column)
        assert band.content.controls[-1] is filters
        assert band.content.controls[-2] is band._filters_rule

    def test_the_filters_can_be_hidden_and_shown(self) -> None:
        filters = ft.Row(controls=[ft.Text("filter")])
        band = Bands.build(filters=filters)

        band.show_filters(False)
        assert filters.visible is False
        assert band._filters_rule.visible is False

        band.show_filters(True)
        assert filters.visible is True
        assert band._filters_rule.visible is True


class TestPhoneBand:
    """The phone band is compact, with details toggled inside the card."""

    @staticmethod
    def band(actions=None) -> CollectionSummaryBand:
        return Bands.build(
            filters=ft.Container(content=ft.Text("chips")),
            actions=actions,
            viewport=Viewport.from_width(390),
        )

    def test_phone_hides_the_sub_lines_and_shrinks_the_ring(self) -> None:
        band = self.band()

        assert band._phone is True
        assert all(sub.visible is False for sub in band._sub_lines)
        assert band._ring_stack.width == CollectionSummaryBand.PHONE_RING_SIZE
        assert band._ring.width == CollectionSummaryBand.PHONE_RING_SIZE
        assert band._percentage.size == 14
        assert band._stats_row.run_spacing == 6

    def test_phone_hides_the_filter_rule_and_keeps_the_filters(self) -> None:
        filters = ft.Container(content=ft.Text("chips"))
        band = Bands.build(filters=filters, viewport=Viewport.from_width(390))

        assert filters in band.content.controls
        assert band._filters_rule.visible is False

    def test_phone_adds_the_actions_row_with_the_details_toggle(self) -> None:
        actions = [ft.TextButton("Filters"), ft.Container(expand=True)]
        band = self.band(actions=actions)

        assert band.content.controls[-1] is band._actions_row
        assert band._actions_row.visible is True
        assert band._actions_row.controls[0] is band._detail_button
        assert band._detail_button in band._actions_row.controls
        assert actions[0] in band._actions_row.controls
        assert band._detail_button.height == 44

    def test_toggling_details_shows_and_hides_the_sublines(self) -> None:
        band = self.band()
        band._detail_button.content.value = _("ui.details")

        band._toggle_details()

        assert band._expanded is True
        assert all(sub.visible is True for sub in band._sub_lines)
        assert band._detail_button.content.value == _(
            "collections.summary_hide_details"
        )

        band._toggle_details()

        assert band._expanded is False
        assert all(sub.visible is False for sub in band._sub_lines)
        assert band._detail_button.content.value == _("ui.details")

    def test_desktop_keeps_every_sublin_and_no_actions_row(self) -> None:
        band = Bands.build(
            filters=ft.Container(content=ft.Text("filters")),
            actions=[ft.TextButton("Filters")],
            viewport=Viewport.from_width(1440),
        )

        assert band._phone is False
        assert all(sub.visible is True for sub in band._sub_lines)
        assert band._stats_row.run_spacing == 10
        assert band._actions_row not in band.content.controls

    def test_resizing_back_to_desktop_restores_the_band(self) -> None:
        band = self.band(actions=[ft.TextButton("Filters")])
        band._toggle_details()

        band.apply_viewport(Viewport.from_width(1440))

        assert band._expanded is False
        assert all(sub.visible is True for sub in band._sub_lines)
        assert band._actions_row not in band.content.controls
        assert band._detail_button.content.value == _("ui.details")

        band.apply_viewport(Viewport.from_width(390))

        assert all(sub.visible is False for sub in band._sub_lines)
        assert band.content.controls[-1] is band._actions_row
