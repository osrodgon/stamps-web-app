"""Dialog sizing for phones, tablets and desktop.

Dialogs have a preferred width and a cap of height; on narrow or short screens
they shrink to what is available, keeping a small inset from the viewport edge.
"""

from __future__ import annotations

from typing import Any, Optional

import flet as ft

from components.constants import DIALOG_MARGIN
from core.viewport import Viewport


class DialogSize:
    """Available width, height and inset for a dialog on one viewport.

    Args:
        page: the Flet page (or a mocked page) to classify.
        viewport: explicit viewport; overrides ``page`` when given.
        margin: inset from each viewport edge, in logical pixels.
    """

    def __init__(
        self,
        page: Optional[Any] = None,
        viewport: Optional[Viewport] = None,
        margin: int = DIALOG_MARGIN,
    ) -> None:
        self.viewport: Viewport = viewport or Viewport.from_page(page)
        self.margin: int = int(margin)

    def width(self, preferred: int) -> int:
        """The dialog width: ``preferred`` capped by the available width."""
        available = self.viewport.width - 2 * self.margin
        return max(0, int(min(preferred, available)))

    def available_height(self) -> int:
        """The viewport height left for the dialog between top/bottom insets."""
        return max(0, int(self.viewport.height - 2 * self.margin))

    def height(
        self,
        preferred: int,
        reserved: int = 0,
        minimum: int = 120,
    ) -> int:
        """The height left for a scrolling area after the surrounding content.

        Args:
            preferred: the height the area wants when there is room.
            reserved: space taken by the rest of the dialog.
            minimum: never shrink the area below this many pixels.
        """
        available = self.available_height() - int(reserved)
        return max(int(minimum), int(min(preferred, available)))

    def inset_padding(self) -> ft.Padding:
        """The AlertDialog inset padding around the dialog."""
        return ft.Padding.all(self.margin)
