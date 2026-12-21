"""Unit tests for components/layout/brand.py."""

import flet as ft

from components.layout.brand import Brand
from core.translations import _
from core.viewport import Viewport


class TestBrandLayout:
    """Default brand stays pinned for desktop; flow brand has no absolute fit."""

    def test_default_brand_is_pinned_at_the_bottom(self) -> None:
        brand = Brand()

        assert brand.left == 0
        assert brand.right == 0
        assert brand.bottom == 35
        assert brand.alignment == ft.Alignment.BOTTOM_CENTER

    def test_in_flow_brand_has_no_absolute_position(self) -> None:
        brand = Brand(in_flow=True)

        assert brand.left is None
        assert brand.right is None
        assert brand.bottom is None

    def test_default_desktop_typography_is_unchanged(self) -> None:
        brand = Brand()

        assert brand.collectibles_text.size == 48
        assert brand.collectibles_text.style.letter_spacing == 4.5
        assert brand.stamps_world_text.size == 19
        assert brand._left_line.width == 48
        assert brand._right_line.width == 48
        assert brand._left_line is not brand._right_line


class TestBrandViewport:
    """The brand scales down for phones and tablets."""

    def test_phone_sizes(self) -> None:
        brand = Brand(in_flow=True)

        brand.apply_viewport(Viewport.from_width(390))

        assert brand.collectibles_text.size == 28
        assert brand.collectibles_text.style.letter_spacing == 2.4
        assert brand.stamps_world_text.size == 13
        assert brand.stamps_world_text.margin.left == 14
        assert brand._left_line.width == 28
        assert brand._right_line.width == 28

    def test_tablet_sizes(self) -> None:
        brand = Brand()

        brand.apply_viewport(Viewport.from_width(768))

        assert brand.collectibles_text.size == 34
        assert brand.collectibles_text.style.letter_spacing == 3.2
        assert brand.stamps_world_text.size == 15
        assert brand.stamps_world_text.margin.left == 18
        assert brand._left_line.width == 40

    def test_desktop_sizes_return_to_the_original(self) -> None:
        brand = Brand()
        brand.apply_viewport(Viewport.from_width(390))

        brand.apply_viewport(Viewport.from_width(1440))

        assert brand.collectibles_text.size == 48
        assert brand.collectibles_text.style.letter_spacing == 4.5
        assert brand.stamps_world_text.size == 19
        assert brand.stamps_world_text.margin.left == 25
        assert brand._left_line.width == 48


class TestBrandUpdate:
    """update() refreshes both translated texts."""

    def test_update_sets_both_values(self) -> None:
        brand = Brand()
        brand.collectibles_text.value = "old"
        brand.stamps_world_text.value = "old"

        brand.update()

        assert brand.collectibles_text.value == _("branding.collectibles")
        assert brand.stamps_world_text.value == _("branding.your_stamps_world")
