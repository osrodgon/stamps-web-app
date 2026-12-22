"""A single settings row: icon, label, optional value and chevron."""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_DEFAULT, FONT_SIZE_XS, TOUCH_TARGET


class SettingsRow(ft.Container):
    """One navigation row inside a `SettingsCard`.

    Args:
        label: translated row label.
        value: optional trailing value text (for example "Español").
        icon: optional leading icon.
        on_click: optional callback when the row is a link.
        chevron: show the trailing chevron for navigable rows.
        divided: draw a hairline above the row.
    """

    def __init__(
        self,
        label: str,
        value: Optional[str] = None,
        icon: Optional[str] = None,
        on_click: Optional[Callable] = None,
        chevron: bool = True,
        divided: bool = False,
    ) -> None:
        super().__init__()
        controls: list[ft.Control] = []
        if icon is not None:
            controls.append(ft.Icon(icon, size=18, color=ft.Colors.GREY_500))
        controls.append(
            ft.Container(
                content=ft.Text(
                    label,
                    size=FONT_SIZE_DEFAULT,
                    color=GREY_700,
                ),
                expand=True,
            )
        )
        if value is not None:
            controls.append(
                ft.Text(
                    value,
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                )
            )
        if chevron:
            controls.append(
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=ft.Colors.GREY_500)
            )
        self.content = ft.Row(
            controls=controls,
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.min_height = TOUCH_TARGET
        self.padding = ft.Padding.symmetric(vertical=6)
        self.border = (
            ft.Border.only(
                top=ft.BorderSide(1, ft.Colors.with_opacity(0.5, ft.Colors.GREY_300))
            )
            if divided
            else None
        )
        self.on_click = on_click
        self.label_text: str = label
        self.value_text: Optional[str] = value
        self.icon_name: Optional[str] = icon
