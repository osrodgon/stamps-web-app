"""The summary band of one collection, above its series (plan steps L3 and V4).

The head says the name and a bare `Series · Stamps` line; this band answers the
question the screen exists for: how complete the collection is, what is still
missing, what it cost and what it is worth. The completeness figures come from the
overview row; the value, the paid price and the difference come from the valuation
summary (V1), because the catalogue value depends on the condition and the quantity
of each copy.
"""

from __future__ import annotations

from typing import List, Optional

import flet as ft

from components.buttons.link_button import LinkButton
from components.buttons.touch_target import TouchTarget
from components.colors import (
    BG_ALT,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    RED,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.table.column_def import fmt_currency, fmt_number
from components.text.label_text import LabelText
from core.translations import _
from core.viewport import Viewport


class CollectionSummaryBand(ft.Container):
    """Ring, series, stamps, paid, value and difference of one collection.

    Args:
        summary: the overview row (`series`, `stamps`, `total`, `complete`, `open`).
        lang: the active language, for separators and the money.
        valuation: the V1 summary (`value`, `paid`, `difference`, `valued`,
            `physical_copies`, `unvalued`); when it is missing the money figures are
            a dash.
        filters: an optional filter row drawn under the figures, inside the same
            card (plan L3b). The band owns the frame; the page owns the controls.
        actions: optional controls shown beside the phone's details toggle
            (the filters button and the valuation link).
        viewport: initial viewport classification (desktop by default).
    """

    RING_SIZE: int = 66
    PHONE_RING_SIZE: int = 56
    RING_STROKE: int = 8
    PHONE_RING_STROKE: int = 7
    HAIRLINE_HEIGHT: int = 40
    BAND_SPACING: int = 22
    #: 12-column grid spans: phone/tablet 4 each (two rows of three),
    #: desktop 2 each (one row of six).
    CELL_COLUMNS: dict = {
        "xs": 4,
        "sm": 4,
        "md": 4,
        "lg": 4,
        "xl": 2,
    }
    GRID_SPACING: dict = {"xs": 8, "md": 12, "xl": BAND_SPACING}

    def __init__(
        self,
        summary: dict,
        lang: str,
        valuation: Optional[dict] = None,
        filters: Optional[ft.Control] = None,
        actions: Optional[List[ft.Control]] = None,
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._summary: dict = summary or {}
        self._valuation: dict = valuation or {}
        self._lang: str = lang
        self._filters: Optional[ft.Control] = filters
        self._filters_rule: Optional[ft.Container] = None
        self._filters_shown: bool = True
        self._actions: List[ft.Control] = list(actions or [])
        self._hairlines: List[ft.Container] = []
        self._sub_lines: List[ft.Text] = []
        self._expanded: bool = False
        self._phone: bool = False
        self._viewport: Viewport = viewport or Viewport.from_width(None)

        self._series: int = int(self._summary.get("series") or 0)
        self._stamps: int = int(self._summary.get("stamps") or 0)
        self._total: int = int(self._summary.get("total") or 0)
        self._complete: int = int(self._summary.get("complete") or 0)
        self._open: int = int(self._summary.get("open") or 0)
        self._paid = self._valuation.get("paid")
        self._value = self._valuation.get("value")
        self._difference = self._valuation.get("difference")
        self._valued = int(self._valuation.get("valued") or 0)
        self._physical = int(self._valuation.get("physical_copies") or 0)

        self._ring: ft.ProgressRing = self.__ring()
        self._percentage: ft.Text = self.__percentage()
        self._series_value: ft.Text = self.__value(
            fmt_number(self._series, self._lang, zero="0")
        )
        self._split: ft.Text = self.__sub(
            _(
                "collections.summary_split",
                complete=fmt_number(self._complete, self._lang, zero="0"),
                open=fmt_number(self._open, self._lang, zero="0"),
            )
        )
        self._stamps_value: ft.Text = self.__value(
            f"{fmt_number(self._stamps, self._lang, zero='0')} / "
            f"{fmt_number(self._total, self._lang, zero='0')}"
        )
        self._to_find: ft.Text = self.__sub(
            _(
                "collections.summary_to_find",
                count=fmt_number(
                    max(self._total - self._stamps, 0), self._lang, zero="0"
                ),
            )
        )
        self._paid_value: ft.Text = self.__value(self.__money(self._paid))
        self._value_value: ft.Text = self.__value(self.__money(self._value))
        self._value_sub: ft.Text = self.__sub(self.__coverage())
        self._difference_value: ft.Text = self.__value(
            self.__signed(self._difference)
        )
        self._difference_value.color = self.__difference_color()
        self._difference_sub: ft.Text = self.__sub(
            _("collections.valuation_difference_hint")
            if self._difference is not None
            else " "
        )
        self._paid_sub: ft.Text = self.__sub(" ")
        self._sub_lines = [
            self._split,
            self._to_find,
            self._paid_sub,
            self._value_sub,
            self._difference_sub,
        ]

        self._stat_columns: List[ft.Column] = [
            self.__stat(
                _("collections.summary_series"), self._series_value, self._split
            ),
            self.__stat(
                _("collections.summary_stamps"), self._stamps_value, self._to_find
            ),
            self.__stat(
                _("collections.paid"), self._paid_value, self._paid_sub
            ),
            self.__stat(
                _("collections.valuation_value"),
                self._value_value,
                self._value_sub,
            ),
            self.__stat(
                _("collections.valuation_difference"),
                self._difference_value,
                self._difference_sub,
            ),
        ]
        ring_stack = ft.Stack(
            controls=[self._ring, self._percentage],
            width=self.RING_SIZE,
            height=self.RING_SIZE,
            alignment=ft.Alignment.CENTER,
        )
        self._ring_stack: ft.Stack = ring_stack
        cells: List[ft.Control] = [
            ft.Container(
                content=ring_stack,
                col=self.CELL_COLUMNS,
                alignment=ft.Alignment.CENTER_LEFT,
            )
        ]
        for column in self._stat_columns:
            cells.append(self.__stat_cell(column))
        stats = ft.ResponsiveRow(
            controls=cells,
            spacing=self.GRID_SPACING,
            run_spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._stats_row: ft.ResponsiveRow = stats
        if filters is not None:
            self._filters_rule = ft.Container(height=1, bgcolor=ROW_BORDER)
        self._detail_button: LinkButton = LinkButton(
            _("ui.details"),
            on_click=self._toggle_details,
            size=FONT_SIZE_DEFAULT,
            underline=False,
            padding=ft.Padding.symmetric(horizontal=4),
        )
        self._actions_row: ft.Row = ft.Row(
            controls=[self._detail_button, *self._actions],
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._body: ft.Column = ft.Column(
            controls=[],
            spacing=10,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self._paint_body()
        self.content = self._body
        self.padding = ft.Padding.symmetric(horizontal=20, vertical=12)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )
        self.visible = self._total > 0
        self.apply_viewport(self._viewport)

    def apply_viewport(self, viewport: Viewport) -> None:
        """Reflow the band: hide rules on wrapped rows and adjust padding.

        The grid itself is declarative (``ResponsiveRow``); this keeps the
        vertical separators only on the desktop single row and matches the
        compact paddings on phones/tablets. On phones the stat sublines start
        hidden behind the details toggle and the band carries the actions row.

        Args:
            viewport: the current viewport classification.
        """
        self._viewport = viewport
        phone = viewport.is_phone
        desktop = viewport.is_desktop
        if not phone and self._phone:
            self._expanded = False
            self._detail_button.content.value = _("ui.details")
        self._phone = phone
        for hairline in self._hairlines:
            hairline.visible = desktop
        ring_size = self.PHONE_RING_SIZE if phone else self.RING_SIZE
        self._ring_stack.width = ring_size
        self._ring_stack.height = ring_size
        self._ring.width = ring_size
        self._ring.height = ring_size
        self._ring.stroke_width = (
            self.PHONE_RING_STROKE if phone else self.RING_STROKE
        )
        self._percentage.size = (
            FONT_SIZE_DEFAULT if phone else FONT_SIZE_SMALL_HEADING
        )
        self._stats_row.run_spacing = 6 if phone else 10
        self._apply_sub_lines()
        TouchTarget.apply_button(self._detail_button, viewport)
        if self._filters is not None:
            self._filters.visible = self._filters_shown
        if self._filters_rule is not None:
            self._filters_rule.visible = self._filters_shown and not phone
        self._actions_row.visible = phone
        if phone:
            self.padding = ft.Padding.symmetric(horizontal=12, vertical=8)
        elif viewport.is_tablet:
            self.padding = ft.Padding.symmetric(horizontal=20, vertical=14)
        else:
            self.padding = ft.Padding.symmetric(horizontal=20, vertical=12)
        self._paint_body()

    def _paint_body(self) -> None:
        """Mount the stats, filters and (on phones) the actions row."""
        controls: List[ft.Control] = [self._stats_row]
        if self._filters is not None:
            controls.append(self._filters_rule)
            controls.append(self._filters)
        if self._phone:
            controls.append(self._actions_row)
        self._body.controls = controls
        self._body.spacing = 8 if self._phone else 10

    def _apply_sub_lines(self) -> None:
        """Show the sublines on wider screens or when expanded on phones."""
        visible = (not self._phone) or self._expanded
        for sub in self._sub_lines:
            sub.visible = visible

    def _toggle_details(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Expand or collapse the phone's stat sublines."""
        self._expanded = not self._expanded
        self._apply_sub_lines()
        self._detail_button.content.value = (
            _("collections.summary_hide_details")
            if self._expanded
            else _("ui.details")
        )
        try:
            self.update()
        except RuntimeError:
            # Built before it is on the page: the next paint reads the state.
            pass

    def show_filters(self, visible: bool) -> None:
        """Show or hide the filter row the band hosts (the valuation takes its place)."""
        self._filters_shown = visible
        if self._filters is not None:
            self._filters.visible = visible
        if self._filters_rule is not None:
            self._filters_rule.visible = visible and not self._phone

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    def __ring(self) -> ft.ProgressRing:
        """The completeness ring; determinate, so it paints a share, not a spin."""
        value = (self._stamps / self._total) if self._total else 0
        return ft.ProgressRing(
            value=value,
            width=self.RING_SIZE,
            height=self.RING_SIZE,
            stroke_width=self.RING_STROKE,
            color=SKY_BLUE,
            bgcolor=BG_ALT,
        )

    def __percentage(self) -> ft.Text:
        """`72%` in the middle of the ring."""
        text = f"{round(self._stamps * 100 / self._total)}%" if self._total else "—"
        return ft.Text(
            text,
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
        )

    def __value(self, text: str) -> ft.Text:
        """One of the figures."""
        return ft.Text(
            text,
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
            color=DARK_BLUE_GREY,
        )

    @staticmethod
    def __sub(text: str, color: str = GREY_700) -> ft.Text:
        """The line under a figure."""
        return ft.Text(text, size=FONT_SIZE_XS, color=color)

    def __stat(
        self,
        label: str,
        value: ft.Text,
        sub: Optional[ft.Text] = None,
    ) -> ft.Column:
        """A label, its figure and the line under it.

        The third line is always there, blank when the figure has nothing to add.
        Without it that column was a line shorter and, centred with its neighbours,
        its label did not sit on the same height as theirs — which is what happened
        to `Paid`, the only figure that never has a line below.
        """
        return ft.Column(
            controls=[
                LabelText(label),
                value,
                sub if sub is not None else self.__sub(" "),
            ],
            spacing=2,
            tight=True,
        )

    def __stat_cell(self, column: ft.Column) -> ft.Container:
        """One stat in its grid cell, with the desktop-only left hairline."""
        hairline = self.__hairline()
        self._hairlines.append(hairline)
        column.expand = True
        return ft.Container(
            content=ft.Row(
                controls=[hairline, column],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            col=self.CELL_COLUMNS,
            alignment=ft.Alignment.CENTER_LEFT,
        )

    def __hairline(self) -> ft.Container:
        """A separator between two figures."""
        return ft.Container(
            width=1,
            height=self.HAIRLINE_HEIGHT,
            bgcolor=ROW_BORDER,
        )

    def __money(self, value: object) -> str:
        """A money figure, or an em dash when the valuation does not know it."""
        if value is None:
            return "—"
        return fmt_currency(value, self._lang)

    def __signed(self, value: object) -> str:
        """`+€584.50`, `−€40.00` or `—`; the sign goes before the symbol."""
        if value is None:
            return "—"
        amount = float(value)
        if amount == 0:
            return fmt_currency(0, self._lang)
        formatted = fmt_currency(abs(amount), self._lang)
        return f"+{formatted}" if amount > 0 else f"−{formatted}"

    def __difference_color(self) -> str:
        """Green for a gain, red for a loss; the figure's own ink otherwise."""
        if self._difference is None:
            return DARK_BLUE_GREY
        amount = float(self._difference)
        if amount > 0:
            return MINT_INK
        if amount < 0:
            return RED
        return DARK_BLUE_GREY

    def __coverage(self) -> str:
        """`80 of 93 stamps valued`, or the reason the figure is a dash."""
        if not self._valuation:
            return _("collections.valuation_error")
        if not self._physical:
            return " "
        return _(
            "collections.valuation_coverage",
            valued=fmt_number(self._valued, self._lang, zero="0"),
            total=fmt_number(self._physical, self._lang, zero="0"),
        )
