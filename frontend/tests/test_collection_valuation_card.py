"""Unit tests for the open valuation card (plan V4)."""

from unittest.mock import MagicMock

import flet as ft

from components.buttons.link_button import LinkButton
from components.collection.collection_valuation_card import CollectionValuationCard
from components.colors import AMBER_INK, MINT_INK, RED
from components.table.table_pagination import TablePagination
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

    SERIES = [
        {
            "name": "Exposición de Málaga",
            "complete_copies": 2,
            "physical_copies": 10,
            "loose_copies": 0,
            "value": "360.00",
            "paid": "91.00",
            "difference": "269.00",
        },
        {
            "name": "Isabel II",
            "complete_copies": 1,
            "physical_copies": 9,
            "loose_copies": 4,
            "value": "340.00",
            "paid": "380.00",
            "difference": "-40.00",
        },
    ]

    STAMPS = [
        {
            "name": "50 ptas",
            "issue_name": "Exposición de Málaga",
            "condition_type": {"name": "Nuevo", "name_en": "New"},
            "quantity": 2,
            "value": "120.00",
        },
        {
            "name": "12 cuartos",
            "issue_name": "Isabel II",
            "condition_type": None,
            "quantity": 1,
            "value": None,
        },
    ]

    @staticmethod
    def summary(**overrides) -> dict:
        summary = {
            "value": "1830.00",
            "paid": "1245.50",
            "difference": "584.50",
            "valued": 80,
            "physical_copies": 93,
            "series": 12,
            "complete_copies": 5,
            "loose_copies": 44,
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
    def build(summary=None, on_close=None, **kwargs) -> CollectionValuationCard:
        return CollectionValuationCard(
            summary if summary is not None else Cards.summary(),
            "en",
            on_close=on_close or MagicMock(),
            **kwargs,
        )


class TextsOf:
    """The text controls of a card, to read what it painted."""

    @staticmethod
    def all(card: CollectionValuationCard) -> list:
        return [
            control
            for control in Texts.walk(card)
            if isinstance(control, ft.Text)
        ]

    @classmethod
    def joined(cls, card: CollectionValuationCard) -> str:
        return " · ".join(text.value or "" for text in cls.all(card))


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


class TestTheTables:
    """V5: the series and the individual copies, with their paginators."""

    def test_the_split_line_adds_up(self) -> None:
        texts = TextsOf.joined(Cards.build())

        assert _("collections.valuation_series_count", count="12") in texts
        assert _("collections.valuation_complete_copies", count="5") in texts
        assert _("collections.valuation_copies", count="93") in texts
        assert _("collections.valuation_loose_copies", count="44") in texts
        assert _("collections.valuation_series_hint") in texts

    def test_the_series_table_carries_its_rows(self) -> None:
        texts = TextsOf.joined(
            Cards.build(
                series=Cards.SERIES,
                series_pagination={"page": 1, "page_size": 10, "total": 12},
            )
        )

        assert "Exposición de Málaga" in texts
        assert "€360.00" in texts
        assert "€91.00" in texts
        assert "+€269.00" in texts
        assert "Isabel II" in texts
        assert "−€40.00" in texts

    def test_a_gain_is_green_and_a_loss_red(self) -> None:
        card = Cards.build(
            series=Cards.SERIES,
            series_pagination={"page": 1, "page_size": 10, "total": 2},
        )
        colours = {
            text.value: text.color
            for text in TextsOf.all(card)
            if text.value in ("+€269.00", "−€40.00")
        }

        assert colours["+€269.00"] == MINT_INK
        assert colours["−€40.00"] == RED

    def test_a_series_without_money_shows_dashes(self) -> None:
        row = dict(Cards.SERIES[1], value=None, paid=None, difference=None)
        card = Cards.build(
            series=[row],
            series_pagination={"page": 1, "page_size": 10, "total": 1},
        )

        assert any(
            text.value == "—" for text in TextsOf.all(card)
        )

    def test_the_stamp_table_writes_the_condition_in_the_language(self) -> None:
        texts = TextsOf.joined(
            Cards.build(
                stamps=Cards.STAMPS,
                stamps_pagination={"page": 1, "page_size": 25, "total": 2},
            )
        )

        assert "50 ptas" in texts
        assert "New" in texts

    def test_the_stamp_table_speaks_spanish(self) -> None:
        card = CollectionValuationCard(
            Cards.summary(),
            "es",
            on_close=MagicMock(),
            stamps=Cards.STAMPS,
            stamps_pagination={"page": 1, "page_size": 25, "total": 2},
        )

        assert "Nuevo" in TextsOf.joined(card)

    def test_an_unvalued_copy_is_amber_and_dashed(self) -> None:
        card = Cards.build(
            stamps=Cards.STAMPS,
            stamps_pagination={"page": 1, "page_size": 25, "total": 2},
        )
        dashes = [
            text
            for text in TextsOf.all(card)
            if text.value == "—" and text.color == AMBER_INK
        ]

        assert len(dashes) == 1

    def test_the_two_paginators_carry_state_and_callbacks(self) -> None:
        on_series = MagicMock()
        on_stamps = MagicMock()
        card = Cards.build(
            series=Cards.SERIES,
            series_pagination={"page": 2, "page_size": 10, "total": 12},
            stamps=Cards.STAMPS,
            stamps_pagination={"page": 1, "page_size": 25, "total": 84},
            on_series_page=on_series,
            on_stamps_page=on_stamps,
        )
        pagers = [
            control
            for control in Texts.walk(card)
            if isinstance(control, TablePagination)
        ]

        assert len(pagers) == 2
        assert [pager._total for pager in pagers] == [12, 84]
        assert pagers[0]._page == 2
        assert pagers[0]._on_page_change is on_series
        assert pagers[1]._on_page_change is on_stamps

    def test_the_foot_closes_with_the_collection_totals(self) -> None:
        texts = TextsOf.joined(Cards.build())

        assert _("collections.valuation_footnote") in texts
        assert _(
            "collections.valuation_totals",
            value="€1,830.00",
            paid="€1,245.50",
            difference="+€584.50",
        ) in texts


class TestStates:
    """Loading, empty and failed lists each say what they are."""

    def test_while_the_lists_travel_it_says_loading(self) -> None:
        assert _("common.loading") in TextsOf.joined(Cards.build())

    def test_an_empty_series_list_says_so(self) -> None:
        texts = TextsOf.joined(Cards.build(series=[]))

        assert _("collections.valuation_empty_series") in texts

    def test_an_empty_stamp_list_says_so(self) -> None:
        texts = TextsOf.joined(Cards.build(stamps=[]))

        assert _("collections.valuation_empty_stamps") in texts

    def test_a_failed_list_says_the_valuation_could_not_be_loaded(self) -> None:
        texts = TextsOf.joined(Cards.build(lists_error=True))

        assert _("collections.valuation_error") in texts
