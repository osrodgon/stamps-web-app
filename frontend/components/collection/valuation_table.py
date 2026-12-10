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
    """

    label: str
    width: Optional[int] = None
    align: ft.TextAlign = ft.TextAlign.LEFT
    flex: Optional[int] = None


class ValuationTable(ft.Container):
    """A header and its rows, aligned by the same column definitions.

    Args:
        columns: the columns, in the order of every row's cells.
        rows: one list of controls per record, one control per column.
    """

    CELL_PADDING: int = 8
    ROW_PADDING: int = 7

    def __init__(
        self,
        columns: list[ValuationColumn],
        rows: list[list[ft.Control]],
    ) -> None:
        super().__init__()
        self._columns: list[ValuationColumn] = columns
        self.content = ft.Column(
            controls=[self.__header(), *self.__body(rows)],
            spacing=0,
            tight=True,
        )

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
                    border=None
                    if index == len(rows) - 1
                    else ft.Border.only(
                        bottom=ft.BorderSide(
                            1, ft.Colors.with_opacity(0.45, ROW_BORDER)
                        )
                    ),
                    padding=ft.Padding.symmetric(vertical=self.ROW_PADDING),
                )
            )
        return painted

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
