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
        active_bgcolor: optional background while the switch is on.
        active_label_color: optional label colour while the switch is on.
        border: optional border around the row.
    """

    ICON_SIZE: int = 24
    ICON_GLYPH_SIZE: int = 19
    CAPTION_INDENT: int = 36

    def __init__(
        self,
        label: str,
        value: bool = False,
        on_change: Optional[Callable[[bool], None]] = None,
        caption: Optional[str] = None,
        icon: Optional[str] = None,
        bgcolor: Optional[str] = None,
        padding: Optional[ft.Padding] = None,
        active_bgcolor: Optional[str] = None,
        active_label_color: Optional[str] = None,
        border: Optional[ft.Border] = None,
    ) -> None:
        super().__init__()
        self._on_change = on_change
        self._value: bool = bool(value)
        self._bgcolor = bgcolor
        self._active_bgcolor = active_bgcolor
        self._label_color = DARK_BLUE_GREY
        self._active_label_color = active_label_color
        self.label_text: ft.Text = ft.Text(
            label,
            size=FONT_SIZE_DEFAULT,
            weight=ft.FontWeight.BOLD,
            color=self._label_color,
            expand=True,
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
                ft.Container(
                    width=self.ICON_SIZE,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        icon, size=self.ICON_GLYPH_SIZE, color=SKY_BLUE
                    ),
                )
            )
        row_controls.extend([self.label_text, self.switch])
        self._row: ft.Row = ft.Row(
            controls=row_controls,
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._caption_box: ft.Container = ft.Container(
            content=self.caption_text,
            padding=ft.Padding.only(
                left=self.CAPTION_INDENT if icon is not None else 0,
                top=5,
            ),
            visible=bool(caption),
        )
        self.content = ft.Column(
            controls=[self._row, self._caption_box],
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.padding = padding or ft.Padding.symmetric(
            horizontal=16, vertical=10
        )
        self.border = border
        self._apply_state()
        self.height = TOUCH_TARGET if caption is None else None

    @property
    def is_on(self) -> bool:
        """The current switch state."""
        return self._value

    def set_value(self, value: bool, notify: bool = False) -> None:
        """Update the switch without notifying unless ``notify`` is true."""
        self._value = bool(value)
        self.switch.value = self._value
        self._apply_state()
        if notify and self._on_change is not None:
            self._on_change(self._value)

    def set_caption(self, caption: Optional[str]) -> None:
        """Update the caption and keep the touch row height in step.

        Args:
            caption: new caption text, or None to hide it.
        """
        self.caption_text.value = caption or ""
        self.caption_text.visible = bool(caption)
        self._caption_box.visible = bool(caption)
        self.height = None if caption else TOUCH_TARGET

    def _apply_state(self) -> None:
        """Apply the state-dependent background and label colour."""
        if self._active_bgcolor is not None:
            self.bgcolor = (
                self._active_bgcolor if self._value else self._bgcolor
            )
        else:
            self.bgcolor = self._bgcolor
        self.label_text.color = (
            self._active_label_color
            if self._value and self._active_label_color is not None
            else self._label_color
        )

    def _handle_switch(self, event: ft.ControlEvent) -> None:
        """Record a user toggle and forward it to the owner."""
        self._value = bool(event.control.value)
        self._apply_state()
        if self._on_change is not None:
            self._on_change(self._value)
