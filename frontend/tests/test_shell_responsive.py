"""Responsive shell tests for the four collection pages (M1)."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from components.layout.header_crumbs import HeaderCrumbs
from components.templates.standard_page import StandardPage
from core.urls import URLs
from core.viewport import Viewport
from pages.collection.collection_issue_page import CollectionIssuePage
from pages.collection.collection_series_page import CollectionSeriesPage
from pages.collection.collection_valuation_page import CollectionValuationPage
from pages.collection.collections_page import CollectionsPage


class ShellPages:
    """Builds each collection screen on a mocked page of a given width."""

    ROUTES = {
        "collections": "/collections",
        "series": "/collections/7",
        "valuation": "/collections/7/valuation/series",
        "issue": "/collections/7/issues/3",
    }

    @staticmethod
    def scrim_hidden(view: StandardPage) -> None:
        """The mounted scrim is transparent and ignores taps."""
        assert view.drawer.scrim.visible is True
        assert view.drawer.scrim.opacity == 0.0
        assert view.drawer.scrim.ignore_interactions is True

    @staticmethod
    def scrim_shown(view: StandardPage) -> None:
        """The mounted scrim is visible and catches taps."""
        assert view.drawer.scrim.visible is True
        assert view.drawer.scrim.opacity == 1.0
        assert view.drawer.scrim.ignore_interactions is False

    @staticmethod
    def page(kind: str, width: int, height: int = 800) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = width
        page.height = height
        page.route = ShellPages.ROUTES[kind]
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @staticmethod
    def build(
        kind: str,
        width: int,
        height: int = 800,
    ) -> tuple[StandardPage, MagicMock]:
        page = ShellPages.page(kind, width, height)
        if kind == "collections":
            view = CollectionsPage(page, service=MagicMock())
        elif kind == "series":
            view = CollectionSeriesPage(
                page,
                7,
                collection_service=MagicMock(),
                item_service=MagicMock(),
                catalogue_service=MagicMock(),
                valuation_service=MagicMock(),
            )
        elif kind == "valuation":
            view = CollectionValuationPage(
                page,
                7,
                "series",
                collection_service=MagicMock(),
                valuation_service=MagicMock(),
            )
        else:
            view = CollectionIssuePage(
                page,
                7,
                3,
                collection_service=MagicMock(),
                item_service=MagicMock(),
            )
        return view, page


class TestPhoneShell:
    """At 360 px all four collection screens get the compact shell."""

    @pytest.mark.parametrize("kind", ["collections", "series", "valuation", "issue"])
    def test_phone_shell_is_compact(self, kind: str) -> None:
        view, _ = ShellPages.build(kind, 360, 800)

        assert view.viewport.is_phone
        assert view.header.height == 56
        assert view._header_container.height == 56
        assert view.content_padding == 12
        assert view.content_area.padding == 12
        assert view.header.padding.left == 8
        assert view.drawer.width == 300
        assert view.drawer._narrow is True
        ShellPages.scrim_hidden(view)
        assert view.main.content.controls == [
            view.content_area,
            view.loading_feedback,
            view.drawer.scrim,
            view.drawer,
        ]
        assert len(view.header.left_area.controls) == 1
        assert view.header.center_area.controls == [view._crumbs]

    @pytest.mark.parametrize("kind", ["collections", "series", "valuation", "issue"])
    def test_crumbs_are_compact_and_keep_the_current_step(self, kind: str) -> None:
        view, _ = ShellPages.build(kind, 360, 800)

        crumbs = view._crumbs
        assert crumbs.controls is crumbs._compact_controls
        assert crumbs._compact_label.size == HeaderCrumbs.COMPACT_SIZE
        assert crumbs._compact_label.max_lines == 1
        assert not any(
            isinstance(control, ft.Text) and control.value == "›"
            for control in crumbs.controls
        )

    def test_collections_has_no_back_button(self) -> None:
        view, _ = ShellPages.build("collections", 360, 800)

        assert len(view._crumbs.controls) == 1

    @pytest.mark.parametrize("kind", ["series", "valuation", "issue"])
    def test_subpages_show_a_back_button(self, kind: str) -> None:
        view, _ = ShellPages.build(kind, 360, 800)

        assert len(view._crumbs.controls) == 2
        assert view._crumbs.controls[0].content.icon == ft.Icons.ARROW_BACK

    def test_narrow_320_screen_reserves_space_for_the_scrim(self) -> None:
        view, _ = ShellPages.build("collections", 320, 640)

        assert view.drawer.width == 264


class TestDesktopShell:
    """At 1440 px the shell is exactly the one before M1."""

    @pytest.mark.parametrize("kind", ["collections", "series", "valuation", "issue"])
    def test_desktop_shell_is_unchanged(self, kind: str) -> None:
        view, _ = ShellPages.build(kind, 1440, 900)

        assert view.viewport.is_desktop
        assert view.header.height == 80
        assert view._header_container.height == 80
        assert view.content_padding == 24
        assert view.content_area.padding == 24
        assert view.header.padding.left == 10
        assert view.header.padding.right == 10
        assert view.drawer.width == 300
        assert view.drawer._narrow is False
        ShellPages.scrim_hidden(view)
        assert view._crumbs.controls is view._crumbs._normal_controls
        separators = [
            control
            for control in view._crumbs.controls
            if isinstance(control, ft.Text) and control.value == "›"
        ]
        if kind == "collections":
            assert separators == []
        else:
            assert separators


class TestResize:
    """Resizing only reflows the shell; the view is kept."""

    def test_desktop_to_phone_and_back(self) -> None:
        view, page = ShellPages.build("series", 1440, 900)
        page.update.reset_mock()
        header = view.header

        view.apply_viewport(390, 844)

        assert view.viewport.is_phone
        assert view.header is header
        assert view.header.height == 56
        assert view._header_container.height == 56
        assert view.content_area.padding == 12
        assert view.header.padding.left == 8
        assert view._crumbs.controls is view._crumbs._compact_controls
        assert len(view._crumbs.controls) == 2
        assert view.drawer._narrow is True
        ShellPages.scrim_hidden(view)
        page.update.assert_called_once()

        view.apply_viewport(768, 1024)

        assert view.viewport.is_tablet
        assert view.header.height == 64
        assert view.content_area.padding == 16
        assert view._crumbs.controls is view._crumbs._normal_controls
        assert view.drawer._narrow is False

        view.apply_viewport(1440, 900)

        assert view.viewport.is_desktop
        assert view.header.height == 80
        assert view.content_area.padding == 24
        assert view.header.padding.left == 10
        assert view.drawer.width == 300

    def test_resize_to_320_resizes_the_drawer(self) -> None:
        view, _ = ShellPages.build("collections", 1440, 900)

        view.apply_viewport(320, 640)

        assert view.drawer.width == 264
        assert view.drawer._narrow is True


@pytest.mark.asyncio
class TestDrawerOnNarrowScreens:
    """Menu, scrim and logout keep the drawer in step on a phone."""

    async def test_menu_clicked_toggles_open_and_scrim(self) -> None:
        view, page = ShellPages.build("collections", 390, 844)

        await view.menu_clicked(MagicMock())
        assert view.drawer.is_open is True
        ShellPages.scrim_shown(view)
        page.update.assert_called()

        await view.menu_clicked(MagicMock())
        assert view.drawer.is_open is False
        ShellPages.scrim_hidden(view)

    async def test_scrim_click_closes_the_drawer(self) -> None:
        view, _ = ShellPages.build("series", 390, 844)
        await view.menu_clicked(MagicMock())

        view.drawer.scrim.on_click(MagicMock())

        assert view.drawer.is_open is False
        ShellPages.scrim_hidden(view)

    async def test_the_back_button_schedules_the_parent_navigation(self) -> None:
        view, page = ShellPages.build("series", 390, 844)

        view._crumbs.controls[0].on_click(MagicMock())
        await asyncio.sleep(0)

        page.push_route.assert_awaited_once_with(URLs.Frontend.collections)

    async def test_logout_closes_the_drawer_before_navigating(self) -> None:
        view, _ = ShellPages.build("collections", 390, 844)
        await view.menu_clicked(MagicMock())

        await view.logout()

        assert view.drawer.is_open is False
        ShellPages.scrim_hidden(view)
