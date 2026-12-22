"""The table of the valuation card (plan V5).

Both lists of the open card — the series and the individual copies — are the same
piece of furniture: a header of small-cap labels, one row per record and a hairline
between rows. The columns are described once here so the two tables cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import flet as ft

from components.colors import GREY_700, ROW_BORDER
from components.constants import FONT_SIZE_XS
from components.text.label_text import LabelText


@dataclass
class ValuationColumn:
    """One column of a valuation table.

    Attributes:
        label: the header, already translated.
        width: fixed width in pixels; None lets the column grow.
        align: how the header and the cells are aligned.
        flex: the share of the remaining width when the column grows. With two
            columns, 2 and 3 give them 40% and 60%; None means an equal share.
        min_width: the width a growing column keeps when the table scrolls
            horizontally on narrow viewports.
    """

    label: str
    width: Optional[int] = None
    align: ft.TextAlign = ft.TextAlign.LEFT
    flex: Optional[int] = None
    min_width: Optional[int] = None


class ValuationTable(ft.Container):
    """A header and its rows, aligned by the same column definitions.

    Args:
        columns: the columns, in the order of every row's cells.
        rows: one list of controls per record, one control per column.
    """

    CELL_PADDING: int = 8
    ROW_PADDING: int = 7
    DEFAULT_GROWING_WIDTH: int = 150

    def __init__(
        self,
        columns: list[ValuationColumn],
        rows: list[list[ft.Control]],
        with_header: bool = True,
    ) -> None:
        super().__init__()
        self._columns: list[ValuationColumn] = columns
        self._with_header = with_header
        self._header = self.__header()
        self._row_controls = self.__body(rows)
        self.content = ft.Column(
            controls=(
                [self._header, *self._row_controls]
                if with_header
                else [*self._row_controls]
            ),
            spacing=0,
            tight=True,
        )

    @property
    def header(self) -> ft.Container:
        """The header control, for screens that keep it fixed above the rows."""
        return self._header

    def minimum_width(self) -> int:
        """The narrowest width the table keeps before scrolling sideways."""
        return sum(
            column.width
            if column.width is not None
            else column.min_width
            if column.min_width is not None
            else self.DEFAULT_GROWING_WIDTH
            for column in self._columns
        )

    def append_rows(self, rows: list[list[ft.Control]]) -> None:
        """Add rows at the end, closing the previous last row with a rule."""
        if not rows:
            return
        if self._row_controls:
            self._row_controls[-1].border = self.__row_border(close=False)
        new_rows = self.__body(rows)
        self._row_controls.extend(new_rows)
        self.content.controls.extend(new_rows)

    def __header(self) -> ft.Container:
        """The labels, in small capitals, over a rule."""
        return ft.Container(
            content=ft.Row(
                controls=[self.__cell(self.__label(column), column) for column in self._columns],
                spacing=0,
            ),
            border=ft.Border.only(bottom=ft.BorderSide(1, ROW_BORDER)),
            padding=ft.Padding.symmetric(vertical=6),
        )

    def __body(self, rows: list[list[ft.Control]]) -> list[ft.Control]:
        """One row per record; the last one closes without a rule."""
        painted: list[ft.Control] = []
        for index, cells in enumerate(rows):
            painted.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            self.__cell(cell, column)
                            for cell, column in zip(cells, self._columns)
                        ],
                        spacing=0,
                    ),
                    border=(
                        None
                        if index == len(rows) - 1
                        else self.__row_border(close=False)
                    ),
                    padding=ft.Padding.symmetric(vertical=self.ROW_PADDING),
                )
            )
        return painted

    @staticmethod
    def __row_border(close: bool) -> Optional[ft.Border]:
        """The hairline under a row, unless it closes the table."""
        if close:
            return None
        return ft.Border.only(
            bottom=ft.BorderSide(
                1, ft.Colors.with_opacity(0.45, ROW_BORDER)
            )
        )

    def __cell(self, control: ft.Control, column: ValuationColumn) -> ft.Container:
        """One cell in its column, wide or growing, aligned as the column says."""
        growing = column.width is None
        return ft.Container(
            content=control,
            width=column.width,
            expand=(
                column.flex
                if growing and column.flex is not None
                else growing
            ),
            alignment=self.__alignment(column.align),
            padding=ft.Padding.symmetric(horizontal=self.CELL_PADDING),
        )

    @staticmethod
    def __alignment(align: ft.TextAlign) -> ft.Alignment:
        """The container alignment that matches the text alignment."""
        if align == ft.TextAlign.RIGHT:
            return ft.Alignment.CENTER_RIGHT
        if align == ft.TextAlign.CENTER:
            return ft.Alignment.CENTER
        return ft.Alignment.CENTER_LEFT

    @staticmethod
    def __label(column: ValuationColumn) -> LabelText:
        """One header label; the face makes the small capitals."""
        return LabelText(
            column.label,
            bold=True,
            color=GREY_700,
            text_align=column.align,
            size=FONT_SIZE_XS,
        )
