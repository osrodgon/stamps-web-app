"""Shared incremental-loading footer for phones and tablets.

The series list and both valuation tabs grow in batches below ``xl`` and end
with the same row: how many records are loaded out of the total, a «Cargar más»
fallback button, and a spinner while the next batch is in flight.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.buttons.default_button import DefaultButton
from components.buttons.touch_target import TouchTarget
from components.colors import GREY_700, SKY_BLUE
from components.constants import BUTTON_HEIGHT, FONT_SIZE_XS
from components.table.column_def import fmt_number
from core.translations import _
from core.viewport import Viewport


class LoadMoreFooter(ft.Container):
    """`N de M` counter, «Cargar más» fallback and loading spinner.

    Args:
        on_load_more: called when the fallback button is clicked; the page is
            responsible for scheduling the async request.
        status_key: locale key for the counter (e.g. ``collections.series_loaded``).
    """

    def __init__(
        self,
        on_load_more: Callable[[], None],
        status_key: str = "collections.series_loaded",
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._on_load_more = on_load_more
        self._status_key = status_key
        self._viewport: Optional[Viewport] = viewport
        self._status: ft.Text = ft.Text("", size=FONT_SIZE_XS, color=GREY_700)
        self._button: DefaultButton = DefaultButton(
            text=_("collections.load_more"),
            on_click=self._handle_click,
            expand=False,
        )
        self._spinner: ft.ProgressRing = ft.ProgressRing(
            width=18,
            height=18,
            stroke_width=2,
            color=SKY_BLUE,
            visible=False,
        )
        self._text: ft.Text = ft.Text(
            _("collections.loading_more"),
            size=FONT_SIZE_XS,
            color=GREY_700,
            visible=False,
        )
        self.visible = False
        self.padding = ft.Padding.symmetric(vertical=4)
        self.content = ft.Row(
            controls=[
                self._status,
                ft.Container(expand=True),
                self._button,
                self._spinner,
                self._text,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        if viewport is not None:
            self.apply_viewport(viewport)

    def apply_viewport(self, viewport: Viewport) -> None:
        """Give the button a 44 px touch height on phones/tablets."""
        self._viewport = viewport
        TouchTarget.apply_button(
            self._button, viewport, desktop_height=BUTTON_HEIGHT
        )

    def set_status_key(self, status_key: str) -> None:
        """Use another counter wording, such as stamps instead of series."""
        self._status_key = status_key

    def update_state(
        self,
        *,
        shown: int,
        total: int,
        loading: bool,
        has_more: bool,
        has_rows: bool,
        lang: str,
    ) -> None:
        """Paint the counter, fallback button and spinner for the current state."""
        self.visible = has_rows and (has_more or loading)
        self._status.value = (
            _(
                self._status_key,
                shown=fmt_number(shown, lang, zero="0"),
                total=fmt_number(total, lang, zero="0"),
            )
            if total
            else ""
        )
        self._button.visible = has_more and not loading
        self._spinner.visible = loading
        self._text.visible = loading

    def hide(self) -> None:
        """Hide the footer and reset its transient controls."""
        self.visible = False
        self._button.visible = False
        self._spinner.visible = False
        self._text.visible = False

    def _handle_click(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Schedule the next batch through the page's callback."""
        self._on_load_more()
