"""A single navigation entry in the drawer menu.

`MenuItem` wraps the house `ListTile` so every entry has the same icon, colour,
touch height and close-before-callback behaviour. The drawer binds the closing
wrapper once, leaving callers free to pass simple navigation callbacks without
knowing the drawer exists.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.constants import FONT_SIZE_DEFAULT, TOUCH_TARGET


class MenuItem(ft.ListTile):
    """One clickable text entry in the drawer.

    Args:
        label: already translated text.
        icon: optional leading icon.
        on_click: raw callback; may accept an event or no arguments.
        color: text colour (defaults to the standard dark text).
        icon_color: icon colour; defaults to the standard muted icon colour.
        trailing: optional trailing control.
        close_on_click: whether the drawer closes before calling the handler.
    """

    def __init__(
        self,
        label: str,
        icon: Optional[str] = None,
        on_click: Optional[Callable] = None,
        color: Optional[str] = None,
        icon_color: Optional[str] = None,
        trailing: Optional[ft.Control] = None,
        close_on_click: bool = True,
    ) -> None:
        self._raw_handler: Optional[Callable] = on_click
        self._close_on_click: bool = close_on_click
        self._closing_bound: bool = False
        super().__init__(
            leading=(
                ft.Icon(
                    icon,
                    color=icon_color or ft.Colors.BLACK_54,
                )
                if icon is not None
                else None
            ),
            title=ft.Text(
                label,
                color=color or ft.Colors.BLACK_87,
                size=FONT_SIZE_DEFAULT,
            ),
            trailing=trailing,
            min_height=TOUCH_TARGET,
            on_click=on_click,
        )

    @property
    def label(self) -> str:
        """The visible label of the entry."""
        title = self.title
        if isinstance(title, ft.Text):
            return title.value or ""
        return ""

    def bind_closing(self, wrapper: Callable[[Callable], Callable]) -> None:
        """Wrap the raw callback so a navigation item closes the drawer first.

        Args:
            wrapper: the drawer's close-then-call wrapper.
        """
        if (
            self._raw_handler is None
            or not self._close_on_click
            or self._closing_bound
        ):
            return
        self.on_click = wrapper(self._raw_handler)
        self._closing_bound = True
