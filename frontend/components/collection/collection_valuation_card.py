"""The open valuation card of a collection (plan V4, tables in V5).

V4 lands the card's head, the way back and the breakdown by condition. The series
and stamp tables and their paginators are V5; the page already hides the collection
list while this card is open.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.buttons.link_button import LinkButton
from components.colors import (
    AMBER_BG,
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    ROW_BORDER,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.table.column_def import fmt_currency, fmt_number
from components.text.label_text import LabelText
from core.translations import _


class CollectionValuationCard(ft.Container):
    """The valuation detail: head, coverage and the condition breakdown.

    Args:
        valuation: the V1 summary.
        lang: the active language.
        on_close: called to put the collection list back.
    """

    def __init__(
        self,
        valuation: dict,
        lang: str,
        on_close: Callable[[], None],
    ) -> None:
        super().__init__()
        self._valuation = valuation or {}
        self._lang = lang
        self._on_close = on_close

        self.content = ft.Column(
            controls=[
                self.__head(),
                self.__breakdown(),
            ],
            spacing=14,
            tight=True,
        )
        self.padding = ft.Padding.all(16)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=4,
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
            offset=ft.Offset(0, 1),
        )

    def __head(self) -> ft.Row:
        """The title, what it measures, the unvalued count and `Hide`."""
        unvalued = int(self._valuation.get("unvalued") or 0)
        controls: list[ft.Control] = [
            LabelText(_("collections.valuation"), bold=True),
            ft.Text(
                _("collections.valuation_hint"),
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
                    _("collections.valuation_close") + " ‹",
                    on_click=self._close,
                    size=FONT_SIZE_XS,
                    underline=False,
                ),
            ]
        )
        return ft.Row(
            controls=controls,
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __breakdown(self) -> ft.Row:
        """The three condition columns: what is valued and what is not."""
        new = (self._valuation.get("by_condition") or {}).get("new") or {}
        used = (self._valuation.get("by_condition") or {}).get("used") or {}
        unvalued = int(self._valuation.get("unvalued") or 0)
        without_condition = int(
            self._valuation.get("without_condition") or 0
        )
        without_price = int(self._valuation.get("without_price") or 0)

        if unvalued:
            not_valued = " · ".join(
                part
                for part in (
                    _(
                        "collections.valuation_without_condition",
                        count=without_condition,
                    )
                    if without_condition
                    else "",
                    _(
                        "collections.valuation_without_price",
                        count=without_price,
                    )
                    if without_price
                    else "",
                )
                if part
            )
        else:
            not_valued = _("collections.valuation_all_valued")

        return ft.Row(
            controls=[
                self.__mini(
                    _("collections.valuation_new"),
                    self.__money(new.get("value")),
                    self.__copies(new.get("copies")),
                ),
                self.__mini(
                    _("collections.valuation_used"),
                    self.__money(used.get("value")),
                    self.__copies(used.get("copies")),
                ),
                self.__mini(
                    _("collections.valuation_unvalued_label"),
                    "—",
                    not_valued,
                    amber=True,
                ),
            ],
            spacing=24,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    def __mini(
        self,
        label: str,
        value: str,
        note: str,
        amber: bool = False,
    ) -> ft.Column:
        """One condition: label, its figure and the line under it."""
        return ft.Column(
            controls=[
                LabelText(label),
                ft.Text(
                    value,
                    size=FONT_SIZE_SMALL_HEADING,
                    weight=ft.FontWeight.BOLD,
                    color=DARK_BLUE_GREY,
                ),
                ft.Text(
                    note,
                    size=FONT_SIZE_XS,
                    color=AMBER_INK if amber else GREY_700,
                ),
            ],
            spacing=2,
            tight=True,
            expand=True,
        )

    def __money(self, value: Optional[object]) -> str:
        """The value of one condition, or an em dash when it has none."""
        if value is None:
            return "—"
        return fmt_currency(value, self._lang)

    def __copies(self, copies: object) -> str:
        """`52 stamps`, or a blank line when the condition has no valued copies."""
        count = int(copies or 0)
        if not count:
            return " "
        return _(
            "collections.valuation_copies",
            count=fmt_number(count, self._lang, zero="0"),
        )

    def _close(self, event: ft.ControlEvent) -> None:
        """Ask the page to put the collection list back."""
        self._on_close()
