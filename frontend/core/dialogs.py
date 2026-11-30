"""Whether a dialog is on screen.

The pages that take the keyboard (the series list pages with `[` and `]`, the
series detail walks between series with them) must not take a key while the user
is busy with a dialog. Flet keeps its own dialogs in a private stack and the
house dialogs (and the notifications) are appended to `page.overlay`, so both
places are read here instead of every page guessing.
"""

from typing import Any

import flet as ft


class Dialogs:
    """Reads the two places a dialog can live in."""

    @staticmethod
    def is_open(page: ft.Page) -> bool:
        """True while a dialog, picker or notification is showing."""
        return any(
            getattr(item, "open", False) for item in Dialogs.__stack(page)
        )

    @staticmethod
    def __stack(page: ft.Page) -> list[Any]:
        """Every control that could be a dialog, open or not."""
        flet_dialogs = getattr(getattr(page, "_dialogs", None), "controls", None)
        overlay = getattr(page, "overlay", None)

        items: list[Any] = []
        if isinstance(flet_dialogs, list):
            items.extend(flet_dialogs)
        if isinstance(overlay, list):
            items.extend(overlay)
        return items
