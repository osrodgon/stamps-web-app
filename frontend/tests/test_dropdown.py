"""Unit tests for components/form/dropdown.py.

The one thing this component adds to `ft.Dropdown` beyond the look is the event:
Flet 0.84 fires `on_select` and has no `on_change`, and assigning the wrong name is
silent — the control paints the new value and the handler never runs.
"""

from unittest.mock import MagicMock

import flet as ft

from components.constants import FONT_FAMILY_SMALL_CAPS
from components.form.dropdown import Dropdown


class Options:
    """The tiny option list every test shares."""

    @staticmethod
    def build() -> list:
        return [
            ft.dropdown.Option(key="date_asc", text="Date up"),
            ft.dropdown.Option(key="name", text="Name"),
        ]

    @staticmethod
    def dropdown(on_change=None) -> Dropdown:
        return Dropdown(
            label="SORT",
            options=Options.build(),
            value="date_asc",
            on_change=on_change,
        )


class TestTheEvent:
    """`on_change` reaches the callback Flet actually fires."""

    def test_the_handler_is_wired_to_on_select(self) -> None:
        """Flet 0.84 has no `on_change`: the event of a dropdown is `on_select`."""
        handler = MagicMock()

        assert Options.dropdown(handler).on_select is handler

    def test_no_handler_leaves_the_event_empty(self) -> None:
        assert Options.dropdown().on_select is None

    def test_the_value_is_the_one_asked_for(self) -> None:
        assert Options.dropdown().value == "date_asc"


class TestTheLook:
    """The house look, which is why this class exists at all."""

    def test_the_label_is_the_one_given(self) -> None:
        assert Options.dropdown().label == "SORT"

    def test_the_options_are_the_ones_given(self) -> None:
        assert [option.key for option in Options.dropdown().options] == [
            "date_asc",
            "name",
        ]

    def test_it_wears_the_underline_by_default(self) -> None:
        assert Options.dropdown().border == ft.InputBorder.UNDERLINE


class TestTheLabel:
    """The label shares the field's preset, so it is the house one."""

    def test_the_label_is_the_house_one(self) -> None:
        dropdown = Dropdown(label="Condición", options=Options.build())

        assert dropdown.label_style.font_family == FONT_FAMILY_SMALL_CAPS
