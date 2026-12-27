"""Shared loading feedback for phones and tablets.

Desktop keeps the house rule: a thin bar on a blank screen and a fade when
there is content. Below ``xl`` that is too subtle, so every screen adds a
pinned top bar and a small spinner chip over the content while a request runs.
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import GREY_700, ROW_BORDER, SKY_BLUE
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_XS,
)
from core.translations import _
from core.viewport import Viewport


class LoadingFeedback(ft.Container):
    """Pinned bar and spinner chip shown on mobile while a request is running."""

    def __init__(self, viewport: Optional[Viewport] = None) -> None:
        """Build the overlay for the current viewport."""
        self._viewport = viewport or Viewport.from_width(None)
        self._loading = False
        self._has_content = False
        self._bar: ft.ProgressBar = ft.ProgressBar(
            color=SKY_BLUE,
            height=3,
            visible=False,
        )
        self._spinner: ft.ProgressRing = ft.ProgressRing(
            width=22,
            height=22,
            stroke_width=2,
            color=SKY_BLUE,
            visible=False,
        )
        self._text: ft.Text = ft.Text(
            _("ui.loading"),
            size=FONT_SIZE_XS,
            color=GREY_700,
            font_family="Roboto",
            visible=False,
        )
        self._chip: ft.Container = ft.Container(
            visible=False,
            bgcolor=ft.Colors.WHITE,
            border_radius=CARD_BORDER_RADIUS,
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            content=ft.Row(
                controls=[self._spinner, self._text],
                spacing=8,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )
        super().__init__(
            content=ft.Stack(
                controls=[
                    ft.Container(
                        alignment=ft.Alignment.TOP_CENTER,
                        content=self._bar,
                    ),
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        content=self._chip,
                    ),
                ],
                expand=True,
            ),
            expand=True,
            ignore_interactions=True,
        )
        self._paint()

    def set_state(self, loading: bool, has_content: bool) -> None:
        """Update the overlay for a request starting or ending."""
        self._loading = loading
        self._has_content = has_content
        self._paint()

    def apply_viewport(self, viewport: Viewport) -> None:
        """Reflow the overlay when crossing the desktop boundary."""
        self._viewport = viewport
        self._paint()

    def _paint(self) -> None:
        """Show the feedback only on phones and tablets while loading."""
        show = self._loading and not self._viewport.is_desktop
        self._bar.visible = show
        self._chip.visible = show
        self._spinner.visible = show
        self._text.visible = show
        self._chip.border = (
            ft.Border.all(1, ROW_BORDER) if self._has_content else None
        )
        self._chip.shadow = (
            ft.BoxShadow(
                blur_radius=6,
                color=ft.Colors.with_opacity(0.12, ft.Colors.BLACK),
                offset=ft.Offset(0, 2),
            )
            if self._has_content
            else None
        )
