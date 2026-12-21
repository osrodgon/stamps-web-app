"""Unit tests for components/auth/auth_layout.py."""

from unittest.mock import MagicMock

import flet as ft

from components.auth.auth_layout import AuthLayout
from core.viewport import Viewport


class CardStub(ft.Container):
    """A minimal card that records the viewport it was asked to apply."""

    def __init__(self) -> None:
        super().__init__(width=100)
        self.viewport: Viewport | None = None

    def apply_viewport(self, viewport: Viewport) -> None:
        self.viewport = viewport
        self.width = 358 if viewport.is_phone else 420


class Build:
    """The layout helpers these tests need."""

    @staticmethod
    def layout(viewport: Viewport, language: object = None) -> tuple[AuthLayout, CardStub]:
        card = CardStub()
        layout = AuthLayout(
            background=ft.Container(expand=True),
            card=card,
            viewport=viewport,
            language=language,
        )
        return layout, card


class TestPhoneLayout:
    """Phones get the scrollable flow with brand below the card."""

    def test_brand_sits_in_the_scroll_flow(self) -> None:
        layout, card = Build.layout(Viewport.from_width(390))

        assert layout._scroll.controls == [card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert card.viewport is not None and card.viewport.is_phone
        assert card.width == 358

    def test_scroll_column_is_centred_and_scrollable(self) -> None:
        layout, _ = Build.layout(Viewport.from_width(390))

        assert layout._scroll.scroll == ft.ScrollMode.AUTO
        assert layout._scroll.horizontal_alignment == ft.CrossAxisAlignment.CENTER
        assert layout.body.alignment == ft.Alignment.CENTER

    def test_body_padding_and_language_position(self) -> None:
        language = ft.Container(top=0, right=0)
        layout, _ = Build.layout(Viewport.from_width(390), language)

        assert layout.body.padding.left == 16
        assert layout.body.padding.right == 16
        assert layout.body.padding.top == 56
        assert layout.body.padding.bottom == 16
        assert language.top == 8
        assert language.right == 8
        assert language.padding.left == 4

    def test_brand_is_scaled_for_phone(self) -> None:
        layout, _ = Build.layout(Viewport.from_width(390))

        assert layout.flow_brand.collectibles_text.size == 28
        assert layout.desktop_brand.collectibles_text.size == 28


class TestTabletLayout:
    """Tablets also use the flow layout."""

    def test_tablet_uses_flow_and_tablet_sizes(self) -> None:
        layout, _ = Build.layout(Viewport.from_width(768))

        assert layout._scroll.controls == [layout._card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert layout.flow_brand.collectibles_text.size == 34


class TestDesktopLayout:
    """Desktop keeps the old stack: card centred, brand pinned at the bottom."""

    def test_desktop_card_is_alone_and_brand_is_pinned(self) -> None:
        layout, card = Build.layout(Viewport.from_width(1440))

        assert layout._scroll.controls == [card]
        assert layout.desktop_brand.visible is True
        assert layout.body.padding.left == 0
        assert layout.body.padding.top == 0
        assert card.width == 420
        assert layout.desktop_brand.collectibles_text.size == 48

    def test_desktop_language_keeps_its_origin(self) -> None:
        language = ft.Container(top=8, right=8, padding=ft.Padding.all(4))
        layout, _ = Build.layout(Viewport.from_width(1440), language)

        assert language.top == 0
        assert language.right == 0
        assert language.padding.left == 10


class TestResize:
    """Switching classes moves the flow brand in or out without rebuilding."""

    def test_desktop_to_phone_and_back(self) -> None:
        layout, card = Build.layout(Viewport.from_width(1440))

        layout.apply_viewport(Viewport.from_width(390))
        assert layout._scroll.controls == [card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert layout.body.padding.top == 56
        assert card.width == 358

        layout.apply_viewport(Viewport.from_width(1440))
        assert layout._scroll.controls == [card]
        assert layout.desktop_brand.visible is True
        assert layout.body.padding.top == 0
        assert card.width == 420

    def test_update_brand_updates_both_placements(self) -> None:
        layout, _ = Build.layout(Viewport.from_width(390))
        layout.desktop_brand = MagicMock()
        layout.flow_brand = MagicMock()

        layout.update_brand()

        layout.desktop_brand.update.assert_called_once()
        layout.flow_brand.update.assert_called_once()
