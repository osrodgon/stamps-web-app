"""Shared touch-target sizing for icon actions and buttons (M10).

Desktop keeps its compact 24 px icons and 40 px buttons; phones and tablets get
at least a 44 px hit area without changing the visible glyph size.
"""

from __future__ import annotations

from typing import Any

from components.constants import (
    BUTTON_HEIGHT,
    ISSUE_ACTION_ICON_SIZE,
    TOUCH_TARGET,
)
from core.viewport import Viewport


class TouchTarget:
    """Size icons and buttons for desktop or touch viewports."""

    SIDE: int = TOUCH_TARGET

    @classmethod
    def side(cls, viewport: Viewport, desktop: int) -> int:
        """Return the control box: desktop size or the touch target."""
        return int(desktop) if viewport.is_desktop else cls.SIDE

    @classmethod
    def apply_icon(
        cls,
        control: Any,
        viewport: Viewport,
        desktop: int = ISSUE_ACTION_ICON_SIZE,
        icon_size: int = ISSUE_ACTION_ICON_SIZE,
    ) -> Any:
        """Give an icon control a 44 px box on touch and its desktop box before."""
        side = cls.side(viewport, desktop)
        control.width = side
        control.height = side
        if hasattr(control, "icon_size"):
            control.icon_size = icon_size
        return control

    @classmethod
    def apply_button(
        cls,
        control: Any,
        viewport: Viewport,
        desktop_height: int = BUTTON_HEIGHT,
    ) -> Any:
        """Give a button a 44 px height on touch and the desktop height before."""
        control.height = cls.side(viewport, desktop_height)
        return control
