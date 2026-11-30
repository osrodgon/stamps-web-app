"""Unit tests for components/text/expandable_text.py (plan step D1)."""

from unittest.mock import MagicMock

import flet as ft

from components.text.expandable_text import ExpandableText
from core.translations import _


LONG = "Una descripción larga. " * 12
SHORT = "Una nota corta."


class TestExpandableText:
    """The paragraph clamps, opens and closes; the link only appears when needed."""

    def test_a_long_text_shows_the_link(self) -> None:
        block = ExpandableText(LONG, max_lines=2)

        assert block._text.max_lines == 2
        assert block._text.tooltip == LONG
        assert block._text.text_align == ft.TextAlign.JUSTIFY
        assert block._link.visible is True
        assert block._link.content.value == _("common.more")

    def test_a_short_text_has_no_link(self) -> None:
        block = ExpandableText(SHORT, max_lines=2)

        assert block._link.visible is False

    def test_the_link_expands_and_collapses(self) -> None:
        block = ExpandableText(LONG, max_lines=2)
        block.update = MagicMock()

        block._toggle(MagicMock())

        assert block._text.max_lines == 1000
        assert block._link.content.value == _("common.less")

        block._toggle(MagicMock())

        assert block._text.max_lines == 2
        assert block._link.content.value == _("common.more")

    def test_it_is_a_column_with_the_text_and_the_link(self) -> None:
        block = ExpandableText(LONG)

        assert isinstance(block, ft.Column)
        assert block.controls == [block._text, block._link]
