"""Compact basic info card for a series on phones and tablets.

Only the country and the stamp type are visible; the full catalogue record
(printer, year, perforation, print type, artist, paper and description) opens
in a bottom sheet through the ``Full record`` link.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.buttons.link_button import LinkButton
from components.colors import GREY_700, ROW_BORDER
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_XS,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    TOUCH_TARGET,
)
from components.text.label_text import LabelText
from core.translations import _


class IssueInfoCard(ft.Container):
    """Two basic facts and a link that opens the full record sheet.

    Args:
        issue: the detail payload's issue dict.
        on_open: called when ``Full record`` is clicked.
    """

    def __init__(
        self,
        issue: dict,
        on_open: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._issue: dict = issue
        self._on_open: Optional[Callable[[], None]] = on_open
        self._country: str = issue.get("country") or "-"
        self._stamp_type: str = issue.get("stamp_type") or "-"
        self._cells: list[ft.Container] = [
            self._cell(_("common.country"), self._country),
            self._cell(_("common.stamp_type"), self._stamp_type),
        ]
        self._link: LinkButton = LinkButton(
            _("collections.full_record") + " ›",
            on_click=self._handle_open,
            size=FONT_SIZE_XS,
            underline=False,
            padding=ft.Padding.symmetric(horizontal=4),
        )
        self._link.height = TOUCH_TARGET
        self.content = ft.Column(
            controls=[
                ft.ResponsiveRow(
                    controls=self._cells,
                    spacing=12,
                    run_spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Row(
                    controls=[self._link],
                    alignment=ft.MainAxisAlignment.START,
                    spacing=0,
                ),
            ],
            spacing=2,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.padding = ft.Padding.symmetric(horizontal=12, vertical=6)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )

    @staticmethod
    def _cell(label: str, value: str) -> ft.Container:
        """One basic fact: a small label over its value."""
        cell = ft.Container(
            content=ft.Column(
                controls=[
                    LabelText(label),
                    ft.Text(value, size=FONT_SIZE_DEFAULT, color=GREY_700),
                ],
                spacing=2,
                tight=True,
            ),
        )
        cell.col = {"xs": 6}
        return cell

    def _handle_open(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Ask the page to open the full record sheet."""
        if self._on_open is not None:
            self._on_open()
