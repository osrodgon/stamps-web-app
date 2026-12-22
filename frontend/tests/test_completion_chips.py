"""Unit tests for components/collection/completion_chips.py (plan step L4).

The chips read the counts the overview row brings and tell the page which completion
was chosen; the painting is read from the pill's border and colours.
"""

import flet as ft

from components.collection.completion_chips import CompletionChips
from components.colors import AMBER_INK, MINT_INK, ROW_BORDER, SKY_BLUE
from components.constants import FONT_SIZE_DEFAULT
from core.translations import _
from core.viewport import Viewport


class Chips:
    """The component and the summary row these tests need."""

    @staticmethod
    def summary(series: int = 28, open: int = 3, complete: int = 25) -> dict:
        return {"series": series, "open": open, "complete": complete}

    @staticmethod
    def build(changed=None, selected: str = "all") -> CompletionChips:
        changes = changed if changed is not None else []
        return CompletionChips(on_change=changes.append, lang="en", selected=selected)


class TestCounts:
    """The three pills carry the counts of the overview row."""

    def test_the_counts_are_filled(self) -> None:
        chips = Chips.build()

        chips.update_counts(Chips.summary())

        assert chips._counts["all"].value == "28"
        assert chips._counts["open"].value == "3"
        assert chips._counts["complete"].value == "25"

    def test_the_labels_come_from_the_locale(self) -> None:
        chips = Chips.build()

        assert chips._labels["all"].value == _("collections.filter_all")
        assert chips._labels["open"].value == _("collections.filter_open")
        assert chips._labels["complete"].value == _("collections.filter_complete")

    def test_the_word_and_its_count_share_the_size(self) -> None:
        """The figure is bold, not smaller: both at the body step (2026-12-02)."""
        chips = Chips.build()

        assert chips._labels["all"].size == FONT_SIZE_DEFAULT
        assert chips._counts["all"].size == FONT_SIZE_DEFAULT

    def test_open_and_complete_carry_their_colour_dot(self) -> None:
        chips = Chips.build()

        assert chips._dots["all"] is None
        assert chips._dots["open"].bgcolor == AMBER_INK
        assert chips._dots["complete"].bgcolor == MINT_INK

    def test_all_is_selected_at_build(self) -> None:
        chips = Chips.build()

        assert chips._selected == "all"
        assert chips._chips["all"].border.left.color == SKY_BLUE
        assert chips._chips["open"].border.left.color == ROW_BORDER


class TestSelection:
    """Choosing a pill paints it and asks the page for the new list."""

    def test_selecting_reports_the_key_and_repaints(self) -> None:
        changed: list = []
        chips = Chips.build(changed)

        chips._select("open")

        assert changed == ["open"]
        assert chips._selected == "open"
        assert chips._chips["open"].border.left.color == SKY_BLUE
        assert chips._chips["all"].border.left.color == ROW_BORDER

    def test_selecting_the_current_one_does_nothing(self) -> None:
        changed: list = []
        chips = Chips.build(changed)

        chips._select("all")

        assert changed == []

    def test_set_selected_does_not_tell_the_page(self) -> None:
        changed: list = []
        chips = Chips.build(changed)

        chips.set_selected("complete")

        assert changed == []
        assert chips._selected == "complete"

    def test_an_unknown_key_is_ignored(self) -> None:
        chips = Chips.build(selected="open")

        chips.set_selected("zzz")

        assert chips._selected == "open"


class TestResponsiveChips:
    """The pills stay on one row inside their ResponsiveRow cell."""

    def test_touch_pills_get_more_vertical_padding(self) -> None:
        chips = CompletionChips(on_change=lambda key: None, lang="en")
        desktop = chips._chips["all"].padding.top

        chips.apply_viewport(Viewport.from_width(390, 844))

        assert chips._chips["all"].padding.top > desktop
        assert chips._chips["all"].padding.top == 12

    def test_the_pill_row_does_not_wrap(self) -> None:
        chips = Chips.build()

        assert isinstance(chips.content, ft.Row)
        assert chips.content.wrap is not True
