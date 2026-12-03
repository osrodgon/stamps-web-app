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


class CollectionValuationBar(ft.Container):
    """The collapsed valuation: coverage, unvalued count and the way in.

    Args:
        valuation: the V1 summary.
        lang: the active language.
        on_open: called when the collector asks for the breakdown.
    """

    def __init__(
        self,
        valuation: dict,
        lang: str,
        on_open: Callable[[], None],
    ) -> None:
        super().__init__()
        self._valuation = valuation or {}
        self._lang = lang
        self._on_open = on_open

        valued = int(self._valuation.get("valued") or 0)
        physical = int(self._valuation.get("physical_copies") or 0)
        unvalued = int(self._valuation.get("unvalued") or 0)
        controls: list[ft.Control] = [
            LabelText(_("collections.valuation"), bold=True),
            ft.Text(
                _(
                    "collections.valuation_coverage",
                    valued=fmt_number(valued, self._lang, zero="0"),
                    total=fmt_number(physical, self._lang, zero="0"),
                ),
                size=FONT_SIZE_XS,
                color=GREY_700,
            ),
        ]
        if unvalued:
            controls.append(
                ft.Container(
                    content=ft.Text(
                        _("collections.valuation_unvalued", count=unvalued),
                        size=FONT_SIZE_XS,
                        color=AMBER_INK,
                    ),
                    bgcolor=AMBER_BG,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                    border_radius=999,
                )
            )
        controls.extend(
            [
                ft.Container(expand=True),
                LinkButton(
                    _("collections.valuation_open") + " ›",
                    on_click=self._open,
                    size=FONT_SIZE_XS,
                    underline=False,
                ),
            ]
        )
        self.content = ft.Row(
            controls=controls,
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.padding = ft.Padding.symmetric(horizontal=16, vertical=8)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.visible = physical > 0

    def _open(self, event: ft.ControlEvent) -> None:
        """Ask the page for the breakdown."""
        self._on_open()
