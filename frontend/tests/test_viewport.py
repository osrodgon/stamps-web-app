"""Unit tests for core/viewport.py — breakpoint classification."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest

from core.viewport import Breakpoints, Viewport


class TestBreakpoints:
    """The viewport thresholds match Flet's ResponsiveRow defaults."""

    def test_values(self) -> None:
        assert Breakpoints.XS == 0
        assert Breakpoints.SM == 576
        assert Breakpoints.MD == 768
        assert Breakpoints.LG == 992
        assert Breakpoints.XL == 1200
        assert Breakpoints.XXL == 1400

    def test_desktop_starts_at_xl(self) -> None:
        assert Breakpoints.DESKTOP == Breakpoints.XL

    def test_series_grid_starts_at_1024(self) -> None:
        assert Breakpoints.SERIES_GRID == 1024


class TestSeriesColumns:
    """The series list grid uses 1, 2 or 3 columns by width."""

    @pytest.mark.parametrize(
        "width, expected",
        [
            (390, 1),
            (768, 1),
            (1000, 1),
            (1023, 1),
            (1024, 2),
            (1199, 2),
            (1200, 2),
            (1399, 2),
            (1400, 3),
            (1440, 3),
        ],
    )
    def test_series_columns(self, width: int, expected: int) -> None:
        assert Viewport.from_width(width).series_columns == expected


class TestFromWidth:
    """from_width classifies widths and guards invalid input."""

    @pytest.mark.parametrize(
        "width, expected",
        [
            (320, "phone"),
            (360, "phone"),
            (390, "phone"),
            (575, "phone"),
            (576, "tablet"),
            (768, "tablet"),
            (1024, "tablet"),
            (1199, "tablet"),
            (1200, "desktop"),
            (1440, "desktop"),
            (1920, "desktop"),
        ],
    )
    def test_layout_classes(self, width: int, expected: str) -> None:
        viewport = Viewport.from_width(width, 800)

        assert viewport.layout_class == expected

    def test_phone_flags(self) -> None:
        viewport = Viewport.from_width(390, 844)

        assert viewport.width == 390.0
        assert viewport.height == 844.0
        assert viewport.is_phone is True
        assert viewport.is_tablet is False
        assert viewport.is_desktop is False

    def test_tablet_flags(self) -> None:
        viewport = Viewport.from_width(768, 1024)

        assert viewport.is_phone is False
        assert viewport.is_tablet is True
        assert viewport.is_desktop is False

    def test_desktop_flags(self) -> None:
        viewport = Viewport.from_width(1440, 900)

        assert viewport.is_phone is False
        assert viewport.is_tablet is False
        assert viewport.is_desktop is True

    def test_none_width_falls_back_to_desktop(self) -> None:
        viewport = Viewport.from_width(None, None)

        assert viewport.width == Viewport.DEFAULT_WIDTH
        assert viewport.height == Viewport.DEFAULT_HEIGHT
        assert viewport.layout_class == "desktop"

    def test_magicmock_width_falls_back_to_desktop(self) -> None:
        page = MagicMock(spec=ft.Page)
        viewport = Viewport.from_width(page.width, page.height)

        assert viewport.layout_class == "desktop"

    @pytest.mark.parametrize("value", [True, False, "390", 0, -10, float("nan"), float("inf")])
    def test_invalid_widths_fall_back(self, value: object) -> None:
        viewport = Viewport.from_width(value, 800)

        assert viewport.width == Viewport.DEFAULT_WIDTH
        assert viewport.layout_class == "desktop"

    def test_invalid_height_falls_back(self) -> None:
        viewport = Viewport.from_width(390, "844")

        assert viewport.width == 390.0
        assert viewport.height == Viewport.DEFAULT_HEIGHT

    def test_integer_and_float_widths_are_accepted(self) -> None:
        assert Viewport.from_width(390).width == 390.0
        assert Viewport.from_width(390.5).width == 390.5


class TestFromPage:
    """from_page reads a real-looking page and tolerates mocks."""

    def test_reads_page_dimensions(self) -> None:
        page = SimpleNamespace(width=390, height=844)

        viewport = Viewport.from_page(page)

        assert viewport.width == 390.0
        assert viewport.height == 844.0
        assert viewport.layout_class == "phone"

    def test_mocked_page_falls_back_to_desktop(self) -> None:
        page = MagicMock(spec=ft.Page)

        assert Viewport.from_page(page).layout_class == "desktop"

    def test_page_without_width_falls_back_to_desktop(self) -> None:
        page = SimpleNamespace(route="/test")

        assert Viewport.from_page(page).layout_class == "desktop"


class TestAvailableWidth:
    """available_width computes the usable width with margins and an optional cap."""

    def test_available_width_with_margin(self) -> None:
        viewport = Viewport.from_width(390)

        assert viewport.available_width(margin=16) == 358.0

    def test_available_width_capped_by_preferred(self) -> None:
        viewport = Viewport.from_width(390)

        assert viewport.available_width(preferred=900, margin=8) == 374.0

    def test_available_width_keeps_preferred_when_smaller(self) -> None:
        viewport = Viewport.from_width(1440)

        assert viewport.available_width(preferred=420, margin=16) == 420.0

    def test_available_width_never_negative(self) -> None:
        viewport = Viewport.from_width(390)

        assert viewport.available_width(margin=500) == 0.0
