"""Busy state for buttons: a spinner inside the label and a disabled click."""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import SKY_BLUE
from components.constants import BUTTON_TEXT_SIZE


class BusyButton:
    """Swaps a button's label for a spinner while an async action runs."""

    @classmethod
    def start(cls, button: ft.Control, page: Optional[ft.Page]) -> None:
        """Mark the button busy and refresh it."""
        if getattr(button, "_busy_active", False):
            return
        button._busy_active = True
        button._busy_disabled = button.disabled
        idle = button.content
        button._busy_idle = idle
        text = idle.value if isinstance(idle, ft.Text) else ""
        color = (
            ft.Colors.WHITE
            if getattr(button, "color", None) == ft.Colors.WHITE
            else SKY_BLUE
        )
        button.content = ft.Row(
            controls=[
                ft.ProgressRing(
                    width=16,
                    height=16,
                    stroke_width=2,
                    color=color,
                ),
                ft.Text(text, size=BUTTON_TEXT_SIZE),
            ],
            spacing=6,
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
        )
        button.disabled = True
        cls._refresh(button, page)

    @classmethod
    def stop(cls, button: ft.Control, page: Optional[ft.Page]) -> None:
        """Restore the idle label and enabled state."""
        if not getattr(button, "_busy_active", False):
            return
        button.content = button._busy_idle
        button.disabled = button._busy_disabled
        button._busy_active = False
        cls._refresh(button, page)

    @staticmethod
    def _refresh(button: ft.Control, page: Optional[ft.Page]) -> None:
        """Push the control patch without failing after a closed dialog."""
        try:
            if page is not None:
                page.update()
            else:
                button.update()
        except RuntimeError:
            pass
