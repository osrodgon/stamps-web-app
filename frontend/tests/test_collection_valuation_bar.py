"""Unit tests for the collapsed valuation bar (plan V4)."""

from unittest.mock import MagicMock

import flet as ft

from components.buttons.link_button import LinkButton
from components.collection.collection_valuation_bar import CollectionValuationBar
from core.translations import _
from core.viewport import Viewport


class Bars:
    """The summary and the bar these tests need."""

    @staticmethod
    def summary(**overrides) -> dict:
        summary = {
            "valued": 72,
            "physical_copies": 84,
            "unvalued": 12,
            "without_condition": 3,
            "without_price": 9,
        }
        summary.update(overrides)
        return summary

    @staticmethod
    def build(summary=None, on_open=None) -> CollectionValuationBar:
        return CollectionValuationBar(
            summary if summary is not None else Bars.summary(),
            "en",
            on_open=on_open or MagicMock(),
        )


class TestTheBar:
    def test_it_says_how_much_is_valued(self) -> None:
        bar = Bars.build()

        texts = [
            control.value
            for control in bar.content.controls
            if isinstance(control, ft.Text)
        ]
        assert _(
            "collections.valuation_coverage", valued="72", total="84"
        ) in texts

    def test_it_counts_the_unvalued_copies(self) -> None:
        bar = Bars.build()

        assert any(
            isinstance(control, ft.Container)
            and isinstance(control.content, ft.Text)
            and control.content.value
            == _("collections.valuation_unvalued", count=12)
            for control in bar.content.controls
        )

    def test_the_link_opens_the_breakdown(self) -> None:
        on_open = MagicMock()
        bar = Bars.build(on_open=on_open)
        link = next(
            control
            for control in bar.content.controls
            if isinstance(control, LinkButton)
        )

        link.on_click(None)

        on_open.assert_called_once_with()

    def test_a_collection_with_no_copies_is_hidden(self) -> None:
        bar = Bars.build(Bars.summary(physical_copies=0, valued=0, unvalued=0))

        assert bar.visible is False


class TestResponsiveValuationBar:
    """The bar stacks on phones/tablets and stays one line on desktop."""

    @staticmethod
    def build(viewport: Viewport) -> CollectionValuationBar:
        return CollectionValuationBar(
            Bars.summary(),
            "en",
            on_open=MagicMock(),
            viewport=viewport,
        )

    def test_desktop_stays_one_row(self) -> None:
        bar = self.build(Viewport.from_width(1440))

        assert isinstance(bar.content, ft.Row)

    def test_phone_puts_link_on_top_and_coverage_below(self) -> None:
        bar = self.build(Viewport.from_width(390))

        assert isinstance(bar.content, ft.Column)
        top, bottom = bar.content.controls
        assert isinstance(top, ft.Row)
        assert top.controls[0] is bar._label
        assert top.controls[-1] is bar._link
        assert isinstance(bottom, ft.Row)
        assert bottom.controls == [bar._coverage, bar._pill]

    def test_apply_viewport_switches_both_ways(self) -> None:
        bar = self.build(Viewport.from_width(1440))

        bar.apply_viewport(Viewport.from_width(390))
        assert isinstance(bar.content, ft.Column)

        bar.apply_viewport(Viewport.from_width(1440))
        assert isinstance(bar.content, ft.Row)
