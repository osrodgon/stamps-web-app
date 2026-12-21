"""Shared responsive layout for the login and signup pages.

The background stays in a ``Stack``. The foreground is a bounded, vertically
centred and scrollable column: the auth card is always horizontally centred and
the brand sits in the flow under it on phones/tablets. On desktop the previous
composition is kept (centred card, brand pinned to the bottom, language in the
top-right corner).
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.layout.brand import Brand
from core.viewport import Viewport


class AuthLayout(ft.Container):
    """Background, centred scrollable card and responsive brand placement.

    Args:
        background: the background control (image container or fallback).
        card: the login or signup card; it must expose ``apply_viewport``.
        viewport: initial viewport classification.
        language: optional top-right language control.
    """

    CARD_GAP: int = 20
    COMPACT_SIDE_PADDING: int = 16
    COMPACT_TOP_PADDING: int = 56
    COMPACT_BOTTOM_PADDING: int = 16

    def __init__(
        self,
        background: ft.Control,
        card: ft.Control,
        viewport: Viewport,
        language: Optional[ft.Control] = None,
    ) -> None:
        super().__init__(expand=True)
        self._card: ft.Control = card
        self._language: Optional[ft.Control] = language
        self._viewport: Viewport = viewport
        self.desktop_brand: Brand = Brand()
        self.flow_brand: Brand = Brand(in_flow=True)
        self._scroll: ft.Column = ft.Column(
            controls=[],
            scroll=ft.ScrollMode.AUTO,
            tight=True,
            spacing=self.CARD_GAP,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.body: ft.Container = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            content=self._scroll,
        )
        controls: list[ft.Control] = [background, self.body]
        if self._language is not None:
            controls.append(self._language)
        controls.append(self.desktop_brand)
        self.content = ft.Stack(controls=controls, expand=True)
        self.apply_viewport(viewport)

    def apply_viewport(self, viewport: Viewport) -> None:
        """Switch between the desktop composition and the compact flow.

        Args:
            viewport: the current viewport classification.
        """
        self._viewport = viewport
        desktop = viewport.is_desktop
        self.desktop_brand.visible = desktop
        self.desktop_brand.apply_viewport(viewport)
        self.flow_brand.apply_viewport(viewport)
        if desktop:
            self._scroll.controls = [self._card]
            self.body.padding = ft.Padding.all(0)
        else:
            self._scroll.controls = [self._card, self.flow_brand]
            self.body.padding = ft.Padding.only(
                left=self.COMPACT_SIDE_PADDING,
                right=self.COMPACT_SIDE_PADDING,
                top=self.COMPACT_TOP_PADDING,
                bottom=self.COMPACT_BOTTOM_PADDING,
            )
        apply_card = getattr(self._card, "apply_viewport", None)
        if callable(apply_card):
            apply_card(viewport)
        if self._language is not None:
            self._language.top = 8 if not desktop else 0
            self._language.right = 8 if not desktop else 0
            self._language.padding = ft.Padding.all(4 if not desktop else 10)

    def update_brand(self) -> None:
        """Refresh the translated text of both brand placements."""
        self.desktop_brand.update()
        self.flow_brand.update()
