"""The open valuation card of a collection (plan V4, tables in V5).

The card answers what the band only summarises: the value and the cost of each
series, and of each copy one by one, with the condition that decided the price. It
opens in place of the collection's series list and closes back to it.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.buttons.link_button import LinkButton
from components.collection.valuation_table import ValuationColumn, ValuationTable
from components.colors import (
    AMBER_BG,
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    RED,
    ROW_BORDER,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.table.column_def import fmt_currency, fmt_number
from components.table.table_pagination import TablePagination
from components.text.label_text import LabelText
from core.names import LocalizedName
from core.translations import _


class CollectionValuationCard(ft.Container):
    """The valuation detail: breakdown, both tables and their paginators.

    Args:
        valuation: the V1 summary.
        lang: the active language.
        on_close: called to put the collection list back.
        series: one page of the series valuation, or None while it travels.
        series_pagination: the series page block (`page`, `page_size`, `total`).
        stamps: one page of the individual copies, or None while it travels.
        stamps_pagination: the stamps page block.
        on_series_page: called with the page the collector asks for.
        on_series_page_size: called with a new series per-page size.
        on_stamps_page: called with the stamp page the collector asks for.
        on_stamps_page_size: called with a new stamps per-page size.
        lists_error: True when the two lists could not be read.
    """

    SERIES_PAGE_SIZES: tuple[int, ...] = (10, 25, 50)
    STAMPS_PAGE_SIZES: tuple[int, ...] = (10, 25, 50)

    def __init__(
        self,
        valuation: dict,
        lang: str,
        on_close: Callable[[], None],
        series: Optional[list] = None,
        series_pagination: Optional[dict] = None,
        stamps: Optional[list] = None,
        stamps_pagination: Optional[dict] = None,
        on_series_page: Optional[Callable[[int], None]] = None,
        on_series_page_size: Optional[Callable[[int], None]] = None,
        on_stamps_page: Optional[Callable[[int], None]] = None,
        on_stamps_page_size: Optional[Callable[[int], None]] = None,
        lists_error: bool = False,
    ) -> None:
        super().__init__()
        self._valuation: dict = valuation or {}
        self._lang: str = lang
        self._on_close = on_close
        self._series: Optional[list] = series
        self._series_pagination: dict = series_pagination or {}
        self._stamps: Optional[list] = stamps
        self._stamps_pagination: dict = stamps_pagination or {}
        self._on_series_page = on_series_page
        self._on_series_page_size = on_series_page_size
        self._on_stamps_page = on_stamps_page
        self._on_stamps_page_size = on_stamps_page_size
        self._lists_error: bool = lists_error

        self.content = ft.Column(
            controls=[
                self.__head(),
                self.__breakdown(),
                self.__split_line(),
                self.__series_block(),
                self.__stamps_block(),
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

    # ------------------------------------------------------------------
    # Head and summary
    # ------------------------------------------------------------------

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

    def __split_line(self) -> ft.Row:
        """What the two lists add up to, and the order they come in."""
        return ft.Row(
            controls=[
                self.__figure(
                    "collections.valuation_series_count",
                    self._valuation.get("series"),
                ),
                self.__figure(
                    "collections.valuation_complete_copies",
                    self._valuation.get("complete_copies"),
                ),
                self.__figure(
                    "collections.valuation_copies",
                    self._valuation.get("physical_copies"),
                ),
                self.__figure(
                    "collections.valuation_loose_copies",
                    self._valuation.get("loose_copies"),
                ),
                ft.Container(expand=True),
                ft.Text(
                    _("collections.valuation_series_hint"),
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                ),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __figure(self, key: str, value: object) -> ft.Text:
        """`12 series`: the count bold, the word at the body size."""
        return ft.Text(
            _(
                key,
                count=fmt_number(value, self._lang, zero="0"),
            ),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )

    # ------------------------------------------------------------------
    # The two lists
    # ------------------------------------------------------------------

    def __series_block(self) -> ft.Column:
        """The series table, its paginator and the foot above the stamps."""
        return ft.Column(
            controls=[
                self.__list_or_state(
                    self._series,
                    self.__series_table,
                    _("collections.valuation_empty_series"),
                ),
                self.__pager(
                    self._series_pagination,
                    self._series,
                    self.SERIES_PAGE_SIZES,
                    _("collections.valuation_page_series"),
                    self._on_series_page,
                    self._on_series_page_size,
                ),
                self.__foot(
                    _("collections.valuation_footnote"),
                    _(
                        "collections.valuation_coverage",
                        valued=fmt_number(
                            self._valuation.get("valued"),
                            self._lang,
                            zero="0",
                        ),
                        total=fmt_number(
                            self._valuation.get("physical_copies"),
                            self._lang,
                            zero="0",
                        ),
                    ),
                ),
            ],
            spacing=6,
            tight=True,
        )

    def __series_table(self, rows: list) -> ValuationTable:
        """One row per series: copies, stamps, loose copies and the money."""
        columns = [
            ValuationColumn(_("collections.summary_series")),
            ValuationColumn(
                _("collections.valuation_column_copies"),
                width=76,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.summary_stamps"),
                width=76,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_loose"),
                width=76,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_value"),
                width=100,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.paid"),
                width=100,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_difference"),
                width=110,
                align=ft.TextAlign.RIGHT,
            ),
        ]
        return ValuationTable(
            columns,
            [self.__series_row(row) for row in rows],
        )

    def __series_row(self, row: dict) -> list[ft.Control]:
        """One series: the name and its seven figures."""
        return [
            ft.Text(
                row.get("name") or "",
                size=FONT_SIZE_DEFAULT,
                weight=ft.FontWeight.BOLD,
                color=DARK_BLUE_GREY,
                overflow=ft.TextOverflow.ELLIPSIS,
                max_lines=1,
            ),
            self.__number(row.get("complete_copies")),
            self.__number(row.get("physical_copies")),
            self.__number(row.get("loose_copies")),
            self.__money_text(row.get("value")),
            self.__money_text(row.get("paid")),
            self.__difference_text(row.get("difference")),
        ]

    def __stamps_block(self) -> ft.Column:
        """The heading of the copies, their table, pager and the totals."""
        return ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        LabelText(
                            _("collections.valuation_highest"), bold=True
                        ),
                        ft.Text(
                            _("collections.valuation_stamps_hint"),
                            size=FONT_SIZE_XS,
                            color=GREY_700,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.__list_or_state(
                    self._stamps,
                    self.__stamps_table,
                    _("collections.valuation_empty_stamps"),
                ),
                self.__pager(
                    self._stamps_pagination,
                    self._stamps,
                    self.STAMPS_PAGE_SIZES,
                    _("collections.valuation_page_stamps"),
                    self._on_stamps_page,
                    self._on_stamps_page_size,
                ),
                self.__foot(
                    _("collections.valuation_unpriced_footnote"),
                    self.__totals(),
                ),
            ],
            spacing=6,
            tight=True,
        )

    def __stamps_table(self, rows: list) -> ValuationTable:
        """One row per copy: the stamp, its series, condition, quantity and value."""
        columns = [
            ValuationColumn(_("collections.valuation_column_stamp")),
            ValuationColumn(_("collections.summary_series"), width=220),
            ValuationColumn(
                _("collections.valuation_column_condition"), width=100
            ),
            ValuationColumn(
                _("collections.valuation_column_quantity"),
                width=80,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_value"),
                width=100,
                align=ft.TextAlign.RIGHT,
            ),
        ]
        return ValuationTable(
            columns,
            [self.__stamp_row(row) for row in rows],
        )

    def __stamp_row(self, row: dict) -> list[ft.Control]:
        """One copy, with its condition written in the active language."""
        condition = row.get("condition_type") or {}
        label = LocalizedName.of(condition, self._lang) if condition else ""
        return [
            ft.Text(
                row.get("name") or "",
                size=FONT_SIZE_DEFAULT,
                weight=ft.FontWeight.BOLD,
                color=DARK_BLUE_GREY,
                overflow=ft.TextOverflow.ELLIPSIS,
                max_lines=1,
            ),
            ft.Text(
                row.get("issue_name") or "",
                size=FONT_SIZE_DEFAULT,
                color=GREY_700,
                overflow=ft.TextOverflow.ELLIPSIS,
                max_lines=1,
            ),
            ft.Text(
                label or "—",
                size=FONT_SIZE_DEFAULT,
                color=AMBER_INK if not label else DARK_BLUE_GREY,
            ),
            self.__number(row.get("quantity")),
            self.__money_text(row.get("value")),
        ]

    def __list_or_state(
        self,
        rows: Optional[list],
        table: Callable[[list], ValuationTable],
        empty: str,
    ) -> ft.Control:
        """The table when it has rows, and otherwise why it has none."""
        if self._lists_error:
            return self.__note(_("collections.valuation_error"))
        if rows is None:
            return self.__note(_("common.loading"))
        if not rows:
            return self.__note(empty)
        return table(rows)

    def __pager(
        self,
        pagination: dict,
        rows: Optional[list],
        sizes: tuple[int, ...],
        label: str,
        on_page: Optional[Callable[[int], None]],
        on_page_size: Optional[Callable[[int], None]],
    ) -> TablePagination:
        """The house paginator for one list; hidden while there is nothing."""
        total = int(pagination.get("total") or 0)
        pager = TablePagination(
            page=int(pagination.get("page") or 1),
            page_size=int(pagination.get("page_size") or sizes[0]),
            total=total,
            on_page_change=on_page,
            on_page_size_change=on_page_size,
            page_size_options=list(sizes),
            label=label,
        )
        pager.visible = bool(rows) and total > 0
        return pager

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    def __foot(self, left: str, right: str) -> ft.Row:
        """A note on the left and its figure on the right, under a hairline."""
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text(left, size=FONT_SIZE_XS, color=GREY_700),
                    ft.Container(expand=True),
                    ft.Text(right, size=FONT_SIZE_XS, color=GREY_700),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            border=ft.Border.only(
                top=ft.BorderSide(
                    1, ft.Colors.with_opacity(0.45, ROW_BORDER)
                )
            ),
            padding=ft.Padding.only(top=8),
        )

    @staticmethod
    def __note(text: str) -> ft.Text:
        """A line that explains why a list has no rows."""
        return ft.Text(text, size=FONT_SIZE_XS, color=GREY_700)

    def __number(self, value: object) -> ft.Text:
        """A count, right-aligned and never blank."""
        return ft.Text(
            fmt_number(value, self._lang, zero="0"),
            size=FONT_SIZE_DEFAULT,
            color=DARK_BLUE_GREY,
            text_align=ft.TextAlign.RIGHT,
        )

    def __money_text(self, value: Optional[object]) -> ft.Text:
        """A money figure, or an em dash when it is unknown."""
        return ft.Text(
            self.__money(value),
            size=FONT_SIZE_DEFAULT,
            color=DARK_BLUE_GREY if value is not None else GREY_700,
            text_align=ft.TextAlign.RIGHT,
        )

    def __difference_text(self, value: Optional[object]) -> ft.Text:
        """The difference, signed and green for a gain, red for a loss."""
        return ft.Text(
            self.__signed(value),
            size=FONT_SIZE_DEFAULT,
            color=self.__difference_color(value),
            text_align=ft.TextAlign.RIGHT,
        )

    def __money(self, value: Optional[object]) -> str:
        """The value of one cell, or an em dash when it has none."""
        if value is None:
            return "—"
        return fmt_currency(value, self._lang)

    def __signed(self, value: Optional[object]) -> str:
        """`+€584.50`, `−€40.00` or `—`; the sign goes before the symbol."""
        if value is None:
            return "—"
        amount = float(value)
        if amount == 0:
            return "—"
        formatted = fmt_currency(abs(amount), self._lang)
        return f"+{formatted}" if amount > 0 else f"−{formatted}"

    def __difference_color(self, value: Optional[object]) -> str:
        """Green for a gain, red for a loss, the figure's own ink otherwise."""
        if value is None:
            return GREY_700
        amount = float(value)
        if amount > 0:
            return MINT_INK
        if amount < 0:
            return RED
        return DARK_BLUE_GREY

    def __totals(self) -> str:
        """The three collection figures the card closes with."""
        return _(
            "collections.valuation_totals",
            value=self.__money(self._valuation.get("value")),
            paid=self.__money(self._valuation.get("paid")),
            difference=self.__signed(self._valuation.get("difference")),
        )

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
