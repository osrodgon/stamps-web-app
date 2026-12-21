"""The one-line valuation bar of a collection (plan V4).

Collapsed is the default: the band already carries the value and the difference, so
the bar only says how much of the collection is valued and offers the detail.
"""

from __future__ import annotations

from typing import Callable

import flet as ft

from components.buttons.link_button import LinkButton
from components.colors import AMBER_BG, AMBER_INK, GREY_700, ROW_BORDER
from components.constants import CARD_BORDER_RADIUS, FONT_SIZE_XS
from components.table.column_def import fmt_number
from components.text.label_text import LabelText
from core.translations import _
from core.viewport import Viewport


class CollectionValuationBar(ft.Container):
    """The collapsed valuation: coverage, unvalued count and the way in.

    Args:
        valuation: the V1 summary.
        lang: the active language.
        on_open: called when the collector asks for the breakdown.
        viewport: initial viewport classification (desktop by default).
    """

    def __init__(
        self,
        valuation: dict,
        lang: str,
        on_open: Callable[[], None],
        viewport: Viewport | None = None,
    ) -> None:
        super().__init__()
        self._valuation = valuation or {}
        self._lang = lang
        self._on_open = on_open
        self._viewport: Viewport = viewport or Viewport.from_width(None)
        self._desktop: bool = self._viewport.is_desktop

        valued = int(self._valuation.get("valued") or 0)
        physical = int(self._valuation.get("physical_copies") or 0)
        unvalued = int(self._valuation.get("unvalued") or 0)
        self._label: ft.Control = LabelText(
            _("collections.valuation"), bold=True
        )
        self._coverage: ft.Text = ft.Text(
            _(
                "collections.valuation_coverage",
                valued=fmt_number(valued, self._lang, zero="0"),
                total=fmt_number(physical, self._lang, zero="0"),
            ),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        self._pill: ft.Container | None = None
        if unvalued:
            self._pill = ft.Container(
                content=ft.Text(
                    _("collections.valuation_unvalued", count=unvalued),
                    size=FONT_SIZE_XS,
                    color=AMBER_INK,
                ),
                bgcolor=AMBER_BG,
                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                border_radius=999,
            )
        self._link: LinkButton = LinkButton(
            _("collections.valuation_open") + " ›",
            on_click=self._open,
            size=FONT_SIZE_XS,
            underline=False,
        )
        self._paint()
        self.padding = ft.Padding.symmetric(horizontal=16, vertical=8)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.visible = physical > 0

    def _paint(self) -> None:
        """One line on desktop; label+link over coverage+pill on touch."""
        if self._desktop:
            controls: list[ft.Control] = [self._label, self._coverage]
            if self._pill is not None:
                controls.append(self._pill)
            controls.extend([ft.Container(expand=True), self._link])
            self.content = ft.Row(
                controls=controls,
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            return
        bottom: list[ft.Control] = [self._coverage]
        if self._pill is not None:
            bottom.append(self._pill)
        self.content = ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        self._label,
                        ft.Container(expand=True),
                        self._link,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    controls=bottom,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=4,
            tight=True,
        )

    def apply_viewport(self, viewport: Viewport) -> None:
        """Switch between the one-line and two-line compositions."""
        self._viewport = viewport
        desktop = viewport.is_desktop
        if desktop == self._desktop:
            return
        self._desktop = desktop
        self._paint()

    def _open(self, event: ft.ControlEvent) -> None:
        """Ask the page for the breakdown."""
        self._on_open()
