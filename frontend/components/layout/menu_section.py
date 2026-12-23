"""A labelled group of entries in the drawer menu.

Sections are the extension point of the menu: a new feature adds a section (or
an entry to an existing one) instead of editing every page's `AppDrawer`.
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_XS
from components.text.label_text import LabelText
from core.viewport import Viewport


class MenuSection(ft.Container):
    """A header-less list of drawer entries under a small-caps label.

    Args:
        title: translated section label (for example "Account").
        entries: controls placed under the label (usually `MenuItem`s).
        divider: draw a hairline above the section.
    """

    def __init__(
        self,
        title: str,
        entries: Optional[list[ft.Control]] = None,
        divider: bool = True,
    ) -> None:
        super().__init__()
        self.section_title: str = title
        self.entries: list[ft.Control] = list(entries or [])
        self._divider: ft.Container = ft.Container(
            height=1,
            bgcolor=ft.Colors.BLACK_12,
            margin=ft.Margin.symmetric(vertical=6),
            visible=divider,
        )
        self._label: ft.Container = ft.Container(
            content=LabelText(
                title,
                size=FONT_SIZE_XS,
                color=GREY_700,
            ),
            padding=ft.Padding.only(left=16, right=16, top=14, bottom=4),
        )
        self._column: ft.Column = ft.Column(
            controls=[],
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.content = self._column
        self._paint()

    def _paint(self) -> None:
        """Rebuild the section's column from its current entries."""
        self._column.controls = [self._divider, self._label, *self.entries]

    def add_entry(self, entry: ft.Control) -> None:
        """Append an entry to this section."""
        self.entries.append(entry)
        self._paint()

    def set_entries(self, entries: list[ft.Control]) -> None:
        """Replace the section's entries."""
        self.entries = list(entries)
        self._paint()

    def apply_viewport(self, viewport: Viewport) -> None:
        """Forward the viewport to entries that can reflow themselves."""
        for entry in self.entries:
            apply = getattr(entry, "apply_viewport", None)
            if callable(apply):
                apply(viewport)
