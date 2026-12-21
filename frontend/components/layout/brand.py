"""BrandCollectibles module.

Provides a branding component displaying "Collectibles" and "Your Stamps World"
text with decorative horizontal lines, positioned at the bottom center of the screen
or in the flow on compact auth layouts.
"""

from __future__ import annotations

import flet as ft
from components.layout.horizontal_line import HorizontalLine
from components.colors import NAVY_DARK, SLATE_DARK, SILVER_LIGHT
from core.translations import _
from core.viewport import Viewport


class Brand(ft.Container):
    """
    A branding component that displays the application's brand text with decorative elements.

    This component renders a centered branding section with the "Collectibles" title
    and "Your Stamps World" subtitle, flanked by horizontal decorative lines on each
    side. By default it is pinned to the bottom center for the desktop stack; with
    ``in_flow=True`` it has no absolute positioning and can live in a scroll column,
    and ``apply_viewport`` scales its type and lines for phones and tablets.

    Attributes:
        collectibles_text (ft.Text): The main brand title text component.
        stamps_world_text (ft.Text): The subtitle text component.
    """

    collectibles_text: ft.Text
    stamps_world_text: ft.Text
    DESKTOP_TITLE: int = 48
    TABLET_TITLE: int = 34
    PHONE_TITLE: int = 28
    DESKTOP_SUBTITLE: int = 19
    TABLET_SUBTITLE: int = 15
    PHONE_SUBTITLE: int = 13

    def __init__(self, in_flow: bool = False) -> None:
        """
        Initialize the BrandCollectibles component.

        Args:
            in_flow: when True, do not pin the brand with left/right/bottom so
                it can sit in a flow column (mobile/tablet auth layout).
        """
        if in_flow:
            super().__init__(alignment=ft.Alignment.CENTER)
        else:
            super().__init__(
                left=0,
                right=0,
                bottom=35,
                alignment=ft.Alignment.BOTTOM_CENTER,
            )

        self._left_line = HorizontalLine(
            thickness=2, length=48, color=SILVER_LIGHT
        )
        self._right_line = HorizontalLine(
            thickness=2, length=48, color=SILVER_LIGHT
        )
        self.collectibles_text = ft.Text(
            _("branding.collectibles"),
            size=self.DESKTOP_TITLE,
            color=NAVY_DARK,
            font_family="Roboto-Black",
            style=ft.TextStyle(letter_spacing=4.5),
            align=ft.Alignment.CENTER,
        )
        self.stamps_world_text = ft.Text(
            _("branding.your_stamps_world"),
            color=SLATE_DARK,
            size=self.DESKTOP_SUBTITLE,
            font_family="Roboto",
            margin=ft.Margin(left=25, right=25),
        )

        self.content = ft.Column(
            controls=[
                self.collectibles_text,
                ft.Row(
                    controls=[
                        self._left_line,
                        self.stamps_world_text,
                        self._right_line,
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    expand=False,
                ),
            ]
        )

    def apply_viewport(self, viewport: Viewport) -> None:
        """Scale the lettering and decorative lines for the viewport class.

        Args:
            viewport: the current viewport classification.
        """
        if viewport.is_phone:
            title, tracking, subtitle = (
                self.PHONE_TITLE,
                2.4,
                self.PHONE_SUBTITLE,
            )
            line, margin = 28, 14
        elif viewport.is_tablet:
            title, tracking, subtitle = (
                self.TABLET_TITLE,
                3.2,
                self.TABLET_SUBTITLE,
            )
            line, margin = 40, 18
        else:
            title, tracking, subtitle = (
                self.DESKTOP_TITLE,
                4.5,
                self.DESKTOP_SUBTITLE,
            )
            line, margin = 48, 25

        self.collectibles_text.size = title
        self.collectibles_text.style = ft.TextStyle(letter_spacing=tracking)
        self.stamps_world_text.size = subtitle
        self.stamps_world_text.margin = ft.Margin(left=margin, right=margin)
        self._left_line.width = line
        self._right_line.width = line

    def update(self) -> None:
        """
        Update the text content with current translations.

        Refreshes both the collectibles title and stamps world subtitle
        with the latest translated strings. Call this method when the
        application language changes to update the displayed text.
        """
        self.collectibles_text.value = _("branding.collectibles")
        self.stamps_world_text.value = _("branding.your_stamps_world")
