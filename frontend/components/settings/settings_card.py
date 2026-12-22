"""A white card panel used by the Settings and Profile screens."""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import GREY_700, ROW_BORDER
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_XS,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
)
from components.text.label_text import LabelText


class SettingsCard(ft.Container):
    """A rounded white card with an optional small-caps title.

    Args:
        controls: the rows/controls inside the card.
        title: optional card heading in small capitals.
        bgcolor: optional card background (defaults to white).
        padding: optional inner padding.
    """

    def __init__(
        self,
        controls: Optional[list[ft.Control]] = None,
        title: Optional[str] = None,
        bgcolor: Optional[str] = None,
        padding: Optional[ft.Padding] = None,
    ) -> None:
        super().__init__()
        self.card_title: Optional[str] = title
        self.controls_list: list[ft.Control] = list(controls or [])
        self._heading: Optional[LabelText] = (
            LabelText(title, size=FONT_SIZE_XS, color=GREY_700)
            if title is not None
            else None
        )
        self._body: ft.Column = ft.Column(
            controls=(
                ([self._heading] if self._heading is not None else [])
                + self.controls_list
            ),
            spacing=8,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.content = self._body
        self.bgcolor = bgcolor or ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.padding = padding or ft.Padding.all(16)
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )

    def add_control(self, control: ft.Control) -> None:
        """Append a control to the card."""
        self.controls_list.append(control)
        self._body.controls = (
            ([self._heading] if self._heading is not None else [])
            + self.controls_list
        )
