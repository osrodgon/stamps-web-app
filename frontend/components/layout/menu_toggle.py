"""A labelled switch row for menu and settings surfaces.

The same control is used by the drawer's `MODE` section and the Settings `MODE`
card, so a preference added later has one consistent switch presentation and
touch row.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.colors import DARK_BLUE_GREY, GREY_700, SKY_BLUE
from components.constants import FONT_SIZE_DEFAULT, FONT_SIZE_XS, TOUCH_TARGET


class MenuToggle(ft.Container):
    """A label, optional caption and switch in one tappable row.

    Args:
        label: translated switch label.
        value: initial switch state.
        on_change: called with the new boolean value after a user toggle.
        caption: optional explanation shown below the label.
        icon: optional leading icon.
        bgcolor: optional row background.
        padding: optional inner padding (defaults to the drawer row padding).
    """

    def __init__(
        self,
        label: str,
        value: bool = False,
        on_change: Optional[Callable[[bool], None]] = None,
        caption: Optional[str] = None,
        icon: Optional[str] = None,
        bgcolor: Optional[str] = None,
        padding: Optional[ft.Padding] = None,
    ) -> None:
        super().__init__()
        self._on_change = on_change
        self._value: bool = bool(value)
        self.label_text: ft.Text = ft.Text(
            label,
            size=FONT_SIZE_DEFAULT,
            weight=ft.FontWeight.BOLD,
            color=DARK_BLUE_GREY,
        )
        self.caption_text: ft.Text = ft.Text(
            caption or "",
            size=FONT_SIZE_XS,
            color=GREY_700,
            visible=bool(caption),
        )
        self.switch: ft.Switch = ft.Switch(
            value=self._value,
            active_color=SKY_BLUE,
            on_change=self._handle_switch,
        )
        row_controls: list[ft.Control] = []
        if icon is not None:
            row_controls.append(
                ft.Icon(icon, size=20, color=SKY_BLUE)
            )
        row_controls.extend([
            ft.Column(
                controls=[self.label_text, self.caption_text],
                spacing=2,
                tight=True,
                expand=True,
            ),
            self.switch,
        ])
        self.content = ft.Row(
            controls=row_controls,
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.padding = padding or ft.Padding.symmetric(
            horizontal=16, vertical=10
        )
        self.bgcolor = bgcolor
        self.height = TOUCH_TARGET if caption is None else None

    @property
    def is_on(self) -> bool:
        """The current switch state."""
        return self._value

    def set_value(self, value: bool, notify: bool = False) -> None:
        """Update the switch without notifying unless ``notify`` is true."""
        self._value = bool(value)
        self.switch.value = self._value
        if notify and self._on_change is not None:
            self._on_change(self._value)

    def set_caption(self, caption: Optional[str]) -> None:
        """Update the caption and keep the touch row height in step.

        Args:
            caption: new caption text, or None to hide it.
        """
        self.caption_text.value = caption or ""
        self.caption_text.visible = bool(caption)
        self.height = None if caption else TOUCH_TARGET

    def _handle_switch(self, event: ft.ControlEvent) -> None:
        """Record a user toggle and forward it to the owner."""
        self._value = bool(event.control.value)
        if self._on_change is not None:
            self._on_change(self._value)
