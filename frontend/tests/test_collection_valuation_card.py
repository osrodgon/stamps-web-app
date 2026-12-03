"""Unit tests for the open valuation card (plan V4)."""

from unittest.mock import MagicMock

import flet as ft

from components.buttons.link_button import LinkButton
from components.collection.collection_valuation_card import CollectionValuationCard
from core.translations import _


class Texts:
    """Every visible string of a control tree."""

    @classmethod
    def of(cls, control) -> list[str]:
        found: list[str] = []
        if isinstance(control, ft.Text):
            found.append(control.value or "")
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.of(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.of(content))
        return found

    @classmethod
    def walk(cls, control) -> list:
        """Every control of the tree, containers included."""
        found: list = [control]
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.walk(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.walk(content))
        return found


class Cards:
    """The summary and the card these tests need."""

    @staticmethod
    def summary(**overrides) -> dict:
        summary = {
            "unvalued": 12,
            "without_condition": 3,
            "without_price": 9,
            "by_condition": {
                "new": {"copies": 52, "value": "1350.00"},
                "used": {"copies": 20, "value": "480.00"},
            },
        }
        summary.update(overrides)
        return summary

    @staticmethod
    def build(summary=None, on_close=None) -> CollectionValuationCard:
        return CollectionValuationCard(
            summary if summary is not None else Cards.summary(),
            "en",
            on_close=on_close or MagicMock(),
        )


class TestTheCard:
    def test_it_shows_the_condition_breakdown(self) -> None:
        texts = " · ".join(Texts.of(Cards.build()))

        assert _("collections.valuation_new") in texts
        assert "€1,350.00" in texts
        assert "52 stamps" in texts
        assert _("collections.valuation_used") in texts
        assert "€480.00" in texts
        assert "20 stamps" in texts

    def test_it_says_what_is_not_valued(self) -> None:
        texts = " · ".join(Texts.of(Cards.build()))

        assert _("collections.valuation_without_condition", count=3) in texts
        assert _("collections.valuation_without_price", count=9) in texts

    def test_a_fully_valued_collection_says_so(self) -> None:
        summary = Cards.summary(
            unvalued=0, without_condition=0, without_price=0
        )
        texts = " · ".join(Texts.of(Cards.build(summary)))

        assert _("collections.valuation_all_valued") in texts

    def test_the_close_link_puts_the_list_back(self) -> None:
        on_close = MagicMock()
        card = Cards.build(on_close=on_close)
        link = next(
            control
            for control in Texts.walk(card)
            if isinstance(control, LinkButton)
        )

        link.on_click(None)

        on_close.assert_called_once_with()
