"""The `All · Open · Complete` filter of the series screen (plan step L4).

Three pills with their counts. The counts come from the overview row (the same one
the summary band reads), so the chips and the band can never disagree; choosing one
asks the page to reload the list with `completion=<key>`.
"""

from __future__ import annotations

from typing import Callable, Dict

import flet as ft

from components.colors import (
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import FONT_SIZE_DEFAULT
from components.table.column_def import fmt_number
from core.translations import _
from core.viewport import Viewport


class CompletionChips(ft.Container):
    """The three completion filters, with the count of series of each.

    Args:
        on_change: called with `all`, `open` or `complete` when the selection moves.
        lang: the active language, for the counts.
        selected: the key selected at build time; `all` by default.
    """

    KEYS: tuple = ("all", "open", "complete")
    LABELS: Dict[str, str] = {
        "all": "collections.filter_all",
        "open": "collections.filter_open",
        "complete": "collections.filter_complete",
    }

    def __init__(
        self,
        on_change: Callable[[str], None],
        lang: str,
        selected: str = "all",
    ) -> None:
        super().__init__()
        self._on_change: Callable[[str], None] = on_change
        self._lang: str = lang
        self._selected: str = selected if selected in self.KEYS else "all"
        self._viewport: Viewport = Viewport.from_width(None)
        self._counts: Dict[str, ft.Text] = {}
        self._chips: Dict[str, ft.Container] = {}
        self._labels: Dict[str, ft.Text] = {}
        self._dots: Dict[str, ft.Container | None] = {}

        pills = []
        for key in self.KEYS:
            label = ft.Text(
                _(self.LABELS[key]), size=FONT_SIZE_DEFAULT, color=GREY_700
            )
            count = ft.Text(
                "0", size=FONT_SIZE_DEFAULT, weight=ft.FontWeight.BOLD, color=GREY_700
            )
            dot: ft.Container | None = None
            if key == "open":
                dot = self.__dot(AMBER_INK)
            elif key == "complete":
                dot = self.__dot(MINT_INK)
            controls = ([dot] if dot is not None else []) + [label, count]
            pill = ft.Container(
                content=ft.Row(
                    controls=controls,
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                border_radius=999,
                border=ft.Border.all(1, ROW_BORDER),
                bgcolor=ft.Colors.WHITE,
                on_click=lambda event, key=key: self._select(key),
            )
            self._labels[key] = label
            self._counts[key] = count
            self._chips[key] = pill
            self._dots[key] = dot
            pills.append(pill)

        self.content = ft.Row(controls=pills, spacing=6)
        self._paint()

    def apply_viewport(self, viewport: Viewport) -> None:
        """Give the filter pills more vertical room on touch screens."""
        self._viewport = viewport
        vertical = 6 if viewport.is_desktop else 12
        for chip in self._chips.values():
            chip.padding = ft.Padding.symmetric(
                horizontal=12, vertical=vertical
            )

    @staticmethod
    def __dot(color: str) -> ft.Container:
        """The colour dot the mockup puts before Open and Complete."""
        return ft.Container(
            width=7,
            height=7,
            border_radius=999,
            bgcolor=color,
        )

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def update_counts(self, summary: dict) -> None:
        """Fill the three counts from the overview row."""
        values = {
            "all": int(summary.get("series") or 0),
            "open": int(summary.get("open") or 0),
            "complete": int(summary.get("complete") or 0),
        }
        for key, value in values.items():
            self._counts[key].value = fmt_number(value, self._lang, zero="0")
        self._paint()

    def set_selected(self, key: str) -> None:
        """Paint `key` as the selected pill, without telling the page."""
        if key not in self.KEYS:
            return
        self._selected = key
        self._paint()

    def _select(self, key: str) -> None:
        """Select a pill and ask the page for the new list."""
        if key == self._selected:
            return
        self._selected = key
        self._paint()
        self._on_change(key)

    def _paint(self) -> None:
        """Selected: sky text over a 12% sky; the rest, grey on white."""
        for key, chip in self._chips.items():
            selected = key == self._selected
            chip.bgcolor = (
                ft.Colors.with_opacity(0.12, SKY_BLUE)
                if selected
                else ft.Colors.WHITE
            )
            chip.border = ft.Border.all(
                1, SKY_BLUE if selected else ROW_BORDER
            )
            self._labels[key].color = DARK_BLUE_GREY if selected else GREY_700
            self._counts[key].color = DARK_BLUE_GREY if selected else GREY_700
        try:
            self.update()
        except RuntimeError:
            # Built before it is on the page: the first paint is enough.
            pass
