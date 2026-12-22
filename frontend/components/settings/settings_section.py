"""A titled group of cards on the Settings hub."""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_XS
from components.text.label_text import LabelText
from core.viewport import Viewport


class SettingsSection(ft.Container):
    """A small-caps heading followed by one or more cards.

    Args:
        title: translated section heading.
        cards: cards (or other controls) that belong to the section.
    """

    def __init__(
        self,
        title: str,
        cards: Optional[list[ft.Control]] = None,
    ) -> None:
        super().__init__()
        self.section_title: str = title
        self.cards: list[ft.Control] = list(cards or [])
        self._heading: LabelText = LabelText(
            title,
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        self._column: ft.Column = ft.Column(
            controls=[self._heading, *self.cards],
            spacing=8,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.content = self._column
        self.padding = ft.Padding.only(top=4)

    def add_card(self, card: ft.Control) -> None:
        """Append a card to the section."""
        self.cards.append(card)
        self._column.controls = [self._heading, *self.cards]

    def apply_viewport(self, viewport: Viewport) -> None:
        """Forward the viewport to cards that can reflow themselves."""
        for card in self.cards:
            apply = getattr(card, "apply_viewport", None)
            if callable(apply):
                apply(viewport)
